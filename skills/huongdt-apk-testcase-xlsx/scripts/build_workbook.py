#!/usr/bin/env python3
"""Render the Fly-Note-style test-case workbook from the JSON content spec.

The model writes CONTENT (JSON); this script owns STRUCTURE — sheet order,
dashboard formulas, header rows, styles, dropdowns, hidden automation columns,
freeze panes — so every run produces the same layout.

Usage:
    python build_workbook.py <spec.json|spec_dir> <output.xlsx>
                             [--carry-results previous.xlsx] [--force]

Sheet order:
    Build Info · Coverage Matrix test case · <one sheet per module> ·
    <Project> E2e Regression · Điểm chạm IAP · Câu hỏi Dev (TBC) · Gap Figma-APK
"""
import argparse
import datetime as dt
import os
import re
import sys

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from validate_spec import QID_RE, as_text, load_spec, sheet_title, validate  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

FONT = "Times New Roman"
LAST_ROW = 2000                       # counter/dropdown ranges reach this row
RESULTS = '"Passed,Failed,Pending,N/A"'

HAIR = Side(style="hair", color="000000")
THIN = Side(style="thin", color="000000")
DOT = Side(style="dotted", color="000000")
B_HAIR = Border(left=HAIR, right=HAIR, top=HAIR, bottom=HAIR)
B_THIN = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
B_DOT = Border(left=DOT, right=DOT, top=DOT, bottom=DOT)

F_HEADER = PatternFill("solid", fgColor="6AA84F")     # module table header
F_DASH = PatternFill("solid", fgColor="93C47D")       # dashboard labels
F_HIDDEN = PatternFill("solid", fgColor="D9D9D9")     # automation columns
F_PINK = PatternFill("solid", fgColor="F4CCCC")       # E2E / questions header
F_YELLOW = PatternFill("solid", fgColor="FFF2CC")     # E2E group rows, coverage
F_GREEN_L = PatternFill("solid", fgColor="D9EAD3")    # coverage dims, IAP header
F_NOTE = PatternFill("solid", fgColor="FFFF00")

WRAP_TOP = Alignment(wrap_text=True, vertical="top")
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)

DASH_LABELS = ["Total TCs", "Passed", "Failed", "Pending", "N/A", "Remain"]
FIXED_HEADERS = ["TC ID", "Test Objects", "Precondition/ Sub Object", "Descriptions",
                 "Test_steps", "Expected Result (*)", "Test_data"]
FIXED_WIDTHS = [12, 24, 33, 41, 44, 46, 28]
HIDDEN_FIELDS = [("Priority", "priority", 12), ("Automatable", "automatable", 12), ("Locator", "locator", 30),
                 ("RC_Setup", "rc_setup", 30), ("Evidence", "evidence", 40), ("Confidence", "confidence", 14),
                 ("Dimensions", "dims", 14)]


def font(size=12, bold=False):
    return Font(name=FONT, size=size, bold=bold)


def style(cell, size=12, bold=False, fill=None, border=None, align=None):
    cell.font = font(size, bold)
    if fill:
        cell.fill = fill
    if border:
        cell.border = border
    if align:
        cell.alignment = align
    return cell


def env_short(env):
    return env.replace("Android ", "") if env.startswith("Android ") else env


# --------------------------------------------------------------------------
# module sheet
# --------------------------------------------------------------------------
class Layout:
    def __init__(self, n_envs):
        self.n = n_envs
        self.header = 4 * n_envs + 2           # 3 envs -> row 14 ; 6 envs -> row 26 (Fly Note)
        self.first = self.header + 1
        self.result_col = lambda k: 8 + 2 * k   # H, J, L …
        self.date_col = lambda k: 9 + 2 * k     # I, K, M …
        self.tester = 8 + 2 * n_envs
        self.note = 9 + 2 * n_envs
        self.hidden_start = 10 + 2 * n_envs


def steps_text(steps):
    if isinstance(steps, list):
        out = []
        for i, s in enumerate(steps, 1):
            s = str(s).strip()
            out.append(s if re.match(r"^\d+\)", s) else f"{i}) {s}")
        return "\n".join(out)
    return str(steps or "")


def description(tc):
    tag = (tc.get("tag") or "").strip("[] ").upper()
    return f"[{tag}] {tc.get('title', '').strip()}"


def build_module_sheet(wb, m, envs, tester, created):
    L = Layout(len(envs))
    ws = wb.create_sheet(sheet_title(m.get("sheet") or m.get("name")))
    tcs = m.get("testcases", [])

    # dashboard: one 3-row block per environment
    for k, env in enumerate(envs):
        top = 2 + 4 * k
        vr, pr = top + 1, top + 2
        res = get_column_letter(L.result_col(k))
        rng = f"{res}{L.first}:{res}{LAST_ROW}"
        style(ws.cell(top, 3, "Environment "), bold=True, border=B_HAIR, align=CENTER)
        style(ws.cell(top, 4, env), bold=True, border=B_HAIR, align=CENTER)
        for off, label in enumerate(DASH_LABELS):
            style(ws.cell(top, 5 + off, label), bold=True, fill=F_DASH, border=B_HAIR, align=CENTER)
        style(ws.cell(vr, 3, "Create date"), bold=True, border=B_HAIR, align=CENTER)
        c = style(ws.cell(vr, 4, created), border=B_HAIR, align=CENTER)
        c.number_format = "dd/mm/yyyy"
        style(ws.cell(vr, 5, f"=COUNTA(A{L.first}:A{LAST_ROW})"), border=B_HAIR, align=CENTER)
        for off, word in enumerate(["Passed", "Failed", "Pending", "N/A"]):
            style(ws.cell(vr, 6 + off, f'=COUNTIF({rng},"{word}")'), border=B_HAIR, align=CENTER)
        style(ws.cell(vr, 10, f"=E{vr}-F{vr}-G{vr}-H{vr}-I{vr}"), border=B_HAIR, align=CENTER)
        style(ws.cell(pr, 3, "Tester"), bold=True, border=B_HAIR, align=CENTER)
        style(ws.cell(pr, 4, tester or ""), border=B_HAIR, align=CENTER)
        style(ws.cell(pr, 5), border=B_HAIR)
        for col in range(6, 11):
            L_ = get_column_letter(col)
            pc = style(ws.cell(pr, col, f"=IFERROR({L_}{vr}/$E{vr},0)"), border=B_HAIR, align=CENTER)
            pc.number_format = "0.00%"

    # table header
    headers = list(FIXED_HEADERS)
    for env in envs:
        headers += [f"Test result ({env})", f"Executed Date ({env_short(env)})"]
    headers += ["Tester (*)", "Note"]
    for col, h in enumerate(headers, 1):
        style(ws.cell(L.header, col, h), bold=True, fill=F_HEADER, border=B_HAIR, align=CENTER)
    for off, (h, _, w) in enumerate(HIDDEN_FIELDS):
        col = L.hidden_start + off
        style(ws.cell(L.header, col, h), bold=True, fill=F_HIDDEN, border=B_HAIR, align=CENTER)
        ws.column_dimensions[get_column_letter(col)].width = w
        ws.column_dimensions[get_column_letter(col)].hidden = True

    # rows
    for i, tc in enumerate(tcs):
        r = L.first + i
        values = [tc.get("id") or f"{m['code']}-{i + 1:03d}", tc.get("object", ""), tc.get("precondition", ""),
                  description(tc), steps_text(tc.get("steps")), as_text(tc.get("expected")),
                  tc.get("test_data") if tc.get("test_data") not in (None, "") else "N/A"]
        for col, v in enumerate(values, 1):
            style(ws.cell(r, col, v), border=B_THIN, align=WRAP_TOP)
        for col in range(8, L.note):
            cell = style(ws.cell(r, col), border=B_THIN, align=WRAP_TOP)
            if col in [L.date_col(k) for k in range(len(envs))]:
                cell.number_format = "dd/mm/yyyy"
        style(ws.cell(r, L.note, tc.get("note", "")), border=B_THIN, align=WRAP_TOP)
        for off, (_, key, _) in enumerate(HIDDEN_FIELDS):
            v = tc.get(key, "")
            if isinstance(v, list):
                v = ", ".join(str(x) for x in v)
            style(ws.cell(r, L.hidden_start + off, v), border=B_THIN, align=WRAP_TOP)

    # dropdowns on result columns
    for k in range(len(envs)):
        col = get_column_letter(L.result_col(k))
        dv = DataValidation(type="list", formula1=RESULTS, allow_blank=True)
        dv.add(f"{col}{L.first}:{col}{LAST_ROW}")
        ws.add_data_validation(dv)

    for col, w in enumerate(FIXED_WIDTHS, 1):
        ws.column_dimensions[get_column_letter(col)].width = w
    for k in range(len(envs)):
        ws.column_dimensions[get_column_letter(L.result_col(k))].width = 16
        ws.column_dimensions[get_column_letter(L.date_col(k))].width = 14
    ws.column_dimensions[get_column_letter(L.tester)].width = 14
    ws.column_dimensions[get_column_letter(L.note)].width = 32
    ws.freeze_panes = ws.cell(L.first, 8)
    return ws, L


# --------------------------------------------------------------------------
# other sheets
# --------------------------------------------------------------------------
def build_info_sheet(wb, spec, stats):
    ws = wb.create_sheet("Build Info")
    bi = spec.get("build_info", {})
    rows = [
        ("Dự án", spec.get("project", "")),
        ("Package", bi.get("package", "")),
        ("Version name", bi.get("version_name", "")),
        ("Version code", bi.get("version_code", "")),
        ("Min SDK / Target SDK", f"{bi.get('min_sdk', '')} / {bi.get('target_sdk', '')}"),
        ("File APK", bi.get("apk_file", "")),
        ("APK SHA-256", bi.get("apk_sha256", "")),
        ("Figma", bi.get("figma", "")),
        ("Đã đối chiếu Figma", bi.get("figma_checked", "")),
        ("Remote Config", bi.get("remote_config", "")),
        ("Thiết bị đã chạy thật", bi.get("device_explored", "")),
        ("Môi trường test", ", ".join(spec["environments"])),
        ("Ngày sinh test case", dt.date.today().strftime("%d/%m/%Y")),
        ("Tester", spec.get("tester", "")),
        ("Sinh bởi", bi.get("generated_by", "huongdt-apk-testcase-xlsx")),
        ("Tổng số TC (module)", stats["total"]),
        ("Số TC có TBC", stats["tbc"]),
        ("Số câu hỏi Dev", len(spec.get("questions", []))),
        ("Số gap Figma-APK", len(spec.get("gaps", []))),
        ("Ghi chú", bi.get("notes", "")),
    ]
    style(ws.cell(1, 1, "Thông tin build"), size=14, bold=True)
    for i, (k, v) in enumerate(rows, start=3):
        style(ws.cell(i, 1, k), bold=True, fill=F_GREEN_L, border=B_THIN, align=WRAP_TOP)
        style(ws.cell(i, 2, v), border=B_THIN, align=WRAP_TOP)
    ws.column_dimensions["A"].width = 26
    ws.column_dimensions["B"].width = 90
    return ws


def build_coverage_sheet(wb, spec, module_sheets):
    ws = wb.create_sheet("Coverage Matrix test case", 1)
    dims = spec.get("dimensions", [])
    modules = spec["modules"]
    style(ws.cell(1, 1, "Ký hiệu "), size=15, bold=True, fill=F_YELLOW, border=B_HAIR, align=CENTER)
    style(ws.cell(1, 2, "Chi tiết"), size=15, bold=True, fill=F_PINK, border=B_HAIR, align=CENTER)
    style(ws.cell(1, 4, "Module/Screen"), size=14, bold=True, fill=F_YELLOW, border=B_HAIR, align=CENTER)
    for j, d in enumerate(dims):
        style(ws.cell(1, 5 + j, d["code"]), size=14, bold=True, fill=F_GREEN_L, border=B_HAIR, align=CENTER)
    count_col = 5 + len(dims)
    style(ws.cell(1, count_col, "Số TC"), size=14, bold=True, fill=F_GREEN_L, border=B_HAIR, align=CENTER)

    for i, d in enumerate(dims):
        style(ws.cell(2 + i, 1, d["code"]), size=13, border=B_HAIR)
        label = f"{d['code']}. {d['name']}" + (f" ({d['detail']})" if d.get("detail") else "")
        style(ws.cell(2 + i, 2, label), size=13, border=B_HAIR, align=WRAP_TOP)
    for i, m in enumerate(modules):
        r = 2 + i
        style(ws.cell(r, 4, f"{m['code']} {m.get('name', '')}"), size=14, border=B_HAIR, align=WRAP_TOP)
        cov = m.get("coverage", {})
        for j, d in enumerate(dims):
            style(ws.cell(r, 5 + j, cov.get(d["code"], "")), size=14, border=B_HAIR, align=CENTER)
        if m["code"] in module_sheets:
            sheet, L = module_sheets[m["code"]]
            ref = "'" + sheet.title.replace("'", "''") + "'"
            style(ws.cell(r, count_col, f"=COUNTA({ref}!A{L.first}:A{LAST_ROW})"), size=14, border=B_HAIR, align=CENTER)
        else:
            style(ws.cell(r, count_col, "chưa sinh"), size=11, border=B_HAIR, align=CENTER)

    r = 3 + max(len(dims), len(modules))
    style(ws.cell(r, 4, "Ký hiệu: ✓ = bắt buộc test chiều này · ✓* = chỉ test nếu app có hỗ trợ (có điều kiện) · "
                         "trống = không áp dụng / rủi ro thấp"), size=13, fill=F_NOTE, align=WRAP_TOP)
    ws.merge_cells(start_row=r, start_column=4, end_row=r, end_column=max(count_col, 10))
    r += 2
    style(ws.cell(r, 1, "Vì sao tick như vậy cho từng module"), size=13, bold=True)
    r += 1
    for m in modules:
        ticks = " ".join(f"{d}{'*' if v == '✓*' else ''}" for d, v in m.get("coverage", {}).items() if v)
        style(ws.cell(r, 1, f"{m['code']} {m.get('name', '')}"), size=13, bold=True, border=B_THIN, align=WRAP_TOP)
        style(ws.cell(r, 2, f"(✓ {ticks})\n{m.get('rationale', '')}".strip()), size=13, border=B_THIN, align=WRAP_TOP)
        r += 1

    ws.column_dimensions["A"].width = 26
    ws.column_dimensions["B"].width = 76
    ws.column_dimensions["C"].width = 3
    ws.column_dimensions["D"].width = 41
    for j in range(len(dims) + 1):
        ws.column_dimensions[get_column_letter(5 + j)].width = 7
    ws.freeze_panes = "A2"
    return ws


def build_e2e_sheet(wb, spec):
    e2e = spec.get("e2e", {})
    groups = e2e.get("groups", [])
    if not groups:
        return None
    envs = spec["environments"]
    ws = wb.create_sheet(sheet_title(e2e.get("sheet") or f"{spec.get('project', '')} E2e Regression".strip()))
    headers = ["TC ID", "Module", "Test Step", "Expected Result", "Test Data"] + envs
    for col, h in enumerate(headers, 1):
        style(ws.cell(1, col, h), size=13, bold=True, fill=F_PINK, border=B_THIN, align=CENTER)
    ref_col = len(headers) + 1
    style(ws.cell(1, ref_col, "Ref TC"), size=13, bold=True, fill=F_HIDDEN, border=B_THIN, align=CENTER)
    ws.column_dimensions[get_column_letter(ref_col)].hidden = True

    r = 2
    counters = {}
    first_env_col = 6
    last_env_col = 5 + len(envs)
    ranges = []
    for g in groups:
        style(ws.cell(r, 1, g.get("title", "")), size=13, bold=True, fill=F_YELLOW, border=B_THIN)
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=3)
        for col in range(4, ref_col + 1):
            style(ws.cell(r, col), size=13, fill=F_YELLOW, border=B_THIN)
        r += 1
        start = r
        for c in g.get("cases", []):
            mod = (c.get("ref") or "M00-").split("-")[0]
            counters[mod] = counters.get(mod, 0) + 1
            cid = c.get("id") or f"{mod}_{counters[mod]:03d}"
            vals = [cid, c.get("module", ""), c.get("step", ""), as_text(c.get("expected")), c.get("test_data", "")]
            for col, v in enumerate(vals, 1):
                style(ws.cell(r, col, v), size=13, border=B_THIN, align=WRAP_TOP)
            for col in range(first_env_col, last_env_col + 1):
                style(ws.cell(r, col), size=13, border=B_THIN, align=CENTER)
            style(ws.cell(r, ref_col, c.get("ref", "")), size=13, border=B_THIN)
            r += 1
        if r > start:
            ranges.append(f"{get_column_letter(first_env_col)}{start}:{get_column_letter(last_env_col)}{r - 1}")
    if ranges:
        dv = DataValidation(type="list", formula1=RESULTS, allow_blank=True)
        for rg in ranges:
            dv.add(rg)
        ws.add_data_validation(dv)
    for col, w in zip("ABCDE", [12, 16, 40, 46, 30]):
        ws.column_dimensions[col].width = w
    for col in range(first_env_col, last_env_col + 1):
        ws.column_dimensions[get_column_letter(col)].width = 20
    ws.freeze_panes = "E2"
    return ws


def build_iap_sheet(wb, spec):
    items = spec.get("iap_touchpoints", [])
    if not items:
        return None
    ws = wb.create_sheet("Điểm chạm IAP")
    headers = ["STT", "ĐIỂM CHẠM", "MÃ", "MÀN HÌNH / ACTIVITY", "ĐIỀU KIỆN HIỂN THỊ (RC / gói)", "TC LIÊN QUAN", "EVIDENCE"]
    for col, h in enumerate(headers, 1):
        style(ws.cell(1, col, h), size=14, bold=True, fill=F_GREEN_L, border=B_DOT, align=CENTER)
    for i, t in enumerate(items, 1):
        vals = [f"{i:03d}", t.get("touchpoint", ""), t.get("code", ""), t.get("screen", ""), t.get("condition", ""),
                ", ".join(t.get("refs", []) or []), t.get("evidence", "")]
        for col, v in enumerate(vals, 1):
            style(ws.cell(1 + i, col, v), size=14, border=B_THIN, align=CENTER if col == 1 else WRAP_TOP)
    for col, w in zip("ABCDEFG", [8, 46, 16, 34, 40, 22, 40]):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "A2"
    return ws


def build_questions_sheet(wb, spec, refs_by_q):
    qs = spec.get("questions", [])
    ws = wb.create_sheet("Câu hỏi Dev (TBC)")
    headers = ["Q-ID", "Module", "Câu hỏi", "Ngữ cảnh / Evidence", "Hỏi ai", "TC liên quan", "Trả lời", "Trạng thái"]
    for col, h in enumerate(headers, 1):
        style(ws.cell(1, col, h), size=12, bold=True, fill=F_PINK, border=B_THIN, align=CENTER)
    for i, q in enumerate(qs, 2):
        vals = [q.get("id", ""), q.get("module", ""), q.get("question", ""), q.get("context", ""),
                q.get("owner", "Dev"), ", ".join(refs_by_q.get(q.get("id"), [])), q.get("answer", ""),
                q.get("status", "Open")]
        for col, v in enumerate(vals, 1):
            style(ws.cell(i, col, v), border=B_THIN, align=WRAP_TOP)
    if qs:
        dv = DataValidation(type="list", formula1='"Open,Answered,Closed"', allow_blank=True)
        dv.add(f"H2:H{len(qs) + 200}")
        ws.add_data_validation(dv)
    for col, w in zip("ABCDEFGH", [12, 10, 60, 50, 12, 24, 40, 12]):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "A2"
    return ws


def build_gap_sheet(wb, spec):
    gaps = spec.get("gaps", [])
    ws = wb.create_sheet("Gap Figma-APK")
    headers = ["#", "Module", "Màn hình", "Loại lệch", "Figma", "APK thực tế", "TC liên quan", "Đề xuất / Hỏi ai", "Trạng thái"]
    for col, h in enumerate(headers, 1):
        style(ws.cell(1, col, h), bold=True, fill=F_PINK, border=B_THIN, align=CENTER)
    for i, g in enumerate(gaps, 1):
        vals = [i, g.get("module", ""), g.get("screen", ""), g.get("type", ""), g.get("figma", ""), g.get("apk", ""),
                ", ".join(g.get("refs", []) or []), g.get("suggestion", ""), g.get("status", "Open")]
        for col, v in enumerate(vals, 1):
            style(ws.cell(1 + i, col, v), border=B_THIN, align=WRAP_TOP)
    dv = DataValidation(type="list", formula1='"Text,Layout,Flow,Thiếu màn trên APK,Thừa màn so với Figma,Asset/Icon,Khác"',
                        allow_blank=True)
    dv.add(f"D2:D{len(gaps) + 200}")
    ws.add_data_validation(dv)
    for col, w in zip("ABCDEFGHI", [6, 10, 24, 18, 40, 40, 20, 36, 12]):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "A2"
    return ws


# --------------------------------------------------------------------------
# carry results from a previous build (same TC ID + same description)
# --------------------------------------------------------------------------
def carry_results(prev_path, wb, module_sheets):
    old = openpyxl.load_workbook(prev_path)
    carried = 0
    for code, (ws, L) in module_sheets.items():
        if ws.title not in old.sheetnames:
            continue
        ows = old[ws.title]
        hr = next((r for r in range(1, 80) if str(ows.cell(r, 1).value or "").strip() == "TC ID"), None)
        if not hr:
            continue
        ohead = {str(ows.cell(hr, c).value or "").strip(): c for c in range(1, ows.max_column + 1)}
        orows = {}
        for r in range(hr + 1, ows.max_row + 1):
            tid = ows.cell(r, 1).value
            if tid:
                orows[str(tid).strip()] = r
        nhead = {str(ws.cell(L.header, c).value or "").strip(): c for c in range(1, L.note + 1)}
        copy_cols = [h for h in nhead if h.startswith(("Test result", "Executed Date")) or h in ("Tester (*)", "Note")]
        for r in range(L.first, ws.max_row + 1):
            tid = ws.cell(r, 1).value
            orow = orows.get(str(tid).strip()) if tid else None
            if not orow:
                continue
            if str(ows.cell(orow, ohead.get("Descriptions", 4)).value or "").strip() != str(ws.cell(r, 4).value or "").strip():
                continue
            copied = False
            for h in copy_cols:
                oc = ohead.get(h)
                if oc is None:
                    continue
                v = ows.cell(orow, oc).value
                if v in (None, ""):
                    continue
                if h == "Note" and ws.cell(r, nhead[h]).value:
                    continue
                ws.cell(r, nhead[h]).value = v
                copied = True
            carried += copied
    return carried


# --------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("output_xlsx")
    ap.add_argument("--carry-results", help="previous workbook: copy results for unchanged TCs")
    ap.add_argument("--force", action="store_true", help="build even when the validator reports errors")
    ap.add_argument("--apk", help="extract_apk.py output dir (same evidence checks as validate_spec.py --apk)")
    args = ap.parse_args()

    spec, _ = load_spec(args.spec)
    errors, warnings, _ = validate(spec, args.apk)
    if errors and not args.force:
        for e in errors:
            print("ERROR  ", e)
        sys.exit(f"\n{len(errors)} lỗi — sửa spec (chạy validate_spec.py) rồi build lại, hoặc --force.")

    envs = spec["environments"]
    created = dt.date.today()
    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    refs_by_q = {}
    tbc = total = 0
    for m in spec["modules"]:
        for i, tc in enumerate(m.get("testcases", [])):
            tc.setdefault("id", f"{m['code']}-{i + 1:03d}")
            total += 1
            blob = as_text(tc.get("expected")) + " " + as_text(tc.get("steps")) + " " + as_text(tc.get("note"))
            if "TBC" in blob:
                tbc += 1
            for q in set(QID_RE.findall(blob)):
                refs_by_q.setdefault(q, []).append(tc["id"])

    build_info_sheet(wb, spec, {"total": total, "tbc": tbc})
    module_sheets = {}
    for m in spec["modules"]:
        if m.get("planned_only"):
            continue          # listed in Coverage Matrix only (partial run)
        module_sheets[m["code"]] = build_module_sheet(wb, m, envs, spec.get("tester", ""), created)
    build_coverage_sheet(wb, spec, module_sheets)       # inserted at index 1 (after Build Info)
    build_e2e_sheet(wb, spec)
    build_iap_sheet(wb, spec)
    build_questions_sheet(wb, spec, refs_by_q)
    build_gap_sheet(wb, spec)

    if args.carry_results:
        n = carry_results(args.carry_results, wb, module_sheets)
        print(f"carry-results: giữ kết quả cho {n} TC không đổi")

    wb.save(args.output_xlsx)
    print(f"OK: {args.output_xlsx}")
    print(f"    sheets={wb.sheetnames}")
    print(f"    modules={len(spec['modules'])} TCs={total} TBC={tbc} questions={len(spec.get('questions', []))} "
          f"gaps={len(spec.get('gaps', []))} warnings={len(warnings)}")


if __name__ == "__main__":
    main()
