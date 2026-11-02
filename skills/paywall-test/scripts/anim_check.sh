#!/bin/bash
# Kiểm tra animation/Lottie của paywall ĐANG MỞ: chờ ổn định, chụp 4 khung, đếm pixel đổi ở hero và phần dưới.
#   bash anim_check.sh <serial> <outdir> [hero_y_end=540] [reopen=iconpro]
# Máy QA hay để tỉ lệ animation = 0 -> Lottie đứng frame đầu (đúng hành vi "giảm chuyển động").
# Khi đó script tạm bật 1, ĐÓNG paywall rồi MỞ LẠI bằng icon PRO (Lottie chỉ chạy lại khi màn được dựng lại),
# đo, rồi trả tỉ lệ cũ. Paywall đang test không mở được bằng icon PRO thì truyền reopen=none và tự mở lại tay.
. "$(dirname "$0")/_lib.sh" "$1"
OUT=${2:?outdir}; HY=${3:-540}; REOPEN=${4:-iconpro}; mkdir -p "$OUT"; K=$(dirname "$0")
old=$($A settings get global animator_duration_scale)
echo "animator_duration_scale hiện tại: $old"
measure() {
  sleep 3   # đợi loading/hiệu ứng mở màn xong, tránh tính nhầm là chuyển động
  for i in 1 2 3 4; do shot "$OUT/anim_$1_$i.png"; sleep 0.4; done
  python3 -I - "$OUT" "$1" "$HY" <<'PY'
import sys
from PIL import Image, ImageChops
d,tag,hy=sys.argv[1],sys.argv[2],int(sys.argv[3])
fr=[Image.open(f"{d}/anim_{tag}_{i}.png").convert("L") for i in range(1,5)]
W,H=fr[0].size
for name,box in (("hero",(0,64,W,hy)),("phần dưới",(0,hy+20,W,H-40))):
    ds=[sum(ImageChops.difference(a.crop(box),b.crop(box)).histogram()[16:]) for a,b in zip(fr,fr[1:])]
    print(f"  [{tag}] {name}: pixel đổi giữa các khung {ds} -> {'CÓ chuyển động' if min(ds)>500 else 'đứng yên' if max(ds)<=500 else 'đổi không đều (xem ảnh)'}")
PY
}
measure "scale$old"
if [ "$old" = "0" ] || [ "$old" = "0.0" ]; then
  for k in animator_duration_scale transition_animation_scale window_animation_scale; do $A settings put global $k 1; done
  echo "Đã tạm bật tỉ lệ animation = 1"
  if [ "$REOPEN" != none ]; then
    sleep 1; $A input keyevent KEYCODE_BACK; sleep 2
    bash "$K/open_paywall.sh" "$S" "$REOPEN" >/dev/null && echo "Đã mở lại paywall ($REOPEN)" || echo "Không mở lại được paywall"
  fi
  measure scale1
  for k in animator_duration_scale transition_animation_scale window_animation_scale; do $A settings put global $k "$old"; done
  echo "Đã trả tỉ lệ animation về $old"
fi
