# skill_qc

Bộ Claude skill cho QA/QC.

| Skill | Mô tả |
|---|---|
| [`huongdt-apk-testcase-xlsx`](skills/huongdt-apk-testcase-xlsx/SKILL.md) | Sinh bộ test case Excel theo **Mẫu viết TCs.xlsx** từ **APK** (nguồn chuẩn) + **Remote Config** + **Figma** (đối chiếu). Không cần PO/PRD. Mỗi lần chạy hỏi 5 câu (dự án, APK, phạm vi toàn bộ/epic, Figma, RC); mỗi màn đủ 5 lớp UI/UX → Flow → Function → Integration → Edge case. |
| [`android-parallel-test-runner`](skills/android-parallel-test-runner/SKILL.md) | **Chạy** bộ test case xlsx trên app Android thật qua adb, **song song nhiều thiết bị** (USB + emulator). Chia TC theo phase (free → 2 máy → mua IAP → premium), mỗi máy một agent; ghi Passed/Failed/Pending/N/A vào cột môi trường của từng máy trong bản sao workbook, kèm ảnh bằng chứng, danh sách bug và báo cáo TBC. |

## Cài skill

- **Claude Code:** copy thư mục `skills/<tên-skill>/` vào `~/.claude/skills/` (cho cá nhân) hoặc `.claude/skills/` của project.
- `android-parallel-test-runner` cần `adb` trong PATH và Python có `openpyxl` (`scripts/py` tự chọn interpreter phù hợp). Ghi chú riêng cho FlyNote tham chiếu thêm skill `flynote-android-qa` nếu có cài.
- **Claude.ai / Desktop:** nén thư mục skill thành `.skill` (zip) rồi upload trong phần Skills.
