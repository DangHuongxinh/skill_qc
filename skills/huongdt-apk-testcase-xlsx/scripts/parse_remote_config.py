#!/usr/bin/env python3
"""Normalize a Remote Config export and cross-check it against the APK.

Accepts:
  * Firebase RC template JSON (Console → "Download config file" / REST
    `remoteConfig` template): {"parameters": {...}, "parameterGroups": {...},
    "conditions": [...], "version": {...}}
  * A flat {"key": value} JSON (e.g. a debug dump of current values)

Usage:
    python parse_remote_config.py <rc.json> <out_dir> [--apk-facts apk_facts.json]

Outputs (in out_dir):
    rc_matrix.json   one entry per key: type, server default, conditional values,
                     APK default, used-in-code flag, and test hints
    rc_matrix.md     readable table + the cross-check findings (gap candidates)
"""
import argparse
import json
import os
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def infer_type(value, declared=None):
    if declared:
        return declared.upper()
    if value is None:
        return "UNKNOWN"
    if isinstance(value, bool):
        return "BOOLEAN"
    if isinstance(value, (int, float)):
        return "NUMBER"
    s = str(value).strip()
    if s.lower() in ("true", "false"):
        return "BOOLEAN"
    try:
        float(s)
        return "NUMBER"
    except ValueError:
        pass
    if s[:1] in "{[":
        try:
            json.loads(s)
            return "JSON"
        except ValueError:
            return "STRING(json-like, invalid)"
    return "STRING"


def value_of(v):
    """Firebase stores {"value": "..."} or {"useInAppDefault": true}."""
    if isinstance(v, dict):
        if v.get("useInAppDefault"):
            return "<useInAppDefault>"
        if "value" in v:
            return v["value"]
        if "personalizationValue" in v:
            return "<personalization>"
        if "rolloutValue" in v:
            return v["rolloutValue"].get("value", "<rollout>")
    return v


def load(path):
    with open(path, encoding="utf-8-sig") as f:
        data = json.load(f)
    params = {}
    groups = {}
    conditions = []
    version = None
    if isinstance(data, dict) and ("parameters" in data or "parameterGroups" in data):
        for k, p in (data.get("parameters") or {}).items():
            params[k] = p
            groups[k] = ""
        for g, gd in (data.get("parameterGroups") or {}).items():
            for k, p in (gd.get("parameters") or {}).items():
                params[k] = p
                groups[k] = g
        conditions = data.get("conditions") or []
        version = data.get("version")
        flat = False
    elif isinstance(data, dict):
        for k, v in data.items():
            params[k] = {"defaultValue": {"value": v if isinstance(v, str) else json.dumps(v)}}
            groups[k] = ""
        flat = True
    else:
        sys.exit("ERROR: unsupported Remote Config JSON shape")
    return params, groups, conditions, version, flat


def hints_for(entry):
    t = entry["type"]
    h = []
    if t == "BOOLEAN":
        h.append("Test 2 nhánh true/false; xác nhận nhánh nào đang chạy với giá trị server hiện tại")
    elif t == "NUMBER":
        h.append("Test giá trị server hiện tại + biên (0, âm, rất lớn) nếu code dùng làm ngưỡng/đếm/thời gian")
    elif t.startswith("JSON"):
        h.append("Test JSON hiện tại + thiếu field + sai kiểu + JSON hỏng → app phải dùng default, không văng")
    else:
        h.append("Test từng giá trị/variant đang có; giá trị lạ không có trong code → app phải về default")
    if entry["conditional"]:
        h.append(f"{len(entry['conditional'])} giá trị theo điều kiện → mỗi variant ít nhất 1 TC (pairwise nếu nhiều key)")
    h.append("Fetch fail/offline lần đầu → app dùng APK default"
             + (f" = {entry['apk_default']!r}" if entry.get("apk_default") not in (None, "") else " (APK không có default → TBC)"))
    return h


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rc_json")
    ap.add_argument("out_dir")
    ap.add_argument("--apk-facts", help="apk_facts.json from extract_apk.py for cross-checking")
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)

    params, groups, conditions, version, flat = load(args.rc_json)

    apk_defaults, dex_strings = {}, set()
    if args.apk_facts:
        with open(args.apk_facts, encoding="utf-8") as f:
            facts = json.load(f)
        apk_defaults = facts.get("rc_defaults", {})
        ds = os.path.join(os.path.dirname(args.apk_facts), "dex_strings.txt")
        if os.path.exists(ds):
            with open(ds, encoding="utf-8") as f:
                dex_strings = set(f.read().splitlines())

    entries = []
    for k in sorted(params):
        p = params[k]
        default = value_of(p.get("defaultValue"))
        cond = {c: value_of(v) for c, v in (p.get("conditionalValues") or {}).items()}
        e = {
            "key": k,
            "group": groups.get(k, ""),
            "type": infer_type(default, p.get("valueType")),
            "server_default": default,
            "conditional": cond,
            "description": p.get("description", ""),
            "apk_default": apk_defaults.get(k),
            "in_apk_defaults": k in apk_defaults,
            "in_dex": (k in dex_strings) if dex_strings else None,
        }
        e["hints"] = hints_for(e)
        entries.append(e)

    # keys that only exist in the APK defaults
    only_apk = sorted(set(apk_defaults) - set(params))

    def norm(v):
        s = str(v).strip()
        try:
            return json.dumps(json.loads(s), sort_keys=True)
        except ValueError:
            return s

    findings = []
    for e in entries:
        if dex_strings and not e["in_dex"] and not e["in_apk_defaults"]:
            findings.append(f"`{e['key']}` có trên server nhưng KHÔNG thấy trong code/defaults APK → có thể key cũ hoặc tên được ghép động (hỏi Dev)")
        if e["in_apk_defaults"] and e["apk_default"] is not None and norm(e["apk_default"]) != norm(e["server_default"]) \
                and e["server_default"] != "<useInAppDefault>":
            findings.append(f"`{e['key']}` server ≠ APK default → hành vi online và offline-lần-đầu khác nhau, cần TC cho cả hai")
        if e["type"] == "STRING(json-like, invalid)":
            findings.append(f"`{e['key']}` trông như JSON nhưng parse lỗi → TC: app không văng khi nhận giá trị này")
    for k in only_apk:
        short = " ".join(str(apk_defaults[k]).split())[:60]
        findings.append(f"`{k}` chỉ có trong APK defaults, server không set → app luôn chạy giá trị mặc định `{short}`")

    out = {"source": os.path.abspath(args.rc_json), "flat_input": flat, "version": version,
           "conditions": conditions, "parameters": entries, "only_in_apk_defaults": only_apk,
           "findings": findings}
    with open(os.path.join(args.out_dir, "rc_matrix.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    L = ["# Remote Config matrix", ""]
    if version:
        L.append(f"- Version: {version.get('versionNumber')} · cập nhật {version.get('updateTime')} · bởi {version.get('updateUser', {}).get('email', '?')}")
    L.append(f"- Số key server: {len(entries)} · chỉ có trong APK: {len(only_apk)} · điều kiện: {len(conditions)}")
    if conditions:
        L.append("- Điều kiện: " + "; ".join(f"`{c.get('name')}` = {c.get('expression')}" for c in conditions))
    L.append("")
    L.append("| Key | Nhóm | Kiểu | Server default | Variant theo điều kiện | APK default | Code dùng |")
    L.append("|---|---|---|---|---|---|---|")
    for e in entries:
        sd = str(e["server_default"]).replace("\n", " ").replace("|", "\\|")[:80]
        cv = "; ".join(f"{c}={str(v)[:30]}" for c, v in e["conditional"].items()).replace("|", "\\|")
        ad = "" if e["apk_default"] is None else str(e["apk_default"]).replace("\n", " ").replace("|", "\\|")[:60]
        used = "?" if e["in_dex"] is None else ("✓" if e["in_dex"] else "✗")
        L.append(f"| `{e['key']}` | {e['group']} | {e['type']} | {sd} | {cv} | {ad} | {used} |")
    L.append("")
    L.append("## Phát hiện cần xử lý (→ TC / câu hỏi Dev / Gap)")
    L.extend(f"- {x}" for x in findings) if findings else L.append("- (không có)")
    with open(os.path.join(args.out_dir, "rc_matrix.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    print(f"OK: {len(entries)} keys, {len(only_apk)} APK-only keys, {len(findings)} findings -> {args.out_dir}")


if __name__ == "__main__":
    main()
