"""Every box on the start pages leads on: to the laboratory, a deeper page or the theory (owner request 2026-12-29).

Fails if a box has no link, or if a link inside a box points to a page or a section that the built site lacks.
"""
import re
import shutil
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from fsri_engine.build import build  # noqa: E402

BASE = "https://fieldshift.org/"
PAGES = ("index.html", "index_sv.html")
VOID = {"area", "base", "br", "col", "hr", "img", "input", "link", "meta", "source", "wbr"}
BOX = {"card", "zone", "step", "sc-lane", "lab-h", "fact", "wf-fig", "fsri-quote", "notice", "vizbox", "chartbox"}
ROWS = {"wl-time", "wl-map", "wf-stages", "book-facts", "ladder", "lab-flow", "es-gal", "fsri-steps"}
TMP = SITE = None


def setUpModule():
    global TMP, SITE
    TMP = Path(tempfile.mkdtemp(prefix="fsri-boxes-"))
    SITE = TMP / "site"
    build("preview", SITE)


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


class Boxes(HTMLParser):
    """Collects the boxes of a page with the links inside them, and all ids and links."""

    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.stack, self.boxes, self.ids, self.nested_links = [], [], set(), 0
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            self.ids.add(a["id"])
        if tag in VOID:
            return
        cls = set((a.get("class") or "").split())
        box = None
        inside = any(n["box"] for n in self.stack)
        if (cls & BOX or (self.stack and self.stack[-1]["cls"] & ROWS)) and not inside:
            box = {"text": "", "links": []}
            self.boxes.append(box)
        if tag == "a":
            self.nested_links += any(n["tag"] == "a" for n in self.stack)
            hrefs = {a.get("href"), a.get("data-href-en"), a.get("data-href-sv")} - {None}
            for n in self.stack + [{"box": box}]:
                if n["box"]:
                    n["box"]["links"] += sorted(hrefs)
        self.stack.append({"tag": tag, "cls": cls, "box": box})

    def handle_startendtag(self, tag, attrs):
        pass

    def handle_endtag(self, tag):
        while tag not in VOID and self.stack and self.stack.pop()["tag"] != tag:
            pass

    def handle_data(self, data):
        for n in self.stack:
            if n["box"]:
                n["box"]["text"] += data


def parse(name):
    return Boxes((SITE / name).read_text(encoding="utf-8"))


class StartPageBoxes(unittest.TestCase):
    def test_every_box_has_a_link(self):
        for name in PAGES:
            boxes = parse(name).boxes
            self.assertGreater(len(boxes), 140, name)
            missing = [re.sub(r"\s+", " ", b["text"]).strip()[:60] for b in boxes if not b["links"]]
            self.assertEqual(missing, [], name)

    def test_links_are_not_nested(self):
        for name in PAGES:
            self.assertEqual(parse(name).nested_links, 0, name)

    def test_the_targets_exist(self):
        ids = {}
        for name in PAGES:
            page = parse(name)
            hrefs = {h for b in page.boxes for h in b["links"]}
            library = (SITE / name).read_text(encoding="utf-8").split("GO={", 1)[1].split("};", 1)[0]
            hrefs |= {(BASE if site else "") + url for site, url in re.findall(r"(F\+)?'([^' ]*(?:\.html|#)[^' ]*)'", library)}
            self.assertGreater(len(hrefs), 80, name)
            for href in sorted(hrefs):
                if href.startswith(BASE):
                    href = href[len(BASE):]
                elif re.match(r"[a-z]+:", href):
                    continue  # another site
                path, _, frag = href.partition("#")
                path = (path or name).split("?")[0]
                self.assertTrue((SITE / path).is_file(), f"{name}: {href}")
                if frag:
                    if path not in ids:
                        ids[path] = Boxes((SITE / path).read_text(encoding="utf-8")).ids
                    self.assertIn(frag, ids[path], f"{name}: {href}")

    def test_each_language_links_to_its_own_pages(self):
        for name, own in (("index.html", "en"), ("index_sv.html", "sv")):
            html = (SITE / name).read_text(encoding="utf-8")
            links = re.findall(r'<a class="go" href="([^"]+)" data-href-en="([^"]+)" data-href-sv="([^"]+)"', html)
            self.assertGreater(len(links), 60, name)
            for href, en, sv in links:
                self.assertEqual(href, en if own == "en" else sv, name)


if __name__ == "__main__":
    unittest.main()
