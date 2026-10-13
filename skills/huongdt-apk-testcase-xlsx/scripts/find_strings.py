#!/usr/bin/env python3
"""Look up UI strings / dex constants extracted by extract_apk.py (works the same on Windows and macOS).

Usage:
    python find_strings.py <apk_dir> <regex>                 # match name OR text (any locale) → name | default | vi
    python find_strings.py <apk_dir> <regex> --locale ja     # show another locale next to default
    python find_strings.py <apk_dir> <regex> --dex           # search dex_strings.txt (RC keys, events, messages)
    python find_strings.py <apk_dir> --check "Saved as PDF!" "Đã lưu"   # exact-text check: is it a real string?
"""
import argparse
import os
import re
import sys
from collections import defaultdict

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def load_strings(apk_dir):
    table = defaultdict(dict)
    with open(os.path.join(apk_dir, "strings.tsv"), encoding="utf-8") as f:
        next(f)
        for line in f:
            parts = line.rstrip("\n").split("\t", 2)
            if len(parts) == 3:
                name, loc, val = parts
                table[name][loc] = val.replace("\\n", "\n")
    return table


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("apk_dir")
    ap.add_argument("pattern", nargs="?")
    ap.add_argument("--locale", default="vi")
    ap.add_argument("--dex", action="store_true")
    ap.add_argument("--check", nargs="+", metavar="TEXT")
    args = ap.parse_args()

    if args.check:
        table = load_strings(args.apk_dir)
        with open(os.path.join(args.apk_dir, "dex_strings.txt"), encoding="utf-8") as f:
            dex = set(f.read().splitlines())
        for t in args.check:
            hits = [f"{n} ({loc})" for n, locs in table.items() for loc, v in locs.items() if v.strip() == t.strip()]
            where = ", ".join(hits[:5]) if hits else ("dex constant" if t in dex else "KHÔNG TÌM THẤY")
            print(f"{'✓' if hits or t in dex else '✗'} {t!r} → {where}")
        return

    if not args.pattern:
        sys.exit("cần <regex> hoặc --check")
    rx = re.compile(args.pattern, re.I)
    if args.dex:
        with open(os.path.join(args.apk_dir, "dex_strings.txt"), encoding="utf-8") as f:
            for line in f:
                if rx.search(line):
                    print(line.rstrip("\n"))
        return
    table = load_strings(args.apk_dir)
    n = 0
    for name, locs in sorted(table.items()):
        if rx.search(name) or any(rx.search(v) for v in locs.values()):
            d = locs.get("default", "")
            o = locs.get(args.locale, "")
            print(f"{name} | {d!r} | {args.locale}: {o!r}")
            n += 1
    print(f"-- {n} string")


if __name__ == "__main__":
    main()
