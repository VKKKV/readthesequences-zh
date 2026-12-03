#!/usr/bin/env python3
"""Build navigation graph (book -> sequence -> article) from book/sequence pages."""
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
EN = ROOT / "data" / "en"
BASE = "https://www.readthesequences.com/"


def slug_of(url):
    if url.startswith(BASE):
        return url[len(BASE):].strip("/")
    return None


def norm(s):
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower())


def build_canon():
    slugs = [l.strip() for l in (ROOT / "data" / "slugs.txt").read_text().splitlines() if l.strip()]
    out = {}
    for s in slugs:
        p = (ROOT / "data" / "en" / f"{s}.json")
        if p.exists():
            d = json.loads(p.read_text())
            if d.get("blocks") and "(:redirect" in d["blocks"][0]["x"]:
                continue
        out[norm(s)] = s
    return out


CANON = build_canon()


def canon(slug):
    if not slug:
        return None
    return CANON.get(norm(slug), slug)


def link_map(page):
    return {n: canon(slug_of(u)) for n, (u, _t) in page["defs"].items()}


def list_links(block_text, lmap):
    """Extract (label, slug) from an ordered list block."""
    out = []
    for line in block_text.splitlines():
        m = re.match(r"\s*\d+\.\s+\[(.*?)\]\[(\d+)\]", line)
        if m:
            label = m.group(1).strip()
            slug = lmap.get(m.group(2))
            if slug:
                out.append((label, slug))
    return out


def main():
    books = []
    for b in sorted(EN.glob("Book-*.json")):
        page = json.loads(b.read_text())
        lmap = link_map(page)
        seqs = []
        cur = None
        for blk in page["blocks"]:
            if blk["t"] == "h3":
                m = re.search(r"\[(.*?)\]\[(\d+)\]", blk["x"])
                if m:
                    s = lmap.get(m.group(2))
                    if s:
                        cur = {"slug": s, "title": m.group(1).strip(), "articles": []}
                        seqs.append(cur)
            elif blk["t"] == "list" and cur is not None:
                cur["articles"] += [s for _, s in list_links(blk["x"], lmap)]
        books.append({"slug": page["slug"], "title": page["title"], "sequences": seqs})

    # order: preface, biases intro, then each book's sequences/articles
    order = []
    def add(s, **kw):
        if s and s not in [o["slug"] for o in order]:
            order.append({"slug": s, **kw})

    add("_", role="preface")
    add("Biases-An-Introduction", role="preface")
    for book in books:
        for seq in book["sequences"]:
            add(seq["slug"], role="sequence", book=book["slug"], seq_title=seq["title"])
            for a in seq["articles"]:
                add(a, role="article", book=book["slug"], sequence=seq["slug"])
    for s in ("Glossary", "Bibliography"):
        add(s, role="appendix")
    add("About", role="about")

    pos = {o["slug"]: i for i, o in enumerate(order)}
    for i, o in enumerate(order):
        o["prev"] = order[i - 1]["slug"] if i > 0 else None
        o["next"] = order[i + 1]["slug"] if i + 1 < len(order) else None

    # persist nav into page JSONs
    for o in order:
        p = EN / f"{o['slug']}.json"
        if p.exists():
            page = json.loads(p.read_text())
            page["book"] = o.get("book")
            page["sequence"] = o.get("sequence") or (o["slug"] if o["role"] == "sequence" else None)
            page["prev"] = BASE + o["prev"] if o.get("prev") else None
            page["next"] = BASE + o["next"] if o.get("next") else None
            p.write_text(json.dumps(page, ensure_ascii=False, indent=1), encoding="utf-8")

    (ROOT / "data" / "nav.json").write_text(
        json.dumps({"books": books, "order": order}, ensure_ascii=False, indent=1), encoding="utf-8")

    missing = [o["slug"] for o in order if not (EN / f"{o['slug']}.json").exists()]
    print("books", len(books), "sequences", sum(len(b["sequences"]) for b in books),
          "articles", sum(len(s["articles"]) for b in books for s in b["sequences"]),
          "ordered", len(order))
    print("MISSING PAGE JSON:", missing)


if __name__ == "__main__":
    main()
