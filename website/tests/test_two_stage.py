"""Two-stage resilience lab (FSRI-DEM-004): preregistration lock, synthetic model, browser port, pages and register.

The generator and every derived number use only +, -, *, / and comparisons, so Python and JavaScript give identical
bits; the reference file rounds to 12 decimals, hence the tolerance 1e-9.
"""
import copy
import hashlib
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from fsri_engine import registry as regmod  # noqa: E402
from fsri_engine.build import Builder, build  # noqa: E402
from fsri_engine.util import REGISTRY, read_json  # noqa: E402

LAB = ROOT / "lab" / "two-stage-resilience"
JS = ROOT / "website" / "assets" / "lab-two-stage.js"
REF = json.loads((LAB / "reference_results.json").read_text(encoding="utf-8"))
TOL = 1e-9
TMP = SITE = None

_spec = importlib.util.spec_from_file_location("two_stage_model", LAB / "model.py")
M = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(M)

NODE_SCRIPT = r"""
const m = require(process.argv[1]);
const scen = JSON.parse(process.argv[2]);
const out = {};
for (const [k, p] of Object.entries(scen)) { const r = m.run(p); delete r._test_world; out[k] = r; }
const r = new m.Rng(7);
const bad = {};
for (const [k, p] of Object.entries({unknown: {x: 1}, nan: {signal: NaN}, range: {n: 5}, fraction: {n: 100.5}})) {
  try { m.run(p); bad[k] = "accepted"; } catch (e) { bad[k] = "rejected"; }
}
process.stdout.write(JSON.stringify({scenarios: out, u: Array.from({length: 5}, () => r.u()), bad: bad}));
"""


def setUpModule():
    global TMP, SITE
    TMP = Path(tempfile.mkdtemp(prefix="fsri-ts-"))
    SITE = TMP / "site"
    build("preview", SITE)


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


def close(a, b, path=""):
    if isinstance(b, float) or isinstance(a, float):
        return abs(a - b) <= TOL
    if isinstance(b, dict):
        return set(a) >= set(b) and all(close(a[k], b[k], f"{path}.{k}") for k in b)
    if isinstance(b, list):
        return len(a) == len(b) and all(close(x, y) for x, y in zip(a, b))
    return a == b


class Preregistration(unittest.TestCase):
    def test_lock_matches_the_file(self):
        lock = json.loads((LAB / "prereg.lock").read_text(encoding="utf-8"))
        self.assertEqual(lock["file"], "PREREGISTRATION.md")
        self.assertEqual(hashlib.sha256((LAB / "PREREGISTRATION.md").read_bytes()).hexdigest(), lock["sha256"])
        self.assertRegex(lock["locked_utc"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")

    def test_plan_keeps_the_reserved_years_closed(self):
        text = (LAB / "PREREGISTRATION.md").read_text(encoding="utf-8")
        for needle in ("1996–2009", "2010–2022 country-years are reserved for FS-004", "Negative and \"no support\" results are published",
                       "10.1080/13510347.2021.1891413", "Rule M", "No stage-2 value for a real country is published"):
            self.assertIn(needle, text)
        # the wrong DOI from the request is only mentioned as corrected, never cited as Boese et al.
        self.assertEqual(text.count("10.1080/13510347.2021.1928081"), 1)

    def test_no_results_or_data_in_the_lab_folder(self):
        names = sorted(p.name for p in LAB.iterdir() if p.name != "__pycache__")
        self.assertEqual(names, ["DEVIATIONS.md", "DEVIATIONS_TEST.md", "PREREGISTRATION.md", "VERSION", "calibrate.py", "calibration.json",
                                 "calibration.lock", "h3_results.json", "h3_results.lock", "model.py", "prereg.lock",
                                 "reference_results.json", "test.py", "test_results.json", "test_results.lock",
                                 "zenodo.json"])

    def test_confirmatory_result_is_locked_and_aggregate_only(self):
        cal_sha = json.loads((LAB / "calibration.lock").read_text(encoding="utf-8"))["sha256"]
        code_sha = hashlib.sha256((LAB / "test.py").read_bytes()).hexdigest()
        dev_sha = hashlib.sha256((LAB / "DEVIATIONS_TEST.md").read_bytes()).hexdigest()
        for name in ("test_results", "h3_results"):
            raw = (LAB / f"{name}.json").read_bytes()
            lock = json.loads((LAB / f"{name}.lock").read_text(encoding="utf-8"))
            res = json.loads(raw.decode("utf-8"))
            self.assertEqual(hashlib.sha256(raw).hexdigest(), lock["sha256"])
            self.assertEqual(res["code_sha256"], code_sha)
            self.assertEqual(lock["code_sha256"], code_sha)
            self.assertEqual(res["calibration_sha256"], cal_sha)
            self.assertEqual(res["deviations_test_sha256"], dev_sha)
        res = json.loads((LAB / "test_results.json").read_text(encoding="utf-8"))
        self.assertEqual(res["years_read"], [1946, 2022])
        self.assertEqual(res["sample"]["t"], [2010, 2019])
        self.assertNotIn('"iso"', (LAB / "test_results.json").read_text(encoding="utf-8"))
        self.assertIn(res["primary"]["DS2_H1"]["verdict"], ("support", "no_support", "negative"))
        self.assertLess(json.loads((LAB / "test_results.lock").read_text())["locked_utc"],
                        json.loads((LAB / "h3_results.lock").read_text())["locked_utc"])

    def test_calibration_is_locked_and_holds_no_country_values(self):
        raw = (LAB / "calibration.json").read_bytes()
        lock = json.loads((LAB / "calibration.lock").read_text(encoding="utf-8"))
        self.assertEqual(hashlib.sha256(raw).hexdigest(), lock["sha256"])
        cal = json.loads(raw)
        self.assertEqual(cal["code_sha256"], lock["code_sha256"])
        self.assertEqual(hashlib.sha256((LAB / "calibrate.py").read_bytes()).hexdigest(), cal["code_sha256"])
        self.assertEqual(hashlib.sha256((LAB / "DEVIATIONS.md").read_bytes()).hexdigest(), cal["deviations_sha256"])
        prereg = json.loads((LAB / "prereg.lock").read_text(encoding="utf-8"))
        self.assertEqual(cal["preregistration_sha256"], prereg["sha256"])
        self.assertLessEqual(cal["years_read"][1], 2009)
        self.assertEqual(cal["sample"]["t"], [1996, 2006])
        self.assertNotIn(b'"iso"', raw)  # §8: no stage-2 value of a real country before the test
        self.assertNotIn(b'"rows"', raw)

    def test_zenodo_record_matches_the_lock(self):
        z = json.loads((LAB / "zenodo.json").read_text(encoding="utf-8"))
        lock = json.loads((LAB / "prereg.lock").read_text(encoding="utf-8"))
        self.assertEqual(z["sha256"], lock["sha256"])
        self.assertEqual(z["doi"], "10.5281/zenodo.24983805")
        self.assertNotIn("results", z)


class ReferenceImplementation(unittest.TestCase):
    def test_reference_results_are_current(self):
        self.assertEqual(M.reference(), REF)

    def test_result_is_labelled_synthetic(self):
        self.assertIn("SYNTHETIC", REF["label"])
        for sc in REF["scenarios"].values():
            self.assertIn("SYNTHETIC", sc["label"])

    def test_sats_1_and_2_hold_in_every_scenario(self):
        for name, checks in REF["sats"].items():
            for part, c in checks.items():
                self.assertTrue(all(c.values()), f"{name}/{part}")

    def test_stage_two_removes_no_flagged_country(self):
        for sc in REF["scenarios"].values():
            for part in ("calibration", "test"):
                e = sc[part]
                self.assertEqual(sum(v["n"] for v in e["levels"].values()), e["flagged"])
                self.assertEqual(sum(v["events"] for v in e["levels"].values()), e["events_flagged"])

    def test_thresholds_come_from_the_calibration_world(self):
        sc = REF["scenarios"]["default"]
        cal = sc["calibration"]["fixed_sensitivity"]
        self.assertGreaterEqual(cal["at_0_80"]["sensitivity_within_flagged"], 0.8 - 1e-12)
        self.assertGreaterEqual(cal["at_0_95"]["sensitivity_within_flagged"], 0.95 - 1e-12)

    def test_without_stage_two_signal_the_upper_level_is_no_better_than_chance(self):
        sc = REF["scenarios"]["no_signal"]["test"]
        strong = REF["scenarios"]["strong_signal"]["test"]
        self.assertLess(sc["levels"]["risk"]["ppv"], 2 * sc["base_rate_flagged"])
        self.assertGreater(strong["levels"]["risk"]["ppv"], 2 * strong["base_rate_flagged"])

    def test_invalid_parameters_are_rejected(self):
        for p in ({"x": 1}, {"signal": float("nan")}, {"n": 5}, {"n": 100.5}, {"seed": True}):
            with self.assertRaises(ValueError):
                M.run(p)


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class BrowserToolMatchesReference(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        r = subprocess.run(["node", "-e", NODE_SCRIPT, str(JS), json.dumps(M.SCENARIOS)],
                           capture_output=True, text=True, timeout=120)
        if r.returncode != 0:
            raise AssertionError(r.stderr)
        cls.out = json.loads(r.stdout)

    def test_generator(self):
        self.assertTrue(close(self.out["u"], REF["rng_vector"]["u"]))

    def test_every_scenario_is_identical(self):
        for k, v in REF["scenarios"].items():
            self.assertTrue(close(self.out["scenarios"][k], v), k)

    def test_invalid_parameters_are_rejected(self):
        self.assertEqual(set(self.out["bad"].values()), {"rejected"})


class ToolPage(unittest.TestCase):
    PAGES = (("laboratory/two-stage.html", "en"), ("laboratory/two-stage_sv.html", "sv"))

    def test_preview_has_tool_page_in_both_languages(self):
        lock = json.loads((LAB / "prereg.lock").read_text(encoding="utf-8"))
        for name, lang in self.PAGES:
            t = read_json(ROOT / "website" / "content" / lang / "site.json")["pages"]["two_stage"]
            html = (SITE / name).read_text(encoding="utf-8")
            self.assertIn(t["result_label"], html)
            self.assertIn('<script src="../assets/lab-two-stage.js" defer></script>', html)
            self.assertNotIn("<script>", html)
            self.assertIn('id="reference"', html)
            self.assertIn('id="ts-tool"', html)
            self.assertIn(lock["sha256"], html)
            self.assertIn("lab/two-stage-resilience/PREREGISTRATION.md", html)
        self.assertEqual((SITE / "assets/lab-two-stage.js").read_bytes(), JS.read_bytes())

    def test_page_names_no_real_country(self):
        text = (LAB / "reference_results.json").read_text(encoding="utf-8")
        for code in ("ALB", "BIH", "GEO", "MEX", "ZMB", "IDN", "MNG"):
            self.assertNotIn(code, text)
        for name, _ in self.PAGES:
            html = (SITE / name).read_text(encoding="utf-8")
            for word in ("Albania", "Georgia", "Mexico", "Zambia", "Indonesia", "Mongolia", "Bosnia"):
                self.assertNotIn(word, html, name)

    def test_lab_page_lists_the_planned_module_with_its_tool(self):
        html = (SITE / "laboratory/index.html").read_text(encoding="utf-8")
        future = html[html.index('id="future"'):html.index('id="levels"')]
        self.assertIn('id="fsri-lab-two-stage"', future)
        self.assertIn('href="../laboratory/two-stage.html"', future)

    def test_production_without_approval_has_no_tool(self):
        b = Builder("production", TMP / "prod-unused")
        b.approvals = {}
        self.assertFalse(any(e["id"] == "FSRI-TOOL-TWO-STAGE" for e, _ in b.visible("tools")),
                         "status alone must not publish without a recorded approval")

    def test_result_page_text_is_consistent_with_the_lock(self):
        res = json.loads((LAB / "test_results.json").read_text(encoding="utf-8"))["primary"]
        self.assertEqual(res["DS2_H1"]["verdict"], "no_support")
        for lang in ("en", "sv"):
            t = read_json(ROOT / "website" / "content" / lang / "site.json")["pages"]["two_stage"]
            text = json.dumps(t, ensure_ascii=False)
            for n in (res["n_flagged"], res["events"]):
                self.assertIn(str(n), text)
            self.assertEqual(len(t["learned"]), 5)
            self.assertIn("2025", t["nextstep"][1])  # the next hypothesis needs unseen years

    def test_hypothesis_board_lists_the_hypothesis(self):
        for name in ("index.html", "index_sv.html"):
            html = (ROOT / name).read_text(encoding="utf-8")
            board = html[html.index('<div class="lab-board">'):]
            first_col = board[:board.index('<div class="lab-col"', 30)]
            self.assertNotIn("FSRI-DEM-004", first_col, name)  # tested 2026-12-08: no support
            i = board.index('<span lang="en">Not supported</span>')
            not_supported = board[i:board.index('<div class="lab-col"', i)]
            self.assertIn("FSRI-DEM-004", not_supported, name)
            self.assertIn("Preregistered test on 2010–2019", not_supported)
            self.assertEqual(html.count("FSRI-DEM-004"), 2)  # en and sv title of the one card


class Register(unittest.TestCase):
    def test_planned_module_has_no_level_and_no_project(self):
        lab = read_json(REGISTRY / "lab.json")
        planned = [m for e in lab["entries"] for m in e.get("planned", []) if m["module_id"] == "FSRI-LAB-TWO-STAGE"]
        self.assertEqual(len(planned), 1)
        self.assertNotIn("level", planned[0])
        self.assertNotIn("projects", planned[0])
        self.assertEqual(planned[0]["tools"], ["FSRI-TOOL-TWO-STAGE"])
        tools = read_json(REGISTRY / "tools.json")
        entry = next(e for e in tools["entries"] if e["id"] == "FSRI-TOOL-TWO-STAGE")
        self.assertEqual(entry["publication_status"], "APPROVED_FOR_PUBLICATION")  # FSRI-B49

    def test_current_register_is_valid(self):
        self.assertEqual(regmod.check(regmod.load()), [])


if __name__ == "__main__":
    unittest.main()
