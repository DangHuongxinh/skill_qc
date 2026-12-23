// Dán nguyên file này vào javascript_tool MỘT lần, khi đang mở file Google Slides ở chế độ sửa.
// Chỉ đọc và chuyển slide, không tự sửa chữ. Việc sửa làm bằng click/gõ phím (xem references/slides.md).
(() => {
  const TODO = /^(Pending|New|Mới)$/i;            // chưa test; ô trống xử lý riêng
  const ST = /^(Pending|New|Mới|Passed|Failed)$/i; // mọi chữ thuộc cột trạng thái
  const EV = /^[A-Z][A-Za-z0-9]*_[A-Za-z0-9_]+$/;  // dòng là tên event
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const base = location.pathname.replace(/\/edit.*$/, '');
  const T = window.__trk = { base: '' };

  // Ô chữ đang hiện trên slide. FRAME_W = bề rộng khung toạ độ của screenshot gần nhất.
  T.FRAME_W = null;
  T.cells = () => [...document.querySelectorAll('[id^="editor-"][id*="paragraph-"]')]
    .map(e => { const r = e.getBoundingClientRect(); return { x: r.x, y: r.y, w: r.width, h: r.height, t: e.textContent.trim() }; })
    .filter(c => c.w > 0);
  T.open = async id => { location.hash = 'slide=id.' + id; await sleep(2500); };

  // Toàn bộ chữ của file, dùng để tìm việc còn lại và so trước/sau.
  T.text = async () => (await (await fetch(base + '/export/txt', { cache: 'no-store' })).text())
    .split('\n').map(s => s.trim()).filter(Boolean);
  T.snapshot = async () => { T.before = await T.text(); return { dong: T.before.length, chua_test: T.before.filter(x => TODO.test(x)).length }; };
  // Dòng còn phải test theo chữ trạng thái. Ô TRỐNG không để lại dấu trong bản chữ này: dùng scan.
  T.pending = async () => { const L = await T.text(); return L.flatMap((s, i) => TODO.test(s) ? [i + ': ' + L.slice(Math.max(0, i - 3), i).filter(x => !ST.test(x)).join(' / ').slice(0, 170)] : []); };
  // Event có ô trạng thái TRỐNG trên cả file. Có thể thừa vài dòng (ô ghi chú khác như "Lặp"): xem lại trên slide.
  T.blank = async () => {
    const L = await T.text(), end = x => ST.test(x) || x === 'Bỏ', out = [];
    L.forEach((s, i) => {
      if (!EV.test(s)) return;
      let j = i + 1;
      while (j < L.length && !end(L[j]) && !EV.test(L[j]) && j - i < 9) j++;
      if (!end(L[j] || '')) out.push(L[i - 1].slice(0, 60) + ' / ' + s);
    });
    return out;
  };
  // Tách chữ trạng thái khỏi phần còn lại: phần còn lại phải y nguyên, trạng thái liệt kê từng ô đổi.
  const split = L => { const rest = [], stat = []; for (const x of L) { if (ST.test(x)) (stat[rest.length - 1] ||= []).push(x); else rest.push(x); } return { rest, stat }; };
  T.diff = async () => {
    const A = split(T.before), B = split(await T.text());
    if (A.rest.join('\n') !== B.rest.join('\n')) {
      const i = A.rest.findIndex((x, j) => x !== B.rest[j]);
      return { LOI: 'chữ ngoài cột trạng thái đã đổi, hoàn tác ngay', tu_dong: A.rest.slice(i, i + 3), thanh: B.rest.slice(i, i + 3) };
    }
    const d = B.rest.flatMap((x, i) => { const p = (A.stat[i] || []).join(), q = (B.stat[i] || []).join(); return p === q ? [] : [`${p || 'TRỐNG'} -> ${q || 'TRỐNG'} | ${B.rest.slice(Math.max(0, i - 2), i + 1).filter(y => /_/.test(y)).join(' / ').slice(0, 120)}`]; });
    return { so_o_doi: d.length, chi_doi_sang_Passed: d.every(x => / -> Passed /.test(x)), chua_test_con: B.stat.flat().filter(x => TODO.test(x)).length, d };
  };

  // Số slide (như hiện trên thanh bên) -> id slide.
  T.ids = () => { const o = {}; document.querySelectorAll('[id^="filmstrip-slide-"]').forEach(e => { const m = e.id.match(/^filmstrip-slide-(\d+)-(.+)$/); if (m && !(+m[1] + 1 in o)) o[+m[1] + 1] = m[2].replace(/-bg$/, ''); }); return o; };

  // Toạ độ các ô chưa test (New, Pending, TRỐNG) trên những slide cần xem.
  T.scan = async nums => {
    const ids = T.ids(), k = T.FRAME_W ? T.FRAME_W / innerWidth : 1, out = {};
    for (const n of nums) {
      if (!ids[n]) { out[n] = 'không thấy id, cuộn thanh slide bên trái tới đó rồi chạy lại'; continue; }
      await T.open(ids[n]);
      const C = T.cells();
      const st = C.filter(c => ST.test(c.t) || c.t === 'Bỏ');
      // Tên event không có chữ trạng thái nào cùng hàng = ô trống. Không có cột mẫu thì phải nhìn screenshot.
      const colX = st.length ? Math.min(...st.map(c => c.x)) + 20 : null;
      const blank = C.filter(c => EV.test(c.t.replace(/\s/g, '')) && !st.some(d => Math.abs(d.y - c.y) < 12))
        .map(c => `${colX === null ? '?' : Math.round(colX * k)},${Math.round((c.y + c.h / 2) * k)} TRỐNG <- ${c.t}`);
      out[n + ' ' + ids[n]] = C.filter(c => TODO.test(c.t)).map(c => {
        const row = C.filter(d => Math.abs(d.y - c.y) < 30 && d.x < c.x - 50 && d.y >= c.y - 3).sort((a, b) => a.y - b.y).map(d => d.t.slice(0, 50));
        return `${Math.round((c.x + c.w / 2) * k)},${Math.round((c.y + c.h / 2) * k)} ${c.t} <- ${row.slice(0, 4).join(' / ')}`;
      }).concat(blank);
    }
    return out;
  };

  // Gác cửa: ném lỗi khi có gì khác dự kiến, nhờ đó browser_batch dừng ngay.
  const other = () => T.cells().filter(c => c.t && !ST.test(c.t)).map(c => c.t).join('|');
  const passed = () => T.cells().filter(c => c.t === 'Passed').length;
  // go(id): mở slide, nhớ trạng thái gốc. chk(id, k): đã đổi đúng k ô sang Passed, không gì khác thay đổi.
  T.go = async id => { await T.open(id); T.base = other(); T.p0 = passed(); return T.chk(id, 0); };
  T.chk = async (id, k) => {
    await sleep(500);
    if (location.hash !== '#slide=id.' + id) throw new Error('sai slide: ' + location.hash);
    if (other() !== T.base) throw new Error('chữ ngoài cột trạng thái đã đổi, hoàn tác ngay');
    if (passed() - T.p0 !== k) throw new Error(`đã đổi ${passed() - T.p0} ô, dự kiến ${k}`);
    return 'ok, đã đổi ' + k;
  };
  return 'đã nạp __trk, innerWidth=' + innerWidth;
})()
