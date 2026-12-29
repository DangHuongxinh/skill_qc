"""Run with python evals/test_figma_links.py in the skill directory."""
import copy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from validate_spec import figma_target, load_spec, validate


class FigmaLinks(unittest.TestCase):
    def test_link_validation(self):
        base = "https://www.figma.com/design/TEST/Screen"
        for node in ["12-345", "12:345", "12%3A345"]:
            self.assertEqual(figma_target(base + "?t=token&node-id=" + node + "&p=f"),
                             base + "?node-id=12-345")
        for bad in [base, base + "?node-id=0-0", base + "?node-id=x",
                    base + "?node-id=12-345&node-id=22-33",
                    "https://www.figma.com.example.org/design/TEST/App?node-id=1-2",
                    "https://www.figma.com/board/TEST/App?node-id=1-2", "=HYPERLINK(1)", None, 1]:
            self.assertIsNone(figma_target(bad))

    def test_required_fields(self):
        spec, _ = load_spec(str(ROOT / "assets/example-spec"))
        self.assertFalse(validate(spec)[0])
        for data in [{}, {"figma_missing": " "}, {"figma_url": "https://figma.com/design/TEST"},
                     {"figma_url": "https://figma.com/design/TEST?node-id=1-2", "figma_missing": "test"}]:
            bad = copy.deepcopy(spec)
            tc = bad["modules"][0]["testcases"][0]
            del tc["figma_missing"]
            tc.update(data)
            self.assertTrue(validate(bad)[0])
        del spec["modules"][0]["testcases"][1]["expected"]
        self.assertTrue(validate(spec)[0])

    def test_workbook_and_carry(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.xlsx"
            old = Path(tmp) / "old.xlsx"
            cmd = [sys.executable, str(ROOT / "scripts/build_workbook.py"),
                   str(ROOT / "assets/example-spec"), str(path)]
            subprocess.run(cmd, check=True, capture_output=True)
            wb = openpyxl.load_workbook(path)
            ws = wb.worksheets[2]
            rows = {row[14].value: row for row in ws if row[14].value}
            missing, linked, other = [rows[k] for k in ["M01-001", "M01-005", "M01-002"]]
            self.assertIsNone(missing[5].hyperlink)
            self.assertTrue(missing[5].comment.text)
            self.assertEqual(linked[5].value, "Mở Figma")
            self.assertEqual(linked[5].hyperlink.target, "https://www.figma.com/design/EXAMPLEONLY/FlyNote?node-id=12-345")
            self.assertEqual(linked[5].font.underline, "single")
            self.assertIn("Lệch Figma", linked[13].value)
            self.assertIsNone(other[5].hyperlink)
            self.assertIn("NavigatorActivity", other[5].value)
            linked[6].value = "Passed"
            linked[5].hyperlink = None
            linked[5].value = "Legacy UI"
            wb.save(old)
            wb.close()
            subprocess.run(cmd + ["--carry-results", str(old)], check=True, capture_output=True)
            wb = openpyxl.load_workbook(path)
            row = wb.worksheets[2][linked[0].row]
            self.assertEqual(row[6].value, "Passed")
            self.assertEqual(row[5].hyperlink.target, "https://www.figma.com/design/EXAMPLEONLY/FlyNote?node-id=12-345")
            wb.close()


if __name__ == "__main__":
    unittest.main()
