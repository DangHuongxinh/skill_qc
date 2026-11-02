#!/bin/bash
# Như người dùng mới: XOÁ dữ liệu FlyNote (pm clear) rồi mở khi CÓ mạng để app tải Remote Config thật.
# Theo dõi Activity tới khi vào Onboarding/Main/Paywall.      bash fresh_launch.sh <serial>
. "$(dirname "$0")/_lib.sh" "$1"
$A ping -c 1 -W 3 8.8.8.8 | grep -q ' 0% packet loss' || echo "CẢNH BÁO: máy không có mạng -> app sẽ dùng RC mặc định trong APK"
$A pm clear $PKG >/dev/null && echo "Đã xoá dữ liệu FlyNote"
$A monkey -p $PKG -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1
t0=$(date +%s); last=""
for i in $(seq 1 60); do
  t=$(top_activity); [ "$t" != "$last" ] && { echo "$(( $(date +%s)-t0 ))s $t"; last=$t; }
  case "$t" in *Onboarding*|*MainActivity*|*Paywall*) break;; esac
  sleep 0.5
done
