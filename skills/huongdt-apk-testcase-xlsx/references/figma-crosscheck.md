# Figma — lớp đối chiếu, không phải nguồn chuẩn

APK là nguồn chuẩn cho expected. Figma dùng để:
1. Lấy **danh sách object** cho TC lớp `UI/UX` khi chưa chạy được thiết bị
2. Phát hiện **lệch thiết kế**: ghi vào cột **Note/ Bug ID** của TC liên quan (`note`)
3. Đặt tên màn quen thuộc với team cho `screen`

## Đọc Figma

- Dùng Figma MCP: `get_metadata` (cấu trúc frame) → `get_design_context` / `get_screenshot` cho frame cần đối chiếu.
- Nếu tool Figma báo **chưa xác thực**: dừng phần Figma, báo người dùng bật Figma connector trong cài đặt connector của claude.ai (Claude không tự chạy OAuth). Phần còn lại vẫn chạy: mọi TC lấy `confidence = "Chỉ APK"`, `build_info.figma_checked = "Không — chưa authorize Figma"`.
- **Rate limit (429):** chờ ~60 giây rồi thử lại, tối đa 3 lần. Vẫn lỗi thì ghi rõ "Figma bị giới hạn lượt gọi". Đây là trường hợp khác với "không có link", cần nói riêng.
- **Cache:** lưu kết quả từng node vào `<work>/figma/<node-id>.md` (+ `.png` nếu có). Lần chạy sau, node chưa đổi thì đọc cache, không gọi lại.
- Chỉ đọc các frame tương ứng màn có trong APK. Không sinh TC cho màn chỉ có trong Figma; màn đó thành câu hỏi Dev ("chưa làm hay đã bỏ?").

## Ghép màn Figma ↔ APK

Ghép theo thứ tự ưu tiên:
1. Text trên frame khớp text trong `strings.tsv` hoặc snapshot
2. Tên frame gần tên Activity / Fragment
3. Vị trí trong flow (prototype link)

Ghi kết quả ghép vào `<work>/figma/mapping.md`: `frame name | node-id | Activity/snapshot | khớp?`.

## Phân loại lệch

| Loại | Ví dụ | Ghi vào đâu |
|---|---|---|
| Text | Tiêu đề, nhãn nút, thông báo khác chữ | TC lớp UI/UX (`Objects`) của màn: expected theo APK, `note` ghi lệch |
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
