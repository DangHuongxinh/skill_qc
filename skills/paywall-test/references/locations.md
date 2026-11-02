# Vị trí paywall ↔ khoá Remote Config ↔ cách mở

`pw_location_view` là giá trị trong sự kiện Firebase `FS_xx` (đọc bằng `scripts/fa_log.sh <serial> dump`).
Cột "Nguồn" cho biết mức tin cậy: **02/11** = đã chạy thật với FS_38; **repo** = bộ test `tests/modules` có `assert_shown(...)` cho cặp này (xem bước dẫn tới bằng grep); **RC** = chỉ suy từ tên khoá, chưa xác minh → hỏi người dùng cách mở.

| Vị trí (`pw_location_view`) | Khoá RC | Cách mở | Nguồn |
|---|---|---|---|
| `Onboarding` | `paywall_onboarding` (+ `onboarding_name` phải bật onboarding) | `scripts/fresh_launch.sh` (cài mới CÓ mạng) → onboarding → CTA onboarding | 02/11 |
| `MainScr_IconPro` | `paywall_main_icon_pro` | Main → icon PRO `ivVip` (`scripts/open_paywall.sh <s> iconpro`) | 02/11 |
| `NavSideBar_Banner` | `paywall_nav_side_bar_banner` | Main → `ivMenu` → banner Premium đầu menu | repo |
| `SettingScr_Banner` | `paywall_setting_banner` | Menu → Cài đặt → banner | repo |
| `Cross_Ad` | `paywall_cross` | nút X của quảng cáo | repo |
| `Back_Checklist` / `Back_Note` | `paywall_back_note` | tạo checklist / note đầu tiên → Back (checklist đầu sau cài mới luôn bắn) | repo |
| `NoteScr_SavePDF` / `eNoteScr_SavePDF` | `paywall_save_pdf` | mở note → Lưu PDF (note mới = `NoteScr_`, note mở lại = `eNoteScr_`) | repo |
| `SyncScr_Back` | `paywall_main_sync_flow` | màn đồng bộ → Back | repo |
| `VoiceNoteAI_Free_Processing` | `paywall_voice_note_ai_free_processing` | AI Voice Note bản free | repo |
| `MainScr_Free_VoiceButton` | `paywall_main_free_voice_button` | Main → nút giọng nói (free) | repo |
| `Subs_Manager_1..4` | `paywall_plan_manager_1..4` | Menu → Quản lý gói | repo |
| (chưa rõ) | `paywall_share_pdf`, `paywall_button_share_pdf`, `paywall_button_export_pdf`, `paywall_lock_note`, `paywall_theme_note`, `paywall_theme_icon_pro`, `paywall_create_folder`, `paywall_create_note_ss2`, `paywall_main_banner`, `paywall_main_paid_voice_button`, `paywall_voice_note_ai_paid_limit_reach`, … | hỏi người dùng | RC |

## Lưu ý khi đọc RC

- Giá trị hiệu lực = condition **đứng trước trong template** và đúng với máy. Với máy VN, các condition đúng: `Sub_country`, `VN`, `Untargeted Country`, `VietNam`, `Vietnam`, `Vietnamm`, `Vietnam1`, `Vietnam2`, `1.11.34` (đang khai báo trong `config/settings.yaml` → `rc_true_conditions`). `scripts/rc_lookup.py` đã làm việc này.
- Có khoá "cùng nghĩa" có thể gây nhầm: `paywall_onboarding_name`, `remote_ui_paywall_onboarding`, `remote_paywall_onboard_NN`. Ngày 02/11, chỉ sửa `paywall_onboarding` (name FS_38) là đủ để paywall onboarding hiện FS_38; các khoá kia vẫn trỏ OB_44 / OB_1 / OB_38 mà không ảnh hưởng. Nếu kết quả trên máy khác RC, nghi các khoá này trước.
- `paywall_onboarding` có `"name":"OB_xx"` → app bỏ qua onboarding (README repo và 02/11).
- File RC người dùng gửi có thể cũ hơn RC đang chạy (họ vừa sửa trên Firebase). Nếu máy hiện khác file → hỏi họ export lại.
