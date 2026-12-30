"""'Potential practical value' / 'Presumtiv praktisk nytta' (FSRI-B35): the same block at the same place in every lab module.

The register holds the texts (3-5 conditional points per language), the generator places them, and the gate fails
when a module lacks the block or has it in another place.
"""
import copy
import html
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from fsri_engine import gate  # noqa: E402
from fsri_engine import registry as regmod  # noqa: E402
from fsri_engine.build import build  # noqa: E402
from fsri_engine.util import REGISTRY, WEBSITE, read_json  # noqa: E402

TMP = SITE = None
HEADING = {"en": "Potential practical value", "sv": "Presumtiv praktisk nytta"}
MOTTO = "Expanding Humanity's Atlas"


def setUpModule():
    global TMP, SITE
    TMP = Path(tempfile.mkdtemp(prefix="fsri-pv-"))
    SITE = TMP / "site"
    build("preview", SITE)


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


def page(name):
    return html.unescape((SITE / name).read_text(encoding="utf-8"))


def lab_modules():
    from fsri_engine import water_staircase_proof as proof

    entry = read_json(REGISTRY / "lab.json")["entries"][0]
    planned = entry.get("planned", []) + [read_json(proof.DIRECTORY / "module.json")["module_card"]]
    return [(m, False) for m in entry["modules"]] + [(m, True) for m in planned]


def files():
    return [p.relative_to(SITE).as_posix() for p in SITE.rglob("*.html")]


class T01_Register(unittest.TestCase):
    def test_every_module_has_three_to_five_points_in_both_languages(self):
        mods = lab_modules()
        self.assertGreaterEqual(len(mods), 26)
        for m, _ in mods:
            pv = m["practical_value"]
            self.assertTrue(3 <= len(pv["en"]) <= 5, m["module_id"])
            self.assertEqual(len(pv["en"]), len(pv["sv"]), m["module_id"])
            for x in pv["en"] + pv["sv"]:
                self.assertGreaterEqual(len(x), 20, m["module_id"])

    def test_schema_requires_the_field_for_current_and_planned_modules(self):
        s = read_json(WEBSITE / "schemas" / "lab.schema.json")
        text = json.dumps(s)
        self.assertEqual(text.count('"practical_value"'), 4)  # required + property, twice
        self.assertEqual(len(re.findall(r'"required": \[[^\]]*"practical_value"', text)), 2)

    def test_register_check_rejects_a_missing_or_unbalanced_block(self):
        reg = regmod.load()
        self.assertEqual(regmod.check(reg), [])
        lab = reg.by_type["lab"][0]
        orig = copy.deepcopy(lab)
        try:
            del lab["modules"][0]["practical_value"]
            lab["planned"][0]["practical_value"]["sv"] = lab["planned"][0]["practical_value"]["sv"][:2]
            errors = regmod.check(reg)
            self.assertTrue(any(lab["modules"][0]["module_id"] in e and "no practical_value" in e for e in errors), errors)
            self.assertTrue(any(lab["planned"][0]["module_id"] in e and "3-5 points" in e for e in errors), errors)
        finally:
            lab.clear()
            lab.update(orig)


class T02_Pages(unittest.TestCase):
    def test_every_lab_card_shows_the_block_directly_under_its_heading(self):
        for lang, name in (("en", "laboratory/index.html"), ("sv", "laboratory/index_sv.html")):
            raw = (SITE / name).read_text(encoding="utf-8")
            text = page(name)
            cards = gate.LAB_CARD.findall(raw)
            # FSRI-B46: the proof-first card is nested inside the Water Staircase card, not a module card of its own
            self.assertEqual(len(cards), len(lab_modules()) - 1, name)
            for c in cards:
                self.assertRegex(c, gate.CARD_HEAD, name)
                self.assertIn(f"<h4>{HEADING[lang]}</h4>", html.unescape(c))
            for m, _ in lab_modules():
                for point in m["practical_value"][lang]:
                    self.assertIn(point, text, (name, m["module_id"]))
            self.assertIn(MOTTO, text)

    def test_planned_modules_say_the_value_is_presumptive(self):
        text = page("laboratory/index.html")
        planned = sum(1 for _, p in lab_modules() if p)
        self.assertEqual(text.count("Planned module: the value below is presumptive"), planned)
        self.assertEqual(page("laboratory/index_sv.html").count("Planerad modul: nyttan nedan är presumtiv"), planned)

    def test_every_tool_page_has_the_section_second_with_its_own_module(self):
        # The FSRI-B39 entrance pages and the FSRI-B45 deepening belong to no tool entry; test_ppir_hub.py and
        # test_icd.py check their practical-value section.
        tool_pages = [f for f in files() if gate.LAB_PAGE.match(f) and not f.split("/")[1].startswith("index")
                      and not f.split("/")[1].startswith(("political-power-institutional-resilience",
                                                          "economic-security-transition-capacity",
                                                          "ai-cyber-resilience",  # FS-ACR-01: test_acr.py checks its section
                                                          "normative-congruence-protection-capacity"))]  # FS-NVC-01: test_nvc.py
        self.assertGreaterEqual(len(tool_pages), 10)
        tools = {e["id"]: e for e in read_json(REGISTRY / "tools.json")["entries"]}
        by_page = {}
        for m, _ in lab_modules():
            for tid in m.get("tools", []):
                slug = tools[tid]["url"].rsplit("/", 1)[-1].removesuffix(".html")
                by_page[slug] = m
        modules = {m["module_id"]: m for m, _ in lab_modules()}
        for e in regmod.load().by_type["lab_pages"]:  # the deepening pages of planned modules
            by_page.update({p["slug"]: modules[p["module_id"]] for p in e["pages"]})
        for f in tool_pages:
            raw = (SITE / f).read_text(encoding="utf-8")
            self.assertEqual(gate.SECTION_ID.findall(raw)[1], "practical-value", f)
            lang = "sv" if f.endswith("_sv.html") else "en"
            m = by_page[f.split("/")[1].removesuffix(".html").removesuffix("_sv")]
            section = page(f).split('id="practical-value"', 1)[1].split("</section>", 1)[0]
            self.assertIn(HEADING[lang], section, f)
            for point in m["practical_value"][lang]:
                self.assertIn(point, section, f)


class T03_Gate(unittest.TestCase):
    def copy_site(self, name):
        dst = TMP / name
        shutil.rmtree(dst, ignore_errors=True)
        shutil.copytree(SITE, dst)
        return dst

    def test_built_site_passes(self):
        res = gate.check_practical_value(SITE, files())
        self.assertEqual(res["status"], "PASS", res["items"])

    def test_a_card_without_the_block_fails(self):
        s = self.copy_site("pv-card")
        p = s / "laboratory" / "index_sv.html"
        text = p.read_text(encoding="utf-8")
        p.write_text(re.sub(r'<div class="practical-value">.*?</div>', "", text, count=1, flags=re.S), encoding="utf-8")
        res = gate.check_practical_value(s, files())
        self.assertEqual(res["status"], "FAIL")
        self.assertTrue(any("index_sv.html" in i for i in res["items"]), res["items"])

    def test_a_tool_page_with_the_section_elsewhere_fails(self):
        s = self.copy_site("pv-tool")
        p = s / "laboratory" / "two-stage.html"
        text = p.read_text(encoding="utf-8")
        sec = re.search(r'<section class="section" id="practical-value".*?</section>', text, re.S).group(0)
        text = text.replace(sec, "", 1).replace("</main>", sec + "</main>", 1)
        p.write_text(text, encoding="utf-8")
        res = gate.check_practical_value(s, files())
        self.assertEqual(res["status"], "FAIL")
        self.assertTrue(any("two-stage.html" in i for i in res["items"]), res["items"])


if __name__ == "__main__":
    unittest.main()
