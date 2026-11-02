# Hàm dùng chung — source từ các script khác:  . "$(dirname "$0")/_lib.sh"
# adb shell đọc stdin -> chặn để không nuốt phần còn lại của script.
exec </dev/null
PKG=com.eco.note
S=${S:-${1:-$(adb devices | awk 'NR>1 && $2=="device"{print $1; exit}')}}
A="adb -s $S shell"
LIBDIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)

top_activity() { $A dumpsys activity activities | grep -m1 topResumed | grep -oE '[a-z][A-Za-z0-9_.]+/[A-Za-z0-9_.]+'; }

# density đang dùng (Override nếu có)
density() { $A wm density | awk -F': ' '/Override/{o=$2} /Physical/{p=$2} END{print (o?o:p)}'; }

dump_ui() {  # dump_ui <file.xml>
  $A uiautomator dump /sdcard/_ui.xml >/dev/null 2>&1
  adb -s "$S" pull /sdcard/_ui.xml "$1" >/dev/null 2>&1
}

# tâm của node đầu tiên khớp resource-id (vd ivVip) hoặc text; in "x y" hoặc rỗng
center_of() {  # center_of id|text <giá trị>
  local f; f=$(mktemp); dump_ui "$f"
  python3 -I - "$f" "$1" "$2" <<'PY'
import re,sys
x=open(sys.argv[1],encoding='utf-8').read(); kind,val=sys.argv[2],sys.argv[3]
for m in re.finditer(r'<node [^>]*>',x):
    n=m.group(0)
    rid=(re.search(r'resource-id="([^"]*)"',n) or [0,''])[1].split('/')[-1]
    txt=(re.search(r' text="([^"]*)"',n) or [0,''])[1]
    if (kind=='id' and rid==val) or (kind=='text' and txt==val):
        a,b,c,d=map(int,re.findall(r'\d+',re.search(r'bounds="([^"]*)"',n).group(1)))
        print((a+c)//2,(b+d)//2); break
PY
  rm -f "$f"
}

tap_id()   { local p; p=$(center_of id "$1");   [ -n "$p" ] && $A input tap $p; [ -n "$p" ]; }
tap_text() { local p; p=$(center_of text "$1"); [ -n "$p" ] && $A input tap $p; [ -n "$p" ]; }

shot() { adb -s "$S" exec-out screencap -p > "$1"; }

wait_activity() {  # wait_activity <mẫu> <giây>
  local i; for i in $(seq 1 $(( ${2:-10} * 2 ))); do
    case "$(top_activity)" in *$1*) return 0;; esac; sleep 0.5; done; return 1
}
