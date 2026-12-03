#!/usr/bin/env python3
"""Validate Chinese translation JSON against English block structure."""
import argparse
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
EN = ROOT / "data" / "en"
ZH = ROOT / "data" / "zh"

CJK = re.compile(r"[\u4e00-\u9fff]")
REF = re.compile(r"\[\d+\]\[\d+\]")


def check(slug, expected_absent=None):
    ep = EN / f"{slug}.json"
    zp = ZH / f"{slug}.json"
    errs = []
    if not ep.exists():
        return [f"{slug}: missing EN"]
    en = json.loads(ep.read_text())
    if not zp.exists():
        first = next(iter(en.get("blocks", [])), {})
        if expected_absent is not None and (slug == "Bibliography" or
                first.get("x", "").lstrip().startswith("(:redirect ")):
            expected_absent.append(slug)
            return []
        return [f"{slug}: missing ZH"]
    try:
        zh = json.loads(zp.read_text())
    except Exception as e:  # noqa: BLE001
        return [f"{slug}: invalid JSON: {e}"]
    if zh.get("slug") != slug:
        errs.append(f"{slug}: slug mismatch {zh.get('slug')!r}")
    if not zh.get("title"):
        errs.append(f"{slug}: empty title")
    eb, zb = en["blocks"], zh.get("blocks") or []
    if len(eb) != len(zb):
        errs.append(f"{slug}: block count {len(zb)} != {len(eb)}")
    for i, (a, b) in enumerate(zip(eb, zb)):
        if a["t"] != b.get("t"):
            errs.append(f"{slug}: block {i} type {b.get('t')} != {a['t']}")
        x = (b.get("x") or "").strip()
        if not x:
            errs.append(f"{slug}: block {i} empty")
            continue
        # non-trivial blocks should contain Chinese; code lines/formulas are exempt
        is_code = bool(re.fullmatch(r"[\x20-\x7e\n]+", x)) and any(
            c in x for c in ("==", "(", "{", ";", "```"))
        if len(a["x"]) > 60 and not CJK.search(x) and not is_code:
            errs.append(f"{slug}: block {i} has no Chinese ({len(a['x'])} chars EN)")
        # reference markers preserved
        if REF.findall(a["x"]) != REF.findall(x):
            errs.append(f"{slug}: block {i} ref markers differ")
        # untranslated guard: identical long text
        if len(a["x"]) > 120 and x == a["x"]:
            errs.append(f"{slug}: block {i} identical to EN")
    return errs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("slugs", nargs="*")
    args = parser.parse_args()
    if args.all and args.slugs:
        parser.error("choose --all or explicit slugs")
    slugs = args.slugs or sorted(p.stem for p in (EN if args.all else ZH).glob("*.json"))
    absent = []
    bad = []
    for s in slugs:
        errs = check(s, absent)
        if errs:
            bad += errs
    for s in absent:
        print("EXPECTED ABSENT", s)
        if args.strict:
            bad.append(f"{s}: missing ZH")
    for e in bad:
        print("FAIL", e)
    print(f"checked={len(slugs)} failed={len(bad)}")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
