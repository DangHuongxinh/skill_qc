#!/bin/bash
# Mở paywall từ màn Main.   bash open_paywall.sh <serial> iconpro|sidebar
#   iconpro : bấm icon PRO (ivVip) trên thanh tiêu đề -> pw_location_view=MainScr_IconPro
#   sidebar : mở menu trái (ivMenu) rồi bấm banner Premium đầu menu -> NavSideBar_Banner
#             (toạ độ banner 180,140 CHƯA xác minh trên máy thật — kiểm bằng fa_log.sh dump)
# Thử lại tối đa 3 lần (Main mới mở có thể chưa nhận chạm). Thoát 0 khi đã vào PaywallActivity.
. "$(dirname "$0")/_lib.sh" "$1"
WHERE=${2:-iconpro}
# Mở lại app hay bị chen quảng cáo app-open (AdActivity) -> Back để thoát, tối đa ~20 s
for i in $(seq 1 40); do
  t=$(top_activity)
  case "$t" in *MainActivity*) break;; *AdActivity*) $A input keyevent KEYCODE_BACK; sleep 1;; *) sleep 0.5;; esac
done
wait_activity MainActivity 5 || { echo "Không ở Main (đang: $(top_activity))"; exit 1; }
sleep 2
for t in 1 2 3; do
  case "$WHERE" in
    iconpro) tap_id ivVip || { echo "Không thấy icon PRO (ivVip) — tài khoản đang Premium?"; exit 2; } ;;
    sidebar) tap_id ivMenu; sleep 1.5; $A input tap 180 140 ;;
    *) echo "Vị trí chưa hỗ trợ: $WHERE (xem references/locations.md)"; exit 1;;
  esac
  wait_activity Paywall 6 && { echo "Đã mở paywall ($WHERE) lần thử $t"; exit 0; }
  [ "$WHERE" = sidebar ] && $A input keyevent KEYCODE_BACK
done
echo "Không mở được paywall sau 3 lần (đang: $(top_activity))"; exit 1
