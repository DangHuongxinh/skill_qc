# Self-review — soát trước khi build file

Chạy **sau** khi `validate_spec.py` đã hết ERROR. Validator chỉ bắt lỗi cấu trúc; checklist này bắt lỗi nội dung. Tốt nhất giao cho một subagent mới, không có ngữ cảnh lúc viết, đọc spec + `apk_facts.md` + `rc_matrix.md` và chấm theo 6 trục. Tối đa 3 vòng sửa → soát. Sau 3 vòng vẫn chưa đạt thì dừng, liệt kê phần còn lại trong báo cáo cuối với nhãn "Cần người xem".

## 6 trục và mức độ

**1. Phủ nguồn (thay cho "phủ AC", vì không có PO)**
- Activity/màn người dùng thấy được mà không có TC nào → **Nghiêm trọng**
- Key RC không thuộc module nào và không có TC hay câu hỏi → **Cao**
- Widget / shortcut / deeplink / service người dùng thấy được (QS tile, nhắc nhở) mà thiếu TC → **Cao**
- Quyền nguy hiểm thiếu TC từ chối → **Cao**
- Điểm chạm IAP (paywall) không có trong sheet IAP → **Trung bình**

**2. Bằng chứng (thay cho "truy vết")**
- Expected nêu text, giới hạn, event hoặc giá trị không có trong `evidence` và không tìm thấy trong apk/rc → **Cao**. Đây là dấu hiệu bịa: sửa thành TBC hoặc tìm bằng chứng.
- TC thiếu `evidence` → **Trung bình**
- Tick ✓ ở Coverage mà không có lý do trong `rationale` → **Thấp**

**3. Đủ loại test**
- Module thiếu luồng chính → **Cao**
- Luồng rủi ro (xoá, khoá, thanh toán, sync, xuất file) thiếu negative/edge → **Cao**
- Thiếu biên cho field có giới hạn · thiếu chuyển trạng thái (nền/kill/xoay) · thiếu TC theo version cho quyền có điểm gãy → **Trung bình**
- Thiếu trạng thái UI/UX (rỗng/loading/lỗi) đã thấy trên thiết bị → **Trung bình**
- Màn khai `layers_na` mà lý do không thuyết phục (lớp đó thật ra có case: ví dụ màn có nút mà khai Function N/A, màn có input mà khai Edge case N/A) → **Cao**
- TC đặt sai lớp (ví dụ kiểm hiển thị nhưng nằm ở Function, kiểm mất mạng nhưng nằm ở Function thay vì Edge case) → **Trung bình**

**4. Chất lượng từng TC**
- Expected mơ hồ / không assert được → **Trung bình**
- Hai TC trùng hoàn toàn, hoặc khác input mà expected giống → gộp (**Trung bình**)
- Bước không tái lập được (thiếu dữ liệu, thiếu trạng thái đầu) → **Trung bình**
- Priority sai với rủi ro (mất dữ liệu / lộ nội dung khoá mà để Thấp) → **Cao**
- TBC thiếu phần BẮT BUỘC dù có bất biến rõ ràng → **Thấp**

**5. Rủi ro, oracle, độ phủ (ISTQB — `istqb-criteria.md`)**
- Rủi ro mất dữ liệu / riêng tư / tiền của epic không có trong `risks[]` → **Nghiêm trọng**
- `oracle` khai cho qua: `Spec` mà evidence không có tài liệu, `Bản trước` không ghi version, `Bất biến` cho điều không phải bất biến → **Cao**
- `na` / `accept` với lý do không thật (item chạy được mà khai không khả thi) → **Cao**
- Item trỏ tới TC không thật sự phủ nó (đọc Steps của TC để đối chiếu, ít nhất 10 item) → **Cao**
- Chức năng có trạng thái, có giới hạn, có tổ hợp điều kiện hoặc có dữ liệu người dùng mà không có model → **Cao**
- Chấm likelihood/impact không có lý do, hoặc mọi rủi ro cùng một mức → **Trung bình**
- TC không đạt một trong 9 tiêu chí (Đúng đắn, Khả thi, Cần thiết, Dễ hiểu, Truy vết, Nhất quán, Chính xác, Đầy đủ, Ngắn gọn) → **Trung bình**
- Thiếu `postcondition` khi TC đổi môi trường → **Trung bình**

- Mục mobile gắn vào TC không thật sự tạo ra tình huống đó (TC mất mạng gắn NET-1), hoặc `na`/`accept` cho qua dù app có tính năng → **Cao**
- `device_portfolio` có tỉ lệ người dùng không rõ nguồn → **Cao**; thiếu máy RAM thấp, màn lớn/gập mà không nêu → **Trung bình**

**6. Định dạng**
- UI/UX có URL frame thật cho từng trạng thái, mở được từ ô F. Không dùng link trang chung, mô tả UI hoặc URL thuần trong ô. Thiếu đích phải có lý do. Soát Ref ID và Q-ID sau khi build, kể cả khi chuyển kết quả cũ.
- ID trùng hoặc cấp lại số của TC đã xoá (bộ đã giao được phép nhảy số), tên màn không rõ loại (màn / dialog / chức năng), trộn ngôn ngữ trong ô, E2E không phải tiếng Anh → **Thấp**
- Cột kết quả bị điền sẵn → **Thấp**

## Kết luận

- **Chưa đạt:** có ≥ 1 Nghiêm trọng, hoặc nhiều Cao → sửa rồi soát lại
- **Cần sửa:** còn Cao/Trung bình đáng kể → sửa rồi soát lại
- **Đạt:** chỉ còn vài Thấp → build

Ghi kết quả vào `<work>/review-report.md`:
- Bảng tổng: verdict · số TC · số TBC · số TC Lệch Figma · số lớp khai N/A · findings theo mức
- Bảng findings: `# | TC | Trục | Mức độ | Vấn đề (trích nguyên văn) | Gợi ý sửa`
