#!/usr/bin/env python3
"""Static fact extraction from an Android APK — the "source of truth" layer.

Uses only `aapt2` (from Android SDK build-tools) + a built-in DEX string-table
parser, so it works without apktool/jadx. Everything it prints is evidence the
test-case writer can cite (manifest component, resource string, dex string).

Usage:
    python extract_apk.py <app.apk|.xapk|.apks> <out_dir> [--aapt2 PATH]

Outputs (in out_dir):
    apk_facts.json      machine-readable facts (badging, manifest components,
                        deeplinks, widgets, RC defaults, SDK signals, class list…)
    apk_facts.md        human summary to read first
    strings.tsv         every string resource: name <TAB> locale <TAB> value
    dex_strings.txt     every string constant found in classes*.dex (grep me)
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ANDROID_NS = "http://schemas.android.com/apk/res/android:"

# package prefix (slash form, as in dex type descriptors) -> human label
SDK_SIGNATURES = {
    "com/google/firebase/remoteconfig": "Firebase Remote Config",
    "com/google/firebase/analytics": "Firebase Analytics",
    "com/google/firebase/crashlytics": "Firebase Crashlytics",
    "com/google/firebase/messaging": "Firebase Cloud Messaging (push)",
    "com/google/firebase/auth": "Firebase Auth",
    "com/google/firebase/firestore": "Firebase Firestore",
    "com/google/firebase/database": "Firebase Realtime Database",
    "com/android/billingclient": "Google Play Billing (IAP/subscription)",
    "com/revenuecat": "RevenueCat (IAP)",
    "com/google/android/gms/ads": "Google Mobile Ads / AdMob",
    "com/applovin": "AppLovin (ads)",
    "com/ironsource": "ironSource (ads)",
    "com/unity3d/ads": "Unity Ads",
    "com/facebook/ads": "Meta Audience Network (ads)",
    "com/vungle": "Vungle/Liftoff (ads)",
    "com/mbridge": "Mintegral (ads)",
    "com/bytedance/sdk/openadsdk": "Pangle (ads)",
    "com/appsflyer": "AppsFlyer (attribution)",
    "com/adjust/sdk": "Adjust (attribution)",
    "io/branch": "Branch (deeplink/attribution)",
    "com/facebook/FacebookSdk": "Facebook SDK",
    "com/google/android/play/core/review": "Play In-App Review (rate app)",
    "com/google/android/play/core/appupdate": "Play In-App Update",
    "com/google/android/play/core/splitinstall": "Play Feature Delivery",
    "com/google/android/gms/auth/api/signin": "Google Sign-In",
    "androidx/credentials": "Credential Manager (sign-in)",
    "com/google/api/services/drive": "Google Drive API (sync/backup)",
    "com/google/android/gms/drive": "Google Drive (legacy API)",
    "androidx/biometric": "Biometric prompt (fingerprint/face)",
    "androidx/work": "WorkManager (background jobs)",
    "androidx/room": "Room (local database)",
    "io/realm": "Realm (local database)",
    "androidx/camera": "CameraX",
    "com/google/mlkit": "ML Kit",
    "com/google/android/exoplayer2": "ExoPlayer (video/audio)",
    "androidx/media3": "Media3 player (video/audio)",
    "com/airbnb/lottie": "Lottie animations",
    "retrofit2": "Retrofit (HTTP API)",
    "okhttp3": "OkHttp (HTTP)",
    "io/ktor": "Ktor client (HTTP)",
    "com/google/android/gms/location": "Fused Location",
    "android/graphics/pdf/PdfDocument": "Android PdfDocument (export PDF)",
    "com/itextpdf": "iText (PDF)",
    "com/onesignal": "OneSignal (push)",
    "com/databuckets": "DataBuckets (tracking)",
    "com/braly": "Braly SDK",
}

# dex string literals that hint at a feature
STRING_SIGNALS = {
    "android.intent.action.SEND": "Share sheet (ACTION_SEND)",
    "android.intent.action.CREATE_DOCUMENT": "Save file via SAF (CREATE_DOCUMENT)",
    "android.intent.action.OPEN_DOCUMENT": "Open file via SAF (OPEN_DOCUMENT)",
    "android.speech.action.RECOGNIZE_SPEECH": "Speech recognizer (voice to text)",
    "android.settings.APPLICATION_DETAILS_SETTINGS": "Opens app settings (permission recovery)",
    "android.settings.REQUEST_SCHEDULE_EXACT_ALARM": "Exact alarm permission screen",
    "https://www.googleapis.com/auth/drive": "Google Drive OAuth scope",
}

# runtime ("dangerous") permissions the user is actually asked for — these need TCs.
# Everything else in the manifest is install-time (normal/signature) and needs no permission TC.
RUNTIME_PERMISSIONS = {
    "POST_NOTIFICATIONS", "CAMERA", "RECORD_AUDIO", "READ_EXTERNAL_STORAGE", "WRITE_EXTERNAL_STORAGE",
    "READ_MEDIA_IMAGES", "READ_MEDIA_VIDEO", "READ_MEDIA_AUDIO", "READ_MEDIA_VISUAL_USER_SELECTED",
    "ACCESS_FINE_LOCATION", "ACCESS_COARSE_LOCATION", "ACCESS_BACKGROUND_LOCATION", "READ_CONTACTS",
    "WRITE_CONTACTS", "READ_CALENDAR", "WRITE_CALENDAR", "BLUETOOTH_CONNECT", "BLUETOOTH_SCAN",
    "NEARBY_WIFI_DEVICES", "READ_PHONE_STATE", "CALL_PHONE", "BODY_SENSORS", "ACTIVITY_RECOGNITION",
}
# special-access permissions: granted from a Settings screen, not a dialog — also need TCs
SPECIAL_PERMISSIONS = {"SCHEDULE_EXACT_ALARM", "SYSTEM_ALERT_WINDOW", "MANAGE_EXTERNAL_STORAGE",
                       "REQUEST_INSTALL_PACKAGES", "WRITE_SETTINGS", "USE_FULL_SCREEN_INTENT"}
LIBRARY_LAYOUT_PREFIXES = ("abc_", "mtrl_", "material_", "design_", "m3_", "exo_", "notification_",
                           "select_dialog_", "support_simple_", "custom_dialog", "browser_actions_",
                           "com_facebook_", "admob_", "gma_", "ime_", "image_frame", "preference_",
                           "text_view_with_", "splash_screen_view", "fragment_bottom_sheet_bottom", "ads_")

DANGEROUS_PERMISSION_HINTS = {
    "POST_NOTIFICATIONS": "Thông báo (Android 13+ phải xin)",
    "CAMERA": "Camera",
    "RECORD_AUDIO": "Micro",
    "READ_EXTERNAL_STORAGE": "Bộ nhớ (≤ Android 12)",
    "WRITE_EXTERNAL_STORAGE": "Bộ nhớ ghi (≤ Android 10)",
    "READ_MEDIA_IMAGES": "Ảnh (Android 13+)",
    "READ_MEDIA_VIDEO": "Video (Android 13+)",
    "READ_MEDIA_AUDIO": "Âm thanh (Android 13+)",
    "READ_MEDIA_VISUAL_USER_SELECTED": "Chọn một phần ảnh (Android 14+)",
    "ACCESS_FINE_LOCATION": "Vị trí chính xác",
    "ACCESS_COARSE_LOCATION": "Vị trí xấp xỉ",
    "SCHEDULE_EXACT_ALARM": "Báo thức chính xác (Android 12+)",
    "USE_EXACT_ALARM": "Báo thức chính xác (Android 13+)",
    "USE_BIOMETRIC": "Sinh trắc học",
    "USE_FINGERPRINT": "Vân tay (cũ)",
    "SYSTEM_ALERT_WINDOW": "Hiển thị trên ứng dụng khác",
    "REQUEST_INSTALL_PACKAGES": "Cài gói",
    "READ_CONTACTS": "Danh bạ",
    "BLUETOOTH_CONNECT": "Bluetooth",
    "FOREGROUND_SERVICE": "Dịch vụ tiền cảnh",
    "RECEIVE_BOOT_COMPLETED": "Chạy lại sau khi khởi động máy",
    "com.android.vending.BILLING": "Mua trong ứng dụng",
    "INSTALL_SHORTCUT": "Tạo shortcut màn hình chính",
}


# --------------------------------------------------------------------------
# tooling
# --------------------------------------------------------------------------
def find_aapt2(explicit=None):
    if explicit and os.path.isfile(explicit):
        return explicit
    on_path = shutil.which("aapt2")
    if on_path:
        return on_path
    candidates = []
    for env in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
        if os.environ.get(env):
            candidates.append(os.environ[env])
    candidates.append(os.path.join(os.environ.get("LOCALAPPDATA", ""), "Android", "Sdk"))
    candidates.append(os.path.expanduser("~/Library/Android/sdk"))
    candidates.append(os.path.expanduser("~/Android/Sdk"))
    for sdk in candidates:
        bt = os.path.join(sdk, "build-tools")
        if not os.path.isdir(bt):
            continue
        for ver in sorted(os.listdir(bt), key=_ver_key, reverse=True):
            for name in ("aapt2.exe", "aapt2"):
                p = os.path.join(bt, ver, name)
                if os.path.isfile(p):
                    return p
    return None


def _ver_key(v):
    return [int(x) if x.isdigit() else 0 for x in re.split(r"[.\-]", v)]


def run(cmd):
    r = subprocess.run(cmd, capture_output=True)
    return r.stdout.decode("utf-8", errors="replace")


def unwrap_bundle(path, workdir):
    """.xapk/.apks are zips of apks — return the base apk path."""
    if not path.lower().endswith((".xapk", ".apks")):
        return path
    with zipfile.ZipFile(path) as z:
        apks = [n for n in z.namelist() if n.lower().endswith(".apk")]
        base = next((n for n in apks if os.path.basename(n).lower() in ("base.apk", "base-master.apk")), None)
        if not base:
            base = max(apks, key=lambda n: z.getinfo(n).file_size)
        z.extract(base, workdir)
        return os.path.join(workdir, base)


# --------------------------------------------------------------------------
# aapt2 parsers
# --------------------------------------------------------------------------
def parse_badging(text):
    info = {"permissions": [], "locales": [], "native_code": [], "labels": {}}
    for line in text.splitlines():
        if line.startswith("package:"):
            for k, v in re.findall(r"(\w+)='([^']*)'", line):
                info[k] = v
        elif line.startswith("minSdkVersion:"):
            info["min_sdk"] = line.split(":", 1)[1].strip("'")
        elif line.startswith("targetSdkVersion:"):
            info["target_sdk"] = line.split(":", 1)[1].strip("'")
        elif line.startswith("uses-permission:"):
            m = re.search(r"name='([^']+)'", line)
            if m:
                info["permissions"].append(m.group(1))
        elif line.startswith("launchable-activity:"):
            m = re.search(r"name='([^']+)'", line)
            if m:
                info["launchable_activity"] = m.group(1)
        elif line.startswith("application-label"):
            m = re.match(r"application-label(?:-([\w-]+))?:'(.*)'", line)
            if m:
                info["labels"][m.group(1) or "default"] = m.group(2)
        elif line.startswith("locales:"):
            info["locales"] = re.findall(r"'([^']*)'", line)
        elif line.startswith("native-code:"):
            info["native_code"] = re.findall(r"'([^']*)'", line)
    return info


def parse_xmltree(text):
    """Turn `aapt2 dump xmltree` output into nested dicts {tag, attrs, text, children}."""
    root = {"tag": "#root", "attrs": {}, "children": [], "text": None}
    stack = [(-1, root)]
    for raw in text.splitlines():
        if not raw.strip():
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        line = raw.strip()
        kind, _, rest = line.partition(": ")
        while stack and stack[-1][0] >= indent:
            stack.pop()
        parent = stack[-1][1] if stack else root
        if kind == "E":
            tag = rest.split(" (line=")[0].strip()
            node = {"tag": tag, "attrs": {}, "children": [], "text": None}
            parent["children"].append(node)
            stack.append((indent, node))
        elif kind == "A":
            name, _, value = rest.partition("=")
            name = re.sub(r"\(0x[0-9a-f]+\)$", "", name.replace(ANDROID_NS, "android:"))
            value = value.strip()
            m = re.match(r'^"(.*)" \(Raw: ', value)
            if m:
                value = m.group(1)
            elif value.startswith('"') and value.endswith('"'):
                value = value[1:-1]
            parent["attrs"][name] = value
        elif kind == "T":
            t = rest.strip()
            if len(t) >= 2 and t[0] == t[-1] and t[0] in "'\"":
                t = t[1:-1]
            t = t.replace("\\n", "\n").replace('\\"', '"').replace("\\'", "'")
            parent["text"] = (parent["text"] or "") + t
    return root


def iter_nodes(node, tag=None):
    for ch in node["children"]:
        if tag is None or ch["tag"] == tag:
            yield ch
        yield from iter_nodes(ch, tag)


def manifest_components(tree, package):
    def fq(name):
        if not name:
            return name
        if name.startswith("."):
            return package + name
        if "." not in name:
            return package + "." + name
        return name

    comps = []
    deeplinks = []
    for kind in ("activity", "activity-alias", "service", "receiver", "provider"):
        for n in iter_nodes(tree, kind):
            name = fq(n["attrs"].get("android:name", ""))
            filters = []
            for f in iter_nodes(n, "intent-filter"):
                actions = [a["attrs"].get("android:name") for a in iter_nodes(f, "action")]
                cats = [c["attrs"].get("android:name") for c in iter_nodes(f, "category")]
                datas = [d["attrs"] for d in iter_nodes(f, "data")]
                filters.append({"actions": actions, "categories": cats, "data": datas})
                if "android.intent.action.VIEW" in actions and datas:
                    schemes = [d.get("android:scheme") for d in datas if d.get("android:scheme")]
                    hosts = [d.get("android:host") for d in datas if d.get("android:host")]
                    paths = [d.get("android:path") or d.get("android:pathPrefix") or d.get("android:pathPattern")
                             for d in datas if any(k in d for k in ("android:path", "android:pathPrefix", "android:pathPattern"))]
                    deeplinks.append({"component": name, "schemes": schemes, "hosts": hosts, "paths": paths,
                                      "auto_verify": f["attrs"].get("android:autoVerify")})
            meta = {m["attrs"].get("android:name"): m["attrs"].get("android:resource") or m["attrs"].get("android:value")
                    for m in iter_nodes(n, "meta-data")}
            comps.append({
                "kind": kind,
                "name": name,
                "exported": n["attrs"].get("android:exported"),
                "permission": n["attrs"].get("android:permission"),
                "screen_orientation": n["attrs"].get("android:screenOrientation"),
                "fgs_type": n["attrs"].get("android:foregroundServiceType"),
                "launch_mode": n["attrs"].get("android:launchMode"),
                "theme": n["attrs"].get("android:theme"),
                "filters": filters,
                "meta_data": meta,
            })
    app = next(iter_nodes(tree, "application"), {"attrs": {}})
    app_meta = {m["attrs"].get("android:name"): m["attrs"].get("android:resource") or m["attrs"].get("android:value")
                for m in app.get("children", []) if m["tag"] == "meta-data"}
    return comps, deeplinks, app["attrs"], app_meta


def parse_resources(text, id_map=None):
    """Parse `aapt2 dump resources` -> {type: {name: [(config, value)]}}.
    If id_map (dict) is given it is filled with {"0x7f12005a": "string/app_name"}."""
    res = defaultdict(lambda: defaultdict(list))
    cur = None
    pending_multi = None
    for raw in text.splitlines():
        m = re.match(r"^\s+resource (0x[0-9a-f]+) ([\w.]+)/([\w.$-]+)", raw)
        if m:
            cur = (m.group(2), m.group(3))
            if id_map is not None:
                id_map[m.group(1)] = f"{m.group(2)}/{m.group(3)}"
            pending_multi = None
            continue
        if cur is None:
            continue
        m = re.match(r"^\s+\(([^)]*)\) (.*)$", raw)
        if m:
            cfg, val = m.group(1) or "default", m.group(2)
            if val.startswith('"') and val.endswith('"'):
                val = val[1:-1].replace('\\"', '"').replace("\\n", "\n")
            elif val.startswith("(file) "):
                val = val[len("(file) "):].split(" type=")[0].strip()
            res[cur[0]][cur[1]].append((cfg, val))
            pending_multi = (cur, len(res[cur[0]][cur[1]]) - 1) if val.startswith("(plurals)") or val.startswith("(array)") else None
            continue
        if pending_multi:
            (t, n), idx = pending_multi
            cfg, val = res[t][n][idx]
            res[t][n][idx] = (cfg, val + " " + raw.strip())
    return res


# --------------------------------------------------------------------------
# DEX string table
# --------------------------------------------------------------------------
def read_uleb128(buf, off):
    result = shift = 0
    while True:
        b = buf[off]
        off += 1
        result |= (b & 0x7F) << shift
        if b < 0x80:
            return result, off
        shift += 7


def decode_mutf8(b):
    b = b.replace(b"\xc0\x80", b"\x00")
    try:
        s = b.decode("utf-8", errors="surrogatepass")
        return s.encode("utf-16", "surrogatepass").decode("utf-16", errors="replace")
    except Exception:
        return b.decode("utf-8", errors="replace")


def dex_strings_and_types(data):
    if data[:3] != b"dex":
        return [], []
    str_size, str_off, type_size, type_off = struct.unpack_from("<IIII", data, 0x38)
    strings = []
    for i in range(str_size):
        (data_off,) = struct.unpack_from("<I", data, str_off + 4 * i)
        _, p = read_uleb128(data, data_off)
        end = data.index(b"\x00", p)
        strings.append(decode_mutf8(data[p:end]))
    types = []
    for i in range(type_size):
        (idx,) = struct.unpack_from("<I", data, type_off + 4 * i)
        types.append(strings[idx])
    return strings, types


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("apk")
    ap.add_argument("out_dir")
    ap.add_argument("--aapt2", help="path to aapt2 if not auto-detected")
    args = ap.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    aapt2 = find_aapt2(args.aapt2)
    if not aapt2:
        sys.exit("ERROR: aapt2 not found. Install Android SDK build-tools or pass --aapt2 <path>.")

    tmp = tempfile.mkdtemp(prefix="apkfacts_")
    apk = unwrap_bundle(args.apk, tmp)

    sha = hashlib.sha256(open(args.apk, "rb").read()).hexdigest()
    facts = {"source_file": os.path.abspath(args.apk), "sha256": sha,
             "size_bytes": os.path.getsize(args.apk), "aapt2": aapt2}

    # ---- badging
    badging = parse_badging(run([aapt2, "dump", "badging", apk]))
    package = badging.get("name", "")
    facts["badging"] = badging

    # ---- manifest
    mtree = parse_xmltree(run([aapt2, "dump", "xmltree", "--file", "AndroidManifest.xml", apk]))
    comps, deeplinks, app_attrs, app_meta = manifest_components(mtree, package)
    facts["application"] = app_attrs
    facts["application_meta_data"] = app_meta
    facts["components"] = comps
    facts["deeplinks"] = deeplinks
    facts["queries_packages"] = [n["attrs"].get("android:name") for q in iter_nodes(mtree, "queries")
                                 for n in iter_nodes(q, "package")]
    facts["uses_features"] = [n["attrs"].get("android:name") for n in iter_nodes(mtree, "uses-feature")]

    activities = [c for c in comps if c["kind"] in ("activity", "activity-alias")]
    widgets = [c for c in comps if c["kind"] == "receiver"
               and any("android.appwidget.action.APPWIDGET_UPDATE" in f["actions"] for f in c["filters"])]
    facts["widgets"] = [{"receiver": w["name"], "info_xml": w["meta_data"].get("android.appwidget.provider")} for w in widgets]
    facts["shortcuts_xml"] = [c["meta_data"].get("android.app.shortcuts") for c in activities if c["meta_data"].get("android.app.shortcuts")]

    # ---- resources
    id_map = {}
    res = parse_resources(run([aapt2, "dump", "resources", apk]), id_map)
    strings_rows = []
    for name, vals in sorted(res.get("string", {}).items()):
        for cfg, val in vals:
            strings_rows.append((name, cfg, val))
    with open(os.path.join(args.out_dir, "strings.tsv"), "w", encoding="utf-8") as f:
        f.write("name\tlocale\tvalue\n")
        for name, cfg, val in strings_rows:
            flat = val.replace("\t", " ").replace("\n", "\\n")
            f.write(f"{name}\t{cfg}\t{flat}\n")
    string_locales = Counter(cfg for _, cfg, _ in strings_rows)
    lib_prefixes = ("abc_", "m3_", "mtrl_", "material_", "exo_", "common_google_", "fcm_", "gcm_", "androidx_",
                    "bottomsheet_", "call_notification_", "com_facebook_", "fallback_", "offline_notification",
                    "status_bar_", "search_menu_", "character_counter_", "clear_text_", "error_icon_",
                    "icon_content_description", "item_view_role_", "password_toggle_", "path_password_",
                    "side_sheet_", "copy_toast_msg", "appbar_", "hide_bottom_view", "searchbar_", "searchview_",
                    "google_", "default_web_client_id", "gcm_defaultSenderId", "project_id", "firebase_")
    app_strings = sorted({n for n, _, _ in strings_rows if not n.startswith(lib_prefixes)})
    facts["resources"] = {
        "string_count": len(res.get("string", {})),
        "app_string_names_count": len(app_strings),
        "string_locales": dict(string_locales.most_common()),
        "layouts": sorted(res.get("layout", {}).keys()),
        "menus": sorted(res.get("menu", {}).keys()),
        "navigation": sorted(res.get("navigation", {}).keys()),
        "xml": {k: v[0][1] for k, v in res.get("xml", {}).items()},
        "raw": {k: v[0][1] for k, v in res.get("raw", {}).items()},
        "ids": sorted(res.get("id", {}).keys()),
        "fonts": sorted(res.get("font", {}).keys()),
        "arrays": {k: v[0][1] for k, v in res.get("array", {}).items()},
    }

    # ---- remote config defaults (any xml whose name hints at RC defaults)
    rc_defaults = {}
    for name, path in facts["resources"]["xml"].items():
        if re.search(r"remote.?config|rc_default|config_default|defaults", name, re.I):
            tree = parse_xmltree(run([aapt2, "dump", "xmltree", "--file", path, apk]))
            for entry in iter_nodes(tree, "entry"):
                key = next((c.get("text") for c in entry["children"] if c["tag"] == "key"), None)
                val = next((c.get("text") for c in entry["children"] if c["tag"] == "value"), None)
                if key:
                    rc_defaults[key.strip()] = (val or "").strip()
            facts.setdefault("rc_defaults_files", []).append(path)
    facts["rc_defaults"] = rc_defaults

    # resolve @0x7f… references (widget info, layouts, xml files)
    def resolve(v):
        if isinstance(v, str) and v.startswith("@") and v[1:].startswith("0x"):
            return id_map.get(v[1:].replace("+", ""), v)
        return v

    def string_value(ref_name, locale="default"):
        if not ref_name.startswith("string/"):
            return None
        vals = dict(res.get("string", {}).get(ref_name.split("/", 1)[1], []))
        return vals.get(locale)

    for w in facts["widgets"]:
        w["info_xml"] = resolve(w.get("info_xml"))

    # ---- layouts: widget tree with id + text, so a TC can name the real locator and string
    layouts = {}
    todo = [(name, vals[0][1]) for name, vals in sorted(res.get("layout", {}).items())
            if not name.startswith(LIBRARY_LAYOUT_PREFIXES)]
    with ThreadPoolExecutor(max_workers=8) as pool:
        dumps = list(pool.map(lambda nv: run([aapt2, "dump", "xmltree", "--file", nv[1], apk]), todo))
    for (name, _), dump in zip(todo, dumps):
        tree = parse_xmltree(dump)
        items = []
        for n in iter_nodes(tree):
            a = n["attrs"]
            item = {"view": n["tag"].split(".")[-1]}
            if a.get("android:id"):
                item["id"] = resolve(a["android:id"]).replace("id/", "")
            for attr, key in (("android:text", "text"), ("android:hint", "hint"),
                              ("android:contentDescription", "desc")):
                if a.get(attr):
                    ref = resolve(a[attr])
                    item[key] = ref
                    sv = string_value(ref) if isinstance(ref, str) else None
                    if sv is not None:
                        item[key + "_value"] = sv
                        vi = string_value(ref, "vi")
                        if vi:
                            item[key + "_vi"] = vi
            for attr, key in (("android:maxLength", "maxLength"), ("android:inputType", "inputType"),
                              ("android:visibility", "visibility"), ("layout", "include")):
                if a.get(attr):
                    item[key] = resolve(a[attr])
            if len(item) > 1:
                items.append(item)
        if items:
            layouts[name] = items
    with open(os.path.join(args.out_dir, "layouts.json"), "w", encoding="utf-8") as f:
        json.dump(layouts, f, ensure_ascii=False, indent=1)
    with open(os.path.join(args.out_dir, "layouts.md"), "w", encoding="utf-8") as f:
        f.write("# Layouts của app — view · id · text (default | vi)\n\n"
                "Dùng để lấy locator (`id/…`) và text thật cho TC GUI khi chưa chạy được thiết bị.\n\n")
        for name, items in layouts.items():
            f.write(f"## {name}\n")
            for it in items:
                parts = [it["view"]]
                if it.get("id"):
                    parts.append(f"#{it['id']}")
                for key in ("text", "hint", "desc"):
                    if it.get(key):
                        v = it.get(key + "_value")
                        vi = it.get(key + "_vi")
                        shown = f'"{v}"' if v is not None else it[key]
                        if vi:
                            shown += f' | vi "{vi}"'
                        parts.append(f"{key}={shown}")
                for key in ("maxLength", "inputType", "include"):
                    if it.get(key):
                        parts.append(f"{key}={it[key]}")
                f.write("- " + " · ".join(str(p).replace("\n", " ") for p in parts) + "\n")
            f.write("\n")
    facts["layouts_dumped"] = len(layouts)

    # ---- contents of app xml resources (file_paths, shortcuts, widget info…)
    xml_contents = {}
    for name, path in facts["resources"]["xml"].items():
        if name.startswith(("com_android_billingclient", "splits", "image_share")) or name in ("remote_config_defaults",):
            continue
        tree = parse_xmltree(run([aapt2, "dump", "xmltree", "--file", path, apk]))
        nodes = []
        for n in iter_nodes(tree):
            attrs = {k.replace("android:", ""): resolve(v) for k, v in n["attrs"].items()}
            nodes.append({"tag": n["tag"], **attrs})
        xml_contents[name] = nodes
    facts["xml_contents"] = xml_contents

    # ---- assets overview
    with zipfile.ZipFile(apk) as z:
        names = z.namelist()
        dex_names = sorted([n for n in names if re.match(r"classes\d*\.dex$", n)])
        assets = [n for n in names if n.startswith("assets/")]
        asset_dirs = Counter(n.split("/")[1] if n.count("/") > 1 else "(root)" for n in assets)
        facts["assets"] = {"count": len(assets), "top_dirs": dict(asset_dirs.most_common(30)),
                           "media": [n for n in assets if n.lower().endswith((".mp4", ".webm", ".mp3", ".json", ".lottie"))][:80]}
        facts["native_libs"] = sorted({n.split("/")[-1] for n in names if n.startswith("lib/") and n.endswith(".so")})

        # ---- dex
        all_strings = set()
        all_types = set()
        for dn in dex_names:
            s, t = dex_strings_and_types(z.read(dn))
            all_strings.update(s)
            all_types.update(t)

    printable = sorted(x for x in all_strings if 2 <= len(x) <= 300 and "\x00" not in x and x.isprintable())
    with open(os.path.join(args.out_dir, "dex_strings.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(printable))

    # app classes
    pkg_slash = package.replace(".", "/")
    act_prefixes = {".".join(a["name"].split(".")[:-1]).replace(".", "/") for a in activities if a["name"]}
    roots = {pkg_slash} | {p for p in act_prefixes if p and not p.startswith(("androidx", "com/google", "com/facebook"))}
    app_classes = sorted(t[1:-1] for t in all_types if t.startswith("L") and any(t[1:].startswith(r + "/") for r in roots))
    simple = [c.split("/")[-1] for c in app_classes]
    short = sum(1 for s in simple if len(s.split("$")[0]) <= 2)
    facts["dex"] = {
        "files": dex_names,
        "string_count": len(all_strings),
        "app_roots": sorted(roots),
        "app_class_count": len(app_classes),
        "obfuscation_ratio": round(short / len(simple), 2) if simple else None,
        "screens": sorted(c.replace("/", ".") for c in app_classes
                          if re.search(r"(Activity|Fragment|Dialog|BottomSheet|Screen|Sheet|Popup)$", c.split("/")[-1])
                          and "$" not in c),
        "viewmodels": sorted(c.replace("/", ".") for c in app_classes if c.endswith("ViewModel") and "$" not in c),
        "workers_services": sorted(c.replace("/", ".") for c in app_classes
                                   if re.search(r"(Worker|Service|Receiver|Provider)$", c) and "$" not in c),
    }

    # SDK + feature signals
    joined_types = "\n".join(all_types)
    sdks = {}
    for prefix, label in SDK_SIGNATURES.items():
        if ("L" + prefix) in joined_types:
            sdks[label] = prefix
    feats = {}
    for lit, label in STRING_SIGNALS.items():
        if lit in all_strings:
            feats[label] = lit
    facts["sdk_signals"] = sdks
    facts["string_signals"] = feats

    perms = badging.get("permissions", [])
    facts["permission_notes"] = {p: note for p in perms for k, note in DANGEROUS_PERMISSION_HINTS.items()
                                 if p.endswith(k)}
    # declared permissions with maxSdkVersion, classified by how the user grants them
    declared = {}
    for n in iter_nodes(mtree):
        if n["tag"] in ("uses-permission", "uses-permission-sdk-23"):
            nm = n["attrs"].get("android:name", "")
            declared[nm] = {"maxSdkVersion": n["attrs"].get("android:maxSdkVersion")}
    def kind_of(p):
        if not p.startswith("android.permission."):
            return "install-time"          # vendor / app-defined permissions are never prompted
        short = p.rsplit(".", 1)[-1]
        if short in RUNTIME_PERMISSIONS:
            return "runtime"
        if short in SPECIAL_PERMISSIONS:
            return "special"
        return "install-time"
    facts["permissions"] = {
        "runtime": {p: v for p, v in declared.items() if kind_of(p) == "runtime"},
        "special": {p: v for p, v in declared.items() if kind_of(p) == "special"},
        "install_time": sorted(p for p in declared if kind_of(p) == "install-time"),
        # referenced in code but not declared → the request will silently fail on device
        "referenced_not_declared": sorted(s for s in all_strings
                                          if re.fullmatch(r"android\.permission\.[A-Z_]+", s)
                                          and s not in declared and kind_of(s) in ("runtime", "special")),
    }
    facts["foreground_services"] = [{"service": c["name"], "type": c.get("fgs_type")}
                                    for c in comps if c["kind"] == "service" and c.get("fgs_type")]

    # candidate analytics events & product ids.
    # Resource names (R.string.x, R.styleable.X_y, styles…) also live in the dex string pool,
    # so drop anything that is a known resource name or looks like an Android style/styleable.
    resource_names = {n for t in res.values() for n in t.keys()}
    resource_names |= {n.replace(".", "_") for n in resource_names}
    framework_prefixes = ("AppCompat", "Base_", "TextAppearance", "Widget_", "Theme_", "ThemeOverlay", "ShapeAppearance",
                          "Material", "Animation_", "Platform_", "RtlOverlay", "RtlUnderlay", "Badge_", "ActionBar",
                          "ActionMode", "ActionMenu", "ActivityChooser", "AlertDialog", "AnimatedStateList", "AppBarLayout",
                          "BaseProgressIndicator", "BottomSheet", "BottomNavigation", "Chip", "CardView", "Carousel",
                          "CheckedTextView", "CircularProgress", "Clock", "CollapsingToolbar", "ColorStateList",
                          "CompoundButton", "Constraint", "CoordinatorLayout", "Custom", "DrawerArrowToggle", "Extended",
                          "FloatingActionButton", "FlowLayout", "Font", "Fragment", "GradientColor", "Insets", "Layout",
                          "LinearLayoutCompat", "LinearProgress", "ListPopupWindow", "MenuGroup", "MenuItem", "MenuView",
                          "MockView", "Motion", "NavigationBar", "NavigationRail", "NavigationView", "OnClick", "OnSwipe",
                          "PopupWindow", "PropertySet", "RadialViewGroup", "RangeSlider", "RecycleListView", "RecyclerView",
                          "ScrimInsets", "ScrollingViewBehavior", "SearchBar", "SearchView", "SideSheet", "Slider",
                          "Snackbar", "Spinner", "State", "SwitchCompat", "SwitchMaterial", "TabItem", "TabLayout",
                          "TextInput", "Toolbar", "Tooltip", "Transform", "Transition", "Variant", "View", "AFMA_",
                          "AspectRatio", "AdsAttrs", "Capability", "Cast", "Common", "DefaultTimeBar", "LoadingImageView",
                          "PlayerControlView", "PlayerView", "SignInButton", "StyledPlayer", "SubtitleView", "ImageFilter",
                          "KeyAttribute", "KeyCycle", "KeyFrame", "KeyPosition", "KeyTimeCycle", "KeyTrigger", "Lottie")
    event_suffix = re.compile(r"(_(Clicked|Click|Show|Shown|Showed|View|Viewed|Open|Opened|Close|Closed|Success|Succeeded|"
                              r"Fail|Failed|Error|Start|Started|Done|Completed|Complete|Cancel|Canceled|Cancelled|Dismiss|"
                              r"Dismissed|Purchased|Purchase|Impression|Tap|Tapped|Swipe|Selected|Select|Enabled|Disabled|"
                              r"Granted|Denied|Allow|Deny|Shared|Saved|Deleted|Created|Restored|Synced|Applied|Back))$|"
                              r"(Scr|Dlg|Dilg|Dialog|Screen)_", re.I)
    mixed = [s for s in printable if re.fullmatch(r"[A-Z][A-Za-z0-9]*(_[A-Za-z0-9]+){1,6}", s)
             and not s.isupper() and 6 <= len(s) <= 60
             and s not in resource_names and not s.startswith(framework_prefixes)]
    ev_mixed = sorted(s for s in mixed if event_suffix.search(s))
    ev_other = sorted(s for s in mixed if not event_suffix.search(s))
    ev_lower = sorted(s for s in printable if re.fullmatch(r"[a-z][a-z0-9]*(_[a-z0-9]+){1,6}", s) and 5 <= len(s) <= 50
                      and s not in resource_names)
    sku = sorted(s for s in printable if re.fullmatch(r"[a-z0-9_.]{4,60}", s)
                 and re.search(r"(premium|vip|pro_|_pro|sub_|_sub|month|week|year|annual|lifetime|remove_?ads|iap|inapp)", s)
                 and s not in resource_names
                 and not s.startswith(("android", "com.google", "androidx", "bg_", "ic_", "abc_", "mtrl_", "common_",
                                       "mdtp_", "measurement.", "is_", "children_", "conditional_", "factory_",
                                       "fb_", "in_progress", "checkout_", "key_", "app_store_", "billed_",
                                       "for_the_", "just_price", "dialog_", "access_")))
    urls = sorted({s for s in printable if re.match(r"https?://", s)})
    facts["candidates"] = {
        "events_mixed_case": ev_mixed[:2000],
        "events_mixed_case_total": len(ev_mixed),
        "other_mixed_case": ev_other[:800],
        "snake_case_non_resource": ev_lower[:2500],
        "snake_case_total": len(ev_lower),
        "product_id_like": sku[:300],
        "urls": [u for u in urls if not re.search(r"(schemas\.android|w3\.org|apache\.org|xmlpull|ns\.adobe)", u)][:300],
    }

    # RC keys found in code (so the RC parser can cross-check)
    facts["rc_defaults_keys_in_dex"] = sorted(k for k in rc_defaults if k in all_strings)

    with open(os.path.join(args.out_dir, "apk_facts.json"), "w", encoding="utf-8") as f:
        json.dump(facts, f, ensure_ascii=False, indent=2)
    write_summary(facts, os.path.join(args.out_dir, "apk_facts.md"))
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"OK: {package} {badging.get('versionName')} ({badging.get('versionCode')}) -> {args.out_dir}")
    print(f"    activities={len(activities)} widgets={len(widgets)} deeplinks={len(deeplinks)} "
          f"rc_defaults={len(rc_defaults)} sdks={len(sdks)} obfuscation={facts['dex']['obfuscation_ratio']}")


def write_summary(f, path):
    b = f["badging"]
    L = []
    L.append(f"# APK facts — {b.get('labels', {}).get('default', b.get('name'))}")
    L.append("")
    L.append(f"- Package: `{b.get('name')}` · version **{b.get('versionName')}** (code {b.get('versionCode')})")
    L.append(f"- minSdk {b.get('min_sdk')} · targetSdk {b.get('target_sdk')} · launch: `{b.get('launchable_activity')}`")
    L.append(f"- SHA-256: `{f['sha256']}`")
    L.append(f"- Obfuscation ratio (short class names): {f['dex']['obfuscation_ratio']} "
             "(> 0.5 nghĩa là R8 đã đổi tên class — đừng suy luận nghĩa từ tên class)")
    L.append(f"- Locales có string: {', '.join(list(f['resources']['string_locales'])[:40])}")
    L.append("")
    L.append("## Activities (manifest)")
    for c in f["components"]:
        if c["kind"] in ("activity", "activity-alias"):
            extra = []
            if c.get("exported") == "true":
                extra.append("exported")
            if c.get("screen_orientation"):
                extra.append(f"orientation={c['screen_orientation']}")
            if any("android.intent.action.MAIN" in x["actions"] for x in c["filters"]):
                extra.append("LAUNCHER")
            L.append(f"- `{c['name']}` {' · '.join(extra)}")
    L.append("")
    roots = tuple(r.replace("/", ".") + "." for r in f["dex"]["app_roots"])
    L.append("## Màn trong DEX thuộc app (Activity/Fragment/Dialog/BottomSheet…)")
    for s in f["dex"]["screens"]:
        if s.startswith(roots) and not s.split(".")[-1].startswith("Base"):
            L.append(f"- `{s}`")
    L.append("")
    L.append("## Services / Receivers / Providers của app")
    for c in f["components"]:
        if c["kind"] in ("service", "receiver", "provider") and c["name"].startswith(roots):
            acts = sorted({a for x in c["filters"] for a in x["actions"] if a})
            fgs = f" · foregroundServiceType={c['fgs_type']}" if c.get("fgs_type") else ""
            L.append(f"- {c['kind']}: `{c['name']}`" + (f" — {', '.join(acts)}" if acts else "") + fgs)
    L.append("")
    L.append("## Widgets / Shortcuts / Deeplinks")
    for w in f["widgets"]:
        L.append(f"- Widget: `{w['receiver']}` info={w.get('info_xml')}")
    for s in f["shortcuts_xml"]:
        L.append(f"- Shortcuts xml: {s}")
    for d in f["deeplinks"]:
        L.append(f"- Deeplink → `{d['component']}` scheme={d['schemes']} host={d['hosts']} path={d['paths']}")
    L.append("")
    P = f["permissions"]
    L.append("## Quyền")
    L.append("**Runtime (hiện dialog xin quyền → cần TC):** " +
             (", ".join(f"`{p}`" + (f" (maxSdk {v['maxSdkVersion']})" if v.get("maxSdkVersion") else "")
                        for p, v in P["runtime"].items()) or "không có"))
    L.append("")
    L.append("**Đặc biệt (cấp trong Cài đặt → cần TC):** " + (", ".join(f"`{p}`" for p in P["special"]) or "không có"))
    L.append("")
    if P["referenced_not_declared"]:
        L.append("**Code nhắc tới nhưng manifest KHÔNG khai báo** (có thể chỉ là code thư viện; nếu tính năng của app "
                 "xin quyền này thì luôn bị từ chối → grep để xác định, có tính năng liên quan thì viết TC/câu hỏi Dev): "
                 + ", ".join(f"`{p}`" for p in P["referenced_not_declared"]))
        L.append("")
    L.append(f"Cài đặt sẵn, không cần TC quyền ({len(P['install_time'])}): " +
             ", ".join(p.rsplit('.', 1)[-1] for p in P["install_time"]))
    L.append("")
    app = f.get("application", {})
    flags = {k: app.get("android:" + k) for k in ("allowBackup", "usesCleartextTraffic", "networkSecurityConfig", "debuggable")}
    L.append("## Cờ bảo mật · phần cứng khai báo (danh sách mobile: SEC-1, SEC-2, HW-3)")
    L.append(", ".join(f"{k}={'không khai' if v is None else v}" for k, v in flags.items())
             + " · uses-feature: " + (", ".join(str(x) for x in f.get("uses_features", [])) or "không khai"))
    L.append("")
    L.append("## SDK / tính năng phát hiện")
    L.append(", ".join(list(f["sdk_signals"]) + list(f["string_signals"])))
    L.append("")
    L.append(f"## Remote Config defaults trong APK ({len(f['rc_defaults'])} key — giá trị đầy đủ ở apk_facts.json → rc_defaults)")
    for k, v in f["rc_defaults"].items():
        vv = " ".join(v.split())
        L.append(f"- `{k}` = `{vv[:80]}{'…' if len(vv) > 80 else ''}`")
    L.append("")
    c = f["candidates"]
    prefixes = Counter(e.split("_")[0] for e in c["events_mixed_case"])
    L.append(f"## Event tracking ({c['events_mixed_case_total']}) — danh sách đầy đủ ở `events.txt`")
    L.append("Theo tiền tố (thường = màn): " + ", ".join(f"`{p}_*` ({n})" for p, n in prefixes.most_common()))
    L.append("")
    L.append("## Ứng viên product id (IAP) — xác minh trước khi dùng")
    L.append(", ".join(f"`{e}`" for e in c["product_id_like"][:80]))
    L.append("")
    L.append("## Tài nguyên")
    L.append(f"- layouts của app đã dump: {f.get('layouts_dumped', 0)} → `layouts.md` (view · id · text default | vi)")
    L.append(f"- xml: {', '.join(f['resources']['xml'].keys())} (nội dung ở apk_facts.json → xml_contents)")
    L.append(f"- raw: {', '.join(f['resources']['raw'].keys())}")
    L.append(f"- assets: {f['assets']['top_dirs']}")
    L.append("")
    L.append("Tra cứu: `layouts.md` (locator + text theo màn), `strings.tsv` (mọi text UI), `events.txt`, "
             "`dex_strings.txt` (grep RC key / message / URL), `python scripts/find_strings.py <apk_dir> <regex>`.")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L))
    with open(os.path.join(os.path.dirname(path), "events.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(c["events_mixed_case"]))


if __name__ == "__main__":
    main()
