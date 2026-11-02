#!/bin/bash
# Kiểm tra máy trước khi test paywall và LƯU trạng thái gốc để restore.sh trả lại.
#   bash preflight.sh <serial> [file.apk]
# In: model, Android, màn hình/density, bản FlyNote đang cài (so với APK nếu có), tài khoản Google,
#     các cài đặt sẽ bị đổi khi test. Ghi trạng thái gốc vào $TMPDIR/flynote_pw_state_<serial>.env
. "$(dirname "$0")/_lib.sh" "$1"
APK=${2:-}
[ -z "$S" ] && { echo "Không thấy máy nào trong adb devices"; exit 1; }
echo "Máy: $($A getprop ro.product.model) | Android $($A getprop ro.build.version.release) | $($A wm size | awk -F': ' '{print $2}' | tail -1) | density $(density)"

cur=$($A dumpsys package $PKG | grep -m1 -oE 'versionName=[^ ]+'; $A dumpsys package $PKG | grep -m1 -oE 'versionCode=[0-9]+')
echo "FlyNote đang cài: ${cur:-chưa cài}" | tr '\n' ' '; echo
if [ -n "$APK" ]; then
  [ -f "$APK" ] || { echo "Không thấy file APK: $APK"; exit 1; }
  AAPT=$(ls -d "$ANDROID_HOME"/build-tools/*/aapt 2>/dev/null | tail -1)
  [ -z "$AAPT" ] && AAPT=$(ls -d ~/Library/Android/sdk/build-tools/*/aapt 2>/dev/null | tail -1)
  if [ -n "$AAPT" ]; then echo "APK: $("$AAPT" dump badging "$APK" | head -1 | grep -oE "(versionCode|versionName)='[^']*'" | tr '\n' ' ')"
  else echo "APK: $APK (không có aapt để đọc version — đọc sau khi cài)"; fi
fi

accts=$($A dumpsys account | grep -oiE 'ecomobiletest[0-9]@gmail\.com' | sort -u | tr '\n' ' ')
echo "Tài khoản test trên máy: ${accts:-KHÔNG CÓ — nhờ người dùng đăng nhập ecomobiletest1/2 (Claude không nhập mật khẩu)}"
$A ping -c 1 -W 3 8.8.8.8 | grep -q ' 0% packet loss' && echo "Mạng: OK" || echo "Mạng: KHÔNG có mạng"

ST=${TMPDIR:-/tmp}/flynote_pw_state_$S.env
{
  echo "ANIM_A=$($A settings get global animator_duration_scale)"
  echo "ANIM_T=$($A settings get global transition_animation_scale)"
  echo "ANIM_W=$($A settings get global window_animation_scale)"
  echo "NIGHT=$($A cmd uimode night | awk '{print $NF}')"
  echo "AUTOROT=$($A settings get system accelerometer_rotation)"
  echo "USERROT=$($A settings get system user_rotation)"
  echo "AIRPLANE=$($A settings get global airplane_mode_on)"
  echo "SYS_LOCALES=$($A settings get system system_locales)"
  echo "APP_LOCALES='$($A cmd locale get-app-locales $PKG | grep -oE '\[.*\]' | tr -d '[]')'"
} > "$ST"
echo "Trạng thái gốc đã lưu: $ST"; sed 's/^/   /' "$ST"
