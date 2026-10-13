# Phân tích APK — lấy hành vi thật làm nguồn chuẩn

## Mục lục
1. Static: `extract_apk.py` cho ra gì và đọc thế nào
2. Grep để trả lời câu hỏi cụ thể
3. Decompile sâu (tuỳ chọn)
4. Dynamic: chạy thật trên emulator / thiết bị
5. Bẫy thường gặp

---

## 1. Static

```bash
python scripts/extract_apk.py <app.apk> <work>/apk
```
Cần `aapt2` (Android SDK build-tools; script tự tìm trong `ANDROID_HOME` hoặc `%LOCALAPPDATA%\Android\Sdk`). Chấp nhận `.apk`, `.xapk`, `.apks` (tự lấy base.apk).

| File | Dùng để |
|---|---|
| `apk_facts.md` | Đọc **đầu tiên** (bản rút gọn): version, Activity, màn trong DEX, service/receiver/widget, deeplink, quyền đã phân loại, SDK, RC defaults, event theo tiền tố màn |
| `layouts.md` | Mỗi layout của app: view · `#id` · text/hint/desc (default \| vi) · maxLength · inputType. **Nguồn locator và text cho TC lớp UI/UX** khi chưa chạy thiết bị. Tên layout thường gợi màn: `dialog_confirm_export_pdf`, `activity_text_note` |
| `apk_facts.json` | Bản đầy đủ: component kèm intent-filter và `foregroundServiceType`, `permissions` (runtime / special / install_time / referenced_not_declared + maxSdkVersion), `rc_defaults` (giá trị đầy đủ), `xml_contents` (file_paths, widget info, shortcuts), assets, `dex.screens` |
| `strings.tsv` | **Text UI thật** theo locale (`name · locale · value`). Expected về text phải copy từ đây |
| `events.txt` | Danh sách đầy đủ ứng viên event tracking |
| `dex_strings.txt` | Mọi hằng chuỗi trong code. Dùng để tra RC key, message, URL, product id, tên file (ví dụ `[FlyNote]_SharePDF.pdf`) |

Cách đọc nhanh:
- `launchable_activity` + chuỗi `FirstTimeSplash…` / `Splash…` / `Onboarding…` → luồng first run vs re-launch.
- `screenOrientation=1` (portrait) → TC xoay màn có expected "giữ dọc".
- `exported=true` hoặc intent-filter VIEW → lối vào từ ngoài (deeplink, share-to-app).
- Widget receivers + `xml/*_widget_info` → mỗi widget là một nhóm TC trong module Widget.
- Service `QS_TILE` → Quick Settings tile. `BOOT_COMPLETED` receiver → nhắc nhở sau khi khởi động lại máy.
- `rc_defaults` → giá trị app dùng khi chưa fetch được RC (offline lần đầu).

## 2. Tra cứu (chạy được cả Windows và macOS)

```bash
python <skill>/scripts/find_strings.py <work>/apk "pdf"                  # name | default | vi cho mọi string khớp
python <skill>/scripts/find_strings.py <work>/apk "max|limit|tối đa"     # giới hạn hiển thị cho người dùng
python <skill>/scripts/find_strings.py <work>/apk "^ChecklistScr_" --dex # event / hằng chuỗi trong code
python <skill>/scripts/find_strings.py <work>/apk --check "Saved as PDF!" "Đã lưu"   # text này có thật không?
```
Hoặc dùng công cụ Grep của Claude trên `layouts.md`, `events.txt`, `dex_strings.txt`.

**Quy tắc:** event, key, giới hạn hay message chỉ được đưa vào expected khi grep thấy. Ghi bằng chứng vào `evidence` (ví dụ `dex: "NoteScr_PDFBtn_Clicked"`).

## 3. Decompile sâu (tuỳ chọn)

Khi cần hiểu **logic** (RC key rẽ nhánh thế nào, điều kiện hiện paywall, ngưỡng đếm), dùng `jadx`:
- Nếu máy chưa có `jadx` / `apktool`, **hỏi người dùng trước khi tải**. Nguồn chính thức: GitHub `skylot/jadx`, `iBotPeaches/Apktool`.
- `jadx -d <work>/jadx <app.apk> --no-res` → grep `getBoolean("key")`, `getString("key")`, `getLong("key")` để xem nhánh `if`.
- APK release bị R8 (`obfuscation_ratio` cao): tên class/method vô nghĩa. Tìm theo **chuỗi** (key RC, tên event, text), đừng đoán nghĩa từ tên `a.b.c`. Nếu Dev đưa được file `mapping.txt` hoặc bản debug thì dùng bản đó.
- Đọc code để **hiểu hành vi**, nhưng expected vẫn mô tả bằng điều người dùng thấy (màn, text, trạng thái). Không viết "biến x = true".

## 4. Dynamic: chạy thật

Chạy thật cho flow, locator và trạng thái thật. Nếu có emulator hoặc thiết bị, nên làm ít nhất cho các luồng chính.

```bash
emulator -list-avds                             # xem AVD có sẵn
emulator -avd <name> -no-snapshot-load &        # khởi động (hoặc dùng thiết bị người dùng đã cắm)
adb install -r <app.apk>
python scripts/device_snapshot.py <work> --list-devices
python scripts/device_snapshot.py <work> first-splash      # chụp + dump UI + activity hiện tại
```

**Lệnh adb để điều khiển và tạo điều kiện:**
- **Thao tác:**
  - `adb shell input tap X Y` (toạ độ lấy từ `bounds` trong snapshot json)
  - `adb shell input swipe X1 Y1 X2 Y2 300`
  - `adb shell input text "abc"`
  - `adb shell input keyevent KEYCODE_BACK | KEYCODE_HOME | KEYCODE_APP_SWITCH`
- **Trạng thái app:**
  - `adb shell pm clear <pkg>` (về first run)
  - `adb shell am force-stop <pkg>`
  - `adb shell am kill <pkg>` (kill khi đang ở nền)
  - `adb shell monkey -p <pkg> 1` (mở app)
- **Mạng:**
  - `adb shell cmd connectivity airplane-mode enable|disable`
  - `adb shell svc wifi disable|enable`
  - `adb shell svc data disable|enable`
- **Quyền:**
  - `adb shell pm grant|revoke <pkg> android.permission.POST_NOTIFICATIONS`
  - `adb shell pm reset-permissions`
- **Hệ thống:**
  - `adb shell settings put system font_scale 2.0`
  - `adb shell cmd uimode night yes|no`
  - `adb shell settings put global always_finish_activities 1` (Don't keep activities)
- **Log và file:**
  - `adb logcat -d | grep -i "FATAL\|ANR"` (phát hiện crash)
  - `adb shell run-as <pkg> ls files` (chỉ chạy được với bản debug)

Mỗi trạng thái quan trọng chụp một snapshot. Evidence ghi `device: snapshot NN`. `snapshots/index.md` là bảng tra nhanh màn → activity → text → resource-id.

**An toàn:** chỉ cài APK lên emulator hoặc thiết bị người dùng chỉ định. Không mua thật (dùng tài khoản test/license tester do người dùng cấp, hoặc dừng ở màn Google Play). Không đăng nhập tài khoản thật thay người dùng.

## 5. Bẫy thường gặp

- **Cùng một Activity, nhiều biến thể UI theo RC** (paywall OB_01…OB_37). Test theo **biến thể đang bật trên server** + default APK. Các biến thể còn lại gom thành TC pairwise hoặc câu hỏi Dev, không viết 37 bộ TC.
- **Màn SDK quảng cáo / billing** không phải module. Test điểm chạm và kết quả: đóng ads quay về đúng màn; mua xong mở khoá đúng.
- **String có nhưng không dùng:** resource tồn tại chưa chắc màn hiện nó. Ưu tiên snapshot; chỉ có string thì `confidence = "Chỉ APK"` và nêu rõ trong evidence.
- **Hành vi lạ trên APK** (crash, text placeholder `%s` chưa thay, nút không phản hồi): vẫn viết TC với expected **đúng phải là** (không văng, text được thay), gắn `confidence = "Nghi lỗi"` + note, và đưa vào báo cáo cuối. Đây là trường hợp duy nhất expected không chép theo APK, vì crash hay placeholder chưa thay không bao giờ là hành vi chủ đích.
