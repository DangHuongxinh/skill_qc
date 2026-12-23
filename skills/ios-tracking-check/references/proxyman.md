# Kết nối iPhone với Proxyman

Gửi người dùng đúng phần đang thiếu, không gửi cả trang. Người dùng tự thao tác; không sửa cấu hình Proxyman thay họ.

## Lần đầu trên một iPhone

1. Mở Proxyman trên Mac. iPhone và Mac dùng **cùng một Wi-Fi**.
2. iPhone: **Cài đặt → Wi-Fi → chữ (i) cạnh tên mạng → Định cấu hình proxy (Configure Proxy) → Thủ công (Manual)**. Máy chủ (Server) = IP máy Mac, Cổng (Port) = 9090. Lệnh `--check` in sẵn IP.
3. iPhone mở Safari, vào `http://proxy.man/ssl`, tải hồ sơ chứng chỉ (người dùng tự quyết định cài).
4. **Cài đặt → Cài đặt chung → VPN & Quản lý thiết bị** → chọn hồ sơ Proxyman → Cài đặt.
5. **Cài đặt → Cài đặt chung → Giới thiệu → Cài đặt tin cậy chứng nhận** → bật Proxyman. Thiếu bước này thì có request nhưng không đọc được nội dung.
6. Trên Mac, bật SSL Proxying cho `app-analytics-services.com` và `app-analytics-services-att.com`: bấm chuột phải vào domain → **Enable SSL Proxying**. Bản miễn phí giới hạn số domain, nên ưu tiên hai domain này.

## Tra lỗi theo kết quả `--check`

| Kết quả | Việc cần làm |
|---|---|
| Proxyman chưa mở | Mở Proxyman |
| Chưa có request Firebase nào | Bước 2. Mở app, bấm vài màn, đưa app ra nền 10 giây |
| Có request nhưng không đọc được event | Bước 5 và 6. Hoặc app đang mở không phải Noirify |
| Mốc mới nhất quá cũ | IP máy Mac đã đổi, hoặc iPhone đổi Wi-Fi/dùng 4G: làm lại bước 2 |
| Có event nhưng sai bản (Staging hay TF/Prod) | Người dùng mở nhầm app |

Test xong, nhắc người dùng chuyển proxy trên iPhone về **Tắt (Off)**. Để nguyên mà tắt Mac thì iPhone mất mạng.
