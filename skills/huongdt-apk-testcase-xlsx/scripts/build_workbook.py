#!/usr/bin/env python3
"""Render the test-case workbook from the JSON content spec, following the team
template "Mẫu viết TCs.xlsx".

The model writes CONTENT (JSON); this script owns STRUCTURE — sheet order,
dashboard formulas, header rows, screen/layer section rows, styles, dropdowns,
hidden automation columns — so every run produces the same layout.

Usage:
    python build_workbook.py <spec.json|spec_dir> <output.xlsx>
                             [--carry-results previous.xlsx] [--apk <dir>] [--force]

Sheet order:
    Build Info · Coverage Matrix test case · <one sheet per epic/module> ·
    <Project> E2e Regression · Điểm chạm IAP · Câu hỏi Dev (TBC) ·
    Rủi ro sản phẩm · Độ phủ kỹ thuật · Phạm vi hồi quy · Môi trường & Dữ liệu · Test Charter
    (the last five only when the spec has the data)

Epic sheet (template layout, 3 environments):
    rows 2-4 / 6-8 / 10-12   dashboard per environment (cols D..K)
    row 15                   header  A TC ID · B Test Objects · C Precondition/ Sub Object ·
                             D Descriptions · E Steps · F Expected Result (*) ·
                             G/H, I/J, K/L Test result + Executed Date per env ·
                             M Tester (*) · N Note/ Bug ID   (+ hidden automation columns)
    row 16…                  per screen: screen row, then the five layer rows in order
                             UI/UX → Flow (Navigation) → Function → Integration → Edge case,
                             each followed by its TCs. TC ID is the template formula
                             =IF(D="","","TC-"&COUNTA(...)), so QA can insert rows freely.
"""
import argparse
import datetime as dt
import os
import re
import sys

import openpyxl
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import istqb_checks as iq  # noqa: E402
import mobile_checks as mob  # noqa: E402
from validate_spec import (LAYER_LABELS, LAYERS, QID_RE, as_text, layers_na, load_spec,  # noqa: E402
                           figma_target, norm_layer, screen_order, sheet_title, validate)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

FONT = "Times New Roman"
LAST_ROW = 2000                       # counter/dropdown ranges reach this row
RESULTS = '"Passed,Failed,Pending,N/A"'
RESTORE = "Khôi phục sau test:"
NO_FRAME = "Chưa có frame Figma"

THIN = Side(style="thin", color="000000")
DOT = Side(style="dotted", color="000000")
B_THIN = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
B_DOT = Border(left=DOT, right=DOT, top=DOT, bottom=DOT)
B_SECTION = Border(top=THIN, bottom=THIN)

F_HEADER = PatternFill("solid", fgColor="6AA84F")     # table header + screen rows (template header green)
F_SECTION = PatternFill("solid", fgColor="93C47D")    # layer rows + dashboard labels (template section green)
F_WHITE = PatternFill("solid", fgColor="FFFFFF")
F_HIDDEN = PatternFill("solid", fgColor="D9D9D9")     # automation columns
F_PINK = PatternFill("solid", fgColor="F4CCCC")       # E2E / questions header
F_YELLOW = PatternFill("solid", fgColor="FFF2CC")     # E2E group rows, coverage
F_GREEN_L = PatternFill("solid", fgColor="D9EAD3")    # coverage dims, IAP header
F_NOTE = PatternFill("solid", fgColor="FFFF00")

CENTER = Alignment(horizontal="center", wrap_text=True)
WRAP = Alignment(wrap_text=True)
WRAP_TOP = Alignment(wrap_text=True, vertical="top")
NOWRAP = Alignment(wrap_text=False)
CENTER_V = Alignment(horizontal="center", vertical="center", wrap_text=True)

DASH_LABELS = ["Total TCs", "Passed", "Failed", "Pending", "N/A", "Remain"]
FIXED_HEADERS = ["TC ID", "Test Objects", "Precondition/ Sub Object", "Descriptions", "Steps", "Expected Result (*)"]
FIXED_WIDTHS = [10, 19.1, 26, 38, 40, 42]
HIDDEN_FIELDS = [("Ref ID", "id", 10), ("Layer", "layer", 12), ("Test_data", "test_data", 24),
                 ("Priority", "priority", 12), ("Automatable", "automatable", 12), ("Locator", "locator", 30),
                 ("RC_Setup", "rc_setup", 30), ("Evidence", "evidence", 40), ("Confidence", "confidence", 14),
                 ("Dimensions", "dims", 14), ("Risks", "risks", 16), ("Oracle", "oracle", 18),
                 ("Technique", "_technique", 24), ("Coverage_Items", "_items", 28),
                 ("Postcondition", "postcondition", 30)]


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


# --------------------------------------------------------------------------
# epic sheet (template layout)
# --------------------------------------------------------------------------
class Layout:
    def __init__(self, n_envs):
        self.n = n_envs
        self.header = 4 * n_envs + 3           # 3 envs -> row 15 (template)
        self.first = self.header + 1
        self.result_col = lambda k: 7 + 2 * k   # G, I, K …
        self.date_col = lambda k: 8 + 2 * k     # H, J, L …
        self.tester = 7 + 2 * n_envs            # M
        self.note = 8 + 2 * n_envs              # N
        self.hidden_start = 9 + 2 * n_envs


def steps_text(steps, test_data=None, postcondition=None):
    if isinstance(steps, list):
        out = []
        for i, s in enumerate(steps, 1):
            s = str(s).strip()
            out.append(s if re.match(r"^\d+\)", s) else f"{i}) {s}")
        text = "\n".join(out)
    else:
        text = str(steps or "")
    td = str(test_data or "").strip()
    if td and td.upper() != "N/A":
        text += f"\nDữ liệu test: {td}"       # template has no Test_data column
    post = postcondition if isinstance(postcondition, list) else [postcondition]
    post = "; ".join(str(p).strip() for p in post if str(p or "").strip())
    if post:
        text += f"\n{RESTORE} {post}"         # nor a Postcondition column
    return text


def dashboard(ws, L, envs, tester, created):
    """One 3-row block per environment at rows 2/6/10…, columns D..K (template)."""
    for k, env in enumerate(envs):
        top = 2 + 4 * k
        vr, pr = top + 1, top + 2
        res = get_column_letter(L.result_col(k))
        rng = f"${res}${L.first}:${res}${LAST_ROW}"
        style(ws.cell(top, 4, "Environment "), bold=True, border=B_THIN, align=CENTER)
        style(ws.cell(top, 5, env), bold=True, border=B_THIN, align=CENTER)
        for off, label in enumerate(DASH_LABELS):
            style(ws.cell(top, 6 + off, label), bold=True, fill=F_SECTION, border=B_THIN, align=CENTER)
        style(ws.cell(vr, 4, "Create date"), bold=True, fill=F_WHITE, border=B_THIN, align=CENTER)
        c = style(ws.cell(vr, 5, created), fill=F_WHITE, border=B_THIN, align=CENTER)
        c.number_format = "mm-dd-yy"       # built-in date format 14: shown in the viewer's locale
        style(ws.cell(vr, 6, f'=COUNTIF($A${L.first}:$A${LAST_ROW},"TC-*")'), fill=F_WHITE, border=B_THIN, align=CENTER)
        for off, word in enumerate(["Passed", "Failed", "Pending", "N/A"]):
            style(ws.cell(vr, 7 + off, f'=COUNTIF({rng},"{word}")'), fill=F_WHITE, border=B_THIN, align=CENTER)
        style(ws.cell(vr, 11, f"=F{vr}-G{vr}-H{vr}-I{vr}-J{vr}"), fill=F_WHITE, border=B_THIN, align=CENTER)
        style(ws.cell(pr, 4, "Tester"), bold=True, border=B_THIN, align=CENTER)
        style(ws.cell(pr, 5, tester or ""), bold=True, fill=F_WHITE, border=B_THIN, align=CENTER)
        style(ws.cell(pr, 6), fill=F_WHITE, border=B_THIN)
        for col in range(7, 12):
            col_l = get_column_letter(col)
            pc = style(ws.cell(pr, col, f"=IFERROR({col_l}{vr}/$F{vr},0)"), fill=F_WHITE, border=B_THIN, align=CENTER)
            pc.number_format = "0.00%"


def section_row(ws, r, last_col, label, fill, bold, extra=None):
    for col in range(1, last_col + 1):
        style(ws.cell(r, col), bold=bold, fill=fill, border=B_SECTION, align=NOWRAP)
    ws.cell(r, 1).border = Border(left=THIN, top=THIN, bottom=THIN)
    ws.cell(r, last_col).border = Border(right=THIN, top=THIN, bottom=THIN)
    ws.cell(r, 2).value = label
    if extra:
        ws.cell(r, 3).value = extra          # N/A reason — column C so it is never counted as a TC


def write_expected(cell, tc, layer):
    if layer != "UI/UX":
        cell.value = as_text(tc.get("expected"))
        style(cell, fill=F_WHITE, border=B_THIN, align=WRAP)
        return
    target = figma_target(tc.get("figma_url"))
    if target:
        cell.value = "Mở Figma"
        cell.hyperlink = target
        style(cell, fill=F_WHITE, border=B_THIN, align=CENTER_V)
        cell.font = Font(name=FONT, size=12, color="FF1155CC", underline="single")
    else:
        cell.value = NO_FRAME
        style(cell, fill=F_YELLOW, border=B_THIN, align=CENTER_V)
        cell.comment = Comment(str(tc.get("figma_missing") or "Chưa xác minh được liên kết."), "QA")


def build_module_sheet(wb, m, envs, tester, testers, created):
    L = Layout(len(envs))
    ws = wb.create_sheet(sheet_title(m.get("sheet") or m.get("name")))
    last_vis = L.note
    dashboard(ws, L, envs, tester, created)

    # table header
    headers = list(FIXED_HEADERS)
    for env in envs:
        headers += [f"Test result ({env})", f"Executed Date ({env})"]
    headers += ["Tester (*)", "Note/ Bug ID"]
    for col, h in enumerate(headers, 1):
        style(ws.cell(L.header, col, h), bold=True, fill=F_HEADER, border=B_THIN, align=CENTER)
    for off, (h, _, w) in enumerate(HIDDEN_FIELDS):
        col = L.hidden_start + off
        style(ws.cell(L.header, col, h), bold=True, fill=F_HIDDEN, border=B_THIN, align=CENTER)
        ws.column_dimensions[get_column_letter(col)].width = w
        ws.column_dimensions[get_column_letter(col)].hidden = True

    # rows: screen → 5 layers → TCs
    tcs = m.get("testcases", [])
    na = layers_na(m)
    display = {}          # Mxx-nnn → "TC-n" as shown in column A
    r, n = L.first, 0
    first_d = f"$D${L.first}"
    for screen in screen_order(m):
        own = [tc for tc in tcs if (tc.get("screen") or "").strip() == screen]
        if not own:
            continue
        section_row(ws, r, last_vis, screen, F_HEADER, True)
        r += 1
        for layer in LAYERS:
            rows = [tc for tc in own if norm_layer(tc.get("layer")) == layer]
            reason = str(na.get(screen, {}).get(layer, "")).strip()
            extra = None if rows else (f"N/A — {reason}" if reason else "Chưa có TC")
            section_row(ws, r, last_vis, LAYER_LABELS[layer], F_SECTION, False, extra)
            r += 1
            for tc in rows:
                n += 1
                display[tc["id"]] = f"TC-{n}"
                style(ws.cell(r, 1, f'=IF(D{r}="","","TC-"&COUNTA({first_d}:$D{r}))'), border=B_THIN, align=CENTER)
                vals = [(tc.get("object", ""), CENTER), (tc.get("precondition", ""), WRAP),
                        (tc.get("title", "").strip(), WRAP), (steps_text(tc.get("steps"), tc.get("test_data"), tc.get("postcondition")), WRAP)]
                for col, (v, al) in enumerate(vals, 2):
                    style(ws.cell(r, col, v), fill=F_WHITE, border=B_THIN, align=al)
                write_expected(ws.cell(r, 6), tc, layer)
                for col in range(7, L.note):
                    cell = style(ws.cell(r, col), border=B_THIN, align=CENTER)
                    if col in [L.date_col(k) for k in range(len(envs))]:
                        cell.number_format = "mm-dd-yy"
                style(ws.cell(r, L.note, tc.get("note", "")), border=B_THIN, align=WRAP)
                for off, (_, key, _) in enumerate(HIDDEN_FIELDS):
                    v = tc.get(key, "")
                    if key == "layer":
                        v = norm_layer(v) or v
                    if isinstance(v, list):
                        v = ", ".join(str(x) for x in v)
                    style(ws.cell(r, L.hidden_start + off, v), border=B_THIN, align=WRAP_TOP)
                r += 1

    # dropdowns: result columns + tester
    for k in range(len(envs)):
        col = get_column_letter(L.result_col(k))
        dv = DataValidation(type="list", formula1=RESULTS, allow_blank=True)
        dv.add(f"{col}{L.first}:{col}{LAST_ROW}")
        ws.add_data_validation(dv)
    names = [t for t in (testers or []) if t]
    if names:
        col = get_column_letter(L.tester)
        dv = DataValidation(type="list", formula1='"' + ",".join(names) + '"', allow_blank=True)
        dv.add(f"{col}{L.first}:{col}{LAST_ROW}")
        ws.add_data_validation(dv)

    for col, w in enumerate(FIXED_WIDTHS, 1):
        ws.column_dimensions[get_column_letter(col)].width = w
    for k in range(len(envs)):
        ws.column_dimensions[get_column_letter(L.result_col(k))].width = 15
        ws.column_dimensions[get_column_letter(L.date_col(k))].width = 15
    ws.column_dimensions[get_column_letter(L.tester)].width = 13
    ws.column_dimensions[get_column_letter(L.note)].width = 28
    return ws, L, display


# --------------------------------------------------------------------------
# other sheets
# --------------------------------------------------------------------------
def build_info_sheet(wb, spec, stats):
    ws = wb.create_sheet("Build Info")
    bi = spec.get("build_info", {})
    rows = [
        ("Dự án", spec.get("project", "")),
        ("Phạm vi lần này", bi.get("scope", "Toàn bộ app")),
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
        ("Tổng số TC (epic)", stats["total"]),
        ("Phân bổ theo lớp", stats["layers"]),
        ("Số TC có TBC", stats["tbc"]),
        ("Số câu hỏi Dev", len(spec.get("questions", []))),
        ("Rủi ro sản phẩm", stats["risks"]),
        ("Độ phủ kỹ thuật", stats["coverage"]),
        ("TC chỉ có oracle là APK", stats["apk_only"]),
        ("Danh sách mobile", stats["mobile"]),
        ("Kết quả giữ lại", stats["carried"]),
        ("Ghi chú", bi.get("notes", "")),
        ("UI/UX có link Figma", stats["figma"]),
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
    style(ws.cell(1, 1, "Ký hiệu "), size=15, bold=True, fill=F_YELLOW, border=B_THIN, align=CENTER_V)
    style(ws.cell(1, 2, "Chi tiết"), size=15, bold=True, fill=F_PINK, border=B_THIN, align=CENTER_V)
    style(ws.cell(1, 4, "Epic/Module"), size=14, bold=True, fill=F_YELLOW, border=B_THIN, align=CENTER_V)
    for j, d in enumerate(dims):
        style(ws.cell(1, 5 + j, d["code"]), size=14, bold=True, fill=F_GREEN_L, border=B_THIN, align=CENTER_V)
    count_col = 5 + len(dims)
    style(ws.cell(1, count_col, "Số TC"), size=14, bold=True, fill=F_GREEN_L, border=B_THIN, align=CENTER_V)

    for i, d in enumerate(dims):
        style(ws.cell(2 + i, 1, d["code"]), size=13, border=B_THIN)
        label = f"{d['code']}. {d['name']}" + (f" ({d['detail']})" if d.get("detail") else "")
        style(ws.cell(2 + i, 2, label), size=13, border=B_THIN, align=WRAP_TOP)
    for i, m in enumerate(modules):
        r = 2 + i
        style(ws.cell(r, 4, f"{m['code']} {m.get('name', '')}"), size=14, border=B_THIN, align=WRAP_TOP)
        cov = m.get("coverage", {})
        for j, d in enumerate(dims):
            style(ws.cell(r, 5 + j, cov.get(d["code"], "")), size=14, border=B_THIN, align=CENTER_V)
        if m["code"] in module_sheets:
            sheet, L, _ = module_sheets[m["code"]]
            ref = "'" + sheet.title.replace("'", "''") + "'"
            style(ws.cell(r, count_col, f'=COUNTIF({ref}!A{L.first}:A{LAST_ROW},"TC-*")'),
                  size=14, border=B_THIN, align=CENTER_V)
        else:
            style(ws.cell(r, count_col, "chưa sinh"), size=11, border=B_THIN, align=CENTER_V)

    r = 3 + max(len(dims), len(modules))
    style(ws.cell(r, 4, "Ký hiệu: ✓ = bắt buộc test chiều này · ✓* = chỉ test nếu app có hỗ trợ (có điều kiện) · "
                         "trống = không áp dụng / rủi ro thấp"), size=13, fill=F_NOTE, align=WRAP_TOP)
    ws.merge_cells(start_row=r, start_column=4, end_row=r, end_column=max(count_col, 10))
    r += 2
    style(ws.cell(r, 1, "Vì sao tick như vậy cho từng epic"), size=13, bold=True)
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


def build_e2e_sheet(wb, spec, show):
    e2e = spec.get("e2e", {})
    groups = e2e.get("groups", [])
    if not groups:
        return None
    envs = spec["environments"]
    ws = wb.create_sheet(sheet_title(e2e.get("sheet") or f"{spec.get('project', '')} E2e Regression".strip()))
    headers = ["TC ID", "Module", "Test Step", "Expected Result", "Test Data"] + envs + ["Ref TC"]
    for col, h in enumerate(headers, 1):
        style(ws.cell(1, col, h), size=13, bold=True, fill=F_PINK, border=B_THIN, align=CENTER_V)
    ref_col = len(headers)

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
                style(ws.cell(r, col), size=13, border=B_THIN, align=CENTER_V)
            style(ws.cell(r, ref_col, show(c.get("ref", ""))), size=13, border=B_THIN, align=WRAP_TOP)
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
    ws.column_dimensions[get_column_letter(ref_col)].width = 14
    ws.freeze_panes = "E2"
    return ws


def build_iap_sheet(wb, spec, show):
    items = spec.get("iap_touchpoints", [])
    if not items:
        return None
    ws = wb.create_sheet("Điểm chạm IAP")
    headers = ["STT", "ĐIỂM CHẠM", "MÃ", "MÀN HÌNH / ACTIVITY", "ĐIỀU KIỆN HIỂN THỊ (RC / gói)", "TC LIÊN QUAN", "EVIDENCE"]
    for col, h in enumerate(headers, 1):
        style(ws.cell(1, col, h), size=14, bold=True, fill=F_GREEN_L, border=B_DOT, align=CENTER_V)
    for i, t in enumerate(items, 1):
        vals = [f"{i:03d}", t.get("touchpoint", ""), t.get("code", ""), t.get("screen", ""), t.get("condition", ""),
                ", ".join(show(x) for x in (t.get("refs", []) or [])), t.get("evidence", "")]
        for col, v in enumerate(vals, 1):
            style(ws.cell(1 + i, col, v), size=14, border=B_THIN, align=CENTER_V if col == 1 else WRAP_TOP)
    for col, w in zip("ABCDEFG", [8, 46, 16, 34, 40, 22, 40]):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "A2"
    return ws


def build_questions_sheet(wb, spec, refs_by_q, show):
    qs = spec.get("questions", [])
    ws = wb.create_sheet("Câu hỏi Dev (TBC)")
    headers = ["Q-ID", "Module", "Câu hỏi", "Ngữ cảnh / Evidence", "Hỏi ai", "TC liên quan", "Trả lời", "Trạng thái"]
    for col, h in enumerate(headers, 1):
        style(ws.cell(1, col, h), size=12, bold=True, fill=F_PINK, border=B_THIN, align=CENTER_V)
    for i, q in enumerate(qs, 2):
        vals = [q.get("id", ""), q.get("module", ""), q.get("question", ""), q.get("context", ""),
                q.get("owner", "Dev"), ", ".join(show(x) for x in refs_by_q.get(q.get("id"), [])), q.get("answer", ""),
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


def table_sheet(wb, title, headers, widths, rows):
    """Plain reference table. The first header must never be "TC ID": test runners look for that."""
    if not rows:
        return None
    ws = wb.create_sheet(title)
    for col, (h, w) in enumerate(zip(headers, widths), 1):
        style(ws.cell(1, col, h), bold=True, fill=F_GREEN_L, border=B_THIN, align=CENTER_V)
        ws.column_dimensions[get_column_letter(col)].width = w
    for r, vals in enumerate(rows, 2):
        for col, v in enumerate(vals, 1):
            style(ws.cell(r, col, v), border=B_THIN, align=WRAP_TOP)
    ws.freeze_panes = "A2"
    return ws


def _item_desc(it):
    if it.get("desc"):
        return it["desc"]
    if "value" in it:
        return f"giá trị {it['value']}" + (" (không hợp lệ)" if it.get("invalid") else "")
    if "when" in it:
        return ", ".join(f"{k}={v}" for k, v in it["when"].items()) + (f" → {it['then']}" if it.get("then") else "")
    if "event" in it:
        return f"{it.get('from')} —{it['event']}→ {it.get('to') or 'KHÔNG hợp lệ, giữ nguyên trạng thái'}"
    if "op" in it:
        return f"{it.get('entity')}: {it['op']}"
    if "points" in it:
        return ", ".join(f"{k}:{v}" for k, v in it["points"].items())
    if "values" in it:
        return ", ".join(f"{k}={v}" for k, v in it["values"].items())
    return it.get("kind") or it.get("mr") or ""


def build_istqb_sheets(wb, spec, show):
    mods = [m for m in spec["modules"] if not m.get("planned_only")]
    refs = lambda ids: ", ".join(show(x) for x in ids or [])                       # noqa: E731
    rows = []
    for m in mods:
        for r in m.get("risks", []) or []:
            tcs = [tc["id"] for tc in m.get("testcases", []) if r["id"] in (tc.get("risks") or [])]
            rows.append([r["id"], f"{m['code']} {m.get('name', '')}", r.get("risk", ""), r.get("quality", ""),
                         r.get("likelihood"), r.get("impact"), iq.risk_level(r), r.get("rationale", ""),
                         refs(tcs) or ("Chấp nhận: " + r["accept"] if r.get("accept") else "CHƯA PHỦ")])
    rows.sort(key=lambda x: iq.PRIORITIES.index(x[6]) if x[6] in iq.PRIORITIES else 9)
    table_sheet(wb, "Rủi ro sản phẩm", ["Risk ID", "Epic", "Rủi ro", "Đặc tính chất lượng (ISO 25010)",
                "Khả năng (1–3)", "Ảnh hưởng (1–3)", "Mức", "Vì sao", "TC phủ"], [12, 26, 48, 24, 11, 11, 15, 44, 40], rows)

    rows = []
    for m in mods:
        for x in m.get("models", []) or []:
            done, total, miss = iq.coverage(x)
            head = [x["id"], x.get("screen", ""), iq.MODEL_TYPES.get(x["type"], x["type"]), x.get("criterion", ""),
                    f"{done}/{total}"]
            body = [(iq.item_id(it, i), _item_desc(it), it) for i, it in enumerate(x.get("items", []), 1)]
            body += [("→".join(s.get("path", [])), s.get("desc", "chuỗi chuyển trạng thái"), s)
                     for s in x.get("sequences", []) or []]
            for iid, desc, it in body:
                state = ("Đã có TC" if it.get("tc") else f"Không khả thi: {it['na']}" if it.get("na")
                         else f"Chấp nhận không test: {it['accept']}" if it.get("accept") else "CHƯA PHỦ")
                rows.append(head + [iid, desc, refs(it.get("tc")), state])
            rows += [head + ["—", d, "", "CHƯA PHỦ"] for d in miss]
    table_sheet(wb, "Độ phủ kỹ thuật", ["Model ID", "Màn / chức năng", "Kỹ thuật", "Tiêu chí phủ", "Đã phủ",
                "Coverage item", "Mô tả", "TC", "Trạng thái"], [14, 28, 24, 18, 10, 14, 54, 30, 34], rows)

    table_sheet(wb, "Phạm vi hồi quy", ["Thay đổi", "Bằng chứng (diff)", "Epic bị ảnh hưởng trực tiếp",
                "Epic liên quan", "Cách chọn", "TC cần chạy lại"], [44, 40, 24, 24, 34, 50],
                [[c.get("change", ""), c.get("evidence", ""), ", ".join(c.get("direct", [])), ", ".join(c.get("related", [])),
                  c.get("selection", ""), refs(c.get("tests"))] for c in spec.get("impact", [])])
    rows = [["Môi trường", e.get("id", ""), e.get("description", ""), e.get("fidelity", ""), e.get("owner", ""),
             e.get("notes", "")] for e in spec.get("env_requirements", [])]
    rows += [["Dữ liệu", d.get("id", ""), d.get("description", ""), d.get("create", ""), d.get("privacy", ""),
              d.get("notes", "")] for d in spec.get("data_sets", [])]
    table_sheet(wb, "Môi trường & Dữ liệu", ["Loại", "Mã", "Mô tả", "Độ giống thật / Cách tạo",
                "Người chuẩn bị / Dữ liệu nhạy cảm", "Ghi chú"], [12, 14, 50, 44, 34, 34], rows)
    table_sheet(wb, "Test Charter", ["Charter ID", "Sứ mệnh (Explore … With … To discover …)", "Rủi ro", "Thời lượng",
                "Trong phạm vi", "Ngoài phạm vi", "Điều kiện bắt đầu", "Gợi ý"], [14, 60, 18, 12, 36, 30, 36, 44],
                [[c.get("id", ""), f"Explore {c.get('explore', '')}\nWith {c.get('with', '')}\nTo discover {c.get('discover', '')}",
                  ", ".join(c.get("risks", [])), c.get("duration", ""), as_text(c.get("scope")), as_text(c.get("out_of_scope")),
                  as_text(c.get("entry")), as_text(c.get("ideas"))] for c in spec.get("charters", [])])


MOBILE_STATE = {"tc": "Đã có TC", "charter": "Test khám phá", "accept": "Chấp nhận không test", "na": "Không áp dụng",
                "": "CHƯA TRẢ LỜI"}


def mobile_stats(spec):
    states = [r[2] for r in mob.rows(spec)]
    if not any(states):
        return "Chưa trả lời"
    return " · ".join(f"{label}: {states.count(k)}" for k, label in MOBILE_STATE.items() if states.count(k))


def build_mobile_sheets(wb, spec, show):
    data = mob.rows(spec)
    if any(state for _, _, state, _ in data):
        table_sheet(wb, "Danh sách mobile", ["Mục", "Nhóm", "Nội dung cần kiểm", "Gợi ý", "Trạng thái", "TC / Charter / Lý do"],
                    [10, 16, 44, 56, 22, 60],
                    [[it["id"], it["group"], it["name"], it["detail"], MOBILE_STATE[state],
                      ", ".join(show(x) for x in tcs) if tcs else ", ".join(why) if isinstance(why, list) else why]
                     for it, tcs, state, why in data])
    dp = spec.get("device_portfolio") or {}
    table_sheet(wb, "Máy test", ["Máy", "Android", "Màn hình", "RAM", "Tỉ lệ người dùng", "Vì sao chọn", "Căn cứ chọn máy"],
                [26, 12, 26, 10, 18, 50, 50],
                [[d.get("model", ""), d.get("os", ""), d.get("screen", ""), d.get("ram", ""), d.get("share", "Chưa có số liệu"),
                  d.get("why", ""), dp.get("basis", "")] for d in dp.get("devices", [])])


# --------------------------------------------------------------------------
# carry results from a previous build (same Ref ID + same description)
# --------------------------------------------------------------------------
_OLD_TAG = re.compile(r"^\[[A-Z]+\]\s*")


def _plain(v, ui=False):
    """Cell text without the restore line and whitespace noise. ui: also without "Observe:" lines."""
    lines = [x for x in str(v or "").splitlines() if not x.startswith(RESTORE)]
    if ui:
        lines = [x for x in (re.sub(r"^\d+\)\s*", "", x) for x in lines) if not x.startswith("Observe")]
    return re.sub(r"\s+", " ", " ".join(lines)).strip()


def _changed(ows, orow, ohead, ws, r, nhead):
    """True when the executed TC differs from the new one, so its old result is no longer valid."""
    ui = ws.cell(r, nhead["Layer"]).value == "UI/UX"
    if "Steps" in ohead and _plain(ows.cell(orow, ohead["Steps"]).value, ui) != _plain(ws.cell(r, nhead["Steps"]).value, ui):
        return True
    if "Expected Result (*)" not in ohead:
        return False
    old, new = ows.cell(orow, ohead["Expected Result (*)"]), ws.cell(r, nhead["Expected Result (*)"])
    if not ui:
        return _plain(old.value) != _plain(new.value)
    if not old.hyperlink and old.value != NO_FRAME:
        return False              # older workbook described the UI in words: moving to a link is a format change
    target = lambda c: figma_target(c.hyperlink.target) if c.hyperlink else None      # noqa: E731
    return target(old) != target(new)


def carry_results(prev_path, wb, module_sheets):
    old = openpyxl.load_workbook(prev_path)
    carried = dropped = 0
    for code, (ws, L, _) in module_sheets.items():
        if ws.title not in old.sheetnames:
            continue
        ows = old[ws.title]
        hr = next((r for r in range(1, 80) if str(ows.cell(r, 1).value or "").strip() == "TC ID"), None)
        if not hr:
            continue
        ohead = {str(ows.cell(hr, c).value or "").strip(): c for c in range(1, ows.max_column + 1)}
        id_col = ohead.get("Ref ID", 1)       # new layout keeps Mxx-nnn in hidden "Ref ID"; old layout in column A
        desc_col = ohead.get("Descriptions", 4)
        orows = {}
        for r in range(hr + 1, ows.max_row + 1):
            tid = ows.cell(r, id_col).value
            if tid and not str(tid).startswith("="):
                orows[str(tid).strip()] = r
        nhead = {str(ws.cell(L.header, c).value or "").strip(): c for c in range(1, L.hidden_start + len(HIDDEN_FIELDS))}
        ref_col = nhead["Ref ID"]
        copy_cols = [h for h in nhead if h.startswith(("Test result", "Executed Date")) or h in ("Tester (*)", "Note/ Bug ID")]
        for r in range(L.first, ws.max_row + 1):
            tid = ws.cell(r, ref_col).value
            orow = orows.get(str(tid).strip()) if tid else None
            if not orow:
                continue
            # a result is only valid for the TC that was executed: same steps and same expected result
            if _changed(ows, orow, ohead, ws, r, nhead):
                dropped += 1
                continue
            odesc = _OLD_TAG.sub("", str(ows.cell(orow, desc_col).value or "").strip())
            if odesc != str(ws.cell(r, 4).value or "").strip():
                continue
            copied = False
            for h in copy_cols:
                oc = ohead.get(h) or (ohead.get("Note") if h == "Note/ Bug ID" else None)
                if oc is None:
                    continue
                v = ows.cell(orow, oc).value
                if v in (None, ""):
                    continue
                if h == "Note/ Bug ID" and ws.cell(r, nhead[h]).value:
                    continue
                ws.cell(r, nhead[h]).value = v
                copied = True
            carried += copied
    return carried, dropped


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
    tbc = total = linked = 0
    per_layer = {k: 0 for k in LAYERS}
    for m in spec["modules"]:
        for i, tc in enumerate(m.get("testcases", [])):
            tc.setdefault("id", f"{m['code']}-{i + 1:03d}")
            total += 1
            lay = norm_layer(tc.get("layer"))
            if lay:
                per_layer[lay] += 1
                if lay == "UI/UX" and figma_target(tc.get("figma_url")):
                    linked += 1
            blob = as_text(tc.get("expected")) + " " + as_text(tc.get("steps")) + " " + as_text(tc.get("note"))
            if "TBC" in blob:
                tbc += 1
            for q in set(QID_RE.findall(blob)):
                refs_by_q.setdefault(q, []).append(tc["id"])

    ui = per_layer["UI/UX"]
    figma_stats = f"{linked}/{ui} TC có link • {ui - linked} TC chưa có frame"
    live = [m for m in spec["modules"] if not m.get("planned_only")]
    idx = iq.tc_index(live)
    apk_only = 0
    for m in live:
        for tc in m.get("testcases", []):
            tc["_technique"] = idx.get(tc["id"], {}).get("tech", [])
            tc["_items"] = idx.get(tc["id"], {}).get("items", [])
            apk_only += tc.get("oracle") == ["APK"]
    levels = [iq.risk_level(r) for m in live for r in m.get("risks", []) or []]
    cov = [iq.coverage(x)[:2] for m in live for x in m.get("models", []) or []]
    done, items = sum(c[0] for c in cov), sum(c[1] for c in cov)
    info_ws = build_info_sheet(wb, spec, {"total": total, "tbc": tbc, "figma": figma_stats,
                                "risks": " · ".join(f"{p}: {levels.count(p)}" for p in iq.PRIORITIES) if levels else "Chưa phân tích",
                                "coverage": f"{done}/{items} coverage item ({done * 100 // items}%) trên {len(cov)} model"
                                            if items else "Chưa đo",
                                "apk_only": apk_only if any(tc.get("oracle") for m in live for tc in m.get("testcases", []))
                                            else "Chưa khai oracle", "mobile": mobile_stats(spec), "carried": "",
                                "layers": " · ".join(f"{LAYER_LABELS[k]}: {v}" for k, v in per_layer.items())})
    testers = spec.get("testers") or ([spec["tester"]] if spec.get("tester") else [])
    module_sheets, display = {}, {}
    for m in spec["modules"]:
        if m.get("planned_only"):
            continue          # listed in Coverage Matrix only (partial run)
        ws, L, disp = build_module_sheet(wb, m, envs, spec.get("tester", ""), testers, created)
        module_sheets[m["code"]] = (ws, L, disp)
        display.update({k: f"{m['code']} {v}" for k, v in disp.items()})

    def show(ref):
        """Mxx-nnn → 'Mxx TC-n' (what QA sees in column A of that epic's sheet)."""
        return display.get(ref, ref)

    build_coverage_sheet(wb, spec, module_sheets)       # inserted at index 1 (after Build Info)
    build_e2e_sheet(wb, spec, show)
    build_iap_sheet(wb, spec, show)
    build_questions_sheet(wb, spec, refs_by_q, show)
    build_istqb_sheets(wb, spec, show)
    build_mobile_sheets(wb, spec, show)

    if args.carry_results:
        n, dropped = carry_results(args.carry_results, wb, module_sheets)
        msg = (f"{n} TC giữ kết quả từ {os.path.basename(args.carry_results)} (CHƯA chạy lại trên build này); "
               f"{dropped} TC đổi Steps/Expected nên bỏ kết quả cũ")
        for r in range(1, info_ws.max_row + 1):
            if info_ws.cell(r, 1).value == "Kết quả giữ lại":
                info_ws.cell(r, 2).value = msg
        print("carry-results:", msg)

    ver = str(spec.get("build_info", {}).get("version_name") or "")
    named = re.search(r"_v(\d+(?:\.\d+)+)", os.path.basename(args.output_xlsx))
    if ver and named and named.group(1) != ver:
        sys.exit(f"Tên file ghi v{named.group(1)} nhưng build_info là {ver} — sửa cho khớp để không test nhầm bản.")
    wb.save(args.output_xlsx)
    print(f"OK: {args.output_xlsx}")
    print(f"    sheets={wb.sheetnames}")
    print(f"    UI/UX Figma: {figma_stats}")
    print(f"    epics={len(module_sheets)} TCs={total} TBC={tbc} questions={len(spec.get('questions', []))} "
          f"warnings={len(warnings)}")
    print("    " + " · ".join(f"{k}={v}" for k, v in per_layer.items()))


if __name__ == "__main__":
    main()
