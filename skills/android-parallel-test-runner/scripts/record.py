#!/usr/bin/env python3
"""Record the result of ONE test case (called by the device agent after each TC).

    python3 record.py --batch <batch.json> --ref M04-001 --status Passed|Failed|Pending|N/A \
        [--serial S] [--part free|premium] [--note "…"] [--observed "…"] [--bug "short bug title"] \
        [--evidence a.png b.png] [--minutes 2.5]

Rules enforced here:
  Failed  needs --observed (what actually happened) and at least one --evidence file
  Pending needs --note starting with BLOCKED: / TBC: / MANUAL: / TIMEOUT:
  N/A     needs --note saying why it does not apply to this device
Appends one JSON line to <run>/results/<serial>.jsonl (safe with parallel agents).
"""
import argparse
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import RESULTS, append_jsonl, die, load_json  # noqa: E402

PENDING_PREFIX = ("BLOCKED:", "TBC:", "MANUAL:", "TIMEOUT:")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch", required=True)
    ap.add_argument("--ref", required=True, help="Ref ID (Mxx-nnn) hoặc uid")
    ap.add_argument("--status", required=True, choices=RESULTS)
    ap.add_argument("--serial")
    ap.add_argument("--part", choices=["free", "premium"])
    ap.add_argument("--note", default="")
    ap.add_argument("--observed", default="")
    ap.add_argument("--bug", default="")
    ap.add_argument("--evidence", nargs="*", default=[])
    ap.add_argument("--minutes", type=float)
    a = ap.parse_args()

    b = load_json(a.batch)
    case = next((c for c in b["cases"] if a.ref in (c["ref"], c["uid"], c["tc"])
                 and (a.part is None or c.get("part") in (None, a.part))), None)
    if not case:
        die("Không có %s trong batch %s" % (a.ref, b["id"]))
    serial = a.serial or b["serials"][0]
    if serial not in b["serials"]:
        die("serial %s không thuộc batch %s" % (serial, b["id"]))
    if a.status == "Failed" and (not a.observed or not a.evidence):
        die("Failed cần --observed và ít nhất một --evidence (ảnh chụp / log).")
    if a.status == "Pending" and not a.note.upper().startswith(PENDING_PREFIX):
        die("Pending cần --note bắt đầu bằng một trong: " + ", ".join(PENDING_PREFIX))
    if a.status == "N/A" and not a.note:
        die("N/A cần --note giải thích vì sao không áp dụng.")
    for e in a.evidence:
        if not os.path.exists(e):
            die("Không thấy file evidence: " + e)

    dev = next(d for d in b["devices"] if d["serial"] == serial)
    rec = {"uid": case["uid"], "ref": case["ref"], "sheet": case["sheet"], "batch": b["id"], "phase": b["phase"],
           "serial": serial, "env": dev["env"], "part": a.part or case.get("part"), "status": a.status,
           "note": a.note.strip(), "observed": a.observed.strip(), "bug": a.bug.strip(),
           "evidence": [os.path.abspath(e) for e in a.evidence], "minutes": a.minutes,
           "at": dt.datetime.now().isoformat(timespec="seconds")}
    append_jsonl(os.path.join(b["run"], "results", serial + ".jsonl"), rec)
    done = {(r["ref"], r.get("part")) for r in _batch_records(b)}
    left = [c["ref"] for c in b["cases"] if (c["ref"], c.get("part")) not in done]
    print("đã ghi %s = %s (%s). Còn lại trong batch: %d%s" % (
        case["ref"], a.status, dev["env"], len(left), (" → tiếp: " + left[0]) if left else " — batch xong"))


def _batch_records(b):
    from common import read_jsonl
    out = []
    for s in b["serials"]:
        out += [r for r in read_jsonl(os.path.join(b["run"], "results", s + ".jsonl")) if r.get("batch") == b["id"]]
    return out


if __name__ == "__main__":
    main()
