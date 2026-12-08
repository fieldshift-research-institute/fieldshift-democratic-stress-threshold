"""BrainShift method lab (FSRI-B33): reference implementation, browser port, pages and register agree.

The generator and the simulation use only +, -, *, / and sqrt, so Python and JavaScript give identical bits; the
reference file rounds derived numbers to 12 decimals, hence the tolerance 1e-9. The slow recovery check
(model.py --recovery --check, several minutes) runs only when FSRI_SLOW=1.
"""
import copy
import importlib.util
import json
import math
import os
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

LAB = ROOT / "lab" / "brainshift"
JS = ROOT / "website" / "assets" / "lab-brainshift.js"
REF = json.loads((LAB / "reference_results.json").read_text(encoding="utf-8"))
TOL = 1e-9
TMP = SITE = None

_spec = importlib.util.spec_from_file_location("brainshift_model", LAB / "model.py")
M = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(M)

NODE_SCRIPT = r"""
const m = require(process.argv[1]);
const ref = JSON.parse(require("fs").readFileSync(process.argv[2], "utf8"));
const r1 = new m.Rng(ref.rng_vector.seed), r2 = new m.Rng(ref.z_vector.seed);
const ss = ref.small_simulation;
const small = m.simulate(ss.model, ss.params, ss.conditions, ss.n_per_condition, ss.seed);
const pc = ref.parity_compare;
const grid = {v: [2.5, 1.0], a: 1.5, ter: 0.3, zr: 0.5};
const pcData = m.simulate("M1", grid, ["easy", "hard"], pc.n_per_condition, pc.data_seed);
const cmp = m.compare(pcData, ["easy", "hard"], pc.fit_seed, pc.eval_seed, {budget: pc.budget, sims: pc.sims, evalSims: pc.eval_sims});
const m3 = {};
for (const kind of ["stable", "gradual", "regime"]) {
  const bs = m.blockSeries(kind, 2.0, 0.4, 1.5, 0.3, 30, 80, 300, kind === "regime" ? 15 : undefined);
  m3[kind] = Object.assign({drift: bs.drift, y: bs.y}, m.compareM3(bs.y));
}
const imports = {};
const good = JSON.stringify(m.manifest({model: ss.model, params: ss.params, conditions: ss.conditions,
  n_per_condition: ss.n_per_condition, seed: ss.seed, dt: 0.005, t_max: 2.5}, small, null, "2026-12-08T00:00:00Z"));
const cases = {
  good: good,
  corrupt: good.slice(0, 40),
  too_large: " ".repeat(1048577),
  unknown_key: good.replace('"schema"', '"extra":1,"schema"'),
  nan_param: good.replace('"a":1.2', '"a":NaN'),
  out_of_range: good.replace('"a":1.2', '"a":99'),
  real_data: good.replace('"type":"SYNTHETIC"', '"type":"REAL"'),
};
for (const [k, text] of Object.entries(cases)) {
  try { const p = m.parseImport(text); imports[k] = {ok: true, expect: p.expect,
          reproduced: m.dataSha256(m.simulate(p.run.model, p.run.params, p.run.conditions, p.run.n_per_condition, p.run.seed, p.run.dt, p.run.t_max))}; }
  catch (e) { imports[k] = {ok: false, reason: String(e.message)}; }
}
process.stdout.write(JSON.stringify({
  u: Array.from({length: ref.rng_vector.u.length}, () => r1.u()),
  z: Array.from({length: ref.z_vector.z.length}, () => r2.z()),
  small: small, small_sha: m.dataSha256(small),
  compare: cmp, m3: m3, imports: imports,
  analytic: {p: m.ddmUpperProbability(2.0, 1.5, 0.75), t: m.ddmMeanDecisionTime(2.0, 1.5)},
}));
"""


def setUpModule():
    global TMP, SITE
    TMP = Path(tempfile.mkdtemp(prefix="fsri-bs-"))
    SITE = TMP / "site"
    build("preview", SITE)


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


class ReferenceImplementation(unittest.TestCase):
    def test_reference_results_are_current(self):
        r = subprocess.run([sys.executable, "-I", str(LAB / "model.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    @unittest.skipUnless(os.environ.get("FSRI_SLOW") == "1", "slow verdict-rate check; set FSRI_SLOW=1")
    def test_verdict_rates_are_current(self):
        r = subprocess.run([sys.executable, "-I", str(LAB / "model.py"), "--rates", "--check"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_verdict_rates_cover_every_scenario(self):
        rates = json.loads((LAB / "verdict_rates.json").read_text(encoding="utf-8"))
        self.assertEqual(rates["data_type"], "SYNTHETIC")
        self.assertEqual(rates["model_version"], REF["model_version"])
        self.assertEqual([s["scenario"] for s in rates["scenarios"]], [s[0] for s in M.RATE_SCENARIOS])
        for sc in rates["scenarios"]:
            self.assertEqual(sum(sc["h2_verdicts"].values()), len(M.RATE_SEEDS), sc["scenario"])

    @unittest.skipUnless(os.environ.get("FSRI_SLOW") == "1", "slow recovery check; set FSRI_SLOW=1")
    def test_recovery_results_are_current(self):
        r = subprocess.run([sys.executable, "-I", str(LAB / "model.py"), "--recovery", "--check"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_result_is_labelled_synthetic(self):
        self.assertTrue(REF["label"].startswith("Synthetic demonstration model."))
        self.assertEqual(REF["data_type"], "SYNTHETIC")
        self.assertEqual((REF["module_id"], REF["tool_id"], REF["decision"]),
                         ("FSRI-LAB-BRAINSHIFT", "FSRI-TOOL-BRAINSHIFT", "FSRI-B33"))
        self.assertEqual(REF["model_version"], (LAB / "VERSION").read_text(encoding="utf-8").strip())

    def test_sats_1_and_2(self):
        # Sats 1: with x0 = a/2 the choice probability is the logistic function of v*a
        for v, a in ((2.0, 1.5), (-1.0, 0.8), (0.3, 2.0)):
            self.assertAlmostEqual(M.ddm_upper_probability(v, a, a / 2), 1 / (1 + math.exp(-v * a)), places=12)
            # Sats 2: E[T] = (a / (2v)) tanh(va / 2)
            self.assertAlmostEqual(M.ddm_mean_decision_time(v, a), a / (2 * v) * math.tanh(v * a / 2), places=12)
        self.assertAlmostEqual(M.ddm_upper_probability(0.0, 2.0, 0.5), 0.25, places=12)
        self.assertAlmostEqual(M.ddm_mean_decision_time(0.0, 2.0), 1.0, places=12)

    def test_simulation_approaches_sats_1_and_2_as_time_step_shrinks(self):
        rows = REF["time_step"]
        p, t = REF["analytic"]["p_correct"], REF["analytic"]["mean_decision_time"]
        err_t = [abs(row["mean_dt_correct"] - t) for row in rows]
        self.assertLess(err_t[-1], err_t[0])
        for row in rows:  # Monte Carlo with 2000 trials: P within 4 binomial standard errors
            self.assertLess(abs(row["p_correct"] - p), 4 * math.sqrt(p * (1 - p) / 2000) + 0.01)

    def test_sats_3_nesting_is_bit_identical(self):
        self.assertIs(REF["nesting_bit_identical"], True)
        p = {"v": [1.1, -0.4], "a": 1.7, "zr": 0.5, "ter": 0.2, "lam": 0.0}
        self.assertEqual(M.simulate("M1", p, ["x", "y"], 40, 9), M.simulate("M2", p, ["x", "y"], 40, 9))

    def test_sats_4_scaling_leaves_the_noise_free_crossing_unchanged(self):
        # with sigma = 0 the scaled process (cv, ca, cx0) crosses at the same time (Sats 4, noise-free part)
        t1 = M.deterministic_crossing(6.0, 2.0, 1.0, 0.5)
        t2 = M.deterministic_crossing(12.0, 2.0, 2.0, 1.0)
        self.assertAlmostEqual(t1, t2, places=12)

    def test_sats_5_deterministic_crossing(self):
        v, lam, a, x0 = 6.0, 2.0, 1.0, 0.5
        t = M.deterministic_crossing(v, lam, a, x0)
        self.assertAlmostEqual(v / lam + (x0 - v / lam) * math.exp(-lam * t), a, places=12)
        self.assertIsNone(M.deterministic_crossing(1.0, 2.0, 1.0, 0.5))  # v / lam <= a: never reaches a

    def test_sats_6_forecasts_do_not_look_ahead(self):
        ys = REF["m3"]["regime"]["y"]
        for rule in ("stable", "gradual", "regime"):
            for t in (4, 10, 20):
                changed = ys[:t] + [y + 100.0 for y in ys[t:]]
                self.assertEqual(M.forecast(rule, ys[:t]), M.forecast(rule, changed[:t]))

    def test_censoring_keeps_omissions(self):
        c = REF["censoring"]
        self.assertEqual(c["trials"], 200)
        self.assertGreater(c["omissions"], 0)

    def test_m3_detects_only_the_built_in_switch(self):
        self.assertEqual(REF["m3"]["regime"]["h3"]["verdict"], "M3")
        self.assertNotEqual(REF["m3"]["stable"]["h3"]["verdict"], "M3")
        self.assertNotEqual(REF["m3"]["gradual"]["h3"]["verdict"], "M3")

    def test_short_data_is_insufficient(self):
        conds = ["easy", "hard"]
        data = M.simulate("M1", {"v": [2.0, 1.0], "a": 1.2, "zr": 0.5, "ter": 0.3}, conds, 30, 77)
        c = M.compare(data, conds, fit_seed=1, eval_seed=2, budget=4, sims=40, eval_sims=100)
        self.assertEqual(c["h1"]["verdict"], "INSUFFICIENT_DATA")
        self.assertEqual(c["h2"]["verdict"], "INSUFFICIENT_DATA")

    def test_reference_and_recovery_m1_runs_are_not_classified_as_m2(self):
        # Only these fixed runs. The rule can wrongly prefer M2 on M1 data by chance: verdict_rates.json measures how
        # often (FSRI-B34 follow-up), and the page states it next to the comparison.
        self.assertNotEqual(REF["parity_compare"]["h2"]["verdict"], "M2")
        rec_path = LAB / "recovery_results.json"
        if rec_path.exists():
            rec = json.loads(rec_path.read_text(encoding="utf-8"))
            for run in rec["model_recovery"]["runs"]:
                if run["generator"] == "M1":
                    self.assertNotEqual(run["h2"]["verdict"], "M2", run)

    def test_m3_power_is_reported_honestly(self):
        rec_path = LAB / "recovery_results.json"
        if not rec_path.exists():
            self.skipTest("no recovery results")
        p = json.loads(rec_path.read_text(encoding="utf-8"))["m3_power"]["verdicts"]
        for kind in ("stable", "gradual", "regime"):
            self.assertEqual(sum(p[kind].values()), 40, kind)
        self.assertGreater(p["regime"].get("M3", 0), p["stable"].get("M3", 0))
        self.assertEqual(p["gradual"].get("M3", 0), 0)

    def test_invalid_parameters_are_rejected(self):
        for p in ({"v": [float("nan")], "a": 1.0, "zr": 0.5, "ter": 0.3},
                  {"v": [1.0], "a": 99.0, "zr": 0.5, "ter": 0.3},
                  {"v": [1.0], "a": 1.0, "zr": 0.5, "ter": float("inf")}):
            with self.assertRaises(ValueError):
                M.simulate("M1", p, ["c"], 10, 1)
        with self.assertRaises(ValueError):
            M.simulate("M1", {"v": [1.0], "a": 1.0, "zr": 0.5, "ter": 0.3}, ["c"], 10, 1, 0.003, 2.5)


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class BrowserToolMatchesReference(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        r = subprocess.run(["node", "-e", NODE_SCRIPT, str(JS), str(LAB / "reference_results.json")],
                           capture_output=True, text=True, check=True)
        cls.got = json.loads(r.stdout)

    def close(self, a, b, where):
        if isinstance(a, dict):
            for k in a:
                self.assertIn(k, b, f"{where}.{k}")
                self.close(a[k], b[k], f"{where}.{k}")
        elif isinstance(a, list):
            self.assertEqual(len(a), len(b), where)
            for i, (x, y) in enumerate(zip(a, b)):
                self.close(x, y, f"{where}[{i}]")
        elif isinstance(a, (bool, str)) or a is None:
            self.assertEqual(a, b, where)
        else:
            self.assertLessEqual(abs(a - b), TOL, where)

    def test_generator_and_increments(self):
        self.close(REF["rng_vector"]["u"], self.got["u"], "u")
        self.close(REF["z_vector"]["z"], self.got["z"], "z")

    def test_simulation_and_hash_are_identical(self):
        ss = REF["small_simulation"]
        self.close(ss["trials"], self.got["small"], "small_simulation")
        self.assertEqual(ss["csv_sha256"], self.got["small_sha"])

    def test_model_comparison_is_identical(self):
        pc, got = REF["parity_compare"], self.got["compare"]
        self.close(pc["m0"], got["m0"], "m0")
        for k in ("m1", "m2"):
            self.close(pc[k]["params"], got[k]["params"], f"{k}.params")
            self.close(pc[k]["train_neg_log_score"], got[k]["train_neg_log_score"], f"{k}.train")
            self.close(pc[k]["test_mean_log_score"], got[k]["test_mean_log_score"], f"{k}.test")
            self.assertEqual(pc[k]["evaluations"], got[k]["evaluations"])
        self.close(pc["h1"], got["h1"], "h1")
        self.close(pc["h2"], got["h2"], "h2")

    def test_m3_is_identical(self):
        for kind, ref in REF["m3"].items():
            self.close(ref["drift"], self.got["m3"][kind]["drift"], f"{kind}.drift")
            self.close(ref["y"], self.got["m3"][kind]["y"], f"{kind}.y")
            self.close(ref["mse"], self.got["m3"][kind]["mse"], f"{kind}.mse")
            self.assertEqual(ref["reference_rule"], self.got["m3"][kind]["reference_rule"])
            self.close(ref["h3"], self.got["m3"][kind]["h3"], f"{kind}.h3")

    def test_analytic_formulas_match(self):
        self.close(REF["analytic"]["p_correct"], self.got["analytic"]["p"], "p")
        self.close(REF["analytic"]["mean_decision_time"], self.got["analytic"]["t"], "t")

    def test_import_reproduces_and_rejects_bad_files(self):
        im = self.got["imports"]
        self.assertTrue(im["good"]["ok"], im["good"])
        self.assertEqual(im["good"]["expect"], im["good"]["reproduced"])
        self.assertEqual(im["good"]["expect"], REF["small_simulation"]["csv_sha256"])
        for k in ("corrupt", "too_large", "unknown_key", "nan_param", "out_of_range", "real_data"):
            self.assertFalse(im[k]["ok"], k)


class ToolPage(unittest.TestCase):
    PAGES = (("laboratory/brainshift.html", "en"), ("laboratory/brainshift_sv.html", "sv"))

    def test_preview_has_tool_page_in_both_languages(self):
        for name, lang in self.PAGES:
            t = read_json(ROOT / "website" / "content" / lang / "site.json")["pages"]["brainshift"]
            html = (SITE / name).read_text(encoding="utf-8")
            self.assertIn(t["result_label"], html)
            self.assertNotIn('class="preview-mark"', html)  # tool approved (FSRI-B34)
            self.assertIn('<script src="../assets/lab-brainshift.js" defer></script>', html)
            self.assertNotIn("<script>", html)
            self.assertIn('id="reference"', html)  # static fallback without JavaScript
            self.assertIn('id="bs-tool"', html)
        self.assertEqual((SITE / "assets/lab-brainshift.js").read_bytes(), JS.read_bytes())

    def test_page_states_the_measured_verdict_rates(self):
        rates = json.loads((LAB / "verdict_rates.json").read_text(encoding="utf-8"))
        m1_m2 = sum(sc["h2_verdicts"].get("M2", 0) for sc in rates["scenarios"] if sc["generator"] == "M1")
        m1_n = sum(sum(sc["h2_verdicts"].values()) for sc in rates["scenarios"] if sc["generator"] == "M1")
        for name, lang in self.PAGES:
            html = (SITE / name).read_text(encoding="utf-8")
            caveat = html[html.index('id="bs-caveat"'):]
            caveat = caveat[:caveat.index("</p>")]
            self.assertIn(f"{m1_m2} ", caveat, name)
            self.assertIn(f" {m1_n} ", caveat, name)
            self.assertIn('id="verdict-rates"', html, name)
            self.assertLess(html.index('id="bs-caveat"'), html.index('id="bs-compare"'), name)

    def test_label_is_on_the_page(self):
        for name, lang in self.PAGES:
            t = read_json(ROOT / "website" / "content" / lang / "site.json")["pages"]["brainshift"]
            html = (SITE / name).read_text(encoding="utf-8")
            first = t["label_text"].split(".")[0]
            self.assertIn(first, html, name)

    def test_lab_page_lists_the_planned_module_with_its_tool(self):
        html = (SITE / "laboratory/index.html").read_text(encoding="utf-8")
        future = html[html.index('id="future"'):html.index('id="levels"')]
        self.assertIn('id="fsri-lab-brainshift"', future)
        self.assertIn('href="../laboratory/brainshift.html"', future)

    def test_approved_tool_is_publishable_in_production(self):
        b = Builder("production", TMP / "prod-unused")
        self.assertTrue(any(e["id"] == "FSRI-TOOL-BRAINSHIFT" for e, _ in b.visible("tools")))

    def test_production_without_approval_has_no_tool(self):
        tools = read_json(REGISTRY / "tools.json")
        entry = next(e for e in tools["entries"] if e["id"] == "FSRI-TOOL-BRAINSHIFT")
        review = dict(copy.deepcopy(entry), publication_status="OWNER_REVIEW")
        self.assertFalse(Builder("production", TMP / "prod-unused").decide(review).publish)
        # the approval is bound to the content hash: changed content is withheld until approved again
        changed = dict(copy.deepcopy(entry), name={"en": "Changed", "sv": "Ändrad"})
        self.assertFalse(Builder("production", TMP / "prod-unused").decide(changed).publish)

class Register(unittest.TestCase):
    def test_planned_module_has_no_level_and_no_project(self):
        lab = read_json(REGISTRY / "lab.json")
        planned = [m for e in lab["entries"] for m in e.get("planned", []) if m["module_id"] == "FSRI-LAB-BRAINSHIFT"]
        self.assertEqual(len(planned), 1)
        self.assertNotIn("level", planned[0])
        self.assertNotIn("projects", planned[0])
        self.assertEqual(planned[0]["tools"], ["FSRI-TOOL-BRAINSHIFT"])
        modules = [m["module_id"] for e in lab["entries"] for m in e["modules"]]
        self.assertNotIn("FSRI-LAB-BRAINSHIFT", modules)
        projects = read_json(REGISTRY / "projects.json")
        self.assertFalse(any("BRAINSHIFT" in e["id"] for e in projects["entries"]))
        tools = read_json(REGISTRY / "tools.json")
        self.assertNotIn("project", next(e for e in tools["entries"] if e["id"] == "FSRI-TOOL-BRAINSHIFT"))

    def test_registry_rejects_unknown_planned_tool(self):
        reg = regmod.load()
        lab = copy.deepcopy(reg.files["lab"])
        m = next(m for e in lab["entries"] for m in e.get("planned", []) if m["module_id"] == "FSRI-LAB-BRAINSHIFT")
        m["tools"] = ["FSRI-TOOL-DOES-NOT-EXIST"]
        reg.files["lab"] = lab
        reg.by_type["lab"] = lab["entries"]
        self.assertTrue(any("unknown tool FSRI-TOOL-DOES-NOT-EXIST" in e for e in regmod.check(reg)))

    def test_current_register_is_valid(self):
        self.assertEqual(regmod.check(regmod.load()), [])


if __name__ == "__main__":
    unittest.main()
