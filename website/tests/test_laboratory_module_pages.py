"""The deepening pages of planned lab modules (owner request 2026-12-30).

Each page is reached from its card, exists in both languages and states what is missing. The texts have their own
register entry, so a missing approval withholds these pages only: the cards then lead where they did before.
"""
import copy
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from fsri_engine import registry as regmod  # noqa: E402
from fsri_engine.build import Builder  # noqa: E402
from fsri_engine.gate import SECTION_ID  # noqa: E402
from fsri_engine.policy import Decision  # noqa: E402

ENTRY = "FSRI-REG-LAB-PAGES"
SLUGS = ("normshift", "justiceshift", "trustshift", "rightsshift", "infoshift", "humanshift", "policyshift")
SECTIONS = ["about", "practical-value", "questions", "shift", "testing", "status", "related"]
TMP = None


def setUpModule():
    global TMP
    TMP = Path(tempfile.mkdtemp(prefix="fsri-lab-pages-"))


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


def built(publish):
    """A production build in which only the decision about the deepening pages is set by the test."""
    b = Builder("production", TMP / str(publish))
    real = b.decide
    b.decide = lambda e: Decision(e["id"], publish, False, "test", "") if e["id"] == ENTRY else real(e)
    b.build()
    return b.files


class ModulePages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.approved, cls.withheld = built(True), built(False)

    def card(self, files, slug, suffix):
        text = files[f"laboratory/index{suffix}.html"].decode("utf-8")
        return re.search(rf'<article class="card[^"]*" id="fsri-lab-{slug}">.*?</article>', text, re.S).group(0)

    def test_every_card_leads_to_its_own_page(self):
        for slug in SLUGS:
            for suffix in ("", "_sv"):
                self.assertTrue(f"laboratory/{slug}{suffix}.html" in self.approved, (slug, suffix))
                self.assertRegex(self.card(self.approved, slug, suffix), rf'<a href="(\.\./laboratory/)?{slug}{suffix}\.html" class="go"')

    def test_every_page_has_the_same_sections(self):
        for slug in SLUGS:
            for suffix in ("", "_sv"):
                text = self.approved[f"laboratory/{slug}{suffix}.html"].decode("utf-8")
                self.assertEqual(SECTION_ID.findall(text), SECTIONS, (slug, suffix))

    def test_every_page_is_in_the_sitemap(self):
        sitemap = self.approved["sitemap.xml"].decode("utf-8")
        for slug in SLUGS:
            self.assertIn(f"/laboratory/{slug}_sv.html</loc>", sitemap)

    def test_without_approval_no_page_and_the_cards_keep_their_old_target(self):
        for slug in SLUGS:
            for suffix in ("", "_sv"):
                self.assertFalse(f"laboratory/{slug}{suffix}.html" in self.withheld, (slug, suffix))
                self.assertIn(f"methodology{suffix}.html#lifecycle", self.card(self.withheld, slug, suffix))

    def test_a_page_for_an_unknown_module_is_refused(self):
        reg = regmod.load()
        data = copy.deepcopy(reg.files["lab_pages"])
        data["entries"][0]["pages"][0]["module_id"] = "FSRI-LAB-NOWHERE"
        data["entries"][0]["pages"][1]["related"] = ["FSRI-LAB-NOWHERE"]
        reg.files["lab_pages"], reg.by_type["lab_pages"] = data, data["entries"]
        errors = [e for e in regmod.check(reg) if "FSRI-LAB-NOWHERE" in e]
        self.assertEqual(len(errors), 2, errors)


if __name__ == "__main__":
    unittest.main()
