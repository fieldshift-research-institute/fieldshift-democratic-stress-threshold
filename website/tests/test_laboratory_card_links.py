"""Every card on the laboratory page leads on: to a tool, a research track or the theory (owner request 2026-12-29).

Fails if a card has no link of its own, or if a link in a card points to a page or a section that the built site
lacks. Checked in both build modes, because a card may lose its tool link when the tool is withheld.
"""
import posixpath
import re
import shutil
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from fsri_engine import water_staircase_proof as wsproof  # noqa: E402
from fsri_engine.build import Builder, build  # noqa: E402
from fsri_engine.policy import Decision  # noqa: E402
from fsri_engine.util import REGISTRY, read_json  # noqa: E402

LAB = read_json(REGISTRY / "lab.json")["entries"][0]
MODES = ("preview", "production")
PAGES = {"en": "laboratory/index.html", "sv": "laboratory/index_sv.html"}
VOID = {"area", "base", "br", "col", "hr", "img", "input", "link", "meta", "source", "wbr"}
TMP = None


def setUpModule():
    global TMP
    TMP = Path(tempfile.mkdtemp(prefix="fsri-lab-links-"))
    for mode in MODES:
        build(mode, TMP / mode)


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


class Page(HTMLParser):
    """The cards of a page with their own links (links of a nested card belong to that card only), and all ids."""

    def __init__(self, path):
        super().__init__(convert_charrefs=True)
        self.stack, self.cards, self.ids, self.nested_links = [], {}, set(), 0
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            self.ids.add(a["id"])
        if tag in VOID:
            return
        cls = (a.get("class") or "").split()
        card = self.stack[-1][1] if self.stack else None
        if "card" in cls:
            card = self.cards[a.get("id") or f"card {len(self.cards)}"] = {"links": [], "go": [], "has_go": "has-go" in cls}
        if tag == "a":
            self.nested_links += any(t == "a" for t, _ in self.stack)
            if card:
                card["go" if "go" in cls else "links"].append(a["href"])
        self.stack.append((tag, card))

    def handle_endtag(self, tag):
        while tag not in VOID and self.stack and self.stack.pop()[0] != tag:
            pass


class LaboratoryCardLinks(unittest.TestCase):
    def pages(self):
        for mode in MODES:
            for lang, name in PAGES.items():
                yield mode, lang, name, Page(TMP / mode / name)

    def test_every_card_leads_on(self):
        modules = [m["module_id"].lower() for m in LAB["modules"] + LAB["planned"]]
        for mode, _lang, name, page in self.pages():
            self.assertLessEqual(set(modules), set(page.cards), (mode, name))
            missing = [k for k, c in page.cards.items() if not c["go"] and not c["links"]]
            self.assertEqual(missing, [], (mode, name))
            for mid in modules:  # one main link per module card; it covers the card
                self.assertEqual(len(page.cards[mid]["go"]), 1, (mode, name, mid))
                self.assertTrue(page.cards[mid]["has_go"], (mode, name, mid))
            self.assertEqual(page.nested_links, 0, (mode, name))

    def test_a_deepening_card_with_one_link_is_clickable_as_a_whole(self):
        for mode, _lang, name, page in self.pages():
            nested = {k: c for k, c in page.cards.items() if not k.startswith("fsri-lab-")}
            published = {"ppir-hub-card", "acr-card", "nvc-card", wsproof.ANCHOR}
            self.assertLessEqual(published, set(nested), (mode, name))
            for k, card in nested.items():
                if len(card["go"] + card["links"]) == 1:
                    self.assertEqual((card["has_go"], len(card["go"])), (True, 1), (mode, name, k))
            for k in published:
                self.assertEqual((nested[k]["has_go"], len(nested[k]["go"])), (True, 1), (mode, name, k))

    def test_a_card_with_several_links_is_left_as_it_is(self):
        several = '<div class="card"><a href="a">A</a><a href="b">B</a></div>'
        self.assertEqual(Builder.whole_card(several), several)
        self.assertEqual(Builder.whole_card(""), "")

    def test_the_targets_exist(self):
        cache = {}
        for mode, _lang, name, page in self.pages():
            for mid, card in page.cards.items():
                for href in card["go"] + card["links"]:
                    if re.match(r"[a-z]+:", href):
                        continue  # another site
                    path, _, frag = href.partition("#")
                    target = posixpath.normpath(posixpath.join("laboratory", path)) if path else name
                    file = TMP / mode / target
                    self.assertTrue(file.is_file(), (mode, mid, href))
                    if frag:
                        if file not in cache:
                            cache[file] = Page(file).ids
                        self.assertIn(frag, cache[file], (mode, mid, href))

    def test_a_module_links_to_every_one_of_its_research_tracks(self):
        for mode, lang, name, page in self.pages():
            suffix = "" if lang == "en" else "_sv"
            for m in LAB["modules"]:
                card = page.cards[m["module_id"].lower()]
                for p in m["projects"]:
                    self.assertIn(f"../research{suffix}.html#{p['project'].lower()}", card["go"] + card["links"],
                                  (mode, name, p["project"]))

    def test_a_withheld_track_is_never_linked(self):
        b = Builder("preview", TMP / "unused")
        withheld = b.reg.get("FSRI-PRJ-MOVING-MAP")
        real = b.decide
        b.decide = lambda e: Decision(e["id"], False, False, "test", "") if e is withheld else real(e)
        b.page("data_tools", "laboratory/index", b.laboratory)
        for name in PAGES.values():
            self.assertNotIn(b"#fsri-prj-moving-map", b.files[name], name)


if __name__ == "__main__":
    unittest.main()
