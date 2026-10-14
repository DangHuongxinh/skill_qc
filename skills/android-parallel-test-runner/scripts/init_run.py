#!/usr/bin/env python3
"""Create a run folder next to the workbook, write config.json, parse the workbook, check devices.

    scripts/py init_run.py <testcases.xlsx> [--pkg com.x] [--apk app.apk] [--tester NAME] [--pin 1111]
        [--allow-purchase] [--play-account a@gmail.com] [--allow-account-picker] [--old-apk old.apk]
        [--serials A,B] [--notes "…"] [--run-dir DIR]

Package is read from the "Build Info" sheet when --pkg is not given.
Prints the run folder path on the last line: RUN=<path>
"""
import argparse
import datetime as dt
import os
import subprocess
import sys

import openpyxl

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import die, norm, save_json  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def pkg_from_workbook(path):
    wb = openpyxl.load_workbook(path, read_only=True)
    for ws in wb.worksheets:
        for row in ws.iter_rows(max_row=40, max_col=3, values_only=True):
            if row and norm(row[0]).lower() in ("package", "package name", "applicationid") and row[1]:
                return norm(row[1])
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("xlsx")
    ap.add_argument("--pkg"); ap.add_argument("--apk"); ap.add_argument("--tester", default="Auto")
    ap.add_argument("--pin", default="", help='PIN khoá note: "1111" hoặc theo máy "SERIAL1=1111,SERIAL2=1234,*=1111"')
    ap.add_argument("--allow-purchase", action="store_true")
    ap.add_argument("--play-account", default="")
    ap.add_argument("--allow-account-picker", action="store_true")
    ap.add_argument("--old-apk"); ap.add_argument("--serials"); ap.add_argument("--notes", default="")
    ap.add_argument("--run-dir")
    a = ap.parse_args()

    xlsx = os.path.abspath(a.xlsx)
    if not os.path.exists(xlsx):
        die("Không thấy " + xlsx)
    pkg = a.pkg or pkg_from_workbook(xlsx)
    if not pkg:
        die("Không đọc được package từ sheet Build Info — truyền --pkg")
    run = os.path.abspath(a.run_dir or os.path.join(os.path.dirname(xlsx), "autorun-" + dt.datetime.now().strftime("%Y%m%d-%H%M")))
    os.makedirs(run, exist_ok=True)
    save_json(os.path.join(run, "config.json"), {
        "pkg": pkg, "xlsx": xlsx, "apk": os.path.abspath(a.apk) if a.apk else None, "tester": a.tester,
        "lock_pin": (dict(x.split("=", 1) for x in a.pin.split(",")) if "=" in a.pin else a.pin), "allow_purchase": a.allow_purchase, "play_account": a.play_account,
        "allow_account_picker": a.allow_account_picker,
        "old_apk": os.path.abspath(a.old_apk) if a.old_apk else None, "notes": a.notes,
        "created": dt.datetime.now().isoformat(timespec="seconds")})
    py = sys.executable
    r = subprocess.run([py, os.path.join(HERE, "parse_xlsx.py"), xlsx, os.path.join(run, "cases.json")])
    if r.returncode:
        die("parse_xlsx lỗi")
    print()
    cmd = [py, os.path.join(HERE, "preflight.py"), "--run", run, "--pkg", pkg]
    if a.serials:
        cmd += ["--serials", a.serials]
    if a.apk:
        cmd += ["--apk", a.apk]
    subprocess.run(cmd)
    print("\nRUN=" + run)


if __name__ == "__main__":
    main()
