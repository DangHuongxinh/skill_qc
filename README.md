# skill_qc

Bộ Claude skill cho QA/QC.

| Skill | Mô tả |
|---|---|
| [`huongdt-apk-testcase-xlsx`](skills/huongdt-apk-testcase-xlsx/SKILL.md) | Sinh bộ test case Excel theo **Mẫu viết TCs.xlsx** từ **APK** (nguồn chuẩn) + **Remote Config** + **Figma**. Với TC UI/UX, cột Expected Result mở trực tiếp frame Figma tương ứng. Nếu thiếu frame, ô màu vàng có ghi chú lý do. Không cần PO/PRD. Mỗi lần chạy hỏi 5 câu (dự án, APK, phạm vi toàn bộ/epic, Figma, RC); mỗi màn đủ 5 lớp UI/UX → Flow → Function → Integration → Edge case. |
| [`ios-tracking-check`](skills/ios-tracking-check/SKILL.md) | Kiểm tra **tracking Firebase** của app iOS qua log **Proxyman**: nhận file tracking (event New, bỏ trống, Pending), kiểm tra kết nối Proxyman, hướng dẫn thao tác bắn event, chấm event + param, rồi đổi trạng thái trên **Google Slides** và báo cáo phần còn thiếu. Cần file spec khai báo event và số project Firebase. |

## Cài skill

- **Claude Code:** copy thư mục `skills/<tên-skill>/` vào `~/.claude/skills/` (cho cá nhân) hoặc `.claude/skills/` của project.
- **Claude.ai / Desktop:** nén thư mục skill thành `.skill` (zip) rồi upload trong phần Skills.
