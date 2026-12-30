# Danh sách mobile bắt buộc

Nguồn: ISTQB CT-MAT Syllabus v1.0 (2019), diễn giải lại cho Android hiện nay. Đọc ở **Bước 5**, sau `istqb-criteria.md`.

**Thứ tự ưu tiên khi mâu thuẫn:** CTFL v4.0.1 và CTAL-TA v4.0 (cách viết, rủi ro, độ phủ) → tài liệu Android/Google Play hiện hành (hành vi đúng của hệ điều hành) → CT-MAT 2019 (chỉ là danh sách nhắc việc). Phần đã cũ của CT-MAT không dùng: xin quyền lúc cài đặt, công cụ đã ngừng, tên đặc tính chất lượng cũ.

## Mục lục
1. Cách trả lời danh sách
2. Chọn máy test
3. Cách tạo điều kiện bằng adb
4. Quy tắc riêng từng nhóm
5. Tour cho test khám phá

---

## 1. Cách trả lời danh sách

`assets/mobile-checklist.json` có các mục theo nhóm: Pin, Mạng, Trợ năng, Hiệu năng, Quá tải, Phần cứng, Bảo mật, Màn hình, Nhập liệu, Hệ điều hành, Ngôn ngữ, Cài đặt, Phát hành. **Mục nào cũng phải có đúng một câu trả lời:**

| Trả lời | Khai ở đâu | Khi nào |
|---|---|---|
| TC | `"mobile": ["NET-1"]` trên chính TC đó | Mặc định |
| `charter` | `workbook.json` → `"mobile": {"HW-4": {"charter": ["CH-03"]}}` | Cần chạy lâu, cảm quan, hoặc ngoài thực địa |
| `na` | `{"HW-1": {"na": "App không ghi âm, không phát tiếng"}}` | App không có thứ đó. Lý do phải kiểm được từ APK |
| `accept` | `{"PWR-3": {"accept": "PO chấp nhận: bản này không đổi phần chạy nền"}}` | Test được nhưng cố ý không test. Ghi ai chấp nhận |

- `"schema_version": 3` biến mục chưa trả lời thành **ERROR**. Spec cũ hơn và lần chạy một phần (`planned_only`) chỉ nhận WARNING. Dự án mới luôn dùng 3. Schema 3 gồm toàn bộ quy tắc của schema 2.
- Một TC phục vụ một mục, hiếm khi hai. Gắn thêm mã vào TC có sẵn chỉ khi Steps của TC **thật sự tạo ra tình huống đó**; validator cảnh báo khi nội dung không nhắc tới. Ví dụ TC mất mạng không phủ NET-1 (đổi Wi-Fi sang 4G).
- Đặt TC ở epic chịu hậu quả: ghi âm + tai nghe ở epic Ghi âm, pin yếu + nhắc giờ ở epic Nhắc nhở. Không gom thành một epic "Mobile". Đo thời gian mở app đặt ở epic Onboarding/Splash.
- Tình huống giống nhau ở nhiều epic: chọn epic rủi ro cao nhất, không nhân bản cho mọi màn.
- Oracle thường là `Bất biến` (không mất dữ liệu, không văng), `Chuẩn nền tảng` hoặc `Bản trước` (hiệu năng, pin).
- Tìm TC cũ có thể đã phủ: `python <skill>/scripts/mobile_checks.py suggest <work>/spec`. Kết quả chỉ là ứng viên theo từ khoá, phải mở TC đọc trước khi gắn.

## 2. Chọn máy test (`device_portfolio`)

```json
"device_portfolio": {
  "basis": "Play Console → Thiết bị, 30 ngày tới 30/12/2026",
  "devices": [{"model": "Samsung A07", "os": "16", "screen": "6,7 inch, 720×1600", "ram": "4 GB",
               "share": "x% người dùng", "why": "Máy RAM thấp phổ biến nhất nhóm người dùng"}]
}
```
- Căn cứ theo thứ tự: số liệu người dùng của chính app (Play Console, Firebase Analytics) → thị phần theo nước mục tiêu → máy đang có. **Không bịa tỉ lệ**: chưa có số liệu thì bỏ `share`, ghi thẳng ở `basis`: "Chưa có số liệu người dùng, dùng máy team đang có", và nhờ người dùng xuất số liệu khi xác nhận kế hoạch ở Bước 5.
- Bộ máy nên có: một máy RAM thấp, một màn nhỏ, một màn lớn hoặc gập, Android cũ nhất và mới nhất app hỗ trợ, ít nhất hai hãng (cách tối ưu pin khác nhau).
- Thiếu loại máy nào thì ghi vào báo cáo cuối. Emulator thay được cỡ màn hình, không thay được pin, nhiệt, âm thanh, mua hàng.

## 3. Cách tạo điều kiện bằng adb

Chỉ chạy trên máy test. Mỗi lệnh có lệnh trả lại, đưa vào `postcondition`.

| Điều kiện | Tạo | Trả lại |
|---|---|---|
| Pin 10%, không sạc | `dumpsys battery unplug` · `dumpsys battery set level 10` | `dumpsys battery reset` |
| Tiết kiệm pin (sau khi unplug) | `cmd power set-mode 1` | `cmd power set-mode 0` |
| Doze | tắt màn hình, `dumpsys battery unplug`, `dumpsys deviceidle force-idle` | `dumpsys deviceidle unforce` · `dumpsys battery reset` |
| Wi-Fi → di động | `svc data enable` rồi `svc wifi disable` (máy phải có SIM) | `svc wifi enable` |
| Không làm phiền | `cmd notification set_dnd priority` | `cmd notification set_dnd off` |
| Thiếu RAM | `am send-trim-memory <pkg> RUNNING_CRITICAL`, hoặc mở nhiều app nặng | mở lại app |
| Cỡ màn / mật độ khác | `wm size 720x1280` · `wm density 320` | `wm size reset` · `wm density reset` |
| Máy gập | `cmd device_state print-states`, rồi `cmd device_state state <mã>` | `cmd device_state state reset` |
| Bàn phím khác | `ime list -s` rồi `ime set <id>` | `ime set <id cũ>` |
| Mạng chậm | Emulator: `emu network speed edge` · `emu network delay gprs`. Máy thật: điểm phát Wi-Fi giới hạn băng thông | `emu network speed full` · `emu network delay none` |
| Mở app nguội | `am start -S -W -n <pkg>/<activity>` → đọc `TotalTime` | – |
| Monkey | `monkey -p <pkg> -s 100 --throttle 200 --pct-syskeys 0 10000` | Khôi phục dữ liệu test |

Các lệnh chạy sau `adb shell`; riêng `emu …` chạy sau `adb` và chỉ dùng với emulator. `-S` buộc dừng app trước khi mở.

## 4. Quy tắc riêng từng nhóm

- **Hiệu năng:** ghi số đo được, cách đo, số lần đo (5 lần, lấy trung vị), máy đo. Ngưỡng lấy từ Spec/Dev; chưa có thì so với **bản đang phát hành trên cùng máy** và ghi ngưỡng lệch chấp nhận thành câu hỏi Dev. Mức "3 giây" trong CT-MAT chỉ là ví dụ, không dùng làm expected.
- **Quá tải:** Monkey ghi seed để tái lập. Chỉ dùng máy và tài khoản test, vì Monkey có thể xoá dữ liệu hoặc mở màn mua hàng.
- **Pin:** hai chiều, app làm hao pin và pin yếu ảnh hưởng app. Đo hao pin cần nhiều giờ, thường là charter; so với bản trước.
- **Mạng:** đổi mạng **giữa lúc** đang gửi/nhận, không phải trước khi bấm. Sau đó đếm dữ liệu: không mất, không nhân đôi.
- **Trợ năng:** với TalkBack, TC là làm xong một luồng bằng TalkBack và nghe đúng tên nút. Đây là lớp Function/Integration, không phải UI/UX, nên không cần link Figma.
- **Phần cứng:** kiểm cả khi có, khi **thiếu** và khi đang **bị app khác chiếm**.
- **Bảo mật:** chỉ kiểm app của team trên máy test. Cờ `usesCleartextTraffic`, `allowBackup` ở `apk_facts.md` là gợi ý chỗ cần kiểm, chưa phải lỗi: phải thấy request không mã hoá hoặc dữ liệu lộ thật mới ghi `Nghi lỗi`. Kiểm sâu (OWASP MASVS) là việc riêng.
- **Màn hình:** từ Android 16, app target 36 có thể bị bỏ khoá xoay trên màn lớn. App "khoá dọc" vẫn cần TC xoay ở tablet/máy gập.
- **Kiếm tiền:** quảng cáo không che nút hay nội dung chính; bản miễn phí vẫn dùng được phần đã hứa trên store; Premium không còn thấy quảng cáo. Viết ở epic Ads/Paywall.
- **Phát hành:** REL-1 chạy trước khi gửi duyệt, REL-2 chạy sau khi lên store. Yêu cầu của Google Play đổi thường xuyên: tra trang chính thức khi viết, ghi ngày tra vào `evidence`. Đây là hoạt động bổ sung, không phải cấp độ test của CTFL.

## 5. Tour cho test khám phá

Charter dùng một tour để có góc nhìn rõ, ghi tên tour vào `ideas`:

| Tour | Đi tìm | Hợp với |
|---|---|---|
| Phá hoại | Làm sai, làm ngắt, làm dồn dập | Lưu, sync, mua hàng |
| Kết nối | Đi thang máy, đổi Wi-Fi/4G, vùng mất sóng | Sync, AI, tải ảnh |
| Pin yếu | Dùng từ 15% tới khi tắt máy | Ghi âm, soạn dài |
| Đổi ý | Back, huỷ, hoàn tác ở mọi bước | Onboarding, paywall, xoá |
| Cử chỉ / xoay | Mọi cử chỉ, mọi hướng màn | Editor, danh sách |
| Tính năng mới | Chỉ phần vừa đổi | Mỗi bản phát hành |
| Người mới | Lần dùng đầu, không ai hướng dẫn | Onboarding |
| So sánh | Cùng thao tác trên hai máy khác hãng | Nhắc nhở, chạy nền |

Bí ý thì rà theo SFDIPOT: cấu trúc, chức năng, dữ liệu, giao tiếp ngoài, nền tảng, cách dùng thật, thời gian.
