#!/usr/bin/env python3
"""Mobile checklist: every item of assets/mobile-checklist.json must be answered. See references/mobile-testing.md.

An item is answered by exactly one kind of state:
    testcases[].mobile = ["NET-1"]              a TC covers it (declared on the TC, so --fix-ids never breaks it)
    workbook.json "mobile": {"HW-4": {...}}     one of  "charter": ["CH-01"] | "na": "<why>" | "accept": "<why>"

schema_version >= 3 -> unanswered items are ERRORs (WARNING for older specs and partial runs).

CLI - which existing TCs look like they cover an item (candidates only, read the TC before tagging it):
    python mobile_checks.py suggest <spec_dir>
"""
import json
import os
import re
import sys

ASSET = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "mobile-checklist.json")
STATES = ("charter", "na", "accept")
MAX_TAGS = 3          # one TC = one behaviour; more tags than this means tags were added to fill the list


def checklist():
    with open(ASSET, encoding="utf-8") as f:
        return json.load(f)["items"]


def _live(spec):
    return [m for m in spec.get("modules", []) if not m.get("planned_only")]


def _body(tc):
    keys = ("title", "object", "precondition", "steps", "expected", "test_data")
    return "\n".join("\n".join(map(str, v)) if isinstance(v, list) else str(v or "") for v in map(tc.get, keys))


def tagged(spec):
    """item id -> [tc id]"""
    out = {}
    for m in _live(spec):
        for tc in m.get("testcases", []):
            for i in tc.get("mobile") or []:
                out.setdefault(i, []).append(tc.get("id"))
    return out


def rows(spec):
    """(item, tc ids, state, reason) - state is 'tc', one of STATES, or '' when unanswered."""
    tags, decl = tagged(spec), spec.get("mobile") or {}
    out = []
    for it in checklist():
        d = decl.get(it["id"])
        d = d if isinstance(d, dict) else {}
        state = "tc" if tags.get(it["id"]) else next((s for s in STATES if d.get(s)), "")
        out.append((it, tags.get(it["id"], []), state, d.get(state, "")))
    return out


def check(spec, E, W, info):
    v3 = int(spec.get("schema_version", 1) or 1) >= 3
    partial = any(m.get("planned_only") for m in spec.get("modules", []))
    decl, tags = spec.get("mobile") or {}, tagged(spec)
    if not v3 and not decl and not tags:
        W("[Mobile] chưa trả lời danh sách mobile (pin, đổi mạng, TalkBack, hiệu năng, tai nghe…) → "
          "xem references/mobile-testing.md, rồi đặt \"schema_version\": 3")
        return
    H = E if v3 and not partial else W
    known = {it["id"]: it for it in checklist()}
    charters = {c.get("id") for c in spec.get("charters", [])}
    for i, d in decl.items():
        if i not in known:
            E(f"[Mobile] mục {i!r} không có trong assets/mobile-checklist.json")
            continue
        got = [s for s in STATES if isinstance(d, dict) and d.get(s)]
        if len(got) != 1 or tags.get(i):
            E(f"[Mobile] {i} chỉ được một trong: TC gắn mobile, charter, na, accept")
            continue
        val = d[got[0]]
        if got[0] == "charter":
            lost = [c for c in (val if isinstance(val, list) else [val]) if c not in charters]
            if lost:
                E(f"[Mobile] {i} trỏ charter không tồn tại: {', '.join(map(str, lost))}")
        elif len(str(val).strip()) < 10:
            E(f"[Mobile] {i} {got[0]} thiếu lý do cụ thể")
    for m in _live(spec):
        for tc in m.get("testcases", []):
            mine = tc.get("mobile") or []
            if len(mine) > MAX_TAGS:
                W(f"[Mobile] {tc.get('id')} gắn {len(mine)} mục → gắn cho đủ? Một TC chỉ kiểm một hành vi")
            for i in mine:
                if i not in known:
                    E(f"[Mobile] {tc.get('id')} gắn mục {i!r} không có trong assets/mobile-checklist.json")
                elif not re.search(known[i]["match"], _body(tc), re.I):
                    W(f"[Mobile] {tc.get('id')} gắn {i} ({known[i]['name']}) nhưng nội dung không nhắc tới → gắn nhầm?")
    todo = [f"{it['id']} {it['name']}" for it, _, state, _ in rows(spec) if not state]
    if todo:
        H(f"[Mobile] {len(todo)}/{len(known)} mục chưa trả lời (cần TC, charter, na hoặc accept): {'; '.join(todo)}")
    n = {s: sum(1 for r in rows(spec) if r[2] == s) for s in ("tc",) + STATES}
    info.append(f"Mobile: {n['tc']} mục có TC · {n['charter']} charter · {n['accept']} chấp nhận không test · "
                f"{n['na']} không áp dụng / {len(known)}")

    dp = spec.get("device_portfolio") or {}
    if not dp.get("devices") or not str(dp.get("basis") or "").strip():
        H("[Mobile] thiếu device_portfolio (basis + devices): chọn máy test theo số liệu nào?")
    else:
        for d in dp["devices"]:
            lack = [k for k in ("model", "os", "screen", "why") if not str(d.get(k) or "").strip()]
            if lack:
                H(f"[Mobile] máy test {d.get('model', '?')} thiếu {', '.join(lack)}")


def check_apk(spec, facts, W):
    """An item declared N/A although the APK carries a signal for it."""
    p = facts.get("permissions", {})
    have = " ".join(list(p.get("runtime") or {}) + list(p.get("special") or {}) + list(p.get("install_time") or [])
                    + list(facts.get("sdk_signals") or {}))
    for it, _, state, _ in rows(spec):
        hit = [s for s in it["signals"] if s in have]
        if state == "na" and hit:
            W(f"[Mobile] {it['id']} khai na nhưng APK có {', '.join(hit)} → xem lại, có thể phải là TC hoặc accept")


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "suggest":
        sys.exit(__doc__)
    from validate_spec import load_spec
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    spec_, _ = load_spec(sys.argv[2])
    tcs = [tc for m_ in _live(spec_) for tc in m_.get("testcases", [])]
    for it_, ids, state_, _ in rows(spec_):
        found = [tc for tc in tcs if re.search(it_["match"], _body(tc), re.I)]
        print(f"{it_['id']:7} {it_['name']} — {state_ or 'CHƯA TRẢ LỜI'} · {len(found)} TC nhắc tới")
        found.sort(key=lambda tc: not re.search(it_["match"], str(tc.get("title")), re.I))     # title hits first
        for tc in found[:4]:
            print(f"          {tc.get('id')} {tc.get('title')}")
