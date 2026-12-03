#!/usr/bin/env python3
"""Cache the original stylesheet, its dependencies and the site icon."""
import pathlib
import re
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = ROOT / "site" / "original"
BASE = "https://www.readthesequences.com"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36"

FONT_FACE_RE = re.compile(r"@font-face\s*\{[^}]*\}", re.I | re.S)
FONT_FAMILIES = (
    ("Garamond Premier Pro Caption", "EB Garamond"),
    ("Garamond Premier Pro Subhead", "EB Garamond"),
    ("Garamond Premier Pro", "EB Garamond"),
    ("Proxima Nova", "Source Sans 3"),
    ("Prestige Elite", "Courier Prime"),
    ("Source Sans Pro", "Source Sans 3"),
)


def prepare_css(text):
    """Remove bundled faces and map original family names to the OFL set."""
    text = FONT_FACE_RE.sub("", text)
    for old, new in FONT_FAMILIES:
        text = text.replace(old, new)
    return text


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=45) as r:
        return r.read()


def cached(path):
    return path.is_file() and path.stat().st_size > 0


def main():
    SITE.mkdir(parents=True, exist_ok=True)
    skin = SITE / "skin.css"
    css = (skin.read_text() if cached(skin) else
           get(BASE + "/wiki/pub/skins/readthesequences/skin.css").decode("utf-8"))
    css = re.sub(r"(url\(['\"]?)/wiki/", r"\1", css)
    css = prepare_css(css)
    paths = {"uploads/favicon.png"}
    for path in re.findall(r"url\(['\"]?([^'\"\)]+)", css):
        if not path.startswith(("data:", "http:", "https:", "/", "#")):
            paths.add(path)
    fetched = 0
    for path in sorted(paths):
        dest = SITE / path
        if not cached(dest):
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(get(BASE + "/wiki/" + path))
            fetched += 1
    if not cached(skin) or skin.read_text() != css:
        skin.write_text(css, encoding="utf-8")
    print(f"assets={len(paths)} downloaded={fetched}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
