# FlyNote (com.eco.note): kiến thức riêng khi chạy test

Tài liệu gốc, đọc khi cần tra id/text của màn:
- `~/.claude/skills/flynote-android-qa/references/pitfalls.md`: các bẫy khi tự động hoá app này, đã gặp thật.
- Thư mục phân tích của bản build. Nếu có `qa-com.eco.note-<code>/` cạnh file xlsx, đọc `analysis/device_facts.md` (id/text từng màn, kèm số snapshot) và `snapshots/`.

## Màn và locator hay dùng
- Main: `com.eco.note.screens.main.MainActivity`. Header gồm `id/ivMenu` (drawer), `id/ivSearch`, `id/ivSyncHeader` (badge `id/tvSyncCount`), `id/ivVip` (icon Pro, chỉ user free thấy), `id/layoutOption`. Chip folder `id/tvCategory`. FAB `id/fabMenu` → "Note" / "AI Voice Note" / "Checklist".
- Popup item ở Main (`id/ivOptions` trên thẻ): note thường có "Select", "Pin", "Move", "Strikethrough", "Lock", "Share", "Delete". Note đã khoá **không** có Lock/Unlock/Share.
- Text note: `id/edtTitle2`, `id/txtContent`, `id/btnSave` "Save", `id/imgDot` (More: Export PDF, Reminder, Pin, Lock/Unlock, Theme, Delete). Note cũ mở ở view mode, bấm `id/btnEdit` để sửa, rồi chạm vào ô nội dung mới gõ được.
- Checklist: `id/etContent` cho từng item, `id/tvAddItem` "Add item…", `id/checkBox`.
- Khoá note: `ConfigLockActivity` ("Create your password" → "Re-enter your password") → `ProtectQuestionV2Activity` (`id/etAnswer`, "Confirm"). Mở note khoá qua `LockNoteActivity` "Unlock your Note", **bàn phím số là các TextView "0"–"9"**: bấm `$U tap --text 1 --exact` bốn lần cho PIN 1111.
- Paywall: `PaywallActivity` (nút đóng `id/ivClose`, CTA `id/tvCta` "Continue", gói `id/itemPrice1..3`). Đóng FS_21 có thể bật tiếp `PaywallDialogActivity` (offer DG_1).
- Quảng cáo: interstitial `AdActivity` hiện "Test Ad" trên emulator hoặc máy test. App-open có nút "Continue to app".

## Hành vi đã biết
- Back trên Main thoát app luôn, không hỏi.
- Thoát note bằng Back thì app tự lưu, không có undo.
- Quyền thông báo (Android 13+) bị hỏi lần đầu khi bấm Reminder. Dialog exact alarm dẫn sang Settings.
- AI Voice Note cần audio thật vào micro. Emulator không có nguồn âm thanh thì kết quả chỉ là im lặng: phần ghi âm thì kiểm được, phần nội dung transcript ghi `MANUAL:`.
- Export PDF mở trình chọn file SAF ở thư mục "Downloads". Nếu app bị kill khi đang ở picker sẽ để lại file 0 byte (bug đã biết).
- Event analytics xem bằng `ui.py events`. Tên event có dạng `MainScr_Show`, `SplashScr_Show`, `BannerMain_01_X_Clicked`…

## Tài khoản và trạng thái
- PIN khoá note: lấy `lock_pin` trong config.json của run.
- Tài khoản Google trên máy thật dùng cho Sync và IAP: xem `devices.json` → `google_accounts`.
