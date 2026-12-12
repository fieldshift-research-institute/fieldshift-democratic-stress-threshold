"""Political Power, Institutional Resilience & Conflict Dynamics: the shared entrance under CapacityShift (FSRI-B39).

Technical key lab.political_power_institutional_resilience. It is not an FSRI identifier, not a lab module and not
a registry entry (FSRI-B31 (1), FSRI-B32 (1)). Everything here is preview only, with one exception:

  * the production build renders nothing from this module, whatever the flags say (fail-closed), except the
    pages listed in PRODUCTION_PAGES (owner request 2026-12-10, only Mandat och makt). Such a page reaches production
    only when ALL of these hold: its registry tool entry passes the publication policy in production (status
    APPROVED_FOR_PUBLICATION and an owner approval bound to the entry's SHA-256); the entry's page_content_sha256
    equals the SHA-256 of the page's inputs now (page_inputs_sha256), so any change to the texts, data, scripts or
    this generator withdraws the page until the owner approves again; and the module's publication axis in
    governance/status.json is in a production state (an owner transition, R2). Links to pages that are not in the
    build are left out, and the builder refuses a production build with a broken internal link;
  * the preview build renders it only when the flags in lab/political-power-institutional-resilience/
    feature_flags.json allow it; the empirical-data flag must be off, or the build stops;
  * texts come from that folder (text/en.json, text/sv.json). They are not interface text approved under
    FSRI-UI-EN / FSRI-UI-SV, which is one more reason the production build never shows them.

The page generator reads only committed, versioned files (models, reference results, the shared CapacityShift case
register, status, gates, MCTG plan, parameter-recovery results). Every value passes through esc().
"""
import hashlib
import html as _html
import importlib.util
import json
import re
from pathlib import Path

from .components import link, page_head, section
from .sanitize import esc
from .util import ROOT, ASSETS, read_json

KEY = "lab.political_power_institutional_resilience"
PARENT_MODULE = "FSRI-LAB-CAPACITYSHIFT"
SLUG = "political-power-institutional-resilience"
DIR = ROOT / "lab" / SLUG
BASE = f"laboratory/{SLUG}"
FLAGS = ("PPIR_HUB_PREVIEW", "PPIR_SIMULATORS_PREVIEW", "PPIR_EMPIRICAL_DATA")
# page key, file suffix, is a simulator page
PAGES = (("overview", "", False), ("mandate", "-mandate-vs-power", True), ("recovery", "-democratic-recovery", True),
         ("conflict", "-conflict-feedback", True), ("moving_map", "-moving-map-explorer", True),
         ("contribution", "-contribution-and-next-steps", False), ("development", "-model-development", False),
         ("evidence", "-evidence-validation", False), ("methodology", "-research-methodology", False),
         ("roadmap", "-research-roadmap", False), ("agency", "-psychological-agency", False),
         ("glossary", "-glossary", False))
# Pages that may reach a production build, each bound to its registry tool entry: Mandat och makt (FSRI-B42) and,
# under one entry, every other page of the entrance (FSRI-B43).
ENTRANCE_TOOL = "FSRI-TOOL-PPIR-ENTRANCE"
PRODUCTION_PAGES = {key: ("FSRI-TOOL-PPIR-MANDATE" if key == "mandate" else ENTRANCE_TOOL) for key, _s, _x in PAGES}
# Files whose content makes up a production page: texts, data, scripts, style and this generator. Their SHA-256
# is recorded in the tool entry (page_content_sha256), so an approval of the entry is an approval of exactly them.
PAGE_INPUTS = {"mandate": (
    f"lab/{SLUG}/text/en.json", f"lab/{SLUG}/text/sv.json",
    f"lab/{SLUG}/riksdag-2026/seats.json", f"lab/{SLUG}/riksdag-2026/statements.json",
    f"lab/{SLUG}/riksdag-2022/seats.json", f"lab/{SLUG}/party-positions/ches-2024-sweden.json",
    "website/assets/lab-ppir.css", "website/assets/lab-ppir-common.js", "website/assets/lab-power-index.js",
    "website/assets/lab-ppir-mandate.js", "website/assets/lab-ppir-government.js",
    "tools/fsri_engine/ppir.py")}
ASSET_FILES = ("lab-ppir.css", "lab-ppir-common.js", "lab-ppir-mandate.js", "lab-ppir-government.js", "lab-ppir-recovery.js",
               "lab-ppir-conflict.js", "lab-ppir-moving-map.js")


def _tree(rel):
    """Every file under a lab folder (bytecode caches left out), as sorted repository paths."""
    base = ROOT / rel
    return tuple(sorted(p.relative_to(ROOT).as_posix() for p in base.rglob("*")
                        if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"))


# FSRI-B43: the other pages read the whole entrance folder, the CapacityShift case register and every PPIR script,
# so their approval covers all of it.
ENTRANCE_INPUTS = (_tree(f"lab/{SLUG}")
                   + tuple(sorted(f"lab/capacityshift-cases/{p.name}" for p in (ROOT / "lab" / "capacityshift-cases").iterdir()
                                  if p.is_file()))
                   + tuple(f"website/assets/{a}" for a in ASSET_FILES + ("lab-power-index.js", "lab-conflict-feedback.js"))
                   + ("tools/fsri_engine/ppir.py",))
PAGE_INPUTS.update({key: ENTRANCE_INPUTS for key, tool in PRODUCTION_PAGES.items() if tool == ENTRANCE_TOOL})

# lab-ppir-common.js comes first: it lets the page take the model object of an existing, unchanged tool script
# (FSRI-B31) without editing that script, so the production assets stay byte-identical.
PAGE_SCRIPTS = {"mandate": ("lab-ppir-common.js", "lab-power-index.js", "lab-ppir-mandate.js", "lab-ppir-government.js"),
                "recovery": ("lab-ppir-common.js", "lab-ppir-recovery.js"),
                "conflict": ("lab-ppir-common.js", "lab-conflict-feedback.js", "lab-ppir-conflict.js"),
                "moving_map": ("lab-ppir-common.js", "lab-ppir-moving-map.js")}


class FlagError(RuntimeError):
    pass


def load_flags(path=None):
    """Read and check the feature flags. Unknown flags, non-boolean values and empirical data on all stop the build."""
    data = read_json(Path(path) if path else DIR / "feature_flags.json")
    flags = data.get("flags")
    if not isinstance(flags, dict) or set(flags) != set(FLAGS):
        raise FlagError(f"feature_flags.json must define exactly {FLAGS}")
    if any(not isinstance(v, bool) for v in flags.values()):
        raise FlagError("feature flags must be true or false")
    if flags["PPIR_EMPIRICAL_DATA"]:
        raise FlagError("PPIR_EMPIRICAL_DATA is on: empirical data stay off until gate C and an owner decision")
    if flags["PPIR_SIMULATORS_PREVIEW"] and not flags["PPIR_HUB_PREVIEW"]:
        raise FlagError("the simulators need the entrance (PPIR_HUB_PREVIEW)")
    return flags


def page_inputs_sha256(key, root=ROOT):
    """SHA-256 over the inputs of one production page: path and SHA-256 of each file, in a fixed order.
    Line endings are normalised to LF so that the hash is the same on every checkout."""
    h = hashlib.sha256()
    for rel in PAGE_INPUTS[key]:
        data = (Path(root) / rel).read_bytes().replace(b"\r\n", b"\n")
        h.update(f"{rel}\n{hashlib.sha256(data).hexdigest()}\n".encode())
    return h.hexdigest()


def production_pages(builder, status_now, root=ROOT):
    """(pages, reasons): the PRODUCTION_PAGES this production build may render, and why the others may not."""
    from .policy import PRODUCTION_STATES
    pages, reasons = [], {}
    for key, tool_id in PRODUCTION_PAGES.items():
        entry = builder.reg.get(tool_id)
        if entry is None:
            reasons[key] = f"no registry entry {tool_id}"
            continue
        d = builder.decide(entry)
        if not d.publish:
            reasons[key] = f"{tool_id}: {d.reason}"
        elif entry.get("page_content_sha256") != page_inputs_sha256(key, root):
            reasons[key] = f"{tool_id}: the page's inputs changed after the approval (page_content_sha256)"
        elif status_now.get("publication") not in PRODUCTION_STATES:
            reasons[key] = f"module publication status is {status_now.get('publication')} (owner transition needed)"
        else:
            pages.append(key)
    return tuple(p for p in PAGES if p[0] in pages), reasons


def enabled_pages(mode, flags, production=()):
    """Pages this build may render. Production: only the approved PRODUCTION_PAGES passed in (fail-closed)."""
    if mode == "production":
        return tuple(p for p in PAGES if p[0] in PRODUCTION_PAGES and p in production)
    if not flags["PPIR_HUB_PREVIEW"]:
        return ()
    return tuple(p for p in PAGES if not p[2] or flags["PPIR_SIMULATORS_PREVIEW"])


def path_of(suffix):
    return f"{BASE}{suffix}"


def _module(name, rel):
    spec = importlib.util.spec_from_file_location(name, DIR / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _ul(items, cls="stack"):
    return f'<ul class="{cls}">' + "".join(f"<li>{esc(x)}</li>" for x in items) + "</ul>"


def _table(head, rows, caption=None, row_head=True):
    th = "".join(f'<th scope="col">{esc(h)}</th>' for h in head)
    body = []
    for r in rows:
        cells = [esc(x) for x in r]
        first = f'<th scope="row">{cells[0]}</th>' if row_head else f"<td>{cells[0]}</td>"
        body.append("<tr>" + first + "".join(f"<td>{c}</td>" for c in cells[1:]) + "</tr>")
    cap = f"<caption>{esc(caption)}</caption>" if caption else ""
    return f'<div class="table-wrap"><table>{cap}<thead><tr>{th}</tr></thead><tbody>{"".join(body)}</tbody></table></div>'


class Hub:
    def __init__(self, builder):
        self.b = builder
        self.flags = load_flags()
        self.text = {lang: read_json(DIR / "text" / f"{lang}.json") for lang in ("en", "sv")}
        self.status = read_json(DIR / "governance" / "status.json")
        self.gates = _module("ppir_gates", "governance/gates.py").evaluate()
        self.status_now = _module("ppir_status", "governance/status_machine.py").current(self.status)
        self.production_reasons = {}
        approved = ()
        if builder.mode == "production":
            approved, self.production_reasons = production_pages(builder, self.status_now)
        self.pages = enabled_pages(builder.mode, self.flags, approved)
        self.mctg = read_json(DIR / "mctg.json")
        self.recovery_ref = read_json(DIR / "recovery" / "reference_results.json")
        self.map_ref = read_json(DIR / "moving-map" / "reference_results.json")
        self.conflict_ref = read_json(DIR / "conflict-scenarios" / "reference_results.json")
        self.pr = read_json(DIR / "parameter-recovery" / "results.json")
        reg = _module("ppir_register", "../capacityshift-cases/register.py")
        self.register = reg.load()
        self.register_state = reg.validate(self.register)

    # ---------- shared pieces ----------
    def T(self, ctx):
        return self.text[ctx.lang]

    def url(self, ctx, suffix):
        return ctx.page_url(path_of(suffix))

    def tool_visible(self, tool_id):
        """A link to a stand-alone tool page only where that page exists: always in preview, in production only
        when the tool itself is published (no 404 for readers)."""
        return self.b.mode == "preview" or any(e["id"] == tool_id for e, _d in self.b.visible("tools"))

    def has(self, key):
        return any(k == key for k, _s, _sim in self.pages)

    def subnav(self, ctx, current):
        t = self.T(ctx)
        items = []
        for key, suffix, _sim in self.pages:
            label = t["pages"][key]["nav"]
            if key == current:
                items.append(f'<li><a href="{ctx.href(self.url(ctx, suffix))}" aria-current="page">{esc(label)}</a></li>')
            else:
                items.append(f'<li><a href="{ctx.href(self.url(ctx, suffix))}">{esc(label)}</a></li>')
        return (f'<nav class="ppir-subnav" aria-label="{esc(t["subnav_label"])}"><ul>{"".join(items)}</ul></nav>')

    def status_texts(self, ctx):
        """Status label and sentence that follow the module's publication axis (FSRI-B42), so the text never
        contradicts the status table."""
        from .policy import PRODUCTION_STATES
        t = self.T(ctx)
        if self.status_now.get("publication") in PRODUCTION_STATES:
            # FSRI-B43: the sentence says "all pages" only when the build carries every page (preview always does)
            everything = self.b.mode != "production" or len(self.pages) == len(PAGES)
            return t["status_label_approved"], t["status_detail_all" if everything else "status_detail_approved"]
        return t["status_label"], t["status_detail"]

    def status_block(self, ctx):
        t = self.T(ctx)
        s = self.status_now
        rows = [(t["status"]["axes"][axis], t["status"]["values"].get(s[axis], s[axis])) for axis in
                ("software", "scientific", "evidence", "publication")]
        label, detail = self.status_texts(ctx)
        return (f'<p class="ppir-status"><strong>{esc(label)}</strong></p>'
                f'<p>{esc(detail)}</p>'
                + _table((t["status"]["axis"], t["status"]["value"]), rows, caption=t["status"]["caption"])
                + f'<p class="meta">{esc(t["status"]["note"])}</p>')

    def notice(self, ctx, simulator):
        t = self.T(ctx)
        if simulator == "mandate":
            # owner request 2026-12-10: the synthetic simulator and the sections on real elections are told apart
            n = t["mandate_notice"]
            links = " · ".join(f'<a href="#{k}">{esc(v)}</a>' for k, v in n["links"].items())
            return (f'<div class="ppir-notice"><p><strong>{esc(n["heading"])}</strong></p><ul class="stack">'
                    f'<li>{esc(n["synthetic"])} <strong>{esc(t["synthetic_heading"])}</strong> {esc(t["label"])}</li>'
                    f'<li>{esc(n["real"])}</li></ul><p>{esc(n["jump"])} {links}</p></div>')
        parts = [f'<p class="ppir-notice"><strong>{esc(t["synthetic_heading"])}</strong> {esc(t["label"])}</p>']
        if simulator in ("recovery", "moving_map"):
            parts.append(f'<p class="ppir-notice">{esc(t["experimental_notice"])}</p>')
        return "".join(parts)

    def practical_value(self, ctx, key=None):
        """Presumptive practical value, second on every page (FSRI-B35). A page may state its own list."""
        lab_t = ctx.t["pages"]["laboratory"]
        t = self.T(ctx)
        own = t.get(key, {}).get("practical_value") if isinstance(t.get(key), dict) else None
        return section("practical-value", lab_t["pv_heading"],
                       f'<p class="meta">{esc(t["pv_presumptive"])}</p>{_ul(own or t["practical_value"])}'
                       f'<p class="meta">{esc(lab_t["pv_motto"])}</p>')

    def frame(self, ctx, key, body_sections, first_extra=""):
        """Every page: heading, status and navigation first, practical value second (FSRI-B35), then the body."""
        t = self.T(ctx)
        p = t["pages"][key]
        lab_t = ctx.t["pages"]["laboratory"]
        crumbs = [(ctx.t["nav"]["home"], ctx.page_url("index")),
                  (ctx.t["nav"]["data_tools"], ctx.page_url("data-tools")),
                  (lab_t["title"], ctx.page_url("laboratory/index"))]
        if key != "overview" and self.has("overview"):
            crumbs.append((t["module_name"], self.url(ctx, "")))
        first = (self.status_block(ctx) + self.notice(ctx, key) + first_extra + self.subnav(ctx, key))
        parts = [page_head(ctx, p["title"], p["lead"], crumbs),
                 f'<link rel="stylesheet" href="{esc(ctx.root)}assets/lab-ppir.css">',
                 section("about-module", t["about_heading"], first),
                 self.practical_value(ctx, key)]
        guide = t.get(key, {}).get("guide") if isinstance(t.get(key), dict) else None
        if key in PAGE_SCRIPTS and guide:
            steps = "".join(f"<li>{esc(x)}</li>" for x in guide["steps"])
            parts.append(section("guide", guide["heading"], f'<ol class="steps">{steps}</ol>'
                                 f'<h3>{esc(guide["try_heading"])}</h3>{_ul(guide["try"])}', lead=guide["lead"]))
        parts += body_sections
        if key in PAGE_SCRIPTS:
            parts.append(self.next_steps(ctx, key))
        if key != "glossary":
            parts.append(self.terms_box(ctx, "".join(parts)))
        for js in PAGE_SCRIPTS.get(key, ()):
            parts.append(f'<script src="{esc(ctx.root)}assets/{esc(js)}" defer></script>')
        return p["title"], p["description"], "".join(parts)

    def next_steps(self, ctx, key):
        """Simulator pages: a pointer to the model's own section on the contribution page."""
        if not any(k == "contribution" for k, _s, _sim in self.pages):
            return ""
        co = self.T(ctx)["contribution"]
        anchor = f"#model-{key.replace('_', '-')}"
        links = [f'<li><a href="{ctx.href(self.url(ctx, "-contribution-and-next-steps")) + anchor}">{esc(co["sim_link"])}</a></li>']
        if any(k == "development" for k, _s, _sim in self.pages):
            links.append(f'<li><a href="{ctx.href(self.url(ctx, "-model-development")) + "#plan-" + key.replace("_", "-")}">'
                         f'{esc(co["sim_link_development"])}</a></li>')
        return section("next-steps", co["sim_link_heading"], f'<p>{esc(co["sim_link_text"])}</p><ul class="stack">{"".join(links)}</ul>')

    # ---------- glossary ----------
    @staticmethod
    def _visible(html):
        text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.S)
        text = re.sub(r"<[^>]+>", " ", text)
        return _html.unescape(text)

    def terms_on(self, ctx, html):
        """Glossary terms whose match strings occur in the page's visible text (case-insensitive unless exact)."""
        text = self._visible(html)
        low = text.lower()
        found = []
        for term in self.T(ctx)["glossary"]["terms"]:
            hay = text if term["exact"] else low
            if any((m if term["exact"] else m.lower()) in hay for m in term["match"]):
                found.append(term)
        return found

    @staticmethod
    def _sorted_terms(terms, lang):
        order = str.maketrans({"å": "{", "ä": "|", "ö": "}", "Å": "{", "Ä": "|", "Ö": "}"}) if lang == "sv" else {}
        return sorted(terms, key=lambda x: x["term"].lower().translate(order))

    def term_list(self, ctx, terms, link_ids=True):
        items = []
        for term in self._sorted_terms(terms, ctx.lang):
            tid = f' id="term-{esc(term["id"])}"' if link_ids else ""
            items.append(f'<dt{tid}>{esc(term["term"])}</dt><dd>{esc(term["text"])}</dd>')
        return f'<dl class="bs-glossary">{"".join(items)}</dl>'

    def terms_box(self, ctx, html):
        gl = self.T(ctx)["glossary"]
        terms = self.terms_on(ctx, html)
        if not terms:
            return ""
        link_html = ""
        if any(k == "glossary" for k, _s, _sim in self.pages):
            link_html = f'<p><a href="{ctx.href(self.url(ctx, "-glossary"))}">{esc(gl["box_link"])}</a></p>'
        return section("terms", gl["box_heading"], self.term_list(ctx, terms, link_ids=False) + link_html, lead=gl["box_lead"])

    def tool_box(self, ctx, tool_id, inner, key, extra=None, attrs=None):
        t = self.T(ctx)
        texts = dict(t[key]["js"], **(extra or {}))
        data = esc(json.dumps({k: texts[k] for k in sorted(texts)}, ensure_ascii=False, sort_keys=True))
        more = "".join(f' {k}="{esc(v)}"' for k, v in (attrs or {}).items())
        return (f'<div id="{tool_id}" class="stack ppir-tool" hidden data-text="{data}"{more}>{inner}</div>'
                f'<p class="meta ws-nojs">{esc(t["nojs"])}</p>')

    @staticmethod
    def slider(sid, text, lo, hi, step, value):
        return (f'<p class="ws-control"><label for="{sid}">{esc(text)}</label> '
                f'<input type="range" id="{sid}" min="{lo}" max="{hi}" step="{step}" value="{value}"> '
                f'<output id="{sid}-out" for="{sid}">{value}</output></p>')

    @staticmethod
    def select(sid, text, options, value=None):
        opts = "".join(f'<option value="{esc(k)}"{" selected" if k == value else ""}>{esc(v)}</option>' for k, v in options)
        return f'<p class="ws-control"><label for="{sid}">{esc(text)}</label> <select id="{sid}">{opts}</select></p>'

    def buttons(self, ctx, prefix, note=None):
        t = self.T(ctx)["controls"]
        return (f'<p class="ppir-buttons"><button type="button" class="ppir-button" id="{prefix}-reset">{esc(t["reset"])}</button> '
                f'<button type="button" class="ppir-button secondary" id="{prefix}-export-json">{esc(t["export_json"])}</button> '
                f'<button type="button" class="ppir-button secondary" id="{prefix}-export-csv">{esc(t["export_csv"])}</button></p>'
                f'<p class="meta">{esc(note or t["export_note"])}</p>')

    MONTHS = {"sv": ["januari", "februari", "mars", "april", "maj", "juni", "juli", "augusti", "september", "oktober", "november", "december"],
              "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]}

    def date(self, ctx, iso):
        """ISO date as words: 8 september 2026 / 8 September 2026."""
        y, m, d = (int(x) for x in iso.split("-"))
        return f'{d} {self.MONTHS["sv" if ctx.lang == "sv" else "en"][m - 1]} {y}'

    def num(self, ctx, x, digits=3):
        if x is None:
            return self.T(ctx)["na"]
        if isinstance(x, str):
            return self.T(ctx)["tokens"].get(x, x)
        s = f"{x:.{digits}f}".rstrip("0").rstrip(".")
        s = "0" if s in ("-0", "") else s
        return s.replace(".", ",").replace("-", "−") if ctx.lang == "sv" else s.replace("-", "−")

    # ---------- pages ----------
    def overview(self, ctx):
        t = self.T(ctx)
        o = t["overview"]
        links = []
        for pid, label in (("FSRI-PRJ-CAPACITYSHIFT", "CapacityShift"), ("FSRI-PRJ-DEMSHIFT", "DemShift"),
                           ("FSRI-PRJ-MOVING-MAP", "Moving Map")):
            links.append(f"<li>{esc(label)}: {esc(o['links'][label])}</li>")
        cases = "".join(
            f'<article class="card ppir-case" id="case-{esc(c["anchor"])}"><h3>{esc(c["title"])}</h3>'
            f'<p class="meta"><code>{esc(c["case_id"])}</code></p><p>{esc(c["focus"])}</p>{_ul(c["rules"])}</article>'
            for c in t["cases"])
        questions = "<ol class=\"steps\">" + "".join(f"<li>{esc(q)}</li>" for q in o["questions"]) + "</ol>"
        sims = []
        for key, suffix, sim in self.pages:
            if key == "overview":
                continue
            sims.append(f'<li><a href="{ctx.href(self.url(ctx, suffix))}">{esc(t["pages"][key]["title"])}</a>: '
                        f'{esc(t["pages"][key]["description"])}</li>')
        if not self.flags["PPIR_SIMULATORS_PREVIEW"]:
            sims.append(f'<li>{esc(o["simulators_off"])}</li>')
        body = [
            section("purpose", o["purpose_heading"], f'<p class="lead">{esc(t["ingress"])}</p><p>{esc(o["purpose"])}</p>{questions}'),
            section("connections", o["connections_heading"], f'<ul class="stack">{"".join(links)}</ul><p>{esc(o["connections_note"])}</p>'),
            section("cases", o["cases_heading"], f'<div class="stack">{cases}</div>', lead=o["cases_lead"]),
            section("parts", o["parts_heading"], f'<ul class="stack">{"".join(sims)}</ul>'),
            section("limits", o["limits_heading"], _ul(o["limits"])),
        ]
        return self.frame(ctx, "overview", body)

    def index_explainer(self, ctx):
        """Plain-language box next to every chart key on the mandate page: what the three bars measure and why there
        are two power indices. One component, used by the invented parliament and by the Riksdag 2026 and 2022."""
        e = self.T(ctx)["mandate"]["explain"]
        items = "".join(f"<dt>{esc(a)}</dt><dd>{esc(b)}</dd>" for a, b in e["items"])
        return (f'<aside class="ppir-explain" aria-label="{esc(e["heading"])}"><h4>{esc(e["heading"])}</h4>'
                f'<dl>{items}</dl><p>{esc(e["example"])}</p><p class="meta">{esc(e["sources"])}</p></aside>')

    def mandate(self, ctx):
        t = self.T(ctx)
        m = t["mandate"]
        names = "ABCDEF"
        defaults = (30, 25, 15, 12, 10, 8)
        sliders = "".join(self.slider(f"mp-w{i}", f'{m["actor"]} {names[i]}', 0, 60, 1, defaults[i]) for i in range(6))
        pairs = "".join(f'<label class="pi-pair"><input type="checkbox" data-pair="{i}-{j}"> {names[i]}–{names[j]}</label> '
                        for i in range(6) for j in range(i + 1, 6))
        cols = "".join(f'<th scope="col">{esc(c)}</th>' for c in m["table_head"])
        inner = (f'<article class="card"><h3>{esc(m["controls_heading"])}</h3><p>{esc(m["controls_text"])}</p>{sliders}'
                 + self.slider("mp-quota", m["quota"], 34, 90, 1, 51)
                 + f'<fieldset class="pi-pairs"><legend>{esc(m["pairs_heading"])}</legend><p class="meta">{esc(m["pairs_text"])}</p>{pairs}</fieldset>'
                 + self.buttons(ctx, "mp")
                 + f'<p class="ppir-buttons"><button type="button" class="ppir-button secondary" id="mp-store">{esc(m["store"])}</button></p>'
                 + f'<svg id="mp-plot" class="ws-plot" viewBox="0 0 480 260" role="img" aria-labelledby="mp-plot-title"><title id="mp-plot-title">{esc(m["plot"])}</title></svg>'
                 f'<p class="meta">{esc(m["plot_key"])}</p>' + self.index_explainer(ctx) +
                 f'<p id="mp-result" class="meta" aria-live="polite"></p></article>'
                 f'<article class="card"><h3>{esc(m["table_heading"])}</h3>'
                 f'<div class="table-wrap"><table id="mp-table"><caption>{esc(m["table_caption"])}</caption><thead><tr>{cols}</tr></thead><tbody></tbody></table></div>'
                 f'<h3>{esc(m["coalitions_heading"])}</h3><p class="meta">{esc(m["coalitions_text"])}</p><ul id="mp-coalitions" class="stack"></ul>'
                 f'<h3>{esc(m["compare_heading"])}</h3><p id="mp-compare" class="meta" aria-live="polite">{esc(m["compare_empty"])}</p></article>')
        concept_rows = [(c["name"], c["modelled"], c["note"]) for c in m["concepts"]]
        body = [
            section("concepts", m["concepts_heading"], _table(m["concepts_head"], concept_rows), lead=m["concepts_lead"]),
            section("tool", m["tool_heading"], self.tool_box(ctx, "mp-tool", inner, "mandate")),
            self.riksdag(ctx, 2026),
            self.riksdag(ctx, 2022),
            self.government(ctx),
            section("assumptions", m["assumptions_heading"], _ul(m["assumptions"]) +
                    (f'<p>{link(ctx, "laboratory/power-index.html", m["existing_tool"], "laboratory/power-index_sv.html")}</p>'
                     if self.tool_visible("FSRI-TOOL-POWER-INDEX") else "")),
        ]
        return self.frame(ctx, "mandate", body)

    def riksdag(self, ctx, year):
        """The same mandate simulator on the official seats of the Swedish Riksdag 2026 or 2022 (Valmyndigheten, final
        result). Only seats and vote shares are recorded; the power indices are arithmetic on the seats."""
        t = self.T(ctx)
        P = "rd" if year == 2026 else f"rd{year % 100}"
        m, rd = t["mandate"], t["mandate"]["riksdag" if year == 2026 else f"riksdag_{year}"]
        data = read_json(DIR / f"riksdag-{year}" / "seats.json")
        parties = data["parties"]
        names = [x["abbr"] for x in parties]
        n = len(names)
        nm = "name_sv" if ctx.lang == "sv" else "name_en"
        pct = lambda x: (f"{x:.2f}".replace(".", ",") if ctx.lang == "sv" else f"{x:.2f}") + " %"
        rows = [(x[nm], x["abbr"], pct(x["vote_percent"]), str(x["seats"])) for x in parties]
        rows.append((rd["total"], "", "", str(data["total_seats"])))
        sliders = "".join(self.slider(f"{P}-w{i}", f'{m["actor"]} {names[i]}', 0, 200, 1, parties[i]["seats"]) for i in range(n))
        pairs = "".join(f'<label class="pi-pair"><input type="checkbox" data-pair="{i}-{j}"> {names[i]}–{names[j]}</label> '
                        for i in range(n) for j in range(i + 1, n))
        cols = "".join(f'<th scope="col">{esc(c)}</th>' for c in m["table_head"])
        inner = (f'<article class="card"><h3>{esc(rd["controls_heading"])}</h3><p>{esc(rd["controls_text"])}</p>{sliders}'
                 + self.slider(f"{P}-quota", m["quota"], 34, 90, 1, 50)
                 + f'<fieldset class="pi-pairs"><legend>{esc(m["pairs_heading"])}</legend><p class="meta">{esc(rd["pairs_text"])}</p>{pairs}</fieldset>'
                 + self.buttons(ctx, P, rd["export_note"])
                 + f'<p class="ppir-buttons"><button type="button" class="ppir-button secondary" id="{P}-store">{esc(m["store"])}</button></p>'
                 + f'<svg id="{P}-plot" class="ws-plot" viewBox="0 0 480 260" role="img" aria-labelledby="{P}-plot-title"><title id="{P}-plot-title">{esc(rd["plot"])}</title></svg>'
                 f'<p class="meta">{esc(m["plot_key"])}</p>' + self.index_explainer(ctx) +
                 f'<p id="{P}-result" class="meta" aria-live="polite"></p></article>'
                 f'<article class="card"><h3>{esc(m["table_heading"])}</h3>'
                 f'<div class="table-wrap"><table id="{P}-table"><caption>{esc(rd["table_caption"])}</caption><thead><tr>{cols}</tr></thead><tbody></tbody></table></div>'
                 f'<h3>{esc(m["coalitions_heading"])}</h3><p class="meta">{esc(m["coalitions_text"])}</p><ul id="{P}-coalitions" class="stack"></ul>'
                 f'<h3>{esc(m["compare_heading"])}</h3><p id="{P}-compare" class="meta" aria-live="polite">{esc(m["compare_empty"])}</p></article>')
        box = self.tool_box(ctx, f"{P}-tool", inner, "mandate", {"real_result": rd["real_result"]},
                            {"data-prefix": P, "data-names": json.dumps(names), "data-source": data["sources"][0]})
        body = (f'<p class="ppir-notice"><strong>{esc(rd["notice_heading"])}</strong> {esc(rd["notice"])}</p>'
                + f'<h3>{esc(rd["results_heading"])}</h3>'
                + _table(rd["results_head"], rows, caption=rd["results_caption"])
                + f'<p class="meta">{esc(rd["results_note"])}</p><p class="meta">{esc(rd["source"])}</p>'
                + box
                + f'<h3>{esc(rd["try_heading"])}</h3>{_ul(rd["try"])}'
                + f'<h3>{esc(rd["limits_heading"])}</h3>{_ul(rd["limits"])}')
        return section("riksdag" if year == 2026 else f"riksdag-{year}", rd["heading"], body, lead=rd["lead"])

    def government(self, ctx):
        """Government formation in the Riksdag (owner request): minority and majority governments ranked on the
        official seats (2026, 2022) and the party positions of the Chapel Hill Expert Survey 2024. The ranking and the
        agreement per policy area are model arithmetic under adjustable assumptions, not a forecast."""
        t = self.T(ctx)
        m, gv = t["mandate"], t["mandate"]["government"]
        pos = read_json(DIR / "party-positions" / "ches-2024-sweden.json")
        names = [p["abbr"] for p in pos["parties"]]
        elections = {}
        for year in (2026, 2022):
            d = read_json(DIR / f"riksdag-{year}" / "seats.json")
            seats = {x["abbr"]: x["seats"] for x in d["parties"]}
            if set(seats) != set(names):
                raise ValueError(f"the parties of riksdag-{year} and the expert survey differ")
            formed = gv.get("formed", {}).get(str(year))
            stf = DIR / f"riksdag-{year}" / "statements.json"
            sd = read_json(stf) if stf.exists() else None
            if sd:
                for st in sd["statements"]:
                    if not set(st["parties"]) <= set(names) or (st["target"] is not None and st["target"] not in names):
                        raise ValueError(f"statement {st['id']} names a party outside the Riksdag")
                    if st["type"] not in sd["rule_types"]:
                        raise ValueError(f"statement {st['id']} has an unknown rule type")
            elections[str(year)] = {"statements": sd and [{"id": st["id"], "parties": st["parties"], "type": st["type"], "target": st["target"],
                                                          "phase": st["phase"], "superseded_on": st.get("superseded_on"),
                                                          "short": {"sv": st["short_sv"], "en": st["short_en"]}} for st in sd["statements"]],
                                    "alternatives": sd and [{"gov": a["gov"], "sup": a["sup"], "tol": a["tol"], "url": a["url"],
                                                             "label": {"sv": a["label_sv"], "en": a["label_en"]},
                                                             "basis": {"sv": a["basis_sv"], "en": a["basis_en"]}} for a in sd["alternatives"]],"seats": seats, "source": d["sources"][0],
                                    "formed": formed and {"gov": formed["gov"], "sup": formed["sup"], "tol": formed["tol"],
                                                          "label": {"sv": formed["label_sv"], "en": formed["label_en"]},
                                                          "badge": {"sv": formed["badge_sv"], "en": formed["badge_en"]}}}
        lang_name = "name_sv" if ctx.lang == "sv" else "name_en"
        js_pos = {"doi": pos["doi"], "dataset": pos["dataset"], "areas": pos["areas"],
                  "parties": [{"abbr": p["abbr"], "values": p["values"]} for p in pos["parties"]]}
        sl = self.slider
        roles = [(r, gv["roles"][r]) for r in ("gov", "sup", "abstain", "against")]
        role_sel = "".join(self.select(f"gv-role-{i}", f'{gv["role_label"]} {a}', roles, "against") for i, a in enumerate(names))
        pairs = "".join(f'<label class="pi-pair"><input type="checkbox" data-gvpair="{names[i]}-{names[j]}"> {names[i]}–{names[j]}</label> '
                        for i in range(len(names)) for j in range(i + 1, len(names)))
        rank_cols = "".join(f'<th scope="col">{esc(c)}</th>' for c in gv["rank_head"])
        cmp_cols = "".join(f'<th scope="col">{esc(c)}</th>' for c in gv["compare_head"])
        area_cols = "".join(f'<th scope="col">{esc(c)}</th>' for c in gv["areas_head"])
        inner = (f'<article class="card"><h3>{esc(gv["controls_heading"])}</h3><p>{esc(gv["controls_text"])}</p>'
                 + self.select("gv-election", gv["election"], (("2026", gv["election_2026"]), ("2022", gv["election_2022"])), "2026")
                 + sl("gv-support-weight", gv["support_weight"], 0, 1, 0.05, 0.5)
                 + sl("gv-tolerate-weight", gv["tolerate_weight"], 0, 1, 0.05, 0.25)
                 + sl("gv-share", gv["gov_share"], 0, 1, 0.05, 0.5)
                 + sl("gv-surplus", gv["surplus"], 0, 3, 0.1, 1)
                 + sl("gv-party-cost", gv["party_cost"], 0, 20, 1, 5)
                 + sl("gv-temperature", gv["temperature"], 0.5, 10, 0.5, 3)
                 + sl("gv-top", gv["top"], 5, 25, 1, 10)
                 + f'<p class="ws-control"><label><input type="checkbox" id="gv-salience" checked> {esc(gv["salience"])}</label></p>'
                 + f'<p class="ws-control"><label><input type="checkbox" id="gv-majority" checked> {esc(gv["majority"])}</label></p>'
                 + f'<p class="ws-control"><label><input type="checkbox" id="gv-tolerated" checked> {esc(gv["tolerated"])}</label></p>'
                 + f'<p class="ws-control"><label><input type="checkbox" id="gv-statements"> {esc(gv["statements_filter"])}</label></p>'
                 + f'<p class="ws-control"><label><input type="checkbox" id="gv-after"> {esc(gv["after_filter"])}</label></p>'
                 + f'<p id="gv-statements-note" class="meta" aria-live="polite"></p>'
                 + f'<fieldset class="pi-pairs"><legend>{esc(gv["pairs_heading"])}</legend><p class="meta">{esc(gv["pairs_text"])}</p>{pairs}</fieldset>'
                 + self.buttons(ctx, "gv", gv["export_note"])
                 + f'<p id="gv-result" class="meta" aria-live="polite"></p></article>'
                 f'<article class="card"><h3>{esc(gv["rank_heading"])}</h3><p class="meta">{esc(gv["rank_text"])}</p>'
                 f'<div class="table-wrap"><table id="gv-table"><caption>{esc(gv["rank_caption"])}</caption><thead><tr>{rank_cols}</tr></thead><tbody></tbody></table></div></article>'
                 f'<article class="card"><h3>{esc(gv["compare_heading"])}</h3><p class="meta">{esc(gv["compare_text"])}</p>'
                 f'<div class="table-wrap"><table id="gv-compare"><caption>{esc(gv["compare_caption"])}</caption><thead><tr>{cmp_cols}</tr></thead><tbody></tbody></table></div></article>'
                 f'<article class="card"><h3>{esc(gv["analysis_heading"])}</h3><p>{esc(gv["analysis_text"])}</p>'
                 f'<fieldset class="pi-pairs"><legend>{esc(gv["roles_heading"])}</legend>{role_sel}</fieldset>'
                 f'<p id="gv-analysis" class="ppir-stability" tabindex="-1" aria-live="polite"></p>'
                 f'<h4>{esc(gv["conflicts_heading"])}</h4><ul id="gv-conflicts" class="stack"></ul>'
                 f'<h4>{esc(gv["agree_heading"])}</h4><ul id="gv-agree" class="stack"></ul>'
                 f'<svg id="gv-plot" class="ws-plot" viewBox="0 0 480 260" role="img" aria-labelledby="gv-plot-title"><title id="gv-plot-title">{esc(gv["plot"])}</title></svg>'
                 f'<div class="table-wrap"><table id="gv-areas"><caption>{esc(gv["areas_caption"])}</caption><thead><tr>{area_cols}</tr></thead><tbody></tbody></table></div></article>')
        box = self.tool_box(ctx, "gv-tool", inner, "mandate", gv["js"],
                            {"data-positions": json.dumps(js_pos, ensure_ascii=False, sort_keys=True),
                             "data-elections": json.dumps(elections, ensure_ascii=False, sort_keys=True)})
        # static table of the published positions, unchanged (eu_position on its own 1-7 scale)
        head = [gv["positions_area"]] + names
        rows = []
        for a in pos["areas"]:
            label = f'{gv["js"]["gv_areas"][a["key"]]} ({a["scale"].replace("-", "–")})'
            rows.append([label] + [self.num(ctx, p["values"][a["variable"]], 1) for p in pos["parties"]])
        ends = "".join(f'<li><strong>{esc(gv["js"]["gv_areas"][a["key"]])}</strong>: {esc(gv["ends_text"][a["key"]])}</li>' for a in pos["areas"])
        party_names = "; ".join(f'{p["abbr"]} = {x[lang_name]}' for p in pos["parties"]
                                for x in read_json(DIR / "riksdag-2026" / "seats.json")["parties"] if x["abbr"] == p["abbr"])
        sd26 = read_json(DIR / "riksdag-2026" / "statements.json")
        lk = "sv" if ctx.lang == "sv" else "en"
        st_rows = []
        for st in sd26["statements"]:
            src = st["source"]
            def ref(x, when=None):
                ctxt = x.get(f"context_{lk}")
                extra = ", ".join(v for v in (ctxt, when and self.date(ctx, when)) if v)
                return (f'<a href="{esc(x["url"])}" rel="noopener noreferrer">{esc(x["publisher"])}: {esc(x["title"])}</a>'
                        + (f' ({esc(extra)})' if extra else ""))
            cite = ref(src)
            if st.get("also"):
                cite += "; " + ref(st["also"], st["also"]["date"])
            later = esc(st.get(f"later_{lk}", "")) or "–"
            st_rows.append("<tr>" + "".join(f"<td>{x}</td>" for x in (
                esc(", ".join(st["parties"])), esc(st[f"summary_{lk}"]), esc(gv["rule_names"][st["type"]].format(t=st["target"] or "")),
                esc(self.date(ctx, st["date"])), cite, later)) + "</tr>")
        st_head = "".join(f'<th scope="col">{esc(c)}</th>' for c in gv["statements_head"])
        statements = (f'<h3 id="gv-statements-heading">{esc(gv["statements_heading"])}</h3><p>{esc(gv["statements_text"])}</p>'
                      f'<div class="table-wrap"><table><caption>{esc(gv["statements_caption"])}</caption><thead><tr>{st_head}</tr></thead>'
                      f'<tbody>{"".join(st_rows)}</tbody></table></div>'
                      f'<p class="meta">{esc(sd26["not_ruled_out"][lk])}</p>')
        body = (f'<p class="ppir-notice"><strong>{esc(gv["notice_heading"])}</strong> {esc(gv["notice"])}</p>'
                + f'<h3>{esc(gv["meaning_heading"])}</h3>{_ul(gv["meaning_points"])}'
                + f'<h3>{esc(gv["model_heading"])}</h3>{_ul(gv["model_points"])}'
                + box
                + statements
                + f'<h3>{esc(gv["positions_heading"])}</h3><p>{esc(gv["positions_text"])}</p>'
                + _table(head, rows, caption=gv["positions_caption"])
                + f'<p class="meta">{esc(party_names)}</p>'
                + f'<h4>{esc(gv["ends_heading"])}</h4><ul class="stack">{ends}</ul>'
                + f'<p class="meta">{esc(gv["source"])}</p>'
                + f'<h3>{esc(gv["try_heading"])}</h3>{_ul(gv["try"])}'
                + f'<h3>{esc(gv["limits_heading"])}</h3>{_ul(gv["limits"])}')
        return section("government", gv["heading"], body, lead=gv["lead"])

    def recovery(self, ctx):
        t = self.T(ctx)
        rc = t["recovery"]
        ref = self.recovery_ref
        scen = [(c["scenario"], rc["scenarios"][c["scenario"]]["name"]) for c in ref["cases"]]
        dims = [(d["key"], rc["dimensions"][d["key"]]) for d in ref["dimensions"]]
        head = "".join(f'<th scope="col">{esc(h)}</th>' for h in rc["table_head"])
        inner = (f'<article class="card"><h3>{esc(rc["controls_heading"])}</h3><p>{esc(rc["controls_text"])}</p>'
                 + self.select("rc-scenario", rc["scenario"], scen, "gradual_recovery")
                 + f'<p id="rc-scenario-text" class="meta" aria-live="polite"></p>'
                 + self.slider("rc-impl", rc["implementation"], 0, 1, 0.05, 0.6)
                 + self.slider("rc-rp", rc["r_P"], 0, 1, 0.01, 0.15)
                 + self.slider("rc-rq", rc["r_Q"], 0, 1, 0.01, 0.1)
                 + self.slider("rc-steps", rc["steps"], 12, 120, 1, 36)
                 + self.select("rc-dim", rc["dimension"], dims, "judicial_independence")
                 + self.buttons(ctx, "rc")
                 + f'<svg id="rc-plot" class="ws-plot" viewBox="0 0 480 260" role="img" aria-labelledby="rc-plot-title"><title id="rc-plot-title">{esc(rc["plot"])}</title></svg>'
                 f'<p class="meta">{esc(rc["plot_key"])}</p><p id="rc-result" class="meta" aria-live="polite"></p></article>'
                 f'<article class="card"><h3>{esc(rc["table_heading"])}</h3>'
                 + self.slider("rc-t", rc["time"], 0, 36, 1, 36)
                 + f'<div class="table-wrap"><table id="rc-table"><caption>{esc(rc["table_caption"])}</caption><thead><tr>{head}</tr></thead><tbody></tbody></table></div></article>')
        scen_list = "".join(f'<li><strong>{esc(rc["scenarios"][k]["name"])}</strong>: {esc(rc["scenarios"][k]["text"])}</li>' for k, _ in scen)
        # static fallback: end values of the default scenario
        case = next(c for c in ref["cases"] if c["scenario"] == "gradual_recovery")
        end = case["at"]["36"]
        rows = [(rc["dimensions"][k], self.num(ctx, end[k][0]), self.num(ctx, end[k][1]), self.num(ctx, end[k][2]))
                for k, _ in dims]
        body = [
            section("scenarios", rc["scenarios_heading"], f'<ul class="stack">{scen_list}</ul>', lead=rc["scenarios_lead"]),
            section("tool", rc["tool_heading"], self.tool_box(ctx, "rc-tool", inner, "recovery",
                                                                   {"scenarios": {k: rc["scenarios"][k]["text"] for k, _ in scen}})),
            section("reference", rc["reference_heading"],
                    _table((rc["dimension"], rc["series"]["F"], rc["series"]["P"], rc["series"]["Q"]), rows,
                           caption=rc["reference_caption"]), lead=rc["reference_lead"]),
            section("assumptions", rc["assumptions_heading"], _ul(rc["assumptions"])),
        ]
        return self.frame(ctx, "recovery", body)

    def conflict(self, ctx):
        t = self.T(ctx)
        cf = t["conflict"]
        s = self.slider
        inner = (f'<article class="card"><h3>{esc(cf["controls_heading"])}</h3><p>{esc(cf["controls_text"])}</p>'
                 + s("cs-a", cf["a"], -1, 1.2, 0.01, 0.5) + s("cs-b", cf["b"], -1, 1, 0.01, 0.2)
                 + s("cs-c", cf["c"], -1, 1.2, 0.01, 0.5) + s("cs-d", cf["d"], -1, 1, 0.01, 0.2)
                 + s("cs-ua", "u_A", -0.3, 0.5, 0.01, 0.05) + s("cs-ub", "u_B", -0.3, 0.5, 0.01, 0.05)
                 + s("cs-a0", "A(0)", 0, 1, 0.01, 0.1) + s("cs-b0", "B(0)", 0, 1, 0.01, 0.1)
                 + s("cs-upper", cf["upper"], 0.2, 1, 0.01, 1) + s("cs-steps", cf["steps"], 10, 200, 1, 40)
                 + s("cs-shock-t", cf["shock_t"], 0, 199, 1, 10) + s("cs-shock-size", cf["shock_size"], -0.5, 0.5, 0.01, 0)
                 + self.select("cs-shock-actor", cf["shock_actor"], (("A", "A"), ("B", "B")), "A")
                 + self.buttons(ctx, "cs")
                 + f'<p class="ppir-buttons"><button type="button" class="ppir-button secondary" id="cs-store">{esc(cf["store"])}</button></p>'
                 f'<p id="cs-result" class="ppir-stability" aria-live="polite"></p></article>'
                 f'<article class="card"><h3>{esc(cf["series_heading"])}</h3>'
                 f'<svg id="cs-series" class="ws-plot" viewBox="0 0 480 260" role="img" aria-labelledby="cs-series-title"><title id="cs-series-title">{esc(cf["series_plot"])}</title></svg>'
                 f'<p class="meta">{esc(cf["series_key"])}</p>'
                 f'<h3>{esc(cf["phase_heading"])}</h3>'
                 f'<svg id="cs-phase" class="ws-plot" viewBox="0 0 480 260" role="img" aria-labelledby="cs-phase-title"><title id="cs-phase-title">{esc(cf["phase_plot"])}</title></svg>'
                 f'<h3>{esc(cf["graph_heading"])}</h3>'
                 f'<svg id="cs-graph" class="ws-plot" viewBox="0 0 480 200" role="img" aria-labelledby="cs-graph-title"><title id="cs-graph-title">{esc(cf["graph_plot"])}</title></svg>'
                 f'<p id="cs-graph-text" class="meta"></p>'
                 f'<h3>{esc(cf["sens_heading"])}</h3>'
                 f'<svg id="cs-sens" class="ws-plot" viewBox="0 0 480 260" role="img" aria-labelledby="cs-sens-title"><title id="cs-sens-title">{esc(cf["sens_plot"])}</title></svg>'
                 f'<p class="meta">{esc(cf["sens_key"])}</p></article>'
                 f'<article class="card"><h3>{esc(cf["table_heading"])}</h3><div class="table-wrap"><table id="cs-table"><caption>{esc(cf["table_caption"])}</caption>'
                 f'<thead><tr><th scope="col">t</th><th scope="col">A</th><th scope="col">B</th><th scope="col">{esc(cf["compare_col"])} A</th><th scope="col">{esc(cf["compare_col"])} B</th></tr></thead><tbody></tbody></table></div></article>')
        rows = []
        for c in self.conflict_ref["cases"]:
            res = c["result"]
            end = res["path_at"][str(c["params"]["steps"])]
            rows.append((cf["case_names"].get(c["name"], c["name"]), self.num(ctx, res["linear"]["spectral_radius"]),
                         cf["stable"] if res["linear"]["linear_stable"] else cf["unstable"],
                         str(res["clipping"]["steps_with_clipping"]), f'({self.num(ctx, end[0])}, {self.num(ctx, end[1])})'))
        body = [
            section("model", cf["model_heading"], f'<p class="ppir-formula">A(t+1) = clip[a·A(t) + b·B(t) + u_A(t)]<br>'
                    f'B(t+1) = clip[c·B(t) + d·A(t) + u_B(t)]</p>' + _ul(cf["model_points"])),
            section("tool", cf["tool_heading"], self.tool_box(ctx, "cs-tool", inner, "conflict")),
            section("reference", cf["reference_heading"], _table(cf["reference_head"], rows, caption=cf["reference_caption"]),
                    lead=cf["reference_lead"]),
            section("limits", cf["limits_heading"], _ul(cf["limits"]) +
                    (f'<p>{link(ctx, "laboratory/conflict-feedback.html", cf["existing_tool"], "laboratory/conflict-feedback_sv.html")}</p>'
                     if self.tool_visible("FSRI-TOOL-CONFLICT-FEEDBACK") else "")),
        ]
        return self.frame(ctx, "conflict", body)

    def moving_map(self, ctx):
        t = self.T(ctx)
        mm = t["moving_map"]
        ref = self.map_ref
        layers = [(k, mm["layers"][k]) for k in ref["layers"]]
        occ = [(k, mm["occasions"][k]) for k in ref["occasions"]]
        cases = [(c["case_id"], c["title"]) for c in t["cases"]]
        actors = "".join(f'<label class="pi-pair"><input type="checkbox" data-actor="{esc(a)}" checked> {esc(mm["actors"][a])}</label> '
                         for a in ref["actors"])
        inner = (f'<article class="card"><h3>{esc(mm["controls_heading"])}</h3><p>{esc(mm["controls_text"])}</p>'
                 + self.select("mm-case", mm["case"], cases, "C2026")
                 + self.select("mm-layer", mm["layer"], layers, layers[0][0])
                 + f'<fieldset class="pi-pairs"><legend>{esc(mm["actor_filter"])}</legend>{actors}</fieldset>'
                 + self.select("mm-occ-a", mm["occ_a"], occ, "pre_election")
                 + self.select("mm-occ-b", mm["occ_b"], occ, "day_180")
                 + self.buttons(ctx, "mm")
                 + f'<svg id="mm-plot" class="ws-plot" viewBox="0 0 480 280" role="img" aria-labelledby="mm-plot-title"><title id="mm-plot-title">{esc(mm["plot"])}</title></svg>'
                 f'<p class="meta">{esc(mm["plot_key"])}</p>'
                 f'<p id="mm-coverage" class="meta" aria-live="polite"></p><ul id="mm-diff" class="stack"></ul></article>'
                 f'<article class="card"><h3>{esc(mm["table_heading"])}</h3><div class="table-wrap"><table id="mm-table"><caption>{esc(mm["table_caption"])}</caption><thead></thead><tbody></tbody></table></div></article>'
                 f'<article class="card"><h3>{esc(mm["schedule_heading"])}</h3><p class="meta">{esc(mm["schedule_text"])}</p>'
                 f'<div class="table-wrap"><table id="mm-schedule"><caption>{esc(mm["schedule_caption"])}</caption><thead><tr>'
                 f'<th scope="col">{esc(mm["occasion"])}</th><th scope="col">{esc(mm["date"])}</th><th scope="col">{esc(mm["schedule_status"])}</th></tr></thead><tbody></tbody></table></div></article>')
        sched_html = []
        for c in t["cases"]:
            rows = [(mm["occasions"][o["occasion"]], o["date"] or t["tokens"]["UNKNOWN"], mm["schedule_states"][o["status"]])
                    for o in ref["schedules"][c["case_id"]]]
            sched_html.append(f'<h3>{esc(c["title"])}</h3>' + _table((mm["occasion"], mm["date"], mm["schedule_status"]), rows))
        layer_list = "".join(f'<li><strong>{esc(mm["layers"][k])}</strong>: {esc(mm["layer_text"][k])}</li>' for k in ref["layers"])
        body = [
            section("layers", mm["layers_heading"], f'<ol class="stack">{layer_list}</ol>', lead=mm["layers_lead"]),
            section("tool", mm["tool_heading"], self.tool_box(ctx, "mm-tool", inner, "moving_map", {"schedule_states": mm["schedule_states"]})),
            section("schedule", mm["schedule_heading"], "".join(sched_html), lead=mm["schedule_text"]),
            section("rules", mm["rules_heading"], _ul(mm["rules"])),
        ]
        return self.frame(ctx, "moving_map", body)

    def evidence(self, ctx):
        t = self.T(ctx)
        ev = t["evidence"]
        case_names = {c["case_id"]: c["title"] for c in t["cases"]}
        latest, hyps, module_h = {}, {}, {}
        for rec in self.register:
            if rec["kind"] == "claim":
                latest[(rec["case_id"], rec["claim_id"])] = rec
            elif rec["kind"] == "hypothesis":
                hyps[rec["hypothesis_id"]] = rec
            elif rec["kind"] == "module_hypothesis":
                module_h[rec["hypothesis_id"]] = rec
        claim_rows = [(rec["claim_id"], case_names.get(cid, cid), rec["topic"],
                       ev["statuses"].get(rec["evidence_status"], rec["evidence_status"]), rec["primary_source_to_obtain"])
                      for (cid, _), rec in sorted(latest.items(), key=lambda x: x[0][1])]
        h_cards = []
        for hid in sorted(module_h):
            h = module_h[hid]
            L = ctx.lang
            dl = "".join(f'<dt>{esc(ev["h_fields"][f])}</dt><dd>{esc(h[f][L] if isinstance(h[f], dict) else ", ".join(h[f]) if isinstance(h[f], list) else h[f])}</dd>'
                         for f in ("rationale", "operationalisation", "independent_variables", "dependent_variables",
                                   "rival_explanations", "falsification", "evidence_requirements", "analysis_plan",
                                   "limitations"))
            h_cards.append(f'<article class="card" id="{esc(hid.lower())}"><h3>{esc(hid)}: {esc(h["title"][L])}</h3>'
                           f'<p>{esc(h["statement"][L])}</p><p class="meta">{esc(ev["design"][h["design"]])} · '
                           f'{esc(ev["h_status"].get(h["status"], h["status"]))} · {esc(ev["case_links"])}: {esc(", ".join(h["case_hypotheses"]))}</p>'
                           f'<dl class="bs-glossary">{dl}</dl></article>')
        gate_rows = []
        for g in self.gates:
            gate_rows.append((g["gate"] + " – " + ev["gate_names"][g["gate"]], ev["gate_states"][g["status"]],
                              "; ".join(f'{c["id"]} {c["text"][ctx.lang]}: {ev["gate_states"][c["status"]]}'
                                        for c in g["criteria"])))
        pr = self.pr
        pr_rows = [(ev["pr_conditions"][c["condition"]], ev["pr_roles"][c["role"]], self.num(ctx, c["max_abs_bias"]), self.num(ctx, c["max_rmse"]),
                    self.num(ctx, c["min_coverage"]), self.num(ctx, c.get("false_positive_rate")),
                    self.num(ctx, c.get("false_negative_rate")), ev["pr_verdicts"][c["verdict"]])
                   for c in pr["conditions"]]
        body = [
            section("register", ev["register_heading"], f'<p>{esc(ev["register_text"])}</p>' +
                    _table(ev["claims_head"], claim_rows, caption=ev["claims_caption"]) + _ul(ev["register_rules"]),
                    lead=ev["register_lead"]),
            section("hypotheses", ev["hypotheses_heading"], f'<p>{esc(ev["hypotheses_text"])}</p><div class="stack">{"".join(h_cards)}</div>'),
            section("gates", ev["gates_heading"], _table(ev["gates_head"], gate_rows, caption=ev["gates_caption"]) +
                    f'<p class="meta">{esc(ev["gates_note"])}</p>'),
            section("parameter-recovery", ev["pr_heading"],
                    f'<p class="ppir-notice"><strong>{esc(ev["pr_class"])}</strong> {esc(ev["pr_text"])}</p>'
                    + _table(ev["pr_head"], pr_rows, caption=ev["pr_caption"])
                    + f'<p>{esc(ev["pr_verdict_label"])}: <strong>{esc(ev["pr_verdicts"][pr["gate_verdict"]])}</strong></p>'
                    + f'<p class="meta">{esc(ev["pr_note"])} · seed {esc(pr["seed"])} · {esc(pr["replications"])} {esc(ev["pr_reps"])}</p>'),
        ]
        return self.frame(ctx, "evidence", body)

    def methodology(self, ctx):
        t = self.T(ctx)
        me = t["methodology"]
        mctg = self.mctg
        L = ctx.lang
        dim_rows = [(d["symbol"] + " – " + d["name"][L], d["definition"][L], d["coding"][L]) for d in mctg["dimensions"]]
        gap_rows = [(g["name"][L], g["definition"][L]) for g in mctg["gaps"]]
        abs_rows = [(a["theory"][L], a["question"][L]) for a in mctg["absorption_plan"]["comparisons"]]
        body = [
            section("principles", me["principles_heading"], _ul(me["principles"])),
            section("claim-levels", me["levels_heading"], f'<ol class="steps">{"".join(f"<li><strong>{esc(a)}</strong>: {esc(b)}</li>" for a, b in me["levels"])}</ol>',
                    lead=me["levels_lead"]),
            section("mctg", me["mctg_heading"], f'<p>{esc(mctg["status"][L])}</p>'
                    + _table(me["mctg_head"], dim_rows, caption=me["mctg_caption"])
                    + _table(me["gaps_head"], gap_rows, caption=me["gaps_caption"])
                    + f'<p><strong>{esc(me["no_index"])}</strong> {esc(mctg["no_composite_index"][L])}</p>'),
            section("absorption", me["absorption_heading"], f'<p>{esc(mctg["absorption_plan"]["design"][L])}</p>'
                    + _table(me["absorption_head"], abs_rows, caption=me["absorption_caption"])
                    + f'<p>{esc(mctg["absorption_plan"]["decision_rule"][L])}</p>'),
            section("sources", me["sources_heading"], _ul(me["sources"])),
            section("validity", me["validity_heading"], _ul(me["validity"])),
            section("data", me["data_heading"], _table(me["data_head"], me["data_rows"], caption=me["data_caption"])),
        ]
        return self.frame(ctx, "methodology", body)

    def contribution(self, ctx):
        t = self.T(ctx)
        co = t["contribution"]
        lb = co["labels"]
        sims = {k: s for k, s, _sim in self.pages}
        legend = "".join(f"<dt>{esc(a)}</dt><dd>{esc(b)}</dd>" for a, b in co["legend"])
        summary = [(t["pages"][m["key"]]["title"],) + tuple(m["summary"]) for m in co["models"]]
        body = [section("how-to-read", co["legend_heading"], f'<dl class="bs-glossary">{legend}</dl>', lead=co["legend_lead"]),
                section("summary", co["summary_heading"], _table(co["summary_head"], summary, caption=co["summary_caption"]),
                        lead=co["summary_lead"])]
        for m in co["models"]:
            key = m["key"]
            parts = [f'<h3>{esc(lb["intro"])}</h3><p>{esc(m["intro"])}</p>']
            for field in ("established", "synthetic", "not_yet", "never"):
                parts.append(f'<h3>{esc(lb[field])}</h3>{_ul(m[field])}')
            parts.append(f'<h3>{esc(lb["real_data"])}</h3><ol class="steps">'
                         + "".join(f"<li>{esc(x)}</li>" for x in m["real_data"]) + "</ol>")
            parts.append(f'<h3>{esc(lb["compare"])}</h3>' + _table(lb["compare_head"], m["compare"], caption=lb["compare_caption"]))
            contrib = "".join(f'<li><strong>{esc(a)}</strong> {esc(lb["motivation"])}: {esc(b)}</li>' for a, b in m["contributes"])
            parts.append(f'<h3>{esc(lb["contributes"])}</h3><ul class="stack">{contrib}</ul>')
            parts.append(f'<h3>{esc(lb["weaker"])}</h3>{_ul(m["weaker"])}')
            links = []
            if key in sims:
                links.append(f'<li><a href="{ctx.href(self.url(ctx, sims[key]))}">{esc(lb["open_sim"])}: {esc(t["pages"][key]["title"])}</a></li>')
            if "development" in sims:
                links.append(f'<li><a href="{ctx.href(self.url(ctx, sims["development"]))}#plan-{key.replace("_", "-")}">'
                             f'{esc(lb["development_link"])}</a></li>')
            if links:
                parts.append(f'<ul class="stack">{"".join(links)}</ul>')
            body.append(section(f"model-{key.replace('_', '-')}", t["pages"][key]["title"], "".join(parts)))
        body.append(section("common", co["common_heading"], _ul(co["common"])))
        steps = "".join(f"<li><strong>{esc(a)}</strong>: {esc(b)}</li>" for a, b in co["path"])
        body.append(section("research-path", co["path_heading"], f'<ol class="steps">{steps}</ol>', lead=co["path_lead"]))
        body.append(section("reproduce", co["reproduce_heading"], _ul(co["reproduce"])))
        return self.frame(ctx, "contribution", body)

    def development(self, ctx):
        t = self.T(ctx)
        dv = t["development"]
        pl = dv["plan_labels"]
        puzzle = "".join(f"<li><strong>{esc(a)}</strong> {esc(b)}</li>" for a, b in dv["puzzle"])
        body = [section("ongoing", dv["ongoing_heading"], "".join(f"<p>{esc(x)}</p>" for x in dv["ongoing"])),
                section("puzzle", dv["puzzle_heading"], f'<ul class="stack">{puzzle}</ul>'
                        f'<h3>{esc(dv["questions_heading"])}</h3>{_ul(dv["questions"])}', lead=dv["puzzle_lead"])]
        plans = []
        for key in ("mandate", "recovery", "conflict", "moving_map"):
            steps = "".join(f'<li><strong>{esc(a)}</strong><br>{esc(pl["why"])}: {esc(b)}<br>{esc(pl["test"])}: {esc(c)}</li>'
                            for a, b, c in dv["plan"][key])
            plans.append(f'<article class="card" id="plan-{key.replace("_", "-")}"><h3>{esc(t["pages"][key]["title"])}</h3>'
                         f'<ol class="steps">{steps}</ol></article>')
        body.append(section("plan", dv["plan_heading"], f'<div class="stack">{"".join(plans)}</div>', lead=dv["plan_lead"]))
        method = "".join(f"<li><strong>{esc(a)}</strong>: {esc(b)}</li>" for a, b in dv["method"])
        body.append(section("method", dv["method_heading"], f'<ul class="stack">{method}</ul>', lead=dv["method_lead"]))
        body.append(section("contribute", dv["contribute_heading"], _ul(dv["contribute"])))
        return self.frame(ctx, "development", body)

    def glossary(self, ctx):
        gl = self.T(ctx)["glossary"]
        return self.frame(ctx, "glossary", [section("all-terms", gl["list_heading"], self.term_list(ctx, gl["terms"]))])

    def roadmap(self, ctx):
        t = self.T(ctx)
        ro = t["roadmap"]
        steps = "".join(f'<li><strong>{esc(s["name"])}</strong> ({esc(s["state"])}): {esc(s["text"])}</li>' for s in ro["steps"])
        body = [
            section("phases", ro["phases_heading"], f'<ol class="steps">{steps}</ol>', lead=ro["phases_lead"]),
            section("decisions", ro["decisions_heading"], _ul(ro["decisions"])),
            section("not-now", ro["not_now_heading"], _ul(ro["not_now"])),
        ]
        return self.frame(ctx, "roadmap", body)

    def agency(self, ctx):
        """Descriptive sub-study (owner decision FSRI-B44): question, working concept, hypotheses and the ethics gate.
        No simulator, no data and no charts; not a module, an identifier or a status of its own (FSRI-B31, FSRI-B32)."""
        t = self.T(ctx)
        a = t["agency"]
        notes = (f'<p class="ppir-notice">{esc(a["status_note"])}</p>'
                 f'<p class="ppir-notice"><strong>{esc(a["not_assessment"])}</strong></p>')
        body = [
            section("question", a["question_heading"], notes + "".join(f"<p>{esc(x)}</p>" for x in a["question"])),
            section("concept", a["concept_heading"], f'<p>{esc(a["concept"])}</p><h3>{esc(a["absorption_heading"])}</h3>'
                    + _ul(a["absorption"])),
            section("breakdown", a["parts_heading"], _table(a["parts_head"], a["parts"], caption=a["parts_caption"])
                    + f'<p class="meta">{esc(a["parts_note"])}</p>', lead=a["parts_lead"]),
            section("hypotheses", a["hyp_heading"], _table(a["hyp_head"], a["hyp"], caption=a["hyp_caption"])
                    + f'<p class="meta">{esc(a["hyp_note"])}</p>', lead=a["hyp_lead"]),
            section("alternatives", a["alt_heading"], f'<p>{esc(a["alt_lead"])}</p>' + _ul(a["alt"])
                    + f'<p>{esc(a["alt_note"])}</p>'),
            section("history", a["history_heading"], f'<p>{esc(a["history"])}</p>'),
            section("ethics", a["ethics_heading"], _ul(a["ethics"]), lead=a["ethics_lead"]),
            section("limits", a["limits_heading"], _ul([a["not_assessment"]] + a["limits"])),
            section("literature", a["sources_heading"], _ul(a["sources"])),
        ]
        return self.frame(ctx, "agency", body)

    # ---------- lab card (inside the CapacityShift card) ----------
    def card(self, ctx):
        if not self.pages:
            return ""
        t = self.T(ctx)
        c = t["card"]
        lab_t = ctx.t["pages"]["laboratory"]
        cases = "".join(f"<li>{esc(x['title'])}</li>" for x in t["cases"])
        return (f'<div class="card ppir-card" id="ppir-hub-card"><h4>{esc(t["module_name"])}</h4>'
                f'<p class="meta">{esc(c["meta"])}</p>'
                f'<div class="practical-value"><h4>{esc(lab_t["pv_heading"])}</h4><p class="meta">{esc(t["pv_presumptive"])}</p>'
                f'{_ul(t["practical_value"])}<p class="meta">{esc(lab_t["pv_motto"])}</p></div>'
                f'<p>{esc(t["ingress"])}</p><p><strong>{esc(self.status_texts(ctx)[0])}</strong></p>'
                f'<p>{esc(c["connections"])}</p><ul class="stack">{cases}</ul><p class="meta">{esc(c["validation"])}</p>'
                + (f'<p><a href="{ctx.href(self.url(ctx, ""))}">{esc(c["enter"])}</a></p></div>' if self.has("overview") else
                   "".join(f'<p><a href="{ctx.href(self.url(ctx, s))}">{esc(t["pages"][k]["title"])}</a></p>' for k, s, _x in self.pages)
                   + "</div>"))

    # ---------- build ----------
    def build(self):
        b = self.b
        fns = {"overview": self.overview, "mandate": self.mandate, "recovery": self.recovery, "conflict": self.conflict,
               "moving_map": self.moving_map, "contribution": self.contribution, "development": self.development,
               "glossary": self.glossary, "evidence": self.evidence, "methodology": self.methodology,
               "roadmap": self.roadmap, "agency": self.agency}
        if not self.pages:
            return []
        for key, suffix, _sim in self.pages:
            b.page("data_tools", path_of(suffix), fns[key])
        needed = {"lab-ppir.css"}
        for key, _s, _sim in self.pages:
            needed.update(PAGE_SCRIPTS.get(key, ()))
        for asset in sorted(needed):
            if f"assets/{asset}" not in b.files:
                b.emit(f"assets/{asset}", (ASSETS / asset).read_bytes())
        return [k for k, _s, _sim in self.pages]
