# Đổi trạng thái sang Passed trên Google Slides

File này cả team dùng chung và mỗi phím gõ được lưu ngay, nên mục tiêu là: chỉ cột trạng thái đổi, và phát hiện sai sau từng ô chứ không phải cuối buổi.

## Chuẩn bị

1. Mở link trong trình duyệt tích hợp. Cần đăng nhập thì để người dùng tự đăng nhập; không dùng tài khoản Google khác đang có sẵn, không đăng xuất.
2. Dán `scripts/slides_helper.js` vào `javascript_tool`.
3. Chụp 1 screenshot, lấy bề rộng khung toạ độ mà kết quả ghi (VD `1059x1038`) rồi đặt `__trk.FRAME_W = 1059`. Bỏ bước này thì click lệch cột vì ảnh bị thu nhỏ so với trang.
4. `await __trk.snapshot()` để có bản gốc so sánh.
5. `await __trk.scan([116, 117])` để lấy id slide và toạ độ từng ô New, Pending hoặc TRỐNG. Toạ độ x là `?` khi cả slide không có ô trạng thái nào làm mẫu: chụp ảnh để tự xác định cột. Đối chiếu tên event với danh sách cần đổi trước khi sửa.

## Mẫu thao tác (một `browser_batch`)

Mỗi slide:

```
javascript_tool  await __trk.go('<id>')
left_click       ô đầu tiên
wait 1           
double_click     ô đầu tiên      → key Backspace → type "Passed"
javascript_tool  await __trk.chk('<id>', 1)
double_click     ô kế tiếp       → key Backspace → type "Passed"
javascript_tool  await __trk.chk('<id>', 2)
...
```

- **Click trước, chờ 1 giây, rồi mới double-click** ở ô đầu mỗi slide. Bỏ chờ thì các click dính nhau thành kéo chọn nhiều ô, và Backspace xoá cả cột tên event. Việc này đã xảy ra thật.
- **Ô có chữ: Backspace trước khi gõ.** Gõ thẳng sẽ ra "PassedPending".
- **Ô TRỐNG: click một lần rồi gõ, không double-click và không Backspace.** Không có chữ để chọn nên double-click có thể bôi cả ô. Chưa thử thực tế với ô trống, nên làm riêng một ô rồi `chk` và chụp ảnh trước khi làm tiếp.
- **`go` nằm trong cùng batch với các click.** Người dùng có thể đã tự chuyển slide giữa hai lần gọi.
- Batch đầu tiên của buổi: dừng ở double-click và chụp ảnh, xem đúng một chữ "Pending" được bôi rồi hãy sửa.
- Không gửi song song nhiều batch sửa: batch trước lỗi thì batch sau vẫn chạy tiếp.
- Khoảng 15 ô mỗi batch là vừa.
- Giữ nguyên nền vàng và chữ ở cột 1, 2.

## Khi `chk` báo lỗi

Dừng sửa, chụp ảnh xem, rồi `cmd+z` từng ít một tới khi `await __trk.diff()` khớp bản gốc (trừ các ô đã đổi đúng). Kể lại với người dùng là đã có lỗi và đã khôi phục, vì người khác trong team có thể đã thấy.

## Kết thúc

Chờ khoảng 6 giây cho file lưu, rồi `await __trk.diff()`. Chỉ báo xong khi `so_o_doi` đúng bằng số ô định đổi và `chi_doi_sang_Passed` là true.
