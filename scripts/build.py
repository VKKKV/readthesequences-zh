#!/usr/bin/env python3
"""Render the bilingual static site from data/en + data/zh."""
import html
import json
import pathlib
import re
import shutil

ROOT = pathlib.Path(__file__).resolve().parent.parent
EN = ROOT / "data" / "en"
ZH = ROOT / "data" / "zh"
SITE = ROOT / "site-reader"
BASE = "https://www.readthesequences.com/"

# ---------------------------------------------------------------- inline md
def esc(s):
    return html.escape(s, quote=False)


def norm_slug(s):
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower())


def load_pages():
    pages = {}
    for p in sorted(EN.glob("*.json")):
        d = json.loads(p.read_text())
        d.setdefault("defs", {})
        if d.get("blocks") and "(:redirect" in d["blocks"][0]["x"]:
            continue
        z = ZH / p.name
        d["zh"] = json.loads(z.read_text()) if z.exists() else None
        pages[d["slug"]] = d
    return pages


def canonical_map(pages):
    m = {}
    for s in sorted(pages):
        m[norm_slug(s)] = s
    return m


def resolve_slug(s, canon):
    key = norm_slug(s)
    if key in canon:
        return canon[key]
    cands = [v for k, v in canon.items() if key and k.startswith(key)]
    if len(cands) == 1:
        return cands[0]
    return s


def local_href(url, canon):
    if not url:
        return url
    if url.rstrip("/") == BASE.rstrip("/"):
        return "index.html"
    if not url.startswith(BASE):
        return url
    from urllib.parse import urlsplit

    parts = urlsplit(url)
    s = parts.path.strip("/")
    frag = f"#{parts.fragment}" if parts.fragment else ""
    if s.startswith(("wiki/", "Talk/")):
        return url
    if s == "Contents":
        return "Contents.html" + frag
    s = resolve_slug(s, canon)
    if s not in canon.values() or parts.query:
        return url
    if s == "_":
        return "index.html" + frag
    return s + ".html" + frag


def inline(text, defs, canon):
    """Render inline markdown preserving the site's reference links."""
    # protect code spans
    codes = []

    def stash(m):
        codes.append(m.group(1))
        return f"\x00CODE{len(codes)-1}\x00"

    text = re.sub(r"`([^`]+)`", stash, text)
    text = esc(text)

    # <http://...>
    text = re.sub(
        r"&lt;(https?://[^&\s]+)&gt;",
        lambda m: f'<a href="{m.group(1)}" target="_blank" rel="noopener">{m.group(1)}</a>',
        text,
    )

    # [text][n]  reference links
    def ref(m):
        label, n = m.group(1), m.group(2)
        url, title = defs.get(n, ("", ""))
        if not url:
            return m.group(0)
        # footnote markers
        if url.startswith("#footnote") and re.fullmatch(r"\d+", label.strip()):
            return f'<sup class="fn"><a href="#footnote{label}">{label}</a></sup>'
        if label.strip() in ("↩", "↩︎"):
            href = url[1:] if url.startswith("#") else url
            return f'<a class="backref" href="#{href}">↩</a>'
        alt = f' title="{esc(title)}"' if title else ""
        if url.startswith(BASE):
            href = local_href(url, canon)
        else:
            href = url
        ext = "" if url.startswith("#") or url.startswith(BASE) else ' target="_blank" rel="noopener"'
        return f'<a href="{esc(href)}"{alt}{ext}>{label}</a>'

    text = re.sub(r"\[([^\[\]]*)\]\[(\d+)\]", ref, text)

    # [text](url)
    def mdlink(m):
        label, url = m.group(1), m.group(2)
        # only treat as a link when the target looks like a real URL/slug;
        # Chinese prose in parentheses after [brackets] must stay literal
        if not (url.startswith(("http://", "https://", "#", "/", "mailto:"))
                or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._~/-]*", url)):
            return m.group(0)
        if url.startswith("http") and not url.startswith("https://www.readthesequences.com"):
            return f'<a href="{url}" target="_blank" rel="noopener">{label}</a>'
        return f'<a href="{local_href(url, canon)}">{label}</a>'

    text = re.sub(r"\[([^\[\]]+)\]\(([^)\s]+)\)", mdlink, text)

    # emphasis
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<em>\1</em>", text)
    # sup marker from html fallback
    text = re.sub(r"\^([^^\n]{1,40})\^", r"<sup>\1</sup>", text)
    # image note
    text = re.sub(r"\[图: ([^\]]*)\]", r'<span class="img-note">[图: \1]</span>', text)

    for i, c in enumerate(codes):
        text = text.replace(f"\x00CODE{i}\x00", f"<code>{esc(c)}</code>")
    return text.replace("\n", "<br>\n")


def render_block(block, defs, canon):
    t, x = block["t"], block["x"]
    x = x.strip()
    if t in ("h1", "h2", "h3"):
        level = {"h1": 1, "h2": 2, "h3": 3}[t]
        text = re.sub(r"^#+\s*", "", x)
        return f"<h{level}>{inline(text, defs, canon)}</h{level}>"
    if t == "quote":
        body = "\n".join(re.sub(r"^>\s?", "", line) for line in x.splitlines())
        paras = [f"<p>{inline(p, defs, canon)}</p>" for p in re.split(r"\n\s*\n", body) if p.strip()]
        return "<blockquote>" + "".join(paras) + "</blockquote>"
    if t == "list":
        items = []
        ordered = bool(re.match(r"\s*\d+\.", x))
        for line in x.splitlines():
            m = re.match(r"\s*(?:\d+\.|[-*])\s+(.*)", line)
            if m:
                items.append(f"<li>{inline(m.group(1), defs, canon)}</li>")
        tag = "ol" if ordered else "ul"
        return f"<{tag}>" + "".join(items) + f"</{tag}>"
    if t == "hr":
        return "<hr>"
    return f"<p>{inline(x, defs, canon)}</p>"


def render_blocks(blocks, defs, canon):
    return "\n".join(render_block(b, defs, canon) for b in blocks)


def render_bilingual(en_page, zh_page, canon):
    """Pair EN/ZH blocks one-to-one; fall back to EN when translation is absent."""
    en_blocks = en_page["blocks"]
    zh_blocks = (zh_page or {}).get("blocks") or []
    out = []
    for i, b in enumerate(en_blocks):
        en_html = render_block(b, en_page["defs"], canon)
        zh_block = zh_blocks[i] if i < len(zh_blocks) else None
        if zh_block and zh_block.get("x"):
            zh_html = render_block(zh_block, en_page["defs"], canon)
            if b["t"] in ("h1", "h2", "h3"):
                out.append(f'<div class="blk h">{zh_html}{en_html}</div>')
            else:
                out.append(f'<div class="blk"><div class="en">{en_html}</div><div class="zh">{zh_html}</div></div>')
        else:
            out.append(f'<div class="blk only-en"><div class="en">{en_html}</div></div>')
    return "\n".join(out)


# ---------------------------------------------------------------- templates
PAGE = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} · 理性：从 AI 到僵尸</title>
<link rel="stylesheet" href="{root}assets/style.css">
</head>
<body data-view="dual">
<header class="topbar">
  <a class="brand" href="{root}index.html">Rationality<span class="sep">·</span><span class="zh">理性</span></a>
  <nav class="topnav">
    <a href="{root}Contents.html">目录</a>
    <a href="{root}Glossary.html">术语</a>
    <a href="{root}About.html">关于</a>
  </nav>
  <div class="views" role="group" aria-label="显示模式">
    <button data-mode="dual" class="on">对照</button><button data-mode="zh">中</button><button data-mode="en">EN</button>
  </div>
</header>
<main>
{body}
</main>
<footer class="footer">
  <p>原文:<a href="https://www.readthesequences.com/" target="_blank" rel="noopener">readthesequences.com</a> · 中译:本地对照版,仅供学习 · 原文版权归 Eliezer Yudkowsky / MIRI 所有</p>
</footer>
<script src="{root}assets/app.js"></script>
</body>
</html>
"""


def crumbs(page, pages):
    parts = []
    if page.get("book"):
        parts.append(f'<a href="{page["book"]}.html">{esc(page["book"].replace("-", " "))}</a>')
    if page.get("sequence") and page["sequence"] != page["slug"]:
        parts.append(f'<a href="{page["sequence"]}.html">{esc(page["sequence"].replace("-", " "))}</a>')
    return " · ".join(parts)


def pager(page, pages, canon):
    out = []
    prev, nxt = page.get("prev"), page.get("next")
    for url, cls, label in ((prev, "prev", "← 上一篇"), (nxt, "next", "下一篇 →")):
        if not url:
            continue
        href = local_href(url, canon)
        s = resolve_slug(url.rsplit("/", 1)[-1], canon)
        title = pages.get(s, {}).get("title", "")
        if cls == "next" and title:
            out.append(f'<a class="{cls}" href="{href}"><span>{label}</span>{esc(title)}</a>')
        elif title:
            out.append(f'<a class="{cls}" href="{href}"><span>{label}</span>{esc(title)}</a>')
    return '<nav class="pager">' + "".join(out) + "</nav>"


def clean_title(t):
    return re.sub(r"\s*\|\s*Rationality: From AI to Zombies\s*$", "", t or "").strip()


def toc_html(nav, pages, prefix=""):
    parts = ['<ol class="toc-books">']
    for b in nav["books"]:
        bp = pages.get(b["slug"], {})
        parts.append(f'<li class="toc-book"><a class="toc-book-title" href="{prefix}{b["slug"]}.html">{esc(clean_title(b["title"]))}</a>')
        parts.append('<ol class="toc-seqs">')
        for s in b["sequences"]:
            parts.append(f'<li><a class="toc-seq" href="{prefix}{s["slug"]}.html">{prefix and ""}{esc(s["title"])}</a>')
            parts.append('<ol class="toc-arts">')
            for a in s["articles"]:
                title = pages.get(a, {}).get("title", a.replace("-", " "))
                zh = (pages.get(a, {}).get("zh") or {}).get("title")
                label = f'{esc(zh)} <span class="t-en">{esc(title)}</span>' if zh else esc(title)
                parts.append(f'<li><a href="{prefix}{a}.html">{label}</a></li>')
            parts.append("</ol></li>")
        parts.append("</ol></li>")
    parts.append("</ol>")
    return "".join(parts)


def main():
    pages = load_pages()
    canon = canonical_map(pages)
    nav = json.loads((ROOT / "data" / "nav.json").read_text())
    if SITE.exists():
        shutil.rmtree(SITE)
    (SITE / "assets").mkdir(parents=True)

    # static assets
    shutil.copy(ROOT / "assets" / "style.css", SITE / "assets" / "style.css")
    shutil.copy(ROOT / "assets" / "app.js", SITE / "assets" / "app.js")

    for slug, page in pages.items():
        zh = page.get("zh")
        title_zh = (zh or {}).get("title")
        title = title_zh or page["title"]
        ch = crumbs(page, pages)
        body = [f'<article class="page" data-slug="{esc(slug)}">']
        if slug == "_":
            body.append('<div class="page-head home-head">')
            body.append('<h1 class="book-title"><span class="zh">理性：从 AI 到僵尸</span>'
                        '<span class="en">Rationality: From AI to Zombies</span></h1>')
            body.append('<p class="book-sub">Eliezer Yudkowsky · 中英对照版</p>')
            body.append("</div>")
        else:
            body.append('<div class="page-head">')
            if ch:
                body.append(f'<p class="crumbs">{ch}</p>')
            body.append(f'<h1 class="ptitle"><span class="zh">{esc(title_zh or clean_title(page["title"]))}</span>'
                        + (f'<span class="en">{esc(clean_title(page["title"]))}</span>' if title_zh and title_zh != clean_title(page["title"]) else "")
                        + "</h1>")
            tr0 = len((zh or {}).get("blocks") or []) if zh else 0
            total0 = len(page["blocks"])
            if slug not in ("Contents",) and tr0 < total0:
                body.append(f'<p class="trans-status">{"中译 " + str(tr0) + "/" + str(total0) if tr0 else "待译"}</p>')
            body.append("</div>")
        if slug == "_":
            body.append('<div class="content toc-page home-toc"><h2 class="sec-label">目录 <span>Contents</span></h2>' + toc_html(nav, pages) + "</div>")
            body.append('<div class="content preface"><h2 class="sec-label">前言 <span>Preface</span></h2>')
        else:
            body.append('<div class="content">')
        body.append(render_bilingual(page, zh, canon))
        body.append("</div>")
        body.append("</article>")
        body.append(pager(page, pages, canon))
        html_out = PAGE.format(title=esc(title), root="", body="\n".join(body))
        out_name = "index.html" if slug == "_" else f"{slug}.html"
        (SITE / out_name).write_text(html_out, encoding="utf-8")

    # Contents page
    body = ['<article class="page">', '<div class="page-head"><h1 class="ptitle"><span class="zh">目录</span><span class="en">Contents</span></h1></div>',
            '<div class="content toc-page">', toc_html(nav, pages), "</div></article>"]
    (SITE / "Contents.html").write_text(PAGE.format(title="目录", root="", body="\n".join(body)), encoding="utf-8")
    print("pages rendered:", len(pages))


if __name__ == "__main__":
    main()
