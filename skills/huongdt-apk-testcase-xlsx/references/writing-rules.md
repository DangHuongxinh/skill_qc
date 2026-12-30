# Writing rules — cách viết từng ô test case

Layout theo file mẫu `assets/Mau_viet_TCs.xlsx`; văn phong kế thừa bộ Fly Note. Mục tiêu: một QA đọc là làm theo được ngay, và một agent automation đọc là assert được.

## Mục lục
1. Ngôn ngữ
2. 5 lớp của một màn / chức năng
3. Từng field (kèm ví dụ đúng/sai)
4. TBC, câu hỏi Dev, BẮT BUỘC
5. Priority · Automatable · Confidence · Evidence
6. Gộp / tách test case

---

## 1. Ngôn ngữ

- **Sheet epic:** tiếng Việt tự nhiên, câu ngắn. UI/UX đặt title ngắn theo hạng mục và trạng thái (`Onboarding với chữ lớn`), không viết `… hiển thị đúng Design`.
- **Sheet E2E Regression:** tiếng Anh ngắn gọn (`Open app first time` → `Splash + Onboarding screen appears`).
- **Giữ nguyên văn, không dịch, không viết lại:**
  - Tên Activity / Fragment / class (`FirstTimeSplashActivity`)
  - Tên event tracking (`NoteScr_PDFBtn_Clicked`)
  - Key Remote Config và giá trị (`paywall_onboarding_name = OB_01`)
  - Resource-id, mã biến thể (`ob2`, `InApp_19`), mã lỗi, số và đơn vị
  - Text UI: copy đúng chuỗi trong `strings.tsv` hoặc trên màn hình thật, đặt trong ngoặc kép
- `Test Objects` dùng nhãn ngắn như file mẫu (`Objects`, `Color`, `Usability`, `Images`, `Scroll Up / Down`, `Zoom in / Zoom out`) hoặc tên component (`Nút Lưu`, `Back hệ thống`, `Dialog chia sẻ`).

## 2. 5 lớp của một màn / chức năng

Mỗi màn / chức năng (`screen`) phải có **đủ 5 lớp theo đúng thứ tự** dưới đây. Script dựng một dòng nhóm cho mỗi lớp; validator chặn build nếu thiếu lớp hoặc sai thứ tự.

| # | `layer` | Dòng nhóm trong sheet | Kiểm cái gì | Ví dụ title |
|---|---|---|---|---|
| 1 | `UI/UX` | UI/UX | Hiển thị và cảm nhận: đủ object, text, màu, ảnh/icon, kích thước nút/vùng chạm, scroll, zoom/cỡ chữ hệ thống, dark mode, trạng thái rỗng/loading/lỗi/có dữ liệu, premium/free khác giao diện | `Verify các object trên màn hiển thị đúng Design` · `Verify màn khi phóng to cỡ chữ hệ thống` |
| 2 | `Flow` | Flow (Navigation) | Điều hướng: mọi lối vào màn (Home, menu, widget, notification, shortcut, deeplink), lối ra (Back hệ thống, nút đóng, hoàn tất), chuỗi màn, backstack, quay lại đúng vị trí | `Mở app lần đầu đi qua đúng chuỗi màn` · `Bấm Back hệ thống ở màn soạn note` |
| 3 | `Function` | Function | Chức năng chạy đúng: mỗi nút/menu, quy tắc nghiệp vụ, lưu/sửa/xoá dữ liệu, biến thể RC, free vs premium, event tracking của thao tác | `Ghim note lên đầu danh sách` · `Paywall biến thể OB_02 hiện đúng gói` |
| 4 | `Integration` | Integration | Nối với hệ thống / epic khác: file thật trên máy, chia sẻ sang app khác, Drive/sync, notification, widget launcher, Billing, Ads SDK, Remote Config fetch, analytics, quyền hệ điều hành; dữ liệu đồng nhất giữa các màn (note tạo ở Editor hiện ở Home/Search/Widget) | `File PDF tồn tại trên máy sau khi xuất` · `Note vừa ghim hiện đúng trên widget` |
| 5 | `Edge case` | Edge case | Biên và bất thường: input rỗng / rất dài / emoji / ký tự đặc biệt, list 0 / 1 / rất nhiều, spam tap, mất mạng, gián đoạn (Home, cuộc gọi, kill app, xoay), từ chối / thu hồi quyền, bộ nhớ đầy, giá trị RC lạ, thao tác sai | `Mở app lần đầu khi không có mạng` · `Nhập tiêu đề 5000 ký tự` |

Quy tắc:
- Viết theo thứ tự lớp ngay từ đầu (UI/UX trước, Edge case sau cùng). TC thêm sau chỉ cần đúng `screen` + `layer`, `--fix-ids` tự xếp lại.
- **Chọn lớp theo bản chất**, không theo kỹ thuật: xin quyền thành công là `Integration` (đi qua dialog của hệ điều hành); từ chối / thu hồi quyền là `Edge case`. Paywall mở đúng khi bấm nút khoá là `Flow`; mua gói thật qua Google Play là `Integration`; nội dung mở khoá sau khi mua là `Function`.
- **Lớp không áp dụng** (ví dụ splash không có thao tác → không có `Function`; màn tĩnh không nối hệ thống ngoài → không có `Integration`): khai trong `screens[].layers_na` với lý do một câu. Không tạo TC gượng cho đủ lớp, nhưng cũng không khai N/A cho lớp chỉ vì chưa nghĩ ra case. Hầu hết màn có đủ 5 lớp; `Edge case` gần như không bao giờ N/A.
- Màn dùng chung nhiều epic (dialog chia sẻ, paywall): đủ 5 lớp ở epic "sở hữu" màn; ở epic khác, chỉ cần lối vào trong lớp `Flow` của màn chứa nút bấm.

## 3. Từng field

### screen
Tên màn / chức năng, hiện ở dòng nhóm đậm. Viết rõ loại: `Màn Onboarding`, `Dialog Xoá note`, `Bottom sheet Chọn màu`, `Chức năng Ghim note`. Dùng y hệt tên trong `screens[]`.

### object — Test Objects
Đối tượng con đang test, ngắn gọn. Ở lớp UI/UX dùng nhãn của file mẫu: `Objects`, `Color`, `Usability`, `Images`, `Scroll Up / Down`, `Zoom in / Zoom out`, thêm `Text`, `Dark mode`, `Trạng thái rỗng` khi cần. Lớp khác: tên component / hành động (`Nút Tiếp tục`, `Back hệ thống`, `Remote Config`, `File PDF`).

### precondition — Precondition / Sub Object
Trạng thái **trước** bước 1, cụ thể tới mức tái lập được.
- ✅ `Máy chưa từng cài app` · `Đang ở slide 2 trở đi` · `Có 3 note chưa ghim, note đích đang ở cuối danh sách` · `Android 13 trở lên, quyền thông báo chưa cấp` · `Remote Config ép biến thể ob2` · `Tài khoản MIỄN PHÍ, đã chọn định dạng PDF`
- ❌ `App đã mở` (thiếu dữ liệu và trạng thái) · `Bình thường`

### title — Descriptions
Câu nêu **điều kiểm tra**, không lặp lại các bước, **không có tag** (lớp đã thể hiện bằng dòng nhóm). UI/UX chỉ đặt tên hạng mục và trạng thái ngắn gọn, ví dụ `Thư viện trống`.

### steps — Steps
- Mỗi phần tử là **một hành động**. Script tự đánh số `1) 2) 3)`, nên đừng tự đánh số.
- Động từ đứng đầu: `Tap …`, `Vuốt trái trên vùng nội dung`, `Bật chế độ máy bay`, `Nhập …`, `Bấm nút Back hệ thống`, `Thoát hẳn app`, `Mở lại app từ launcher`.
- UI/UX chỉ ghi thao tác đến trạng thái cần kiểm tra, ví dụ `Mở Thư viện khi chưa có ảnh`. Không chép lại thành phần, màu sắc, nhãn hay bố cục trong Steps.
- Được dùng lệnh adb khi đó là cách kiểm chứng: `Dùng adb shell ls để kiểm tra thư mục lưu file`.
- Đếm / lặp phải có số cụ thể: `Tap nút chuyển tiếp 10 lần liên tục trong 2 giây`, `Mở lại app 3 lần liên tiếp`.

### expected — Expected Result (*)
**UI/UX** dùng `figma_url` hoặc `figma_missing` theo `figma-crosscheck.md`. Không viết mô tả UI vào `expected`. Nếu có Q-ID, ghi `TBC (Q-Mxx-nn)` trong `note`. Đưa kiểm tra hành vi vào lớp tương ứng.

**Bốn lớp còn lại** dùng `expected`. Mỗi phần tử là một điều quan sát hoặc assert được.
- Màn / Activity đích: `Vào CheckListActivity đúng checklist đã chọn`
- Text chính xác: `Hiện thông báo "Đã lưu dưới dạng PDF"`
- Trạng thái: `Nút Lưu chuyển sang disabled`, `Item hiện tag ghim`
- Dữ liệu: `Các mục và trạng thái tick giữ nguyên`
- Hệ thống: `File PDF có mặt trong thư mục app khai báo, kích thước > 0`
- Tracking: `Sự kiện NoteScr_PDFBtn_Clicked được bắn` (chỉ khi tên event có thật trong `dex_strings.txt`)
- Phủ định viết HOA: `KHÔNG tạo file PDF nào`, `KHÔNG hiện lại onboarding`
- **Cấm** các câu mơ hồ (validator sẽ cảnh báo): `hoạt động bình thường`, `hoạt động đúng`, `hiển thị bình thường`, `như mong đợi`, `ổn định`, `đúng Design`, `khớp Figma`, `phù hợp`, `hợp lý`, `works fine`, `as expected`.
  - Màu, cỡ, khoảng cách: ghi giá trị (`Nền nút #FFB800`, `cao ≥ 48dp`). Chỉ áp dụng khi bốn lớp còn lại nhắc tới giao diện; UI/UX dùng link Figma.
  - Viết lại thành điều nhìn thấy được, ví dụ `Không văng, không màn trắng`, `Danh sách hiển thị đủ 30 item`.
- Expected lấy theo **APK** (hành vi thật). Riêng UI/UX lấy theo frame Figma qua link. Nếu APK khác Figma → giữ link, ghi lệch vào `note`, đặt `confidence = "Lệch Figma"`.

### test_data
Giá trị cụ thể; bỏ trống hoặc `N/A` nếu không cần. File mẫu không có cột Test data, nên script nối vào cuối ô Steps dạng `Dữ liệu test: …` (và lưu ở cột ẩn `Test_data`). Ví dụ: `Airplane mode ON`, `Variant = ob2`, `30 note`, `Tiêu đề 200 ký tự`, `Ghi chú ❤️ của tôi 😄`, `Mã 4 số`.

### postcondition
Mảng bước đưa máy và dữ liệu về như trước test. Bắt buộc khi TC đổi mạng, quyền, cỡ chữ, ngôn ngữ, giờ, theme hệ thống. Ví dụ: `["Tắt chế độ máy bay"]`, `["Đặt cỡ chữ về mặc định"]`. Script nối vào cuối ô Steps dạng `Khôi phục sau test: …`.

### risks · oracle · technique
- `risks`: ID rủi ro mà TC giảm, ví dụ `["R-M04-01"]`. Không gắn được rủi ro nào thì xem lại có cần TC này không.
- `oracle`: căn cứ để nói expected là **đúng**, ví dụ `["Bất biến", "APK"]`.
- `technique`: chỉ ghi khi TC không nằm trong model nào (`Đoán lỗi`, `Checklist`, `Khám phá`). TC thuộc model thì script tự suy ra.
- Định nghĩa đầy đủ: `istqb-criteria.md` §2–4.

### note — Note/ Bug ID
Bỏ trống mặc định (QA sẽ ghi Bug ID khi Failed). Có thể ghi Q-ID cho UI/UX hoặc các ghi chú sau.
- `Lệch Figma: Figma ghi "…", APK là "…" — hỏi Designer/Dev bản nào chốt`
- `Nghi lỗi: <hiện tượng>` (crash, text rỗng, nút không phản hồi…)

## 4. TBC, câu hỏi Dev, BẮT BUỘC

Không có PO, nên **Dev** (hoặc Designer) là người trả lời.
- Chỉ dùng TBC khi hành vi **không quan sát được** từ APK, device, RC hoặc Figma. Ví dụ: banner chỉ hiện theo điều kiện server, logic ghi đè file, ngưỡng thời gian không lộ ra. Khi đó:
  - Với UI/UX, đặt mã câu hỏi ở note như hướng dẫn trên. Ngoài UI/UX, Expected ghi `TBC: <câu hỏi ngắn> (Q-Mxx-nn)`.
  - Thêm câu hỏi vào `questions[]` với ID đó.
  - `context` ghi bạn đã thấy gì, ví dụ "chạy 3 lần không thấy banner; dex có string `refresh_banner`".
- Một câu hỏi có thể dùng cho nhiều TC. Đánh số theo epic: `Q-M15-01`, `Q-M15-02`…
- Với bốn lớp ngoài UI/UX, vẫn viết phần **chắc chắn** bên cạnh TBC. Bất biến thì đánh dấu `BẮT BUỘC:` vì nó đúng bất kể câu trả lời. Ví dụ:
  - `TBC: ghi đè file cũ hay tạo file thứ hai (Q-M15-02)`
  - `BẮT BUỘC: không được im lặng ghi đè file mà người dùng đã chia sẻ đi`
- Bất biến phổ biến: không văng / không ANR, không mất dữ liệu, không lộ nội dung đã khoá, không trừ tiền hai lần, không chặn người dùng vào app khi từ chối quyền không bắt buộc.
- Figma có màn mà APK không có: không sinh TC; thêm câu hỏi Dev ("chưa làm hay đã bỏ?").
- **Không bịa:** không tự đặt số giới hạn, câu thông báo, thời gian chờ, hay tên event nếu không thấy bằng chứng. Có bằng chứng (string resource, dex string, RC default, snapshot) thì ghi vào `evidence`.

## 5. Priority · Automatable · Confidence · Evidence

**priority** (dùng đúng 4 giá trị của QA Braly). Suy từ mức rủi ro TC phủ (`istqb-criteria.md` §3), bảng dưới là mốc tham khảo cho **ảnh hưởng**; khả năng xảy ra kéo mức lên hoặc xuống:

| Mức | Khi nào |
|---|---|
| `Nghiêm trọng` | Mất dữ liệu, lộ nội dung riêng tư/đã khoá, thanh toán sai, crash ở luồng chính, không vào được app |
| `Cao` | Luồng chính của epic, paywall/IAP, sync, quyền bắt buộc, RC đổi luồng |
| `Trung bình` | Biến thể, biên, điều hướng phụ, gián đoạn |
| `Thấp` | UI tĩnh, text, cosmetic |

**automatable:**
- `Y`: làm được bằng adb / Appium / Maestro / Espresso, và assert được qua UI tree, activity, logcat hoặc file.
- `Partial`: có bước cần người hoặc hệ thống ngoài (mua thật, đăng nhập Google, mở app khác, nhìn layout bằng mắt).
- `N`: chỉ đánh giá được bằng cảm quan (màu, độ đẹp), hoặc cần thiết bị vật lý đặc biệt.

**confidence:**

| Giá trị | Điều kiện |
|---|---|
| `Verified` | Hành vi thấy trên APK (static hoặc device) **và** khớp Figma |
| `Chỉ APK` | Thấy trên APK nhưng chưa đối chiếu được Figma (không có màn tương ứng / chưa đọc được Figma) |
| `Lệch Figma` | APK khác Figma. Giữ link UI/UX và ghi lệch ở `note` |
| `Nghi lỗi` | Dấu hiệu bất thường: crash, string rỗng/sai chính tả, key RC không được code dùng, nút không có action |
| `TBC` | Expected còn phần TBC |

Mỗi TC chỉ có một giá trị confidence. Khi nhiều điều kiện cùng đúng, lấy theo thứ tự ưu tiên **Nghi lỗi > Lệch Figma > TBC > Chỉ APK > Verified**. Ví dụ: TC vừa nghi lỗi vừa còn TBC thì ghi `Nghi lỗi`, phần TBC vẫn giữ trong expected kèm Q-ID.

**Text trong ngoặc kép** ở expected phải là text có thật: lấy từ `strings.tsv` / `layouts.md` / snapshot (kiểm bằng `find_strings.py --check`). Nếu đó là nội dung người dùng tự nhập, phải xuất hiện y hệt ở test_data hoặc Steps. `validate_spec.py --apk` cảnh báo mọi câu trích dẫn không tìm thấy.

**evidence:** ghi nguồn ngắn, nhiều nguồn ngăn bằng `;`. Định dạng: `manifest: <component>` · `strings.tsv: <name>` · `dex: "<string>"` · `rc_defaults: k=v` · `rc: k (server=…)` · `device: snapshot 07` · `Figma node 12:345` · `jadx: <Class>.<method>`.

## 6. Gộp / tách test case

- **Một TC = một hành vi.** Expected có nhiều dòng là bình thường, nhưng tất cả phải phục vụ cùng một hành vi.
- Khác giá trị input **hợp lệ** mà expected giống nhau → gộp làm một TC, liệt kê các giá trị ở test_data.
- Giá trị hoặc thao tác **không hợp lệ** → mỗi cái một TC, kể cả khi expected giống nhau. Gộp lại thì lỗi đầu tiên che các lỗi sau.
- Hành vi đã có TC ở epic khác → **không** tạo TC giữ chỗ "xem Mxx-nnn". Để lối vào ở lớp `Flow` nếu lối vào khác, còn lại khai `layers_na` với lý do "đã kiểm ở Mxx".
- Mỗi TC chạy độc lập: precondition viết đủ trạng thái, không viết "sau khi chạy M04-010".
- Khác input mà expected **khác nhau** → tách TC.
- Khác **phiên bản OS**:
  - Chỉ tách khi hành vi khác nhau (xem `mobile-os-permissions.md`).
  - Hành vi giống nhau thì một TC là đủ, vì dashboard đã có cột kết quả cho từng nhóm Android.
- Không lặp lại ở Function điều đã kiểm ở UI/UX của cùng màn, và không lặp ở Edge case điều đã kiểm ở Function.
