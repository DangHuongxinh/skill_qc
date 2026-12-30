# Tiêu chí ISTQB áp dụng vào skill

Nguồn: ISTQB CTFL Syllabus v4.0.1 và CTAL-TA Syllabus v4.0 (© ISTQB). Phần dưới diễn giải lại cho app Android, số trong ngoặc là mục trong syllabus. Đọc file này **trước Bước 5**. `scripts/istqb_checks.py` kiểm tự động các mục có dấu ⚙.

## Mục lục
1. Chín tiêu chí của một test case
2. Oracle: căn cứ để nói expected là đúng
3. Rủi ro → priority
4. Model độ phủ: chọn kỹ thuật, khai coverage item
5. Postcondition, môi trường, dữ liệu
6. Chọn phạm vi hồi quy
7. Test charter · tiêu chí dừng
8. Nâng spec cũ lên schema 2

---

## 1. Chín tiêu chí của một test case (TA 1.3.2)

| Tiêu chí | Trong skill nghĩa là |
|---|---|
| Đúng đắn | Steps thật sự làm lộ được điều `title` nói; expected có oracle (§2) |
| Khả thi | Chạy được trên máy đang có, với dữ liệu tạo được. ⚙ Không phụ thuộc TC khác: tự viết đủ trạng thái đầu |
| Cần thiết | ⚙ Gắn ít nhất một `risks`. ⚙ Không trùng, không có TC "giữ chỗ — xem Mxx-nnn" |
| Dễ hiểu | Người khác đọc là chạy được; TC phức tạp thì tách |
| Truy vết | ⚙ `risks` + coverage item + `evidence`. ⚙ ID không đổi giữa các build (`--keep-ids`) |
| Nhất quán | Một khái niệm một tên; tên màn trùng `screens[]` |
| Chính xác | ⚙ Chỉ một cách hiểu. Không dùng "một vài", "phù hợp", "nếu cần", "khớp Figma", "đúng Design" ở expected/steps: ghi số, mã màu, text |
| Đầy đủ | ⚙ Precondition, dữ liệu, expected, `postcondition` khi TC đổi môi trường |
| Ngắn gọn | ⚙ ≤ 10 bước, ≤ 8 expected, một hành vi |

**Lớp UI/UX:** tiêu chí Chính xác đạt được nhờ link tới **đúng frame, đúng trạng thái** (`figma_url`), không phải bằng mô tả lời. Expected và Steps không tả giao diện. Chi tiết: `figma-crosscheck.md`.

## 2. Oracle (TA 1.3.4)

`evidence` trả lời "lấy ở đâu". `oracle` trả lời "**vì sao điều đó là ĐÚNG**". APK đang test chỉ cho biết app **đang** làm gì. Nếu bản build sai thì expected chép từ APK cũng sai theo, và TC vẫn Passed.

| `oracle` | Dùng khi |
|---|---|
| `Spec` | Dev/PO đã trả lời, release notes, card Trello, mô tả trên store |
| `Figma` | Có frame tương ứng đã đối chiếu. ⚙ Bắt buộc với TC UI/UX có `figma_url`; không dùng khi `figma_missing` |
| `Chuẩn nền tảng` | Hành vi Android/Google Play quy định: Back, quyền, huỷ gói, vùng chạm 48dp |
| `Bất biến` | Đúng trong mọi trường hợp: không mất dữ liệu, không lộ note khoá, không trừ tiền hai lần, không văng |
| `Bản trước` | Bản đã phát hành cư xử như vậy và release notes không nói đổi |
| `Metamorphic` | Không biết kết quả đúng, nhưng biết quan hệ giữa hai lần chạy (§4) |
| `APK` | Chỉ quan sát từ chính bản đang test |

- ⚙ TC `Nghiêm trọng`/`Cao` **không được** chỉ có `["APK"]`. Cách xử lý theo thứ tự: tìm oracle thứ hai → viết expected theo bất biến → ghi `TBC` + câu hỏi Dev.
- Không khai oracle cho đủ. `Spec` phải chỉ ra được tài liệu trong `evidence`; `Bản trước` phải ghi version.
- APK mâu thuẫn với oracle mạnh hơn (`Spec`, `Chuẩn nền tảng`, `Bất biến`) → expected theo **oracle đó**, `confidence = "Nghi lỗi"`, `note` ghi hành vi thực tế. Riêng `Figma` lệch: TC UI/UX giữ link, ghi chênh lệch vào `note` và đánh `Lệch Figma`, vì chưa biết bên nào mới.

## 3. Rủi ro → priority (CTFL 5.2, TA 2.1)

Mỗi epic khai `risks[]` **trước khi viết TC**. Rủi ro là hậu quả người dùng/doanh nghiệp chịu ("Mất nội dung note khi app bị kill lúc đang lưu"), không phải tên tính năng.

- `impact`: 3 = mất dữ liệu, lộ riêng tư, sai tiền, không dùng được app · 2 = tính năng chính hỏng, có cách khác · 1 = khó chịu, cosmetic
- `likelihood`: 3 = code mới/vừa sửa, từng có bug, logic nhiều nhánh, phụ thuộc bên ngoài · 2 = có sửa gần đó · 1 = ổn định lâu, đơn giản
- `quality`: một đặc tính ISO/IEC 25010:2023 (danh sách trong `istqb_checks.py`)

| Mức ⚙ | likelihood 1 | 2 | 3 |
|---|---|---|---|
| **impact 3** | Cao | Nghiêm trọng | Nghiêm trọng |
| **impact 2** | Trung bình | Trung bình | Cao |
| **impact 1** | Thấp | Thấp | Trung bình |

- `priority` của TC ≤ mức rủi ro cao nhất nó phủ. TC phụ của cùng rủi ro được thấp hơn, nhưng ít nhất một TC phải đúng mức.
- ⚙ Rủi ro Cao trở lên phải có TC, hoặc `accept` ghi ai chấp nhận và vì sao.
- Priority Cao/Nghiêm trọng chiếm quá ~40% số TC thì ưu tiên hết tác dụng: xem lại điểm.
- Bug lịch sử của dự án (báo cáo cũ, Trello) là đầu vào tốt nhất cho `likelihood`: lỗi hay tụ theo cụm.

## 4. Model độ phủ (CTFL 4.2, TA 3.1–3.3)

Trước khi viết TC cho một chức năng, chọn kỹ thuật theo **loại lỗi muốn bắt**, khai model trong `models[]`, rồi viết TC phủ từng item. Độ phủ = item có TC / item khả thi, do script tính.

| Dấu hiệu | `type` | Bắt lỗi gì |
|---|---|---|
| Dữ liệu chia nhóm, xử lý giống nhau trong nhóm | `EP` | Bỏ sót một loại dữ liệu |
| Có giới hạn số/độ dài **biết được** | `BVA` | Sai dấu `<` / `<=`, sai hằng số |
| Giới hạn phụ thuộc ≥ 2 biến (số note × số lần mở) | `DOMAIN` | Sai biên khi các điều kiện tương tác |
| Kết quả phụ thuộc tổ hợp điều kiện (gói × RC × đã khoá) | `DT` | Thiếu/mâu thuẫn quy tắc |
| Hành vi phụ thuộc trạng thái trước đó (khoá, sync, ghi âm, gói) | `STATE` | Kẹt trạng thái, chuyển sai |
| Dữ liệu người dùng tạo ra (note, checklist, folder, nhắc nhở) | `CRUD` | Mất, sót, không đồng nhất dữ liệu |
| Luồng nhiều bước có mục tiêu (mua gói, sao lưu, onboarding) | `SCENARIO` | Gãy luồng, thiếu xử lý ngoại lệ |
| ≥ 3 tham số độc lập (OS × ngôn ngữ × cỡ chữ × theme) | `PAIRWISE` | Lỗi tương tác giữa 2 tham số |
| Không có expected chắc chắn (AI, đồng bộ, tìm kiếm, sắp xếp) | `METAMORPHIC` | Sai logic dù không biết đáp án |

Phần còn lại dùng `technique` trên TC: `Đoán lỗi`, `Checklist` (các mục UI/UX của mẫu), `Khám phá`. ⚙ TC nào cũng phải thuộc một model hoặc có `technique`. Không dựng model cho màn tĩnh.

### Mức phủ tối thiểu theo rủi ro

| Kỹ thuật | Rủi ro ≤ Cao | Nghiêm trọng |
|---|---|---|
| BVA | `2-value`: min−1, min, max, max+1 | `3-value`: thêm min−2, min+1, max−1, max+2 |
| DOMAIN | `simplified`: ON + OFF mỗi biên | `reliable`: thêm IN + OUT |
| DT | Được gộp cột bằng `-` | Bảng đầy đủ, không gộp |
| STATE | `all`: mọi chuyển hợp lệ + thử mọi chuyển không hợp lệ | thêm `1-switch` hoặc `round-trip` |
| PAIRWISE | Mọi cặp | Mọi cặp + tổ hợp từng gây lỗi |

⚙ Item chưa phủ mà không có `na`/`accept` là ERROR nếu model gắn rủi ro Cao trở lên, WARNING nếu thấp hơn.

### Schema model

```json
"models": [
 {"id": "MD-M08-01", "type": "BVA", "screen": "Màn Đặt mã", "name": "Độ dài mã", "risks": ["R-M08-01"],
  "criterion": "3-value", "min": 4, "max": 8, "step": 1,
  "items": [{"id": "C1", "value": 3, "invalid": true, "tc": ["M08-011"]}]},
 {"id": "MD-M08-02", "type": "DT", "conditions": {"gói": ["free", "premium"], "mã": ["chưa đặt", "đã đặt"]},
  "items": [{"when": {"gói": "free", "mã": "-"}, "then": "mở paywall", "tc": ["M08-014"]}]},
 {"id": "MD-M08-03", "type": "STATE", "criterion": "all + round-trip", "initial": "Mở",
  "states": ["Mở", "Khoá"], "events": ["khoá", "nhập đúng mã", "nhập sai mã"],
  "items": [{"id": "T1", "from": "Mở", "event": "khoá", "to": "Khoá", "tc": ["M08-020"]},
            {"id": "T2", "from": "Khoá", "event": "nhập sai mã", "to": null, "tc": ["M08-021"]},
            {"id": "T3", "from": "Mở", "event": "nhập đúng mã", "na": "không có ô nhập mã khi note đang mở"}],
  "sequences": [{"path": ["T1", "T4"], "tc": ["M08-022"]}]},
 {"id": "MD-M04-01", "type": "CRUD", "entities": ["Note"], "items": [{"entity": "Note", "op": "C", "desc": "Nút Lưu", "tc": ["M04-010"]}]},
 {"id": "MD-M02-01", "type": "SCENARIO", "loops": [], "items": [{"kind": "main", "desc": "…", "tc": []}, {"kind": "extension"}, {"kind": "exception"}]},
 {"id": "MD-M01-01", "type": "PAIRWISE", "params": {"OS": ["16", "13"], "ngôn ngữ": ["vi", "en"], "theme": ["sáng", "tối"]},
  "exclude": [{"OS": "…", "theme": "…"}], "items": [{"values": {"OS": "16", "ngôn ngữ": "vi", "theme": "sáng"}, "tc": []}]},
 {"id": "MD-M01-02", "type": "DOMAIN", "criterion": "simplified", "borders": [{"id": "B1", "expr": "số note >= 3", "op": ">="}],
  "items": [{"points": {"B1": "ON"}, "desc": "3 note", "tc": []}, {"points": {"B1": "OFF"}, "desc": "2 note", "tc": []}]}
]
```
Mỗi item có đúng một trong: `tc` · `na` (không khả thi, bỏ khỏi mẫu số) · `accept` (khả thi nhưng cố ý không test, vẫn tính là chưa phủ).

**Sinh item tự động**, khỏi liệt kê tay (BVA, DT, STATE, CRUD, PAIRWISE):
```bash
python <skill>/scripts/istqb_checks.py gen model.json      # in ra model có đủ items, điền tc vào
```

### Quy tắc riêng từng kỹ thuật
- **Không che lỗi:** mỗi giá trị/chuyển trạng thái **không hợp lệ** một TC riêng ⚙. Giá trị hợp lệ cùng expected thì gộp được.
- **BVA:** giới hạn phải có bằng chứng. Không thấy giới hạn thì "5.000 ký tự" là thử tải, không phải biên: dùng `Đoán lỗi`, không khai BVA.
- **STATE:** liệt kê đủ ô trạng thái × sự kiện. Ô trống = câu hỏi "ở trạng thái này mà làm vậy thì sao?", thường ra bug hoặc câu hỏi Dev. Luôn đưa sự kiện **kill app rồi mở lại** vào bảng: luồng một lần (onboarding, paywall, đang ghi âm) hay mất trạng thái ở đúng ô này.
- **CRUD:** thiếu một trong C/R/U/D là bất thường cần hỏi. Sau mỗi U và D, kiểm **mọi nơi đọc**: Home, Search, Widget, Folder, Trash, bản đồng bộ. Thêm thao tác trên thứ đã xoá/không tồn tại.
- **SCENARIO:** 1 luồng chính, các luồng thay thế (vẫn đạt mục tiêu), các ngoại lệ (không đạt). Có vòng lặp: 0, 1, nhiều, tối đa.
- **METAMORPHIC:** mỗi quan hệ một item, TC chạy đủ cặp nguồn + biến đổi. Ví dụ:
  - Sync hai lần liên tiếp → số note không đổi (đã từng bắt được lỗi nhân đôi note)
  - Đổi cách sắp xếp → tập note giữ nguyên, chỉ khác thứ tự
  - Thêm ký tự vào từ khoá tìm kiếm → tập kết quả không lớn hơn
  - Cùng đoạn ghi âm, chạy AI hai lần → cùng ngôn ngữ, cùng các ý chính
- Model lộ ra chỗ thiếu/mâu thuẫn của app thì ghi thành câu hỏi Dev: đây là lợi ích chính của việc dựng model (TA 5.2.1).

## 5. Postcondition, môi trường, dữ liệu (TA 1.2.3, 1.3.3, 1.3.5)

- `postcondition` ⚙: bắt buộc khi TC đổi mạng, quyền, cỡ chữ, ngôn ngữ, giờ, theme, hoặc để lại dữ liệu ảnh hưởng TC sau. Script nối vào cuối ô Steps: `Khôi phục sau test: …`.
- `env_requirements[]` (workbook.json): `{id, description, fidelity, owner, notes}` cho máy, tài khoản test, mạng, RC condition. `fidelity` = khác gì so với máy người dùng thật (emulator không có Play Billing…).
- `data_sets[]`: `{id, description, create, privacy, notes}`, ví dụ `DS-01: 50 note, 5 khoá, 3 folder`. TC gọi bằng mã để không chép dữ liệu ra nhiều nơi. Không dùng dữ liệu người dùng thật chưa ẩn danh; không ghi mật khẩu vào file.

## 6. Chọn phạm vi hồi quy (CTFL 2.2.3, TA 2.2)

Khi có build mới, khai `impact[]` trong workbook.json: `{change, evidence, direct, related, selection, tests}`.
1. **Thay đổi:** diff `apk_facts.json`, `rc_matrix.json`, release notes.
2. **Trực tiếp:** epic chứa thứ đổi → sửa spec, chạy lại toàn bộ TC của phần đó.
3. **Liên quan:** epic dùng chung dữ liệu/màn/SDK (tra model `CRUD`: ai đọc entity vừa đổi?).
4. **Bổ sung:** TC từng Failed hoặc bắt được bug (lịch sử) + TC phủ rủi ro Nghiêm trọng + E2E của luồng dùng nhiều nhất.
5. Bug đã sửa: chạy lại TC từng Failed (xác nhận), rồi mới hồi quy vùng xung quanh.

E2E chọn theo rủi ro và tần suất dùng, không chia đều số case cho mỗi epic.

## 7. Test charter · tiêu chí dừng

**Charter** (TA 3.4.1): 1–3 cái cho vùng rủi ro cao mà tài liệu ít hoặc oracle yếu. Ghi `charters[]`: `{id: "CH-01", explore, with, discover, risks, duration: "60 phút", scope, out_of_scope, entry, ideas}`. Charter không liệt kê từng bước.

**Dừng sinh TC khi** (thay cho đếm số lượng): mọi rủi ro Cao trở lên có TC đúng mức · mọi item của model gắn rủi ro Cao trở lên đã phủ hoặc có `na`/`accept` · 5 lớp mỗi màn đã xét · mọi mục mobile đã trả lời (`mobile-testing.md`) · 0 ERROR. Thêm TC không phủ rủi ro hay item mới nào thì đừng thêm.

## 8. Nâng spec cũ lên schema 2

`"schema_version": 2` trong `workbook.json` biến các quy tắc ⚙ thành ERROR. Spec cũ không có field này chỉ nhận WARNING cho các quy tắc ISTQB. Riêng `figma_url`/`figma_missing` của UI/UX bắt buộc với mọi spec. Dự án mới dùng 3 = toàn bộ quy tắc của 2 + danh sách mobile và máy test (`mobile-testing.md`).

Nâng dần: chỉ epic được cập nhật mới cần `risks`, `models` và ba field TC (`risks`, `oracle`, `technique`), nhưng để bật 2 thì **mọi** epic đang có TC phải xong. Trước lúc đó cứ thêm vào epic đang sửa: validator đã kiểm `risks`/`models` của epic đó ở mức WARNING.

CT-MAT 2019 (mobile) chỉ dùng làm danh sách nhắc việc; mâu thuẫn với file này thì theo file này.

**Ngoài phạm vi skill:** chạy test, báo lỗi, phân tích kết quả (dùng `android-parallel-test-runner`), white-box, quản lý kế hoạch và ước lượng.
