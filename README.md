# skill_qc

Bộ Claude skill cho QA/QC.

| Skill | Mô tả |
|---|---|
| [`huongdt-apk-testcase-xlsx`](skills/huongdt-apk-testcase-xlsx/SKILL.md) | Sinh bộ test case Excel theo **Mẫu viết TCs.xlsx** từ **APK** (nguồn chuẩn) + **Remote Config** + **Figma** (đối chiếu). Không cần PO/PRD. Mỗi lần chạy hỏi 5 câu (dự án, APK, phạm vi toàn bộ/epic, Figma, RC); mỗi màn đủ 5 lớp UI/UX → Flow → Function → Integration → Edge case. |

## Cài skill

- **Claude Code:** copy thư mục `skills/<tên-skill>/` vào `~/.claude/skills/` (cho cá nhân) hoặc `.claude/skills/` của project.
- **Claude.ai / Desktop:** nén thư mục skill thành `.skill` (zip) rồi upload trong phần Skills.
