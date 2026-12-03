#!/usr/bin/env python3
"""Fetch original HTML pages for faithful replication."""
import concurrent.futures as cf
import pathlib
import sys
import time
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "raw-html-full"
BASE = "https://www.readthesequences.com/"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"


def fetch(slug):
    url = BASE + ("" if slug == "_" else slug)
    last = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=45) as r:
                return slug, r.read().decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"{slug}: {last}")


def main():
    slugs = [l.strip() for l in (ROOT / "data" / "slugs.txt").read_text().splitlines() if l.strip()]
    slugs = [s for s in slugs if s != "Search"]
    OUT.mkdir(parents=True, exist_ok=True)
    ok, failed = 0, []
    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(fetch, s): s for s in slugs}
        for i, fut in enumerate(cf.as_completed(futs), 1):
            s = futs[fut]
            try:
                slug, text = fut.result()
                (OUT / f"{slug}.html").write_text(text, encoding="utf-8")
                ok += 1
            except Exception as e:  # noqa: BLE001
                failed.append(str(e))
            if i % 50 == 0:
                print(f"{i}/{len(slugs)} ok={ok} failed={len(failed)}", flush=True)
    print(f"DONE ok={ok} failed={len(failed)}")
    for f in failed:
        print("FAIL", f)
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
