#!/usr/bin/env python3
"""Parse readthesequences.com Markdown dumps into block JSON for translation/build.

Outputs:
  data/en/<slug>.json   {slug,title,kind,book,sequence,prev,next,blocks:[{t,x}]}
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw-md"
EN = ROOT / "data" / "en"
BASE = "https://www.readthesequences.com/"

SPECIAL = {
    "About": "page",
    "Glossary": "glossary",
    "Bibliography": "bibliography",
    "Biases-An-Introduction": "preface",
    "_": "home",
}
WARN_PAGES = set()  # filled from raw scan


def slug_from_url(url: str) -> str:
    if url.startswith(BASE):
        return url[len(BASE):].strip("/")
    return ""


def parse_defs(lines):
    """Return {n: (url, title)} from trailing reference definitions."""
    defs = {}
    for line in lines:
        m = re.match(r"\s*\[(\d+)\]:\s*(\S+)(?:\s+\"(.*)\")?\s*$", line)
        if m:
            defs[m.group(1)] = (m.group(2), m.group(3) or "")
    return defs


def strip_head(lines):
    """Drop the leading page-title line and nav lines; return remaining lines."""
    out = []
    for i, line in enumerate(lines):
        if i == 0 and line.startswith("# "):
            continue
        if re.match(r"^\[(Source|Home)\]\[", line):
            continue
        out.append(line)
    return out


def find_body_start(lines):
    """Index of the first real content heading (second H1 or a ###/## heading)."""
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith("# ") or s.startswith("### ") or s.startswith("## "):
            return i
    return 0


def classify(slug):
    if slug in SPECIAL:
        return SPECIAL[slug]
    if slug.endswith("-Sequence") or slug.endswith("-sequence"):
        return "sequence"
    if slug.startswith("Book-"):
        return "book"
    if slug in ("Contents",):
        return "contents"
    return "article"


def split_blocks(lines):
    blocks = []
    buf = []

    def flush():
        nonlocal buf
        text = "\n".join(buf).strip()
        if text:
            blocks.append(text)
        buf = []

    for line in lines:
        if line.strip() == "":
            flush()
        else:
            buf.append(line)
    flush()
    return blocks


def block_type(text):
    s = text.strip()
    if s.startswith("### "):
        return "h3"
    if s.startswith("## "):
        return "h2"
    if s.startswith("# "):
        return "h1"
    if re.match(r"^\* \* \*$", s):
        return "hr"
    if s.startswith(">"):
        return "quote"
    if re.match(r"^(\d+\.|[-*])\s+", s):
        return "list"
    if re.fullmatch(r"[❦☙❧\s]+", s):
        return "sep"
    if re.fullmatch(r"\[[\s\xa0]*\]\[\d+\]", s):
        return "sep"
    return "p"


def parse_md(slug, text):
    lines = text.splitlines()
    title = lines[0][2:].strip() if lines and lines[0].startswith("# ") else slug
    defs = parse_defs(lines)
    body_lines = strip_head(lines)
    start = find_body_start(body_lines)
    body = body_lines[start + 1:]
    # drop trailing reference-definition lines outright
    body = [l for l in body if not re.match(r"^\s*\[\d+\]:", l)]
    # cut tail navigation: first standalone [Top] or the prev/next area
    cut = len(body)
    for i, line in enumerate(body):
        if re.match(r"^\[(Top|Book|Sequence)\]", line.strip()):
            cut = i
            break
    body = body[:cut]
    # nav metadata from tail lines
    tail = body_lines[cut:]
    prev = nextp = book = sequence = None
    for line in tail:
        m = re.match(r"^\[([^\]]+)\]\[(\d+)\]\s*$", line.strip())
        if not m:
            continue
        label, n = m.group(1), m.group(2)
        url, _ = defs.get(n, ("", ""))
        if label in ("Top",):
            continue
        if label == "Book":
            book = url
        elif label == "Sequence":
            sequence = url
        elif "…" in label:
            prev = url
        else:
            nextp = url
    blocks = []
    for raw in split_blocks(body):
        t = block_type(raw)
        if t in ("sep", "hr"):
            continue
        blocks.append({"t": t, "x": raw.strip()})
    # drop empty comment markers and the trailing prev-link block
    blocks = [b for b in blocks if not re.fullmatch(r"\[[\s\xa0]*\]\[\d+\]", b["x"].strip())]
    if blocks:
        m = re.fullmatch(r"\[([^\]]+)\]\[(\d+)\]", blocks[-1]["x"].strip())
        if m and defs.get(m.group(2), ("", ""))[0] in (prev, nextp):
            blocks.pop()
    return {
        "slug": slug,
        "title": title,
        "kind": classify(slug),
        "book": book,
        "sequence": sequence,
        "prev": prev,
        "next": nextp,
        "defs": defs,
        "blocks": blocks,
    }


def main():
    EN.mkdir(parents=True, exist_ok=True)
    files = sorted(RAW.glob("*.md"))
    pages = 0
    warn = []
    for f in files:
        text = f.read_text()
        if text.lstrip().startswith("<"):
            warn.append(f.stem)
            continue
        slug = f.stem
        if slug == "_":
            continue  # home page handled by HTML fallback
        page = parse_md(slug, text)
        (EN / f"{slug}.json").write_text(json.dumps(page, ensure_ascii=False, indent=1), encoding="utf-8")
        pages += 1
    print(f"pages={pages} warn={len(warn)}")
    print("WARN:", ",".join(warn))


if __name__ == "__main__":
    sys.exit(main())
