#!/usr/bin/env python3
"""Write the run's results into a COPY of the workbook, plus a report.

    scripts/py merge.py --run <run_dir> [--xlsx original.xlsx] [--out result.xlsx] [--tester NAME]

- Test result (<env>) ← Passed/Failed/Pending/N/A of the device that ran it (its environment column)
- Executed Date (<env>) ← date of the run;  Tester ← config tester;  Note/ Bug ID ← appended line
  "[Auto <dd/mm> <model>] <status>: <note> | Thực tế: <observed> | Bug: <bug>" (existing notes are kept)
- E2E sheet: only the environment result column.
- Several attempts for the same TC + environment: the latest wins. A TC split into a free part and
  a premium part: Failed if any part failed, Pending if any part pending/missing, else Passed.
Also writes <run>/report.md and <run>/results.csv. The original workbook is never modified.
"""
import argparse
import csv
import datetime as dt
import os
import sys
from collections import Counter, defaultdict

import openpyxl

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import all_results, load_json, read_jsonl  # noqa: E402


def combine(parts, expected_parts):
    st = [p["status"] for p in parts]
    if "Failed" in st:
        return "Failed"
    if "Pending" in st or len(parts) < expected_parts:
        return "Pending"
    if all(s == "N/A" for s in st):
        return "N/A"
    return "Passed" if all(s in ("Passed", "N/A") for s in st) else "Pending"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--xlsx")
    ap.add_argument("--out")
    ap.add_argument("--tester")
    a = ap.parse_args()

    run = a.run
    cases_doc = load_json(os.path.join(run, "cases.json"))
    cfg = load_json(os.path.join(run, "config.json"), default={})
    devs = {d["serial"]: d for d in load_json(os.path.join(run, "devices.json"))["devices"]}
    src = a.xlsx or cases_doc["xlsx"]
    stamp = dt.datetime.now()
    out = a.out or os.path.join(run, os.path.splitext(os.path.basename(src))[0] + "_RESULT_%s.xlsx" % stamp.strftime("%Y%m%d-%H%M"))
    tester = a.tester or cfg.get("tester") or "Auto"
    cases = {c["uid"]: c for c in cases_doc["cases"]}
    sheets = {s["index"]: s for s in cases_doc["sheets"]}

    # parts expected per uid (free+premium split) from the plan's batches
    parts_expected = defaultdict(set)
    plan = load_json(os.path.join(run, "plan.json"), default={"batches": []})
    for b in plan["batches"]:
        for c in load_json(b["file"])["cases"]:
            parts_expected[c["uid"]].add(c.get("part"))

    latest = {}
    for r in all_results(run):
        latest[(r["uid"], r["env"], r.get("part"))] = r
    grouped = defaultdict(list)
    for (uid, env, _part), r in latest.items():
        grouped[(uid, env)].append(r)

    wb = openpyxl.load_workbook(src)
    ws_by_index = {i: ws for i, ws in enumerate(wb.worksheets)}
    written = 0
    final = []
    for (uid, env), rs in sorted(grouped.items()):
        c = cases.get(uid)
        if not c or env is None:
            continue
        sh = sheets[c["sheet_index"]]
        ws = ws_by_index[c["sheet_index"]]
        status = combine(rs, max(1, len(parts_expected.get(uid, {None}))))
        rs.sort(key=lambda r: r["at"])
        last = rs[-1]
        rc = sh["result_cols"].get(env)
        if not rc:
            continue
        ws.cell(c["row"], rc).value = status
        dc = sh["date_cols"].get(env)
        if dc:
            ws.cell(c["row"], dc).value = dt.datetime.strptime(last["at"][:10], "%Y-%m-%d")
            ws.cell(c["row"], dc).number_format = "dd/mm/yyyy"
        if sh.get("tester_col"):
            ws.cell(c["row"], sh["tester_col"]).value = tester
        if sh.get("note_col") and status != "Passed":
            bits = []
            for r in rs:
                seg = r["status"] + ((" (" + r["part"] + ")") if r.get("part") else "")
                if r["note"]:
                    seg += ": " + r["note"]
                if r.get("observed"):
                    seg += " | Thực tế: " + r["observed"]
                if r.get("bug"):
                    seg += " | Bug: " + r["bug"]
                bits.append(seg.strip())
            line = "[Auto %s %s] %s" % (last["at"][8:10] + "/" + last["at"][5:7],
                                        devs.get(last["serial"], {}).get("model", last["serial"]), " ‖ ".join(bits))
            cell = ws.cell(c["row"], sh["note_col"])
            cell.value = ((str(cell.value).rstrip() + "\n") if cell.value else "") + line
        written += 1
        final.append((c, env, status, rs))

    # allow the tester name in the Tester dropdown
    for ws in wb.worksheets:
        for dv in ws.data_validations.dataValidation:
            f = dv.formula1 or ""
            if f.startswith('"') and "Passed" not in f and tester not in f and len(f) + len(tester) < 250:
                dv.formula1 = f[:-1] + "," + tester + '"'
    wb.save(out)

    # ---------------- results.csv
    with open(os.path.join(run, "results.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["Sheet", "TC", "Ref", "Môi trường", "Thiết bị", "Kết quả", "Ghi chú", "Thực tế", "Bug", "Evidence", "Lúc"])
        for c, env, status, rs in final:
            last = rs[-1]
            w.writerow([c["sheet"], c["tc"], c["ref"], env, last["serial"], status, last["note"], last["observed"],
                        last["bug"], " ".join(last["evidence"]), last["at"]])

    # ---------------- report.md
    unr = read_jsonl(os.path.join(run, "results", "_unrunnable.jsonl"))
    planned = {c["uid"] for b in plan["batches"] for c in load_json(b["file"])["cases"]}
    ran = {c["uid"] for c, *_ in final}
    by_sheet = defaultdict(Counter)
    for c, env, status, _ in final:
        by_sheet[c["sheet"]][status] += 1
    tot = Counter(s for _, _, s, _ in final)
    L = ["# Kết quả chạy test tự động", "",
         "- Workbook gốc: `%s`" % src, "- File kết quả: `%s`" % out,
         "- Thiết bị: " + "; ".join("%s (%s, Android %s → cột %s)" % (d["model"], s, d["android"], d["env"]) for s, d in devs.items()),
         "- Tester: %s · lúc %s" % (tester, stamp.strftime("%d/%m/%Y %H:%M")), "",
         "| Tổng có kết quả | Passed | Failed | Pending | N/A | Chưa chạy (trong kế hoạch) | Không chạy được |",
         "|---|---|---|---|---|---|---|",
         "| %d | %d | %d | %d | %d | %d | %d |" % (len(final), tot["Passed"], tot["Failed"], tot["Pending"], tot["N/A"],
                                                 len(planned - ran), len(unr)), "",
         "## Theo sheet", "", "| Sheet | Passed | Failed | Pending | N/A |", "|---|---|---|---|---|"]
    for s, cn in by_sheet.items():
        L.append("| %s | %d | %d | %d | %d |" % (s, cn["Passed"], cn["Failed"], cn["Pending"], cn["N/A"]))
    L += ["", "## Failed — cần tạo bug", ""]
    for c, env, status, rs in final:
        if status == "Failed":
            r = [x for x in rs if x["status"] == "Failed"][-1]
            L.append("- **%s %s** (%s · %s) %s  \n  Thực tế: %s  \n  %s  \n  Evidence: %s" % (
                c["sheet"].split()[0], c["ref"], env, r["serial"], c["title"], r["observed"],
                ("Bug: " + r["bug"]) if r["bug"] else "", ", ".join("`%s`" % e for e in r["evidence"])))
    reasons = Counter()
    for c, env, status, rs in final:
        if status == "Pending":
            r = [x for x in rs if x["status"] == "Pending"] or rs
            reasons[(r[-1]["note"].split(":")[0] or "?")] += 1
    L += ["", "## Pending theo lý do", ""] + ["- %s: %d" % kv for kv in reasons.most_common()]
    L += ["", "## TBC — hành vi thực tế đã quan sát (gửi Dev cùng sheet Câu hỏi Dev)", ""]
    for c, env, status, rs in final:
        for r in rs:
            if r["note"].upper().startswith("TBC:"):
                L.append("- %s (%s): %s%s" % (c["ref"], env, r["note"][4:].strip(),
                                               (" — thực tế: " + r["observed"]) if r["observed"] else ""))
    if unr:
        L += ["", "## Không chạy được với thiết lập hiện tại", ""]
        for why, n in Counter(u["why"] for u in unr).most_common():
            L.append("- %s: %d (%s)" % (why, n, ", ".join(u["ref"] for u in unr if u["why"] == why)[:300]))
    with open(os.path.join(run, "report.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print("Ghi %d kết quả → %s\nBáo cáo: %s\nCSV: %s" % (written, out, os.path.join(run, "report.md"),
                                                       os.path.join(run, "results.csv")))
    print("Passed %d · Failed %d · Pending %d · N/A %d · chưa chạy %d · không chạy được %d"
          % (tot["Passed"], tot["Failed"], tot["Pending"], tot["N/A"], len(planned - ran), len(unr)))


if __name__ == "__main__":
    main()
