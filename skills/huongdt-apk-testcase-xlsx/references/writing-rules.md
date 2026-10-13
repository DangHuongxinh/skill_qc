# Writing rules — cách viết từng ô test case

Văn phong chuẩn là bộ **Fly Note** (`Fly_Note_TestCase_HuongDT.xlsx`). Mục tiêu: một QA đọc là làm theo được ngay, và một agent automation đọc là assert được.

## Mục lục
1. Ngôn ngữ
2. Từng field (kèm ví dụ đúng/sai)
3. TBC, câu hỏi Dev, BẮT BUỘC
4. Priority · Automatable · Confidence · Evidence
5. Gộp / tách test case

---

## 1. Ngôn ngữ

- **Sheet module:** tiếng Việt tự nhiên, câu ngắn.
- **Sheet E2E Regression:** tiếng Anh ngắn gọn, giống file mẫu (`Open app first time` → `Splash + Onboarding screen appears`).
- **Giữ nguyên văn, không dịch, không viết lại:**
  - Tên Activity / Fragment / class (`FirstTimeSplashActivity`)
  - Tên event tracking (`NoteScr_PDFBtn_Clicked`)
  - Key Remote Config và giá trị (`paywall_onboarding_name = OB_01`)
  - Resource-id, mã biến thể (`ob2`, `InApp_19`), mã lỗi, số và đơn vị
  - Text UI: copy đúng chuỗi trong `strings.tsv` hoặc trên màn hình thật, đặt trong ngoặc kép
- `Test Objects` được dùng nhãn tiếng Anh ngắn như file mẫu (`First Splash`, `Item option`, `Share dialog`) khi đó là tên khối/màn quen dùng trong team.

## 2. Từng field

### object — Test Objects
Màn / khối / component đang test, ngắn gọn, cùng tên cho cả nhóm TC liên quan. Ví dụ: `Navigator`, `Onboarding ob2`, `Paywall onboarding`, `Notification permission`, `Re-launch`, `Main list`, `Note item`.

### precondition — Precondition / Sub Object
Trạng thái **trước** bước 1, cụ thể tới mức tái lập được.
- ✅ `Máy chưa từng cài app` · `Đang ở slide 2 trở đi` · `Có 3 note chưa ghim, note đích đang ở cuối danh sách` · `Android 13 trở lên, quyền thông báo chưa cấp` · `Remote Config ép biến thể ob2` · `Tài khoản MIỄN PHÍ, đã chọn định dạng PDF`
- ❌ `App đã mở` (thiếu dữ liệu và trạng thái) · `Bình thường`

### tag + title — Descriptions
Script tự ghép thành `[TAG] title`. Chọn tag theo **bản chất** của case:

| Tag | Khi nào | Ví dụ title |
|---|---|---|
| `FLOW` | Chuỗi màn / điều hướng nhiều bước | `Mở app lần đầu đi qua đúng chuỗi màn` |
| `GUI` | Kiểm tra hiển thị: đủ object, layout, text, màu, trạng thái rỗng/loading | `Verify objects màn splash lần đầu` |
| `FUNCTION` | Một chức năng chạy đúng | `Ghim note lên đầu danh sách` |
| `EDGE` | Biên, dữ liệu lạ, spam, trạng thái bất thường, gián đoạn | `Mở app lần đầu khi không có mạng` |
| `NEGATIVE` | Thao tác sai / bị từ chối / dữ liệu không hợp lệ | `Nhập sai mã khoá 5 lần` |
| `PERMISSION` | Xin / cấp / từ chối / thu hồi quyền hệ thống | `Xin quyền thông báo — người dùng từ chối` |
| `INTEGRATION` | Có hệ thống ngoài: file thật, app khác, Drive, notification, widget launcher, adb kiểm file | `File PDF tồn tại trên máy` |

Title nêu **điều kiểm tra**, không lặp lại các bước. GUI dùng mẫu `Verify objects <màn>` hoặc `<đối tượng> hiển thị đúng <điều kiện>`.

### steps — Test_steps
- Mỗi phần tử là **một hành động**. Script tự đánh số `1) 2) 3)`, nên đừng tự đánh số.
- Động từ đứng đầu: `Tap …`, `Vuốt trái trên vùng nội dung`, `Bật chế độ máy bay`, `Nhập …`, `Bấm nút Back hệ thống`, `Thoát hẳn app`, `Mở lại app từ launcher`.
- GUI: `Observe: logo, progress bar, vùng badge phía dưới`. Liệt kê các object cần thấy, lấy từ snapshot hoặc Figma.
- Được dùng lệnh adb khi đó là cách kiểm chứng: `Dùng adb shell ls để kiểm tra thư mục lưu file`.
- Đếm / lặp phải có số cụ thể: `Tap nút chuyển tiếp 10 lần liên tục trong 2 giây`, `Mở lại app 3 lần liên tiếp`.

### expected — Expected Result (*)
Mỗi phần tử là **một điều quan sát hoặc assert được**:
- Màn / Activity đích: `Vào CheckListActivity đúng checklist đã chọn`
- Text chính xác: `Hiện thông báo "Đã lưu dưới dạng PDF"`
- Trạng thái: `Nút Lưu chuyển sang disabled`, `Item hiện tag ghim`
- Dữ liệu: `Các mục và trạng thái tick giữ nguyên`
- Hệ thống: `File PDF có mặt trong thư mục app khai báo, kích thước > 0`
- Tracking: `Sự kiện NoteScr_PDFBtn_Clicked được bắn` (chỉ khi tên event có thật trong `dex_strings.txt`)
- Phủ định viết HOA: `KHÔNG tạo file PDF nào`, `KHÔNG hiện lại onboarding`
- **Cấm** các câu mơ hồ (validator sẽ cảnh báo): `hoạt động bình thường`, `hoạt động đúng`, `hiển thị bình thường`, `như mong đợi`, `ổn định`, `works fine`, `as expected`.
  - Viết lại thành điều nhìn thấy được, ví dụ `Không văng, không màn trắng`, `Danh sách hiển thị đủ 30 item`.
- Expected lấy theo **APK** (hành vi thật). Nếu Figma khác → vẫn viết theo APK, thêm một dòng nhắc lệch và tham chiếu Gap, đặt `confidence = "Lệch Figma"`.

### test_data — Test_data
Giá trị cụ thể hoặc `N/A`. Ví dụ: `Airplane mode ON`, `Variant = ob2`, `30 note`, `Tiêu đề 200 ký tự`, `Ghi chú ❤️ của tôi 😄`, `Mã 4 số`, `Tài khoản free`, `Android 13+`.

### note — Note
Bỏ trống mặc định. Chỉ ghi khi:
- `Lệch Figma: <tóm tắt> (Gap #n)`
- `Nghi lỗi: <hiện tượng>` (crash, text rỗng, nút không phản hồi…)

## 3. TBC, câu hỏi Dev, BẮT BUỘC

Không có PO, nên **Dev** (hoặc Designer) là người trả lời.
- Chỉ dùng TBC khi hành vi **không quan sát được** từ APK, device, RC hoặc Figma. Ví dụ: banner chỉ hiện theo điều kiện server, logic ghi đè file, ngưỡng thời gian không lộ ra. Khi đó:
  - Expected ghi `TBC: <câu hỏi ngắn> (Q-Mxx-nn)`.
  - Thêm câu hỏi vào `questions[]` với ID đó.
  - `context` ghi bạn đã thấy gì, ví dụ "chạy 3 lần không thấy banner; dex có string `refresh_banner`".
- Một câu hỏi có thể dùng cho nhiều TC. Đánh số theo module: `Q-M15-01`, `Q-M15-02`…
- Vẫn viết phần **chắc chắn** bên cạnh TBC. Bất biến thì đánh dấu `BẮT BUỘC:` vì nó đúng bất kể câu trả lời. Ví dụ:
  - `TBC: ghi đè file cũ hay tạo file thứ hai (Q-M15-02)`
  - `BẮT BUỘC: không được im lặng ghi đè file mà người dùng đã chia sẻ đi`
- Bất biến phổ biến: không văng / không ANR, không mất dữ liệu, không lộ nội dung đã khoá, không trừ tiền hai lần, không chặn người dùng vào app khi từ chối quyền không bắt buộc.
- **Không bịa:** không tự đặt số giới hạn, câu thông báo, thời gian chờ, hay tên event nếu không thấy bằng chứng. Có bằng chứng (string resource, dex string, RC default, snapshot) thì ghi vào `evidence`.

## 4. Priority · Automatable · Confidence · Evidence

**priority** (dùng đúng 4 giá trị của QA Braly):

| Mức | Khi nào |
|---|---|
| `Nghiêm trọng` | Mất dữ liệu, lộ nội dung riêng tư/đã khoá, thanh toán sai, crash ở luồng chính, không vào được app |
| `Cao` | Luồng chính của module, paywall/IAP, sync, quyền bắt buộc, RC đổi luồng |
| `Trung bình` | Biến thể, biên, điều hướng phụ, gián đoạn |
| `Thấp` | GUI tĩnh, text, cosmetic |

**automatable:**
- `Y`: làm được bằng adb / Appium / Maestro / Espresso, và assert được qua UI tree, activity, logcat hoặc file.
- `Partial`: có bước cần người hoặc hệ thống ngoài (mua thật, đăng nhập Google, mở app khác, nhìn layout bằng mắt).
- `N`: chỉ đánh giá được bằng cảm quan, hoặc cần thiết bị vật lý đặc biệt.

**confidence:**

| Giá trị | Điều kiện |
|---|---|
| `Verified` | Hành vi thấy trên APK (static hoặc device) **và** khớp Figma |
| `Chỉ APK` | Thấy trên APK nhưng chưa đối chiếu được Figma (không có màn tương ứng / chưa đọc được Figma) |
| `Lệch Figma` | APK khác Figma. Expected theo APK, có dòng Gap |
| `Nghi lỗi` | Dấu hiệu bất thường: crash, string rỗng/sai chính tả, key RC không được code dùng, nút không có action |
| `TBC` | Expected còn phần TBC |

Mỗi TC chỉ có một giá trị confidence. Khi nhiều điều kiện cùng đúng, lấy theo thứ tự ưu tiên **Nghi lỗi > Lệch Figma > TBC > Chỉ APK > Verified**. Ví dụ: TC vừa nghi lỗi vừa còn TBC thì ghi `Nghi lỗi`, phần TBC vẫn giữ trong expected kèm Q-ID.

**Text trong ngoặc kép** ở expected phải là text có thật: lấy từ `strings.tsv` / `layouts.md` / snapshot (kiểm bằng `find_strings.py --check`). Nếu đó là nội dung người dùng tự nhập, phải xuất hiện y hệt ở Test_data hoặc Steps. `validate_spec.py --apk` cảnh báo mọi câu trích dẫn không tìm thấy.

**evidence:** ghi nguồn ngắn, nhiều nguồn ngăn bằng `;`. Định dạng: `manifest: <component>` · `strings.tsv: <name>` · `dex: "<string>"` · `rc_defaults: k=v` · `rc: k (server=…)` · `device: snapshot 07` · `Figma node 12:345` · `jadx: <Class>.<method>`.

## 5. Gộp / tách test case

- **Một TC = một hành vi.** Expected có nhiều dòng là bình thường, nhưng tất cả phải phục vụ cùng một hành vi.
- Khác giá trị input mà expected **giống nhau** → gộp làm một TC, liệt kê các giá trị ở Test_data.
- Khác input mà expected **khác nhau** → tách TC.
- Khác **phiên bản OS**:
  - Chỉ tách khi hành vi khác nhau (xem `mobile-os-permissions.md`).
  - Hành vi giống nhau thì một TC là đủ, vì dashboard đã có cột kết quả cho từng nhóm Android.
- Màn dùng chung nhiều module (dialog chia sẻ, paywall):
  - Test đầy đủ ở module "sở hữu" màn đó.
  - Module khác chỉ test **lối vào** (bấm nút → mở đúng màn).
- Không lặp lại ở FUNCTION điều đã kiểm ở GUI của cùng màn.
