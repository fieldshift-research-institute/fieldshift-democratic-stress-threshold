"""Economic Security & Transition Capacity: the preview-only deepening under CapacityShift (FSRI-B45).

Checks the rule sets and their boundaries, the reference implementation (propositions, falsification tests, parameter
recovery) and its browser port (the same results at relative tolerance 1e-9), the feature flags and the fail-closed
production build, the case's evidence register, and the pages: practical value second, language parity, the
not-a-calculator notice, no hardcoded test status, no opinion title in headings or leads, no private links, and that
the shared CapacityShift register and the PPIR entrance inputs are untouched.
"""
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
sys.path.insert(0, str(ROOT / "lab" / "capacityshift-cases"))

from fsri_engine import icd, ppir  # noqa: E402
from fsri_engine.build import build  # noqa: E402
import register as R  # noqa: E402

D = ROOT / "lab" / "economic-security-transition-capacity"
A = ROOT / "website" / "assets"
_spec = importlib.util.spec_from_file_location("icd_reference_model", D / "model.py")  # own name: no clash with other "model"
MD = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(MD)

TMP = SITE = PROD = None
PAGES = [icd.path_of(s) for _k, s, _x in icd.PAGES]
SIM_PAGES = [icd.path_of(s) for _k, s, x in icd.PAGES if x]


def setUpModule():
    global TMP, SITE, PROD
    TMP = Path(tempfile.mkdtemp(prefix="fsri-icd-"))
    SITE, PROD = TMP / "site", TMP / "prod"
    build("preview", SITE)
    build("production", PROD)


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


def read(rel, site=None):
    return ((site or SITE) / rel).read_text(encoding="utf-8")


def visible(html):
    html = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.S)
    html = re.sub(r'data-[a-z-]+="[^"]*"', " ", html)
    return re.sub(r"<[^>]+>", " ", html)


class RuleSets(unittest.TestCase):
    def setUp(self):
        self.r = MD.load_policy("SE-UI-2025-10")
        self.h = MD.load_policy("HYPOTHETICAL-NO-STEP-DOWN")

    def test_kinds_and_sources(self):
        self.assertEqual(self.r["kind"], "VERIFIED")
        self.assertEqual(self.h["kind"], "HYPOTHETICAL")
        self.assertEqual(self.h["step_downs"], [])
        for s in self.r["sources"]:
            self.assertTrue(s["url"].startswith("https://"))
            self.assertEqual(s["read_on"], "2026-12-12")
        self.assertIsNone(self.r["monthly_base_floor_sek"])
        for key in ("period_days", "alternative_rule", "levels_pct", "step_downs", "monthly_base_cap_sek", "days_per_month"):
            self.assertIn(key, self.r["parameter_sources"])

    def test_day_boundaries(self):
        days = {m: MD.benefit_days(self.r, m, 132000, m) for m in (3, 4, 7, 8, 10, 11, 12)}
        self.assertEqual(days, {3: 0, 4: 100, 7: 100, 8: 200, 10: 200, 11: 300, 12: 300})
        self.assertEqual(MD.benefit_days(self.r, 4, 60000, 4), 66)
        self.assertEqual(MD.benefit_days(self.r, 3, 60000, 3), 0)
        self.assertIsNone(MD.benefit_days(self.r, None, 132000, 12))  # missing is not zero

    def test_level_boundaries_and_cap(self):
        self.assertEqual([MD.level_pct(self.r, "MEMBER_12", d) for d in (1, 100, 101, 200, 201)], [80, 80, 70, 70, 65])
        self.assertEqual([MD.level_pct(self.h, "MEMBER_12", d) for d in (101, 201)], [80, 80])
        self.assertEqual(MD.monthly_base(self.r, 600000), 34000)
        self.assertEqual(MD.monthly_base(self.r, 120000), 10000)

    def test_exhaustion_is_none_not_zero(self):
        rich = dict(MD.DEFAULT_MARGIN, buffer=10 ** 7)
        self.assertIsNone(MD.margin_path(self.r, rich)["buffer_exhausted_month"])


class Reference(unittest.TestCase):
    def test_model_check_reproduces_reference(self):
        r = subprocess.run([sys.executable, "-I", str(D / "model.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_reference_statuses(self):
        ref = json.loads((D / "reference_results.json").read_text(encoding="utf-8"))
        st = {t["id"]: t["status"] for t in ref["falsification"]}
        self.assertEqual(st.pop("I"), "NOT_APPLICABLE")
        self.assertEqual(set(st.values()), {"PASS"}, st)
        pr = {r["id"]: r["status"] for r in ref["parameter_recovery"]}
        self.assertEqual(pr["N2000-bC0"], "PASS")
        self.assertEqual(pr["N2000-bC05"], "PASS")
        self.assertEqual(pr["N2000-bC05-me05"], "LIMITATION_SHOWN")  # an expected limitation is never a pass

    def test_mass_conservation_and_benchmark(self):
        r = MD.load_policy("SE-UI-2025-10")
        for row in MD.transitions(r, MD.DEFAULT_PROFILE, 36):
            self.assertAlmostEqual(sum(row[k] for k in ("U", "E", "T", "K", "A", "X")), 1.0, places=12)
        p = dict(MD.DEFAULT_PROFILE, delta={k: 0.0 for k in MD.STATES}, beta_I=0.0, beta_C=0.0, sep_E=0.0, sep_T=0.0,
                 perm_T=0.0, end_K=0.0, to_E_K=0.0, back_A=0.0)
        pr = MD.exit_probs(p, 0, 0.0, 0.0)
        h = sum(pr)
        for row in MD.transitions(r, p, 24):
            s = (1 - h) ** row["t"]
            self.assertAlmostEqual(row["first_spell_survival"], s, places=12)
            for j, pj in zip(MD.STATES, pr):
                self.assertAlmostEqual(row[f"cif_{j}"], pj / h * (1 - s), places=12)

    def test_selection_and_channel_split(self):
        hz = MD.selection_hazards([0.25, 0.05], [0.5, 0.5], 12)
        self.assertTrue(all(b < a for a, b in zip(hz, hz[1:])))
        c = MD.channels(MD.DEFAULT_CHANNELS)
        self.assertAlmostEqual(c["total"], 0.0, places=15)
        self.assertGreater(c["incentive_marginal"], 0)
        self.assertLess(c["capacity_marginal"], 0)
        self.assertTrue(c["divergence"])


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class BrowserPort(unittest.TestCase):
    SCRIPT = r"""
const root = process.argv[1], M = require(root + "/website/assets/lab-icd-model.js"), fs = require("fs");
const rd = p => JSON.parse(fs.readFileSync(root + "/lab/economic-security-transition-capacity/policy/" + p, "utf8"));
const r = rd("se-ui-2025-10.json"), h = rd("hypothetical-no-step-down.json");
const g = new M.Rng(12345), n = new M.Rng(99);
const bd = {}; [3,4,7,8,10,11,12].forEach(m => bd["months_" + m] = M.benefitDays(r, m, 132000, m));
bd.alt_rule_4_consecutive_low_total = M.benefitDays(r, 4, 60000, 4); bd.not_eligible = M.benefitDays(r, 3, 60000, 3);
bd.missing = M.benefitDays(r, null, 132000, 12);
const lv = {}; [1,100,101,200,201,300].forEach(d => lv["day_" + d] = M.levelPct(r, "MEMBER_12", d));
[1,101,201].forEach(d => lv["member6_day_" + d] = M.levelPct(r, "MEMBER_6", d));
const mb = {}; [120000,408000,600000].forEach(i => mb["income_" + i] = M.monthlyBase(r, i));
const pick = rows => [0,3,6,12,24,36].map(t => rows[t]);
const F = M.falsificationTests(20261212, 40, 800, () => M.displacementCheck(r)); F.ids.forEach(id => F.run(id));
process.stdout.write(JSON.stringify({model_version: M.MODEL_VERSION,
  rng_first_five: [0,1,2,3,4].map(() => g.uniform()), rng_normals: [0,1,2,3].map(() => n.normal()),
  boundary: {days: bd, levels: lv, monthly_base: mb},
  margins: {"SE-UI-2025-10": M.marginPath(r, M.DEFAULT_MARGIN), "HYPOTHETICAL-NO-STEP-DOWN": M.marginPath(h, M.DEFAULT_MARGIN)},
  transitions: {"SE-UI-2025-10": pick(M.transitions(r, M.DEFAULT_PROFILE, 36)), "HYPOTHETICAL-NO-STEP-DOWN": pick(M.transitions(h, M.DEFAULT_PROFILE, 36))},
  channels: M.channels(M.DEFAULT_CHANNELS), selection_hazards: M.selectionHazards([0.25,0.05],[0.5,0.5],12),
  falsification: F.results, parameter_recovery: M.RECOVERY_SCENARIOS.map((sc, k) => M.recoveryScenario(7, 100, k, sc)),
  acceptance: M.ACCEPTANCE}));
"""

    def test_js_reproduces_python_reference(self):
        out = subprocess.run(["node", "-e", self.SCRIPT, str(ROOT)], capture_output=True, text=True, check=True).stdout
        js = json.loads(out)
        ref = json.loads((D / "reference_results.json").read_text(encoding="utf-8"))
        self.assertEqual(set(js), set(ref))
        for key in ref:
            self.assertTrue(MD._close(js[key], ref[key], 1e-9), key)


class Flags(unittest.TestCase):
    def write(self, flags):
        p = TMP / "flags.json"
        p.write_text(json.dumps({"flags": flags}), encoding="utf-8")
        return p

    def test_fail_closed(self):
        ok = {"ICD_ENTRANCE_PREVIEW": True, "ICD_SIMULATORS_PREVIEW": True, "ICD_EMPIRICAL_DATA": False, "ICD_DATA_COLLECTION": False}
        icd.load_flags(self.write(ok))
        for bad in ({**ok, "ICD_EMPIRICAL_DATA": True}, {**ok, "ICD_DATA_COLLECTION": True},
                    {**ok, "ICD_ENTRANCE_PREVIEW": False}, {**ok, "ICD_EXTRA": False}, {**ok, "ICD_SIMULATORS_PREVIEW": "yes"}):
            with self.assertRaises(icd.FlagError):
                icd.load_flags(self.write(bad))
        self.assertEqual(icd.enabled_pages("production", ok), ())
        self.assertEqual(len(icd.enabled_pages("preview", ok)), len(icd.PAGES))
        self.assertTrue(all(not x for _k, _s, x in icd.enabled_pages("preview", {**ok, "ICD_SIMULATORS_PREVIEW": False})))

    def test_committed_flags(self):
        f = icd.load_flags()
        self.assertFalse(f["ICD_EMPIRICAL_DATA"])
        self.assertFalse(f["ICD_DATA_COLLECTION"])

    def test_status(self):
        s = json.loads((D / "governance" / "status.json").read_text(encoding="utf-8"))
        self.assertEqual((s["publication"], s["scientific"]), ("OWNER_REVIEW", "CONCEPT"))
        self.assertIsNone(s["fsri_id"])
        self.assertFalse(s["upcoming_research"])
        self.assertEqual(s["parent_module"], "FSRI-LAB-CAPACITYSHIFT")


class Production(unittest.TestCase):
    def test_no_icd_file_in_production(self):
        files = [p.relative_to(PROD).as_posix() for p in PROD.rglob("*") if p.is_file()]
        self.assertEqual([f for f in files if icd.is_icd_file(f)], [])
        for f in files:
            if f.endswith(".html"):
                self.assertNotIn("icd-card", read(f, PROD), f)

    def test_ppir_inputs_untouched(self):
        """The ICD files are no PPIR input, so the owner's PPIR approvals stay valid."""
        for key, inputs in ppir.PAGE_INPUTS.items():
            for rel in inputs:
                self.assertNotIn(icd.SLUG, rel)
                self.assertFalse(rel.startswith("website/assets/lab-icd"), rel)
        out = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--", "lab/capacityshift-cases"],
                             capture_output=True, text=True).stdout
        self.assertEqual(out.strip(), "")


class Register(unittest.TestCase):
    def test_validates_with_shared_code(self):
        recs = R.load(D / "evidence.jsonl")
        state = R.validate(recs)
        self.assertEqual(state["cases"], ["PROVISIONAL-SE-UI-2025"])
        self.assertEqual(set(state["hypotheses"]), {f"ICD-H{i}" for i in range(1, 9)})
        self.assertTrue(all(v == "PROPOSED" for v in state["hypotheses"].values()))
        self.assertEqual(state["claims"]["SE-UI-07"], "UNKNOWN")
        self.assertEqual(state["claims"]["SE-UI-10"], "CONTRADICTED")
        self.assertEqual(state["claims"]["SE-UI-11"], "REPORTED")

    def test_no_private_links_in_files(self):
        for p in list(D.rglob("*")) + [A / f for f in icd.ASSET_FILES] + [ROOT / "tools" / "fsri_engine" / "icd.py"]:
            if p.is_file() and p.suffix in (".json", ".jsonl", ".md", ".py", ".js", ".css"):
                text = p.read_text(encoding="utf-8").lower()
                for host in R.INTERNAL_HOSTS:
                    self.assertNotIn(host, text, p)


class Pages(unittest.TestCase):
    def test_all_pages_both_languages(self):
        for base in PAGES:
            for lang in ("", "_sv"):
                self.assertTrue((SITE / f"{base}{lang}.html").is_file(), base + lang)

    def test_practical_value_second(self):
        for base in PAGES:
            for lang in ("", "_sv"):
                ids = re.findall(r'<section class="section" id="([^"]+)"', read(f"{base}{lang}.html"))
                self.assertEqual(ids[:2], ["about-module", "practical-value"], base + lang)

    def test_simulators_say_not_a_calculator_and_synthetic(self):
        for lang, sv in (("", False), ("_sv", True)):
            t = json.loads((D / "text" / ("sv.json" if sv else "en.json")).read_text(encoding="utf-8"))
            for key in ("policy", "transitions"):
                html = read(f"{icd.path_of(dict((k, s) for k, s, _x in icd.PAGES)[key])}{lang}.html")
                self.assertIn(t["not_calculator"].split(".")[0], visible(html))
            for base in SIM_PAGES:
                self.assertIn(t["synthetic_heading"], visible(read(f"{base}{lang}.html")))

    def test_no_hardcoded_test_status(self):
        for lang in ("", "_sv"):
            html = visible(read(f"{icd.path_of('-test-panel')}{lang}.html"))
            for word in ("PASS", "FAIL"):
                # the words appear only in the explanation of statuses, never as a result row
                self.assertNotRegex(html, rf"\b(F-[A-J]|PR-N\d+|M\d-[A-Z-]+|R-[A-Z]+)\b[^<]{{0,80}}\b{word}\b")
        ui = (A / "lab-icd-ui.js").read_text(encoding="utf-8")
        self.assertNotRegex(ui, r'status:\s*"PASS"')

    def test_neutral_headings(self):
        """The opinion piece is never quoted in a heading, lead or title."""
        banned = ("fiasko", "fiasco", "tidö", "tido")
        for base in PAGES:
            for lang in ("", "_sv"):
                html = read(f"{base}{lang}.html")
                heads = " ".join(re.findall(r"<(?:h1|h2|h3|title)[^>]*>(.*?)</", html, flags=re.S))
                leads = " ".join(re.findall(r'<p class="lead">(.*?)</p>', html, flags=re.S))
                for word in banned:
                    self.assertNotIn(word, (heads + leads).lower(), base + lang)

    def test_internal_claims_not_shown(self):
        for lang in ("", "_sv"):
            self.assertNotIn("SE-UI-11", read(f"{icd.path_of('-case-study-2025')}{lang}.html"))

    def test_no_upcoming_research_or_fsri_id(self):
        for base in PAGES:
            html = read(f"{base}.html")
            self.assertNotIn("UPCOMING_RESEARCH", html)
            self.assertNotRegex(visible(html), r"FSRI-(?:LAB|PRJ|TOOL)-ICD")

    def test_card_inside_capacityshift(self):
        lab = read("laboratory/index.html")
        self.assertIn('id="icd-card"', lab)
        card = lab[lab.index('id="fsri-lab-capacityshift"'):]
        self.assertIn('id="icd-card"', card[:card.index("</article>")])

    def test_scripts_only_on_simulator_pages(self):
        for base in PAGES:
            html = read(f"{base}.html")
            has = "lab-icd-ui.js" in html
            self.assertEqual(has, base in SIM_PAGES, base)


if __name__ == "__main__":
    unittest.main()
