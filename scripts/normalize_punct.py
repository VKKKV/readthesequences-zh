#!/usr/bin/env python3
"""Normalize CJK punctuation in Chinese translation JSON (conservative)."""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
ZH = ROOT / "data" / "zh"

CJK = r"\u4e00-\u9fff"
PAIRS = [(r"(?<=[" + CJK + r"]),(?=\s*[" + CJK + r"])", "，"),
         (r"(?<=[" + CJK + r"])\s*,(?=\s*[" + CJK + r"])", "，"),
         (r"(?<=[" + CJK + r"])\s*;(?=\s*[" + CJK + r"])", "；"),
         (r"(?<=[" + CJK + r"])\s*:(?=\s*[" + CJK + r"])", "："),
         (r"(?<=[" + CJK + r"])\s*!(?=\s*[" + CJK + r"])", "！"),
         (r"(?<=[" + CJK + r"])\s*\?(?=\s*[" + CJK + r"])", "？"),
         (r"(?<=[" + CJK + r"])\?(?=\s|$)", "？"),
         (r"(?<=[" + CJK + r"])!(?=\s|$)", "！"),
         (r"(\[\d+\]\[\d+\])\s+(?=[" + CJK + r"])", r"\1")]


def main():
    args = sys.argv[1:]
    files = [ZH / f"{s}.json" for s in args] if args else sorted(ZH.glob("*.json"))
    changed = 0
    for p in files:
        if not p.exists():
            continue
        d = json.loads(p.read_text())
        prior = changed
        for b in d.get("blocks", []):
            x = b.get("x", "")
            y = x
            for pat, rep in PAIRS:
                y = re.sub(pat, rep, y)
            if y != x:
                b["x"] = y
                changed += 1
        if changed != prior:
            p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print("normalized files:", len(files), "blocks changed:", changed)


if __name__ == "__main__":
    main()
