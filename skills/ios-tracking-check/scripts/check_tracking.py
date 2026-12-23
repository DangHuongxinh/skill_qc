"""Đọc event Firebase trong log Proxyman và chấm theo danh sách tracking (file spec).

    /usr/bin/python3 check_tracking.py --spec <đường dẫn spec_x_y_z.py>            # tự xuất log Proxyman rồi chấm
    ... file.har                 đọc file HAR có sẵn thay vì tự xuất
    --check                      chỉ kiểm tra kết nối Proxyman (vẫn cần --spec để biết app nào)
    --no-export                  chỉ chấm lại kho event đã có
    --flow E                     chỉ in một luồng
    --events A,B                 chỉ in các event này
    --since "23/12 09:30"        chỉ tính event từ mốc này (giờ VN), dùng khi test lại
    --passed                     in event Pass theo slide, để đổi trạng thái trên file tracking
    --app Staging                chỉ tính event của một bản app

Kết quả nằm cạnh file spec:
    seen_events.json                  kho event, cộng dồn qua các lần chạy
    ket_qua_tracking_<bản>.xlsx       checklist đã chấm (luôn tính trên toàn bộ kho)
"""
import argparse, base64, datetime, importlib.util, json, os, struct, subprocess, tempfile
from collections import defaultdict

# {số project Firebase: tên bản app}, khai báo trong file spec để không lộ khi chia sẻ skill.
APPS = {}
SPEC, FLOWS, VERSION, SEEN, OUT = [], {}, '', '', ''
RENAME = {'_ai': 'ad_impression', '_vs': 'screen_view'}
PRENAME = {'_sn': 'firebase_screen', '_sc': 'firebase_screen_class', '_pn': 'previous_screen'}
PROXYMAN = '/Applications/Proxyman.app/Contents/MacOS/proxyman-cli'


def load_spec(path):
    global SPEC, FLOWS, VERSION, SEEN, OUT, APPS
    path = os.path.abspath(path)
    m = importlib.util.spec_from_file_location('tracking_spec', path)
    mod = importlib.util.module_from_spec(m); m.loader.exec_module(mod)
    SPEC, FLOWS = mod.SPEC, mod.FLOWS
    VERSION = getattr(mod, 'VERSION', os.path.splitext(os.path.basename(path))[0])
    APPS = {str(k).encode(): v for k, v in getattr(mod, 'APPS', {}).items()}
    if not APPS:
        raise SystemExit(f'{path}: thiếu APPS = {{"<số project Firebase>": "<tên bản>"}}')
    here = os.path.dirname(path)
    SEEN = os.path.join(here, 'seen_events.json')
    OUT = os.path.join(here, f'ket_qua_tracking_{VERSION}.xlsx')


def when_key(t):
    """'23/12 09:30[:00]' -> khoá so sánh được (kho không lưu năm)."""
    d, _, h = t.partition(' ')
    day, mon = d.split('/')
    return int(mon), int(day), h


def varint(b, i):
    r = s = 0
    while True:
        x = b[i]; i += 1; r |= (x & 0x7f) << s; s += 7
        if x < 0x80:
            return r, i


def walk(b):
    i, out = 0, []
    while i < len(b):
        k, i = varint(b, i); f, t = k >> 3, k & 7
        if t == 0:
            v, i = varint(b, i); out.append((f, v))
        elif t == 1:
            out.append((f, ('d', b[i:i + 8]))); i += 8
        elif t == 5:
            out.append((f, ('f', b[i:i + 4]))); i += 4
        elif t == 2:
            l, i = varint(b, i); out.append((f, b[i:i + l])); i += l
        else:
            raise ValueError('wire type')
    return out


def event(b):
    name = ts = None; ps = {}
    for f, v in walk(b):
        if f == 2 and isinstance(v, bytes):
            name = v.decode('utf8', 'replace')
        elif f == 3 and isinstance(v, int):
            ts = v  # timestamp_millis (f4 là lần trước)
        elif f == 1 and isinstance(v, bytes):
            k = val = None
            for ff, vv in walk(v):
                if ff == 1: k = vv.decode('utf8', 'replace')
                elif ff == 2 and isinstance(vv, bytes): val = vv.decode('utf8', 'replace')
                elif ff == 3: val = vv
                elif ff == 5 and isinstance(vv, tuple): val = round(struct.unpack('<d', vv[1])[0], 6)
                elif ff == 4 and isinstance(vv, tuple): val = round(struct.unpack('<f', vv[1])[0], 6)
            if k:
                ps[PRENAME.get(k, k)] = val
    return RENAME.get(name, name), ts, ps


def events_from_har(path):
    data = json.load(open(path))['log']['entries']
    out = []
    for e in data:
        u = e['request']['url']
        if 'app-analytics-services' not in u or not u.split('?')[0].endswith('/a'):
            continue
        raw = (e['request'].get('postData') or {}).get('text') or ''
        try:
            b = base64.b64decode(raw)
        except Exception:
            continue
        app = next((v for k, v in APPS.items() if k in b), None)
        if not app:
            continue  # app khác trên máy
        try:
            bundles = walk(b)
        except Exception:
            continue
        for f, bundle in bundles:
            if f != 1 or not isinstance(bundle, bytes):
                continue
            try:
                items = walk(bundle)
            except Exception:
                continue
            for ff, v in items:
                if ff != 2 or not isinstance(v, bytes):
                    continue
                try:
                    n, ts, ps = event(v)
                except Exception:
                    continue
                if not n:
                    continue
                t = (datetime.datetime.utcfromtimestamp(ts / 1000) + datetime.timedelta(hours=7)).strftime('%d/%m %H:%M:%S') if ts else ''
                ps = {k: v for k, v in ps.items() if not k.startswith('_')}
                out.append({'event': n, 'time': t, 'app': app, 'params': ps})
    return out


def export_har():
    fd, path = tempfile.mkstemp(suffix='.har'); os.close(fd)
    subprocess.run([PROXYMAN, 'export-log', '-m', 'domains', '-d', 'app-analytics-services.com',
                    '-d', 'app-analytics-services-att.com', '-f', 'har', '-o', path], check=True, capture_output=True)
    return path


def load_seen():
    if os.path.exists(SEEN):
        return json.load(open(SEEN))
    return []


def merge(old, new):
    keyset = {json.dumps(x, sort_keys=True, ensure_ascii=False) for x in old}
    for x in new:
        k = json.dumps(x, sort_keys=True, ensure_ascii=False)
        if k not in keyset:
            keyset.add(k); old.append(x)
    return old


def judge(row, by_event):
    flow, action, ev, params, page, note = row
    if ev.endswith('*'):
        occ = [o for k, lst in by_event.items() if k.startswith(ev[:-1]) for o in lst]
    else:
        occ = by_event.get(ev, [])
    if '!absent' in params:
        if not occ:
            return 'Không thấy (đạt)', '', ''
        names = sorted({o['event'] for o in occ})
        return f'Fail: vẫn gửi {len(occ)} lần', ', '.join(names)[:300], f"{occ[-1]['time']} ({occ[-1]['app']})"
    conds = [p.split('=', 1) for p in params]
    def ok(o):
        for c in conds:
            v = o['params'].get(c[0])
            if v in (None, '') and c[0] == 'firebase_screen':
                v = o['params'].get('previous_screen')
            if v in (None, ''):
                return False
            if len(c) == 2 and str(v) != c[1]:
                return False
        return True
    if not occ:
        return 'Chưa thấy', '', ''
    good = [o for o in occ if ok(o)]
    vals = defaultdict(set)
    for o in (good or occ):
        for c in conds:
            v = o['params'].get(c[0]) or (o['params'].get('previous_screen') if c[0] == 'firebase_screen' else None)
            if v not in (None, ''):
                vals[c[0]].add(str(v))
    seen_vals = '; '.join(f'{k} = {", ".join(sorted(v)[:6])}' for k, v in vals.items())
    last = (good or occ)[-1]
    when = f"{last['time']} ({last['app']})"
    if good:
        return 'Pass', seen_vals, when
    # có event nhưng thiếu param
    if len(conds) and all(len(c) == 2 for c in conds):
        return 'Chưa thấy', seen_vals, when
    missing = [c[0] for c in conds if not any((o['params'].get(c[0]) or (o['params'].get('previous_screen') if c[0] == 'firebase_screen' else None)) not in (None, '') for o in occ)]
    return 'Thiếu param: ' + ', '.join(missing or [c[0] for c in conds]), seen_vals, when


def write_xlsx(seen):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.formatting.rule import FormulaRule
    F = 'Arial'
    thin = Side(style='thin', color='BFBFBF'); border = Border(left=thin, right=thin, top=thin, bottom=thin)
    hdr = PatternFill('solid', fgColor='1F3864'); grp = PatternFill('solid', fgColor='D9E1F2'); yellow = PatternFill('solid', fgColor='FFF2CC')
    wrap = Alignment(wrap_text=True, vertical='top'); center = Alignment(horizontal='center', vertical='top', wrap_text=True)
    by_event = defaultdict(list)
    for x in seen:
        by_event[x['event']].append(x)

    wb = Workbook(); ws = wb.active; ws.title = 'Checklist tracking'
    ws['A1'] = f'Tracking {VERSION} cần test'; ws['A1'].font = Font(name=F, bold=True, size=14, color='1F3864')
    ws['A2'] = (f'Cột "Kết quả tự chấm" do script check_tracking.py điền từ log Proxyman (cập nhật {datetime.datetime.now():%d/%m %H:%M}). '
                'Pass = đã thấy event với đủ param. Thiếu param = có event nhưng thiếu param. Chưa thấy = chưa bắn hoặc chưa gửi lên. '
                'Cột vàng "Kết luận QA" do QA tự chốt sau khi xem giá trị param.')
    ws['A2'].font = Font(name=F, italic=True, size=10, color='595959'); ws['A2'].alignment = wrap; ws.merge_cells('A2:J2'); ws.row_dimensions[2].height = 45
    cols = ['#', 'Luồng', 'Thao tác', 'Event', 'Param cần có', 'Slide', 'Kết quả tự chấm', 'Giá trị param đã thấy', 'Lần cuối thấy', 'Kết luận QA', 'Ghi chú']
    widths = [5, 12, 46, 36, 26, 7, 18, 40, 20, 12, 36]
    for i, (c, w) in enumerate(zip(cols, widths), 1):
        cell = ws.cell(row=4, column=i, value=c); cell.font = Font(name=F, bold=True, color='FFFFFF'); cell.fill = hdr; cell.alignment = center; cell.border = border
        ws.column_dimensions[cell.column_letter].width = w
    r = 5; n = 0; cur = None
    for row in SPEC:
        flow = row[0]
        if flow != cur:
            cur = flow
            ws.cell(row=r, column=1, value=FLOWS[flow]).font = Font(name=F, bold=True, color='1F3864')
            ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=len(cols))
            for c in range(1, len(cols) + 1): ws.cell(row=r, column=c).fill = grp
            r += 1
        n += 1
        res, vals, when = judge(row, by_event)
        values = [n, FLOWS[flow].split('.')[0], row[1], row[2], ', '.join(row[3]), row[4], res, vals, when, None, row[5]]
        for c, v in enumerate(values, 1):
            cell = ws.cell(row=r, column=c, value=v); cell.font = Font(name=F, size=10, bold=(c == 4)); cell.border = border
            cell.alignment = center if c in (1, 2, 6, 7, 10) else wrap
        ws.cell(row=r, column=10).fill = yellow
        r += 1
    last = r - 1
    for txt, color in [('Pass', 'C6EFCE'), ('Thiếu', 'FFC7CE')]:
        ws.conditional_formatting.add(f'G5:G{last}', FormulaRule(formula=[f'LEFT($G5,{len(txt)})="{txt}"'], fill=PatternFill('solid', fgColor=color)))
    ws.freeze_panes = 'E5'; ws.auto_filter.ref = f'A4:K{last}'

    ts = wb.create_sheet('Tổng hợp', 0)
    ts['A1'] = f'Tổng hợp tracking {VERSION}'; ts['A1'].font = Font(name=F, bold=True, size=14, color='1F3864')
    for i, (c, w) in enumerate(zip(['Luồng', 'Tổng', 'Pass', 'Thiếu param', 'Chưa thấy'], [48, 8, 8, 12, 11]), 1):
        cell = ts.cell(row=3, column=i, value=c); cell.font = Font(name=F, bold=True, color='FFFFFF'); cell.fill = hdr; cell.border = border
        ts.column_dimensions[cell.column_letter].width = w
    rng_f = f"'Checklist tracking'!$B$5:$B${last}"; rng_r = f"'Checklist tracking'!$G$5:$G${last}"
    rr = 4
    for k, name in FLOWS.items():
        ts.cell(row=rr, column=1, value=name)
        ts.cell(row=rr, column=2, value=f'=COUNTIF({rng_f},"{k}")')
        ts.cell(row=rr, column=3, value=f'=COUNTIFS({rng_f},"{k}",{rng_r},"Pass")')
        ts.cell(row=rr, column=4, value=f'=COUNTIFS({rng_f},"{k}",{rng_r},"Thiếu*")')
        ts.cell(row=rr, column=5, value=f'=COUNTIFS({rng_f},"{k}",{rng_r},"Chưa thấy")')
        rr += 1
    ts.cell(row=rr, column=1, value='TỔNG')
    for c in range(2, 6):
        L = ts.cell(row=3, column=c).column_letter; ts.cell(row=rr, column=c, value=f'=SUM({L}4:{L}{rr - 1})')
    for row in ts.iter_rows(min_row=4, max_row=rr, max_col=5):
        for cell in row:
            cell.font = Font(name=F, size=10, bold=(cell.row == rr)); cell.border = border

    es = wb.create_sheet('Event đã bắt')
    for i, (c, w) in enumerate(zip(['Thời gian (VN)', 'App', 'Event', 'Param'], [16, 10, 40, 110]), 1):
        cell = es.cell(row=1, column=i, value=c); cell.font = Font(name=F, bold=True, color='FFFFFF'); cell.fill = hdr
        es.column_dimensions[cell.column_letter].width = w
    for i, x in enumerate(sorted(seen, key=lambda x: x['time']), 2):
        es.cell(row=i, column=1, value=x['time']); es.cell(row=i, column=2, value=x['app']); es.cell(row=i, column=3, value=x['event'])
        es.cell(row=i, column=4, value=json.dumps(x['params'], ensure_ascii=False))
    es.freeze_panes = 'A2'; es.auto_filter.ref = f'A1:D{len(seen) + 1}'
    wb.save(OUT)
    return by_event, last


def check_connection():
    """In từng điều kiện để biết Proxyman đã nhận và giải mã được log Firebase của app chưa."""
    if not os.path.exists(PROXYMAN):
        return print('[LỖI] Không thấy Proxyman trong /Applications')
    if subprocess.run(['pgrep', '-x', 'Proxyman'], capture_output=True).returncode:
        return print('[LỖI] Proxyman chưa mở')
    print('[OK] Proxyman đang mở')
    for dev in ('en0', 'en1'):
        ip = subprocess.run(['ipconfig', 'getifaddr', dev], capture_output=True, text=True).stdout.strip()
        if ip:
            print(f'     IP máy Mac ({dev}): {ip}, cổng mặc định 9090')
    try:
        path = export_har()
    except subprocess.CalledProcessError as e:
        return print('[LỖI] Không xuất được log:', (e.stderr or b'').decode('utf8', 'replace').strip()[:300])
    try:
        size = len(json.load(open(path))['log']['entries']) if os.path.getsize(path) else 0
        evs = events_from_har(path) if size else []
    finally:
        os.remove(path)
    if not size:
        return print('[LỖI] Chưa có request Firebase nào: iPhone chưa trỏ proxy về Mac, hoặc app chưa gửi (đưa app ra nền 10 giây)')
    print(f'[OK] Có {size} request Firebase')
    if not evs:
        return print('[LỖI] Không đọc được event của app trong APPS: chưa bật giải mã SSL cho domain Firebase, chưa tin cậy chứng chỉ, hoặc log là của app khác')
    for app in sorted({x['app'] for x in evs}):
        t = [x['time'] for x in evs if x['app'] == app and x['time']]
        print(f'[OK] {app}: {len(t)} event, mới nhất {max(t, key=when_key)}')
    print(f'     Bây giờ là {datetime.datetime.now():%d/%m %H:%M:%S}. Mốc trên quá cũ nghĩa là iPhone hiện không còn gửi qua Proxyman.')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('har', nargs='*')
    ap.add_argument('--spec', required=True); ap.add_argument('--check', action='store_true')
    ap.add_argument('--no-export', action='store_true')
    ap.add_argument('--flow'); ap.add_argument('--events'); ap.add_argument('--since'); ap.add_argument('--app')
    ap.add_argument('--passed', action='store_true')
    a = ap.parse_args()
    load_spec(a.spec)
    if a.check:
        return check_connection()
    paths, tmp = list(a.har), None
    if not paths and not a.no_export:
        tmp = export_har(); paths = [tmp]
    new = []
    try:
        for p in paths:
            new += events_from_har(p)
    finally:
        if tmp:
            os.remove(tmp)
    old = load_seen(); before = len(old)
    seen = merge(old, new)
    with open(SEEN, 'w') as f:
        json.dump(seen, f, ensure_ascii=False, indent=0)
    write_xlsx(seen)

    pool = [x for x in seen if (not a.app or x['app'] == a.app)
            and (not a.since or (x['time'] and when_key(x['time']) >= when_key(a.since)))]
    by_event = defaultdict(list)
    for x in pool:
        by_event[x['event']].append(x)
    want = set(a.events.split(',')) if a.events else None
    rows = [r for r in SPEC if (not a.flow or r[0] == a.flow.upper()) and (not want or r[2] in want)]
    if want and want - {r[2] for r in rows}:
        print('KHÔNG có trong spec (gõ sai tên?):', ', '.join(sorted(want - {r[2] for r in rows})))
    if a.passed:
        slides = defaultdict(list)
        for row in rows:
            if judge(row, by_event)[0] == 'Pass':
                slides[row[4]].append(row[2] + (f' [{", ".join(row[3])}]' if row[3] else ''))
        print(f'{sum(map(len, slides.values()))} dòng Pass:')
        for n in sorted(slides):
            print(f'  Slide {n}: ' + '; '.join(slides[n]))
        return
    res = defaultdict(int); lines = []
    for row in rows:
        r, vals, when = judge(row, by_event)
        res[r.split(':')[0]] += 1
        lines.append(f'  [{r}] {row[2]} {("(" + vals + ")") if vals else ""} {("— " + when) if when else ""}')
    last = max((x['time'] for x in seen if x['time']), key=when_key, default='không có')
    print(f'Kho có {len(seen)} event (thêm {len(seen) - before}), mới nhất lúc {last}. Đang xét {len(pool)} event, {len(rows)} dòng:', dict(res))
    print('\n'.join(lines))
    # Event cùng màn (cùng tiền tố) nhưng spec không có: tên cũ, gõ sai hoặc spec thiếu dòng.
    known = {r[2] for r in SPEC}
    prefixes = {r[2].split('_')[0] + '_' for r in rows if '_' in r[2]}
    extra = sorted(e for e in by_event if e not in known and e.split('_')[0] + '_' in prefixes)
    if extra:
        print('Event cùng màn có trong log nhưng không có trong spec:', ', '.join(extra))
    print('File:', OUT)


if __name__ == '__main__':
    main()
