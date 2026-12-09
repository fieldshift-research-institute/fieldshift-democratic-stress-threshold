"""FSRI-DEM-005 (variance signal): the preregistration, the calibration and each cohort are locked; no country row is public."""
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

    def test_only_locked_aggregates_are_in_the_folder(self):
        names = sorted(p.name for p in LAB.iterdir() if p.name != "__pycache__")
        self.assertEqual(names, ["DEVIATIONS.md", "PREREGISTRATION.md", "VERSION", "calibrate.py", "calibration.json",
                                 "calibration.lock", "cohort_2025.lock", "prereg.lock", "zenodo.json"])
        self.assertFalse(list(ROOT.rglob("cohort_*.json")))       # §5: cohort files stay outside the repository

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


class Calibration(unittest.TestCase):
    def setUp(self):
        self.lock = json.loads((LAB / "calibration.lock").read_text(encoding="utf-8"))
        self.cal = json.loads((LAB / "calibration.json").read_text(encoding="utf-8"))

    def test_lock_matches_file_code_plan_and_deviations(self):
        sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
        self.assertEqual(sha(LAB / "calibration.json"), self.lock["sha256"])
        self.assertEqual(sha(LAB / "calibrate.py"), self.cal["code_sha256"])
        self.assertEqual(self.lock["code_sha256"], self.cal["code_sha256"])
        self.assertEqual(sha(LAB / "PREREGISTRATION.md"), self.cal["preregistration_sha256"])
        self.assertEqual(sha(LAB / "DEVIATIONS.md"), self.cal["deviations_sha256"])
        self.assertEqual(sha(DEM004 / "test.py"), self.cal["dem004_code_sha256"]["test.py"])

    def test_calibration_read_nothing_after_2009(self):
        self.assertEqual(self.cal["years_read"], [1946, 2009])
        self.assertEqual(self.cal["sample"]["t"], [1996, 2006])
        self.assertEqual(self.cal["sample"]["flagged_country_years"], 357)   # §4.1, same frame as FSRI-DEM-004
        self.assertEqual(self.cal["sample"]["flagged_events"], 51)

    def test_ds5_h2_verdict_follows_the_rule(self):
        h2 = self.cal["DS5_H2"]
        self.assertEqual(h2["met"], h2["auc_roc_tau_v"] > 0.5 and h2["ci95"][0] > 0.5)
        self.assertFalse(h2["met"])                                          # locked 2026-12-09: not met

    def test_cohort_2025_is_locked_after_the_calibration(self):
        c = json.loads((LAB / "cohort_2025.lock").read_text(encoding="utf-8"))
        self.assertEqual(c["calibration_sha256"], self.lock["sha256"])
        self.assertEqual(c["code_sha256"], self.cal["code_sha256"])
        self.assertGreater(c["locked_utc"], self.lock["locked_utc"])
        self.assertEqual(c["counts"]["population_democracies_with_cdrs"], 84)  # §5 expected size
        self.assertEqual(c["counts"]["flagged"], 40)

    def test_board_card_states_the_status(self):
        for name in ("index.html", "index_sv.html"):
            html = (ROOT / name).read_text(encoding="utf-8")
            board = html[html.index('<div class="lab-board">'):]
            i = board.index('<span lang="en">Under test</span>')
            col = board[i:board.index('<div class="lab-col"', i)]
            self.assertIn("FSRI-DEM-005", col, name)
            self.assertIn("Hypothesis, preregistered", col)
            self.assertIn("AUC 0.49", col)
            self.assertEqual(html.count("FSRI-DEM-005"), 2)


class Archive(unittest.TestCase):
    def test_zenodo_files_match_the_repository(self):
        z = json.loads((LAB / "zenodo.json").read_text(encoding="utf-8"))
        self.assertEqual(z["doi"], f"10.5281/zenodo.{z['zenodo_record']}")
        for name, md5 in z["files_md5"].items():
            self.assertEqual(hashlib.md5((LAB / name).read_bytes()).hexdigest(), md5, name)


if __name__ == "__main__":
    unittest.main()
