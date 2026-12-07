"""Water Staircase tool (FSRI-B24, A3): reference implementation, reference results and the browser tool agree.

Tolerance: 1e-9. The reference results are rounded to 12 decimals, and the browser port uses the same formulas in
IEEE double precision; only the last bits of pow/acos may differ between Python and JavaScript engines.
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

from fsri_engine.build import Builder, build  # noqa: E402

LAB = ROOT / "lab" / "water-staircase"
JS = ROOT / "website" / "assets" / "lab-water-staircase.js"
REF = json.loads((LAB / "reference_results.json").read_text(encoding="utf-8"))
TOL = 1e-9
TMP = SITE = None

NODE_SCRIPT = r"""
const m = require(process.argv[1]);
const ref = JSON.parse(require("fs").readFileSync(process.argv[2], "utf8"));
const out = {
  saddle_node: ref.saddle_node.map(c => m.saddleNode(c.mu)),
  saddle_paths: ref.saddle_paths.map(c => { const p = m.saddlePath(c.mu, c.q0, c.dt);
    const at = {}; for (const k of Object.keys(c.q_at)) at[k] = p[+k];
    return {steps_taken: p.length - 1, q_end: p[p.length - 1], q_at: at}; }),
  cusp: ref.cusp.map(c => m.cusp(c.a, c.b)),
  fold_points: ref.fold_points.map(c => ({a: c.a, b: m.foldPoints(c.a)})),
};
process.stdout.write(JSON.stringify(out));
"""


def setUpModule():
    global TMP, SITE
    TMP = Path(tempfile.mkdtemp(prefix="fsri-ws-"))
    SITE = TMP / "site"
    build("preview", SITE)


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


class ReferenceImplementation(unittest.TestCase):
    def test_reference_results_are_current(self):
        r = subprocess.run([sys.executable, "-I", str(LAB / "model.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_published_certificate_holds(self):
        # V&V v0.2 certificate: stable branch derivative -2*sqrt(mu), unstable +2*sqrt(mu), cusp discriminant -4a^3-27b^2
        for c in REF["saddle_node"]:
            if c["mu"] > 0:
                s = c["mu"] ** 0.5
                self.assertAlmostEqual(c["equilibria"][0]["derivative"], -2 * s, places=10)
                self.assertAlmostEqual(c["equilibria"][1]["derivative"], 2 * s, places=10)
        for c in REF["cusp"]:
            self.assertAlmostEqual(c["discriminant"], -4 * c["a"] ** 3 - 27 * c["b"] ** 2, places=9)
            n = len(c["equilibria"])
            self.assertEqual(n, 3 if c["discriminant"] > 0 else (1 if c["discriminant"] < 0 else n))
            for e in c["equilibria"]:
                self.assertAlmostEqual(e["q"] ** 3 + c["a"] * e["q"] + c["b"], 0, places=9)

    def test_result_is_labelled_synthetic(self):
        self.assertEqual(REF["label"], "Synthetic demonstration")


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class BrowserToolMatchesReference(unittest.TestCase):
    def close(self, a, b, where):
        if isinstance(a, dict):
            self.assertEqual(sorted(k for k in a if k in b), sorted(a), where)
            for k in a:
                self.close(a[k], b[k], f"{where}.{k}")
        elif isinstance(a, list):
            self.assertEqual(len(a), len(b), where)
            for i, (x, y) in enumerate(zip(a, b)):
                self.close(x, y, f"{where}[{i}]")
        elif isinstance(a, bool) or a is None:
            self.assertEqual(a, b, where)
        else:
            self.assertLessEqual(abs(a - b), TOL, where)

    def test_same_numbers_as_reference(self):
        r = subprocess.run(["node", "-e", NODE_SCRIPT, str(JS), str(LAB / "reference_results.json")],
                           capture_output=True, text=True, check=True)
        got = json.loads(r.stdout)
        for key in ("saddle_node", "cusp", "fold_points"):
            self.close(REF[key], got[key], key)
        for i, c in enumerate(REF["saddle_paths"]):
            g = got["saddle_paths"][i]
            self.assertEqual(c["steps_taken"], g["steps_taken"])
            self.close(c["q_end"], g["q_end"], f"path{i}.q_end")
            self.close(c["q_at"], g["q_at"], f"path{i}.q_at")


class ToolPage(unittest.TestCase):
    def test_preview_has_tool_page_in_both_languages(self):
        for name, label in (("laboratory/water-staircase.html", "Synthetic demonstration"),
                            ("laboratory/water-staircase_sv.html", "Syntetisk demonstration")):
            html = (SITE / name).read_text(encoding="utf-8")
            self.assertIn(label, html)
            self.assertNotIn('class="preview-mark"', html)  # tool approved (FSRI-B29)
            self.assertIn('<script src="../assets/lab-water-staircase.js" defer></script>', html)
            self.assertNotIn("<script>", html)
            self.assertIn('id="reference"', html)  # static fallback without JavaScript
        self.assertEqual((SITE / "assets/lab-water-staircase.js").read_bytes(), JS.read_bytes())

    def test_lab_page_lists_the_module_with_its_tool(self):
        html = (SITE / "laboratory/index.html").read_text(encoding="utf-8")
        modules = html[html.index('id="modules"'):html.index('id="future"')]
        self.assertIn('id="fsri-lab-water-staircase"', modules)
        self.assertIn('href="../laboratory/water-staircase.html"', modules)

    def test_approved_tool_is_publishable_in_production(self):
        b = Builder("production", TMP / "prod-unused")
        self.assertTrue(any(e["id"] == "FSRI-TOOL-WATER-STAIRCASE" for e, _ in b.visible("tools")))

    def test_production_without_approval_has_no_tool(self):
        b = Builder("production", TMP / "prod-unused")
        entry = next(e for e, _ in b.visible("tools") if e["id"] == "FSRI-TOOL-WATER-STAIRCASE")
        review = dict(copy.deepcopy(entry), publication_status="OWNER_REVIEW")
        self.assertFalse(Builder("production", TMP / "prod-unused").decide(review).publish)
        changed = dict(copy.deepcopy(entry), name={"en": "Changed", "sv": "Ändrad"})
        self.assertFalse(Builder("production", TMP / "prod-unused").decide(changed).publish)


if __name__ == "__main__":
    unittest.main()
