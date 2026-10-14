# Remote Config — mỗi key là một nhánh cần test

```bash
python scripts/parse_remote_config.py <remote_config.json> <work>/rc --apk-facts <work>/apk/apk_facts.json
```
Script nhận file template của Firebase (Console → Remote Config → menu ⋮ → *Download current config file*) hoặc JSON phẳng `{key: value}`. Kết quả:
- `rc_matrix.md`: bảng key × kiểu × server default × variant theo điều kiện × APK default × code có dùng không
  - Cột "Nhóm" là parameterGroup đặt trên Firebase, không phải module của app.
- `rc_matrix.json`, cấu trúc:
  ```
  { "version": {...} | null, "conditions": [{name, expression}],
    "parameters": [ { "key", "group", "type": BOOLEAN|NUMBER|STRING|JSON|…, "server_default",
                      "conditional": {"<condition>": value}, "description", "apk_default",
                      "in_apk_defaults": bool, "in_dex": bool|null, "hints": [..] } ],
    "only_in_apk_defaults": [key…], "findings": ["…"] }
  ```
- `findings`: các điểm lệch, mỗi điểm thành TC hoặc câu hỏi Dev

## Nguyên tắc

1. **Mỗi key RC thuộc về ít nhất một module.** Gán key cho module có màn bị ảnh hưởng (ví dụ `paywall_button_share_pdf` → Export PDF & Share). Key không xác định được ảnh hưởng → câu hỏi Dev.
2. **Expected theo giá trị đang chạy.** Giá trị server hiện tại là kịch bản chính. APK default là kịch bản "fetch lỗi / offline lần đầu".
3. **Ép giá trị để test nhánh khác:**
   - Ưu tiên tạo **condition test** trên Firebase cho thiết bị test (Dev/PO làm, không làm thay).
   - Hoặc dùng bản debug có màn override.
   - Ghi cách ép vào `rc_setup` (`enable_grid_view = true`). Không ép được thì `automatable = Partial`.
4. **Fetch lỗi:**
   - Lần đầu mở app offline → app dùng `rc_defaults` trong APK.
   - Key không có default → TC kiểm "không văng" + TBC hỏi hành vi.

## Theo kiểu dữ liệu

| Kiểu | TC tối thiểu |
|---|---|
| BOOLEAN (`enable_*`) | Một TC cho `true`, một TC cho `false`. Expected nêu khác biệt nhìn thấy được (có/không có nút, màn, tính năng) |
| NUMBER (ngưỡng, đếm, thời gian: `*_cool_of_time`, `show_rate_count`, `showAfter`) | Giá trị hiện tại: đúng lần thứ N mới hiện, chưa tới N thì không hiện. Biên N−1 / N / N+1. Giá trị 0 hoặc âm → không văng |
| STRING (tên biến thể: `OB_01`, `InApp_19`) | Biến thể đang bật trên server + default APK. Giá trị lạ không có trong code → app dùng mặc định, không văng |
| JSON (`remote_paywall_*`, `bottom_bar_in_screens`) | Cấu hình hiện tại hiển thị đúng từng field có nghĩa với người dùng (tên gói, giá, nút đóng, `enabled`). `enabled=false` → không hiện. JSON thiếu field hoặc hỏng → không văng |
| Mảng (`[1,5]`) | Từng phần tử là một mốc: lần 1 và lần 5 hiện, lần 2–4 không hiện |

## Biến thể theo điều kiện / A-B test

- `conditional` (country, app version, user property, %random) cho thấy có nhiều nhóm người dùng.
- Mỗi variant có hành vi khác nhau thì cần ít nhất một TC, với `precondition` ghi "Remote Config ép biến thể X".
- Nhiều key cùng tác động lên một màn → pairwise. Ghi tổ hợp trong `rc_setup`.

## Lệch server ↔ APK (từ `findings`)

| Phát hiện | Xử lý |
|---|---|
| Key có trên server, **không thấy trong code** (`in_dex = ✗`) | Có thể là key cũ hoặc tên ghép động (`remote_paywall_onboard_` + số). Grep tiền tố trong `dex_strings.txt` trước khi kết luận. Vẫn không thấy → câu hỏi Dev, `confidence = "Nghi lỗi"` nếu có TC liên quan |
| Server default **≠** APK default | Hành vi online và offline-lần-đầu khác nhau → hai TC (online / airplane mode lần đầu) |
| Key chỉ có trong APK defaults | App luôn chạy giá trị mặc định. Một TC theo default; không cần test nhánh khác trừ khi Dev nói sẽ bật |
| Giá trị JSON-like nhưng parse lỗi | TC lớp Edge case: app nhận giá trị này không văng, dùng fallback. Đánh dấu `Nghi lỗi` |

## Điểm chạm IAP / ads

- Key RC đặt tên paywall theo điểm chạm (`paywall_button_*`, `paywall_onboarding_name`, `remote_paywall_*`) → mỗi điểm chạm là một dòng trong sheet **Điểm chạm IAP**:
  - `code` = tên paywall (`InApp_19`)
  - `condition` = key RC + trạng thái free
  - `refs` = TC liên quan
- Key ads (`*_ads_*`, `admob_*`, `showAfter`, `cool_of_time`) → TC tần suất hiện quảng cáo + user premium không thấy ads.
