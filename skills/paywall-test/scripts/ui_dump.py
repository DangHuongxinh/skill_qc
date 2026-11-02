#!/usr/bin/env python3
"""Liệt kê ô chữ trong file uiautomator dump, kèm bounds và kích thước dp.

    python3 -I ui_dump.py <dump.xml> [--density 340] [--min-y 0] [--flag]

--flag: chỉ in thêm cảnh báo cho ô chạm mép màn (≤ 20 px), có dấu "…"/"...", hoặc cao < 12 dp (nghi bị cắt).
Paywall Compose không có node cho khung nút/thẻ — đo những thứ đó bằng measure.py trên ảnh.
"""
import argparse, html, re


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("xml")
    ap.add_argument("--density", type=float, default=340)
    ap.add_argument("--min-y", type=int, default=0)
    ap.add_argument("--flag", action="store_true")
    a = ap.parse_args()
    k = a.density / 160
    x = open(a.xml, encoding="utf-8").read()
    W = max((int(m) for m in re.findall(r'bounds="\[0,0\]\[(\d+),', x)), default=720)
    for m in re.finditer(r"<node [^>]*>", x):
        n = m.group(0)
        g = lambda key: (re.search(f' {key}="([^"]*)"', n) or [0, ""])[1]
        t = html.unescape(g("text") or g("content-desc"))
        if not t:
            continue
        x1, y1, x2, y2 = map(int, re.findall(r"\d+", g("bounds")))
        if y1 < a.min_y:
            continue
        flags = []
        if a.flag:
            if x1 <= 20 or x2 >= W - 20:
                flags.append("CHẠM MÉP")
            if "…" in t or "..." in t:
                flags.append("CÓ …")
            if (y2 - y1) / k < 12:
                flags.append("THẤP <12dp")
        rid = g("resource-id").split("/")[-1]
        print(f"{t.replace(chr(10), ' / ')[:60]:60} [{x1},{y1}][{x2},{y2}] {(x2-x1)/k:.0f}x{(y2-y1)/k:.0f}dp"
              f"{' ' + rid if rid else ''}{'  <== ' + ', '.join(flags) if flags else ''}")


if __name__ == "__main__":
    main()
