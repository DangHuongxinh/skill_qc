---
name: huongdt-apk-testcase-xlsx
description: Sinh hoặc cập nhật bộ test case Excel theo “Mẫu viết TCs.xlsx” của team từ APK/XAPK/APKS Android, kể cả regression, automation và cập nhật theo epic. APK là nguồn hành vi, Firebase Remote Config bổ sung biến thể. Mỗi TC UI/UX mở thẳng frame Figma của màn và trạng thái qua hyperlink trong Expected Result. Hỏi trước 5 câu về dự án, APK, phạm vi, Figma và Remote Config. Mỗi epic một sheet, mỗi màn đủ 5 lớp UI/UX, Flow, Function, Integration và Edge case. Kèm Build Info, Coverage Matrix, E2E Regression, Điểm chạm IAP và Câu hỏi Dev. Dùng khi người dùng muốn gen testcase, sinh TCs hoặc tạo file Excel từ bản cài Android. Không dùng nếu nguồn là PRD, Epic, User Story hoặc chỉ cần review bộ test case có sẵn.
---

# APK → Test case xlsx (theo "Mẫu viết TCs.xlsx")

Skill biến 3 input thành một workbook test case theo đúng file mẫu của team (`assets/Mau_viet_TCs.xlsx`):

| Input | Vai trò | Bắt buộc |
|---|---|---|
| **APK** (`.apk` / `.xapk` / `.apks`) | **Nguồn chuẩn**: hành vi, màn, text, event, RC default, quyền | ✓ |
| **Remote Config** (file JSON export từ Firebase) | Ma trận tham số: mỗi key/variant là một nhánh test | Rất nên có |
| **Link Figma** | Đích trực tiếp của TC UI/UX trong cột F. Ghi lệch vào Note/ Bug ID | Nên có |

Thường không có PRD. Vì vậy hành vi lấy từ APK, còn chỗ nào APK không trả lời được thì thành **câu hỏi cho Dev**. Thiết kế test theo ISTQB CTFL v4.0.1 và CTAL-TA v4.0: rủi ro trước, kỹ thuật và độ phủ đo được, rồi mới viết TC. Đặc thù điện thoại (pin, mạng, trợ năng, phần cứng, bảo mật…) theo danh sách bắt buộc ở `references/mobile-testing.md`.

## Nguyên tắc

1. **UI/UX dùng link trực tiếp.** Mỗi TC UI/UX khai `figma_url` tới đúng frame và trạng thái. Ô F (Expected Result) chỉ hiện hyperlink **Mở Figma**. Không diễn giải giao diện ở Steps, Descriptions hay Expected. Thiếu frame thì khai `figma_missing` cùng lý do, tuyệt đối không đoán node hoặc dùng trang chung. Xem `references/figma-crosscheck.md`.
   - **Bốn lớp còn lại: APK là nguồn về việc app ĐANG làm gì, không phải bằng chứng là nó ĐÚNG.** Expected mô tả điều app thật sự làm (static + chạy thật), và mỗi TC khai `oracle` = căn cứ để coi điều đó là đúng. TC `Nghiêm trọng`/`Cao` không được chỉ dựa vào APK (`references/istqb-criteria.md` §2). Nếu Figma lệch, giữ link của UI/UX, ghi `Lệch Figma: …` vào `note` (cột Note/ Bug ID) và đánh `confidence = "Lệch Figma"`.
   - Ngoại lệ: crash, ANR, text placeholder chưa thay, nút chết. Tương tự khi APK trái với spec Dev xác nhận, quy định Android/Google Play, hoặc bất biến (mất dữ liệu, lộ note khoá, sai tiền). Những thứ này không phải chủ đích, nên expected ghi hành vi đúng và đánh `Nghi lỗi`.
2. **Không bịa.** Text, giới hạn, tên event, thời gian, điều kiện hiện paywall chỉ được viết khi có bằng chứng (`strings.tsv`, `dex_strings.txt`, `rc_defaults`, snapshot, Figma). Không có bằng chứng → `TBC: <câu hỏi> (Q-Mxx-nn)` + thêm câu hỏi Dev. Bịa một chi tiết là cả TC sai, QA sẽ báo fail oan hoặc bỏ sót bug.
3. **Mỗi màn / chức năng đủ 5 lớp, đúng thứ tự:** **UI/UX → Flow (Navigation) → Function → Integration → Edge case.** Lớp nào thật sự không áp dụng thì khai `layers_na` kèm lý do, không bỏ trống im lặng. Validator chặn build nếu thiếu lớp hoặc sai thứ tự. Định nghĩa từng lớp: `references/writing-rules.md` §2.
4. **Rủi ro trước, TC sau; độ phủ phải đo được.** Mỗi epic khai `risks[]` (khả năng × ảnh hưởng) và `models[]` (coverage item theo kỹ thuật) trước khi viết TC. Priority suy từ rủi ro. Số lượng TC không phải mục tiêu. **Mọi mục của danh sách mobile** phải có TC, charter hoặc lý do bỏ qua (`assets/mobile-checklist.json`).
5. **Mỗi TC có `evidence`.** Khi bị hỏi "sao expected lại thế này", có thể chỉ ra nguồn. Đây cũng là thứ giúp diff khi có build mới.
6. **Viết nội dung, không dựng file.** Bạn viết JSON spec; `scripts/build_workbook.py` dựng xlsx theo layout của file mẫu (dashboard, công thức, dropdown, dòng màn/lớp, cột ẩn, style). Không sửa xlsx bằng tay hay openpyxl tự viết, vì cấu trúc sẽ trôi giữa các lần chạy.
7. **Văn phong:** nội dung TC viết tiếng Việt (giữ nguyên văn text UI, tên Activity, event, key RC); sheet E2E viết tiếng Anh. Chi tiết trong `references/writing-rules.md`.
8. **An toàn:**
   - Chỉ cài APK lên emulator hoặc thiết bị người dùng chỉ định.
   - Hỏi trước khi tải công cụ ngoài (jadx, apktool).
   - Không mua thật, không đăng nhập tài khoản thật thay người dùng.

## Quy trình

Thư mục làm việc: `<cwd>/qa-<package>-<versionCode>/` (gọi là `<work>`). Mọi file trung gian để ở đây để lần sau chạy lại hoặc diff được.

### Bước 0 — Hỏi 5 câu (bắt buộc, mỗi lần chạy)

Trước khi làm bất cứ việc gì khác, gửi **một tin nhắn duy nhất** hỏi đủ 5 câu dưới đây, rồi **dừng chờ** người dùng trả lời. Câu nào người dùng đã nói trong prompt thì vẫn liệt kê, điền sẵn câu trả lời và nhờ xác nhận, để chỉ mất một lượt hỏi.

1. **Dự án gì?** Tên dự án (ví dụ FlyNote). Dùng để đặt tên file và tìm lần chạy trước (`qa-<package>-*/`, file `<Project>_TestCase_v*.xlsx`).
2. **File APK mới nhất là file nào?** Gợi ý sẵn 3 file `.apk/.xapk/.apks` mới nhất trong thư mục Downloads và thư mục hiện tại (sắp theo thời gian sửa), kèm ngày sửa, để người dùng chọn.
3. **Lần này cập nhật gì?**
   - **Toàn bộ app**, hoặc
   - **Một vài epic cụ thể**: người dùng liệt kê tên epic/màn/chức năng. Nếu có lần chạy trước, liệt kê sẵn danh sách epic cũ (`Mxx – tên`) để chọn. Có thể kèm mô tả ngắn "đổi gì" (ví dụ "paywall mới", "thêm màn Folder").
4. **Link Figma** (nếu có).
5. **File Remote Config hiện tại** (nếu có): file JSON export từ Firebase.

Có thể dùng công cụ hỏi lựa chọn cho câu 3 (Toàn bộ / Một vài epic) nếu tiện, nhưng câu 1, 2, 4, 5 là câu trả lời tự do.

Sau khi có câu trả lời:
- Thiếu APK thì dừng và hỏi lại. Thiếu RC hoặc Figma thì vẫn chạy, nhưng nói rõ phần nào sẽ bị hạn chế.
- Ghi phạm vi vào `build_info.scope` (`"Toàn bộ app"` hoặc `"Epic: Onboarding, Paywall — <mô tả đổi gì>"`).
- Môi trường mặc định: `Android 16`, `Android 14/15`, `Android 9/11/12/13`. Chỉ đổi khi người dùng yêu cầu. Tên tester (nếu biết) đưa vào `tester` và `testers` (dropdown cột Tester).
- Có emulator/thiết bị không? (`emulator -list-avds`, `adb devices`). Có thì dùng ở Bước 3.
- **Phạm vi = một vài epic:**
  - Có lần chạy trước của dự án → làm theo mục "Cập nhật một vài epic" bên dưới.
  - Chưa có lần chạy trước → vẫn lập đủ danh sách epic trong Coverage Matrix; các epic ngoài phạm vi đánh `"planned_only": true` (hiện "chưa sinh", không có sheet). Quyền hệ điều hành / Gián đoạn chỉ sinh khi nằm trong phạm vi.

### Bước 1 — Trích xuất APK

```bash
python <skill>/scripts/extract_apk.py <app.apk> <work>/apk
```
- Đọc hết `<work>/apk/apk_facts.md`. Bản này đã được rút gọn, chi tiết đầy đủ nằm ở `apk_facts.json`.
- Khi viết từng epic, mở `layouts.md` ở các layout của epic để lấy locator `id/…` và text thật (default | vi).
- Tra text bằng `python <skill>/scripts/find_strings.py <work>/apk <regex>`.
- Cách đọc chi tiết: `references/apk-analysis.md`.

### Bước 2 — Remote Config

```bash
python <skill>/scripts/parse_remote_config.py <rc.json> <work>/rc --apk-facts <work>/apk/apk_facts.json
```
Đọc `rc_matrix.md`. Cách biến key thành test case: `references/remote-config.md`. Không có file RC thì dùng `rc_defaults` trong APK làm danh sách key, và ghi trong Build Info rằng chưa có giá trị server.

### Bước 3 — Chạy thật (nếu có thiết bị)

```bash
adb install -r <app.apk>
python <skill>/scripts/device_snapshot.py <work> <label>
```
- Đi qua first run → các màn chính → các trạng thái (rỗng, có dữ liệu, offline, premium/free nếu được).
- Mỗi trạng thái chụp một snapshot. `snapshots/index.md` là bảng tra màn → activity → text → resource-id (làm locator).
- Kiểm `adb logcat` tìm crash.
- Không có thiết bị: bỏ bước này, ghi `device_explored = "Không chạy thật"`. Expected chỉ dựa trên static nên dè dặt hơn, nhiều chỗ cần TBC.

### Bước 4 — Figma

Đọc `references/figma-crosscheck.md` và lập `figma/mapping.md` theo từng màn, trạng thái, biến thể và URL frame đã kiểm tra. Ghi `build_info.figma_checked` theo đúng một trong ba trường hợp:
- **Đọc được:** `"Có — x/y màn"`.
- **Figma MCP chưa xác thực:** báo người dùng kết nối Figma trong công cụ đang dùng. Ghi `"Không — chưa authorize Figma"`.
- **Không có link:** ghi `"Không — chưa có link Figma"`.

Hai trường hợp sau vẫn chạy tiếp, khai `figma_missing` cho UI/UX. Không đánh Verified khi thiếu đối chiếu.

### Bước 5 — Lập kế hoạch

Đọc `references/istqb-criteria.md` trước.
1. Chia epic (module) từ APK (`references/coverage-and-techniques.md` §1). Luôn thêm ba epic chéo: **Quyền hệ điều hành**, **Gián đoạn**, **Cài đặt & Nâng cấp** (nếu nằm trong phạm vi).
2. Trong mỗi epic, liệt kê **màn / chức năng** (`screens[]`) theo hành trình người dùng. Mỗi màn sẽ có đủ 5 lớp.
3. Chọn dimensions: D1–D13 từ `assets/dimensions.json` → `standard`, cộng thêm D14+ cho chiều riêng của app khi có tín hiệu APK (`optional`).
4. Tick Coverage Matrix cho từng epic kèm `rationale` có bằng chứng.
5. **Phân tích rủi ro** từng epic → `risks[]`. Hỏi/tra bug cũ của dự án để cho điểm khả năng xảy ra.
6. **Chọn kỹ thuật** cho từng chức năng → `models[]`, sinh item bằng `scripts/istqb_checks.py gen`. Ô nào không trả lời được thành câu hỏi Dev ngay lúc này.
7. Gán mỗi key RC, mỗi điểm chạm paywall và mỗi tiền tố event cho epic tương ứng.
8. **Danh sách mobile:** đọc `references/mobile-testing.md`, giao từng mục cho epic chịu hậu quả, phần còn lại khai `charter`/`na`/`accept` trong `mobile`. Chọn máy test vào `device_portfolio`.
9. Ghi `<work>/spec/workbook.json` (`"schema_version": 3`, meta, dimensions, modules không có testcases, `env_requirements`, `data_sets`, `charters`, `mobile`, `device_portfolio`). Mẫu: `assets/example-spec/`.
10. Cho người dùng xem danh sách epic → màn + Coverage Matrix + các rủi ro Nghiêm trọng/Cao + mục mobile định khai `na`/`accept` + máy test và căn cứ chọn + những gì còn thiếu (Figma? RC? thiết bị? số liệu người dùng?) và xin xác nhận **một lần**. Nếu người dùng đã nói "chạy tự động" / "không cần hỏi" thì bỏ qua lần xác nhận này (5 câu ở Bước 0 vẫn phải hỏi), ghi giả định vào báo cáo cuối.

### Bước 6 — Sinh test case theo epic

- Mỗi epic một file `<work>/spec/modules/Mxx.json` theo schema trong `references/output-format.md` §3, viết theo `references/writing-rules.md`.
- **Viết TC để phủ item của model và rủi ro**, rồi điền ID TC vào `tc` của item. Luồng đúng trước, giá trị/thao tác không hợp lệ sau (mỗi cái một TC).
- Viết **theo từng màn, lần lượt 5 lớp**: UI/UX → Flow → Function → Integration → Edge case. Danh sách việc cần phủ ở mỗi lớp: `references/coverage-and-techniques.md` §4.
- Câu hỏi Dev và điểm chạm IAP **của epic** ghi luôn vào file epic (`"questions"`, `"iap_touchpoints"`). Loader tự gộp vào workbook.
- **Song song:** app > 6 epic thì giao mỗi epic (hoặc nhóm 2–3 epic nhỏ) cho một subagent. Brief cho subagent gồm:
  - Đường dẫn skill, các file `references/writing-rules.md`, `references/output-format.md` §3, `references/coverage-and-techniques.md` §4–6, `references/istqb-criteria.md`
  - `apk_facts.md`, `layouts.md` (chỉ các layout của epic), `rc_matrix.md`, `snapshots/index.md`, `figma/mapping.md` và quy tắc `figma_url` hoặc `figma_missing` cho từng TC UI/UX
  - Phạm vi epic: danh sách màn, Activity, key RC, tiền tố event, coverage đã tick
  - Mã epic và dải Q-ID (`Q-Mxx-01…`)
  - `risks[]` và `models[]` của epic đã chốt ở Bước 5
  - Các mục mobile giao cho epic (gắn `"mobile"` trên TC) và `references/mobile-testing.md` §1, §3–4
  - Nguyên tắc 1–5 ở trên, nhấn mạnh quy tắc 5 lớp và oracle
  - Subagent chỉ ghi file epic của nó.
- Sau đó viết `e2e` (luồng dùng nhiều nhất + rủi ro Nghiêm trọng/Cao, thường 4–8 case mỗi epic, tiếng Anh, `ref` tới TC gốc) vào `workbook.json`.

### Bước 7 — Validate + tự soát

```bash
python <skill>/scripts/validate_spec.py <work>/spec --apk <work>/apk           # sửa tới khi 0 ERROR
python <skill>/scripts/validate_spec.py <work>/spec --apk <work>/apk --fix-ids # sắp TC theo màn → lớp, đánh lại ID (CHỈ khi bộ TC chưa giao)
python <skill>/scripts/validate_spec.py <work>/spec --apk <work>/apk --fix-ids --keep-ids # bộ đã giao/đã chạy: giữ ID cũ, chỉ cấp số mới
```
- ERROR hay gặp: UI/UX thiếu đích và lý do, link thiếu `node-id`, màn thiếu lớp (viết TC hoặc khai `layers_na` có lý do), sai thứ tự lớp / màn bị tách đoạn (chạy `--fix-ids`).
- ERROR của schema 3: mục mobile chưa trả lời, thiếu `device_portfolio`.
- ERROR từ schema 2: rủi ro cao chưa có TC, coverage item thiếu, TC thiếu `risks`/`oracle`, TC quan trọng chỉ có oracle APK, TC đổi môi trường thiếu `postcondition`. Sửa nội dung thật, không khai `na`/`accept`/oracle cho qua.
- Đọc mọi WARNING. Các cảnh báo sau phải sửa, hoặc có lý do rõ ràng nếu giữ:
  - "coverage ✓ không có TC"
  - "expected mơ hồ"
  - "thiếu evidence"
  - "text trích dẫn không có trong strings.tsv" (dấu hiệu bịa)
  - "> 40% TC còn TBC"
- Tự soát theo `references/review-checklist.md`, tốt nhất bằng một subagent mới. Tối đa 3 vòng.
- **Sửa theo kết quả soát:**
  - Sửa thẳng trong `modules/Mxx.json`.
  - TC mới chỉ cần đúng `screen` + `layer`; `--fix-ids` tự đưa về đúng chỗ (màn → lớp), đánh lại ID liên tục và cập nhật mọi tham chiếu (e2e, IAP, câu hỏi). Bộ đã giao thì thêm `--keep-ids`.

### Bước 8 — Build và báo cáo

Trên máy mà `import openpyxl` bị sập (Python 3.15 beta), chạy `scripts/py <script.py> …` thay cho `python`: nó tự chọn Python dùng được.
```bash
python <skill>/scripts/build_workbook.py <work>/spec <work>/<Project>_TestCase_v<versionName>.xlsx --apk <work>/apk
```
Báo cáo ngắn cho người dùng bằng tiếng Việt:
- Đường dẫn file xlsx
- Số TC UI/UX có hyperlink trực tiếp / tổng UI/UX và các màn còn thiếu frame kèm lý do
- Phạm vi (toàn bộ / epic nào), số epic, số màn, số TC, phân bổ theo 5 lớp
- Số TC TBC, số câu hỏi Dev, số TC `Lệch Figma`, số TC `Nghi lỗi` (kèm 3–5 cái đáng chú ý nhất)
- Rủi ro theo mức, độ phủ kỹ thuật (item đã phủ/tổng), số TC chỉ có oracle APK, các item `accept` không test
- Danh sách mobile: số mục có TC / charter / chấp nhận không test / không áp dụng, loại máy còn thiếu
- Các lớp khai N/A và lý do (nếu có)
- Những gì **chưa làm được** và vì sao (không có Figma / RC / thiết bị, epic nào bị hạn chế)
- Bước tiếp theo: gửi sheet "Câu hỏi Dev (TBC)" cho Dev; trả lời xong thì chạy lại Bước 6–8 cho các epic liên quan

## Cập nhật (build mới / một vài epic)

Dùng khi Bước 0 tìm thấy lần chạy trước của dự án.

1. Chạy lại Bước 1–2 vào thư mục mới `qa-<package>-<versionCode mới>/`.
2. So `apk_facts.json` và `rc_matrix.json` với bản cũ: Activity, string, event, key RC, quyền thêm/bớt/đổi.
3. Khai `impact[]` = phạm vi hồi quy (`references/istqb-criteria.md` §6): thay đổi → epic trực tiếp → epic liên quan → TC chạy lại.
4. Copy spec cũ sang, sửa `build_info` theo APK mới (validator báo ERROR nếu version lệch APK).
   - Spec cũ chưa có trường Figma: bổ sung liên kết hoặc lý do theo `references/figma-crosscheck.md` trên bản sao. Giữ nguyên ID, title và kết quả cũ.
   - Spec schema 2: chạy `scripts/mobile_checks.py suggest <work>/spec` tìm TC cũ có thể đã phủ, đọc rồi mới gắn; viết TC cho phần thiếu, trả lời hết rồi nâng `schema_version` lên 3.
   - **Toàn bộ app:** sửa mọi epic bị ảnh hưởng theo kết quả so sánh.
   - **Một vài epic:** chỉ viết lại các epic người dùng chọn (và epic mới nếu có); epic khác giữ nguyên spec cũ.
   - TC không đổi thì giữ nguyên `id` và nội dung. Thêm TC thì để trống `id` rồi chạy `--fix-ids --keep-ids`. Xoá TC thì ghi ID vào `retired_ids` của epic để không cấp lại số đó.
5. Build với `--carry-results <file cũ>.xlsx` để giữ kết quả của các TC không đổi (khớp Ref ID + Descriptions + Steps + Expected). Kết quả giữ lại là của **build cũ**: TC nằm trong `impact[].tests` phải chạy lại, nói rõ điều này khi báo cáo.

## Tham chiếu

| File | Đọc khi |
|---|---|
| `references/istqb-criteria.md` | Trước khi lập kế hoạch: 9 tiêu chí TC, oracle, rủi ro, model độ phủ, postcondition, hồi quy, charter |
| `references/mobile-testing.md` | Khi lập kế hoạch và viết TC: danh sách mobile bắt buộc, chọn máy test, lệnh adb tạo điều kiện, tour |
| `references/output-format.md` | Trước khi viết spec: layout theo file mẫu, schema JSON, lệnh build |
| `references/writing-rules.md` | Khi viết từng TC: 5 lớp, văn phong, TBC/Q-ID, priority, confidence, evidence |
| `references/coverage-and-techniques.md` | Khi chia epic/màn, tick coverage, chọn case cho từng lớp; ba epic chéo Quyền / Gián đoạn / Cài đặt & Nâng cấp |
| `references/apk-analysis.md` | Khi đọc apk_facts, grep, decompile, chạy thiết bị |
| `references/remote-config.md` | Khi biến key RC thành TC; điểm chạm IAP / ads |
| `references/figma-crosscheck.md` | Khi đối chiếu Figma, ghi lệch |
| `references/mobile-os-permissions.md` | Khi epic dính quyền nguy hiểm hoặc API đổi theo version |
| `references/review-checklist.md` | Khi tự soát trước khi build |
| `assets/Mau_viet_TCs.xlsx` | File mẫu gốc của team (layout chuẩn) |
| `assets/dimensions.json` | D1–D13 chuẩn + chiều riêng tuỳ chọn và tín hiệu kích hoạt |
| `assets/mobile-checklist.json` | Danh sách mobile, tín hiệu APK, từ khoá nhận diện |
| `assets/example-spec/` | Ví dụ spec hoàn chỉnh (schema 3: danh sách mobile, máy test, rủi ro, 3 model, oracle, postcondition; 2 màn × 5 lớp) |

Yêu cầu môi trường: Python 3.9+ với `openpyxl`; Android SDK build-tools (`aapt2`); `adb` + emulator nếu chạy thật.
