#!/usr/bin/env python3
"""Drive one Android device over adb. Stdlib only — run with any python3.

The device comes from -s <serial> or $ANDROID_SERIAL. Every command prints a short,
model-readable result; non-zero exit means the action did not happen.

  ui.py dump [--all] [--max N]          compact list of on-screen elements (+ focused activity)
  ui.py tap  (--text T | --id ID | --desc D | --idx N | --xy X Y) [--exact] [--nth K]
  ui.py long (same selectors) [--ms 900]
  ui.py type "text"  [--clear]          ASCII via `input text`; non-ASCII via ADBKeyBoard if installed;
                                        re-reads the field afterwards (exit 6 = keyboard mangled the text)
  ui.py key back|home|enter|del|recent|tab|search|menu|wakeup|<KEYCODE_…>
  ui.py swipe X1 Y1 X2 Y2 [--ms 300]    |  ui.py scroll up|down|left|right
  ui.py wait (--text T | --id ID | --activity A) [--gone] [--timeout 15]
  ui.py activity                        focused window / activity
  ui.py shot OUT.png [--max 1280]       screenshot (pulled from device, downscaled with sips)
  ui.py mark                            remember device time (for crash / log checks)
  ui.py crashes [--pkg P]               FATAL EXCEPTION / ANR for the package since `mark`
  ui.py notifs [--pkg P]                notifications posted by the package (title / text)
  ui.py fa-on --pkg P                   verbose Firebase Analytics logging (+ DebugView) for event checks
  ui.py events [--grep NAME]            analytics events logged since the last `mark` (needs fa-on + app restart;
                                        events reach logcat 10-40 s late — retry)
  ui.py ime                             is the soft keyboard shown, which view receives keys
  ui.py logcat [--grep RE] [--save F]   log lines since `mark` (save right away: the buffer rotates in minutes)
  tap/long also take --shot-xy X Y      coordinates read on the last `shot` image (for popups dump can't see)
  ui.py app start|stop|clear|version|info --pkg P
  ui.py perm grant|revoke PERMISSION --pkg P
  ui.py net wifi|data|airplane on|off
  ui.py emu-call start|end NUMBER       (emulator only) fake incoming call
  ui.py prep | restore                  stay-awake + animations off / put them back
"""
import argparse
import base64
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET

STATE_DIR = os.path.join(tempfile.gettempdir(), "aptr_state")
KEYS = {"back": "KEYCODE_BACK", "home": "KEYCODE_HOME", "enter": "KEYCODE_ENTER", "del": "KEYCODE_DEL",
        "recent": "KEYCODE_APP_SWITCH", "tab": "KEYCODE_TAB", "search": "KEYCODE_SEARCH",
        "menu": "KEYCODE_MENU", "wakeup": "KEYCODE_WAKEUP", "escape": "KEYCODE_ESCAPE"}


# ---------------------------------------------------------------- adb plumbing
def serial():
    return ARGS.serial or os.environ.get("ANDROID_SERIAL") or ""


def adb(*args, timeout=40, raw=False, soft=False):
    cmd = ["adb"] + (["-s", serial()] if serial() else []) + list(args)
    try:
        p = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, timeout=timeout)
    except subprocess.TimeoutExpired:
        if soft:
            return subprocess.CompletedProcess(cmd, 124, b"", b"timeout") if raw else ""
        fail("adb timeout: " + " ".join(args[:3]))
    if raw:
        return p
    return p.stdout.decode("utf-8", "replace").replace("\r", "")


def sh(command, timeout=40):
    return adb("shell", command, timeout=timeout)


def fail(msg, code=1):
    print("FAIL: " + msg)
    sys.exit(code)


def state_path(name):
    os.makedirs(STATE_DIR, exist_ok=True)
    return os.path.join(STATE_DIR, "%s_%s" % (re.sub(r"[^\w.-]", "_", serial() or "default"), name))


def ensure_online():
    for _ in range(12):
        st = adb("get-state", timeout=10).strip()
        if st == "device":
            return
        time.sleep(5)
    fail("thiết bị %s không online (adb get-state). Kiểm cáp / bấm Allow USB debugging." % serial(), 4)


# ---------------------------------------------------------------- hierarchy
BOUNDS = re.compile(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]")


def dump_xml():
    for attempt in range(3):
        p = adb("exec-out", "uiautomator", "dump", "/dev/tty", raw=True, timeout=25, soft=True)
        out = p.stdout.decode("utf-8", "replace")
        i = out.find("<?xml")
        j = out.rfind("</hierarchy>")
        if i >= 0 and j > i:
            return out[i:j + len("</hierarchy>")]
        # fallback: dump to file and cat it
        adb("shell", "uiautomator dump /sdcard/aptr_ui.xml >/dev/null 2>&1", timeout=25, soft=True)
        out = adb("exec-out", "cat", "/sdcard/aptr_ui.xml", soft=True)
        if "<hierarchy" in out:
            return out
        time.sleep(1.5)
    fail("uiautomator dump lỗi (màn đang animation / có overlay ghi màn hình / cửa sổ secure). "
         "Chờ 1-2 giây rồi dump lại; vẫn lỗi thì `shot` + `tap --shot-xy`.")


def short_id(rid):
    if not rid:
        return ""
    if ":id/" in rid:
        pkg, name = rid.split(":id/", 1)
        return ("id/" + name) if not pkg.startswith("android") else ("android:id/" + name)
    return rid


def parse_nodes(xml):
    root = ET.fromstring(xml)
    nodes = []
    for n in root.iter("node"):
        m = BOUNDS.match(n.get("bounds", ""))
        if not m:
            continue
        x1, y1, x2, y2 = map(int, m.groups())
        if x2 <= x1 or y2 <= y1:
            continue
        nodes.append({
            "text": n.get("text", ""), "desc": n.get("content-desc", ""),
            "id": short_id(n.get("resource-id", "")), "cls": n.get("class", "").split(".")[-1],
            "pkg": n.get("package", ""),
            "clickable": n.get("clickable") == "true", "long": n.get("long-clickable") == "true",
            "checkable": n.get("checkable") == "true", "checked": n.get("checked") == "true",
            "enabled": n.get("enabled") == "true", "focused": n.get("focused") == "true",
            "selected": n.get("selected") == "true", "scroll": n.get("scrollable") == "true",
            "password": n.get("password") == "true",
            "b": [x1, y1, x2, y2], "c": [(x1 + x2) // 2, (y1 + y2) // 2]})
    # unlabeled clickable containers: show the first text inside them, so the list is readable
    for n in nodes:
        if n["clickable"] and not (n["text"] or n["desc"]):
            x1, y1, x2, y2 = n["b"]
            for m in nodes:
                if m is not n and (m["text"] or m["desc"]):
                    a1, b1, a2, b2 = m["b"]
                    if a1 >= x1 and b1 >= y1 and a2 <= x2 and b2 <= y2:
                        n["inner"] = (m["text"] or m["desc"])[:40]
                        break
    return nodes


def fresh_nodes():
    nodes = parse_nodes(dump_xml())
    with open(state_path("nodes.json"), "w") as f:
        json.dump(nodes, f)
    return nodes


def cached_nodes():
    try:
        with open(state_path("nodes.json")) as f:
            return json.load(f)
    except (OSError, ValueError):
        return fresh_nodes()


def interesting(n):
    return bool(n["text"] or n["desc"] or n["clickable"] or n["checkable"] or n["scroll"]
                or n["cls"] in ("EditText", "Switch", "CheckBox", "SeekBar") or (n["id"] and n["focused"]))


def fmt(i, n):
    parts = ["[%d]" % i, n["cls"]]
    if n["text"]:
        t = n["text"] if not n["password"] else "••••"
        parts.append('"%s"' % (t if len(t) <= 80 else t[:77] + "…(%d ký tự)" % len(t)))
    if n["desc"]:
        parts.append('desc="%s"' % n["desc"][:60])
    if n.get("inner"):
        parts.append('chứa="%s"' % n["inner"])
    if n["id"]:
        parts.append(n["id"])
    flags = [k for k in ("clickable", "checked", "selected", "focused", "scroll") if n.get(k)]
    if n["checkable"] and not n["checked"]:
        flags.append("unchecked")
    if not n["enabled"]:
        flags.append("DISABLED")
    parts.append("@%d,%d" % tuple(n["c"]))
    if flags:
        parts.append("{" + ",".join(flags) + "}")
    return " ".join(parts)


def focused_window():
    out = sh("dumpsys window | grep -E 'mCurrentFocus|mFocusedApp' | head -3")
    m = re.search(r"mCurrentFocus=Window\{\S+ \S+ ([^}]+)\}", out)
    cur = m.group(1).strip() if m else ""
    m2 = re.search(r"mFocusedApp=.*? (\S+/\S+)", out)
    app = m2.group(1).rstrip("}") if m2 else ""
    return cur, app


# ---------------------------------------------------------------- selection
def select(nodes, text=None, rid=None, desc=None, exact=False, nth=0):
    def match(val, want):
        if want is None:
            return True
        if exact:
            return val.strip() == want
        return want.lower() in val.lower()

    if rid:
        want = rid if rid.startswith(("id/", "android:id/")) else ("id/" + rid.split(":id/")[-1])
        cands = [n for n in nodes if n["id"] == want]
    else:
        cands = []
        for n in nodes:
            if text is not None and not (match(n["text"], text) or match(n["desc"], text)):
                continue
            if desc is not None and not match(n["desc"], desc):
                continue
            cands.append(n)
        # prefer exact text hits over substring hits
        if text is not None and not exact:
            ex = [n for n in cands if n["text"].strip().lower() == text.lower()
                  or n["desc"].strip().lower() == text.lower()]
            if ex:
                cands = ex + [n for n in cands if n not in ex]
    if not cands:
        return None, 0
    return (cands[nth] if nth < len(cands) else None), len(cands)


def resolve(a):
    if a.shot_xy:
        try:
            with open(state_path("shot_scale")) as f:
                k = float(f.read().strip())
        except (OSError, ValueError):
            fail("chưa có `shot` nào để quy đổi toạ độ")
        x, y = int(float(a.shot_xy[0]) * k), int(float(a.shot_xy[1]) * k)
        return {"c": [x, y], "text": "", "id": "", "desc": "", "cls": "shot-xy"}, 1
    if a.xy:
        return {"c": [int(a.xy[0]), int(a.xy[1])], "text": "", "id": "", "desc": "", "cls": "xy"}, 1
    if a.idx is not None:
        nodes = cached_nodes()
        if a.idx >= len(nodes):
            fail("idx %d ngoài danh sách — chạy lại `dump`" % a.idx)
        return nodes[a.idx], 1
    nodes = fresh_nodes()
    n, cnt = select(nodes, a.text, a.id, a.desc, a.exact, a.nth)
    if not n:
        what = a.text or a.id or a.desc
        fail('không thấy phần tử "%s" trên màn (focus: %s). Chạy `dump` để xem màn hiện tại.'
             % (what, focused_window()[0]), 2)
    return n, cnt


def label(n):
    return n.get("text") or n.get("desc") or n.get("id") or n.get("cls")


# ---------------------------------------------------------------- commands
def cmd_dump(a):
    nodes = fresh_nodes()
    cur, app = focused_window()
    print("focus: %s" % cur)
    if app and app not in cur:
        print("app  : %s" % app)
    shown = 0
    for i, n in enumerate(nodes):
        if a.all or interesting(n):
            print(fmt(i, n))
            shown += 1
            if shown >= a.max:
                print("… (cắt ở %d dòng, dùng --max lớn hơn hoặc --all)" % a.max)
                break
    if not shown:
        print("(không có phần tử nào — màn trống, WebView, hoặc cửa sổ secure: dùng `shot`)")


def cmd_tap(a, long=False):
    n, cnt = resolve(a)
    x, y = n["c"]
    if long:
        sh("input swipe %d %d %d %d %d" % (x, y, x, y, a.ms))
    else:
        sh("input tap %d %d" % (x, y))
    extra = " (1/%d khớp — dùng --nth / --exact nếu sai)" % cnt if cnt > 1 else ""
    print("%s %s @%d,%d%s" % ("long-press" if long else "tap", label(n), x, y, extra))
    time.sleep(a.settle)


def adbkeyboard_installed():
    return "com.android.adbkeyboard" in sh("pm list packages com.android.adbkeyboard")


def cmd_type(a):
    text = a.text
    if a.clear:
        sh("input keyevent KEYCODE_MOVE_END")
        for _ in range(4):
            sh("input keyevent " + " ".join(["KEYCODE_DEL"] * 50))
    if all(ord(ch) < 128 for ch in text):
        # `input text` drops chars on long strings: send short chunks
        for line_i, line in enumerate(text.split("\n")):
            if line_i:
                sh("input keyevent KEYCODE_ENTER")
            for k in range(0, len(line), 60):
                chunk = line[k:k + 60].replace("%", "\\%").replace(" ", "%s")
                sh("input text " + shlex.quote(chunk))
        verify_typed(text)
        return
    if not adbkeyboard_installed():
        fail("chuỗi có ký tự ngoài ASCII; `input text` không gõ được. Cách xử lý: cài ADBKeyBoard "
             "(com.android.adbkeyboard) hoặc dùng ~/.claude/skills/flynote-android-qa/scripts/clipboard_load.sh "
             "rồi Paste. Nếu không làm được: ghi Pending 'BLOCKED: nhập Unicode'.", 3)
    prev = sh("settings get secure default_input_method").strip()
    sh("ime enable com.android.adbkeyboard/.AdbIME >/dev/null 2>&1; ime set com.android.adbkeyboard/.AdbIME")
    time.sleep(0.6)
    b64 = base64.b64encode(text.encode("utf-8")).decode()
    sh("am broadcast -a ADB_INPUT_B64 --es msg %s >/dev/null" % b64)
    time.sleep(0.6)
    if prev and "adbkeyboard" not in prev:
        sh("ime set %s >/dev/null" % shlex.quote(prev))
    verify_typed(text)


def verify_typed(text):
    """Telex/VNI keyboards rewrite ASCII as it is injected; check the focused field."""
    time.sleep(0.5)
    try:
        nodes = parse_nodes(dump_xml())
    except SystemExit:
        print("typed %d ký tự (không kiểm lại được — dump lỗi)" % len(text))
        return
    fields = [n for n in nodes if n["focused"] and n["cls"] in ("EditText", "AutoCompleteTextView")] or \
             [n for n in nodes if n["cls"] == "EditText"]
    want = text.split("\n")[-1][-30:]
    if any(want in n["text"] for n in fields):
        print("typed %d ký tự — đã kiểm: ô nhập chứa đúng text" % len(text))
        return
    got = fields[0]["text"][-60:] if fields else "(không thấy ô nhập)"
    print("WARN: gõ '%s' nhưng ô nhập đang là '%s' — bàn phím có thể đang Telex/VNI hoặc ô chưa focus. "
          "Sửa (xoá + tắt tiếng Việt trên bàn phím) trước khi tiếp tục." % (want, got))
    sys.exit(6)


def cmd_logcat(a):
    try:
        with open(state_path("mark")) as f:
            since = f.read().strip()
    except OSError:
        since = ""
    t = ("-T %s" % shlex.quote(since)) if since else "-t 3000"
    out = sh("logcat -d %s 2>/dev/null" % t, timeout=60)
    lines = [l for l in out.split("\n") if not a.grep or re.search(a.grep, l, re.I)]
    if a.save:
        os.makedirs(os.path.dirname(os.path.abspath(a.save)), exist_ok=True)
        with open(a.save, "w") as f:
            f.write("\n".join(lines))
        print("lưu %d dòng → %s" % (len(lines), os.path.abspath(a.save)))
    print("\n".join(lines[-a.tail:]) if lines else "không có dòng nào khớp kể từ mark %s" % since)


def cmd_key(a):
    k = KEYS.get(a.name.lower(), a.name if a.name.upper().startswith("KEYCODE_") else "KEYCODE_" + a.name.upper())
    sh("input keyevent " + k)
    print("key " + k)
    time.sleep(a.settle)


def screen_size():
    sizes = re.findall(r"(\d+)x(\d+)", sh("wm size"))  # Override size (if any) is listed last
    m = sizes[-1] if sizes else None
    return (int(m[0]), int(m[1])) if m else (1080, 2400)


def cmd_swipe(a):
    sh("input swipe %d %d %d %d %d" % (a.x1, a.y1, a.x2, a.y2, a.ms))
    print("swipe %d,%d → %d,%d" % (a.x1, a.y1, a.x2, a.y2))
    time.sleep(a.settle)


def cmd_scroll(a):
    w, h = screen_size()
    cx, cy = w // 2, h // 2
    dy, dx = int(h * 0.3), int(w * 0.35)
    v = {"down": (cx, cy + dy, cx, cy - dy), "up": (cx, cy - dy, cx, cy + dy),
         "right": (cx + dx, cy, cx - dx, cy), "left": (cx - dx, cy, cx + dx, cy)}[a.dir]
    sh("input swipe %d %d %d %d 350" % v)
    print("scroll %s" % a.dir)
    time.sleep(a.settle)


def cmd_wait(a):
    end = time.time() + a.timeout
    while time.time() < end:
        if a.activity:
            cur, app = focused_window()
            ok = a.activity.lower() in (cur + " " + app).lower()
        else:
            n, _ = select(fresh_nodes(), a.text, a.id, None, a.exact, 0)
            ok = n is not None
        if ok != a.gone:
            print("ok: %s %s" % (a.text or a.id or a.activity, "đã biến mất" if a.gone else "đã xuất hiện"))
            return
        time.sleep(1)
    fail("hết %ss chờ %s %s (focus: %s)" % (a.timeout, a.text or a.id or a.activity,
                                          "biến mất" if a.gone else "xuất hiện", focused_window()[0]), 2)


def cmd_activity(_a):
    cur, app = focused_window()
    print("focus: %s\napp  : %s" % (cur, app))


def cmd_shot(a):
    out = os.path.abspath(a.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    remote = "/sdcard/aptr_cap_%d.png" % os.getpid()
    sh("screencap -p %s" % remote)
    adb("pull", remote, out)
    sh("rm -f %s" % remote)
    if not os.path.exists(out) or os.path.getsize(out) == 0:
        fail("chụp màn hình lỗi")
    w, h = screen_size()
    if a.max and sys.platform == "darwin":
        subprocess.run(["sips", "-Z", str(a.max), out], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    iw, ih = png_size(out)
    k = (w / iw) if iw else 1.0
    with open(state_path("shot_scale"), "w") as f:
        f.write(str(k))
    print("%s  (ảnh %dx%d, màn %dx%d → toạ độ máy = toạ độ ảnh × %.3f; hoặc `tap --shot-xy X Y`)" % (out, iw, ih, w, h, k))


def png_size(path):
    import struct
    with open(path, "rb") as f:
        head = f.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        return 0, 0
    return struct.unpack(">II", head[16:24])


def cmd_mark(_a):
    t = sh("date '+%m-%d %H:%M:%S.000'").strip()
    with open(state_path("mark"), "w") as f:
        f.write(t)
    print("mark " + t)


def cmd_crashes(a):
    try:
        with open(state_path("mark")) as f:
            since = f.read().strip()
    except OSError:
        since = ""
    t = ("-T %s" % shlex.quote(since)) if since else "-t 2000"
    crash = sh("logcat -d -b crash %s 2>/dev/null" % t, timeout=60)
    main = sh("logcat -d %s 2>/dev/null | grep -E 'ANR in %s|FATAL EXCEPTION|Process: %s' | head -20"
              % (t, a.pkg, a.pkg), timeout=60)
    hits = []
    blocks = re.split(r"\n(?=.*FATAL EXCEPTION)", crash)
    for b in blocks:
        if a.pkg in b and "FATAL EXCEPTION" in b:
            hits.append("\n".join(b.strip().split("\n")[:12]))
    for line in main.split("\n"):
        if ("ANR in " + a.pkg) in line:
            hits.append(line.strip())
    if hits:
        print("CRASH/ANR của %s kể từ mark %s:\n%s" % (a.pkg, since or "(không có mark)", "\n---\n".join(hits[:3])))
        sys.exit(5)
    print("không có crash/ANR của %s kể từ %s" % (a.pkg, since or "(2000 dòng gần nhất)"))


def cmd_notifs(a):
    out = sh("dumpsys notification --noredact", timeout=60)
    recs = re.split(r"\n\s*NotificationRecord\(", out)
    found = 0
    for r in recs[1:]:
        if ("pkg=" + a.pkg) not in r.split("\n")[0]:
            continue
        title = re.search(r"android\.title=\S+ \((.*)\)", r)
        text = re.search(r"android\.text=\S+ \((.*)\)", r)
        chan = re.search(r"channel=(\S+)", r)
        found += 1
        print("- title=%s | text=%s | channel=%s" % (title.group(1) if title else "", text.group(1) if text else "",
                                                     chan.group(1) if chan else ""))
    if not found:
        print("không có notification nào của %s" % a.pkg)


def cmd_ime(_a):
    out = sh("dumpsys input_method")
    shown = re.search(r"mInputShown=(\w+)", out)
    served = re.findall(r"mServedView=(\S+)", out)
    print("bàn phím đang hiện: %s\nô đang nhận phím: %s" % (shown.group(1) if shown else "?", served[-1] if served else "?"))


def cmd_fa_on(a):
    sh("setprop log.tag.FA VERBOSE; setprop log.tag.FA-SVC VERBOSE; setprop debug.firebase.analytics.app %s" % a.pkg)
    print("Firebase Analytics verbose + DebugView bật cho %s — force-stop rồi mở lại app để có hiệu lực" % a.pkg)


def cmd_events(a):
    try:
        with open(state_path("mark")) as f:
            since = f.read().strip()
    except OSError:
        since = ""
    t = ("-T %s" % shlex.quote(since)) if since else "-t 5000"
    out = sh("logcat -d %s -s FA FA-SVC 2>/dev/null" % t, timeout=60)
    names = []
    for line in out.split("\n"):
        m = re.search(r"Logging event.*?name=([\w-]+)", line) or re.search(r"Logging event: ([\w-]+)", line)
        if m:
            p = re.search(r"params=Bundle\[\{(.*?)\}\]", line)
            names.append(m.group(1) + ((" {" + p.group(1)[:200] + "}") if p else ""))
    if a.grep:
        names = [n for n in names if a.grep.lower() in n.lower()]
    if not names:
        print("không thấy event%s kể từ mark %s (đã chạy fa-on và mở lại app chưa?)" % ((" " + a.grep) if a.grep else "", since))
        sys.exit(2 if a.grep else 0)
    print("\n".join(names[-60:]))


def cmd_app(a):
    p = a.pkg
    if a.op == "start":
        sh("monkey -p %s -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1" % p)
        time.sleep(2)
        print("started %s → %s" % (p, focused_window()[0]))
    elif a.op == "stop":
        sh("am force-stop %s" % p)
        print("force-stopped %s" % p)
    elif a.op == "clear":
        print(sh("pm clear %s" % p).strip() + " (pm clear %s — mất dữ liệu app, đăng nhập trong app, PIN)" % p)
    elif a.op == "version":
        out = sh("dumpsys package %s | grep -E 'versionName|versionCode' | head -2" % p)
        print(out.strip() or "chưa cài %s" % p)
    elif a.op == "info":
        print(sh("dumpsys package %s | grep -E 'versionName|versionCode|firstInstallTime|lastUpdateTime|pkgFlags' | head -6" % p).strip())


def cmd_perm(a):
    out = sh("pm %s %s %s 2>&1" % (a.op, a.pkg, a.permission)).strip()
    print(out or "%s %s ok" % (a.op, a.permission))


def cmd_net(a):
    on = a.state == "on"
    if a.what == "wifi":
        sh("svc wifi %s" % ("enable" if on else "disable"))
    elif a.what == "data":
        sh("svc data %s" % ("enable" if on else "disable"))
    elif a.what == "airplane":
        out = sh("cmd connectivity airplane-mode %s 2>&1" % ("enable" if on else "disable"))
        if "Unknown" in out or "rror" in out:
            fail("máy này không hỗ trợ bật airplane qua adb — dùng `net wifi off` + `net data off`")
    time.sleep(2)
    print("%s %s" % (a.what, a.state))


def cmd_emu_call(a):
    if not serial().startswith("emulator-"):
        fail("emu-call chỉ chạy trên emulator", 3)
    verb = "call" if a.op == "start" else "cancel"
    print(adb("emu", "gsm", verb, a.number).strip() or "gsm %s %s" % (verb, a.number))


def cmd_prep(_a):
    saved = {k: sh("settings get global %s" % k).strip() for k in
             ("window_animation_scale", "transition_animation_scale", "animator_duration_scale")}
    saved["screen_off_timeout"] = sh("settings get system screen_off_timeout").strip()
    if not os.path.exists(state_path("prep.json")):
        with open(state_path("prep.json"), "w") as f:
            json.dump(saved, f)
    for k in ("window_animation_scale", "transition_animation_scale", "animator_duration_scale"):
        sh("settings put global %s 0 >/dev/null 2>&1" % k)
    sh("settings put system screen_off_timeout 1800000 >/dev/null 2>&1")
    sh("svc power stayon true")
    sh("input keyevent KEYCODE_WAKEUP")
    sh("wm dismiss-keyguard >/dev/null 2>&1")
    anim = sh("settings get global window_animation_scale").strip()
    warn = []
    if anim not in ("0", "0.0"):
        warn.append("KHÔNG tắt được animation (ROM chặn `settings put`, hay gặp trên ColorOS/realme/MIUI: bật "
                    "'Disable permission monitoring' / 'USB debugging (Security settings)' trong Developer options, "
                    "hoặc tắt animation bằng tay ở Developer options). Chạy vẫn được nhưng phải `wait` nhiều hơn.")
    loc = next((v for v in (sh("getprop persist.sys.locale").strip(), sh("settings get system system_locales").strip(),
                            sh("getprop ro.product.locale").strip()) if v and v != "null"), "")
    if loc and not loc.lower().startswith("en"):
        warn.append("ngôn ngữ máy là %s: text trên màn khác text tiếng Anh trong TC — đối chiếu bằng bản dịch của "
                    "cùng string key (strings.tsv / values-<lang>) hoặc đề nghị đổi máy sang English." % loc)
    ime = sh("settings get secure default_input_method").strip()
    if "adbkeyboard" not in ime:
        warn.append("bàn phím %s: nếu bật tiếng Việt (Telex/VNI) thì `type` bị biến chữ (meeting→mêting). "
                    "`type` tự kiểm lại sau khi gõ; gặp WARN thì tắt tiếng Việt trên bàn phím." % ime.split("/")[0])
    print("prep xong: stay-awake, wakeup (giá trị cũ lưu ở %s)" % state_path("prep.json"))
    for w in warn:
        print("WARN: " + w)


def cmd_restore(_a):
    try:
        with open(state_path("prep.json")) as f:
            saved = json.load(f)
    except OSError:
        fail("không có giá trị đã lưu (chưa chạy prep?)")
    for k, v in saved.items():
        ns = "system" if k == "screen_off_timeout" else "global"
        if v and v != "null":
            sh("settings put %s %s %s" % (ns, k, v))
    sh("svc power stayon false")
    os.remove(state_path("prep.json"))
    print("đã khôi phục animation / stay-awake / screen timeout")


# ---------------------------------------------------------------- cli
def build():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-s", "--serial")
    ap.add_argument("--settle", type=float, default=0.8, help="nghỉ sau thao tác (giây)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("dump"); p.add_argument("--all", action="store_true"); p.add_argument("--max", type=int, default=120)

    def selectors(p):
        p.add_argument("--text"); p.add_argument("--id"); p.add_argument("--desc")
        p.add_argument("--idx", type=int); p.add_argument("--xy", nargs=2)
        p.add_argument("--shot-xy", nargs=2, help="toạ độ đọc trên ảnh của lần `shot` gần nhất")
        p.add_argument("--exact", action="store_true"); p.add_argument("--nth", type=int, default=0)
    p = sub.add_parser("tap"); selectors(p)
    p = sub.add_parser("long"); selectors(p); p.add_argument("--ms", type=int, default=900)
    p = sub.add_parser("type"); p.add_argument("text"); p.add_argument("--clear", action="store_true")
    p = sub.add_parser("key"); p.add_argument("name")
    p = sub.add_parser("swipe")
    for k in ("x1", "y1", "x2", "y2"):
        p.add_argument(k, type=int)
    p.add_argument("--ms", type=int, default=300)
    p = sub.add_parser("scroll"); p.add_argument("dir", choices=["up", "down", "left", "right"])
    p = sub.add_parser("wait"); p.add_argument("--text"); p.add_argument("--id"); p.add_argument("--activity")
    p.add_argument("--gone", action="store_true"); p.add_argument("--timeout", type=int, default=15)
    p.add_argument("--exact", action="store_true")
    sub.add_parser("activity")
    p = sub.add_parser("shot"); p.add_argument("out"); p.add_argument("--max", type=int, default=1280)
    sub.add_parser("mark")
    p = sub.add_parser("crashes"); p.add_argument("--pkg", required=True)
    p = sub.add_parser("notifs"); p.add_argument("--pkg", required=True)
    sub.add_parser("ime")
    p = sub.add_parser("logcat"); p.add_argument("--grep"); p.add_argument("--save"); p.add_argument("--tail", type=int, default=30)
    p = sub.add_parser("fa-on"); p.add_argument("--pkg", required=True)
    p = sub.add_parser("events"); p.add_argument("--grep")
    p = sub.add_parser("app"); p.add_argument("op", choices=["start", "stop", "clear", "version", "info"])
    p.add_argument("--pkg", required=True)
    p = sub.add_parser("perm"); p.add_argument("op", choices=["grant", "revoke"]); p.add_argument("permission")
    p.add_argument("--pkg", required=True)
    p = sub.add_parser("net"); p.add_argument("what", choices=["wifi", "data", "airplane"])
    p.add_argument("state", choices=["on", "off"])
    p = sub.add_parser("emu-call"); p.add_argument("op", choices=["start", "end"]); p.add_argument("number")
    sub.add_parser("prep"); sub.add_parser("restore")
    return ap


def main():
    global ARGS
    ARGS = build().parse_args()
    ensure_online()
    a = ARGS
    {"dump": cmd_dump, "tap": cmd_tap, "long": lambda x: cmd_tap(x, long=True), "type": cmd_type,
     "key": cmd_key, "swipe": cmd_swipe, "scroll": cmd_scroll, "wait": cmd_wait, "activity": cmd_activity,
     "shot": cmd_shot, "mark": cmd_mark, "crashes": cmd_crashes, "notifs": cmd_notifs, "app": cmd_app, "fa-on": cmd_fa_on, "ime": cmd_ime, "logcat": cmd_logcat, "events": cmd_events,
     "perm": cmd_perm, "net": cmd_net, "emu-call": cmd_emu_call, "prep": cmd_prep,
     "restore": cmd_restore}[a.cmd](a)


ARGS = None
if __name__ == "__main__":
    main()
