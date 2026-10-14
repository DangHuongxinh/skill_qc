#!/usr/bin/env python3
"""Progress of a run, and which batch each device should take next.

    python3 status.py --run <run_dir>                 progress per phase / device + result counts
    python3 status.py --run <run_dir> --next          next batch to start on every idle device
    python3 status.py --run <run_dir> --claim <id>    mark a batch as started (agent launched)
    python3 status.py --run <run_dir> --unclaim <id>  agent died / stopped — make it available again
    python3 status.py --run <run_dir> --left <id>     cases of a batch that still have no result

A batch is done when every case in it has a result line carrying that batch id. Phases are gated:
the next phase starts only when every batch of the current one is done (see plan.py).
"""
import argparse
import datetime as dt
import os
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import all_results, load_json, read_jsonl, save_json  # noqa: E402


def batch_state(run, plan):
    res = all_results(run)
    by_batch = defaultdict(set)
    for r in res:
        by_batch[r.get("batch")].add((r["ref"], r.get("part")))
    claims = load_json(os.path.join(run, "claims.json"), default={})
    out = []
    for b in plan["batches"]:
        cases = load_json(b["file"])["cases"]
        want = {(c["ref"], c.get("part")) for c in cases}
        got = len(want & by_batch.get(b["id"], set()))
        st = "done" if got == len(want) else ("running" if b["id"] in claims else ("partial" if got else "todo"))
        out.append(dict(b, got=got, state=st, claimed_at=claims.get(b["id"])))
    return out, res


def current_phase(states, plan):
    for ph in plan["phases"]:
        if any(s["phase"] == ph and s["state"] != "done" for s in states):
            return ph
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--next", action="store_true")
    ap.add_argument("--claim")
    ap.add_argument("--unclaim")
    ap.add_argument("--left", help="batch id: in ra các case chưa có kết quả trong batch đó")
    a = ap.parse_args()
    plan = load_json(os.path.join(a.run, "plan.json"))
    cpath = os.path.join(a.run, "claims.json")

    if a.claim or a.unclaim:
        claims = load_json(cpath, default={})
        if a.claim:
            claims[a.claim] = dt.datetime.now().isoformat(timespec="seconds")
        else:
            claims.pop(a.unclaim, None)
        save_json(cpath, claims)
        print("%s %s" % ("claimed" if a.claim else "unclaimed", a.claim or a.unclaim))
        return

    states, res = batch_state(a.run, plan)
    ph = current_phase(states, plan)

    if a.left:
        b = next((x for x in plan["batches"] if x["id"] == a.left), None)
        if not b:
            print("không có batch " + a.left)
            return
        done = {(r["ref"], r.get("part")) for r in res if r.get("batch") == a.left}
        left = [c for c in load_json(b["file"])["cases"] if (c["ref"], c.get("part")) not in done]
        print("Còn %d/%d case: %s" % (len(left), b["n"], ", ".join(
            c["ref"] + ("(" + c["part"] + ")" if c.get("part") else "") for c in left) or "—"))
        return

    if a.next:
        if not ph:
            print("ALL DONE — chạy merge.py")
            return
        busy = {s for st in states if st["state"] == "running" for s in st["serials"]}
        handed = set()
        for st in states:
            if st["phase"] != ph or st["state"] in ("done", "running"):
                continue
            if any(s in busy or s in handed for s in st["serials"]):
                continue
            handed.update(st["serials"])
            print("NEXT %s serials=%s file=%s (%d case, ~%.0f phút, đã có %d)"
                  % (st["id"], ",".join(st["serials"]), st["file"], st["n"], st["est_min"], st["got"]))
        if not handed:
            running = [st["id"] for st in states if st["state"] == "running"]
            print("WAIT phase %s — đang chạy: %s" % (ph, ", ".join(running) or "(không có — kiểm claims.json)"))
        return

    total = sum(s["n"] for s in states)
    got = sum(s["got"] for s in states)
    print("Run %s · phase hiện tại: %s · %d/%d case đã có kết quả" % (os.path.basename(os.path.abspath(a.run)), ph or "xong", got, total))
    for p in plan["phases"]:
        ss = [s for s in states if s["phase"] == p]
        if not ss:
            continue
        c = Counter(s["state"] for s in ss)
        print("  Phase %s: %d batch — done %d · running %d · partial %d · todo %d"
              % (p, len(ss), c["done"], c["running"], c["partial"], c["todo"]))
    latest = {}
    for r in res:
        latest[(r["uid"], r.get("env"), r.get("part"))] = r
    cnt = Counter(r["status"] for r in latest.values())
    print("  Kết quả: " + " · ".join("%s %d" % (k, cnt[k]) for k in ("Passed", "Failed", "Pending", "N/A")))
    unr = read_jsonl(os.path.join(a.run, "results", "_unrunnable.jsonl"))
    if unr:
        print("  Không chạy được với thiết lập hiện tại: %d" % len(unr))
    for s in states:
        if s["state"] == "running":
            print("  ▶ %s (%s) %d/%d, bắt đầu %s" % (s["id"], ",".join(s["serials"]), s["got"], s["n"], s["claimed_at"]))


if __name__ == "__main__":
    main()
