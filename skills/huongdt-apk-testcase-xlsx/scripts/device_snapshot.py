#!/usr/bin/env python3
"""Capture the screen currently shown on a device/emulator as test evidence.

For each call it saves, under <out_dir>/snapshots/:
    <NN>-<label>.png    screenshot
    <NN>-<label>.xml    raw uiautomator hierarchy
    <NN>-<label>.json   {activity, window, elements:[{resource_id, text, desc, class, clickable, bounds}]}
and appends one line to snapshots/index.md — so every behaviour you put in a
test case can cite "device: snapshot NN".

Usage:
    python device_snapshot.py <out_dir> <label> [--serial emulator-5554]
    python device_snapshot.py <out_dir> --list-devices

Drive the app between snapshots yourself with adb, e.g.:
    adb shell input tap X Y · adb shell input text "abc" · adb shell input keyevent KEYCODE_BACK
    adb shell svc wifi disable / enable · adb shell cmd connectivity airplane-mode enable
    adb shell pm clear <package>  (back to first-run) · adb shell am force-stop <package>
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def adb_path():
    p = shutil.which("adb")
    if p:
        return p
    for sdk in (os.environ.get("ANDROID_HOME"), os.environ.get("ANDROID_SDK_ROOT"),
                os.path.join(os.environ.get("LOCALAPPDATA", ""), "Android", "Sdk"),
                os.path.expanduser("~/Library/Android/sdk"), os.path.expanduser("~/Android/Sdk")):
        if sdk:
            for name in ("adb.exe", "adb"):
                c = os.path.join(sdk, "platform-tools", name)
                if os.path.isfile(c):
                    return c
    sys.exit("ERROR: adb not found (install Android SDK platform-tools)")


def adb(args, serial=None, binary=False):
    cmd = [adb_path()] + (["-s", serial] if serial else []) + args
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode("utf-8", "replace").strip() or f"adb {' '.join(args)} failed")
    return r.stdout if binary else r.stdout.decode("utf-8", "replace")


def current_activity(serial):
    out = adb(["shell", "dumpsys", "activity", "activities"], serial)
    m = re.search(r"(?:mResumedActivity|topResumedActivity|ResumedActivity)[^\n]*?\s([\w.]+/[\w.$]+)", out)
    win = adb(["shell", "dumpsys", "window"], serial)
    w = re.search(r"mCurrentFocus=Window\{[^}]*\s([^\s}]+)\}", win)
    return (m.group(1) if m else None), (w.group(1) if w else None)


def parse_hierarchy(xml_text):
    elements = []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return elements
    for n in root.iter("node"):
        a = n.attrib
        if not (a.get("resource-id") or a.get("text") or a.get("content-desc")):
            continue
        elements.append({
            "resource_id": a.get("resource-id", ""),
            "text": a.get("text", ""),
            "desc": a.get("content-desc", ""),
            "class": a.get("class", "").split(".")[-1],
            "clickable": a.get("clickable") == "true",
            "enabled": a.get("enabled") == "true",
            "checked": a.get("checked") == "true",
            "bounds": a.get("bounds", ""),
        })
    return elements


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out_dir")
    ap.add_argument("label", nargs="?")
    ap.add_argument("--serial")
    ap.add_argument("--list-devices", action="store_true")
    args = ap.parse_args()

    if args.list_devices:
        print(adb(["devices", "-l"]))
        return
    if not args.label:
        sys.exit("label is required (e.g. home-empty, editor-typing)")

    snap = os.path.join(args.out_dir, "snapshots")
    os.makedirs(snap, exist_ok=True)
    existing = [f for f in os.listdir(snap) if re.match(r"^\d{2,3}-", f)]
    nn = 1 + max([int(f.split("-")[0]) for f in existing] or [0])
    slug = re.sub(r"[^\w-]+", "-", args.label.strip().lower()).strip("-")[:40]
    base = os.path.join(snap, f"{nn:02d}-{slug}")

    png = adb(["exec-out", "screencap", "-p"], args.serial, binary=True)
    with open(base + ".png", "wb") as f:
        f.write(png)
    adb(["shell", "uiautomator", "dump", "/sdcard/__ui.xml"], args.serial)
    xml_text = adb(["shell", "cat", "/sdcard/__ui.xml"], args.serial)
    with open(base + ".xml", "w", encoding="utf-8") as f:
        f.write(xml_text)
    activity, window = current_activity(args.serial)
    elements = parse_hierarchy(xml_text)
    with open(base + ".json", "w", encoding="utf-8") as f:
        json.dump({"label": args.label, "activity": activity, "window": window, "elements": elements},
                  f, ensure_ascii=False, indent=2)

    texts = [e["text"] for e in elements if e["text"]][:12]
    ids = [e["resource_id"].split("/")[-1] for e in elements if e["resource_id"] and e["clickable"]][:12]
    line = f"| {nn:02d} | {args.label} | `{activity}` | {' · '.join(texts)} | {', '.join(ids)} |"
    idx = os.path.join(snap, "index.md")
    if not os.path.exists(idx):
        with open(idx, "w", encoding="utf-8") as f:
            f.write("| # | Label | Activity | Text thấy được | resource-id bấm được |\n|---|---|---|---|---|\n")
    with open(idx, "a", encoding="utf-8") as f:
        f.write(line + "\n")
    print(f"snapshot {nn:02d}: {activity} · {len(elements)} elements → {base}.png/.json")


if __name__ == "__main__":
    main()
