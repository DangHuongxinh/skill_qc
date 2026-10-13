# Điểm gãy quyền & hành vi hệ điều hành theo phiên bản Android

Đọc khi module dính quyền: `permissions.runtime`, `permissions.special` hoặc `permissions.referenced_not_declared` trong `apk_facts.json`. Quyền `install_time` **không** cần TC quyền.

## Nguyên tắc tách TC theo version

- Dashboard có 3 nhóm môi trường: **Android 16**, **Android 14/15**, **Android 9/11/12/13**.
- Kết quả giống nhau trên mọi nhóm → viết **một** TC, QA chạy trên cả 3 cột kết quả.
- Hành vi khác nhau theo version → **tách TC** và ghi version cụ thể vào `precondition`.
- Nhóm `9/11/12/13` có điểm gãy ở **12** (API 31: báo thức chính xác, vị trí xấp xỉ) và **13** (API 33: quyền thông báo, media chi tiết).
  - Khi điểm gãy rơi vào giữa nhóm, ghi rõ trong `precondition`, ví dụ `Android 12 hoặc 13` / `Android 9 hoặc 11`.
  - Ghi `note`: "chạy ở cột 9/11/12/13 trên máy đúng version".

## Đặt TC ở đâu

| Loại | Sheet |
|---|---|
| Xin / cấp / từ chối / thu hồi quyền runtime và quyền đặc biệt | **Quyền hệ điều hành** |
| Hành vi OS đổi theo version mà không phải quyền (edge-to-edge, predictive back, giới hạn foreground service) | Cũng ở **Quyền hệ điều hành** (sheet này = "quyền & hành vi hệ điều hành") |
| Gián đoạn từ ngoài (cuộc gọi, kill tiến trình, đổi cấu hình) | **Gián đoạn** |
| Hệ quả lên một tính năng cụ thể (nhắc nhở lệch giờ vì chưa cấp báo thức chính xác) | Module của tính năng đó. Sheet Quyền chỉ test luồng xin quyền |

## Điểm gãy cần tách TC

| Quyền / API | Khác biệt theo version | TC riêng |
|---|---|---|
| `POST_NOTIFICATIONS` | ≤ 12: tự có quyền · 13+: phải xin | 13+: cho phép / từ chối (app không văng, không chặn vào app) · ≤ 12: KHÔNG hiện dialog quyền |
| Camera / Micro | 11+: có "Chỉ lần này" + tự thu hồi khi lâu không dùng | 11+: cấp một lần → thoát app, mở lại → hỏi lại |
| Ảnh / media | ≤ 12: `READ_EXTERNAL_STORAGE` · 13+: `READ_MEDIA_IMAGES/VIDEO` · 14+: chọn một phần ảnh | 14+: chỉ thấy ảnh được chọn; 13: cấp ảnh từ chối video |
| Vị trí | 10+: "Chỉ khi dùng app" · 12+: xấp xỉ / chính xác | Theo nhu cầu chính xác của tính năng |
| Báo thức chính xác (`SCHEDULE_EXACT_ALARM` / `USE_EXACT_ALARM`) | ≤ 11: không cần quyền · **12–13 (API 31–33): quyền đặc biệt, thường được cấp sẵn khi cài** · 14+: mặc định **bị từ chối** với app mới cài (trừ app khai báo `USE_EXACT_ALARM`) | (a) Android 9/11: đặt nhắc → đúng giờ, không hỏi quyền · (b) Android 12/13: thu hồi quyền trong Cài đặt → app hướng dẫn cấp lại · (c) Android 14/15 & 16 cài mới: đặt nhắc lần đầu → app dẫn tới màn "Báo thức & lời nhắc" hoặc nhắc lệch giờ (TBC nếu chưa rõ) |
| Foreground service | 14+: phải khai báo loại dịch vụ | 14+: tính năng chạy nền (sync, ghi âm) vẫn chạy, không văng |
| Edge-to-edge | 15+: app target 35+ bị ép tràn viền | Android 16 & 14/15: nội dung không bị thanh trạng thái / điều hướng che |
| Back dự đoán (predictive back) | 14+ (tuỳ chọn) · 16: mặc định với app target 36 | Android 16: vuốt Back ở editor/dialog không mất dữ liệu, đúng màn trước |
| Truy cập file (`CREATE_DOCUMENT` / thư mục riêng) | 10+: scoped storage | 9: kiểm nơi lưu file và quyền ghi (nếu app vẫn khai báo `WRITE_EXTERNAL_STORAGE` với maxSdk) |

## Mẫu TC quyền (sheet "Quyền hệ điều hành")

- Integration · `Xin quyền <X> — người dùng cho phép` → tính năng chạy tiếp
- Integration · `Không hiện dialog quyền trên OS cũ` (khi quyền chỉ có từ version mới)
- Flow · `Từ chối lần 2 (không hỏi lại)` → app dẫn tới Cài đặt (nếu dex có `APPLICATION_DETAILS_SETTINGS`) và quay lại đúng màn
- Edge case · `Xin quyền <X> — người dùng từ chối` → BẮT BUỘC không văng; tính năng báo cần quyền / có lối thay thế
- Edge case · `Thu hồi quyền trong Cài đặt khi app đang chạy` → quay lại app không văng, xin lại khi cần
