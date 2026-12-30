# Coverage & kỹ thuật thiết kế test

## Mục lục
1. Chia epic (module) từ APK
2. Coverage Matrix: tick D1–D13 bằng bằng chứng APK
3. Chiều riêng của app (D14+)
4. Độ phủ tối thiểu cho mỗi màn — theo 5 lớp
5. Ba epic chéo: Quyền hệ điều hành · Gián đoạn · Cài đặt & Nâng cấp
6. Kỹ thuật thiết kế test
7. Quy mô tham chiếu

---

## 1. Chia epic (module) từ APK

Trong file này "module" và "epic" là một: mỗi epic thành một sheet, mã `M01…`.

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

## 4. Độ phủ tối thiểu cho mỗi màn — theo 5 lớp

Mỗi epic chia thành các **màn / chức năng** (`screens[]`): mỗi Activity/Fragment/dialog/bottom sheet người dùng thấy, hoặc một chức năng lớn trải qua nhiều màn (ví dụ `Chức năng Xuất PDF`). Mỗi màn rà đủ **5 lớp, đúng thứ tự** dưới đây. Mục nào không áp dụng thì bỏ, đừng tạo TC gượng; nếu cả một lớp không áp dụng thì khai `layers_na` kèm lý do.

1. **UI/UX** — dùng các mục sau để chọn hạng mục kiểm tra và frame theo trạng thái. Ô F là link theo `figma-crosscheck.md`, không chép danh sách dưới đây vào TC.
   - `Objects`: đủ object, đúng vị trí, đúng text (liệt kê object từ snapshot / Figma)
   - `Color`: màu nền, chữ, nút, trạng thái (enabled/disabled/selected)
   - `Usability`: kích thước nút / vùng chạm, nút chính dễ bấm
   - `Images`: ảnh, icon, illustration hiển thị rõ, không vỡ
   - `Scroll Up / Down`: màn có nội dung dài cuộn mượt, không mất header/nút
   - `Zoom in / Zoom out`: cỡ chữ / cỡ hiển thị hệ thống lớn nhất và nhỏ nhất
   - Thêm khi có: trạng thái rỗng / loading / lỗi / có dữ liệu, free vs premium, dark mode, đa ngôn ngữ (text dài tiếng Việt không bị cắt)
   - Accessibility ở màn chính: TalkBack đọc được tên nút icon, thứ tự focus hợp với thứ tự nhìn, tương phản chữ/nền ≥ 4,5:1 (WCAG 2.2 AA)
2. **Flow (Navigation)**:
   - Mọi lối vào màn: Home, menu, widget, notification, shortcut, deeplink
   - Mọi lối ra: Back hệ thống, nút đóng / huỷ, hoàn tất → đúng màn đích
   - Chuỗi màn nhiều bước, backstack, quay lại đúng vị trí cuộn / tab
3. **Function**:
   - Mỗi nút/menu bấm được trên snapshot (`resource-id` clickable) và mỗi mục menu tuỳ chọn có ít nhất một TC
   - Lưu / sửa / xoá dữ liệu, quy tắc nghiệp vụ
   - Remote Config: mọi key RC thuộc màn → các nhánh theo `remote-config.md`
   - Premium vs free: tính năng có khoá premium → TC cho cả hai trạng thái
   - Tracking: event của thao tác (lọc theo tiền tố, ví dụ `NoteScr_*`) ghi thành một dòng expected `Sự kiện … được bắn` trong TC đúng thao tác. Không cần một TC riêng cho mỗi event.
4. **Integration**:
   - File thật trên máy (lưu, xuất, mở bằng app khác), chia sẻ sang app khác
   - Drive / sync / đăng nhập, notification, widget launcher
   - Billing (mua, khôi phục), Ads SDK, Remote Config fetch, analytics
   - Quyền hệ điều hành được cấp (dialog của OS)
   - Dữ liệu đồng nhất giữa các màn / epic (tạo ở Editor → hiện ở Home, Search, Widget)
5. **Edge case**:
   - Input: rỗng / 1 ký tự / rất dài (200, 5000, 10.000) / emoji / tiếng Việt có dấu / ký tự đặc biệt / dán nội dung lớn
   - List: 0 / 1 / nhiều (50–300 item)
   - Thao tác: spam tap, double tap, Back khi đang xử lý
   - Chuyển trạng thái: nền ↔ tiền cảnh, kill app rồi mở lại (dữ liệu nháp còn không?), xoay màn (Activity khoá `orientation=1` → kiểm vẫn dọc, không reset)
   - Mất mạng / mạng chập chờn, quyền bị từ chối / thu hồi, bộ nhớ đầy, giá trị RC lạ

## 5. Ba epic chéo

Ba epic này vẫn theo quy tắc 5 lớp. Mỗi "màn" là một quyền, một luồng bị gián đoạn, hoặc một đường cài đặt.

**Quyền hệ điều hành** (epic riêng): lấy danh sách từ `permissions.runtime` + `permissions.special` trong `apk_facts.json`. Mỗi quyền là một `screen` (ví dụ `Quyền Thông báo (POST_NOTIFICATIONS)`).
- `permissions.referenced_not_declared`: quyền code có gọi nhưng manifest không khai báo. Grep để xem tính năng nào dùng. Nếu là tính năng của app (không phải code thư viện), viết TC kiểm tính năng đó khi quyền **luôn bị từ chối**, kèm câu hỏi Dev.
- Hành vi OS theo version (edge-to-edge, predictive back, foreground service) cũng đặt ở sheet này (`mobile-os-permissions.md`).

Mỗi quyền runtime/đặc biệt có các TC sau, xếp theo lớp:
- **UI/UX:** dialog giải thích của app (nếu có) trước khi gọi dialog hệ thống
- **Flow:** từ thao tác nào thì app xin quyền; từ chối vĩnh viễn → app dẫn vào Settings (nếu dex có `APPLICATION_DETAILS_SETTINGS`) và quay lại đúng màn
- **Function:** tính năng dùng quyền chạy đúng sau khi cấp
- **Integration:** cấp quyền qua dialog hệ thống; điểm gãy theo version (`mobile-os-permissions.md`)
- **Edge case:** từ chối lần 1, từ chối lần 2 / "không hỏi lại", thu hồi trong Settings khi app đang chạy → quay lại app không văng

Quyền `normal` (INTERNET, VIBRATE…) **không** cần TC.

**Gián đoạn** (epic riêng): mỗi luồng quan trọng (editor đang gõ, đang lưu/xuất, đang sync, đang mua, đang onboarding) là một `screen`. Phần lớn TC nằm ở lớp **Edge case**; các lớp khác thường chỉ có 1–2 TC (ví dụ UI/UX: màn khôi phục đúng sau khi quay lại; Flow: quay lại đúng màn; Function: dữ liệu nháp còn nguyên). Lớp nào không có gì thật sự khác với epic gốc thì khai `layers_na` với lý do "đã kiểm ở epic <tên>". Mỗi TC kiểm: không văng, không mất dữ liệu, quay lại đúng màn/trạng thái. Các gián đoạn:
- Cuộc gọi đến · notification heads-up · bấm Home · mở Recent apps rồi quay lại
- Khoá/mở màn hình · xoay máy
- Bật "Don't keep activities" / kill tiến trình nền (`adb shell am kill <package>` sau khi bấm Home)
- Mất mạng giữa chừng · bộ nhớ gần đầy · pin yếu / tiết kiệm pin
- Đổi ngôn ngữ hệ thống · đổi font size hệ thống · đổi dark mode hệ thống
- Chia đôi màn hình (split screen) · báo thức đổ chuông · cắm/rút tai nghe (khi có media)

Cách tạo các gián đoạn này bằng adb nằm ở `apk-analysis.md` §4.

**Cài đặt & Nâng cấp** (epic riêng, installability — TA 4.3): "cài xong" chưa đủ, phải kiểm app **dùng được** và **dữ liệu còn nguyên** sau đó. Mỗi đường là một `screen`:
- **Cài mới:** first run, quyền mặc định, dung lượng máy gần đầy
- **Cập nhật từ bản đang phát hành** và từ một bản cũ hơn: tạo dữ liệu đủ loại ở bản cũ (note, checklist, khoá, folder, nhắc nhở, thùng rác, widget, gói đã mua) → cập nhật → đếm và so từng loại. Kiểm cả sync ngay sau cập nhật.
- **Cập nhật khi app đang mở** hoặc bị ngắt giữa lúc di trú dữ liệu
- **Gỡ rồi cài lại:** dữ liệu cục bộ, khôi phục từ Google (auto backup), nhận lại gói
- Bản cũ hơn đè bản mới: Android chặn, chỉ kiểm khi team có phát bản lùi

Dùng dữ liệu và tài khoản test. Đừng gỡ app hay xoá dữ liệu trên máy đang có note thật khi chưa hỏi.

## 6. Kỹ thuật thiết kế test

Kỹ thuật được khai bằng `models[]` để đo độ phủ: cách chọn, mức phủ theo rủi ro và schema ở `istqb-criteria.md` §4. Tên kỹ thuật và coverage item hiện ở cột ẩn và sheet `Độ phủ kỹ thuật`, không chen vào cột QA đọc.
- **Phân vùng tương đương + giá trị biên:** mọi field có giới hạn (độ dài tiêu đề, số mục checklist, độ dài mã PIN, số folder tối đa…). Giới hạn **lấy từ APK**: `maxLength` trong layout, string `"tối đa %d"`, RC key kiểu `*_limit`. Không thấy giới hạn → đó là thử tải (`technique: ["Đoán lỗi"]`), không phải biên: dùng giá trị lớn (5000 ký tự), expected chỉ ghi điều quan sát được ("không văng, lưu được hoặc báo giới hạn") + TBC nếu cần.
- **Bảng quyết định:** khi kết quả phụ thuộc nhiều điều kiện, ví dụ free/premium × đã đặt mã/chưa đặt mã × RC bật/tắt. Lập đủ tổ hợp trước, rồi mới gộp tổ hợp cùng kết quả bằng `-`. Rủi ro Nghiêm trọng thì không gộp.
- **Chuyển trạng thái:** onboarding chưa xong → xong; khoá ↔ mở khoá; online ↔ offline; quyền chưa hỏi → từ chối → cấp; free → premium.
- **CRUD:** mỗi loại dữ liệu đủ tạo / đọc / sửa / xoá, và kiểm mọi nơi đọc sau khi sửa, xoá.
- **Kịch bản:** luồng chính, luồng thay thế, ngoại lệ; vòng lặp 0 / 1 / nhiều / tối đa.
- **Metamorphic:** khi không biết kết quả đúng (AI, sync, tìm kiếm), kiểm quan hệ giữa hai lần chạy.
- **Pairwise:** nhiều key RC/variant cùng ảnh hưởng một màn → chọn tổ hợp phủ đủ mọi cặp, không vét cạn.
- **Đoán lỗi (error guessing):** null/rỗng, trùng tên, timeout, kill app, double tap, thao tác đồng thời, dữ liệu hỏng sau khi update app.

Tình huống đặc thù điện thoại (đổi mạng, pin, TalkBack, tai nghe, màn gập, hiệu năng, bảo mật…): `mobile-testing.md`, bắt buộc trả lời đủ.

## 7. Quy mô tham chiếu (Fly Note: 16 module ≈ 1.000 TC)

- Epic tính năng: 40–85 TC
- Epic nhỏ (Search, Onboarding): 35–50 TC
- Quyền hệ điều hành / Gián đoạn: 50–60 TC
- Phân bổ theo lớp toàn bộ (gợi ý): Edge case ~30–35% · Function ~25–30% · UI/UX ~15% · Flow ~12–15% · Integration ~8–10%
- E2E Regression: 4–8 case mỗi epic (≈ 70 cho cả app), chỉ luồng chính và rủi ro cao

Con số chỉ để ước lượng công sức, **không phải tiêu chí đủ**. Đủ khi đạt tiêu chí dừng ở `istqb-criteria.md` §7.
