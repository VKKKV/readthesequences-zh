#!/usr/bin/env python3
"""Check generated targets and paragraph coverage without network access."""
import json
import re
import sys
from collections import Counter
from urllib.parse import unquote, urlsplit

from bs4 import BeautifulSoup

from inject_all import ROOT, SITE, plain

REMOTE = re.compile(r"(?:(?:https?:)?//)(?:www\.)?readthesequences\.com(?=[/?#\s'\"<>)]|$)[^\s'\"<>)]*", re.I)


def content_p(block):
    text = block["x"].strip()
    return (block["t"] == "p" and len(plain(text)) >= 15
            and not re.fullmatch(r"\[[^\]]*\]\[\d+\]", text))


CSS_URL = re.compile(r'''\burl\(\s*(?:"([^"]*)"|'([^']*)'|([^)'"\s]+))\s*\)''', re.I)


def css_targets(css):
    for match in CSS_URL.finditer(re.sub(r"/\*.*?\*/", "", css, flags=re.S)):
        raw = next(value for value in match.groups() if value is not None).strip()
        if raw and not raw.startswith("#"):
            yield raw


def main():
    report = json.loads((ROOT / "data/reports/alignment.json").read_text())
    errors = []
    broken = 0
    remote = Counter(dict.fromkeys(("Search", "?action=", "Talk/", "article", "uploads", "fonts"), 0))
    articles = Counter()
    fragments = []
    anchors = {}
    references = []
    def count_upstream(path, text):
        for match in REMOTE.finditer(text):
            url = urlsplit(match.group())
            if url.path.startswith(("/wiki/uploads/", "/wiki/fonts/")):
                category = url.path.split("/", 3)[2]
                errors.append(f"{path.name}: remote {category} {url.path}")
            elif url.path == "/Search":
                category = "Search"
            elif "action=" in url.query:
                category = "?action="
            elif url.path.startswith("/Talk/"):
                category = "Talk/"
            else:
                category = "article"
                articles[match.group()] += 1
            remote[category] += 1

    for rel in ("original/skin.css", "original/fonts.css", "original/uploads/favicon.png"):
        asset = SITE / rel
        if not asset.is_file() or not asset.stat().st_size:
            errors.append(f"missing required asset {rel}")
    for rel in ("original/skin.css", "original/fonts.css"):
        css_path = SITE / rel
        if css_path.is_file():
            css = css_path.read_text()
            count_upstream(css_path, css)
            references.extend((css_path, "url", raw) for raw in css_targets(css))
    for path in sorted(SITE.glob("*.html")):
        html = path.read_text()
        soup = BeautifulSoup(html, "lxml")
        anchors[path] = {str(tag[attr]) for attr in ("id", "name")
                         for tag in soup.select(f"[{attr}]")}
        count_upstream(path, html)
        for style in soup.find_all("style"):
            references.extend((path, "url", raw) for raw in css_targets(style.get_text()))
        for tag in soup.select("[style]"):
            references.extend((path, "url", raw) for raw in css_targets(str(tag["style"])))
        for attr in ("href", "src"):
            references.extend((path, attr, str(tag[attr]).strip()) for tag in soup.select(f"[{attr}]"))
    for path, attr, raw in references:
        url = urlsplit(raw)
        if url.netloc or url.scheme:
            continue
        dest = unquote(url.path)
        target = path
        if dest:
            target = (SITE / dest.lstrip("/") if dest.startswith("/") else path.parent / dest).resolve()
        if target.is_dir():
            target = target / "index.html"
        if not target.is_relative_to(SITE) or not target.is_file():
            errors.append(f"{path.name}: missing {attr}={raw}")
            broken += 1
        elif url.fragment and target.suffix == ".html":
            fragments.append((path, target, unquote(url.fragment)))
    for path, target, fragment in fragments:
        if fragment not in anchors.get(target, ()):
            errors.append(f"{path.name}: missing {target.name}#{fragment}")
            broken += 1
    # Derive the expected pages from the source, so a stale partial report
    # cannot silently omit an article from the coverage gate.
    for source in sorted((ROOT / "data/en").glob("*.json")):
        en = json.loads(source.read_text())
        blocks = en["blocks"]
        if blocks and "(:redirect" in blocks[0]["x"]:
            continue
        slug = source.stem
        name = "index" if slug == "_" else slug
        if SITE / f"{name}.html" not in anchors:
            errors.append(f"{slug}: missing output")
        row = report[slug]
        eligible = (en["kind"] in {"article", "preface"} and any(map(content_p, blocks))
                    and (ROOT / "data/zh" / source.name).is_file())
        print(f"{slug} {en['kind']} {row['matched']}/{row['english_paragraphs']} "
              f"{'required' if eligible else 'report-only'}")
        if eligible and row["matched"] == 0:
            errors.append(f"{slug}: no matched content")
    for url, count in sorted(articles.items()):
        print(f"upstream article {count} {url}")
    for error in errors:
        print("FAIL", error)
    print("upstream", dict(remote))
    print(f"html={len(anchors)} broken_local={broken} failed={len(errors)}")
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main())
