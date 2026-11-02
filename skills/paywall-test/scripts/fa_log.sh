#!/bin/bash
# Log sự kiện Firebase Analytics của FlyNote (biết paywall nào hiện, ở vị trí nào).
#   bash fa_log.sh <serial> on      bật log verbose (setprop, mất khi khởi động lại) + xoá logcat
#   bash fa_log.sh <serial> dump    in sự kiện app (bỏ sự kiện hệ thống _xx, ad_)
#   bash fa_log.sh <serial> clear   xoá logcat
#   bash fa_log.sh <serial> off     tắt log
. "$(dirname "$0")/_lib.sh" "$1"
case "$2" in
  on)    $A setprop log.tag.FA VERBOSE; $A setprop log.tag.FA-SVC VERBOSE; adb -s "$S" logcat -c; echo "Đã bật log Firebase";;
  off)   $A setprop log.tag.FA '""'; $A setprop log.tag.FA-SVC '""'; echo "Đã tắt log Firebase";;
  clear) adb -s "$S" logcat -c;;
  dump)  adb -s "$S" logcat -d -v time | grep 'Logging event: origin=app' \
           | sed -E 's/^[0-9-]+ ([0-9:]+)\.[0-9]+ .*name=([A-Za-z0-9_]+),params=Bundle\[\{(.*)\}\].*$/\1 \2 \3/' \
           | grep -vE ' (_[a-z]+|ad_[a-z_]+|screen_view|user_engagement) ' \
           | sed -E 's/ga_event_origin\(_o\)=app,? ?//; s/ga_screen_id\(_si\)=-?[0-9]+,? ?//; s/ga_screen_class\(_sc\)=/screen=/' \
           | awk '!seen[$0]++';;
  *) echo "Dùng: fa_log.sh <serial> on|dump|clear|off"; exit 1;;
esac
