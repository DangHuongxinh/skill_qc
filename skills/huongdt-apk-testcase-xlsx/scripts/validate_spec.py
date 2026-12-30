#!/usr/bin/env python3
"""Load + lint the JSON content spec before it is rendered to xlsx.

The spec is either one JSON file, or a directory:
    <spec_dir>/workbook.json        project meta, dimensions, module list, e2e,
                                    iap_touchpoints, questions, gaps
    <spec_dir>/modules/M01.json     {"code": "M01", "screens": [...], "testcases": [...]}  (one per epic)

Every TC belongs to a screen/function (`screen`) and a layer (`layer`). Inside a
screen the layers must appear in this order, and all five must be present (or be
declared N/A with a reason in screens[].layers_na):
    UI/UX -> Flow -> Function -> Integration -> Edge case

Usage:
    python validate_spec.py <spec.json|spec_dir> [--fix-ids [--keep-ids]] [--apk <dir>]

Exit code 1 when there are ERRORs (build_workbook.py refuses to build then).
WARNINGs are quality smells the self-review step must look at.
--fix-ids sorts TCs (screen order, then layer order) and renumbers them M01-001…
in place, updating every reference. With --keep-ids (spec already delivered / executed)
existing ids stay untouched and only new TCs get the next free number, so results and
bug reports of earlier builds still point at the same test case.
ISTQB rules (risk, oracle, coverage models, TC quality) live in istqb_checks.py,
the mobile checklist in mobile_checks.py.
"""
import argparse
import glob
import json
import os
import re
import sys
from collections import Counter, defaultdict
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import istqb_checks  # noqa: E402
import mobile_checks  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# the five layers, in the order they must appear inside every screen/function
LAYERS = ["UI/UX", "Flow", "Function", "Integration", "Edge case"]
LAYER_LABELS = {"UI/UX": "UI/UX", "Flow": "Flow (Navigation)", "Function": "Function",
                "Integration": "Integration", "Edge case": "Edge case"}
_LAYER_ALIASES = {
    "ui/ux": "UI/UX", "uiux": "UI/UX", "ui": "UI/UX", "ux": "UI/UX", "gui": "UI/UX",
    "flow": "Flow", "flow (navigation)": "Flow", "navigation": "Flow",
    "function": "Function", "functional": "Function",
    "integration": "Integration",
    "edge case": "Edge case", "edge": "Edge case", "edgecase": "Edge case", "edge-case": "Edge case",
}
# old Fly Note tags → layer (only used to suggest a fix in error messages)
TAG_TO_LAYER = {"GUI": "UI/UX", "FLOW": "Flow", "FUNCTION": "Function", "INTEGRATION": "Integration",
                "EDGE": "Edge case", "NEGATIVE": "Edge case", "PERMISSION": "Function hoặc Edge case"}
PRIORITIES = ["Nghiêm trọng", "Cao", "Trung bình", "Thấp"]
CONFIDENCE = ["Verified", "Chỉ APK", "Lệch Figma", "Nghi lỗi", "TBC"]
AUTOMATABLE = ["Y", "N", "Partial"]
COVERAGE_MARKS = ["✓", "✓*", ""]
DEFAULT_ENVS = ["Android 16", "Android 14/15", "Android 9/11/12/13"]

QID_RE = re.compile(r"Q-M\d{2,3}-\d{2,3}")
VAGUE = [
    "hoạt động bình thường", "hoạt động đúng", "hiển thị bình thường", "hiển thị đúng như mong đợi",
    "như mong đợi", "đúng yêu cầu", "ổn định", "không có vấn đề", "chạy ổn", "hoạt động tốt",
    "works fine", "works correctly", "as expected", "works as expected", "properly",
    "đúng design", "đúng thiết kế", "khớp figma", "phù hợp", "hợp lý", "nhanh chóng", "nếu cần", "đẹp mắt",
]
SHEET_BAD = re.compile(r"[\[\]:*?/\\]")


# --------------------------------------------------------------------------
def load_spec(path):
    """Return (spec, module_files) with module testcases merged in."""
    module_files = {}
    if os.path.isdir(path):
        wb_path = os.path.join(path, "workbook.json")
        with open(wb_path, encoding="utf-8") as f:
            spec = json.load(f)
        by_code = {m["code"]: m for m in spec.get("modules", [])}
        for mf in sorted(glob.glob(os.path.join(path, "modules", "*.json"))):
            with open(mf, encoding="utf-8") as f:
                md = json.load(f)
            code = md.get("code") or os.path.splitext(os.path.basename(mf))[0]
            module_files[code] = mf
            # module-level questions / gaps / IAP touchpoints are merged into the
            # workbook lists, so parallel agents never have to edit workbook.json
            for key in ("questions", "gaps", "iap_touchpoints", "charters", "data_sets", "env_requirements", "impact"):
                if md.get(key):
                    spec.setdefault(key, [])
                    spec[key] = spec[key] + md.pop(key)
            if code in by_code:
                by_code[code].setdefault("testcases", [])
                by_code[code]["testcases"] = by_code[code]["testcases"] + md.get("testcases", [])
                for k, v in md.items():
                    if k not in ("testcases", "code") and k not in by_code[code]:
                        by_code[code][k] = v
            else:
                md.setdefault("code", code)
                spec.setdefault("modules", []).append(md)
                by_code[code] = md
    else:
        with open(path, encoding="utf-8") as f:
            spec = json.load(f)
    spec.setdefault("environments", DEFAULT_ENVS)
    spec["modules"] = sorted(spec.get("modules", []), key=lambda m: _code_num(m.get("code", "")))
    return spec, module_files


def norm_layer(v):
    """'edge' / 'Edge case' / 'Flow (Navigation)' → canonical layer name, or None."""
    return _LAYER_ALIASES.get(str(v or "").strip().lower())


def figma_target(raw):
    """Return a clean Figma design deep link. Check frame identity in Figma before authoring."""
    if not isinstance(raw, str) or re.search(r"[\s\\\x00-\x1f\x7f]", raw):
        return None
    try:
        url = urlsplit(raw)
    except ValueError:
        return None
    if url.scheme != "https" or url.netloc.lower() not in {"www.figma.com", "figma.com"}:
        return None
    # Accept links copied from Design, older /file/ URLs and design branches.
    path = re.fullmatch(r"/(design|file)/([a-zA-Z0-9_-]+)(?:/branch/([a-zA-Z0-9_-]+))?(?:/([^/]+))?/?", url.path)
    ids = parse_qs(url.query, keep_blank_values=True).get("node-id", [])
    if not path or len(ids) != 1 or not re.fullmatch(r"[0-9]+[:-][0-9]+", ids[0]):
        return None
    node = ids[0].replace(":", "-")
    if node == "0-0" or path[4] in {".", "..", "branch"} or re.search(r"%2[ef]|%5c", url.path, re.I):
        return None
    # Drop temporary sharing tokens, viewport, comments and unrelated parameters.
    return f"https://www.figma.com{url.path}?node-id={node}"


def screen_order(m):
    """Screen names in display order: screens[] first, then first appearance in testcases."""
    order = []
    for sc in m.get("screens", []) or []:
        n = (sc.get("name", "") if isinstance(sc, dict) else str(sc)).strip()
        if n and n not in order:
            order.append(n)
    for tc in m.get("testcases", []):
        n = (tc.get("screen") or "").strip()
        if n and n not in order:
            order.append(n)
    return order


def layers_na(m):
    """{screen: {layer: reason}} from screens[].layers_na."""
    out = {}
    for sc in m.get("screens", []) or []:
        if isinstance(sc, dict):
            out[sc.get("name", "").strip()] = {norm_layer(k) or k: v for k, v in (sc.get("layers_na") or {}).items()}
    return out


def _code_num(code):
    m = re.search(r"\d+", code or "")
    return int(m.group()) if m else 9999


def sheet_title(name):
    t = SHEET_BAD.sub(" ", name or "").strip()
    return t[:31]


def as_text(v):
    if isinstance(v, list):
        return "\n".join(str(x) for x in v)
    return "" if v is None else str(v)


EVENT_RE = re.compile(r"\b[A-Z][A-Za-z0-9]*(?:_[A-Za-z0-9]+){1,6}\b")
QUOTE_RE = re.compile(r'"([^"\n]{2,200})"')


def load_apk_evidence(apk_dir):
    """Known UI texts (all locales) + dex constants, for checking quoted text / event names."""
    texts, dex = set(), set()
    st = os.path.join(apk_dir, "strings.tsv")
    if os.path.exists(st):
        with open(st, encoding="utf-8") as f:
            next(f, None)
            for line in f:
                parts = line.rstrip("\n").split("\t", 2)
                if len(parts) == 3:
                    texts.add(parts[2].replace("\\n", "\n").strip())
    ds = os.path.join(apk_dir, "dex_strings.txt")
    if os.path.exists(ds):
        with open(ds, encoding="utf-8") as f:
            dex = set(f.read().splitlines())
    lj = os.path.join(apk_dir, "layouts.json")
    if os.path.exists(lj):
        with open(lj, encoding="utf-8") as f:
            for items in json.load(f).values():
                for it in items:
                    for k in ("text", "hint", "desc"):
                        v = it.get(k)
                        if isinstance(v, str) and "/" not in v and not v.startswith("@"):
                            texts.add(v.strip())      # literal text written straight in the layout
    return texts, dex


def _text_known(q, texts, dex):
    q = q.strip()
    if q in texts or q in dex:
        return True
    # tolerate format placeholders: "Ghi chú này sẽ được xuất vào %s" vs the filled-in sentence
    for t in texts:
        if "%" in t:
            pat = re.escape(t)
            pat = re.sub(r"%(\\\d+\\\$)?[sd]", ".+", pat)
            if re.fullmatch(pat, q):
                return True
    return False


# --------------------------------------------------------------------------
def validate(spec, apk_dir=None):
    errors, warnings, info = [], [], []
    E, W = errors.append, warnings.append
    texts, dex = load_apk_evidence(apk_dir) if apk_dir else (set(), set())

    envs = spec.get("environments") or []
    if not envs:
        E("environments rỗng")
    dims = {d.get("code"): d for d in spec.get("dimensions", [])}
    if not dims:
        W("Chưa khai báo dimensions (D1…D13 + chiều riêng của app) — Coverage Matrix sẽ trống")
    modules = spec.get("modules", [])
    if not modules:
        E("Không có module nào")

    question_ids = [q.get("id") for q in spec.get("questions", [])]
    for qid, n in Counter(question_ids).items():
        if n > 1:
            E(f"Q-ID trùng: {qid}")
        if not qid or not QID_RE.fullmatch(qid):
            E(f"Q-ID sai định dạng (cần Q-Mxx-nn): {qid!r}")
    question_set = set(question_ids)
    used_qids = set()

    seen_codes, seen_sheets, all_tc_ids = set(), set(), set()
    tag_total = Counter()
    for m in modules:
        code = m.get("code", "")
        where = f"[{code}]"
        if not re.fullmatch(r"M\d{2,3}", code):
            E(f"{where} mã module phải dạng M01, M02…")
        if code in seen_codes:
            E(f"{where} mã module trùng")
        seen_codes.add(code)
        title = sheet_title(m.get("sheet") or m.get("name"))
        if not title:
            E(f"{where} thiếu name/sheet")
        if title.lower() in seen_sheets:
            E(f"{where} tên sheet trùng: {title}")
        seen_sheets.add(title.lower())
        if m.get("sheet") and SHEET_BAD.search(m["sheet"]):
            W(f"{where} tên sheet chứa ký tự Excel không cho phép, sẽ được thay bằng khoảng trắng: {m['sheet']!r}")

        cov = m.get("coverage", {})
        for d, mark in cov.items():
            if dims and d not in dims:
                E(f"{where} coverage dùng chiều {d} chưa khai báo trong dimensions")
            if mark not in COVERAGE_MARKS:
                E(f"{where} coverage {d} = {mark!r} (chỉ được ✓, ✓* hoặc rỗng)")

        tcs = m.get("testcases", [])
        if m.get("planned_only"):
            if tcs:
                W(f"{where} planned_only nhưng lại có {len(tcs)} TC — bỏ planned_only nếu module đã được sinh")
            info.append(f"{code} {m.get('name', '')}: chỉ lập kế hoạch (planned_only), chưa sinh TC")
            continue
        if not tcs:
            W(f"{where} chưa có test case nào")
        tbc_n = 0
        dims_hit = Counter()
        titles = Counter()
        tags = Counter()
        for i, tc in enumerate(tcs, 1):
            tid = tc.get("id") or f"{code}-?{i:03d}"
            w = f"{where} {tid}"
            if tc.get("id"):
                if not re.fullmatch(rf"{code}-\d{{3}}", tc["id"]):
                    E(f"{w} TC ID phải dạng {code}-001")
                if tc["id"] in all_tc_ids:
                    E(f"{w} TC ID trùng")
                all_tc_ids.add(tc["id"])
            layer = norm_layer(tc.get("layer"))
            if not layer:
                old = (tc.get("tag") or "").strip("[] ").upper()
                hint = f" — tag cũ [{old}] → layer \"{TAG_TO_LAYER[old]}\"" if old in TAG_TO_LAYER else ""
                E(f"{w} layer {tc.get('layer')!r} không hợp lệ (chỉ: {', '.join(LAYERS)}){hint}")
            tags[layer or "?"] += 1
            if not (tc.get("screen") or "").strip():
                E(f"{w} thiếu screen (màn/chức năng chứa TC)")
            if not (tc.get("title") or "").strip():
                E(f"{w} thiếu title")
            titles[(tc.get("title") or "").strip().lower()] += 1
            if not tc.get("object"):
                W(f"{w} thiếu Test Objects")
            if not (tc.get("precondition") or "").strip():
                W(f"{w} thiếu Precondition")
            steps = tc.get("steps")
            if not steps or (isinstance(steps, list) and not any(str(s).strip() for s in steps)):
                E(f"{w} thiếu Test_steps")
            exp = as_text(tc.get("expected"))
            if layer == "UI/UX":
                missing = tc.get("figma_missing")
                if "figma_url" in tc:
                    if not figma_target(tc["figma_url"]):
                        E(f"{w} figma_url phải là link HTTPS Figma Design tới một frame có node-id")
                    if "figma_missing" in tc:
                        E(f"{w} chỉ chọn figma_url hoặc figma_missing")
                elif not isinstance(missing, str) or not missing.strip():
                    E(f"{w} UI/UX thiếu figma_url tới frame hoặc lý do figma_missing")
                elif tc.get("confidence") in ("Verified", "Lệch Figma"):
                    E(f"{w} đã đối chiếu Figma nhưng thiếu figma_url")
                if "TBC" in exp and not set(QID_RE.findall(exp)).issubset(QID_RE.findall(as_text(tc.get("note")))):
                    E(f"{w} đưa Q-ID của UI/UX vào note để QA thấy khi cột F là liên kết")
            elif not exp.strip():
                E(f"{w} thiếu Expected Result")
            low = "" if layer == "UI/UX" else exp.lower()
            for v in VAGUE:
                if v in low:
                    W(f"{w} expected mơ hồ ({v!r}) → viết lại thành điều quan sát/assert được")
                    break
            tbc_source = exp + " " + as_text(tc.get("note")) if layer == "UI/UX" else exp
            if "TBC" in tbc_source:
                tbc_n += 1
            if "TBC" in tbc_source and not QID_RE.search(tbc_source):
                E(f"{w} có TBC nhưng thiếu mã câu hỏi (Q-{code}-nn)")
            if apk_dir:
                own = as_text(tc.get("test_data")) + " " + as_text(tc.get("steps")) + " " + as_text(tc.get("precondition"))
                for line in exp.splitlines():
                    if "figma" in line.lower():
                        continue          # quoting the design side of a gap, not the app
                    for q in QUOTE_RE.findall(line):
                        if q in own or "TBC" in q:
                            continue      # echo of user-entered test data, not an app string
                        if not _text_known(q, texts, dex):
                            W(f"{w} text trích dẫn \"{q[:50]}\" không có trong strings.tsv/layouts/dex → kiểm lại (bịa?) hoặc ghi nguồn snapshot")
                for ev in EVENT_RE.findall(exp):
                    if ev not in dex and ("Scr" in ev or ev.endswith(("_Clicked", "_Show", "_Shown")) or "Dialg" in ev):
                        W(f"{w} event {ev} không có trong dex_strings.txt")
            for q in QID_RE.findall(exp + " " + as_text(tc.get("steps")) + " " + as_text(tc.get("note"))):
                used_qids.add(q)
                if q not in question_set:
                    E(f"{w} tham chiếu {q} nhưng chưa có trong questions")
            if tc.get("priority") and tc["priority"] not in PRIORITIES:
                E(f"{w} priority {tc['priority']!r} (chỉ: {', '.join(PRIORITIES)})")
            if tc.get("confidence") and tc["confidence"] not in CONFIDENCE:
                E(f"{w} confidence {tc['confidence']!r} (chỉ: {', '.join(CONFIDENCE)})")
            if tc.get("automatable") and tc["automatable"] not in AUTOMATABLE:
                E(f"{w} automatable {tc['automatable']!r} (chỉ: Y/N/Partial)")
            if not tc.get("evidence") and tc.get("confidence") != "TBC":
                W(f"{w} thiếu evidence (nguồn trong APK/device/RC/Figma)")
            if "TBC" in tbc_source and tc.get("confidence") not in (None, "TBC", "Nghi lỗi", "Lệch Figma"):
                W(f"{w} TC có TBC nhưng confidence = {tc.get('confidence')!r}")
            for d in tc.get("dims", []) or []:
                if dims and d not in dims:
                    E(f"{w} dims dùng {d} chưa khai báo")
                dims_hit[d] += 1
        _check_layers(m, where, E, W)
        if tcs and tbc_n / len(tcs) > 0.4:
            W(f"{where} {tbc_n}/{len(tcs)} TC còn TBC (>40%) — chạy thật trên thiết bị / grep thêm để giảm TBC trước khi giao")
        for t, n in titles.items():
            if t and n > 1:
                W(f"{where} {n} TC trùng title: {t[:60]!r}")
        for d, mark in cov.items():
            if mark == "✓" and dims_hit[d] == 0:
                W(f"{where} coverage {d} = ✓ nhưng không TC nào gắn dims {d}")
        if len(tcs) >= 15 and tags["Edge case"] / len(tcs) < 0.15:
            W(f"{where} chỉ {tags['Edge case']}/{len(tcs)} TC Edge case (<15%) — thiếu case biên/lỗi?")
        tag_total.update(tags)
        info.append(f"{code} {m.get('name', '')}: {len(tcs)} TC · {len(screen_order(m))} màn · "
                    + " ".join(f"{k}={tags[k]}" for k in LAYERS))

    for q in question_set - used_qids:
        W(f"Câu hỏi {q} không được TC nào tham chiếu")

    for g in spec.get("e2e", {}).get("groups", []):
        for c in g.get("cases", []):
            ref = c.get("ref")
            if ref and ref not in all_tc_ids:
                E(f"[E2E] {c.get('id', '?')} ref {ref} không tồn tại")
            if not c.get("step") or not c.get("expected"):
                E(f"[E2E] {c.get('id', '?')} thiếu step/expected")
    for t in spec.get("iap_touchpoints", []):
        for r in t.get("refs", []) or []:
            if r not in all_tc_ids:
                W(f"[IAP] điểm chạm {t.get('touchpoint')!r} ref {r} không tồn tại")
    if spec.get("gaps"):
        W(f"Có {len(spec['gaps'])} mục gaps nhưng workbook không còn sheet Gap Figma-APK — ghi lệch Figma "
          "vào note của TC (\"Lệch Figma: …\"), hiện ở cột Note/ Bug ID")

    istqb_checks.check(spec, E, W, info)
    mobile_checks.check(spec, E, W, info)
    if apk_dir and os.path.exists(os.path.join(apk_dir, "apk_facts.json")):
        with open(os.path.join(apk_dir, "apk_facts.json"), encoding="utf-8") as f:
            facts = json.load(f)
        istqb_checks.check_apk(spec, facts, E, W)
        mobile_checks.check_apk(spec, facts, W)

    total = sum(tag_total.values())
    if total:
        info.append("Tổng " + str(total) + " TC · "
                    + " ".join(f"{k}={tag_total[k]} ({tag_total[k] * 100 // total}%)" for k in LAYERS))
    return errors, warnings, info


def _check_layers(m, where, E, W):
    """Each screen: TCs contiguous, layers in LAYERS order, all five layers present or declared N/A."""
    tcs = m.get("testcases", [])
    na = layers_na(m)
    seen_done, misordered, prev_screen, prev_idx = set(), set(), None, -1
    by_screen = {}
    for tc in tcs:
        sc = (tc.get("screen") or "").strip()
        layer = norm_layer(tc.get("layer"))
        if not sc or not layer:
            continue
        by_screen.setdefault(sc, set()).add(layer)
        if sc != prev_screen:
            if sc in seen_done:
                E(f"{where} {tc.get('id', '?')} màn {sc!r} bị tách làm nhiều đoạn — TC của một màn phải liền nhau "
                  "(chạy --fix-ids để tự sắp xếp)")
            if prev_screen:
                seen_done.add(prev_screen)
            prev_screen, prev_idx = sc, -1
        idx = LAYERS.index(layer)
        if idx < prev_idx and sc not in misordered:
            misordered.add(sc)
            E(f"{where} {tc.get('id', '?')} sai thứ tự lớp trong màn {sc!r}: {layer} đứng sau {LAYERS[prev_idx]} "
              f"(đúng: {' → '.join(LAYERS)}; chạy --fix-ids để tự sắp xếp)")
        prev_idx = max(prev_idx, idx)
    for sc in screen_order(m):
        have = by_screen.get(sc, set())
        reasons = na.get(sc, {})
        if not have:
            W(f"{where} màn {sc!r} khai trong screens[] nhưng không có TC nào")
            continue
        for layer in LAYERS:
            if layer in have:
                if layer in reasons:
                    W(f"{where} màn {sc!r}: lớp {layer} khai N/A nhưng vẫn có TC — bỏ layers_na hoặc bỏ TC")
            elif not str(reasons.get(layer, "")).strip():
                E(f"{where} màn {sc!r} thiếu lớp {layer} — viết TC, hoặc khai screens[].layers_na"
                  f"[\"{layer}\"] = \"<lý do>\" nếu thật sự không áp dụng")


TCID_RE = re.compile(r"\bM\d{2,3}-\d{3}\b")


def _rewrite_refs(obj, mapping):
    """Replace TC ids inside every string of a JSON structure (refs, 'xem M10-031', …)."""
    if isinstance(obj, str):
        return TCID_RE.sub(lambda mt: mapping.get(mt.group(0), mt.group(0)), obj)
    if isinstance(obj, list):
        return [_rewrite_refs(x, mapping) for x in obj]
    if isinstance(obj, dict):
        return {k: _rewrite_refs(v, mapping) for k, v in obj.items()}
    return obj


def fix_ids(spec_path, module_files, keep=False):
    """Renumber TCs in file order (M01-001…) and update every reference to them:
    e2e/iap/gap refs, 'xem Mxx-nnn' inside expected/notes, module-level questions/gaps."""
    loaded = {}
    mapping = {}
    for code, mf in module_files.items():
        with open(mf, encoding="utf-8") as f:
            md = json.load(f)
        # stable sort: screen order, then layer order — keeps the writer's order inside each layer
        order = {n: i for i, n in enumerate(screen_order(md))}
        md["testcases"] = sorted(md.get("testcases", []), key=lambda tc: (
            order.get((tc.get("screen") or "").strip(), len(order)),
            LAYERS.index(norm_layer(tc.get("layer"))) if norm_layer(tc.get("layer")) else len(LAYERS)))
        loaded[mf] = md
        used = [int(x.rsplit("-", 1)[1]) for x in
                [tc.get("id") or "" for tc in md["testcases"]] + (md.get("retired_ids") or [])
                if re.fullmatch(rf"{code}-\d{{3}}", x)]
        nxt = max(used, default=0)
        for i, tc in enumerate(md.get("testcases", []), 1):
            want = f"{code}-{i:03d}"
            if keep:
                if re.fullmatch(rf"{code}-\d{{3}}", tc.get("id") or ""):
                    continue
                nxt += 1                  # never reuse the number of a deleted TC (retired_ids)
                want = f"{code}-{nxt:03d}"
            old = tc.get("id")
            if old and old != want:
                mapping[old] = want
            tc["id"] = want
    # two-phase so swapped ids (M01-003 <-> M01-004) don't collide
    tmp = {old: f"__TMP_{i}__" for i, old in enumerate(mapping)}
    back = {tmp[old]: new for old, new in mapping.items()}

    def apply(obj):
        s = json.dumps(obj, ensure_ascii=False)
        s = TCID_RE.sub(lambda mt: tmp.get(mt.group(0), mt.group(0)), s)
        s = re.sub(r"__TMP_\d+__", lambda mt: back[mt.group(0)], s)
        return json.loads(s)

    for mf, md in loaded.items():
        ids = [tc["id"] for tc in md.get("testcases", [])]
        md = apply(md)
        for tc, i in zip(md.get("testcases", []), ids):
            tc["id"] = i           # ids themselves are already final
        with open(mf, "w", encoding="utf-8") as f:
            json.dump(md, f, ensure_ascii=False, indent=2)
    wb_path = os.path.join(spec_path, "workbook.json") if os.path.isdir(spec_path) else spec_path
    if os.path.isdir(spec_path) and os.path.exists(wb_path):
        with open(wb_path, encoding="utf-8") as f:
            wb = json.load(f)
        with open(wb_path, "w", encoding="utf-8") as f:
            json.dump(apply(wb), f, ensure_ascii=False, indent=2)
    return mapping


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--fix-ids", action="store_true",
                    help="sắp TC theo màn → lớp, đánh lại TC ID và cập nhật mọi tham chiếu")
    ap.add_argument("--keep-ids", action="store_true",
                    help="dùng với --fix-ids: giữ nguyên ID cũ, chỉ cấp số mới cho TC chưa có ID")
    ap.add_argument("--apk", help="thư mục output của extract_apk.py: kiểm text trích dẫn / event có thật trong APK")
    args = ap.parse_args()
    spec, module_files = load_spec(args.spec)
    if args.fix_ids:
        if not module_files:
            sys.exit("--fix-ids cần spec dạng thư mục (workbook.json + modules/)")
        mapping = fix_ids(args.spec, module_files, args.keep_ids)
        print(f"fix-ids: đã sắp TC theo màn → lớp, đổi {len(mapping)} TC ID, cập nhật tham chiếu trong module + workbook.json")
        spec, module_files = load_spec(args.spec)
    errors, warnings, info = validate(spec, args.apk)
    for x in info:
        print("INFO   ", x)
    for x in warnings:
        print("WARNING", x)
    for x in errors:
        print("ERROR  ", x)
    print(f"\n== {len(errors)} error · {len(warnings)} warning")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
