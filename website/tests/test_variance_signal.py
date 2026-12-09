"""FSRI-DEM-005 (variance signal): the preregistration is locked and nothing but the plan is in the folder."""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "lab" / "variance-signal"
DEM004 = ROOT / "lab" / "two-stage-resilience"


class Preregistration(unittest.TestCase):
    def test_lock_matches_the_file(self):
        lock = json.loads((LAB / "prereg.lock").read_text(encoding="utf-8"))
        self.assertEqual(lock["file"], "PREREGISTRATION.md")
        self.assertEqual(lock["study"], "FSRI-DEM-005")
        self.assertEqual(hashlib.sha256((LAB / "PREREGISTRATION.md").read_bytes()).hexdigest(), lock["sha256"])
        self.assertRegex(lock["locked_utc"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertEqual((LAB / "VERSION").read_text(encoding="utf-8").strip(), lock["version"])

    def test_only_the_plan_exists_before_the_calibration(self):
        names = sorted(p.name for p in LAB.iterdir() if p.name != "__pycache__")
        self.assertEqual(names, ["PREREGISTRATION.md", "VERSION", "prereg.lock"])

    def test_plan_fixes_the_rules(self):
        text = (LAB / "PREREGISTRATION.md").read_text(encoding="utf-8")
        for needle in ("t = 1996–2006", "2025, 2026 and 2027", "first V-Dem release that covers 2030",
                       "seed 20261209", "W = 0.263", "No interim verdict", "are not used by this study",
                       "Negative, \"no support\" and \"underpowered\" results are published"):
            self.assertIn(needle, text)

    def test_signal_is_the_one_in_the_dem004_code(self):
        text = (LAB / "PREREGISTRATION.md").read_text(encoding="utf-8")
        code_sha = hashlib.sha256((DEM004 / "test.py").read_bytes()).hexdigest()
        self.assertIn(f"`{code_sha[:8]}…`", text)
        code = (DEM004 / "test.py").read_text(encoding="utf-8")
        for needle in ("range(r[\"t\"] - 18, r[\"t\"] + 1)", "for e in range(9, 19):", "statistics.variance(w)",
                       "s / (n * (n - 1) / 2)"):
            self.assertIn(needle, code)

    def test_dem004_locks_are_untouched(self):
        lock = json.loads((DEM004 / "prereg.lock").read_text(encoding="utf-8"))
        self.assertEqual(hashlib.sha256((DEM004 / "PREREGISTRATION.md").read_bytes()).hexdigest(), lock["sha256"])


if __name__ == "__main__":
    unittest.main()
