#!/usr/bin/env python3
"""Faithful replication: keep the original HTML/CSS, inject Chinese into body paragraphs."""
import json
import pathlib
import re
from urllib.parse import unquote
import sys
from difflib import SequenceMatcher

from bs4 import BeautifulSoup

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw-html-full"
EN = ROOT / "data" / "en"
ZH = ROOT / "data" / "zh"
SITE = ROOT / "site"
BASE = "https://www.readthesequences.com/"
sys.path.insert(0, str(ROOT / "scripts"))
import build  # noqa: E402


def norm(s):
    return re.sub(r"\s+", " ", s).strip()


def plain(md):
    s = re.sub(r"\[([^\]]*)\]\[\d+\]", r"\1", md)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = s.replace("*", "").replace("`", "")
    return norm(re.sub(r"<[^>]+>", "", s))


FONT_FACE_RE = re.compile(r"@font-face\s*\{[^}]*\}", re.I | re.S)
FONT_FAMILIES = (
    ("Garamond Premier Pro Caption", "EB Garamond"),
    ("Garamond Premier Pro Subhead", "EB Garamond"),
    ("Garamond Premier Pro", "EB Garamond"),
    ("Proxima Nova", "Source Sans 3"),
    ("Prestige Elite", "Courier Prime"),
    ("Source Sans Pro", "Source Sans 3"),
)


def prepare_fonts(text):
    """Strip bundled @font-face blocks; original names map to the OFL set."""
    text = FONT_FACE_RE.sub("", text)
    for old, new in FONT_FAMILIES:
        text = text.replace(old, new)
    return text


def local_target(s, pages):
    """Map a PmWiki path (with or without hyphens) to a local page file."""
    if s == "":
        return "index.html"
    if s == "Contents":
        return "Contents.html"
    if s in pages:
        return "index.html" if s == "_" else s + ".html"
    key = s.replace("-", "").replace("_", "").lower()
    for p in pages:
        if p.replace("-", "").replace("_", "").lower() == key:
            return "index.html" if p == "_" else p + ".html"
    return None


def write_page(name, soup):
    # Inline @font-face URLs and uploads use different cache roots.
    def local_asset(m):
        kind, path = m.groups()
        directory = "original/fonts/" if kind == "fonts" else "original/wiki/uploads/"
        relative = directory + path
        return relative if (SITE / unquote(relative)).is_file() else m.group()

    if soup.head is not None and not soup.find("link", href="original/fonts.css"):
        soup.head.append(soup.new_tag("link", rel="stylesheet", href="original/fonts.css"))
    html = prepare_fonts(str(soup))
    html = re.sub(r"(?<=[\"'(=\s\[])(?:(?:https?:)?//(?:www\.)?readthesequences\.com)?"
                  r"/wiki/(fonts|uploads)/([^\s'\"<>?#)\]]+)",
                  local_asset, html)
    (SITE / name).write_text(html, encoding="utf-8")


def main():
    pages = build.load_pages()
    canon = build.canonical_map(pages)
    SITE.mkdir(exist_ok=True)

    report = {}
    for slug, page in pages.items():
        html_path = RAW / f"{slug}.html"
        if not html_path.is_file():
            raise FileNotFoundError(html_path)
        soup = BeautifulSoup(html_path.read_text(), "lxml")
        wiki = soup.find(id="wikitext")
        if wiki is None and slug == "_":
            wiki = soup.body
        if wiki is None:
            raise ValueError(f"{slug}: missing content container")
        if slug == "About":
            # The offline archive contains commercial fonts and is not
            # redistributed with the public repository.
            zip_parents = []
            for a in wiki.find_all("a", href=True):
                if "readthesequences_dot_com.zip" in (a.get("href") or ""):
                    parent = a.find_parent("p")
                    if parent is not None and all(parent is not p for p in zip_parents):
                        zip_parents.append(parent)
            for parent in zip_parents:
                parent.decompose()
        en = page
        zh = page.get("zh")
        if not zh:
            zh = {"blocks": []}
        defs = {k: tuple(v) for k, v in en.get("defs", {}).items()}
        en_p = [(i, b) for i, b in enumerate(en["blocks"]) if b["t"] == "p"]
        used = set()
        inserted = set()
        low_confidence = []
        candidates = [(i, plain(b["x"])[:160]) for i, b in en_p]
        for p in wiki.find_all("p"):
            txt = norm(p.get_text())
            if not txt or txt in ("❦", "❖", "☙"):
                continue
            # never translate navigation / UI containers
            if p.find_parent(class_=lambda c: c and any(
                    x in ("nav_menu", "article-talk-selector", "bottom_nav", "main_toc",
                          "toc", "big_toc", "original_lesswrong_link")
                    for x in (c if isinstance(c, list) else [c]))):
                continue
            if len(txt) < 15:
                continue
            probe = plain(txt)[:160]
            best, score = None, 0.0
            for i, candidate in candidates:
                if i in used:
                    continue
                if probe == candidate:
                    best, score = i, 1.0
                    break
                matcher = SequenceMatcher(None, probe, candidate)
                if matcher.quick_ratio() <= score:
                    continue
                r = matcher.ratio()
                if r > score:
                    best, score = i, r
            if best is None or score < 0.5:
                continue
            used.add(best)
            zb = zh["blocks"][best] if best < len(zh.get("blocks", [])) else None
            if not zb or not zb.get("x") or zb.get("t") != "p":
                continue
            zh_html = build.render_block(zb, defs, canon)
            zh_html = zh_html.replace("<p>", '<p class="zh-translation" lang="zh-CN">', 1)
            node = BeautifulSoup(zh_html, "html.parser")
            p.insert_after(node)
            inserted.add(best)
            if score < 0.7 and len(low_confidence) < 3:
                low_confidence.append({"block": best, "score": round(score, 3), "text": txt[:100]})

        # localize links and assets
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if href == BASE.rstrip("/"):
                a["href"] = "index.html"
            elif href.startswith(BASE):
                rest = href[len(BASE):]
                if "?" not in rest:
                    s = rest.split("#")[0].strip("/")
                    target = local_target(s, pages)
                    if target:
                        frag = "#" + rest.split("#", 1)[1] if "#" in rest else ""
                        a["href"] = target + frag
                else:
                    a["href"] = href
            elif href.startswith("/") and not href.startswith("//"):
                s = href.lstrip("/")
                if s in pages:
                    a["href"] = ("index.html" if s == "_" else s + ".html")
            elif not href.startswith(("http", "#", "?", "mailto:")):
                s = href.split("#")[0].split("?")[0]
                key = build.norm_slug(s)
                target = canon.get(key)
                if target:
                    a["href"] = ("index.html" if target == "_" else target + ".html")
                elif s == "Search":
                    a["href"] = BASE + "Search"
                elif s == "Contents":
                    a["href"] = "Contents.html"
        for link in soup.find_all("link"):
            href = link.get("href", "")
            if "skin.css" in href:
                link["href"] = "original/skin.css"
            elif "favicon" in href:
                link["href"] = "original/uploads/favicon.png"
            elif link.get("rel") == ["preload"]:
                link.decompose()
        for tag in soup.find_all("link", rel="canonical"):
            tag.decompose()

        style = soup.new_tag("style")
        style.string = """
p.zh-translation {
  color: #4a4a45;
  font-family: "Noto Serif SC", "Source Han Serif SC", "Songti SC", STSong, serif;
  font-size: inherit;
  line-height: inherit;
  margin-top: 0.2em;
  margin-bottom: 1.2em;
  text-align: justify;
}
"""
        soup.head.append(style)
        if soup.body and not soup.body.get("id"):
            soup.body["id"] = "top"

        # drop footnote links whose target id does not exist in this page
        ids = {tag.get("id") for tag in soup.find_all(id=True)}
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if href.startswith("#") and href[1:] not in ids:
                if a.find_parent("sup", class_="fn") or a.find_parent("span", class_="citation"):
                    a.unwrap()

        # Place empty glossary sections before the next populated heading.
        if slug == "Glossary":
            for a in soup.select('a[href^="#"]'):
                key = str(a["href"])[1:]
                if re.fullmatch("[A-Z]", key) and key not in ids:
                    heading = next((h for h in wiki.select("h2 span[id]")
                                    if str(h["id"]) > key), None)
                    anchor = soup.new_tag("span", id=key)
                    if heading is None or heading.parent is None:
                        wiki.append(anchor)
                    else:
                        heading.parent.insert_before(anchor)
                    ids.add(key)
        spoiler = soup.select_one('.spoiler a[href="#_"]')
        if spoiler and "_" not in ids:
            spoiler["id"] = "_"

        out_name = "index.html" if slug == "_" else f"{slug}.html"
        write_page(out_name, soup)
        report[slug] = {
            "matched": len(inserted), "english_paragraphs": len(en_p),
            "unmatched": len(en_p) - len(inserted),
            "low_confidence": low_confidence,
            "sample": [{"block": i, "text": text[:100]} for i, text in candidates
                       if i not in inserted][:3],
        }

    # Contents page: copy the original TOC shell and localize its links
    contents = RAW / "Contents.html"
    if contents.exists():
        soup = BeautifulSoup(contents.read_text(), "lxml")
        for link in soup.find_all("link"):
            href = link.get("href", "")
            if "skin.css" in href:
                link["href"] = "original/skin.css"
            elif "favicon" in href:
                link["href"] = "original/uploads/favicon.png"
            elif link.get("rel") == ["preload"]:
                link.decompose()
        for tag in soup.find_all("link", rel="canonical"):
            tag.decompose()
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if href == BASE.rstrip("/"):
                a["href"] = "index.html"
            elif href.startswith(BASE):
                rest = href[len(BASE):]
                if "?" not in rest:
                    s = rest.split("#")[0].strip("/")
                    target = local_target(s, pages)
                    if target:
                        frag = "#" + rest.split("#", 1)[1] if "#" in rest else ""
                        a["href"] = target + frag
            elif not href.startswith(("http", "#", "?", "mailto:")):
                s = href.split("#")[0].split("?")[0]
                target = canon.get(build.norm_slug(s))
                if target:
                    a["href"] = ("index.html" if target == "_" else target + ".html")
        write_page("Contents.html", soup)
    else:
        raise FileNotFoundError(contents)

    expected = {"index" if slug == "_" else slug for slug in report} | {"Contents"}
    for stale in SITE.glob("*.html"):
        if stale.stem not in expected:
            stale.unlink()

    path = ROOT / "data/reports/alignment.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    total_m = sum(row["matched"] for row in report.values())
    total_e = sum(row["english_paragraphs"] for row in report.values())
    print(f"pages={len(report)} paragraphs matched={total_m}/{total_e} ({total_m/max(total_e,1):.1%})")
    print(f"alignment: {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
