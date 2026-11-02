#!/bin/bash
# Cài APK lên máy (giữ dữ liệu: -r) rồi in bản đã cài.   bash install_apk.sh <serial> <file.apk>
. "$(dirname "$0")/_lib.sh" "$1"
APK=$2; [ -f "$APK" ] || { echo "Không thấy file APK: $APK"; exit 1; }
adb -s "$S" install -r "$APK" || { echo "Cài thất bại (bản trên máy mới hơn? khác chữ ký? thử gỡ bằng tay sau khi hỏi người dùng)"; exit 1; }
$A dumpsys package $PKG | grep -m2 -oE '(versionName=[^ ]+|versionCode=[0-9]+)' | tr '\n' ' '; echo
