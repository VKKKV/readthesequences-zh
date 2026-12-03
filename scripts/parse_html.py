#!/usr/bin/env python3
"""Fallback: parse HTML pages (markdown endpoint broken) into block JSON.

Handles the PmWiki readthesequences.com skin: content lives in <div id='wikitext'>.
The home page (Preface) is a bespoke skin, handled by extracting <p> after
<p id='preface'>.
"""
import json
import pathlib
import re
import sys
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).resolve().parent.parent
HTML = ROOT / "data" / "raw-html"
EN = ROOT / "data" / "en"
BASE = "https://www.readthesequences.com/"

BLOCK_TAGS = {"h1", "h2", "h3", "h4", "p", "blockquote", "li"}
SKIP_CLASSES = {"article-talk-selector", "nav_menu", "main_toc", "bottom_nav"}


class Extractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.div_depth = 0
        self.wikitext_depth = None
        self.skip_until = None
        self.blocks = []
        self.buf = []
        self.cur = None
        self.quote_depth = 0
        self.list_depth = 0
        self.in_sup = 0

    def _in_wikitext(self):
        return self.wikitext_depth is not None

    def _skipping(self):
        return self.skip_until is not None and self.div_depth >= self.skip_until

    # --- helpers -----------------------------------------------------
    def _class_skip(self, attrs):
        cls = dict(attrs).get("class", "") or ""
        return any(c in SKIP_CLASSES for c in cls.split())

    def _flush(self):
        text = "".join(self.buf).strip()
        self.buf = []
        if self.cur and text:
            # collapse spaces but keep line structure
            text = re.sub(r"[ \t]+", " ", text)
            text = re.sub(r" *\n *", "\n", text).strip()
            if self.cur == "li":
                text = f"- {text}"
            elif self.cur == "blockquote":
                text = f"> {text}"
            self.blocks.append(text)
        self.cur = None

    # --- HTMLParser --------------------------------------------------
    def handle_starttag(self, tag, attrs):
        if tag == "div":
            self.div_depth += 1
            d = dict(attrs)
            if d.get("id") == "wikitext":
                self.wikitext_depth = self.div_depth
            if self._class_skip(attrs):
                self.skip_until = self.div_depth
        if not self._in_wikitext() or self._skipping():
            return
        if tag in BLOCK_TAGS:
            if self.cur:
                self._flush()
            self.cur = tag
            if tag == "blockquote":
                self.quote_depth += 1
        elif tag in ("em", "i"):
            self.buf.append("*")
        elif tag in ("strong", "b"):
            self.buf.append("**")
        elif tag == "sup":
            self.in_sup += 1
            self.buf.append("^")
        elif tag == "br":
            self.buf.append("\n")
        elif tag == "a":
            href = dict(attrs).get("href", "")
            self.buf.append("[")
            self.stack.append(("a", href))
        elif tag == "img":
            alt = dict(attrs).get("alt", "")
            if alt:
                self.buf.append(f"[图: {alt}]")

    def handle_endtag(self, tag):
        if tag == "div":
            if self.wikitext_depth == self.div_depth:
                self.wikitext_depth = None
            if self.skip_until == self.div_depth:
                self.skip_until = None
            self.div_depth = max(0, self.div_depth - 1)
        if not self._in_wikitext() or self._skipping():
            return
        if tag in BLOCK_TAGS:
            if self.cur == tag:
                self._flush()
            if tag == "blockquote":
                self.quote_depth = max(0, self.quote_depth - 1)
        elif tag in ("em", "i"):
            self.buf.append("*")
        elif tag in ("strong", "b"):
            self.buf.append("**")
        elif tag == "sup":
            self.in_sup = max(0, self.in_sup - 1)
            self.buf.append("^")
        elif tag == "a" and self.stack:
            _, href = self.stack.pop()
            self.buf.append(f"]({href})")

    def handle_data(self, data):
        if not self._in_wikitext() or self._skipping():
            return
        self.buf.append(data.replace("\xa0", " "))


def norm(s):
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def clean_blocks(blocks, title=None):
    out = []
    for i, b in enumerate(blocks):
        x = b["x"]
        if i == 0 and title and norm(x) == norm(title):
            continue
        x = x.replace("&nbsp;", " ")
        x = re.sub(r"\[\]\([^)]*\)", "", x)
        x = re.sub(r"[ \t]+", " ", x).strip()
        if x and x not in ("❦", "❖", "&nbsp;"):
            out.append({"t": "p", "x": x})
    return out


def parse_home(path):
    text = path.read_text()
    # Preface starts at <p id='preface'>, content is plain <p> blocks
    start = text.find("<p id='preface'")
    if start < 0:
        return None
    chunk = text[start:]
    # stop before the closing footer if present
    m = re.search(r"<div class='bottom_nav'|</body>", chunk)
    if m:
        chunk = chunk[: m.start()]
    paras = re.findall(r"<p[^>]*>(.*?)</p>", chunk, re.S)
    blocks = []
    for p in paras:
        s = re.sub(r"<[^>]+>", "", p)
        s = re.sub(r"\s+", " ", s).strip()
        if s:
            blocks.append({"t": "p", "x": s})
    return blocks


def main():
    EN.mkdir(parents=True, exist_ok=True)
    for f in sorted(HTML.glob("*.html")):
        slug = f.stem
        if slug == "_":
            blocks = parse_home(f)
            if not blocks:
                print("HOME PARSE FAILED")
                continue
            blocks = clean_blocks(blocks)
            for i, b in enumerate(blocks):
                if b["x"].startswith("—Eliezer Yudkowsky"):
                    blocks = blocks[: i + 1]
                    break
            page = {
                "slug": "_", "title": "Preface", "kind": "preface",
                "book": None, "sequence": None, "prev": None,
                "next": BASE + "Biases-An-Introduction", "blocks": blocks,
            }
            (EN / "_.json").write_text(json.dumps(page, ensure_ascii=False, indent=1), encoding="utf-8")
            print("home blocks", len(blocks))
            continue
        ex = Extractor()
        ex.feed(f.read_text())
        if ex.cur:
            ex._flush()
        blocks = [{"t": "p", "x": b} for b in ex.blocks if b.strip()]
        # title from first h1-like block or <title>
        title = slug.replace("-", " ")
        m = re.search(r"<title>(.*?)\s*(?:\||</title>)", f.read_text())
        if m:
            title = m.group(1).strip()
        page = {
            "slug": slug, "title": title, "kind": "article",
            "book": None, "sequence": None, "prev": None, "next": None,
            "blocks": clean_blocks(blocks, title),
        }
        (EN / f"{slug}.json").write_text(json.dumps(page, ensure_ascii=False, indent=1), encoding="utf-8")
        print(slug, "blocks", len(blocks))


if __name__ == "__main__":
    sys.exit(main())
