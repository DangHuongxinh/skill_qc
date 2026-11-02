---
name: paywall-test
description: Test một paywall FlyNote (FS_xx / PW xx) trên máy Android thật sau khi QA đã set Remote Config — cài APK, đọc file Remote Config để xác định paywall đang gắn ở vị trí nào, mở paywall đúng vị trí, rồi chạy đủ checklist 7 mục (UI/màu/kích thước/animation/loading/xoay/dark mode, 5 ngôn ngữ, bill Google Play đúng gói-trial-offer, link Terms/Privacy, mua bằng tài khoản test + kiểm tra unlock/ẩn ads, trial qua Play Billing Lab, huỷ gói) và xuất báo cáo kèm ảnh. Dùng skill này mỗi khi người dùng nói kiểu "test pw 38", "test paywall FS_40 ở icon pro", "đã set remote config cho PW xx, test giúp", "check paywall onboarding", "test IAP / mua gói / trial / offer trên máy thật", "so paywall với design", kể cả khi họ chỉ gửi file APK + file remote config + tên paywall mà không nói rõ chữ "skill".
---

# Test paywall FlyNote trên máy thật

Skill này đóng gói quy trình QA đã chạy thật với FS_38 ngày 02/11/2026 (báo cáo mẫu: `results/fs38_2026-11-02/BAO_CAO_FS38.md`). Mục tiêu: người dùng chỉ cần đưa 3 thứ, Claude tự cài, tự mở đúng paywall, test đủ checklist và trả báo cáo.

## 1. Input — hỏi đủ trước khi chạm vào máy

Cần đủ 3 input bắt buộc. Thiếu cái nào thì hỏi đúng cái đó (một câu, liệt kê cái còn thiếu), đừng đoán:

| Input | Ví dụ | Dùng để |
|---|---|---|
| **File APK** dev build | `~/Downloads/flynote_1.12.9_442.apk` | cài lên máy, ghi version vào báo cáo |
| **File Remote Config hiện tại** (JSON export từ Firebase) | `~/Downloads/remote_config_note_- android_2067.json` | biết paywall đang gắn ở khoá nào, product id, offer, cấu hình CTA |
| **Paywall + vị trí cần test** | "FS_38 ở Onboarding và icon Pro Main" | mở đúng chỗ, so đúng spec |

Tuỳ chọn (có mặc định): serial máy (máy đầu tiên của `adb devices`), quốc gia (VN), nguồn spec (xem mục 3).

Người dùng hay gọi "PW 38", "OB 38", "pw OB 38" — tên thật trong Remote Config là **`FS_38`** (dev chốt 02/11: paywall đặt tên `FS_xx`, không phải `OB_xx`). Nếu file RC còn để `"name":"OB_xx"` ở `paywall_onboarding` thì app **bỏ qua cả luồng onboarding** (đã gặp 02/11) — báo người dùng đổi tên trước khi test, đừng mất thời gian tìm cách khác.

## 2. Chuẩn bị máy

```bash
S=<serial>; K=.claude/skills/paywall-test/scripts
bash $K/preflight.sh $S <APK>          # kiểm tra máy, tài khoản test, lưu trạng thái gốc vào /tmp... (in ra đường dẫn)
bash $K/install_apk.sh $S <APK>        # adb install -r, in versionName/versionCode
python3 -I $K/rc_lookup.py <RC.json> --pw FS_38 --country VN
```

- `preflight.sh` in tài khoản Google đang đăng nhập. Phải là tài khoản test (`ecomobiletest1@gmail.com` / `ecomobiletest2@gmail.com`). **Claude không tự nhập mật khẩu Google** dù người dùng có đưa: nếu máy chưa đăng nhập tài khoản test, dừng lại nhờ người dùng tự đăng nhập. Không ghi mật khẩu vào file, báo cáo hay memory.
- `preflight.sh` lưu file trạng thái gốc (tỉ lệ animation, night mode, xoay, máy bay, ngôn ngữ hệ thống, ngôn ngữ app). Cuối buổi chạy `restore.sh` với file đó.
- `rc_lookup.py` cho biết: paywall nằm ở những khoá nào với điều kiện quốc gia đã chọn, product id/offer, `onboarding_name` hiệu lực, và cảnh báo (tên `OB_`, khoá cùng nghĩa trỏ paywall khác…). Đối chiếu vị trí người dùng yêu cầu với khoá RC qua `references/locations.md`. Vị trí người dùng nói mà RC chưa gắn paywall đó → báo ngay, không test.

## 3. Spec để so

Thứ tự ưu tiên:
1. Trong repo (thư mục `references/` ở GỐC repo, không phải thư mục references của skill): `<repo>/references/pw38-49_raw/pwNN.txt` (nguyên văn trang design, đủ 7 ngôn ngữ) + `<repo>/references/PW38-49_spec.md` (tóm tắt + điểm lệch đã biết) + ảnh `<repo>/references/pw38-49_raw/img/`.
2. Trang design `https://kai29.vercel.app/flynote/<mẻ>/pwNN/` (cần người dùng đăng nhập Google trong Browser pane; đọc bằng get_page_text, chữ render bằng JS).
3. Không có spec → hỏi người dùng link design/Figma.

Số PW trên trang design trùng số FS trong RC (PW 38 ↔ FS_38). Lưu ý: số Figma có thể lệch (xem spec mục 3).

## 4. Mở paywall đúng vị trí

Bật log Firebase trước để biết chắc paywall nào hiện: `bash $K/fa_log.sh $S on`, sau mỗi thao tác `bash $K/fa_log.sh $S dump` (in sự kiện `FS_xx` với `pw_location_view`, `view_action`, `pw_product_id`).

- **Onboarding:** `bash $K/fresh_launch.sh $S` (xoá dữ liệu app + mở khi CÓ mạng để app tải RC thật) → onboarding (`onboarding_name`, VN đang là ob_3) → bấm CTA onboarding → paywall. `tools/show_onboarding.sh` CẮT mạng nên app dùng RC mặc định trong APK — chỉ dùng khi người dùng muốn test RC mặc định, không dùng để test RC mới set.
- **Icon Pro ở Main:** `bash $K/open_paywall.sh $S iconpro` (bấm `ivVip`, thử lại tới khi vào `PaywallActivity`).
- **Vị trí khác:** xem `references/locations.md`; luồng cụ thể có sẵn trong bộ test repo — `grep -rn 'assert_shown(monitor, "<PW>", "<location>"' tests/` để thấy bước dẫn tới.

Xác nhận đúng paywall bằng sự kiện `FS_xx … view_action=Scr_Show, pw_location_view=<vị trí>` rồi mới test.

## 5. Checklist — chạy đủ, ghi bằng chứng cho từng mục

Chi tiết cách đo và tiêu chí từng mục: `references/checklist.md`. Tóm tắt:

1. **UI** — so từng element với spec (chữ, thứ tự, chip, thẻ gói, tag khiên, CTA, dòng dưới CTA, legal); đo màu và kích thước bằng `measure.py`; `ui_dump.py` cho chữ/khung. **Animation/Lottie** bằng `anim_check.sh` (máy QA hay để tỉ lệ animation = 0 → Lottie đứng frame đầu, đó là hành vi "giảm chuyển động", không phải lỗi; bật 1 để test rồi trả). **Loading** lần mở đầu sau cài (chụp liên tiếp 0,3–2 s), **mất mạng**, **xoay ngang**, **dark mode**.
2. **Ngôn ngữ** EN / VI / ID / KO / JA, cả trạng thái không trial và có trial: `lang_capture.sh` + `ui_dump.py --flag` (tràn mép, dấu "…", chồng chữ). Lottie hero chỉ đổi theo các ngôn ngữ trang design hỗ trợ cho PW đó; ngôn ngữ ngoài danh sách (vd tiếng Việt) hiện bản tiếng Anh là **đúng**, không báo lỗi.
3. **CTA → bill Google Play** phải khớp paywall: tên gói, giá, chu kỳ, trial/offer. Gói test rút ngắn thời gian (tuần = 5 phút, trial 3 ngày = 3 phút) — bình thường. Đóng bill → paywall về trạng thái bình thường.
4. **Terms / Privacy**: cả 2 link mở trang của Eco Mobile, đúng tên app FlyNote (ghi URL cuối cùng, kể cả chuyển hướng).
5. **Mua** bằng tài khoản test → paywall đóng, mất icon PRO + quảng cáo, menu hiện "Thành viên Premium", sự kiện `Purchased` + `IAP_Success`.
6. **Trial/offer** khi tài khoản không đủ điều kiện: Play Billing Lab (`references/play-billing.md`).
7. **Huỷ gói** vừa mua, chờ hết hạn, kiểm tra app về bản miễn phí.

Mua hàng: chỉ bấm "Đăng ký" khi bill hiện **"Thẻ thử nghiệm, luôn phê duyệt"** (Test card, always approves) và dòng "Đây là gói thuê bao thử nghiệm… không bị tính phí". Thấy thẻ thật hoặc phương thức khác → dừng, hỏi người dùng. Đây là ràng buộc an toàn, không phải tuỳ chọn.

## 6. Khi vướng — báo ngay

Người dùng muốn được báo ngay khi có vấn đề để họ hỗ trợ (đổi RC, hỏi dev), không muốn Claude loay hoay đoán. Dừng và báo (kèm bằng chứng: sự kiện Firebase, ảnh, giá trị RC) khi: paywall không hiện / hiện paywall khác; RC chưa gắn đúng vị trí; tài khoản chưa đăng nhập; bill không phải thẻ test; app crash; trạng thái máy bị đổi ngoài ý muốn.

## 7. Dọn dẹp và báo cáo

- `bash $K/restore.sh $S <file-trạng-thái>` — trả animation, night mode, xoay, máy bay, ngôn ngữ app, tắt log. Script so lại **ngôn ngữ hệ thống**: trên Samsung, xoá ngôn ngữ riêng của app có thể đẩy ngôn ngữ khác lên đầu danh sách hệ thống (gặp 02/11: ja-JP lên đầu). Nếu lệch, script không tự sửa — báo người dùng vào Cài đặt → Quản lý chung → Ngôn ngữ kéo ngôn ngữ cũ lên đầu.
- Để nguyên cấu hình Play Billing Lab nhưng ghi rõ trong báo cáo (đang bật trial/ưu đãi hay không).
- Báo cáo theo `references/report-template.md`, lưu `results/<pw>_<YYYY-MM-DD>/BAO_CAO_<PW>.md` + ảnh đánh số. Không commit/push khi người dùng chưa bảo — đây là tài liệu nội bộ.
- Tin nhắn cuối cho người dùng: kết quả từng mục (đạt / lỗi / không áp dụng), danh sách lỗi cần xác nhận, trạng thái máy còn để nguyên.

## Mẹo kỹ thuật đã trả giá để biết

- Shell mặc định là zsh: biến chứa lệnh (`A="adb -s $S shell"`) không tách từ → luôn chạy script bằng `bash`. `adb shell` nuốt stdin của heredoc → script để `exec </dev/null` ở đầu.
- App bản release không debuggable (`run-as` không được) → không đọc được RC trên máy; dùng log Firebase (`fa_log.sh`).
- Paywall dựng bằng Compose: `uiautomator` chỉ có ô chữ, không có khung nút → đo nút/thẻ/màu trên ảnh bằng `measure.py`. dp = px × 160 / density (lấy từ `wm density`, ưu tiên Override).
- Nút X paywall hiện trễ ~2 s; bấm X ngay sau khi mở sẽ trượt.
- Mở lại app (force-stop + mở) hay bị chen quảng cáo app-open (`AdActivity`) — `open_paywall.sh` tự Back thoát.
- Đặt ngôn ngữ riêng cho app bằng một ngôn ngữ CHƯA có trong danh sách hệ thống (vd ja-JP) có thể khiến Samsung thêm nó lên đầu danh sách ngôn ngữ hệ thống (gặp 02/11, chưa tái hiện lại được) → luôn chạy `restore.sh` để phát hiện.
- Script chạy từ gốc repo: `K=.claude/skills/paywall-test/scripts`.
- Bill Play: lần bấm "Đăng ký" đầu đôi khi chỉ mở rộng sheet — bấm lại.
- Mở trang quản lý gói thẳng bằng deep link `https://play.google.com/store/account/subscriptions?sku=<originId>&package=com.eco.note` (cùng đích với đường Play Store → Bạn → avatar → Thanh toán và gói thuê bao).
- Lần mở paywall thứ 2 trở đi Play đã cache giá → tắt mạng vẫn `Load_Success`; trạng thái "chưa tải billing" thật chỉ thấy ở lần mở đầu sau cài.
