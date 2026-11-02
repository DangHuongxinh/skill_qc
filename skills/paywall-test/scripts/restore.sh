#!/bin/bash
# Trả máy về trạng thái preflight.sh đã lưu, tắt log Firebase, rồi SO LẠI ngôn ngữ hệ thống.
#   bash restore.sh <serial> [file-trạng-thái]   (mặc định $TMPDIR/flynote_pw_state_<serial>.env)
. "$(dirname "$0")/_lib.sh" "$1"
ST=${2:-${TMPDIR:-/tmp}/flynote_pw_state_$S.env}
[ -f "$ST" ] || { echo "Không thấy file trạng thái: $ST"; exit 1; }
. "$ST"
$A settings put global animator_duration_scale "$ANIM_A"
$A settings put global transition_animation_scale "$ANIM_T"
$A settings put global window_animation_scale "$ANIM_W"
$A cmd uimode night "$NIGHT" >/dev/null
$A settings put system user_rotation "$USERROT"
$A settings put system accelerometer_rotation "$AUTOROT"
[ "$AIRPLANE" = "1" ] && $A cmd connectivity airplane-mode enable || $A cmd connectivity airplane-mode disable
$A cmd locale set-app-locales $PKG --locales "$APP_LOCALES"
$A setprop log.tag.FA '""'; $A setprop log.tag.FA-SVC '""'
echo "Đã trả: animation=$($A settings get global animator_duration_scale) night=$($A cmd uimode night | awk '{print $NF}') autorot=$($A settings get system accelerometer_rotation) rot=$($A settings get system user_rotation) airplane=$($A settings get global airplane_mode_on) app-locale=[$($A cmd locale get-app-locales $PKG | grep -oE '\[.*\]' | tr -d '[]')]"
now=$($A settings get system system_locales)
if [ "$now" != "$SYS_LOCALES" ]; then
  echo "!! NGÔN NGỮ HỆ THỐNG ĐÃ ĐỔI: trước '$SYS_LOCALES' -> nay '$now'"
  echo "   Không tự sửa (cài đặt hệ thống). Báo người dùng: Cài đặt -> Quản lý chung -> Ngôn ngữ, kéo '${SYS_LOCALES%%,*}' lên đầu."
else
  echo "Ngôn ngữ hệ thống giữ nguyên: $now"
fi
