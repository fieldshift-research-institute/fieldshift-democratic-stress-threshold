"""Colour themes: light and dark palettes, and the visitor's switch (Auto / Light / Dark).

Checks that both palettes meet WCAG 2.2 AA for the text pairs the pages use, that the dark palette is the same
whether it comes from the device setting or from the switch, that every engine page carries the switch with its
texts and loads the theme script before the stylesheet (no inline script: CSP script-src 'self'), and that the
start pages and the engine pages share one stored choice.
"""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from fsri_engine.build import build  # noqa: E402

CSS = (ROOT / "website" / "assets" / "fsri.css").read_text(encoding="utf-8")
KEY = '"fs-theme"'
TMP = SITE = None


def setUpModule():
    global TMP, SITE
    TMP = Path(tempfile.mkdtemp(prefix="fsri-theme-"))
    SITE = TMP / "site"
    build("preview", SITE)


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


def tokens(block):
    return dict(re.findall(r"--([a-z0-9-]+):\s*(#[0-9a-fA-F]{6})", block))


def block_after(marker):
    i = CSS.index(marker)
    return CSS[i:CSS.index("}", i)]


LIGHT = tokens(CSS[CSS.index(":root {"):CSS.index("}", CSS.index(":root {"))])
DARK = {**LIGHT, **tokens(block_after(':root[data-theme="dark"] {'))}
DARK_AUTO = {**LIGHT, **tokens(block_after(':root:not([data-theme="light"]) {'))}


def luminance(hex_colour):
    def lin(c):
        c = c / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (int(hex_colour[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


# (text token, background token): body text, headings, links, metadata, eyebrows, cards and tables.
PAIRS = [("ink", "paper"), ("ink-2", "paper"), ("ink-3", "paper"), ("ink-3", "paper-2"), ("ink-2", "paper-2"),
         ("navy", "paper"), ("navy", "paper-2"), ("navy", "white"), ("navy-accent", "paper"), ("navy-accent", "white"),
         ("ink-2", "white"), ("gold-text", "paper"), ("gold-text", "paper-2"), ("teal", "white"), ("terracotta", "white"),
         ("slate", "white"), ("slate", "paper-2")]


class Palettes(unittest.TestCase):
    def test_both_palettes_meet_aa_for_text(self):
        for name, pal in (("light", LIGHT), ("dark", DARK)):
            for fg, bg in PAIRS:
                ratio = contrast(pal[fg], pal[bg])
                self.assertGreaterEqual(ratio, 4.5, f"{name}: --{fg} on --{bg} is {ratio:.2f}")

    def test_dark_badges_meet_aa(self):
        for colour, background in (("#6fc7bf", "#15302e"), ("#e3c97a", "#33290f"), ("#9fbff2", "#172640"),
                                   ("#ee9f8c", "#3a1f19"), ("#aebbc9", "#1f262e"), ("#e3c97a", "#2a2416"),
                                   ("#f3e3b0", "#3a3220")):
            self.assertGreaterEqual(contrast(colour, background), 4.5, (colour, background))

    def test_device_setting_and_switch_give_the_same_dark_palette(self):
        self.assertEqual(DARK, DARK_AUTO)
        self.assertNotEqual(LIGHT["paper"], DARK["paper"])

    def test_header_footer_and_hero_keep_their_navy_look_in_dark(self):
        for root in (':root[data-theme="dark"]', ':root:not([data-theme="light"])'):
            self.assertIn(f"{root} .site-header, {root} .site-footer, {root} .hero {{ --paper: #f9f6f1;", CSS)


class Switch(unittest.TestCase):
    def test_every_engine_page_has_the_switch_and_loads_the_theme_first(self):
        pages = [p for p in SITE.rglob("*.html") if 'name="generator" content="FSRI Website Engine' in
                 p.read_text(encoding="utf-8", errors="ignore")]
        self.assertGreater(len(pages), 10)
        for p in pages:
            html = p.read_text(encoding="utf-8")
            self.assertIn('class="theme-toggle" type="button" hidden', html, p)
            self.assertLess(html.index("assets/fsri-theme.js"), html.index("assets/fsri.css"), p)
            self.assertNotIn("<script>", html, p)

    def test_switch_texts_in_both_languages(self):
        en = (SITE / "research.html").read_text(encoding="utf-8")
        sv = (SITE / "research_sv.html").read_text(encoding="utf-8")
        for word in ('data-label="Colour theme"', 'data-light="Light"', 'data-dark="Dark"'):
            self.assertIn(word, en)
        for word in ('data-label="Färgtema"', 'data-light="Ljust"', 'data-dark="Mörkt"'):
            self.assertIn(word, sv)

    def test_one_stored_choice_for_the_whole_site(self):
        for name in ("assets/fsri-theme.js", "assets/fsri.js"):
            self.assertIn(KEY, (SITE / name).read_text(encoding="utf-8"), name)
        for name in ("index.html", "index_sv.html"):
            html = (ROOT / name).read_text(encoding="utf-8")
            self.assertEqual(html.count("'fs-theme'"), 3, name)  # read before paint, set, remove
            self.assertIn('id="btn-theme" hidden', html, name)
            self.assertLess(html.index("localStorage.getItem('fs-theme')"), html.index("<style>"), name)


if __name__ == "__main__":
    unittest.main()
