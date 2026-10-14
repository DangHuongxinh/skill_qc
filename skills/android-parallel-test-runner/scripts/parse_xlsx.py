#!/usr/bin/env python3
"""Read a test-case workbook into cases.json.

Works with the team template ("Mẫu viết TCs.xlsx" / huongdt-apk-testcase-xlsx output):
header row with "TC ID … Expected Result … Test result (<env>) / Executed Date (<env>) …
Tester … Note/ Bug ID" plus optional hidden automation columns (Ref ID, Layer, Priority,
Automatable, Locator, RC_Setup, Confidence…). Also reads an E2E sheet whose result
columns are named after the environments. Sheets without a "TC ID" header are skipped.

    scripts/py parse_xlsx.py <testcases.xlsx> <out/cases.json>

Each case gets a stable `uid` = "<sheet index>:<row>" used by plan/record/merge.
"""
import argparse
import os
import re
import sys

import openpyxl

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import RESULTS, norm, save_json  # noqa: E402

LAYERS = {"ui/ux", "flow (navigation)", "flow", "function", "integration", "edge case"}
HIDDEN = {"ref id": "ref", "layer": "layer", "test_data": "test_data", "priority": "priority",
          "automatable": "automatable", "locator": "locator", "rc_setup": "rc_setup",
          "evidence": "evidence", "confidence": "confidence", "dimensions": "dims"}
QID_RE = re.compile(r"Q-[A-Z0-9]+-\d+")


def find_header(ws, max_scan=40):
    for r in range(1, min(ws.max_row, max_scan) + 1):
        vals = [norm(c.value).lower() for c in ws[r]]
        if "tc id" in vals and any(v.startswith("expected") for v in vals):
            return r, vals
    return None, None


def map_columns(vals, env_names):
    col = {"results": {}, "dates": {}}
    for i, v in enumerate(vals, start=1):
        if not v:
            continue
        m = re.match(r"(test result|executed date)\s*\((.+)\)", v)
        if m:
            key = "results" if m.group(1) == "test result" else "dates"
            col[key][m.group(2).strip()] = i
            continue
        if v == "tc id":
            col["tc_id"] = i
        elif v.startswith("test object") or v == "module":
            col.setdefault("object", i)
        elif v.startswith("precondition"):
            col["precondition"] = i
        elif v.startswith("description"):
            col["title"] = i
        elif v in ("steps", "test step", "test steps"):
            col["steps"] = i
        elif v.startswith("expected"):
            col["expected"] = i
        elif v.startswith("tester"):
            col["tester"] = i
        elif v.startswith("note"):
            col["note"] = i
        elif v == "test data":
            col["test_data"] = i
        elif v == "ref tc":
            col["ref_tc"] = i
        elif v in HIDDEN:
            col[HIDDEN[v]] = i
    # headers were lower-cased for matching: give result/date columns the real environment names
    canon = {e.lower(): e for e in env_names}
    for key in ("results", "dates"):
        col[key] = {canon.get(k, k): v for k, v in col[key].items()}
    # E2E style: result columns named exactly like an environment ("Android 16")
    if not col["results"]:
        for i, v in enumerate(vals, start=1):
            for e in env_names:
                if v == e.lower():
                    col["results"][e] = i
    return col


def read_envs(wb):
    """Environment names from the epic dashboards ("Environment " | <name>)."""
    envs = []
    for ws in wb.worksheets:
        for r in range(1, 14):
            for c in range(1, 12):
                if norm(ws.cell(r, c).value).lower() == "environment":
                    e = norm(ws.cell(r, c + 1).value)
                    if e and e not in envs:
                        envs.append(e)
        if envs:
            break
    return envs


def read_questions(wb):
    qs = {}
    for ws in wb.worksheets:
        head = [norm(c.value).lower() for c in ws[1]]
        if head and head[0] == "q-id":
            qcol = next((i for i, v in enumerate(head) if v.startswith("câu hỏi")), 2)
            acol = next((i for i, v in enumerate(head) if v.startswith("trả lời")), None)
            for row in ws.iter_rows(min_row=2, values_only=True):
                if row and row[0]:
                    qs[str(row[0]).strip()] = {
                        "question": norm(row[qcol]),
                        "answer": norm(row[acol]) if acol is not None and len(row) > acol else ""}
    return qs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("xlsx")
    ap.add_argument("out")
    a = ap.parse_args()

    wb = openpyxl.load_workbook(a.xlsx)
    envs = read_envs(wb)
    questions = read_questions(wb)
    cases, sheets = [], []
    for si, ws in enumerate(wb.worksheets):
        hr, vals = find_header(ws)
        if not hr:
            continue
        col = map_columns(vals, envs)
        if "expected" not in col:
            continue
        is_e2e = "title" not in col  # E2E sheet: Module · Test Step · Expected · <env>… · Ref TC
        if "steps" not in col:
            col["steps"] = next((i for i, v in enumerate(vals, 1) if "step" in v), None)
        screen, layer, group, n = "", "", "", 0
        count = 0
        for r in range(hr + 1, ws.max_row + 1):
            cell = lambda k: ws.cell(r, col[k]).value if k in col and col[k] else None  # noqa: E731
            title = norm(cell("title")) if not is_e2e else norm(cell("steps"))
            b = norm(ws.cell(r, 2).value)
            a_val = norm(ws.cell(r, 1).value)
            if not title:
                # group rows: screen row (B filled), layer row (B in LAYERS), E2E group (A only)
                if is_e2e and a_val:
                    group = a_val
                elif b.lower() in LAYERS:
                    layer = b
                elif b:
                    screen, layer = b, ""
                continue
            count += 1
            n += 1
            tc_label = a_val if (a_val and not a_val.startswith("=")) else "TC-%d" % count
            exp = str(cell("expected") or "").strip()
            steps = str(cell("steps") or "").strip()
            pre = str(cell("precondition") or "").strip()
            c = {
                "uid": "%d:%d" % (si, r), "sheet": ws.title, "sheet_index": si, "row": r,
                "tc": tc_label, "ref": norm(cell("ref")) or tc_label,
                "kind": "e2e" if is_e2e else "tc",
                "screen": group if is_e2e else screen, "layer": norm(cell("layer")) or layer,
                "object": norm(cell("object")), "precondition": pre,
                "title": norm(cell("title")) if not is_e2e else norm(cell("object")),
                "steps": steps, "expected": exp,
                "test_data": norm(cell("test_data")), "priority": norm(cell("priority")),
                "automatable": norm(cell("automatable")), "locator": norm(cell("locator")),
                "rc_setup": norm(cell("rc_setup")), "confidence": norm(cell("confidence")),
                "note": norm(cell("note")), "ref_tc": norm(cell("ref_tc")),
                "results": {e: norm(ws.cell(r, ci).value) for e, ci in col["results"].items()},
            }
            qids = sorted(set(QID_RE.findall(pre + steps + exp)))
            if qids:
                c["questions"] = {q: questions.get(q, {}) for q in qids}
            cases.append(c)
        sheets.append({"index": si, "name": ws.title, "header_row": hr, "kind": "e2e" if is_e2e else "tc",
                       "count": n, "result_cols": col["results"], "date_cols": col["dates"],
                       "tester_col": col.get("tester"), "note_col": col.get("note")})

    save_json(a.out, {"xlsx": os.path.abspath(a.xlsx), "environments": envs,
                      "result_values": list(RESULTS), "sheets": sheets, "cases": cases})
    print("Môi trường: %s" % (", ".join(envs) or "(không thấy dashboard)"))
    for s in sheets:
        done = sum(1 for c in cases if c["sheet"] == s["name"] and any(c["results"].values()))
        print("  %-36s %4d TC  (%s)%s" % (s["name"], s["count"], s["kind"],
                                          "  · đã có kết quả: %d" % done if done else ""))
    print("Tổng: %d case → %s" % (len(cases), a.out))


if __name__ == "__main__":
    main()
