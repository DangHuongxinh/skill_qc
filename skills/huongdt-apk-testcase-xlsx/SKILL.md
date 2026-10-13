---
name: huongdt-apk-testcase-xlsx
description: Sinh bộ test case Excel (.xlsx) chuẩn Fly Note cho app Android, lấy file APK do dev build làm nguồn chuẩn, Remote Config để mở rộng nhánh, và Figma để đối chiếu. Không cần PO/PRD. Output gồm Build Info, Coverage Matrix (Module × D1–D13 + chiều riêng của app), một sheet cho mỗi module (dashboard Android 16 / 14-15 / 9-13 + cột ẩn cho automation), E2E Regression, Điểm chạm IAP, Câu hỏi Dev (TBC), Gap Figma-APK. Dùng skill này khi người dùng đưa file .apk/.xapk (kèm hoặc không kèm link Figma, file remote config) và muốn "gen testcase", "sinh bộ test case từ APK", "viết testcase cho build mới", "tạo file testcase giống Fly Note", "regression suite cho bản dev vừa build", "testcase cho AI agent chạy automation", kể cả khi họ không nói rõ chữ "xlsx". Không dùng khi nguồn là Epic/User Story/PRD (dùng braly-qa-testcase-generator) hoặc chỉ cần review một bộ test case có sẵn (dùng braly-qa-testcase-reviewer).
---

# APK → Test case xlsx (chuẩn Fly Note)

Skill biến 3 input thành một workbook test case giống cấu trúc `Fly_Note_TestCase_HuongDT.xlsx`:

| Input | Vai trò | Bắt buộc |
|---|---|---|
| **APK** (`.apk` / `.xapk` / `.apks`) | **Nguồn chuẩn**: hành vi, màn, text, event, RC default, quyền | ✓ |
| **Remote Config** (file JSON export từ Firebase) | Ma trận tham số: mỗi key/variant là một nhánh test | Rất nên có |
| **Link Figma** | Lớp đối chiếu UI: lệch thì ghi Gap, không đổi expected | Nên có |

Không có PO hay business rule. Vì vậy hành vi lấy từ APK, còn chỗ nào APK không trả lời được thì thành **câu hỏi cho Dev**.

## Nguyên tắc

1. **APK là nguồn chuẩn.** Expected mô tả điều app thật sự làm (static + chạy thật), vì đây là bộ regression cho bản đang build. Figma lệch thì ghi vào Gap và đánh `Lệch Figma`; không sửa expected theo Figma.
   - Ngoại lệ: crash, ANR, text placeholder chưa thay, nút chết. Những thứ này không bao giờ là chủ đích, nên expected ghi hành vi đúng và đánh `Nghi lỗi`.
2. **Không bịa.** Text, giới hạn, tên event, thời gian, điều kiện hiện paywall chỉ được viết khi có bằng chứng (`strings.tsv`, `dex_strings.txt`, `rc_defaults`, snapshot, Figma). Không có bằng chứng → `TBC: <câu hỏi> (Q-Mxx-nn)` + thêm câu hỏi Dev. Bịa một chi tiết là cả TC sai, QA sẽ báo fail oan hoặc bỏ sót bug.
3. **Mỗi TC có `evidence`.** Khi bị hỏi "sao expected lại thế này", có thể chỉ ra nguồn. Đây cũng là thứ giúp diff khi có build mới.
4. **Viết nội dung, không dựng file.** Bạn viết JSON spec; `scripts/build_workbook.py` dựng xlsx (dashboard, công thức, dropdown, cột ẩn, style). Không sửa xlsx bằng tay hay openpyxl tự viết, vì cấu trúc sẽ trôi giữa các lần chạy.
5. **Đúng văn phong Fly Note.** Tag `[FLOW] [GUI] [FUNCTION] [EDGE] [NEGATIVE] [PERMISSION] [INTEGRATION]`, bước `1) 2)`, `BẮT BUỘC:` cho bất biến, tiếng Việt ở sheet module, tiếng Anh ở E2E. Chi tiết trong `references/writing-rules.md`.
6. **An toàn:**
   - Chỉ cài APK lên emulator hoặc thiết bị người dùng chỉ định.
   - Hỏi trước khi tải công cụ ngoài (jadx, apktool).
   - Không mua thật, không đăng nhập tài khoản thật thay người dùng.

## Quy trình

Thư mục làm việc: `<cwd>/qa-<package>-<versionCode>/` (gọi là `<work>`). Mọi file trung gian để ở đây để lần sau chạy lại hoặc diff được.

### Bước 0 — Nhận input

- Xác định đường dẫn APK, file RC, link Figma, tên dự án, tên tester.
- Thiếu APK thì dừng và hỏi. Thiếu RC hoặc Figma thì vẫn chạy, nhưng nói rõ phần nào sẽ bị hạn chế.
- Môi trường mặc định: `Android 16`, `Android 14/15`, `Android 9/11/12/13`. Chỉ đổi khi người dùng yêu cầu.
- Có emulator/thiết bị không? (`emulator -list-avds`, `adb devices`). Có thì dùng ở Bước 3.
- **Phạm vi:** mặc định sinh cả app. Nếu người dùng chỉ cần vài module:
  - Vẫn lập đủ danh sách module trong Coverage Matrix.
  - Các module chưa sinh đánh `"planned_only": true`. Chúng hiện trong Coverage Matrix với chữ "chưa sinh" và không có sheet.
  - Quyền hệ điều hành / Gián đoạn chỉ sinh khi nằm trong phạm vi.

### Bước 1 — Trích xuất APK

```bash
python <skill>/scripts/extract_apk.py <app.apk> <work>/apk
```
- Đọc hết `<work>/apk/apk_facts.md`. Bản này đã được rút gọn, chi tiết đầy đủ nằm ở `apk_facts.json`.
- Khi viết từng module, mở `layouts.md` ở các layout của module để lấy locator `id/…` và text thật (default | vi).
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

Đọc và đối chiếu theo `references/figma-crosscheck.md`. Ghi `build_info.figma_checked` theo đúng một trong ba trường hợp:
- **Đọc được:** `"Có — x/y màn"`.
- **Figma MCP chưa xác thực:** báo người dùng bật Figma connector trong cài đặt connector của claude.ai. Ghi `"Không — chưa authorize Figma"`.
- **Không có link:** ghi `"Không — chưa có link Figma"`.

Hai trường hợp sau vẫn chạy tiếp, mọi TC lấy `confidence = "Chỉ APK"`, sheet Gap để trống.

### Bước 5 — Lập kế hoạch

1. Chia module từ APK (`references/coverage-and-techniques.md` §1). Luôn thêm hai module chéo: **Quyền hệ điều hành** và **Gián đoạn**.
2. Chọn dimensions: D1–D13 từ `assets/dimensions.json` → `standard`, cộng thêm D14+ cho chiều riêng của app khi có tín hiệu APK (`optional`).
3. Tick Coverage Matrix cho từng module kèm `rationale` có bằng chứng.
4. Gán mỗi key RC, mỗi điểm chạm paywall và mỗi tiền tố event cho module tương ứng.
5. Ghi `<work>/spec/workbook.json` (meta, dimensions, modules không có testcases). Mẫu: `assets/example-spec/`.
6. Cho người dùng xem danh sách module + Coverage Matrix + những gì còn thiếu (Figma? RC? thiết bị?) và xin xác nhận **một lần**. Nếu người dùng đã nói "chạy tự động" / "không cần hỏi" thì đi tiếp luôn, ghi giả định vào báo cáo cuối.

### Bước 6 — Sinh test case theo module

- Mỗi module một file `<work>/spec/modules/Mxx.json` theo schema trong `references/output-format.md`, viết theo `references/writing-rules.md`.
- Câu hỏi Dev, gap và điểm chạm IAP **của module** ghi luôn vào file module (`"questions"`, `"gaps"`, `"iap_touchpoints"`). Loader tự gộp vào workbook.
- **Song song:** app > 6 module thì giao mỗi module (hoặc nhóm 2–3 module nhỏ) cho một subagent. Brief cho subagent gồm:
  - Đường dẫn skill, các file `references/writing-rules.md`, `references/output-format.md` §3, `references/coverage-and-techniques.md` §4–6
  - `apk_facts.md`, `layouts.md` (chỉ các layout của module), `rc_matrix.md`, `snapshots/index.md`
  - Phạm vi module: Activity, key RC, tiền tố event, coverage đã tick
  - Mã module và dải Q-ID (`Q-Mxx-01…`)
  - Nguyên tắc 1–3 ở trên
  - Subagent chỉ ghi file module của nó.
- Sau đó viết `e2e` (4–8 case mỗi module, tiếng Anh, `ref` tới TC gốc) vào `workbook.json`.

### Bước 7 — Validate + tự soát

```bash
python <skill>/scripts/validate_spec.py <work>/spec --apk <work>/apk           # sửa tới khi 0 ERROR
python <skill>/scripts/validate_spec.py <work>/spec --apk <work>/apk --fix-ids # sau khi chèn/xoá TC
```
- Đọc mọi WARNING. Các cảnh báo sau phải sửa, hoặc có lý do rõ ràng nếu giữ:
  - "coverage ✓ không có TC"
  - "expected mơ hồ"
  - "thiếu evidence"
  - "text trích dẫn không có trong strings.tsv" (dấu hiệu bịa)
  - "> 40% TC còn TBC"
- Tự soát theo `references/review-checklist.md`, tốt nhất bằng một subagent mới. Tối đa 3 vòng.
- **Sửa theo kết quả soát:**
  - Sửa thẳng trong `modules/Mxx.json`.
  - TC mới **chèn đúng chỗ** cạnh nhóm liên quan, không dồn xuống cuối.
  - Chạy `--fix-ids`. Lệnh này đánh lại ID liên tục và tự cập nhật mọi tham chiếu (e2e, IAP, gap, "xem Mxx-nnn").

### Bước 8 — Build và báo cáo

```bash
python <skill>/scripts/build_workbook.py <work>/spec <work>/<Project>_TestCase_v<versionName>.xlsx --apk <work>/apk
```
Báo cáo ngắn cho người dùng bằng tiếng Việt:
- Đường dẫn file xlsx
- Số module, số TC, phân bổ tag
- Số TC TBC, số câu hỏi Dev, số gap Figma-APK, số TC `Nghi lỗi` (kèm 3–5 cái đáng chú ý nhất)
- Những gì **chưa làm được** và vì sao (không có Figma / RC / thiết bị, module nào bị hạn chế)
- Bước tiếp theo: gửi sheet "Câu hỏi Dev (TBC)" cho Dev; trả lời xong thì chạy lại Bước 6–8 cho các module liên quan

## Build mới của cùng app (cập nhật)

1. Chạy lại Bước 1–2 vào thư mục mới `qa-<package>-<versionCode mới>/`.
2. So `apk_facts.json` và `rc_matrix.json` với bản cũ: Activity, string, event, key RC, quyền thêm/bớt/đổi.
3. Copy spec cũ sang và chỉ sửa module bị ảnh hưởng. TC không đổi thì giữ nguyên ID và nội dung.
4. Build với `--carry-results <file cũ>.xlsx` để giữ kết quả test của các TC không đổi (khớp TC ID + Descriptions).

## Tham chiếu

| File | Đọc khi |
|---|---|
| `references/output-format.md` | Trước khi viết spec: cấu trúc workbook, schema JSON, lệnh build |
| `references/writing-rules.md` | Khi viết từng TC: văn phong, tag, TBC/Q-ID, priority, confidence, evidence |
| `references/coverage-and-techniques.md` | Khi chia module, tick coverage, chọn case; hai sheet chéo Quyền / Gián đoạn |
| `references/apk-analysis.md` | Khi đọc apk_facts, grep, decompile, chạy thiết bị |
| `references/remote-config.md` | Khi biến key RC thành TC; điểm chạm IAP / ads |
| `references/figma-crosscheck.md` | Khi đối chiếu Figma, ghi Gap |
| `references/mobile-os-permissions.md` | Khi module dính quyền nguy hiểm hoặc API đổi theo version |
| `references/review-checklist.md` | Khi tự soát trước khi build |
| `assets/dimensions.json` | D1–D13 chuẩn + chiều riêng tuỳ chọn và tín hiệu kích hoạt |
| `assets/example-spec/` | Ví dụ spec hoàn chỉnh (workbook.json + modules/M01.json) |

Yêu cầu môi trường: Python 3.9+ với `openpyxl`; Android SDK build-tools (`aapt2`); `adb` + emulator nếu chạy thật.
