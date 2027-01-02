"""Laboratory entrance (FSRI-B24, A1): a static page generated from the public lab register (levels: FSRI-B21).

The page is the fallback presentation of the last verified module state (FSRI-INFRA-001 section 32). It may only
appear when the lab register is publishable, and the register may never claim more than its evidence allows.
"""
import copy
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from fsri_engine import registry as regmod  # noqa: E402
from fsri_engine.build import Builder, build  # noqa: E402
from fsri_engine.util import REGISTRY, read_json  # noqa: E402

from fsri_engine import water_staircase_proof as proof

LAB = read_json(REGISTRY / "lab.json")
PROOF_MODULE = read_json(proof.DIRECTORY / "module.json")["module_card"]["module_id"]
MODULE_IDS = [m["module_id"] for e in LAB["entries"] for m in e["modules"]]
PLANNED_IDS = [m["module_id"] for e in LAB["entries"] for m in e.get("planned", [])]
TMP = None
SITE = None


def setUpModule():
    global TMP, SITE
    TMP = Path(tempfile.mkdtemp(prefix="fsri-lab-"))
    SITE = TMP / "site"
    build("preview", SITE)


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


class LaboratoryPage(unittest.TestCase):
    def test_page_exists_in_both_languages_with_every_module(self):
        for name in ("laboratory/index.html", "laboratory/index_sv.html"):
            html = (SITE / name).read_text(encoding="utf-8")
            for mid in MODULE_IDS:
                self.assertIn(f'id="{mid.lower()}"', html, (name, mid))
            _, proof_decision = Builder("preview", TMP / "unused").statement(proof.TOOL)
            preview_card = int(proof_decision.preview_only)
            css_class = "card is-preview has-go" if preview_card else "card has-go"
            self.assertEqual(html.count("is-preview"), preview_card)
            # FSRI-B46: the proof-first card sits inside the Water Staircase card and shows no module ID of its own
            parent = html[html.index(f'id="{proof.PARENT_MODULE.lower()}"'):]
            self.assertIn(f'class="{css_class}" id="{proof.ANCHOR}"', parent[:parent.index("</article>")])
            self.assertNotIn(PROOF_MODULE, html)
            self.assertNotIn(PROOF_MODULE.lower(), html)
            self.assertEqual(html.count('class="preview-mark"'),
                             html.count('</a> <span class="preview-mark"') + preview_card, name)

    def test_planned_modules_are_future_modules_without_a_level(self):
        self.assertIn("FSRI-LAB-CAPABILITYGAP", PLANNED_IDS)
        self.assertIn("FSRI-LAB-PROVENANCE", PLANNED_IDS)
        for name, word in (("laboratory/index.html", "Not assessed"), ("laboratory/index_sv.html", "Inte bedömd")):
            html = (SITE / name).read_text(encoding="utf-8")
            future = html[html.index('id="future"'):html.index('id="levels"')]
            for mid in PLANNED_IDS:
                self.assertIn(f'id="{mid.lower()}"', future, (name, mid))
            self.assertEqual(future.count(word), len(PLANNED_IDS), name)

    def test_data_tools_links_to_the_laboratory(self):
        self.assertIn('href="laboratory/index.html"', (SITE / "data-tools.html").read_text(encoding="utf-8"))
        self.assertIn('href="laboratory/index_sv.html"', (SITE / "data-tools_sv.html").read_text(encoding="utf-8"))

    def test_relative_links_resolve_from_the_subfolder(self):
        html = (SITE / "laboratory/index.html").read_text(encoding="utf-8")
        self.assertIn('href="../hl_calc.html"', html)
        self.assertIn('href="../data-tools.html"', html)

    def test_approved_register_is_publishable_in_production(self):
        b = Builder("production", TMP / "prod-unused")
        self.assertEqual([e["id"] for e, _ in b.visible("lab")], ["FSRI-REG-LAB"])

    def test_no_page_without_a_publishable_register(self):
        entry = LAB["entries"][0]
        review = dict(copy.deepcopy(entry), publication_status="OWNER_REVIEW")
        self.assertFalse(Builder("production", TMP / "prod-unused").decide(review).publish,
                         "an unapproved lab register must not be publishable in production")
        changed = copy.deepcopy(entry)
        changed["name"] = {"en": "Changed", "sv": "Ändrad"}
        self.assertFalse(Builder("production", TMP / "prod-unused").decide(changed).publish,
                         "a changed lab register must lose its approval")


class LabRegister(unittest.TestCase):
    def check(self, mutate):
        reg = regmod.load()
        lab = copy.deepcopy(reg.files["lab"])
        mutate(lab["entries"][0]["modules"])
        reg.files["lab"] = lab
        reg.by_type["lab"] = lab["entries"]
        return regmod.check(reg)

    def test_real_register_is_valid(self):
        self.assertEqual(self.check(lambda mods: None), [])

    def test_no_module_claims_peer_review_or_reproducibility(self):
        levels = {p["level"] for e in LAB["entries"] for m in e["modules"] for p in m["projects"]}
        self.assertFalse(levels & {"REPRODUCIBLE", "PEER_REVIEWED"})

    def test_peer_reviewed_without_documentation_is_rejected(self):
        def bad(mods):
            mods[0]["projects"][0]["level"] = "PEER_REVIEWED"
        self.assertTrue(any("PEER_REVIEWED without documented peer review" in e for e in self.check(bad)))

    def test_reproducible_without_documentation_is_rejected(self):
        def bad(mods):
            mods[0]["projects"][0]["level"] = "REPRODUCIBLE"
            mods[0]["projects"][0]["reproducibility"] = "PARTIAL"
        self.assertTrue(any("without documented reproducibility" in e for e in self.check(bad)))

    def test_unknown_project_and_tool_are_rejected(self):
        def bad(mods):
            mods[0]["projects"][0]["project"] = "FSRI-PRJ-DOES-NOT-EXIST"
            mods[0]["tools"] = ["FSRI-TOOL-DOES-NOT-EXIST"]
        errs = self.check(bad)
        self.assertTrue(any("unknown project" in e for e in errs))
        self.assertTrue(any("unknown tool" in e for e in errs))

    def test_planned_module_id_must_be_unique(self):
        reg = regmod.load()
        lab = copy.deepcopy(reg.files["lab"])
        lab["entries"][0]["planned"][0]["module_id"] = lab["entries"][0]["modules"][0]["module_id"]
        reg.files["lab"] = lab
        reg.by_type["lab"] = lab["entries"]
        self.assertTrue(any("is used more than once" in e for e in regmod.check(reg)))

    def test_planned_module_cannot_carry_a_level(self):
        from fsri_engine.schema import validate
        from fsri_engine.util import SCHEMAS
        lab = copy.deepcopy(LAB)
        lab["entries"][0]["planned"][0]["level"] = "CONCEPT"
        self.assertTrue(validate(lab, read_json(SCHEMAS / "lab.schema.json")))

    def test_project_in_two_modules_is_rejected(self):
        def bad(mods):
            mods[1]["projects"].append(copy.deepcopy(mods[0]["projects"][0]))
        self.assertTrue(any("is in" in e for e in self.check(bad)))


if __name__ == "__main__":
    unittest.main()
