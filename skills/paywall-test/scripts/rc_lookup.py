#!/usr/bin/env python3
"""Đọc file Remote Config (JSON export Firebase) -> paywall nào đang gắn ở đâu, theo điều kiện quốc gia.

    python3 -I rc_lookup.py <rc.json> --pw FS_38 --build 442 [--country VN] [--key paywall_main_icon_pro ...]

In ra:
  - version / thời gian cập nhật của template
  - mọi khoá paywall có giá trị hiệu lực "name" == --pw (kèm condition quyết định, product id, offer, CTA)
  - giá trị hiệu lực của onboarding_name + các khoá "cùng nghĩa" paywall onboarding
  - các khoá --key người dùng hỏi thêm
  - CẢNH BÁO: tên OB_xx ở paywall_onboarding (app bỏ qua onboarding), pw không gắn ở đâu, ...

Giá trị hiệu lực = condition đứng TRƯỚC trong template và đúng với máy. Danh sách condition đúng với
từng quốc gia lấy từ biểu thức `device.country in [...]` (+ condition không xét quốc gia như phiên bản app).
"""
import argparse, json, re, sys

ONB_KEYS = ["paywall_onboarding", "paywall_onboarding_name", "remote_ui_paywall_onboarding", "onboarding_name"]


def load(path):
    d = json.load(open(path, encoding="utf-8"))
    params = dict(d.get("parameters", {}))
    for g in d.get("parameterGroups", {}).values():
        params.update(g.get("parameters", {}))
    return d, params


def true_conditions(conds, country, build, notes):
    """Condition đúng với máy ở `country` và versionCode `build`.
    Chỉ hiểu các vế: app.id == …, device.country in […], app.build.>=([…]) nối bằng &&.
    Condition có vế khác (userProperty, percent, firebase id, OR…) coi là KHÔNG đúng với máy test."""
    ok = []
    for c in conds:
        e = c.get("expression", "")
        parts = [p.strip() for p in e.split("&&")]
        good = True
        for p in parts:
            if re.fullmatch(r"app\.id\s*==\s*'[^']+'", p):
                continue
            m = re.fullmatch(r"device\.country in \[([^\]]*)\]", p)
            if m:
                good &= f"'{country}'" in m.group(1)
                continue
            m = re.fullmatch(r"app\.build\.>=\(\['(\d+)'\]\)", p)
            if m:
                if build is None:
                    notes.add(f"chưa có --build: giả định đúng các condition app.build>={m.group(1)} ({c['name']})")
                else:
                    good &= build >= int(m.group(1))
                continue
            good = False
        if good:
            ok.append(c["name"])
    return ok


def effective(p, active):
    cv = p.get("conditionalValues", {})
    for n in active:
        if n in cv and "value" in cv[n]:
            return n, cv[n]["value"]
    return "default", p.get("defaultValue", {}).get("value")


def as_json(v):
    try:
        return json.loads(v) if isinstance(v, str) and v.strip().startswith("{") else None
    except ValueError:
        return None


def describe(v):
    j = as_json(v)
    if not j:
        return str(v)[:120]
    ids = j.get("productInfo", {}).get("ids", [])
    prods = ", ".join(f"{i.get('type')}:{i.get('originId')}" + (f" (offer {i['offerId']})" if i.get("offerId") else "")
                      + (f" sale {i['saleId']}" if i.get("saleId") else "") for i in ids)
    sel = j.get("productInfo", {}).get("selectedPosition")
    cta = j.get("cta") or {}
    bg = cta.get("background") or {}
    ctas = (f" | CTA bg {bg.get('solidColor')} chữ {cta.get('contentColor')} cao {cta.get('height')} bo {bg.get('cornerRadius')}"
            f" content='{cta.get('content')}'") if cta else ""
    return f"name={j.get('name')} | {prods} | chọn sẵn #{sel}{ctas}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rc")
    ap.add_argument("--pw", required=True, help="tên paywall trong RC, vd FS_38")
    ap.add_argument("--country", default="VN")
    ap.add_argument("--key", action="append", default=[])
    ap.add_argument("--build", type=int, help="versionCode của APK đang test, vd 442")
    a = ap.parse_args()

    d, params = load(a.rc)
    conds = d.get("conditions", [])
    notes = set()
    active = true_conditions(conds, a.country, a.build, notes)
    ver = d.get("version", {})
    print(f"Remote Config bản {ver.get('versionNumber')} cập nhật {ver.get('updateTime')} — "
          f"điều kiện đúng ({a.country}, build {a.build or '?'}): {', '.join(active)}\n")

    warn = sorted(notes)
    hits = []
    for k, p in sorted(params.items()):
        src, v = effective(p, active)
        j = as_json(v)
        if j and j.get("name") == a.pw:
            hits.append((k, src, v))
    print(f"== Khoá đang hiện {a.pw} với {a.country}:")
    for k, src, v in hits:
        print(f"  {k}  [{src}]\n     {describe(v)}")
    if not hits:
        print("  (không khoá nào)")
        warn.append(f"{a.pw} chưa gắn vào khoá nào cho {a.country} — kiểm lại tên (FS_xx) hoặc file RC đã export lại chưa")

    print("\n== Onboarding:")
    for k in ONB_KEYS:
        if k in params:
            src, v = effective(params[k], active)
            print(f"  {k:30} [{src}] {describe(v)}")
    src, v = effective(params.get("paywall_onboarding", {}), active)
    j = as_json(v) or {}
    if str(j.get("name", "")).startswith("OB_"):
        warn.append(f"paywall_onboarding đang là {j['name']} — tên OB_xx làm app BỎ QUA onboarding (dev chốt dùng FS_xx)")

    for k in a.key:
        if k in params:
            src, v = effective(params[k], active)
            print(f"\n== {k} [{src}]\n  {describe(v)}")
        else:
            print(f"\n== {k}: không có trong RC")

    # các nơi khác nhắc tới pw (ở condition không hiệu lực) — giúp phát hiện set nhầm condition
    other = [(k, n) for k, p in params.items() for n, cv in p.get("conditionalValues", {}).items()
             if n not in active and (as_json(cv.get("value")) or {}).get("name") == a.pw]
    if other:
        print(f"\n== {a.pw} còn được set ở condition KHÔNG áp dụng cho {a.country}:")
        for k, n in other[:20]:
            print(f"  {k} @ {n}")

    if warn:
        print("\n!! CẢNH BÁO")
        for w in warn:
            print("  - " + w)


if __name__ == "__main__":
    sys.exit(main())
