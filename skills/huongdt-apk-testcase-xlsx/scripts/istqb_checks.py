#!/usr/bin/env python3
"""ISTQB checks: risk levels, coverage models, test case quality criteria.

Basis: CTFL v4.0.1 (ch. 4, 5.2) and CTAL-TA v4.0 (1.3.2-1.3.5, 2, 3). See references/istqb-criteria.md.

A model lists its coverage items; each item ends up in exactly one state:
    "tc": ["M01-003"]   covered
    "na": "<why>"       infeasible, removed from the denominator
    "accept": "<why>"   feasible but knowingly not tested (counts as NOT covered)
Coverage % is therefore computed, never claimed.

CLI - generate the coverage items of a model (fill in "tc" afterwards):
    python istqb_checks.py gen <model.json>      model without "items" -> model with items, on stdout
"""
import argparse
import itertools
import json
import re
import sys
from collections import Counter

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

PRIORITIES = ["Nghiêm trọng", "Cao", "Trung bình", "Thấp"]          # high -> low
# rows = impact, columns = likelihood 1..3 (qualitative risk matrix, CTFL 5.2.3)
RISK_MATRIX = {3: ["Cao", "Nghiêm trọng", "Nghiêm trọng"],
               2: ["Trung bình", "Trung bình", "Cao"],
               1: ["Thấp", "Thấp", "Trung bình"]}
QUALITY = ["Functional suitability", "Performance efficiency", "Compatibility", "Interaction capability",
           "Reliability", "Security", "Maintainability", "Flexibility", "Safety"]      # ISO/IEC 25010:2023
ORACLES = ["Spec", "Figma", "Chuẩn nền tảng", "Bất biến", "Bản trước", "Metamorphic", "APK"]
MODEL_TYPES = {"EP": "Phân vùng tương đương", "BVA": "Giá trị biên", "DOMAIN": "Domain testing",
               "DT": "Bảng quyết định", "STATE": "Chuyển trạng thái", "CRUD": "CRUD",
               "SCENARIO": "Kịch bản", "PAIRWISE": "Pairwise", "METAMORPHIC": "Metamorphic"}
OTHER_TECHNIQUES = ["Đoán lỗi", "Checklist", "Khám phá"]
RISK_RE = re.compile(r"R-M\d{2,3}-\d{2}")
MODEL_RE = re.compile(r"MD-M\d{2,3}-\d{2}")

# steps / preconditions that leave the device in another state for the next TC
ENV_CHANGE = re.compile(r"chế độ máy bay|airplane|font[ _]scale|cỡ chữ hệ thống|svc (?:wifi|data)|tắt (?:wi-?fi|mạng|dữ liệu)"
                        r"|ngắt mạng|pm revoke|thu hồi quyền|always_finish|uimode night|đổi ngôn ngữ (?:hệ thống|máy)"
                        r"|đổi (?:ngày|giờ)|tiết kiệm pin|battery (?:set|unplug)|low_power|wm (?:size|density) \d|set_dnd|ime set"
                        r"|force-idle|bật (?:talkback|không làm phiền)", re.I)
RESTORES = re.compile(r"khôi phục|bật lại|đặt lại|trả lại|tắt chế độ máy bay|airplane-mode disable|cấp lại", re.I)
VAGUE_INPUT = ["một vài", "một số", "vài lần", "nhiều lần", "nếu cần", "khi cần thiết", "thích hợp", "phù hợp",
               "dữ liệu hợp lệ", "dữ liệu bất kỳ"]
PLACEHOLDER = re.compile(r"chỉ giữ chỗ|giữ chỗ trong", re.I)
TC_REF = re.compile(r"\bM\d{2,3}-\d{3}\b")
MAX_STEPS, MAX_EXPECTED = 10, 8


def text(v):
    return "\n".join(str(x) for x in v) if isinstance(v, list) else ("" if v is None else str(v))


def risk_level(r):
    try:
        return RISK_MATRIX[int(r["impact"])][int(r["likelihood"]) - 1] if 1 <= int(r["likelihood"]) <= 3 else None
    except (KeyError, TypeError, ValueError):
        return None


def item_id(it, i):
    return it.get("id") or f"C{i}"


# --------------------------------------------------------------------------
# required coverage items per technique
# --------------------------------------------------------------------------
def bva_values(m):
    """2-value: boundary + closest neighbour in the adjacent partition.
    3-value: every boundary value (of this partition AND of the adjacent one) + both neighbours."""
    step = m.get("step", 1)
    vals = set()
    for edge, sign in ((m.get("min"), -1), (m.get("max"), 1)):
        if edge is None:
            continue
        offs = (0, 1) if str(m.get("criterion", "2-value")).startswith("2") else (-1, 0, 1, 2)
        vals |= {round(edge + sign * o * step, 10) for o in offs}
    return sorted(vals)


def _match(rule, combo):
    return all(rule.get(k, "-") in ("-", v) for k, v in combo.items())


def valid_transitions(m):
    return [(item_id(it, i), it) for i, it in enumerate(m.get("items", []), 1) if it.get("to") and not it.get("na")]


def switches(m):
    ts = valid_transitions(m)
    return [(a, b) for a, x in ts for b, y in ts if x["to"] == y["from"]]


def round_trips(m):
    """Simple loops; rotations of one loop count once (simplification used by this skill)."""
    ts, out = valid_transitions(m), set()

    def walk(start, state, path, seen):
        for tid, t in ts:
            if t["from"] != state:
                continue
            if t["to"] == start:
                p = path + [tid]
                k = p.index(min(p))
                out.add(tuple(p[k:] + p[:k]))
            elif t["to"] not in seen and len(path) < 8:
                walk(start, t["to"], path + [tid], seen | {t["to"]})
    for s in m.get("states", []):
        walk(s, s, [], {s})
    return sorted(out)


def _pairs(values, names):
    return {((a, values[a]), (b, values[b])) for a, b in itertools.combinations(names, 2)
            if a in values and b in values}


def pairwise_goal(m):
    params = m.get("params", {})
    names = list(params)
    goal = set()
    for a, b in itertools.combinations(names, 2):
        for x, y in itertools.product(params[a], params[b]):
            if not any(ex.get(a) == x and ex.get(b) == y for ex in m.get("exclude", [])):
                goal.add(((a, x), (b, y)))
    return goal, names


def missing_items(m):
    """Coverage items the technique requires but the model does not list."""
    t, items = m.get("type"), m.get("items", [])
    if t == "BVA":
        have = {it.get("value") for it in items}
        return [f"giá trị {v}" for v in bva_values(m) if v not in have]
    if t == "DOMAIN":
        out = []
        for b in m.get("borders", []):
            need = {"=": {"ON": 1, "OFF": 2}, "!=": {"ON": 2, "OFF": 1}}.get(b.get("op"), {"ON": 1, "OFF": 1})
            if m.get("criterion") == "reliable" and b.get("op") not in ("=", "!="):
                need = dict(need, IN=1, OUT=1)
            # one item may serve several borders: "points": {"B1": "ON", "B2": "IN"}
            have = Counter(it.get("points", {}).get(b["id"]) for it in items)
            out += [f"{b['id']} ({b.get('expr', '')}) thiếu điểm {p}" for p, n in need.items() if have[p] < n]
        return out
    if t == "DT":
        conds = m.get("conditions", {})
        out = []
        for vals in itertools.product(*conds.values()):
            combo = dict(zip(conds, vals))
            if not any(_match(it.get("when", {}), combo) for it in items):
                out.append("tổ hợp " + ", ".join(f"{k}={v}" for k, v in combo.items()))
        return out
    if t == "STATE":
        have = {(it.get("from"), it.get("event")) for it in items}
        out = [f"ô {s} × {e} (hợp lệ hay không hợp lệ?)" for s in m.get("states", []) for e in m.get("events", [])
               if (s, e) not in have]
        paths = [p.get("path", []) for p in m.get("sequences", []) if p.get("tc")]
        crit = str(m.get("criterion", ""))
        if "1-switch" in crit:
            done = {pair for p in paths for pair in zip(p, p[1:])}
            out += [f"1-switch {a}→{b}" for a, b in switches(m) if (a, b) not in done]
        if "round-trip" in crit:
            for loop in round_trips(m):
                rots = [list(loop[k:] + loop[:k]) for k in range(len(loop))]
                if not any(p[i:i + len(loop)] in rots for p in paths for i in range(len(p))):
                    out.append("round-trip " + "→".join(loop))
        return out
    if t == "CRUD":
        have = {(it.get("entity"), it.get("op")) for it in items}
        return [f"{e}: thiếu {op}" for e in m.get("entities", []) for op in "CRUD" if (e, op) not in have]
    if t == "SCENARIO":
        kinds = Counter(it.get("kind") for it in items)
        out = [] if kinds["main"] == 1 else [f"cần đúng 1 luồng chính (kind=main), đang có {kinds['main']}"]
        if not kinds["exception"]:
            out.append("chưa có luồng ngoại lệ (kind=exception)")
        for lp in m.get("loops", []):
            have = {str(it.get("iterations")) for it in items if it.get("loop") == lp}
            out += [f"vòng lặp {lp}: thiếu {x} lần" for x in ("0", "1", "nhiều", "tối đa") if x not in have]
        return out
    if t == "PAIRWISE":
        goal, names = pairwise_goal(m)
        for it in items:
            if not it.get("na"):
                goal -= _pairs(it.get("values", {}), names)
        return ["cặp " + " + ".join(f"{k}={v}" for k, v in p) for p in sorted(goal, key=str)]
    return []


def model_faults(m):
    """Defects in the model itself (these are defects of the test basis or of its analysis)."""
    out, items = [], m.get("items", [])
    if m.get("type") == "DT":
        conds = m.get("conditions", {})
        for i, it in enumerate(items, 1):
            for k, v in it.get("when", {}).items():
                if k not in conds or (v != "-" and v not in conds[k]):
                    out.append(f"{item_id(it, i)} dùng điều kiện/giá trị lạ {k}={v}")
        for vals in itertools.product(*conds.values()):
            combo = dict(zip(conds, vals))
            hits = [item_id(it, i) for i, it in enumerate(items, 1) if _match(it.get("when", {}), combo)]
            if len(hits) > 1:
                out.append(f"luật chồng nhau {', '.join(hits)} ở " + ", ".join(f"{k}={v}" for k, v in combo.items()))
    if m.get("type") == "STATE":
        states, events = set(m.get("states", [])), set(m.get("events", []))
        for i, it in enumerate(items, 1):
            if it.get("from") not in states or it.get("event") not in events or (it.get("to") and it["to"] not in states):
                out.append(f"{item_id(it, i)} dùng trạng thái/sự kiện chưa khai")
        init = m.get("initial") or (m.get("states") or [None])[0]
        reach, grow = {init}, True
        while grow:
            new = {t["to"] for _, t in valid_transitions(m) if t["from"] in reach} - reach
            reach |= new
            grow = bool(new)
        out += [f"trạng thái không tới được: {s}" for s in m.get("states", []) if s not in reach]
    required = {"BVA": None, "DOMAIN": "borders", "DT": "conditions", "STATE": "states", "CRUD": "entities",
                "PAIRWISE": "params"}.get(m.get("type"))
    if required and not m.get(required):
        out.append(f"thiếu '{required}'")
    if m.get("type") == "STATE" and not m.get("events"):
        out.append("thiếu 'events'")
    if m.get("type") == "BVA" and m.get("min") is None and m.get("max") is None:
        out.append("thiếu 'min'/'max'")
    return out


def coverage(m):
    """(covered, feasible, missing descriptions). Missing items count as feasible and uncovered."""
    items = [it for it in m.get("items", []) if not it.get("na")]
    miss = missing_items(m)
    return sum(1 for it in items if it.get("tc")), len(items) + len(miss), miss


def tc_index(modules):
    """tc id -> {"tech": [...], "items": [...]} derived from the models (single source of truth)."""
    idx = {}
    for mod in modules:
        for m in mod.get("models", []) or []:
            rows = [(f"{m.get('id')}:{item_id(it, i)}", it) for i, it in enumerate(m.get("items", []), 1)]
            rows += [(f"{m.get('id')}:{'→'.join(s.get('path', []))}", s) for s in m.get("sequences", []) or []]
            for ref, it in rows:
                for t in it.get("tc") or []:
                    d = idx.setdefault(t, {"tech": [], "items": []})
                    name = MODEL_TYPES.get(m.get("type"), m.get("type"))
                    if name not in d["tech"]:
                        d["tech"].append(name)
                    d["items"].append(ref)
        for tc in mod.get("testcases", []):
            for name in tc.get("technique") or []:
                d = idx.setdefault(tc.get("id"), {"tech": [], "items": []})
                if name not in d["tech"]:
                    d["tech"].append(name)
    return idx


# --------------------------------------------------------------------------
# checks
# --------------------------------------------------------------------------
def check(spec, E, W, info):
    """schema_version >= 2: ISTQB rules are ERRORs. Older specs: quality smells only, summarised."""
    v2 = int(spec.get("schema_version", 1) or 1) >= 2
    mods = [m for m in spec.get("modules", []) if not m.get("planned_only")]
    idx = tc_index(mods)
    by_id = {tc.get("id"): tc for m in mods for tc in m.get("testcases", [])}
    smells = {}

    def smell(kind, tid, hard=False):
        smells.setdefault((kind, hard), []).append(tid)

    signatures = {}
    for m in mods:
        for tc in m.get("testcases", []):
            tid = tc.get("id", "?")
            steps, exp, pre = tc.get("steps"), tc.get("expected"), text(tc.get("precondition"))
            body = text(steps) + "\n" + pre
            ui = str(tc.get("layer", "")).strip().upper() == "UI/UX"
            if ui:
                exp = None                 # column F is the Figma link, a leftover "expected" is not shown
                if re.search(r"(?m)^Observe", text(steps)):
                    smell("UI/UX còn bước 'Observe: …' tả giao diện → chỉ ghi thao tác tới trạng thái, frame Figma là expected", tid)
                orc = tc.get("oracle") or []
                if tc.get("figma_url") and orc and "Figma" not in orc:
                    smell("UI/UX có figma_url nhưng oracle thiếu Figma", tid, True)
                if tc.get("figma_missing") and "Figma" in orc:
                    smell("UI/UX chưa có frame (figma_missing) nhưng oracle ghi Figma", tid, True)
            if PLACEHOLDER.search(body + "\n" + text(exp)):
                smell("chỉ giữ chỗ, không có mục tiêu test riêng → xoá, chỉ để lối vào hoặc tham chiếu (tiêu chí Cần thiết)", tid, True)
            sig = (body.strip().lower(), text(tc.get("test_data")).strip().lower(),
                   # many UI/UX TCs share one frame: the inspected item is named by the title
                   str(tc.get("title")).lower() if ui else text(exp).strip().lower())
            if sig in signatures:
                smell("trùng hoàn toàn với TC khác → xoá bớt (Cần thiết)", f"{tid}={signatures[sig]}", True)
            signatures.setdefault(sig, tid)
            if ENV_CHANGE.search(body) and not text(tc.get("postcondition")).strip() and not RESTORES.search(text(steps)):
                smell("đổi môi trường máy nhưng thiếu postcondition khôi phục → TC sau bị sai lây (Đầy đủ)", tid, True)
            if isinstance(steps, list) and len(steps) > MAX_STEPS:
                smell(f"hơn {MAX_STEPS} bước → tách nhỏ (Ngắn gọn)", tid)
            if isinstance(exp, list) and len(exp) > MAX_EXPECTED:
                smell(f"hơn {MAX_EXPECTED} expected → tách theo hành vi (Ngắn gọn)", tid)
            if any(v in body.lower() for v in VAGUE_INPUT):
                smell("bước/precondition có từ mơ hồ (một vài, một số, phù hợp, nếu cần…) → ghi số/giá trị (Chính xác)", tid)
            if TC_REF.search(body):
                smell("phụ thuộc TC khác trong bước/precondition → viết đủ trạng thái đầu để chạy độc lập (Khả thi)", tid)
            if v2:
                _check_tc_v2(tc, tid, m, idx, smell, E)
    for (kind, hard), ids in smells.items():
        msg = f"[Chất lượng TC] {len(ids)} TC {kind}: {', '.join(ids[:12])}{' …' if len(ids) > 12 else ''}"
        (E if hard and v2 else W)(msg)

    if not v2:
        W("Spec chưa có \"schema_version\": 2 → chưa kiểm rủi ro, oracle, độ phủ theo kỹ thuật "
          "(xem references/istqb-criteria.md §8 để nâng cấp)")
    for m in mods:
        if v2 or m.get("risks") or m.get("models"):
            _check_module(m, by_id, v2, E, W, info)


def _check_tc_v2(tc, tid, m, idx, smell, E):
    risks = {r.get("id"): r for r in m.get("risks", []) or []}
    refs = tc.get("risks") or []
    if not refs:
        smell("thiếu risks → không biết TC giảm rủi ro nào (Truy vết, Cần thiết)", tid, True)
    for r in refs:
        if r not in risks:
            E(f"[{m.get('code')}] {tid} risk {r} chưa khai trong risks của epic")
    if not tc.get("priority"):
        smell("thiếu priority", tid, True)
    levels = [risk_level(risks[r]) for r in refs if r in risks and risk_level(risks[r])]
    if levels and tc.get("priority") in PRIORITIES:
        if PRIORITIES.index(tc["priority"]) < min(PRIORITIES.index(x) for x in levels):
            smell("priority cao hơn mức rủi ro mà nó phủ → sửa priority, hoặc đánh giá lại rủi ro", tid)
    orc = tc.get("oracle") or []
    if not orc:
        smell("thiếu oracle (căn cứ để nói expected là ĐÚNG)", tid, True)
    for o in orc:
        if o not in ORACLES:
            E(f"[{m.get('code')}] {tid} oracle {o!r} (chỉ: {', '.join(ORACLES)})")
    if orc == ["APK"] and tc.get("priority") in PRIORITIES[:2] and "TBC" not in text(tc.get("expected")):
        smell("Nghiêm trọng/Cao mà oracle chỉ là APK → thêm oracle thứ hai, hoặc TBC + câu hỏi Dev", tid, True)
    allowed = OTHER_TECHNIQUES + list(MODEL_TYPES.values())
    for t in tc.get("technique") or []:
        if t not in allowed:
            E(f"[{m.get('code')}] {tid} technique {t!r} (chỉ: {', '.join(allowed)})")
    if tid not in idx:
        smell("không thuộc model nào và không khai technique", tid, True)


def _check_module(m, by_id, v2, E, W, info):
    code = m.get("code", "")
    where = f"[{code}]"
    H = E if v2 else W
    risks = m.get("risks", []) or []
    models = m.get("models", []) or []
    if not risks:
        H(f"{where} chưa phân tích rủi ro (risks rỗng)")
    if not models:
        H(f"{where} chưa có model độ phủ nào (models rỗng) → không đo được độ phủ")
    own = {tc.get("id") for tc in m.get("testcases", [])}
    level = {}
    for rid, n in Counter(r.get("id") for r in risks).items():
        if n > 1 or not re.fullmatch(rf"R-{code}-\d{{2}}", rid or ""):
            E(f"{where} risk id {rid!r} trùng hoặc sai dạng R-{code}-01")
    for r in risks:
        lv = level[r.get("id")] = risk_level(r)
        if not lv:
            E(f"{where} {r.get('id')} likelihood/impact phải là 1–3")
            continue
        if not r.get("rationale"):
            W(f"{where} {r['id']} thiếu rationale (vì sao cho điểm likelihood/impact như vậy)")
        if r.get("quality") not in QUALITY:
            W(f"{where} {r['id']} quality {r.get('quality')!r} không thuộc ISO 25010: {', '.join(QUALITY)}")
        cover = [tc for tc in m.get("testcases", []) if r["id"] in (tc.get("risks") or [])]
        if not cover and not r.get("accept"):
            (H if lv in PRIORITIES[:2] else W)(f"{where} {r['id']} ({lv}) không có TC nào phủ")
        elif cover and all(PRIORITIES.index(tc["priority"]) > PRIORITIES.index(lv)
                           for tc in cover if tc.get("priority") in PRIORITIES):
            W(f"{where} {r['id']} mức {lv} nhưng mọi TC phủ nó đều có priority thấp hơn")

    invalid_by_tc = Counter()
    for mid, n in Counter(x.get("id") for x in models).items():
        if n > 1 or not re.fullmatch(rf"MD-{code}-\d{{2}}", mid or ""):
            E(f"{where} model id {mid!r} trùng hoặc sai dạng MD-{code}-01")
    for x in models:
        w = f"{where} {x.get('id')}"
        if x.get("type") not in MODEL_TYPES:
            E(f"{w} type {x.get('type')!r} (chỉ: {', '.join(MODEL_TYPES)})")
            continue
        for f in model_faults(x):
            E(f"{w} model sai: {f}")
        lvls = [level.get(r) for r in x.get("risks") or [] if level.get(r)]
        for r in x.get("risks") or []:
            if r not in level:
                E(f"{w} risk {r} chưa khai")
        high = any(lv in PRIORITIES[:2] for lv in lvls)
        if v2 and not lvls:
            E(f"{w} thiếu risks → không chọn được mức phủ")
        crit = str(x.get("criterion") or "")
        if "Nghiêm trọng" in lvls:
            if x["type"] == "BVA" and not crit.startswith("3"):
                W(f"{w} rủi ro Nghiêm trọng nên dùng BVA 3-value")
            if x["type"] == "STATE" and "1-switch" not in crit and "round-trip" not in crit:
                W(f"{w} rủi ro Nghiêm trọng nên thêm 1-switch hoặc round-trip")
            if x["type"] == "DT" and any("-" in it.get("when", {}).values() for it in x.get("items", [])):
                W(f"{w} rủi ro Nghiêm trọng: không rút gọn bảng quyết định bằng '-'")
        rows = [(item_id(it, i), it) for i, it in enumerate(x.get("items", []), 1)]
        for iid, n in Counter(i for i, _ in rows).items():
            if n > 1:
                E(f"{w} item id {iid} trùng")
        for iid, it in rows + [("→".join(s.get("path", [])), s) for s in x.get("sequences", []) or []]:
            for t in it.get("tc") or []:
                if t not in by_id:
                    E(f"{w}:{iid} trỏ TC {t} không tồn tại")
                elif t not in own:
                    W(f"{w}:{iid} trỏ TC của epic khác ({t})")
            state = [k for k in ("tc", "na", "accept") if it.get(k)]
            if not state:
                (H if high else W)(f"{w}:{iid} chưa phủ, chưa khai na/accept — {it.get('desc') or it.get('value') or ''}")
            elif len(state) > 1:
                E(f"{w}:{iid} chỉ được một trong tc/na/accept")
            if it.get("invalid") or (x["type"] == "STATE" and "to" in it and it["to"] is None):
                invalid_by_tc.update(it.get("tc") or [])
        done, total, miss = coverage(x)
        if miss:
            (H if high else W)(f"{w} {MODEL_TYPES[x['type']]} thiếu {len(miss)} coverage item: "
                               f"{'; '.join(miss[:6])}{' …' if len(miss) > 6 else ''}")
        info.append(f"{code} {x.get('id')} {MODEL_TYPES[x['type']]} [{crit or 'mặc định'}] "
                    f"phủ {done}/{total} ({done * 100 // total if total else 0}%)")
    for t, n in invalid_by_tc.items():
        if n > 1:
            W(f"{where} {t} gộp {n} giá trị/chuyển trạng thái KHÔNG hợp lệ → tách ra, tránh lỗi này che lỗi kia")


def check_apk(spec, facts, E, W):
    """Configuration + completeness checks against apk_facts.json."""
    bi, badging = spec.get("build_info", {}), facts.get("badging", {})
    pairs = [("version_code", badging.get("versionCode")), ("version_name", badging.get("versionName"))]
    for k, v in pairs:
        if v and bi.get(k) and str(v) != str(bi[k]):
            E(f"build_info.{k} = {bi[k]} nhưng APK là {v} → bộ TC không khớp bản build")
    if any(m.get("planned_only") for m in spec.get("modules", [])):
        return
    blob = json.dumps(spec, ensure_ascii=False)
    perms = [p.rsplit(".", 1)[-1] for p in (facts.get("permissions", {}).get("runtime") or {})]
    for label, names in (("quyền runtime", perms), ("key Remote Config", list(facts.get("rc_defaults") or {}))):
        lost = [n for n in names if n not in blob]
        if lost:
            W(f"[Đủ chức năng] {len(lost)}/{len(names)} {label} không được nhắc ở đâu trong spec: "
              f"{', '.join(lost[:15])}{' …' if len(lost) > 15 else ''}")


# --------------------------------------------------------------------------
# item generation
# --------------------------------------------------------------------------
def generate(m):
    t = m.get("type")
    if t == "BVA":
        lo, hi = m.get("min"), m.get("max")
        items = [{"value": v, **({"invalid": True} if (lo is not None and v < lo) or (hi is not None and v > hi) else {})}
                 for v in bva_values(m)]
    elif t == "DT":
        c = m["conditions"]
        items = [{"when": dict(zip(c, vals)), "then": ""} for vals in itertools.product(*c.values())]
    elif t == "STATE":
        known = {(i["from"], i["event"]): i for i in m.get("items", [])}
        items = [known.get((s, e), {"from": s, "event": e, "to": None}) for s in m["states"] for e in m["events"]]
    elif t == "CRUD":
        items = [{"entity": e, "op": op, "desc": ""} for e in m["entities"] for op in "CRUD"]
    elif t == "PAIRWISE":
        goal, names = pairwise_goal(m)
        size = 1
        for v in m["params"].values():
            size *= len(v)
        if size > 200000:
            sys.exit(f"{size} tổ hợp — giảm giá trị bằng phân vùng tương đương trước")
        combos = [dict(zip(names, v)) for v in itertools.product(*m["params"].values())]
        combos = [c for c in combos if not any(all(c.get(k) == v for k, v in ex.items() if k != "why") for ex in m.get("exclude", []))]
        items = []
        while goal and combos:
            best = max(combos, key=lambda c: len(_pairs(c, names) & goal))
            gain = _pairs(best, names) & goal
            if not gain:
                break
            goal -= gain
            items.append({"values": best})
    else:
        sys.exit(f"gen chỉ hỗ trợ BVA, DT, STATE, CRUD, PAIRWISE (nhận {t})")
    out = dict(m)
    out["items"] = [{"id": it.get("id") or f"C{i}", **{k: v for k, v in it.items() if k != "id"}, "tc": it.get("tc", [])}
                    for i, it in enumerate(items, 1)]
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["gen"])
    ap.add_argument("model")
    a = ap.parse_args()
    with open(a.model, encoding="utf-8") as fh:
        print(json.dumps(generate(json.load(fh)), ensure_ascii=False, indent=2))
