---
name: ios-tracking-check
description: Kiểm tra tracking Firebase của app Noirify iOS qua log Proxyman rồi chủ động vào Google Slides "Tracking Noirify" đổi trạng thái các event đã Pass. Đầu vào là file tracking (event New, bỏ trống, Pending) và Proxyman đã kết nối iPhone. Hướng dẫn người dùng từng thao tác bắn event trên iPhone, đọc log, chấm từng event và param, xuất Excel, đếm phần còn thiếu trong scope. Dùng skill này mỗi khi người dùng nói "check tracking", "test tracking", "event đã bắn chưa", "chấm đi", "xem proxyman có event chưa", "đánh pass event", "sửa status trong slide tracking", "còn bao nhiêu tracking chưa test", hoặc đưa PDF/Slides tracking của bản mới và muốn test các ô vàng, kể cả khi không nhắc tới Proxyman hay Firebase. Không dùng để test giao diện, API backend hoặc sinh test case.
---

# Check tracking Noirify

Người dùng thao tác trên iPhone, Proxyman bắt log Firebase, skill này chấm log và cập nhật file tracking của team. Trả lời bằng tiếng Việt, câu ngắn. Người dùng không giỏi tiếng Anh, nên nút hay câu lệnh tiếng Anh cần kèm giải thích.

`SKILL` bên dưới là thư mục chứa file này.

## 0. Đầu vào bắt buộc

Cần đủ hai thứ trước khi hướng dẫn thao tác. Thiếu cái nào thì hỏi đúng cái đó.

**a) File tracking** (link Google Slides hoặc PDF). Việc cần test là các dòng có trạng thái:

| Trạng thái trong file | Xử lý |
|---|---|
| **New / Mới** | Cần test |
| **Bỏ trống** | Chưa test, cần test |
| **Pending** | Cần test |
| Passed | Bỏ qua, trừ khi người dùng muốn test lại |
| Bỏ / tô xám | Event đã gỡ, không test |

Chữ "3.0.0 · Mới" hay "Sửa" nằm trong cột mô tả là ghi chú phiên bản, không phải trạng thái; ưu tiên test các dòng này trước vì chưa bản nào từng kiểm. Ô trống rất dễ sót vì không có chữ để tìm: với Slides dùng `await __trk.blank()` cho cả file, rồi `__trk.scan` để lấy vị trí (xem `references/slides.md`), với PDF thì nhìn ảnh trang.

Đọc xong, báo lại số dòng theo từng loại và từng luồng.

**b) Proxyman đã kết nối với iPhone.** Yêu cầu người dùng kết nối, rồi tự kiểm tra:

```bash
/usr/bin/python3 SKILL/scripts/check_tracking.py --spec <spec> --check
```

Lệnh cần file spec có `APPS` (số project Firebase của từng bản app), nên tạo spec theo mục 1 trước nếu chưa có. Không ghi các số này vào thư mục skill: skill được chia sẻ công khai.

Có dòng `[LỖI]`, hoặc mốc event mới nhất quá cũ, thì gửi người dùng bước tương ứng trong `references/proxyman.md` và kiểm tra lại. Đừng cho test khi chưa đạt: người dùng sẽ phải làm lại toàn bộ thao tác.

## 1. Chuẩn bị danh sách event (spec)

Mỗi bản app có một file `spec_<bản>.py` trong thư mục test của bản đó (VD `test_3.0.0/tracking/`). Có rồi thì dùng tiếp. Chưa có thì copy `SKILL/assets/spec_mau.py` và điền từ PDF/Slides: lấy các dòng cần test ở mục 0, xếp theo thứ tự thao tác để người dùng đi một mạch.

PDF có thể cũ hơn Slides. Khi hai bên lệch nhau, theo Slides và nói cho người dùng biết.

## 2. Lấy mốc rồi hướng dẫn thao tác

Chạy script một lần trước khi người dùng bắt đầu. Dòng "mới nhất lúc" cho biết Proxyman có đang nhận log không, và là mốc cho `--since`.

```bash
/usr/bin/python3 SKILL/scripts/check_tracking.py --spec <spec> --flow E
```

Dùng `/usr/bin/python3` vì bản này có sẵn `openpyxl`.

Khi soạn thao tác:
- Đánh số bước, ghi event tương ứng cạnh bước. Chia theo lượt nếu có trạng thái loại trừ nhau (VD bấm Cancel ở hộp thoại thoát trước, Save sau).
- Tách riêng dòng cần điều kiện đặc biệt: cài lại app, đổi ngôn ngữ Siri, tài khoản Premium, nhờ dev ép trạng thái.
- Bước cuối luôn là **đưa app ra nền khoảng 10 giây**. Firebase gom event và chỉ gửi khi đó, nên thiếu bước này dễ kết luận nhầm là "chưa bắn".
- Nhắc **không bấm vào quảng cáo trên bản TestFlight/App Store**, chỉ đóng bằng nút X: đó là quảng cáo thật.
- Hành động gửi dữ liệu thật (Report, mua hàng) thì khuyên làm trên bản Staging.

## 3. Chấm

Chạy lại script. Các tuỳ chọn hay dùng:

| Tuỳ chọn | Khi nào |
|---|---|
| `--events A,B` | Chỉ cần vài event |
| `--since "23/12 09:30"` | Test lại: kho cộng dồn, không có mốc thì event cũ vẫn làm dòng đó Pass |
| `--app Staging` / `--app TF/Prod` | Cần kết quả của đúng một bản |
| `--passed` | Lấy danh sách event Pass theo slide để đổi trạng thái (mục 4) |
| `--no-export` | Chấm lại kho, không đọc Proxyman |

Đọc kết quả:
- **Pass**: có event và đủ param. Vẫn nên liếc giá trị param xem có hợp lý với thao tác không.
- **Thiếu param**: lỗi thật, báo dev kèm giờ và tên event.
- **Chưa thấy**: chưa đủ để kết luận lỗi. Hỏi đã đưa app ra nền chưa, có đúng điều kiện không, rồi mới nghi app.
- **Event cùng màn không có trong spec**: thường là tên cũ chưa đổi hoặc spec thiếu dòng.

Luôn nói rõ log thuộc bản nào (Staging hay TF/Prod); người dùng dễ mở nhầm app.

### Bẫy đã gặp
- Trong gói tin Firebase, trường 3 là giờ của event, trường 4 là giờ của **lần trước**. Script đã xử lý; viết lại bộ giải mã thì giữ đúng điều này.
- `screen_view` của Noirify thường chỉ có màn trước (`previous_screen`), không có tên màn hiện tại.
- Proxyman bản miễn phí giới hạn số domain giải mã. Cần có `app-analytics-services.com` và `app-analytics-services-att.com`. Hướng dẫn người dùng tự chỉnh, không sửa cấu hình Proxyman.

## 4. Tự vào file tracking đổi trạng thái

Đây là bước mặc định sau mỗi lần chấm: **chủ động mở file tracking và sửa, không chờ người dùng nhắc**. Bỏ qua chỉ khi họ nói chưa cần sửa, hoặc file là PDF (không sửa được, hỏi link Google Slides).

1. Lấy danh sách cần đổi, xếp theo slide:
   ```bash
   /usr/bin/python3 SKILL/scripts/check_tracking.py --spec <spec> --no-export --passed [--since ...]
   ```
2. Mở `SLIDES_URL` trong spec bằng trình duyệt tích hợp. Chưa đăng nhập hoặc không có quyền sửa thì nhờ người dùng tự đăng nhập, rồi làm tiếp.
3. Đọc `references/slides.md` trước khi gõ phím nào: đã từng xoá nhầm cả cột tên event vì thao tác quá nhanh.
4. Đổi trạng thái theo bảng:

| Kết quả chấm | Việc làm trên file |
|---|---|
| Pass, ô đang New / trống / Pending | Đổi thành **Passed** |
| Thiếu param | Giữ nguyên, đưa vào báo cáo để người dùng báo dev |
| Chưa thấy | Giữ nguyên |
| Đã Passed | Không đụng |

Quyền tự sửa này chỉ áp dụng cho **ô trạng thái của event có bằng chứng trong log**. Dòng param riêng chỉ đổi khi chính param đó đã thấy trong log. Không sửa tên event, mô tả, màu nền hay bố cục, vì file này cả team dùng.

Nếu người dùng bảo đánh Passed cho event chưa thấy trong log ("tôi test rồi") thì làm theo, nhưng ghi rõ trong báo cáo là dựa vào xác nhận của họ. Nếu họ đã test ở "bản trước", chỉ ra các dòng slide ghi "Mới" hoặc "Sửa" ở bản này, vì lần test cũ có thể chưa bao gồm chúng.

## 5. Báo cáo

- Nói ngay đủ hay chưa, còn bao nhiêu dòng.
- Đã đổi bao nhiêu ô trên file, ở slide nào, và kết quả so lại trước/sau.
- Bảng theo luồng: đã Pass, còn Pending, và căn cứ (log hay người dùng xác nhận).
- Dòng nào phải hỏi dev cách tạo ra.
- Đếm phần còn thiếu trực tiếp từ Slides bằng `await __trk.pending()` (New, Pending) cộng ô TRỐNG từ `await __trk.blank()`, không dựa vào số cũ: người khác trong team cũng sửa file này.
