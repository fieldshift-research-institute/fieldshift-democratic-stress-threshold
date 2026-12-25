"""CapacityShift demonstration tools and case register (FSRI-B31).

Checks that the reference implementations satisfy the results in their MODEL.md, that the browser ports give the
same numbers (tolerance 1e-9), that the pages carry the required label, that the tools stay out of production
without approval, and that the case register is append-only and enforces its status machine.
"""
import copy
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "lab" / "capacityshift-cases"))

from fsri_engine.build import Builder, build  # noqa: E402
import register as R  # noqa: E402

PI = ROOT / "lab" / "power-index"
CF = ROOT / "lab" / "conflict-feedback"
PI_REF = json.loads((PI / "reference_results.json").read_text(encoding="utf-8"))
CF_REF = json.loads((CF / "reference_results.json").read_text(encoding="utf-8"))
LABEL = ("Synthetic demonstration model. Parameters are illustrative and do not represent empirical estimates "
         "of real-world political actors.")
TOOLS = ("FSRI-TOOL-POWER-INDEX", "FSRI-TOOL-CONFLICT-FEEDBACK")
TOL = 1e-9
TMP = SITE = None


def setUpModule():
    global TMP, SITE
    TMP = Path(tempfile.mkdtemp(prefix="fsri-ppir-"))
    SITE = TMP / "site"
    build("preview", SITE)


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


def close(test, a, b, where):
    if isinstance(a, dict):
        for k in a:
            close(test, a[k], b[k], f"{where}.{k}")
    elif isinstance(a, list):
        test.assertEqual(len(a), len(b), where)
        for i, (x, y) in enumerate(zip(a, b)):
            close(test, x, y, f"{where}[{i}]")
    elif isinstance(a, bool) or a is None or isinstance(a, str):
        test.assertEqual(a, b, where)
    else:
        test.assertLessEqual(abs(a - b), TOL, where)


class ReferenceImplementations(unittest.TestCase):
    def test_reference_results_are_current(self):
        for d in (PI, CF):
            r = subprocess.run([sys.executable, "-I", str(d / "model.py"), "--check"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_label_is_exact(self):
        self.assertEqual(PI_REF["label"], LABEL)
        self.assertEqual(CF_REF["label"], LABEL)

    def test_power_index_results(self):
        sys.path.insert(0, str(PI))
        import model as pim
        sys.path.remove(str(PI))
        sys.modules.pop("model", None)
        for c in PI_REF["cases"]:
            n = len(c["weights"])
            v = pim.value_table(c["weights"], c["quota"], [tuple(p) for p in c["forbidden"]])
            for m in range(1 << n):  # Sats 1: monotone
                for i in range(n):
                    self.assertLessEqual(v[m], v[m | 1 << i])
            if c["grand_coalition_wins"]:  # Sats 2: efficiency
                self.assertAlmostEqual(sum(c["shapley_shubik"]), 1, places=9)
                self.assertAlmostEqual(sum(c["banzhaf"]), 1, places=9)
            else:  # Sats 5
                self.assertEqual(c["swings"], [0] * n)
            for i in c["dummies"]:  # Sats 3
                self.assertEqual(c["banzhaf"][i], 0)
                self.assertEqual(c["shapley_shubik"][i], 0)
        with self.assertRaises(ValueError):
            pim.value_table([1] * 11, 6, [])
        with self.assertRaises(ValueError):
            pim.value_table([1, 2], 0, [])

    def test_restriction_changes_power(self):
        free, restricted = PI_REF["cases"][3], PI_REF["cases"][4]
        self.assertEqual(free["weights"], restricted["weights"])
        self.assertNotEqual(free["banzhaf"], restricted["banzhaf"])
        # the largest party loses power when it cannot govern with the second largest
        self.assertLess(restricted["banzhaf"][0], free["banzhaf"][0])

    def test_conflict_feedback_results(self):
        for c in CF_REF["cases"]:
            p = c["params"]
            tr, det = p["a"] + p["c"], p["a"] * p["c"] - p["b"] * p["d"]
            self.assertAlmostEqual(c["trace"], tr, places=10)
            self.assertAlmostEqual(c["determinant"], det, places=10)
            for e in c["eigenvalues"]:  # Sats 1: lambda solves lambda^2 - T lambda + D = 0
                z = complex(e["re"], e["im"])
                self.assertLess(abs(z * z - tr * z + det), 1e-9)
            if c["eigenvalues"][0]["im"]:
                self.assertAlmostEqual(c["spectral_radius"] ** 2, det, places=9)
            self.assertEqual(c["linear_stable"], c["spectral_radius"] < 1)
            end = c["path_at"][str(p["steps"])]
            if c["linear_stable"] and c["clipping"]["steps_with_clipping"] == 0:  # Sats 2: error shrinks like rho^t
                for x, y in zip(c["fixed_point_unclipped"], end):
                    self.assertLess(abs(x - y), 2 * c["spectral_radius"] ** p["steps"] + 1e-9)
            if c["row_sum_norm"] < 1 and c["fixed_point_inside_box"]:  # Sats 4
                for x, y in zip(c["fixed_point_unclipped"], end):
                    self.assertLess(abs(x - y), 1e-4)
        self.assertTrue(any(c["clipping"]["steps_with_clipping"] for c in CF_REF["cases"]))
        self.assertTrue(any(not c["linear_stable"] for c in CF_REF["cases"]))


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class BrowserToolsMatchReference(unittest.TestCase):
    def node(self, script, js):
        r = subprocess.run(["node", "-e", script, str(js)], capture_output=True, text=True, check=True)
        return json.loads(r.stdout)

    def test_power_index(self):
        script = ("const m=require(process.argv[1]);const cases=" + json.dumps(PI_REF["cases"]) +
                  ";process.stdout.write(JSON.stringify(cases.map(c=>m.indices(c.weights,c.quota,c.forbidden))));")
        got = self.node(script, ROOT / "website/assets/lab-power-index.js")
        for c, g in zip(PI_REF["cases"], got):
            want = {k: v for k, v in c.items() if k != "name"}
            close(self, want, g, c["name"])

    def test_conflict_feedback(self):
        script = ("const m=require(process.argv[1]);const cases=" + json.dumps([c["params"] for c in CF_REF["cases"]]) +
                  ";process.stdout.write(JSON.stringify(cases.map(p=>m.analyse(p.a,p.b,p.c,p.d,p.uA,p.uB,p.A0,p.B0,p.steps))));")
        got = self.node(script, ROOT / "website/assets/lab-conflict-feedback.js")
        for c, g in zip(CF_REF["cases"], got):
            want = {k: v for k, v in c.items() if k != "params"}
            close(self, want, g, str(c["params"]))


class ToolPages(unittest.TestCase):
    PAGES = (("laboratory/power-index.html", "lab-power-index.js", LABEL),
             ("laboratory/power-index_sv.html", "lab-power-index.js", "Syntetisk demonstrationsmodell."),
             ("laboratory/conflict-feedback.html", "lab-conflict-feedback.js", LABEL),
             ("laboratory/conflict-feedback_sv.html", "lab-conflict-feedback.js", "Syntetisk demonstrationsmodell."))

    def test_preview_has_pages_in_both_languages(self):
        for name, js, label in self.PAGES:
            html = (SITE / name).read_text(encoding="utf-8")
            self.assertIn(label, html, name)
            self.assertIn('class="preview-mark"', html, name)  # not approved yet: preview only until G5
            self.assertIn(f'<script src="../assets/{js}" defer></script>', html, name)
            self.assertNotIn("<script>", html, name)
            self.assertIn('id="reference"', html, name)  # static fallback without JavaScript
            self.assertEqual((SITE / "assets" / js).read_bytes(), (ROOT / "website/assets" / js).read_bytes())

    def test_lab_page_links_tools_under_capacityshift(self):
        html = (SITE / "laboratory/index.html").read_text(encoding="utf-8")
        card = html[html.index('id="fsri-lab-capacityshift"'):]
        card = card[:card.index("</article>")]
        self.assertIn('href="../laboratory/power-index.html"', card)
        self.assertIn('href="../laboratory/conflict-feedback.html"', card)

    def test_no_new_module_and_no_new_status(self):
        lab = json.loads((ROOT / "website/registry/lab.json").read_text(encoding="utf-8"))["entries"][0]
        ids = [m["module_id"] for m in lab["modules"]] + [m["module_id"] for m in lab["planned"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertFalse(any("PPIR" in i or "POLITICAL-POWER" in i for i in ids))
        text = json.dumps(lab) + (ROOT / "website/registry/tools.json").read_text(encoding="utf-8")
        self.assertNotIn("UPCOMING_RESEARCH", text)

    def test_tools_are_withheld_from_production_without_approval(self):
        b = Builder("production", TMP / "prod-unused")
        b.approvals = {}
        visible = {e["id"] for e, _ in b.visible("tools")}
        for tid in TOOLS:
            self.assertNotIn(tid, visible)
        tools = json.loads((ROOT / "website/registry/tools.json").read_text(encoding="utf-8"))["entries"]
        for e in tools:
            if e["id"] in TOOLS:
                self.assertEqual(e["publication_status"], "APPROVED_FOR_PUBLICATION")  # FSRI-B49
                changed = dict(copy.deepcopy(e), name={"en": "Changed", "sv": "Ändrad"})
                self.assertFalse(Builder("production", TMP / "prod-unused").decide(changed).publish,
                                 "a changed tool must lose its approval")

class CaseRegister(unittest.TestCase):
    def setUp(self):
        self.recs = R.load()

    def test_committed_register_is_valid(self):
        state = R.validate(self.recs)
        self.assertEqual(state["cases"], ["C2026", "PROVISIONAL-IL-POWER-2026"])
        self.assertTrue(all(s in ("REPORTED", "UNKNOWN") for s in state["claims"].values()), "no claim is verified yet")
        self.assertTrue(all(s == "PROPOSED" for s in state["hypotheses"].values()))

    def test_c2026_is_registered_once_and_pledges_are_not_copied(self):
        cases = [r for r in self.recs if r["kind"] == "case"]
        self.assertEqual(sum(1 for r in cases if r["case_id"] == "C2026"), 1)
        self.assertFalse(any("SE-BUDGET" in r["case_id"] for r in cases), "no second Swedish case (FSRI-B32)")
        se = next(r for r in cases if r["case_id"] == "C2026")
        self.assertIn("not changed or copied", se["related"])
        self.assertFalse(any(r.get("promise_id") for r in self.recs))

    def test_editing_history_is_detected(self):
        changed = copy.deepcopy(self.recs)
        changed[3]["topic"] = "changed"
        with self.assertRaisesRegex(R.RegisterError, "record changed"):
            R.validate(changed)
        dropped = copy.deepcopy(self.recs)
        del dropped[2]
        with self.assertRaises(R.RegisterError):
            R.validate(dropped)

    def test_allowed_transition_appends(self):
        recs = R.append(self.recs, {"kind": "claim", "case_id": "PROVISIONAL-IL-POWER-2026", "claim_id": "IL-01", "topic": "x",
                                    "evidence_status": "PRIMARY_VERIFIED", "primary_source_to_obtain": "x",
                                    "recorded_at": "t", "source_ref": "s"})
        self.assertEqual(recs[:-1], self.recs)

    def test_forbidden_transitions_are_rejected(self):
        base = {"kind": "claim", "case_id": "PROVISIONAL-IL-POWER-2026", "claim_id": "IL-02", "topic": "x",
                "primary_source_to_obtain": "x", "recorded_at": "t", "source_ref": "s"}
        up = R.append(self.recs, dict(base, evidence_status="INDEPENDENTLY_CORROBORATED"))
        for bad in ("REPORTED", "UNKNOWN", "PRIMARY_VERIFIED", "NOT_APPLICABLE", "INDEPENDENTLY_CORROBORATED"):
            with self.assertRaises(R.RegisterError, msg=bad):  # no downgrade, no repeat
                R.append(up, dict(base, evidence_status=bad))
        x = R.append(up, dict(base, evidence_status="CONTRADICTED"))
        with self.assertRaises(R.RegisterError):  # a contradiction can only be reopened as disputed
            R.append(x, dict(base, evidence_status="PRIMARY_VERIFIED"))
        R.append(x, dict(base, evidence_status="DISPUTED"))
        with self.assertRaisesRegex(R.RegisterError, "source_ref"):
            R.append(self.recs, dict({k: v for k, v in base.items() if k != "source_ref"}, evidence_status="PRIMARY_VERIFIED"))
        with self.assertRaisesRegex(R.RegisterError, "must start"):
            R.append(self.recs, dict(base, claim_id="IL-99", evidence_status="PRIMARY_VERIFIED"))
        with self.assertRaisesRegex(R.RegisterError, "not registered"):
            R.append(self.recs, dict(base, case_id="NO-SUCH-CASE", claim_id="Z-1", evidence_status="REPORTED"))
        for old in ("E0", "E2", "VERIFIED"):  # retired scale and invented values are rejected
            with self.assertRaisesRegex(R.RegisterError, "unknown"):
                R.append(self.recs, dict(base, evidence_status=old))
        hyp = {"kind": "hypothesis", "case_id": "C2026", "hypothesis_id": "SE-H1", "statement": "x",
               "rival": "x", "recorded_at": "t"}
        with self.assertRaisesRegex(R.RegisterError, "not allowed"):
            R.append(self.recs, dict(hyp, status="SUPPORTED"))  # must be preregistered first
        with self.assertRaisesRegex(R.RegisterError, "must start"):
            R.append(self.recs, dict(hyp, hypothesis_id="SE-H6", status="PREREGISTERED"))
        with self.assertRaisesRegex(R.RegisterError, "unknown hypothesis status"):
            R.append(self.recs, dict(hyp, status="UPCOMING_RESEARCH"))


if __name__ == "__main__":
    unittest.main()
