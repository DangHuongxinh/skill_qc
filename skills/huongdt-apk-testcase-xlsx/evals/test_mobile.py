"""Run with python evals/test_mobile.py in the skill directory."""
import copy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import mobile_checks as mob
from validate_spec import load_spec


def run(spec):
    e, w = [], []
    mob.check(spec, e.append, w.append, [])
    return e, w


class Mobile(unittest.TestCase):
    def setUp(self):
        self.spec, _ = load_spec(str(ROOT / "assets/example-spec"))
        self.tcs = self.spec["modules"][0]["testcases"]

    def test_example_clean(self):
        self.assertEqual(run(self.spec), ([], []))

    def test_errors(self):
        def unanswered(s): del s["mobile"]["NET-1"]
        def empty_reason(s): s["mobile"]["NET-1"] = {"na": "không"}
        def two_states(s): s["mobile"]["NET-1"] = {"na": "x" * 20, "accept": "x" * 20}
        def tc_and_na(s): s["mobile"]["NET-3"] = {"na": "x" * 20}
        def bad_charter(s): s["mobile"]["HW-4"] = {"charter": ["CH-99"]}
        def unknown(s): s["mobile"]["ABC-1"] = {"na": "x" * 20}
        def unknown_tag(s): s["modules"][0]["testcases"][0]["mobile"] = ["ABC-1"]
        def no_devices(s): del s["device_portfolio"]
        def no_basis(s): s["device_portfolio"]["basis"] = ""
        def thin_device(s): del s["device_portfolio"]["devices"][0]["why"]
        for f in [unanswered, empty_reason, two_states, tc_and_na, bad_charter, unknown, unknown_tag,
                  no_devices, no_basis, thin_device]:
            s = copy.deepcopy(self.spec)
            f(s)
            self.assertTrue(run(s)[0], f.__name__)

    def test_wrong_tag_warns(self):
        self.tcs[3]["mobile"] = ["NET-3", "NET-1"]          # offline TC does not cover the Wi-Fi/4G switch
        del self.spec["mobile"]["NET-1"]
        self.assertTrue(any("NET-1" in x and "gắn nhầm" in x for x in run(self.spec)[1]))

    def test_older_and_partial_only_warn(self):
        del self.spec["mobile"]["NET-1"]
        old = copy.deepcopy(self.spec)
        old["schema_version"] = 2
        partial = copy.deepcopy(self.spec)
        partial["modules"].append({"code": "M09", "planned_only": True})
        for s in (old, partial):
            e, w = run(s)
            self.assertFalse(e)
            self.assertTrue(w)

    def test_na_against_apk(self):
        w = []
        mob.check_apk(self.spec, {"permissions": {"runtime": {"android.permission.RECORD_AUDIO": {}}}}, w.append)
        self.assertEqual(len(w), 1)
        self.assertIn("HW-1", w[0])

    def test_workbook(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "t.xlsx"
            subprocess.run([sys.executable, str(ROOT / "scripts/build_workbook.py"), str(ROOT / "assets/example-spec"),
                            str(path)], check=True, capture_output=True)
            wb = openpyxl.load_workbook(path)
            rows = {r[0]: r for r in wb["Danh sách mobile"].iter_rows(values_only=True)}
            self.assertEqual(len(rows) - 1, len(mob.checklist()))
            self.assertEqual(rows["NET-3"][4], "Đã có TC")
            self.assertEqual(rows["DSP-3"][5], "CH-01")
            self.assertEqual(wb["Máy test"].max_row, 2)
            wb.close()


if __name__ == "__main__":
    unittest.main()
