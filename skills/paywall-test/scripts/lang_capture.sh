#!/bin/bash
# Chụp paywall ở nhiều ngôn ngữ: đổi ngôn ngữ RIÊNG của FlyNote (Android 13+ per-app locale), mở lại app,
# mở paywall bằng icon PRO, chụp ảnh + dump UI, đóng paywall.
#   bash lang_capture.sh <serial> <outdir> en-US in-ID ko-KR ja-JP vi-VN
# Kết quả: <outdir>/lang_<locale>.png + .xml  -> soi bằng ui_dump.py --flag
# Script KHÔNG trả ngôn ngữ app về như cũ — restore.sh làm việc đó (và kiểm ngôn ngữ hệ thống).
. "$(dirname "$0")/_lib.sh" "$1"
OUT=${2:?outdir}; shift 2; mkdir -p "$OUT"; K=$(dirname "$0")
for L in "$@"; do
  $A cmd locale set-app-locales $PKG --locales "$L"
  $A am force-stop $PKG; sleep 1
  $A monkey -p $PKG -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1
  if bash "$K/open_paywall.sh" "$S" iconpro >/dev/null; then
    sleep 3; shot "$OUT/lang_$L.png"; dump_ui "$OUT/lang_$L.xml"
    echo "== $L: đã chụp ($(top_activity))"
    sleep 1; $A input keyevent KEYCODE_BACK; sleep 1.5
  else
    echo "== $L: KHÔNG mở được paywall (đang: $(top_activity))"
  fi
done
