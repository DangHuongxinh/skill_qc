# Mẫu báo cáo (lưu `results/<pw>_<YYYY-MM-DD>/BAO_CAO_<PW>.md`)

Ví dụ thật: `results/fs38_2026-11-02/BAO_CAO_FS38.md`.

```markdown
# Báo cáo test paywall <FS_xx> (<tên trên design>) — <DD/MM/YYYY>

- Máy: <model> (Android <x>, <WxH>, density <dpi>) — serial <serial>
- App: FlyNote <versionName> (<versionCode>), APK <tên file>
- Remote Config: bản <version> — <khoá>=<name>, product <originId> / offer <offerId>, vị trí <...>
- Tài khoản: <email test> (thẻ test)
- Spec: <file/URL>
- Ảnh bằng chứng: cùng thư mục, đánh số 01_, 02_…

## Kết quả theo 7 mục
| # | Mục | Kết quả |
|---|---|---|
| 0 | Hiện paywall đúng vị trí | ✅/⚠️ + sự kiện Firebase |
| 1 | UI, màu, kích thước | |
| 1 | Animation / Lottie | |
| 1 | Xoay ngang | |
| 1 | Dark mode | |
| 1 | Loading / mạng | |
| 2 | 5 ngôn ngữ | |
| 3 | CTA → bill Play | |
| 4 | Terms / Privacy | |
| 5 | Mua bằng tài khoản test | |
| 6 | Trial qua Play Billing Lab | |
| 7 | Huỷ gói | |

## Lỗi / điểm cần xác nhận
1. **<tiêu đề ngắn>** — mô tả, kỳ vọng theo spec, thực tế, ảnh `NN_...png`.

## Trạng thái máy sau test
Đã trả lại: … · Còn để nguyên: cấu hình Play Billing Lab (…), … · Gói: đã huỷ/hết hạn.
```
