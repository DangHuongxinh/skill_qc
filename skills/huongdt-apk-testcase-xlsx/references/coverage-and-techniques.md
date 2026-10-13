# Coverage & kỹ thuật thiết kế test

## Mục lục
1. Chia module từ APK
2. Coverage Matrix: tick D1–D13 bằng bằng chứng APK
3. Chiều riêng của app (D14+)
4. Độ phủ tối thiểu cho mỗi module
5. Hai sheet chéo: Quyền hệ điều hành · Gián đoạn
6. Kỹ thuật thiết kế test
7. Quy mô tham chiếu

---

## 1. Chia module từ APK

- Nguồn chính là package của Activity/Fragment trong `apk_facts.md`. Ví dụ `screens/onboarding/*` → Onboarding, `screens/lock/*` → Lock note, `widget/*` → Widget.
- Gộp các Activity cùng một tính năng người dùng nhìn thấy, ví dụ `TrashActivity` + `TextNotePreviewActivity` + `CheckListPreviewActivity` → Trash.
- Các màn **SDK** (Ads, Billing proxy, SignInHub) không thành module riêng. Chúng được test qua module chứa điểm chạm (paywall, ads, sync).
- Mã `M01…` theo hành trình người dùng. Đặt `name` là tên tính năng; `sheet` là tên tab ngắn gọn, ví dụ `Home — danh sách note`.
- Một module quá lớn (> ~100 TC) thì tách theo màn con (Editor rich text / Editor toolbar). Module quá nhỏ (< ~10 TC) thì gộp vào module gần nhất.
- Nếu APK bị obfuscate nặng (`obfuscation_ratio > 0.5`), chia module theo **màn thật trên device** và theo Figma, không theo tên class.

## 2. Coverage Matrix

Mỗi ô là ✓ (bắt buộc), ✓* (có điều kiện: chỉ khi app hỗ trợ) hoặc trống (không áp dụng / rủi ro thấp). **Mỗi ✓ phải có bằng chứng** và phải được ít nhất một TC phủ (gắn qua `dims`). Validator sẽ cảnh báo ✓ nào không có TC.

| Chiều | Tick khi APK cho thấy… |
|---|---|
| D1 Happy path | Luôn ✓ cho mọi module có chức năng |
| D2 CRUD/Data | Có Room/Realm/SharedPreferences ghi dữ liệu người dùng; module tạo/sửa/xóa nội dung hoặc lưu trạng thái (đã onboard, setting) |
| D3 Negative/Edge | Luôn ✓ khi có input, list, hoặc thao tác lặp |
| D4 Navigation | Luôn ✓ khi có > 1 màn hoặc mở từ notification/widget/shortcut |
| D5 Offline/Network | Quyền `INTERNET` **và** module gọi mạng: RC, Drive, FAQ online, paywall load giá, ads. Module chỉ đọc local thì để trống |
| D6 Storage/Permissions | `FileProvider`, SAF (`CREATE_DOCUMENT`), quyền media/storage/camera/mic dùng trong module |
| D7 Sync | Google Drive API / Sign-In / Firestore… và module có dữ liệu được đồng bộ |
| D8 Security/Lock | Activity lock/PIN/biometric; module hiển thị nội dung có thể bị khoá |
| D9 Export/Share | `ACTION_SEND`, `PdfDocument`, iText; module có nút chia sẻ/xuất |
| D10 Widget/Shortcut | Receiver có `APPWIDGET_UPDATE`, `INSTALL_SHORTCUT`, `ShortcutManager`, QS tile service |
| D11 Localization/Input | Có nhiều locale string (≥ 2) hoặc có ô nhập text (IME tiếng Việt, emoji) |
| D12 Accessibility | ✓ cho các màn chính (font scale, TalkBack đọc label của nút icon) |
| D13 Performance/Stability | ✓ cho cold start, list dài, editor, export lớn, sync |

Mỗi module viết `rationale` ngắn: chiều nào tick, vì sao, kèm bằng chứng; chiều nào để trống, vì sao. Văn phong giống phần "Vì sao tick như vậy" của file Fly Note.

## 3. Chiều riêng của app (D14+)

Người dùng đã đồng ý thêm chiều riêng của app. Lấy từ `assets/dimensions.json` → `optional`, và **chỉ thêm khi `apk_facts` có tín hiệu** (`signals`). Đánh số tiếp D14, D15… theo thứ tự xuất hiện. Các chiều hay gặp:
- **IAP/Paywall:** có Billing → lập luôn sheet `Điểm chạm IAP`
- **Ads**
- **Remote Config/Variant:** có RC → mỗi key RC phải thuộc ít nhất một module
- **Tracking/Analytics:** có event trong `dex_strings`
- **Notification/Reminder**
- **Rate/Update in-app**
- **Media/Voice**

Chiều mới không có trong danh sách (ví dụ AI/LLM, Bluetooth) vẫn thêm được. Ghi rõ `name` + `detail`, và nêu tín hiệu APK trong `rationale`.

## 4. Độ phủ tối thiểu cho mỗi module

Rà theo danh sách dưới; mục nào không áp dụng thì bỏ, đừng tạo TC gượng.

1. **GUI:** mỗi màn/dialog có một TC `Verify objects …`, liệt kê object từ snapshot hoặc Figma. Thêm TC cho từng **trạng thái** đã thấy: rỗng, loading, lỗi, có dữ liệu, premium/free.
2. **FLOW:** cách vào module (mọi lối vào: Home, menu, widget, notification, shortcut, deeplink) và cách ra (Back, Close, hoàn tất).
3. **FUNCTION:** mỗi nút/menu bấm được trên snapshot (`resource-id` clickable) và mỗi mục menu tuỳ chọn có ít nhất một TC.
4. **EDGE/NEGATIVE:**
   - Input: rỗng / 1 ký tự / rất dài (200, 5000, 10.000) / emoji / tiếng Việt có dấu / ký tự đặc biệt / dán nội dung lớn
   - List: 0 / 1 / nhiều (50–300 item)
   - Thao tác: spam tap, double tap, Back khi đang xử lý
5. **Chuyển trạng thái:** nền ↔ tiền cảnh, kill app rồi mở lại (dữ liệu nháp còn không?), xoay màn (Activity khoá `orientation=1` → kiểm vẫn dọc, không reset), đổi theme / ngôn ngữ trong app.
6. **Remote Config:** mọi key RC thuộc module → các nhánh theo `remote-config.md`.
7. **Tracking:** event của màn (lọc theo tiền tố, ví dụ `NoteScr_*`). Mỗi event chính có một dòng expected `Sự kiện … được bắn` gắn vào TC đúng thao tác. Không cần một TC riêng cho mỗi event.
8. **Premium vs free:** tính năng có khoá premium → TC cho cả hai trạng thái + điểm chạm paywall.

## 5. Hai sheet chéo

**Quyền hệ điều hành** (module riêng): lấy danh sách từ `permissions.runtime` + `permissions.special` trong `apk_facts.json`.
- `permissions.referenced_not_declared`: quyền code có gọi nhưng manifest không khai báo. Grep để xem tính năng nào dùng. Nếu là tính năng của app (không phải code thư viện), viết TC kiểm tính năng đó khi quyền **luôn bị từ chối**, kèm câu hỏi Dev.
- Hành vi OS theo version (edge-to-edge, predictive back, foreground service) cũng đặt ở sheet này (`mobile-os-permissions.md`).

Mỗi quyền runtime/đặc biệt có các TC sau:
- Cấp quyền
- Từ chối lần 1
- Từ chối lần 2 / "không hỏi lại" → app hướng dẫn vào Settings (nếu dex có `APPLICATION_DETAILS_SETTINGS`)
- Thu hồi trong Settings khi app đang chạy → quay lại app không văng
- Điểm gãy theo version (`mobile-os-permissions.md`)

Quyền `normal` (INTERNET, VIBRATE…) **không** cần TC.

**Gián đoạn** (module riêng, toàn `[EDGE]`): mỗi luồng quan trọng (editor đang gõ, đang lưu/xuất, đang sync, đang mua, đang onboarding) × các gián đoạn liên quan. Mỗi TC kiểm: không văng, không mất dữ liệu, quay lại đúng màn/trạng thái. Các gián đoạn:
- Cuộc gọi đến · notification heads-up · bấm Home · mở Recent apps rồi quay lại
- Khoá/mở màn hình · xoay máy
- Bật "Don't keep activities" / kill tiến trình nền (`adb shell am kill <package>` sau khi bấm Home)
- Mất mạng giữa chừng · bộ nhớ gần đầy · pin yếu / tiết kiệm pin
- Đổi ngôn ngữ hệ thống · đổi font size hệ thống · đổi dark mode hệ thống
- Chia đôi màn hình (split screen) · báo thức đổ chuông · cắm/rút tai nghe (khi có media)

Cách tạo các gián đoạn này bằng adb nằm ở `apk-analysis.md` §4.

## 6. Kỹ thuật thiết kế test

Đây là cách **sinh** case, không ghi tên kỹ thuật vào bảng.
- **Phân vùng tương đương + giá trị biên:** mọi field có giới hạn (độ dài tiêu đề, số mục checklist, độ dài mã PIN, số folder tối đa…). Giới hạn **lấy từ APK**: `maxLength` trong layout, string `"tối đa %d"`, RC key kiểu `*_limit`. Không thấy giới hạn → TC biên dùng giá trị lớn (5000 ký tự), expected chỉ ghi điều quan sát được ("không văng, lưu được hoặc báo giới hạn") + TBC nếu cần.
- **Bảng quyết định:** khi kết quả phụ thuộc nhiều điều kiện, ví dụ free/premium × đã đặt mã/chưa đặt mã × RC bật/tắt. Mỗi tổ hợp **có kết quả khác nhau** là một TC.
- **Chuyển trạng thái:** onboarding chưa xong → xong; khoá ↔ mở khoá; online ↔ offline; quyền chưa hỏi → từ chối → cấp; free → premium.
- **Pairwise:** nhiều key RC/variant cùng ảnh hưởng một màn → chọn tổ hợp phủ đủ mọi cặp, không vét cạn.
- **Đoán lỗi (error guessing):** null/rỗng, trùng tên, timeout, kill app, double tap, thao tác đồng thời, dữ liệu hỏng sau khi update app.

## 7. Quy mô tham chiếu (Fly Note: 16 module ≈ 1.000 TC)

- Module tính năng: 40–85 TC
- Module nhỏ (Search, Onboarding): 35–50 TC
- Quyền hệ điều hành / Gián đoạn: 50–60 TC
- Phân bổ tag toàn bộ: EDGE ~35% · FUNCTION ~30% · FLOW ~15% · GUI ~8% · INTEGRATION ~6% · NEGATIVE/PERMISSION phần còn lại
- E2E Regression: 4–8 case mỗi module (≈ 70 cho cả app), chỉ luồng chính và rủi ro cao

Con số chỉ để tự soát. Module ít hành vi thì ít TC, không độn cho đủ số.
