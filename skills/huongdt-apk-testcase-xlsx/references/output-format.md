# Output format — workbook chuẩn Fly Note + JSON content spec

Đọc file này trước khi viết spec. Bạn chỉ viết **nội dung** (JSON); `scripts/build_workbook.py` dựng **cấu trúc**. Đừng tự sửa xlsx bằng openpyxl: mọi thay đổi cấu trúc phải đi qua script, để lần chạy nào cũng ra cùng một layout.

## Mục lục
1. Cấu trúc workbook (sheet nào, thứ tự, cột nào)
2. Layout sheet module
3. JSON spec: thư mục và schema
4. Lệnh chạy

---

## 1. Cấu trúc workbook

| # | Sheet | Nguồn trong spec | Ghi chú |
|---|---|---|---|
| 1 | `Build Info` | `build_info` + thống kê tự tính | Version APK, SHA-256, Figma, RC, thiết bị đã chạy thật. Dùng để diff giữa các build |
| 2 | `Coverage Matrix test case` | `dimensions` + `modules[].coverage` + `rationale` | Ma trận Module × Dimension (✓ / ✓* / trống). Cột cuối `Số TC` là công thức đếm sống |
| 3…n | 1 sheet / module | `modules[].testcases` | Tên sheet = `sheet` (≤ 31 ký tự, không có `[]:*?/\`) |
| n+1 | `<Project> E2e Regression` | `e2e.groups` | Bộ smoke/regression rút gọn, **tiếng Anh**, nhóm theo module |
| n+2 | `Điểm chạm IAP` | `iap_touchpoints` | Chỉ sinh khi app có IAP |
| n+3 | `Câu hỏi Dev (TBC)` | `questions` | Cột "TC liên quan" tự tính từ các TC có nhắc Q-ID |
| n+4 | `Gap Figma-APK` | `gaps` | Lệch giữa Figma và APK |

Thứ tự module nên đi theo hành trình người dùng, giống Fly Note: Onboarding → Home → Editor chính → tính năng phụ → Settings → **Quyền hệ điều hành** → **Gián đoạn**. Hai sheet cuối là sheet chéo (cross-cutting), hầu như app nào cũng có, xem `coverage-and-techniques.md` §5.

## 2. Layout sheet module (script tự dựng)

- **Dashboard** ở đầu sheet: mỗi môi trường một khối 3 dòng (cách nhau 1 dòng), gồm:
  - `Environment <env>`
  - `Total TCs | Passed | Failed | Pending | N/A | Remain`
  - Dòng công thức `COUNTA` / `COUNTIF`
  - Dòng `Tester` + tỷ lệ %
  - Remain = Total − Passed − Failed − Pending − N/A. Đây là bản đã sửa lỗi trừ N/A hai lần và thiếu cột Failed của file mẫu.
- **Môi trường mặc định:** `Android 16`, `Android 14/15`, `Android 9/11/12/13`. Mỗi môi trường có cặp cột `Test result (<env>)` + `Executed Date (<env rút gọn>)`.
- **Header:** dòng `4 × số môi trường + 2` (3 môi trường → dòng 14). Dữ liệu bắt đầu từ dòng ngay dưới. Freeze ở cột H của dòng dữ liệu đầu tiên.
- **Cột hiển thị (giống Fly Note):**

| Cột | Header | Lấy từ field |
|---|---|---|
| A | TC ID | `id` (bỏ trống thì script tự đánh `Mxx-001`…) |
| B | Test Objects | `object` |
| C | Precondition/ Sub Object | `precondition` |
| D | Descriptions | `"[" + tag + "] " + title` (script tự ghép) |
| E | Test_steps | `steps[]` → `1) …\n2) …` (script tự đánh số) |
| F | Expected Result (*) | `expected[]` → mỗi ý một dòng |
| G | Test_data | `test_data` (rỗng → `N/A`) |
| H… | Test result / Executed Date × môi trường | **để trống**, QA điền khi chạy. Có dropdown `Passed/Failed/Pending/N/A` |
| … | Tester (*) · Note | `note` (chỉ ghi khi có lệch / nghi lỗi) |

- **Cột ẩn cho automation** (sau Note, nền xám, ẩn): `Priority · Automatable · Locator · RC_Setup · Evidence · Confidence · Dimensions`. AI agent automation đọc các cột này; QA nhìn file vẫn thấy đúng format quen thuộc.
- **Style:** Times New Roman 12; header nền `#6AA84F` đậm; nhãn dashboard nền `#93C47D`; viền hair cho header, thin cho dữ liệu; wrap text, căn trên.

## 3. JSON spec

### Thư mục (khuyến nghị: dễ chia module cho nhiều agent, dễ diff)

```
<work>/spec/
├── workbook.json          meta + dimensions + danh sách module (không chứa testcases)
└── modules/
    ├── M01.json           {"code": "M01", "testcases": [...]}
    ├── M02.json
    └── …
```
Có thể dùng 1 file duy nhất (testcases nằm trong `modules[]`) cho app nhỏ.

### `workbook.json`

```json
{
  "project": "FlyNote",
  "tester": "",
  "environments": ["Android 16", "Android 14/15", "Android 9/11/12/13"],
  "build_info": {
    "package": "com.eco.note", "version_name": "1.11.29", "version_code": "408",
    "min_sdk": "23", "target_sdk": "36", "apk_file": "408.apk", "apk_sha256": "…",
    "figma": "<link>", "figma_checked": "Có — 12/14 màn | Không (chưa authorize Figma)",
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
  "e2e": {"sheet": "FlyNote E2e Regression", "groups": [
    {"title": "Onboarding / First Run", "cases": [
      {"module": "Onboarding", "step": "Open app first time", "expected": "Splash + Onboarding appears, no crash",
       "test_data": "", "ref": "M01-001"}]}]},
  "iap_touchpoints": [
    {"touchpoint": "Bấm lock note màn NOTE", "code": "InApp_19", "screen": "TextNoteActivity",
     "condition": "user free; RC paywall_button_… ", "refs": ["M09-012"], "evidence": "rc_defaults: …"}],
  "questions": [
    {"id": "Q-M02-01", "module": "M02", "question": "…?", "context": "evidence đã thấy", "owner": "Dev"}],
  "gaps": [
    {"module": "M02", "screen": "Home", "type": "Text", "figma": "…", "apk": "…",
     "refs": ["M02-005"], "suggestion": "Hỏi Designer bản nào chốt"}]
}
```

### Test case (`modules/Mxx.json` → `testcases[]`)

| Field | Bắt buộc | Giá trị |
|---|---|---|
| `id` | nên có | `Mxx-nnn`, tăng dần liên tục trong module (`validate_spec.py --fix-ids` đánh lại được) |
| `object` | ✓ | Đối tượng test ngắn gọn: tên màn/khối/component (`First Splash`, `Item option`, `Share dialog`) |
| `precondition` | ✓ | Trạng thái trước khi test: dữ liệu, tài khoản free/premium, OS, mạng, biến thể RC |
| `tag` | ✓ | `FLOW` · `GUI` · `FUNCTION` · `EDGE` · `NEGATIVE` · `PERMISSION` · `INTEGRATION` |
| `title` | ✓ | Câu ngắn mô tả điều kiểm tra (không lặp tag) |
| `steps` | ✓ | Mảng bước, mỗi bước một hành động (`Observe: …` cho GUI) |
| `expected` | ✓ | Mảng kết quả quan sát được. `BẮT BUỘC: …` cho bất biến; `TBC: … (Q-Mxx-nn)` khi chưa rõ |
| `test_data` | ✓ | Giá trị cụ thể hoặc `N/A` |
| `note` |  | Chỉ ghi khi `Lệch Figma: …` / `Nghi lỗi: …` / tham chiếu Gap |
| `priority` | ✓ | `Nghiêm trọng` · `Cao` · `Trung bình` · `Thấp` |
| `automatable` | ✓ | `Y` · `N` · `Partial` |
| `locator` |  | `id/<resource-id>`, `text:"…"`, `activity: <class>`. Chỉ ghi locator đã thấy thật (resources/snapshot) |
| `rc_setup` |  | `key = value` cần ép trước khi test |
| `evidence` | ✓ | Nguồn: `manifest: …`, `strings.tsv: <name>`, `dex: <string>`, `rc_defaults: k=v`, `device: snapshot NN`, `Figma node …` |
| `confidence` | ✓ | `Verified` (APK khớp Figma) · `Chỉ APK` (chưa đối chiếu được Figma) · `Lệch Figma` · `Nghi lỗi` · `TBC` |
| `dims` | ✓ | Các chiều Coverage mà TC phục vụ, ví dụ `["D1","D4"]` |

## 4. Lệnh chạy

```bash
python scripts/validate_spec.py <work>/spec --apk <work>/apk            # 0 ERROR mới được build; đọc kỹ WARNING
python scripts/validate_spec.py <work>/spec --apk <work>/apk --fix-ids  # đánh lại TC ID + cập nhật mọi tham chiếu
python scripts/build_workbook.py <work>/spec <work>/<Project>_TestCase_v<versionName>.xlsx --apk <work>/apk
python scripts/build_workbook.py <work>/spec new.xlsx --carry-results old.xlsx   # build mới, giữ kết quả TC không đổi
```
- `--apk` bật kiểm tra bằng chứng: text trong ngoặc kép và tên event ở expected phải có trong APK.
- `"planned_only": true` trên module: module chỉ hiện trong Coverage Matrix ("chưa sinh"), không có sheet. Dùng khi chạy một phần app.
openpyxl không tính sẵn giá trị công thức. Excel / Google Sheets sẽ tự tính khi mở file, đó là hành vi bình thường.
