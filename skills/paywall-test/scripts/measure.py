#!/usr/bin/env python3
"""Đo màu và kích thước trên ảnh chụp màn hình (paywall Compose không có node cho nút/thẻ).

    python3 -I measure.py <shot.png> [--density 340]
        [--pick NAME=x,y ...]             màu tại điểm
        [--height NAME=x,y0,y1 ...]       chiều cao vùng cùng màu với điểm giữa (x, (y0+y1)/2), quét dọc y0..y1
        [--width NAME=y,x0,x1 ...]        chiều rộng vùng cùng màu với điểm (x giữa, y), quét ngang x0..x1
        [--darkest NAME=x0,y0,x1,y1 ...]  màu tối nhất trong hộp (màu chữ)
        [--tol 18]

Ví dụ FS_38 (720x1600, density 340):
    --pick nen=20,1580 --height cta=120,1200,1400 --darkest chu_cta=293,1296,427,1339
"""
import argparse
from PIL import Image


def hx(c):
    return "#%02X%02X%02X" % c[:3]


def near(a, b, tol):
    return all(abs(p - q) <= tol for p, q in zip(a[:3], b[:3]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("png")
    ap.add_argument("--density", type=float, default=340)
    ap.add_argument("--tol", type=int, default=18)
    for o in ("pick", "height", "width", "darkest"):
        ap.add_argument(f"--{o}", action="append", default=[])
    a = ap.parse_args()
    im = Image.open(a.png).convert("RGB")
    k = a.density / 160
    nums = lambda s: [int(v) for v in s.split("=", 1)[1].split(",")]
    for s in a.pick:
        x, y = nums(s)
        print(f"{s.split('=')[0]:14} màu {hx(im.getpixel((x, y)))} tại ({x},{y})")
    for s in a.height:
        x, y0, y1 = nums(s)
        ref = im.getpixel((x, (y0 + y1) // 2))
        ys = [y for y in range(y0, y1) if near(im.getpixel((x, y)), ref, a.tol)]
        if ys:
            print(f"{s.split('=')[0]:14} màu {hx(ref)} cao {ys[-1]-ys[0]+1}px = {(ys[-1]-ys[0]+1)/k:.1f}dp (y {ys[0]}-{ys[-1]})")
    for s in a.width:
        y, x0, x1 = nums(s)
        ref = im.getpixel(((x0 + x1) // 2, y))
        xs = [x for x in range(x0, x1) if near(im.getpixel((x, y)), ref, a.tol)]
        if xs:
            print(f"{s.split('=')[0]:14} màu {hx(ref)} rộng {xs[-1]-xs[0]+1}px = {(xs[-1]-xs[0]+1)/k:.1f}dp (x {xs[0]}-{xs[-1]})")
    for s in a.darkest:
        x0, y0, x1, y1 = nums(s)
        c = min((im.getpixel((x, y)) for x in range(x0, x1) for y in range(y0, y1)), key=sum)
        print(f"{s.split('=')[0]:14} tối nhất {hx(c)} trong [{x0},{y0}][{x1},{y1}]")


if __name__ == "__main__":
    main()
