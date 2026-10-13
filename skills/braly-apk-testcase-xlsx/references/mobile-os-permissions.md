# Điểm gãy quyền theo phiên bản Android

Đọc khi module dính quyền nguy hiểm (`permission_notes` trong apk_facts). Dashboard có 3 nhóm môi trường: **Android 16**, **Android 14/15**, **Android 9/11/12/13**. Một TC có kết quả giống nhau trên mọi nhóm thì chỉ viết **một** TC, QA chạy trên cả 3 cột kết quả. Chỉ **tách TC** khi hành vi khác nhau theo version, và ghi version vào `precondition`.

## Điểm gãy cần tách TC

| Quyền / API | Khác biệt theo version | TC riêng |
|---|---|---|
| `POST_NOTIFICATIONS` | ≤ 12: tự có quyền · 13+: phải xin | 13+: cho phép / từ chối (app không văng, không chặn vào app) · ≤ 12: KHÔNG hiện dialog quyền |
| Camera / Micro | 11+: có "Chỉ lần này" + tự thu hồi khi lâu không dùng | 11+: cấp một lần → thoát app, mở lại → hỏi lại |
| Ảnh / media | ≤ 12: `READ_EXTERNAL_STORAGE` · 13+: `READ_MEDIA_IMAGES/VIDEO` · 14+: chọn một phần ảnh | 14+: chỉ thấy ảnh được chọn; 13: cấp ảnh từ chối video |
| Vị trí | 10+: "Chỉ khi dùng app" · 12+: xấp xỉ / chính xác | Theo nhu cầu chính xác của tính năng |
| Báo thức chính xác (`SCHEDULE_EXACT_ALARM`) | 12+: cần quyền đặc biệt · 14+: mặc định bị từ chối với app mới cài | 14+/16: nhắc nhở đúng giờ khi chưa cấp quyền → app hướng dẫn mở cài đặt hoặc nhắc lệch giờ (TBC nếu chưa rõ) |
| Foreground service | 14+: phải khai báo loại dịch vụ | 14+: tính năng chạy nền (sync, ghi âm) vẫn chạy, không văng |
| Edge-to-edge | 15+: app target 35+ bị ép tràn viền | Android 16 & 14/15: nội dung không bị thanh trạng thái / điều hướng che |
| Back dự đoán (predictive back) | 14+ (tuỳ chọn) · 16: mặc định với app target 36 | Android 16: vuốt Back ở editor/dialog không mất dữ liệu, đúng màn trước |
| Truy cập file (`CREATE_DOCUMENT` / thư mục riêng) | 10+: scoped storage | 9: kiểm nơi lưu file và quyền ghi (nếu app vẫn khai báo `WRITE_EXTERNAL_STORAGE` với maxSdk) |

## Mẫu TC quyền (sheet "Quyền hệ điều hành")

- `[PERMISSION] Xin quyền <X> — người dùng cho phép` → tính năng chạy tiếp
- `[PERMISSION] Xin quyền <X> — người dùng từ chối` → BẮT BUỘC không văng; tính năng báo cần quyền / có lối thay thế
- `[PERMISSION] Từ chối lần 2 (không hỏi lại)` → app dẫn tới Cài đặt (nếu dex có `APPLICATION_DETAILS_SETTINGS`)
- `[EDGE] Thu hồi quyền trong Cài đặt khi app đang chạy` → quay lại app không văng, xin lại khi cần
- `[PERMISSION] Không hiện dialog quyền trên OS cũ` (khi quyền chỉ có từ version mới)
