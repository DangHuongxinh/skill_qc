# Checklist 7 mục — cách đo và tiêu chí

Ký hiệu kết quả trong báo cáo: ✅ đạt · ⚠️ lỗi/cần xác nhận · ➖ không áp dụng (spec không yêu cầu) · ⏸ chưa test được (ghi lý do).
Mọi kết luận phải có bằng chứng: ảnh (đánh số), số đo, hoặc sự kiện Firebase.

## 1. UI, animation, loading, xoay, dark mode

**Element:** `python3 -I scripts/ui_dump.py <xml> --density <dpi>` liệt kê mọi ô chữ với bounds và kích thước dp. So từng dòng với spec theo thứ tự: hero → headline → sub → chip (số lượng, chữ, icon) → thẻ gói (tên, dòng mờ, giá, đơn vị) → tag khiên → CTA → dòng dưới CTA → legal → nút X.

**Màu/kích thước:** `python3 -I scripts/measure.py <png> --density <dpi> --pick NAME=x,y ... --height NAME=x,y0,y1` — lấy màu tại điểm, đo chiều cao vùng cùng màu (CTA, thẻ gói). So với spec (vd FS_38: nền #F6EFE6, CTA #FFB020 cao 56 dp, chữ CTA #1B2433, viền thẻ #1B2433 cao 83 dp, khiên #1E9E5A). Sai lệch ±1 dp, ±8 mỗi kênh màu do khử răng cưa là chấp nhận được. Vùng có màu gần nền (vd thẻ gói #EBE4DB trên nền #F6EFE6) phải đo với `--tol 5`, nếu không sẽ gộp cả nền; kết quả là phần ruột, cộng thêm viền (~1–1,5 dp mỗi cạnh) để so với spec.

**Nút X:** đo kích thước vùng hiển thị; node trợ năng "Đóng" < 48 dp → ghi chú khả dụng. Ghi thời điểm X xuất hiện (FS_38: trễ ~2 s).

**Animation/Lottie:** `bash scripts/anim_check.sh <serial> <outdir>` — chụp 4 khung, đếm pixel đổi ở vùng hero và phần dưới. Hero đổi + phần dưới 0 = đạt. Kiểm tra `settings get global animator_duration_scale`: = 0 thì Lottie đứng frame đầu (đúng "giảm chuyển động"); script tự bật 1 khi test và trả lại.

**Loading:** lần mở đầu sau cài mới (onboarding) chụp liên tục 0,3–2 s sau khi bấm. So với spec (thường: giữ bố cục, thẻ gói chỉ spinner, CTA xám "Loading billing"). Mất mạng: bật máy bay (`cmd connectivity airplane-mode enable`), mở paywall, theo dõi 20 s, ghi hành vi (cache giá / timeout bỏ qua paywall), rồi tắt máy bay. Billing đi qua Play Store, chặn mạng riêng app không ảnh hưởng.

**Xoay ngang:** `settings put system accelerometer_rotation 0; settings put system user_rotation 1` → chụp → trả lại. Paywall khoá dọc + spec không có ngang = ➖.

**Dark mode:** `cmd uimode night yes` → chụp → `no`. Paywall giữ sáng + spec không có bản tối = ➖.

## 2. Ngôn ngữ (EN, VI, ID, KO, JA)

`bash scripts/lang_capture.sh <serial> <outdir> en-US in-ID ko-KR ja-JP vi-VN` — đổi ngôn ngữ riêng của app, mở lại, mở paywall bằng icon Pro, chụp + dump. Chạy 2 lượt: trạng thái không trial và có trial (sau Billing Lab), vì câu trial dài hơn.
`ui_dump.py --flag` đánh dấu ô chữ chạm mép (≤ 20 px) hoặc có "…". Xem thêm ảnh: chữ chồng hero, xuống dòng xấu (vd tiếng Nhật để 1–2 ký tự đứng riêng dòng).
So chuỗi với bản dịch trong `<repo>/references/pw38-49_raw/pwNN.txt` (khối "Demo ngôn ngữ").
Lottie hero chỉ dịch cho ngôn ngữ trang design hỗ trợ; ngôn ngữ khác hiện tiếng Anh = đúng.

## 3. CTA → bill Google Play

Bấm CTA → chụp bill → đọc bằng uiautomator. Đối chiếu: tên gói (`[FlyNote]_Weekly Premium`…), giá đúng giá paywall, chu kỳ, dòng trial ("3 phút dùng thử miễn phí" ↔ trial 3 ngày) / offer, ngày bắt đầu tính phí. Paywall không trial ↔ bill không trial. Đóng bill bằng X → về paywall, CTA hết "Đang mở Google Play…".

## 4. Terms / Privacy

Bấm dòng legal → bottom sheet 2 tab + nội dung (so với spec "Terms & policies"). Bấm từng link → ghi URL ban đầu (logcat) và URL cuối (ảnh thanh địa chỉ Chrome), tiêu đề trang phải là Eco Mobile + FlyNote. Back → về paywall.

## 5. Mua bằng tài khoản test

Điều kiện bấm "Đăng ký": bill hiện "Thẻ thử nghiệm, luôn phê duyệt". Sau mua: sự kiện `FS_xx Purchased` + `IAP_Success`; paywall đóng; Main không còn `ivVip` (PRO) và banner quảng cáo; menu trái hiện "FlyNote – Thành viên Premium".

## 6. Trial / offer

Tài khoản không đủ điều kiện → Play Billing Lab (`references/play-billing.md`). Sau khi áp dụng: mở lại paywall → trạng thái trial đúng spec (thẻ "3-day free trial", tag "No commitment", CTA "Try for free", dòng "Free for 3 days, then …"). Bill phải ghi trial.

## 7. Huỷ gói

`references/play-billing.md`. Sau khi hết hạn (gói tuần test = 5 phút): mở lại app → có lại PRO + quảng cáo.
