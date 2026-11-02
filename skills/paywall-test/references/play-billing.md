# Google Play: mua test, trial/offer, huỷ gói

## Tài khoản
- `ecomobiletest1@gmail.com`, `ecomobiletest2@gmail.com` — license tester, bill hiện "Thẻ thử nghiệm, luôn phê duyệt".
- Mật khẩu do người dùng giữ. Claude không nhập mật khẩu Google; máy chưa đăng nhập → nhờ người dùng.
- Kiểm tra tài khoản đang dùng: `adb shell dumpsys account | grep -oiE 'ecomobiletest[0-9]@gmail.com' | sort -u`.

## Thời gian gói test (license testing)
| Gói thật | Gói test |
|---|---|
| tuần | 5 phút |
| tháng | 5 phút |
| năm | 30 phút |
| trial 3 ngày | 3 phút |

## Bật trial / ưu đãi người mới — Play Billing Lab
App `com.google.android.apps.play.billingtestcompanion`:
1. Mở app → "Tiếp tục bằng tên …" (đúng tài khoản test đang dùng).
2. "Chế độ cài đặt cấu hình" → **Chỉnh sửa** (cấu hình có hạn dùng; hết hạn thì sửa lại).
3. Quốc gia/khu vực = quốc gia đang test (VN).
4. Tick **"Thử bản dùng thử miễn phí hoặc ưu đãi cho người dùng mới"** → **Áp dụng** → thấy "Đã lưu chế độ cài đặt cấu hình".
5. Muốn bỏ trial/offer: bỏ tick → Áp dụng.
Sau khi đổi: force-stop FlyNote rồi mở lại paywall.

## Huỷ gói
Đường tay: Play Store → Bạn → avatar → Thanh toán và gói thuê bao → Gói thuê bao → gói đang hoạt động → Huỷ.
Đường nhanh (cùng đích): `adb shell am start -a android.intent.action.VIEW -d "https://play.google.com/store/account/subscriptions?sku=<originId>&package=com.eco.note" com.android.vending`
→ "Hủy gói thuê bao" → màn lý do/xác nhận → "Hủy gói thuê bao" → thấy "Đã hủy – … hết hạn vào …".
Chờ qua giờ hết hạn, force-stop + mở lại FlyNote để kiểm tra về bản miễn phí.
