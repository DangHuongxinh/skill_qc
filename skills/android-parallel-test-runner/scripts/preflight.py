#!/usr/bin/env python3
"""Check every connected device before a run and write <run>/devices.json.

    python3 preflight.py --run <run_dir> --pkg com.eco.note [--serials A,B] [--apk file.apk]

For each device: model, Android version/SDK, emulator or real, screen size/density, installed
app version (vs the APK's version if --apk), Google accounts on the device, ADBKeyBoard,
uiautomator health, and which result column (environment) of the workbook it fills.
Environments come from <run>/cases.json (run parse_xlsx.py first).
"""
import argparse
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import adb, die, load_json, pick_env, save_json, sh  # noqa: E402


def apk_version(apk):
    for tool in ("aapt2", "aapt"):
        try:
            p = subprocess.run([tool, "dump", "badging", apk], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        except OSError:
            continue
        m = re.search(r"versionCode='(\d+)' versionName='([^']*)'", p.stdout.decode("utf-8", "replace"))
        if m:
            return m.group(2), m.group(1)
    m = re.search(r"(\d+\.\d+\.\d+)[_-](\d+)", os.path.basename(apk))
    return (m.group(1), m.group(2)) if m else (None, None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--pkg", required=True)
    ap.add_argument("--serials", help="chỉ dùng các serial này (phân cách bởi dấu phẩy)")
    ap.add_argument("--apk")
    a = ap.parse_args()

    envs = load_json(os.path.join(a.run, "cases.json"))["environments"]
    lines = adb(None, "devices", "-l").replace("\r", "").split("\n")[1:]
    found = []
    for ln in lines:
        parts = ln.split()
        if len(parts) >= 2:
            found.append((parts[0], parts[1]))
    want = a.serials.split(",") if a.serials else None
    want_v = apk_version(a.apk) if a.apk else (None, None)

    devices, problems = [], []
    for serial, state in found:
        if want and serial not in want:
            continue
        if state != "device":
            problems.append("%s: trạng thái '%s' (unauthorized → bấm Allow trên máy; offline → cắm lại)" % (serial, state))
            continue
        g = lambda prop: sh(serial, "getprop " + prop).strip()  # noqa: E731
        release = g("ro.build.version.release")
        major = int(re.match(r"\d+", release).group(0)) if re.match(r"\d+", release) else 0
        sdk = int(g("ro.build.version.sdk") or 0)
        size = re.findall(r"(\d+x\d+)", sh(serial, "wm size"))
        dens = re.findall(r"(\d+)", sh(serial, "wm density"))
        ver = sh(serial, "dumpsys package %s | grep -E 'versionName|versionCode' | head -2" % a.pkg)
        vn = re.search(r"versionName=(\S+)", ver)
        vc = re.search(r"versionCode=(\d+)", ver)
        accounts = sorted(set(re.findall(r"Account \{name=([^,]+), type=com\.google\}", sh(serial, "dumpsys account"))))
        play = "com.android.vending" in sh(serial, "pm list packages com.android.vending")
        adbkb = "com.android.adbkeyboard" in sh(serial, "pm list packages com.android.adbkeyboard")
        ime = sh(serial, "settings get secure default_input_method").strip()
        locale = next((v for v in (sh(serial, "getprop persist.sys.locale").strip(),
                                   sh(serial, "settings get system system_locales").strip(),
                                   sh(serial, "getprop ro.product.locale").strip()) if v and v != "null"), "")
        ui_ok = "<hierarchy" in adb(serial, "exec-out", "uiautomator", "dump", "/dev/tty", timeout=40)
        battery = re.search(r"level: (\d+)", sh(serial, "dumpsys battery"))
        d = {
            "serial": serial, "model": g("ro.product.model"), "brand": g("ro.product.brand"),
            "android": release, "android_major": major, "sdk": sdk,
            "emulator": serial.startswith("emulator-") or g("ro.kernel.qemu") == "1",
            "size": size[-1] if size else "", "density": dens[-1] if dens else "",
            "app_version": vn.group(1) if vn else None, "app_code": vc.group(1) if vc else None,
            "google_accounts": accounts, "play_store": play, "adbkeyboard": adbkb, "ime": ime, "locale": locale,
            "uiautomator": ui_ok, "battery": int(battery.group(1)) if battery else None,
            "env": pick_env(major, envs),
        }
        devices.append(d)
        if not d["app_version"]:
            problems.append("%s: chưa cài %s" % (serial, a.pkg))
        elif want_v[0] and (d["app_version"], d["app_code"]) != want_v:
            problems.append("%s: app %s (%s) khác APK %s (%s) → adb -s %s install -r <apk>"
                            % (serial, d["app_version"], d["app_code"], want_v[0], want_v[1], serial))
        if not accounts:
            problems.append("%s: chưa đăng nhập tài khoản Google → TC Sync / IAP trên máy này sẽ Pending" % serial)
        if not play:
            problems.append("%s: không có Google Play Store → không chạy được IAP (cần image emulator 'Google Play')" % serial)
        if not ui_ok:
            problems.append("%s: uiautomator dump lỗi (tắt app ghi màn hình / overlay)" % serial)
        if d["battery"] is not None and d["battery"] < 30:
            problems.append("%s: pin %d%% — cắm sạc" % (serial, d["battery"]))
        if locale and not locale.lower().startswith("en"):
            problems.append("%s: ngôn ngữ máy %s — TC viết theo text tiếng Anh; nên đổi máy sang English (Settings > Language) để so khớp chính xác" % (serial, locale))
        if not adbkb:
            problems.append("%s: chưa có ADBKeyBoard — gõ tiếng Việt/Unicode sẽ BLOCKED, và nếu Gboard đang bật Telex thì chữ ASCII bị biến dạng (tắt tiếng Việt trên bàn phím)" % serial)
        if any(k in ime.lower() for k in ("telex", "vietnamese", "laban", "korean")):
            problems.append("%s: bàn phím %s có thể biến đổi chữ ASCII khi gõ (Telex) — đổi bàn phím EN" % (serial, ime))

    if not devices:
        die("Không có thiết bị nào sẵn sàng.\n" + "\n".join(problems))
    by_env = {}
    for d in devices:
        by_env.setdefault(d["env"], []).append(d["serial"])
    save_json(os.path.join(a.run, "devices.json"), {"pkg": a.pkg, "apk_version": want_v[0], "devices": devices})

    print("%-20s %-16s %-8s %-4s %-10s %-9s %-24s %s" % ("serial", "model", "android", "emu", "app", "kbd-uni", "google", "→ cột môi trường"))
    for d in devices:
        print("%-20s %-16s %-8s %-4s %-10s %-9s %-24s %s" % (
            d["serial"], d["model"][:16], d["android"], "Y" if d["emulator"] else "", d["app_version"] or "-",
            "ADBKbd" if d["adbkeyboard"] else "-", ",".join(d["google_accounts"])[:24] or "(chưa có)", d["env"]))
    for e, ss in by_env.items():
        if len(ss) > 1:
            print("Lưu ý: %d máy cùng ghi vào cột '%s' (%s) — chế độ split vẫn ổn, matrix sẽ ghi đè lẫn nhau."
                  % (len(ss), e, ", ".join(ss)))
    if problems:
        print("\nCẦN XỬ LÝ:")
        for p in problems:
            print(" - " + p)


if __name__ == "__main__":
    main()
