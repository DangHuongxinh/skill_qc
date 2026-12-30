# Output format — workbook theo "Mẫu viết TCs.xlsx" + JSON content spec

Đọc file này trước khi viết spec. Bạn chỉ viết **nội dung** (JSON); `scripts/build_workbook.py` dựng **cấu trúc** theo đúng file mẫu `assets/Mau_viet_TCs.xlsx`. Đừng tự sửa xlsx bằng openpyxl: mọi thay đổi cấu trúc phải đi qua script, để lần chạy nào cũng ra cùng một layout.

## Mục lục
1. Cấu trúc workbook (sheet nào, thứ tự)
2. Layout sheet epic (theo file mẫu)
3. JSON spec: thư mục và schema
4. Lệnh chạy

---

## 1. Cấu trúc workbook

| # | Sheet | Nguồn trong spec | Ghi chú |
|---|---|---|---|
| 1 | `Build Info` | `build_info` + thống kê tự tính | Phạm vi lần này, version APK, SHA-256, Figma, RC, thiết bị đã chạy thật, phân bổ TC theo 5 lớp |
| 2 | `Coverage Matrix test case` | `dimensions` + `modules[].coverage` + `rationale` | Ma trận Epic × Dimension (✓ / ✓* / trống). Cột cuối `Số TC` là công thức đếm sống |
| 3…n | 1 sheet / epic | `modules[].testcases` | Layout theo file mẫu (§2). Tên sheet = `sheet` (≤ 31 ký tự, không có `[]:*?/\`) |
| n+1 | `<Project> E2e Regression` | `e2e.groups` | Bộ smoke/regression rút gọn, **tiếng Anh**, nhóm theo epic |
| n+2 | `Điểm chạm IAP` | `iap_touchpoints` | Chỉ sinh khi app có IAP |
| n+3 | `Câu hỏi Dev (TBC)` | `questions` | Cột "TC liên quan" tự tính từ các TC có nhắc Q-ID |

| n+4… | `Rủi ro sản phẩm` · `Độ phủ kỹ thuật` · `Phạm vi hồi quy` · `Môi trường & Dữ liệu` · `Test Charter` | `modules[].risks` · `modules[].models` · `impact` · `env_requirements` + `data_sets` · `charters` | Chỉ sinh khi spec có dữ liệu. Độ phủ do script tính |

Không còn sheet `Gap Figma-APK`: lệch Figma ghi thẳng vào cột **Note/ Bug ID** của TC (`note`).

Ở các sheet phụ, TC được tham chiếu dạng `M01 TC-7` = dòng `TC-7` trong sheet của epic M01 (đúng số QA nhìn thấy ở cột A).

Thứ tự epic nên đi theo hành trình người dùng: Onboarding → Home → Editor chính → tính năng phụ → Settings → **Quyền hệ điều hành** → **Gián đoạn**. Hai sheet cuối là epic chéo (cross-cutting), xem `coverage-and-techniques.md` §5.

## 2. Layout sheet epic (script tự dựng, giống file mẫu)

**Dashboard** (cột D…K), mỗi môi trường một khối 3 dòng, cách nhau 1 dòng (dòng 2–4, 6–8, 10–12 với 3 môi trường):

| | D | E | F | G | H | I | J | K |
|---|---|---|---|---|---|---|---|---|
| dòng 1 | `Environment ` | tên môi trường | `Total TCs` | `Passed` | `Failed` | `Pending` | `N/A` | `Remain` |
| dòng 2 | `Create date` | ngày sinh | `COUNTIF(A:A,"TC-*")` | `COUNTIF` cột kết quả của môi trường | … | … | … | Total − Passed − Failed − Pending − N/A |
| dòng 3 | `Tester` | tên tester | | % | % | % | % | % |

**Bảng test case:** header ở dòng `4 × số môi trường + 3` (3 môi trường → **dòng 15**, đúng file mẫu).

| Cột | Header | Lấy từ field |
|---|---|---|
| A | TC ID | Công thức của mẫu `=IF(D="","","TC-"&COUNTA(...))`: tự đánh `TC-1, TC-2…` theo dòng, QA chèn dòng vẫn đúng |
| B | Test Objects | `object` (đối tượng con: `Objects`, `Color`, `Usability`, `Images`, `Scroll Up / Down`, `Zoom in / Zoom out`, `Nút Lưu`…) |
| C | Precondition/ Sub Object | `precondition` |
| D | Descriptions | `title` (không có tag) |
| E | Steps | `steps[]` → `1) …\n2) …` (script tự đánh số). `test_data` khác `N/A` được nối thêm dòng `Dữ liệu test: …`; `postcondition` nối thêm dòng `Khôi phục sau test: …` |
| F | Expected Result (*) | UI/UX dùng hyperlink **Mở Figma** tới frame. Thiếu frame hiện ô vàng có lý do trong ghi chú ô. Bốn lớp còn lại dùng `expected[]` |
| G/H, I/J, K/L | Test result (env) · Executed Date (env) | **để trống**, QA điền khi chạy. Dropdown `Passed/Failed/Pending/N/A` |
| M | Tester (*) | để trống; dropdown từ `testers` |
| N | Note/ Bug ID | `note` (Lệch Figma, Nghi lỗi, Q-ID của UI/UX); QA ghi Bug ID khi Failed |

**Dòng nhóm** (bắt đầu từ dòng 16):
- **Dòng màn / chức năng**: nền `#6AA84F`, chữ đậm, tên ở cột B (= `screen`).
- Ngay dưới là **5 dòng lớp**, nền `#93C47D` như dòng "Compatibility"/"Function" của mẫu, luôn theo thứ tự:
  `UI/UX` → `Flow (Navigation)` → `Function` → `Integration` → `Edge case`.
  Dưới mỗi dòng lớp là các TC của lớp đó. Lớp khai N/A thì dòng lớp ghi `N/A — <lý do>` ở cột C và không có TC.
- Dòng nhóm để trống cột D nên không bị đếm thành TC.

**Cột ẩn cho automation** (sau Note/ Bug ID, nền xám, ẩn): `Ref ID · Layer · Test_data · Priority · Automatable · Locator · RC_Setup · Evidence · Confidence · Dimensions · Risks · Oracle · Technique · Coverage_Items · Postcondition`. `Ref ID` là mã `Mxx-nnn` dùng để tham chiếu và để `--carry-results` khớp TC giữa các build.

**Style:** Times New Roman 12; header nền `#6AA84F` đậm; nhãn dashboard nền `#93C47D`; viền thin; wrap text. Không freeze pane (giống mẫu).

## 3. JSON spec

### Thư mục

```
<work>/spec/
├── workbook.json          meta + dimensions + danh sách epic (không chứa testcases)
└── modules/
    ├── M01.json           {"code": "M01", "screens": [...], "testcases": [...]}
    ├── M02.json
    └── …
```

### `workbook.json`

```json
{
  "schema_version": 3,
  "project": "FlyNote",
  "tester": "HuongDT",
  "testers": ["HuongDT", "MoVH"],
  "environments": ["Android 16", "Android 14/15", "Android 9/11/12/13"],
  "build_info": {
    "scope": "Toàn bộ app | Epic: Onboarding, Paywall — paywall mới",
    "package": "com.eco.note", "version_name": "1.11.29", "version_code": "408",
    "min_sdk": "23", "target_sdk": "36", "apk_file": "408.apk", "apk_sha256": "…",
    "figma": "<link>", "figma_checked": "Có — 12/14 màn | Không — chưa authorize Figma | Không — chưa có link Figma",
    "remote_config": "remote_config.json (version 214, export dd/mm/yyyy)",
    "device_explored": "Emulator API 36 | Không chạy thật", "notes": ""
  },
  "dimensions": [ {"code": "D1", "name": "Core Functional (Happy path)", "detail": "…"}, "… D13", "D14+ chiều riêng của app" ],
  "modules": [
    {"code": "M01", "name": "Onboarding/First run", "sheet": "Onboarding & First run",
     "coverage": {"D1": "✓", "D9": "✓*"}, "rationale": "D1: … D9*: chỉ khi …"},
    {"code": "M02", "name": "Home", "sheet": "Home — danh sách note", "coverage": {"D1": "✓"},
     "rationale": "…", "planned_only": true}
  ],
  "env_requirements": [{"id": "ENV-01", "description": "…", "fidelity": "…", "owner": "…", "notes": ""}],
  "data_sets": [{"id": "DS-01", "description": "…", "create": "…", "privacy": "Dữ liệu giả", "notes": ""}],
  "charters": [], "impact": [],
  "mobile": {"HW-4": {"charter": ["CH-01"]}, "HW-1": {"na": "App không ghi âm, không phát tiếng"}},
  "device_portfolio": {"basis": "Play Console, 30 ngày", "devices": [{"model": "…", "os": "16", "screen": "…", "ram": "…", "share": "…", "why": "…"}]},
  "e2e": {"sheet": "FlyNote E2e Regression", "groups": [
    {"title": "Onboarding / First Run", "cases": [
      {"module": "Onboarding", "step": "Open app first time", "expected": "Splash + Onboarding appears, no crash",
       "test_data": "", "ref": "M01-002"}]}]},
  "iap_touchpoints": [
    {"touchpoint": "Bấm lock note màn NOTE", "code": "InApp_19", "screen": "TextNoteActivity",
     "condition": "user free; RC paywall_button_… ", "refs": ["M09-012"], "evidence": "rc_defaults: …"}],
  "questions": [
    {"id": "Q-M02-01", "module": "M02", "question": "…?", "context": "evidence đã thấy", "owner": "Dev"}]
}
```

### File epic (`modules/Mxx.json`)

```json
{
  "code": "M01",
  "screens": [
    {"name": "Màn Splash lần đầu", "layers_na": {"Function": "Splash không có thao tác người dùng"}},
    {"name": "Màn Onboarding"}
  ],
  "risks": [ {"id": "R-M01-01", "risk": "Người dùng mới kẹt ở splash, không vào được app", "quality": "Reliability",
              "likelihood": 2, "impact": 3, "rationale": "Phụ thuộc mạng và Remote Config"} ],
  "models": [ "… xem istqb-criteria.md §4" ],
  "retired_ids": [],
  "testcases": [ { "id": "M01-001", "screen": "Màn Splash lần đầu", "layer": "UI/UX", "figma_url": "https://www.figma.com/design/FILE_KEY/App?node-id=12-345", "...": "..." } ],
  "questions": [], "iap_touchpoints": []
}
```

- `screens[]` (nên có): thứ tự màn/chức năng trong sheet, và `layers_na` = lớp không áp dụng + **lý do**. Màn không khai ở đây thì lấy theo thứ tự xuất hiện trong `testcases`.
- Tên màn là thứ QA đọc ở dòng nhóm, viết rõ: `Màn Onboarding`, `Dialog Xoá note`, `Chức năng Ghim note`.

### Test case (`testcases[]`)

| Field | Bắt buộc | Giá trị |
|---|---|---|
| `id` | nên có | `Mxx-nnn` theo thứ tự trong file (`validate_spec.py --fix-ids` sắp lại và đánh số) |
| `screen` | ✓ | Màn / chức năng chứa TC, trùng tên trong `screens[]` |
| `layer` | ✓ | `UI/UX` · `Flow` · `Function` · `Integration` · `Edge case` (xem `writing-rules.md` §2) |
| `object` | ✓ | Đối tượng con ngắn gọn (cột Test Objects) |
| `precondition` | ✓ | Trạng thái trước khi test: dữ liệu, tài khoản free/premium, OS, mạng, biến thể RC |
| `title` | ✓ | Câu ngắn mô tả điều kiểm tra (cột Descriptions) |
| `steps` | ✓ | Mảng hành động. UI/UX chỉ ghi cách đến trạng thái cần xem |
| `figma_url` | UI/UX | HTTPS tới một frame Figma có `node-id` xác thực. Xem `figma-crosscheck.md`. Không lấy link file hoặc trang chung |
| `figma_missing` | UI/UX thiếu frame | Lý do chưa có đích. Chỉ khai một trong hai trường Figma trên mỗi TC UI/UX |
| `expected` | Ngoài UI/UX | Mảng kết quả quan sát được. `BẮT BUỘC: …` cho bất biến; `TBC: … (Q-Mxx-nn)` khi chưa rõ |
| `test_data` |  | Giá trị cụ thể; bỏ trống hoặc `N/A` nếu không cần. Hiện ở cuối cột Steps |
| `note` |  | Ghi khi `Lệch Figma: …` / `Nghi lỗi: …` hoặc Q-ID của UI/UX |
| `priority` | ✓ | `Nghiêm trọng` · `Cao` · `Trung bình` · `Thấp` |
| `automatable` | ✓ | `Y` · `N` · `Partial` |
| `locator` |  | `id/<resource-id>`, `text:"…"`, `activity: <class>`. Chỉ ghi locator đã thấy thật (resources/snapshot) |
| `rc_setup` |  | `key = value` cần ép trước khi test |
| `evidence` | ✓ | Nguồn: `manifest: …`, `strings.tsv: <name>`, `dex: <string>`, `rc_defaults: k=v`, `device: snapshot NN`, `Figma node …` |
| `confidence` | ✓ | `Verified` · `Chỉ APK` · `Lệch Figma` · `Nghi lỗi` · `TBC` |
| `risks` | ✓ | `["R-Mxx-nn"]`, khai trong `risks[]` của epic |
| `oracle` | ✓ | Một hoặc nhiều: `Spec` · `Figma` · `Chuẩn nền tảng` · `Bất biến` · `Bản trước` · `Metamorphic` · `APK` |
| `technique` | khi không thuộc model nào | `["Đoán lỗi"]` · `["Checklist"]` · `["Khám phá"]` |
| `mobile` | khi TC phủ mục mobile | Mã trong `assets/mobile-checklist.json`, ví dụ `["NET-1"]`. Xem `mobile-testing.md` §1 |
| `postcondition` | khi đổi môi trường | Mảng bước khôi phục |
| `dims` | ✓ | Các chiều Coverage mà TC phục vụ, ví dụ `["D1","D4"]` |

## 4. Lệnh chạy

```bash
python scripts/validate_spec.py <work>/spec --apk <work>/apk            # 0 ERROR mới được build; đọc kỹ WARNING
python scripts/validate_spec.py <work>/spec --apk <work>/apk --fix-ids  # sắp TC theo màn → lớp, đánh lại ID + cập nhật tham chiếu
python scripts/build_workbook.py <work>/spec <work>/<Project>_TestCase_v<versionName>.xlsx --apk <work>/apk
python scripts/build_workbook.py <work>/spec new.xlsx --carry-results old.xlsx   # build mới, giữ kết quả TC không đổi
```
- Validator báo ERROR khi: thiếu `screen`/`layer`, màn thiếu lớp mà không khai `layers_na`, sai thứ tự lớp, TC của một màn bị tách đoạn.
- `--apk` bật kiểm tra bằng chứng: text trong ngoặc kép và tên event ở expected phải có trong APK.
- `"planned_only": true` trên epic: epic chỉ hiện trong Coverage Matrix ("chưa sinh"), không có sheet. Dùng khi chạy một phần app mà chưa có lần chạy trước.
- `--fix-ids --keep-ids`: dùng cho bộ đã giao hoặc đã chạy; ID cũ giữ nguyên, chỉ TC chưa có `id` được cấp số mới.
- Tên file `…_v<version>.xlsx` phải khớp `build_info.version_name`, nếu không script dừng.
- `--carry-results` khớp TC bằng `Ref ID` + Descriptions + Steps + Expected; TC đã đổi nội dung thì bỏ kết quả cũ (đọc được cả file định dạng cũ có tag `[GUI]`…).

openpyxl không tính sẵn giá trị công thức. Excel / Google Sheets sẽ tự tính khi mở file, đó là hành vi bình thường.
