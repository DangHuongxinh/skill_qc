#!/usr/bin/env python3
"""Split the test cases across devices into phases and small batches.

    scripts/py plan.py --run <run_dir> [scope options] [--mode split|matrix] [--batch 8]

Needs <run>/cases.json (parse_xlsx.py), <run>/devices.json (preflight.py), <run>/config.json.

Phases run in this order; a phase starts only when the previous one is finished on every device,
because they change state that all devices share through one Google account:
  A  parallel   free-user TCs (and the free half of "free vs premium" TCs), split by screen group
  B  multi      TCs that need two devices at once (cross-device sync…), one agent drives a pair
  C  purchase   the FIRST purchase TC (a subscription when possible) — turns the account premium
  D  premium    TCs that need a premium account (+ the premium half of "free vs premium" TCs);
                TCs that cancel the subscription run last
  E  purchase   the remaining purchase TCs, one device, sequential: each waits for the test
                subscription to expire, buys, verifies, cancels. Lifetime purchases go last
                (a lifetime test purchase stays until refunded in Play Console).

Scope options (combine freely):
  --sheets M04,M05      sheet name prefixes          --ids M04-001,M04-007   Ref IDs / TC labels
  --priority Cao,Nghiêm trọng                         --e2e only|with|no (default no)
  --rerun Failed,Pending,empty   only TCs whose result in that device's column is one of these
  --mode matrix [--matrix-priority Nghiêm trọng,Cao]   run (those) TCs on every device/environment
"""
import argparse
import os
import re
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import all_results, append_jsonl, die, load_json, save_json  # noqa: E402

R = lambda p: re.compile(p, re.I)  # noqa: E731
PAT = {
    "purchase": R(r"hoàn tất mua|complete (the )?purchase|mua thành công|xác nhận mua|thanh toán trên google play"
                  r"|purchase on google play|subscribe.*google play"),
    "premium": R(r"(tài khoản|user|account)\s*(là\s*)?(premium|pro\b|vip)|đã mua (gói|pro|premium|lifetime)|\bPREMIUM\b"
                 r"|premium user|đang là premium"),
    "free": R(r"miễn phí|chưa mua|\bfree\b"),
    "multi": R(r"(thiết bị|máy)\s*(thứ\s*2|thứ hai|B\b|khác cùng tài khoản)|2 thiết bị|hai thiết bị|device B"
               r"|máy A\b|second device|2–3 máy|2-3 máy"),
    "fresh": R(r"cài mới|xoá dữ liệu app|xóa dữ liệu app|clear data|pm clear|fresh install|máy chưa từng cài"),
    "emu": R(r"adb emu|cuộc gọi|gọi đến|incoming call|đổi giờ|giờ hệ thống|múi giờ|bộ nhớ (máy )?(gần )?đầy|low storage"),
    "upgrade": R(r"cài đè|bản (production )?trước|install -r|bản cũ"),
    "sync": R(r"sync|đồng bộ|google drive|backup|sao lưu|khôi phục|restore"),
    "mic": R(r"ghi âm|micro|record_audio|voice"),
    "ads": R(r"quảng cáo|interstitial|banner admob|app-open|rewarded|\bad\b"),
    "widget": R(r"widget|launcher|quick settings|shortcut"),
}
SDK_MIN = [(R(r"POST_NOTIFICATIONS"), 13), (R(r"SCHEDULE_EXACT_ALARM|exact alarm"), 12),
           (R(r"predictive back"), 14)]


def tags_for(c):
    pre, steps, title = c["precondition"], c["steps"], c["title"]
    blob = "\n".join([pre, steps, title, c.get("test_data", "")])
    t = {k: bool(p.search(blob)) for k, p in PAT.items() if k not in ("premium", "free", "purchase")}
    t["purchase"] = bool(PAT["purchase"].search(steps + "\n" + c.get("test_data", "")))
    prem, free = bool(PAT["premium"].search(pre)), bool(PAT["free"].search(pre))
    t["account"] = "both" if (prem and free and re.search(r"một (miễn phí|free).*một premium|free vs premium|free / premium",
                                                         pre + title, re.I)) else ("premium" if prem and not free else "free")
    lo, hi = None, None
    m = re.search(r"Android\s*(\d+)\s*(\+|trở lên)|API\s*(\d+)\s*\+", blob)
    if m:
        lo = int(m.group(1) or 0) or None
    for p, v in SDK_MIN:
        if p.search(pre + steps) and "trở xuống" not in pre:
            lo = max(lo or 0, v)
    m = re.search(r"Android\s*(\d+)\s*(trở xuống|-)|≤\s*Android\s*(\d+)|Android\s*<\s*(\d+)", pre)
    if m:
        hi = int(next(g for g in m.groups() if g and g.isdigit()))
    t["min_android"], t["max_android"] = lo, hi
    if c.get("automatable") == "N":
        t["manual"] = True
    return t


def weight(c):
    n = len(re.findall(r"^\s*\d+\)", c["steps"], re.M)) or max(1, c["steps"].count("→") + 1)
    w = 1.5 + 0.35 * n
    t = c["tags"]
    w += 1.5 if t.get("fresh") else 0
    w += 2 if t.get("sync") else 0
    return round(w, 2)


def compatible(c, d):
    t = c["tags"]
    if t.get("min_android") and d["android_major"] < t["min_android"]:
        return False
    if t.get("max_android") and d["android_major"] > t["max_android"]:
        return False
    if "adb emu" in c["steps"] and not d["emulator"]:
        return False
    return True


def result_in(c, d):
    return (c["results"].get(d["env"]) or "").strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--sheets"); ap.add_argument("--ids"); ap.add_argument("--priority")
    ap.add_argument("--e2e", choices=["no", "with", "only"], default="no")
    ap.add_argument("--rerun", help="Failed,Pending,empty")
    ap.add_argument("--mode", choices=["split", "matrix"], default="split")
    ap.add_argument("--matrix-priority")
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--serials", help="chỉ dùng các máy này")
    ap.add_argument("--force", action="store_true", help="lập lại kế hoạch dù đang có batch đã giao")
    a = ap.parse_args()

    run = a.run
    cases = load_json(os.path.join(run, "cases.json"))["cases"]
    devices = load_json(os.path.join(run, "devices.json"))["devices"]
    cfg = load_json(os.path.join(run, "config.json"))
    if a.serials:
        devices = [d for d in devices if d["serial"] in a.serials.split(",")]
    if not devices:
        die("Không có thiết bị.")

    # ---------------- scope
    sel = []
    for c in cases:
        if a.e2e == "no" and c["kind"] == "e2e":
            continue
        if a.e2e == "only" and c["kind"] != "e2e":
            continue
        if a.sheets and not any(c["sheet"].lower().startswith(s.strip().lower()) for s in a.sheets.split(",")):
            continue
        if a.ids and c["ref"] not in a.ids.split(",") and c["tc"] not in a.ids.split(","):
            continue
        if a.priority and c["priority"] not in a.priority.split(","):
            continue
        c["tags"] = tags_for(c)
        c["w"] = weight(c)
        sel.append(c)
    if not sel:
        die("Phạm vi rỗng — kiểm --sheets/--ids/--priority.")

    acct = cfg.get("play_account") or ""
    google = [d for d in devices if d["google_accounts"] and d.get("play_store", True)]
    if acct:
        google = [d for d in google if acct in d["google_accounts"]] or google
    purchaser = next((d for d in google if d["serial"] == cfg.get("purchase_serial")), None) or \
        (sorted(google, key=lambda d: d["emulator"])[0] if google else None)
    # premium state follows the Google account: only devices signed in to the purchaser's account become premium
    same_acct = (lambda d: purchaser is not None and bool(set(d["google_accounts"]) & set(purchaser["google_accounts"])))
    premium_devs = [d for d in google if same_acct(d)] if purchaser else []

    load = defaultdict(float)
    queues = defaultdict(list)       # (phase, serial-key) -> [(case, part)]
    pre = []                         # pre-recorded results (not executable with this setup)

    def put(phase, d, c, part=None):
        if a.rerun and result_in(c, d) not in [("" if x == "empty" else x) for x in a.rerun.split(",")]:
            return
        queues[(phase, d["serial"])].append((c, part))
        load[d["serial"]] += c["w"]

    def note(c, why):
        pre.append({"uid": c["uid"], "ref": c["ref"], "status": None, "why": why})

    matrix_all = a.mode == "matrix"
    mprio = set(a.matrix_priority.split(",")) if a.matrix_priority else None

    # ---------------- phase A: group by screen, LPT on devices
    units = defaultdict(list)
    for c in sel:
        t = c["tags"]
        if t["multi"] or t["purchase"] or t["account"] == "premium":
            continue
        units[(c["sheet_index"], c["screen"])].append(c)
    order = sorted(units.items(), key=lambda kv: -sum(x["w"] for x in kv[1]))
    for (_si, _scr), cs in order:
        for_all = matrix_all and (mprio is None or any(x["priority"] in mprio for x in cs))
        if for_all:
            for d in devices:
                for c in cs:
                    if compatible(c, d):
                        put("A", d, c, "free" if c["tags"]["account"] == "both" else None)
            continue
        d = min(devices, key=lambda x: load[x["serial"]])
        for c in cs:
            target = d if compatible(c, d) else None
            if not target:
                ok = [x for x in devices if compatible(c, x)]
                target = min(ok, key=lambda x: load[x["serial"]]) if ok else None
            if not target:
                note(c, "Không có thiết bị phù hợp (Android %s–%s / emulator)" % (c["tags"]["min_android"] or "",
                                                                               c["tags"]["max_android"] or ""))
                continue
            put("A", target, c, "free" if c["tags"]["account"] == "both" else None)
    for k in list(queues):  # keep workbook order inside each device
        queues[k].sort(key=lambda x: (x[0]["sheet_index"], x[0]["row"]))

    # ---------------- phase B: two devices
    multi = [c for c in sel if c["tags"]["multi"]]
    if multi:
        # sync between two devices needs the same Google account on both
        pair = []
        for d1 in google:
            mates = [d2 for d2 in google if d2 is not d1 and set(d1["google_accounts"]) & set(d2["google_accounts"])]
            if mates:
                pair = [d1, mates[0]]
                break
        if len(pair) < 2:
            for c in multi:
                note(c, "Cần 2 thiết bị đăng nhập CÙNG tài khoản Google")
        else:
            for c in multi:
                queues[("B", pair[0]["serial"] + "+" + pair[1]["serial"])].append((c, None))

    # ---------------- phase C / D
    for c in sel:
        t = c["tags"]
        if t["multi"]:
            continue
        if t["purchase"]:
            if purchaser and cfg.get("allow_purchase"):
                put("E", purchaser, c)
            else:
                note(c, "Mua IAP: %s" % ("chưa cho phép mua (allow_purchase=false)" if purchaser
                                          else "không có máy có tài khoản Google + Play Store"))
        elif t["account"] in ("premium", "both"):
            if not premium_devs:
                note(c, "Cần tài khoản premium nhưng không có máy có tài khoản Google")
                continue
            part = "premium" if t["account"] == "both" else None
            if matrix_all and (mprio is None or c["priority"] in mprio):
                for d in premium_devs:
                    put("D", d, c, part)
            else:
                ok = [d for d in premium_devs if compatible(c, d)]
                if ok:
                    put("D", min(ok, key=lambda x: load[x["serial"]]), c, part)
                else:
                    note(c, "Không có thiết bị premium phù hợp")

    # first subscription purchase -> phase C; lifetime last; cancel-subscription TCs last in D
    LIFE = re.compile(r"lifetime|trọn đời|vĩnh viễn", re.I)
    CANCEL = re.compile(r"cancel subscription|huỷ gói|hủy gói|cancel subs|huỷ đăng ký|hủy đăng ký", re.I)
    if purchaser and queues.get(("E", purchaser["serial"])):
        e = queues[("E", purchaser["serial"])]
        e.sort(key=lambda x: bool(LIFE.search(x[0]["steps"] + x[0]["test_data"] + x[0]["precondition"])))
        queues[("C", purchaser["serial"])] = [e.pop(0)]
        if not e:
            del queues[("E", purchaser["serial"])]
    for k in [k for k in queues if k[0] == "D"]:
        queues[k].sort(key=lambda x: bool(CANCEL.search(x[0]["precondition"] + x[0]["steps"] + x[0]["title"])))

    # ---------------- write batches
    bdir = os.path.join(run, "batches")
    os.makedirs(bdir, exist_ok=True)
    # never pull batches out from under running agents; keep old batch files (results point at them)
    prev = load_json(os.path.join(run, "plan.json"), default={})
    claims = load_json(os.path.join(run, "claims.json"), default={})
    if prev and claims and not a.force:
        got = {(r.get("batch"), r["ref"], r.get("part")) for r in all_results(run)}
        live = []
        for b in prev.get("batches", []):
            if b["id"] in claims and os.path.exists(b["file"]):
                cs = load_json(b["file"])["cases"]
                if any((b["id"], c["ref"], c.get("part")) not in got for c in cs):
                    live.append(b["id"])
        if live:
            die("Run đang có batch đã giao (%s). Chờ agent xong rồi lập lại kế hoạch, hoặc --force." % ", ".join(live[:5]))
    gen = prev.get("generation", 0) + 1 if prev else 1
    gp = "" if gen == 1 else "g%d-" % gen
    if os.path.exists(os.path.join(run, "claims.json")):
        os.remove(os.path.join(run, "claims.json"))
    dev_by = {d["serial"]: d for d in devices}
    batches = []
    for (phase, key), items in sorted(queues.items()):
        size = {"B": max(2, a.batch // 2), "C": 1, "E": 1}.get(phase, a.batch)
        for i in range(0, len(items), size):
            chunk = items[i:i + size]
            bid = "%s%s-%s-%03d" % (gp, phase, key.replace("+", "_"), i // size + 1)
            serials = key.split("+")
            batches.append({"id": bid, "phase": phase, "serials": serials,
                            "envs": {s: dev_by[s]["env"] for s in serials},
                            "file": os.path.join(bdir, bid + ".json"), "n": len(chunk),
                            "est_min": round(sum(c["w"] for c, _ in chunk), 1)})
            save_json(batches[-1]["file"], {
                "id": bid, "phase": phase, "serials": serials,
                "devices": [dev_by[s] for s in serials], "run": os.path.abspath(run),
                "cases": [dict({k: c[k] for k in ("uid", "ref", "tc", "sheet", "screen", "layer", "object", "precondition",
                                                  "title", "steps", "expected", "test_data", "priority", "locator",
                                                  "rc_setup", "confidence", "note", "kind", "ref_tc")
                                if k in c},
                               tags=c["tags"], part=part, questions=c.get("questions", {})) for c, part in chunk]})
    pre_path = os.path.join(run, "results", "_unrunnable.jsonl")
    if os.path.exists(pre_path):
        os.remove(pre_path)
    for p in pre:
        append_jsonl(pre_path, p)
    save_json(os.path.join(run, "plan.json"), {
        "generation": gen, "mode": a.mode, "batch_size": a.batch, "phases": ["A", "B", "C", "D", "E"],
        "purchaser": purchaser["serial"] if purchaser else None,
        "batches": batches, "unrunnable": len(pre), "scope": vars(a)})

    # ---------------- summary
    print("Phạm vi: %d case · chế độ %s · batch %d · %d máy" % (len(sel), a.mode, a.batch, len(devices)))
    names = {"A": "song song (free)", "B": "2 máy cùng lúc", "C": "mua IAP đầu tiên", "D": "premium",
             "E": "mua IAP còn lại (chờ hết hạn gói test giữa các lần)"}
    for ph in "ABCDE":
        bs = [b for b in batches if b["phase"] == ph]
        if not bs:
            continue
        per = defaultdict(lambda: [0, 0.0])
        for b in bs:
            k = "+".join(b["serials"])
            per[k][0] += b["n"]
            per[k][1] += b["est_min"]
        wall = max(v[1] for v in per.values())
        print("Phase %s — %s: %s  (~%.1f giờ)" % (ph, names[ph], " | ".join(
            "%s: %d TC/%d batch" % (k, v[0], sum(1 for b in bs if "+".join(b["serials"]) == k))
            for k, v in per.items()), wall / 60))
    if pre:
        print("Không chạy được với thiết lập hiện tại: %d case (xem results/_unrunnable.jsonl)" % len(pre))
        why = defaultdict(int)
        for p in pre:
            why[p["why"]] += 1
        for w, n in sorted(why.items(), key=lambda x: -x[1]):
            print("   %4d  %s" % (n, w))
    tags = defaultdict(int)
    for c in sel:
        for k, v in c["tags"].items():
            if v is True:
                tags[k] += 1
    print("Nhãn: " + ", ".join("%s=%d" % kv for kv in sorted(tags.items())))


if __name__ == "__main__":
    main()
