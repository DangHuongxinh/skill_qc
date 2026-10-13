# Figma — lớp đối chiếu, không phải nguồn chuẩn

APK là nguồn chuẩn cho expected. Figma dùng để:
1. Lấy **danh sách object** cho TC `[GUI]` khi chưa chạy được thiết bị
2. Phát hiện **lệch thiết kế**: ghi vào sheet `Gap Figma-APK`
3. Đặt tên màn quen thuộc với team cho `Test Objects`

## Đọc Figma

- Dùng Figma MCP: `get_metadata` (cấu trúc frame) → `get_design_context` / `get_screenshot` cho frame cần đối chiếu.
- Nếu tool Figma báo **chưa xác thực**: dừng phần Figma, báo người dùng bật Figma connector trong cài đặt connector của claude.ai (Claude không tự chạy OAuth). Phần còn lại vẫn chạy: mọi TC lấy `confidence = "Chỉ APK"`, `build_info.figma_checked = "Không — chưa authorize Figma"`.
- **Rate limit (429):** chờ ~60 giây rồi thử lại, tối đa 3 lần. Vẫn lỗi thì ghi rõ "Figma bị giới hạn lượt gọi". Đây là trường hợp khác với "không có link", cần nói riêng.
- **Cache:** lưu kết quả từng node vào `<work>/figma/<node-id>.md` (+ `.png` nếu có). Lần chạy sau, node chưa đổi thì đọc cache, không gọi lại.
- Chỉ đọc các frame tương ứng màn có trong APK. Không sinh TC cho màn chỉ có trong Figma; màn đó vào Gap với loại "Thiếu màn trên APK".

## Ghép màn Figma ↔ APK

Ghép theo thứ tự ưu tiên:
1. Text trên frame khớp text trong `strings.tsv` hoặc snapshot
2. Tên frame gần tên Activity / Fragment
3. Vị trí trong flow (prototype link)

Ghi kết quả ghép vào `<work>/figma/mapping.md`: `frame name | node-id | Activity/snapshot | khớp?`.

## Phân loại lệch (cột "Loại lệch")

| Loại | Ví dụ | TC bị ảnh hưởng |
|---|---|---|
| Text | Tiêu đề, nhãn nút, thông báo khác chữ | GUI của màn đó: expected theo APK + dòng "Figma ghi …" |
| Layout | Thứ tự / vị trí / có-không một object | GUI |
| Flow | Figma đi A→B→C, APK đi A→C | FLOW |
| Thiếu màn trên APK | Figma có màn, APK không có | Không sinh TC. Gap + câu hỏi Dev ("chưa làm hay bỏ?") |
| Thừa màn so với Figma | APK có màn Figma không có | Vẫn sinh TC theo APK, `confidence = "Chỉ APK"` |
| Asset/Icon | Icon, ảnh, màu khác rõ rệt | GUI |

Gap nào cũng ghi `refs` (TC liên quan) và `suggestion` (hỏi Designer hay hỏi Dev). Không tự quyết bên nào đúng.

## Confidence sau khi đối chiếu

- Khớp → `Verified`
- Lệch → `Lệch Figma` + `note: "Lệch Figma: … (Gap #n)"`
- Màn không có trong Figma / chưa đọc được Figma → `Chỉ APK`
