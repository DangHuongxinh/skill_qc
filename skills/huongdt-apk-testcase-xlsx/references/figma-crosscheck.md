# Figma cho từng TC UI/UX

APK xác định hành vi. Dùng Figma để
1. Liên kết ô F của từng TC UI/UX tới đúng frame, hộp thoại hoặc biến thể cần xem
2. Phát hiện **lệch thiết kế**: ghi vào cột **Note/ Bug ID** của TC liên quan (`note`)
3. Đặt tên màn quen thuộc với team cho `screen`

## Đọc Figma

- Dùng Figma MCP: `get_metadata` (cấu trúc frame) → `get_design_context` / `get_screenshot` cho frame cần đối chiếu.
- Nếu tool Figma báo **chưa xác thực**: dừng phần Figma, báo người dùng kết nối Figma trong công cụ đang dùng. Tiếp tục chạy và ghi `figma_missing` cho các frame chưa xác minh. Đặt `build_info.figma_checked = "Không — chưa authorize Figma"`.
- **Rate limit (429):** chờ ~60 giây rồi thử lại, tối đa 3 lần. Vẫn lỗi thì ghi rõ "Figma bị giới hạn lượt gọi". Đây là trường hợp khác với "không có link", cần nói riêng.
- **Cache:** lưu kết quả từng node vào `<work>/figma/<node-id>.md` (+ `.png` nếu có). Lần chạy sau, node chưa đổi thì đọc cache, không gọi lại.
- Chỉ đọc các frame tương ứng màn có trong APK. Không sinh TC cho màn chỉ có trong Figma; màn đó thành câu hỏi Dev ("chưa làm hay đã bỏ?").

## Ghép màn Figma ↔ APK

Ghép theo thứ tự ưu tiên:
1. Text trên frame khớp text trong `strings.tsv` hoặc snapshot
2. Tên frame gần tên Activity / Fragment
3. Vị trí trong flow (prototype link)

Ghi vào `<work>/figma/mapping.md` theo mẫu `TC ID | màn + trạng thái | frame | URL hoặc lý do thiếu | Activity/snapshot | kết quả đối chiếu`.

## Liên kết Excel

- Mỗi TC UI/UX dùng đúng một trường. Ưu tiên `figma_url` là HTTPS từ Copy link to selection của frame thật, ví dụ về cú pháp `https://www.figma.com/design/FILE_KEY/Ten-file?node-id=12-345`. Dùng file key và ID từ Figma do người dùng cung cấp hoặc đã đọc. ID `12:345` trong metadata thành `12-345` trong URL. Giữ đúng file, kể cả khi dùng file nhánh hoặc file riêng cho Paywall.
- Xác nhận tên và nội dung frame khớp trạng thái, đặc biệt khi trùng tên, ví dụ có dữ liệu, rỗng, loading, lỗi, trial, no trial. Có thể dùng chung link khi nhiều TC kiểm cùng một frame. Không dùng link file, canvas, trang, section tổng, link ảnh tạm, link prototype hoặc frame gần giống. Không suy ra node từ thứ tự TC. `build_info.figma` chỉ là nguồn tra cứu.
- Khi chưa có thiết kế, không có quyền đọc, chỉ có giao diện hệ thống hoặc chưa xác định đúng frame, khai `figma_missing` là lý do cụ thể. Builder hiện ô vàng **Chưa có frame Figma** và ghi lý do trong ghi chú ô. Không điền link thay thế hoặc mô tả giao diện. Không gán Verified hoặc Lệch Figma cho dòng thiếu link.
- Với UI/UX mới, bỏ `expected`. Giữ điều kiện, tên hạng mục ngắn, thao tác đến trạng thái, bằng chứng APK và ghi chú lệch nếu có. Đưa mã Q-ID cần xác nhận vào `note`, nội dung câu hỏi vào `questions`. Cột F chỉ chứa liên kết **Mở Figma** hoặc trạng thái thiếu frame. Các lớp khác giữ nguyên expected bằng chữ.
- Khi nâng cấp spec cũ, giữ lại dữ liệu nguồn. Kiểm tra lại node đã lưu trong evidence trước khi điền URL, bổ sung lý do cho phần còn thiếu. Có thể giữ `expected` cũ trong JSON để truy vết, builder không hiển thị nó ở UI/UX. Bảo toàn mã Q-ID ở note và dùng `--carry-results`.
- Đọc lại XLSX và kiểm `cell.hyperlink.target` ở cột F theo từng Ref ID. So sánh file key và node-id với mapping, kiểm các dòng thiếu không có hyperlink. Báo số TC đã liên kết riêng với số frame đã đối chiếu. Link hợp lệ về cú pháp chưa chứng minh đúng thiết kế hay quyền truy cập.

## Phân loại lệch

| Loại | Ví dụ | Ghi vào đâu |
|---|---|---|
| Text | Tiêu đề, nhãn nút, thông báo khác chữ | TC lớp UI/UX (`Objects`) của màn, giữ link và ghi lệch vào `note` |
| Layout | Thứ tự / vị trí / có-không một object | TC lớp UI/UX (`Objects`) |
| Màu / Asset / Icon | Màu, icon, ảnh khác rõ rệt | TC lớp UI/UX (`Color` / `Images`) |
| Flow | Figma đi A→B→C, APK đi A→C | TC lớp Flow của màn |
| Thiếu màn trên APK | Figma có màn, APK không có | Không sinh TC. Câu hỏi Dev ("chưa làm hay bỏ?") |
| Thừa màn so với Figma | APK có màn Figma không có | Vẫn sinh TC theo APK, `confidence = "Chỉ APK"` |

`note` viết dạng `Lệch Figma: Figma ghi "…", APK là "…" — hỏi Designer/Dev bản nào chốt`. Không tự quyết bên nào đúng.

## Confidence sau khi đối chiếu

- Khớp → `Verified`
- Lệch → `Lệch Figma` + `note: "Lệch Figma: …"`
- Màn không có trong Figma / chưa đọc được Figma → `Chỉ APK`
