"""Static build (layers 6-7): registry + content + templates -> _site/ and build-manifest.json.

Deterministic: the same inputs give byte-identical output (no clock, sorted iteration, fixed JSON layout).
Two modes:
  preview     - OWNER_REVIEW items are shown with a "Preview" mark and a banner; never deployable.
  production  - only items with a valid, hash-bound approval; any unapproved interface text blocks the build.
Legacy public files are copied byte for byte from the committed repository (git show), only if they are listed in
website/publish_allowlist.json.
"""
import json
import shutil
import subprocess
from pathlib import Path

from . import ENGINE_VERSION
from . import policy as pol
from . import acr as acrmod
from . import nvc as nvcmod
from . import icd as icdmod
from . import ppir as ppirmod
from . import quotes
from . import registry as regmod
from . import water_staircase_proof as wsproof
from .components import (Ctx, empty, wordmark, entry_links, footer, header, kind_badge, link, maturity_badge, page_head,
                         preview_mark, programme_card, project_card, section, simple_card)
from .sanitize import esc, site_config
from .util import CONTENT, LANGS, REGISTRY, ROOT, TEMPLATES, ASSETS, WEBSITE, read_json, run_lock, sha256_bytes, sha256_obj

# Anchors of the former single-page fieldshift.org. Each one still lands on the closest section of the new start page.
HOME_ANCHORS = {
    "institute": ("welcome", "start", "brief", "systems", "domains"),
    "research": ("demshift", "waterfall", "stories", "lab", "lab-exp2"),
    "forecasts": ("voteshift", "scorecard"),
    "publications": ("book", "library", "reading"),
    "tools": ("for-you", "replicate", "open-science"),
    "principles": ("glossary",),
    "contact": ("about",),
}
GENERATED_STATIC = ("favicon.svg", "robots.txt", "sitemap.xml", "404.html", "build-manifest.json")

FAVICON = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="6" '
           'fill="#0d2247"/><path d="M9 8h14v3H12.5v4H21v3h-8.5v6H9z" fill="#b8922a"/></svg>\n')


def registry_digest():
    """Digest of every input that shapes the generated pages (registry, content, templates, assets, engine)."""
    parts = {}
    for path in sorted(list(REGISTRY.glob("*.json")) + list(CONTENT.glob("*/site.json"))):
        if path.name == "sync_state.json":
            continue
        parts[path.relative_to(WEBSITE).as_posix()] = sha256_bytes(path.read_bytes())
    for path in sorted(list(TEMPLATES.glob("*")) + list(ASSETS.glob("*"))):
        parts[path.relative_to(WEBSITE).as_posix()] = sha256_bytes(path.read_bytes())
    parts["lab_pages"] = sha256_bytes(regmod.LAB_PAGES_FILE.read_bytes())
    parts["engine"] = ENGINE_VERSION
    return sha256_obj(parts)


def fallback_text(t, vs):
    """The reader's explanation of a forecast without polls; protocol v1.1 has its own rule for new candidates."""
    if vs.get("kind") != "fallback":
        return ""
    return t["fallback_new"] if "nya kandidater" in vs.get("label", "") else t["fallback"]


def outcome_text(t, entry):
    """The winner of a scored election, from its committed score file; otherwise that the outcome is not yet known."""
    score = entry.get("score")
    return t["outcome_pending"] if score is None else t["outcome_winner"].replace("{winner}", score["winner"])


class BuildBlocked(RuntimeError):
    """Raised when a production build would publish something that is not approved."""


class Builder:
    def __init__(self, mode="preview", out=None, git_ref="HEAD"):
        if mode not in ("preview", "production"):
            raise ValueError(f"unknown mode {mode}")
        self.mode = mode
        self.out = Path(out) if out else ROOT / "_site"
        self.git_ref = git_ref
        self.site = site_config()
        self.text = {lang: read_json(CONTENT / lang / "site.json") for lang in LANGS}
        self.reg = regmod.load()
        errors = regmod.check(self.reg)
        if errors:
            raise BuildBlocked("registry invalid:\n  " + "\n  ".join(errors))
        self.policy = pol.load_policy()
        self.approvals = pol.load_approvals()
        self.allow = read_json(WEBSITE / "publish_allowlist.json")
        self.crosswalk = {c["legacy_id"]: c for c in read_json(REGISTRY / "crosswalk.json")["entries"]}
        self.decisions = {}
        self.files = {}
        self.blocked = []
        self.ppir = None  # set in build() for preview builds only (FSRI-B39)
        self.icd = None  # set in build(); renders nothing in production (FSRI-B45)
        self.acr = None  # set in build(); production only after the owner's approval (FS-ACR-01)
        self.nvc = None  # set in build(); production only after the owner's approval (FS-NVC-01)
        self.registry_digest = self._registry_digest()

    # ---------- policy ----------
    def _registry_digest(self):
        return registry_digest()

    def decide(self, entry):
        eid = entry["id"]
        if eid not in self.decisions:
            d = pol.decide(entry, self.mode, self.approvals, self.policy, quotes.verify_entry)
            self.decisions[eid] = d
            if not d.publish:
                self.blocked.append({"id": eid, "reason": d.reason})
        return self.decisions[eid]

    def visible(self, kind, **flt):
        out = []
        for e in sorted(self.reg.by_type.get(kind, []), key=lambda x: (x.get("order", 0), x["id"])):
            if any(e.get(k) != v for k, v in flt.items()):
                continue
            d = self.decide(e)
            if d.publish:
                out.append((e, d))
        return out

    def statement(self, sid):
        e = self.reg.get(sid)
        if not e:
            return None, None
        d = self.decide(e)
        return (e, d) if d.publish else (None, None)

    def check_content(self):
        for lang, t in self.text.items():
            state = t.get("publication_status")
            if self.mode == "production" and state not in pol.PRODUCTION_STATES:
                raise BuildBlocked(f"interface text content/{lang}/site.json is {state}: owner approval needed")
            if self.mode == "production":
                ui = pol.interface_entry(lang, t)
                d = pol.decide(ui, "production", self.approvals, self.policy, lambda e: (False, "not verbatim"))
                if not d.publish:
                    raise BuildBlocked(f"interface text content/{lang}/site.json ({ui['id']}): {d.reason}")
            if state in pol.NEVER_PUBLIC:
                raise BuildBlocked(f"interface text content/{lang}/site.json is {state}")

    def check_ppir_links(self):
        """Production: every relative link on a PPIR page must point to a file of this build (no 404 for readers)."""
        import posixpath
        import re as _re
        for p, data in self.files.items():
            if ppirmod.SLUG not in p or not p.endswith(".html"):
                continue
            for ref in _re.findall(rb'(?:href|src)="([^"#:]+)(?:#[^"]*)?"', data):
                target = posixpath.normpath(posixpath.join(posixpath.dirname(p), ref.decode()))
                if target not in self.files:
                    raise BuildBlocked(f"FSRI-B39: {p} links to {target}, which is not in this production build")

    # ---------- output ----------
    def emit(self, rel, data):
        if isinstance(data, str):
            data = data.encode("utf-8")
        if rel in self.files:
            raise BuildBlocked(f"two outputs claim the same path {rel}")
        self.files[rel] = data

    def render(self, ctx, title, description, main, alt_path, canonical_path):
        base = self.site["base_url"]
        t = ctx.t
        en_path, sv_path = (canonical_path, alt_path) if ctx.lang == "en" else (alt_path, canonical_path)

        def absolute(p):
            return base if p == "index.html" else base + p

        def rel(p):
            return ctx.root + p
        banner = ""
        if ctx.preview:
            banner = f'<div class="preview-banner" role="note"><div class="container">{esc(t["ui"]["preview_banner"])}</div></div>'
        tpl = (TEMPLATES / "base.html").read_text(encoding="utf-8")
        values = {
            "html_lang": esc(self.site["languages"][ctx.lang]["html_lang"]),
            "title": esc(title if ctx.page_key == "home" else f'{title} | {self.site["institute"]["name"]}'),
            "description": esc(description), "engine_version": esc(ENGINE_VERSION),
            "canonical": esc(absolute(canonical_path)), "alt_en": esc(absolute(en_path)),
            "alt_sv": esc(absolute(sv_path)), "root": esc(ctx.root), "page_key": esc(ctx.page_key),
            "lang": esc(ctx.lang), "rel_en": esc(rel(en_path)), "rel_sv": esc(rel(sv_path)),
            "skip": esc(t["ui"]["skip"]), "preview_banner": banner, "header": header(ctx, alt_path),
            "main": main, "footer": footer(ctx),
        }
        out = tpl
        for k, v in values.items():
            out = out.replace("{{" + k + "}}", v)
        if "{{" in out:
            raise BuildBlocked(f"unfilled placeholder in {canonical_path}")
        return out

    def page(self, page_key, base, builder_fn, title_fn=None):
        for lang in LANGS:
            other = "sv" if lang == "en" else "en"
            path = f"{base}{self.site['languages'][lang]['suffix']}.html"
            alt = f"{base}{self.site['languages'][other]['suffix']}.html"
            ctx = Ctx(lang, self.text[lang], page_key, path, self.site, self.mode == "preview",
                      {"registry_digest": self.registry_digest})
            title, description, main = builder_fn(ctx)
            self.emit(path, self.render(ctx, title, description, main, alt, path))

    # ---------- shared fragments ----------
    def stm(self, ctx, sid, heading_level="h3", with_name=True):
        e, d = self.statement(sid)
        if not e:
            return ""
        items = ""
        if e.get("items"):
            lis = "".join(f"<li>{esc(x)}</li>" for x in ctx.bi(e["items"]))
            items = f'<ul class="stack">{lis}</ul>'
        name = f"<{heading_level}>{esc(ctx.bi(e['name']))}{preview_mark(ctx, d)}</{heading_level}>" if with_name else ""
        return f'<div class="statement" id="{esc(sid.lower())}">{name}<p>{esc(ctx.bi(e["summary"]))}</p>{items}</div>'

    def cards(self, ctx, items, fn):
        if not items:
            return empty(ctx)
        return '<div class="card-grid">' + "".join(fn(ctx, e, d) for e, d in items) + "</div>"

    def forecast_summary_table(self, ctx, full=False):
        t = ctx.t["pages"]["forecasts"]
        rows = []
        for e, d in sorted(self.visible("forecasts"), key=lambda x: (x[0]["election_date"], x[0]["id"])):
            vs = e["voteshift"]
            probs = sorted(vs["winner_probs"].items(), key=lambda kv: (-kv[1], kv[0]))
            prob_txt = ", ".join(f"{esc(k)} {v * 100:.1f} %" for k, v in probs if v >= 0.0005)
            model = esc(fallback_text(t, vs))
            outcome = esc(outcome_text(t, e))
            cells = [f'<th scope="row">{esc(ctx.bi(e["name"]))}{preview_mark(ctx, d)}</th>',
                     f"<td>{esc(e['lock_date'])}</td>", f"<td>{prob_txt}<br><span class=\"meta\">{model}</span></td>",
                     f"<td>{outcome}</td>"]
            if full:
                cells.append(f'<td><code class="hash">{esc(e["lock_sha256"][:16])}…</code></td>')
            rows.append("<tr>" + "".join(cells) + "</tr>")
        if not rows:
            return empty(ctx)
        heads = [t["country"], t["lock"], t["winner"], t["outcome"]] + ([t["lock_sha"]] if full else [])
        th = "".join(f'<th scope="col">{esc(h)}</th>' for h in heads)
        return f'<div class="table-wrap"><table><thead><tr>{th}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'

    def publication_list(self, ctx):
        ui = ctx.t["ui"]
        out = []
        for e, d in self.visible("publications"):
            versions = sorted(e["versions"], key=lambda v: (not v.get("latest"), v["recid"]))
            lis = []
            for v in versions:
                tag = ui["latest"] if v.get("latest") else ui["earlier_version"]
                lis.append(f"<li>{esc(ui['version'])} {esc(v['version'])} · {esc(v['publication_date'])} · "
                           f"{link(ctx, 'https://doi.org/' + v['doi'], v['doi'])} <span class=\"meta\">({esc(tag)})</span></li>")
            concept = link(ctx, "https://doi.org/" + e["concept_doi"], e["concept_doi"])
            cls = "card is-preview" if d.preview_only else "card"
            out.append(f'<article class="{cls}" id="{esc(e["id"].lower())}"><div class="card-meta">{kind_badge(ctx, e["kind"])}</div>'
                       f'<h3>{esc(ctx.bi(e["name"]))}{preview_mark(ctx, d)}</h3>'
                       f'<p>{esc(", ".join(e["creators"]))} · {esc(ui["licence"])}: {esc(e["license"])}</p>'
                       f'<p>{esc(ui["concept_doi"])}: {concept}</p><ul class="version-list">{"".join(lis)}</ul></article>')
        return '<div class="stack">' + "".join(out) + "</div>" if out else empty(ctx)

    def works_list(self, ctx):
        def fn(c, e, d):
            body = ""
            if e.get("status_label"):
                body += f'<p class="eyebrow">{esc(c.bi(e["status_label"]))}</p>'
            if e.get("version_label"):
                body += f'<p class="meta">{esc(c.bi(e["version_label"]))}</p>'
            if e.get("citation"):
                body += f'<p class="caveat">{esc(c.bi(e["citation"]))}</p>'
            return simple_card(c, e, d, body)
        return self.cards(ctx, self.visible("works"), fn)

    def tool_cards(self, ctx):
        return self.cards(ctx, self.visible("tools"), lambda c, e, d: simple_card(c, e, d))

    # ---------- pages ----------
    def home(self, ctx):
        t = ctx.t["pages"]["home"]
        inst = self.site["institute"]
        hero = (f'<div class="hero"><div class="container"><p class="eyebrow">{esc(inst["tagline"])}</p>'
                f'{wordmark("h1")}<p class="lead">{esc(t["intro"])}</p></div></div>')
        parts = [hero]
        inst_body = self.stm(ctx, "FSRI-STM-INSTITUTE") + self.stm(ctx, "FSRI-STM-PROGRAMMES")
        inst_body += self.cards(ctx, self.visible("programmes"), programme_card)
        parts.append(section("institute", t["programmes_heading"], inst_body, extra_ids=HOME_ANCHORS["institute"]))
        research = self.cards(ctx, self.visible("projects"), project_card)
        research += f'<p><a href="{ctx.href(ctx.page_url("research"))}">{esc(ctx.ui("read_more"))}</a></p>'
        parts.append(section("research", t["research_heading"], research, lead=t["research_lead"],
                             extra_ids=HOME_ANCHORS["research"]))
        fc = self.forecast_summary_table(ctx)
        fc += f'<p><a href="{ctx.href(ctx.page_url("forecasts"))}">{esc(ctx.t["links"]["link_forecasts"])}</a></p>'
        parts.append(section("forecasts", t["forecasts_heading"], fc, lead=ctx.t["pages"]["forecasts"]["verdict_pending"],
                             extra_ids=HOME_ANCHORS["forecasts"]))
        parts.append(section("publications", t["publications_heading"], self.publication_list(ctx) + self.works_list(ctx),
                             extra_ids=HOME_ANCHORS["publications"]))
        parts.append(section("tools", t["tools_heading"], self.tool_cards(ctx), extra_ids=HOME_ANCHORS["tools"]))
        parts.append(section("principles", t["principles_heading"],
                             self.stm(ctx, "FSRI-STM-RULES") + self.stm(ctx, "FSRI-STM-HOW-WE-WORK"),
                             extra_ids=HOME_ANCHORS["principles"]))
        parts.append(section("integrity", t["integrity_heading"],
                             self.stm(ctx, "FSRI-STM-REGISTRY") + self.stm(ctx, "FSRI-STM-SOURCES")))
        parts.append(section("contact", t["contact_heading"],
                             self.stm(ctx, "FSRI-STM-WHO") + self.stm(ctx, "FSRI-STM-CONTACT")
                             + f'<p>{esc(self.site["contact"]["display"])}</p>', extra_ids=HOME_ANCHORS["contact"]))
        return t["title"], t["description"], "".join(parts)

    def research(self, ctx):
        t = ctx.t["pages"]["research"]
        home = (ctx.t["nav"]["home"], ctx.page_url("index"))
        parts = [page_head(ctx, t["title"], t["lead"], [home])]
        parts.append(section("programmes", ctx.t["pages"]["home"]["programmes_heading"],
                             self.cards(ctx, self.visible("programmes"), programme_card)))
        parts.append(section("tracks", t["tracks_heading"], self.cards(ctx, self.visible("projects"), project_card)))
        parts.append(section("studies", t["studies_heading"], self.studies_table(ctx), lead=t["studies_lead"]))
        return t["title"], t["description"], "".join(parts)

    def studies_table(self, ctx):
        ui = ctx.t["ui"]
        rows = []
        for e, d in self.visible("studies"):
            xw = self.crosswalk.get(e["id"], {})
            stage = ctx.t["stages"].get(e.get("study_stage", "UNSTAGED"), "")
            url = ctx.page_url(f"studies/{e['id'].lower()}")
            rows.append(f'<tr><th scope="row"><a href="{ctx.href(url)}">{esc(e["id"])}</a>{preview_mark(ctx, d)}</th>'
                        f'<td>{esc(xw.get("fsri_id", "–"))}</td><td>{esc(stage)}</td>'
                        f'<td>{esc(ctx.bi(e["summary"]))}</td></tr>')
        if not rows:
            return empty(ctx)
        th = "".join(f'<th scope="col">{esc(h)}</th>' for h in (ui["study_id"], ui["fsri_id"], ui["stage"], ui["evidence"]))
        return f'<div class="table-wrap"><table><thead><tr>{th}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'

    def publications(self, ctx):
        t = ctx.t["pages"]["publications"]
        home = (ctx.t["nav"]["home"], ctx.page_url("index"))
        parts = [page_head(ctx, t["title"], None, [home]),
                 section("archived", t["archived_heading"], self.publication_list(ctx)),
                 section("works", t["works_heading"], self.works_list(ctx), extra_ids=("book",))]
        return t["title"], t["description"], "".join(parts)

    def data_tools(self, ctx):
        t = ctx.t["pages"]["data_tools"]
        home = (ctx.t["nav"]["home"], ctx.page_url("index"))

        def ds(c, e, d):
            body = f'<p class="meta">{esc(e.get("format", ""))}</p>' if e.get("format") else ""
            return simple_card(c, e, d, body)
        lab = (f'<p><a href="{ctx.href(ctx.page_url("laboratory/index"))}">{esc(t["lab_link"])}</a></p>'
               if self.visible("lab") else "")
        parts = [page_head(ctx, t["title"], None, [home]),
                 section("tools", t["tools_heading"], lab + self.tool_cards(ctx)),
                 section("data", t["data_heading"], self.cards(ctx, self.visible("datasets"), ds), extra_ids=("replicate",))]
        return t["title"], t["description"], "".join(parts)

    def practical_value(self, ctx, m, planned):
        """FSRI-B35: the "Potential practical value" block, the same on every lab card and tool page."""
        t = ctx.t["pages"]["laboratory"]
        items = "".join(f"<li>{esc(x)}</li>" for x in ctx.bi(m["practical_value"]))
        qualifier = t["pv_presumptive"] if planned else t["pv_conditional"]
        return (f'<p class="meta">{esc(qualifier)}</p><ul class="stack">{items}</ul>'
                f'<p class="meta">{esc(t["pv_motto"])}</p>')

    def practical_value_card(self, ctx, m, planned):
        t = ctx.t["pages"]["laboratory"]
        return (f'<div class="practical-value"><h4>{esc(t["pv_heading"])}</h4>'
                f'{self.practical_value(ctx, m, planned)}</div>')

    def practical_value_section(self, ctx, tool_id):
        """The second section of every lab tool page: the practical value of the module the tool belongs to."""
        for e in self.reg.by_type.get("lab", []):
            for planned, key in ((False, "modules"), (True, "planned")):
                for m in e.get(key, []):
                    if tool_id in m.get("tools", []):
                        return section("practical-value", ctx.t["pages"]["laboratory"]["pv_heading"],
                                       self.practical_value(ctx, m, planned))
        raise ValueError(f"{tool_id} belongs to no lab module")

    # Where the card of a planned module without a tool leads. The register names no target, so only places that exist
    # are listed: the research track its published basis builds on, or the start page section about the area.
    PLANNED_TARGETS = {
        "FSRI-LAB-CAPABILITYGAP": "FSRI-PRJ-CAPACITYSHIFT", "FSRI-LAB-LEGITIMACYSHIFT": "FSRI-PRJ-CAPACITYSHIFT",
        "FSRI-LAB-PROVENANCE": "registry", "FSRI-LAB-CLIMATESHIFT": "domains", "FSRI-LAB-EDUSHIFT": "domains",
        "FSRI-LAB-HEALTHSHIFT": "domains"}

    def track_url(self, ctx, pid):
        """The project's card on the research page, or None when this build does not publish the project."""
        p = self.reg.get(pid)
        return f'{ctx.page_url("research")}#{pid.lower()}' if p and self.decide(p).publish else None

    @staticmethod
    def whole_card(card):
        """A deepening card inside a module card, with its only link covering the card. Done here and not in the modules'
        own files, because the owner's approvals are bound to the hash of those files. Several links: left as it is."""
        if card.count("<a ") != 1:
            return card
        return card.replace('" id="', ' has-go" id="', 1).replace("<a ", '<a class="go" ', 1)

    def go_link(self, ctx, url, name):
        """The main link of a lab card, worded only with approved text."""
        return f'<p class="card-links">{link(ctx, url, ctx.ui("read_more") + ": " + name, cls="go")}</p>'

    def lab_pages(self):
        """The deepening pages this build may show, by module ID, with their register entry and decision."""
        return {p["module_id"]: (p, e, d) for e, d in self.visible("lab_pages") for p in e["pages"]}

    def lab_module_page(self, page, entry, decision):
        """Deepening page of a planned module. Name, practical value and basis are the approved texts of lab.json."""
        modules = {m["module_id"]: m for e in self.reg.by_type["lab"] for m in e["modules"] + e.get("planned", [])}
        module = modules[page["module_id"]]

        def fn(ctx):
            t = ctx.t["pages"]["laboratory"]
            heads = {k: ctx.bi(v) for k, v in entry["headings"].items()}
            name = ctx.bi(module["name"])
            crumbs = [(ctx.t["nav"]["home"], ctx.page_url("index")), (ctx.t["nav"]["data_tools"], ctx.page_url("data-tools")),
                      (t["title"], ctx.page_url("laboratory/index"))]

            def body(key):
                s = page[key]
                tag, cls = ("ol", "steps") if s.get("ordered") else ("ul", "stack")
                items = "".join(f"<li>{esc(x)}</li>" for x in ctx.bi(s.get("items", {})) or ())
                return "".join(f"<p>{esc(x)}</p>" for x in ctx.bi(s["text"])) + (f'<{tag} class="{cls}">{items}</{tag}>' if items else "")

            def related(mid):
                other = self.lab_pages().get(mid)
                url = (ctx.page_url(f'laboratory/{other[0]["slug"]}') if other
                       else f'{ctx.page_url("laboratory/index")}#{mid.lower()}')
                return f'<li>{link(ctx, url, ctx.bi(modules[mid]["name"]))}</li>'
            meta = (f'<p class="meta"><code>{esc(module["module_id"])}</code> · {esc(t["kinds"][module["kind"]])}'
                    f'{preview_mark(ctx, decision)}</p>')
            status = (body("status") + f'<p><strong>{esc(t["basis"])}:</strong> {esc(ctx.bi(module["basis"]))}</p>'
                      f'<p class="meta">{esc(t["level"])}: {esc(t["planned_level"])}</p>')
            lifecycle = ctx.t["pages"]["methodology"]["lifecycle_heading"]
            links = ("".join(related(mid) for mid in page["related"])
                     + f'<li>{link(ctx, ctx.page_url("methodology") + "#lifecycle", lifecycle)}</li>')
            parts = [page_head(ctx, name, ctx.bi(page["lead"]), crumbs),
                     section("about", heads["about"], meta + body("about")),
                     section("practical-value", t["pv_heading"], self.practical_value(ctx, module, True)),
                     section("questions", heads["questions"], body("questions")),
                     section("shift", heads["shift"], body("shift")),
                     section("testing", heads["testing"], body("testing")),
                     section("status", heads["status"], status),
                     section("related", heads["related"], f'<ul class="stack">{links}</ul>')]
            return name, ctx.bi(page["lead"]), "".join(parts)
        return fn

    def planned_go(self, ctx, m):
        own = self.lab_pages().get(m["module_id"])
        if own:
            return self.go_link(ctx, ctx.page_url(f'laboratory/{own[0]["slug"]}'), ctx.bi(m["name"]))
        target = self.PLANNED_TARGETS.get(m["module_id"], "")
        track = self.track_url(ctx, target)
        if track:
            return self.go_link(ctx, track, ctx.bi(self.reg.get(target)["name"]))
        if target and not target.startswith("FSRI-"):
            return self.go_link(ctx, f'{ctx.page_url("index")}#{target}', ctx.bi(m["name"]))
        # No page of its own yet: the steps every study has to pass, under that section's own heading
        return self.go_link(ctx, f'{ctx.page_url("methodology")}#lifecycle', ctx.t["pages"]["methodology"]["lifecycle_heading"])

    def laboratory(self, ctx):
        """FSRI-B24 (A1): static lab entrance and fallback presentation of the last verified module state."""
        t = ctx.t["pages"]["laboratory"]
        crumbs = [(ctx.t["nav"]["home"], ctx.page_url("index")),
                  (ctx.t["nav"]["data_tools"], ctx.page_url("data-tools"))]
        parts = [page_head(ctx, t["title"], t["lead"], crumbs),
                 f'<link rel="stylesheet" href="{esc(ctx.root)}assets/lab-cards.css">',
                 section("static", t["static_heading"], f'<p>{esc(t["static_text"])}</p>')]
        items = self.visible("lab")
        tools = {e["id"]: (e, d) for e, d in self.visible("tools")}
        current, future = [], []
        for e, d in items:
            for m in e["modules"]:  # a module counts as current only when one of its tools is publishable in this build
                (current if any(tid in tools for tid in m["tools"]) else future).append((m, d))
        heads = (t["project"], t["level"], t["validation"], t["reproducibility"], t["peer_review"])

        def project_name(pid):
            url = self.track_url(ctx, pid)
            return link(ctx, url, ctx.bi(self.reg.get(pid)["name"])) if url else esc(pid)

        def proof_card():
            if wsproof.TOOL not in tools:
                return ""
            te, pd = tools[wsproof.TOOL]
            pm = read_json(wsproof.DIRECTORY / "module.json")["module_card"]
            cls = "card is-preview" if pd.preview_only else "card"
            return (f'<div class="{cls}" id="{wsproof.ANCHOR}"><h4>{esc(ctx.bi(pm["name"]))}{preview_mark(ctx, pd)}</h4>'
                    f'{self.practical_value_card(ctx, pm, True)}<p>{esc(ctx.bi(pm["summary"]))}</p>'
                    f'<p><strong>{esc(t["basis"])}:</strong> {esc(ctx.bi(pm["basis"]))}</p>'
                    f'<p class="meta">{esc(t["tools"])}</p><ul class="stack"><li>'
                    f'{link(ctx, te["url"], ctx.bi(te["name"]), te.get("url_sv"))}</li></ul></div>')

        def module_card(m, d):
            rows = "".join(
                f'<tr><th scope="row">{project_name(p["project"])}</th>'
                f'<td>{esc(t["levels"][p["level"]])}</td><td>{esc(t["evidence"][p["validation"]])}</td>'
                f'<td>{esc(t["evidence"][p["reproducibility"]])}</td><td>{esc(t["evidence"][p["peer_review"]])}</td></tr>'
                for p in m["projects"])
            th = "".join(f'<th scope="col">{esc(h)}</th>' for h in heads)
            links = []
            for tid in m["tools"]:
                if tid in tools:
                    te, _ = tools[tid]
                    when = f' <span class="meta">({esc(t["last_verified"])} {esc(te["last_verified"])})</span>' if te.get("last_verified") else ""
                    links.append(f'<li>{link(ctx, te["url"], ctx.bi(te["name"]), te.get("url_sv"))}{when}</li>')
            tool_html = f'<p class="meta">{esc(t["tools"])}</p><ul class="stack">{"".join(links)}</ul>' if links else ""
            cls = "card is-preview" if d.preview_only else "card"
            # FSRI-B39: the preview-only PPIR entrance sits inside the CapacityShift card (no module of its own)
            hub = self.whole_card(self.ppir.card(ctx)) if (self.ppir and m["module_id"] == ppirmod.PARENT_MODULE) else ""
            # FSRI-B45: the preview-only ICD deepening sits inside the same card, after the PPIR entrance
            hub += self.whole_card(self.icd.card(ctx)) if (self.icd and m["module_id"] == icdmod.PARENT_MODULE) else ""
            # FS-ACR-01: the synthetic AI cyber resilience lab, in the same card
            hub += self.whole_card(self.acr.card(ctx)) if (self.acr and m["module_id"] == acrmod.PARENT_MODULE) else ""
            # FS-NVC-01: the synthetic normative congruence lab, in the same card
            hub += self.whole_card(self.nvc.card(ctx)) if (self.nvc and m["module_id"] == nvcmod.PARENT_MODULE) else ""
            # FSRI-B46: the proof-first method lab is a deepening inside the Water Staircase card, without a module ID
            hub += self.whole_card(proof_card()) if m["module_id"] == wsproof.PARENT_MODULE else ""
            go = next((self.go_link(ctx, self.track_url(ctx, p["project"]), ctx.bi(self.reg.get(p["project"])["name"]))
                       for p in m["projects"] if self.track_url(ctx, p["project"])), "")
            cls += " has-go" if go else ""
            return (f'<article class="{cls}" id="{esc(m["module_id"].lower())}"><h3>{esc(ctx.bi(m["name"]))}{preview_mark(ctx, d)}</h3>'
                    f'<p class="meta"><code>{esc(m["module_id"])}</code> · {esc(t["technical"])}: {esc(t["grades"][m["technical_grade"]])}</p>'
                    f'{self.practical_value_card(ctx, m, False)}<div class="table-wrap"><table><thead><tr>{th}</tr></thead><tbody>{rows}</tbody></table></div>{tool_html}{hub}{go}</article>')
        body = '<div class="stack">' + "".join(module_card(m, d) for m, d in current) + "</div>" if current else empty(ctx)
        parts.append(section("modules", t["modules_heading"], body, lead=t["approved_note"]))
        planned = [(m, d) for e, d in items for m in e.get("planned", [])]

        def planned_card(m, d):
            cls = "card is-preview has-go" if d.preview_only else "card has-go"
            # FSRI-B33: a planned module may have a demonstration tool; it is listed only when publishable in this build
            # and its first tool is then the main link of the card
            links = [f'<li>{link(ctx, te["url"], ctx.bi(te["name"]), te.get("url_sv"), cls="" if i else "go")}'
                     f'{preview_mark(ctx, td)}</li>'
                     for i, (te, td) in enumerate(tools[tid] for tid in m.get("tools", []) if tid in tools)]
            tool_html = f'<p class="meta">{esc(t["tools"])}</p><ul class="stack">{"".join(links)}</ul>' if links else self.planned_go(ctx, m)
            return (f'<article class="{cls}" id="{esc(m["module_id"].lower())}"><h3>{esc(ctx.bi(m["name"]))}{preview_mark(ctx, d)}</h3>'
                    f'<p class="meta"><code>{esc(m["module_id"])}</code> · {esc(t["kinds"][m["kind"]])}</p>'
                    f'{self.practical_value_card(ctx, m, True)}<p>{esc(ctx.bi(m["summary"]))}</p><p><strong>{esc(t["basis"])}:</strong> {esc(ctx.bi(m["basis"]))}</p>'
                    f'<p class="meta">{esc(t["level"])}: {esc(t["planned_level"])}</p>{tool_html}</article>')
        cards = [module_card(m, d) for m, d in future] + [planned_card(m, d) for m, d in planned]
        fbody = '<div class="stack">' + "".join(cards) + "</div>" if cards else empty(ctx)
        parts.append(section("future", t["future_heading"], fbody, lead=t["future_lead"]))
        scale = "".join(f"<li>{esc(t['levels'][k])}</li>" for k in
                        ("CONCEPT", "EXPERIMENTAL", "PROTOTYPE", "RESEARCH_VALIDATED", "REPRODUCIBLE", "PEER_REVIEWED"))
        labels = "".join(f"<li><strong>{esc(a)}</strong>: {esc(b)}</li>" for a, b in t["labels"])
        parts.append(section("levels", t["scale_heading"],
                             f'<p>{esc(t["scale_text"])}</p><ol class="steps">{scale}</ol><p>{esc(t["unassessed_text"])}</p>'
                             f'<h3>{esc(t["labels_heading"])}</h3><ul class="stack">{labels}</ul>'))
        return t["title"], t["description"], "".join(parts)

    WATER_STAIRCASE_TOOL = "FSRI-TOOL-WATER-STAIRCASE"

    def water_staircase(self, ctx):
        """FSRI-B24 (A3): Water Staircase tool page. Synthetic demonstration of the published normal forms.

        The static table is rendered from lab/water-staircase/reference_results.json, so the page shows the
        reference results even without JavaScript; the script recomputes the same functions in the browser."""
        t = ctx.t["pages"]["water_staircase"]
        lab_t = ctx.t["pages"]["laboratory"]
        ref = read_json(ROOT / "lab" / "water-staircase" / "reference_results.json")
        _, d = self.statement(self.WATER_STAIRCASE_TOOL)
        crumbs = [(ctx.t["nav"]["home"], ctx.page_url("index")),
                  (ctx.t["nav"]["data_tools"], ctx.page_url("data-tools")),
                  (lab_t["title"], ctx.page_url("laboratory/index"))]
        parts = [page_head(ctx, t["title"], t["lead"], crumbs)]
        label = (f'<p class="ws-label-box"><strong>{esc(t["result_label"])}</strong>{preview_mark(ctx, d)}</p>'
                 f'<p>{esc(t["label_text"])}</p><p class="meta">{esc(t["source"])} · {esc(t["model_version"])} {esc(ref["model_version"])}</p>')
        parts.append(section("about-tool", t["about_heading"], label))
        parts.append(self.practical_value_section(ctx, self.WATER_STAIRCASE_TOOL))
        proof_tool, _ = self.statement(wsproof.TOOL)
        if proof_tool:
            parts.append(f'<p>{link(ctx, proof_tool["url"], ctx.bi(proof_tool["name"]), proof_tool["url_sv"])}</p>')

        def slider(sid, text, lo, hi, step, value):
            return (f'<p class="ws-control"><label for="{sid}">{esc(text)}</label> '
                    f'<input type="range" id="{sid}" min="{lo}" max="{hi}" step="{step}" value="{value}"> '
                    f'<output id="{sid}-out" for="{sid}">{value}</output></p>')
        texts = {k: t["js"][k] for k in sorted(t["js"])}
        tool = (f'<div id="ws-tool" class="stack" hidden data-text="{esc(json.dumps(texts, ensure_ascii=False, sort_keys=True))}">'
                f'<article class="card"><h3>{esc(t["saddle_heading"])}</h3><p>{esc(t["saddle_text"])}</p>'
                + slider("ws-mu", "μ", -0.5, 1.5, 0.01, 0.25) + slider("ws-q0", "q₀", -1.5, 1.5, 0.01, 0.5)
                + f'<svg id="ws-saddle-plot" class="ws-plot" viewBox="0 0 480 260" role="img" aria-label="{esc(t["saddle_plot"])}"></svg>'
                f'<p id="ws-saddle-result" class="meta" aria-live="polite"></p></article>'
                f'<article class="card"><h3>{esc(t["cusp_heading"])}</h3><p>{esc(t["cusp_text"])}</p>'
                + slider("ws-a", "a", -3, 1, 0.01, -1) + slider("ws-b", "b", -2, 2, 0.01, 0)
                + f'<svg id="ws-cusp-plot" class="ws-plot" viewBox="0 0 480 260" role="img" aria-label="{esc(t["cusp_plot"])}"></svg>'
                f'<p id="ws-cusp-result" class="meta" aria-live="polite"></p></article>'
                f'<p class="meta">{esc(t["ranges_note"])}</p></div>')
        parts.append(section("tool", t["tool_heading"], tool + f'<p class="meta ws-nojs">{esc(t["nojs"])}</p>'))

        def num(x):
            if x is None:
                return "–"
            s = f"{x:.4f}".rstrip("0").rstrip(".")
            s = "0" if s in ("-0", "") else s
            return s.replace(".", ",").replace("-", "−") if ctx.lang == "sv" else s.replace("-", "−")

        def stab(s):
            return t["js"]["stable"] if s is True else (t["js"]["unstable"] if s is False else t["js"]["degenerate"])

        def eqs(c):
            return "; ".join(f'q = {num(e["q"])} ({stab(e["stable"])})' for e in c["equilibria"]) or t["js"]["no_equilibrium"]
        th = lambda cols: "".join(f'<th scope="col">{esc(c)}</th>' for c in cols)
        sn = "".join(f'<tr><th scope="row">{num(c["mu"])}</th><td>{esc(eqs(c))}</td><td>{num(c["recovery_time"])}</td></tr>'
                     for c in ref["saddle_node"])
        cu = "".join(f'<tr><th scope="row">{num(c["a"])}, {num(c["b"])}</th><td>{num(c["discriminant"])}</td><td>{esc(eqs(c))}</td></tr>'
                     for c in ref["cusp"])
        tables = (f'<h3>{esc(t["saddle_heading"])}</h3><div class="table-wrap"><table><thead><tr>'
                  f'{th(("μ", t["equilibria"], t["js"]["recovery"]))}</tr></thead><tbody>{sn}</tbody></table></div>'
                  f'<h3>{esc(t["cusp_heading"])}</h3><div class="table-wrap"><table><thead><tr>'
                  f'{th(("a, b", "Δ", t["equilibria"]))}</tr></thead><tbody>{cu}</tbody></table></div>')
        parts.append(section("reference", t["reference_heading"], tables, lead=t["reference_lead"]))
        parts.append(f'<script src="{esc(ctx.root)}assets/lab-water-staircase.js" defer></script>')
        return t["title"], t["description"], "".join(parts)

    POWER_INDEX_TOOL = "FSRI-TOOL-POWER-INDEX"
    CONFLICT_FEEDBACK_TOOL = "FSRI-TOOL-CONFLICT-FEEDBACK"

    def _ppir_page(self, ctx, key, tool_id, ref_dir, tool_html, table_html, script):
        """FSRI-B31: shared frame of the two CapacityShift demonstration tools (preview only until G5)."""
        t = ctx.t["pages"][key]
        lab_t = ctx.t["pages"]["laboratory"]
        ref = read_json(ROOT / "lab" / ref_dir / "reference_results.json")
        _, d = self.statement(tool_id)
        crumbs = [(ctx.t["nav"]["home"], ctx.page_url("index")),
                  (ctx.t["nav"]["data_tools"], ctx.page_url("data-tools")),
                  (lab_t["title"], ctx.page_url("laboratory/index"))]
        parts = [page_head(ctx, t["title"], t["lead"], crumbs)]
        label = (f'<p class="ws-label-box"><strong>{esc(t["result_label"])}</strong>{preview_mark(ctx, d)}</p>'
                 f'<p>{esc(t["label_text"])}</p><p>{esc(t["caveat"])}</p>'
                 f'<p class="meta">{esc(t["source"])} · {esc(t["model_version"])} {esc(ref["model_version"])}</p>')
        parts.append(section("about-tool", t["about_heading"], label))
        parts.append(self.practical_value_section(ctx, tool_id))
        texts = {k: t["js"][k] for k in sorted(t["js"])}
        parts.append(section("tool", t["tool_heading"],
                             tool_html(t, esc(json.dumps(texts, ensure_ascii=False, sort_keys=True)))
                             + f'<p class="meta ws-nojs">{esc(t["nojs"])}</p>'))
        parts.append(section("reference", t["reference_heading"], table_html(t, ref), lead=t["reference_lead"]))
        parts.append(f'<script src="{esc(ctx.root)}assets/{script}" defer></script>')
        return t["title"], t["description"], "".join(parts)

    @staticmethod
    def _slider(sid, text, lo, hi, step, value):
        return (f'<p class="ws-control"><label for="{sid}">{esc(text)}</label> '
                f'<input type="range" id="{sid}" min="{lo}" max="{hi}" step="{step}" value="{value}"> '
                f'<output id="{sid}-out" for="{sid}">{value}</output></p>')

    def _num(self, ctx, x, digits=4):
        if x is None:
            return "–"
        s = f"{x:.{digits}f}".rstrip("0").rstrip(".")
        s = "0" if s in ("-0", "") else s
        return s.replace(".", ",").replace("-", "−") if ctx.lang == "sv" else s.replace("-", "−")

    def power_index(self, ctx):
        names = "ABCDEF"
        defaults = (30, 25, 15, 12, 10, 8)

        def tool(t, data):
            sliders = "".join(self._slider(f"pi-w{i}", f'{t["party"]} {names[i]}', 0, 60, 1, defaults[i]) for i in range(6))
            pairs = "".join(f'<label class="pi-pair"><input type="checkbox" data-pair="{i}-{j}"> {names[i]}–{names[j]}</label> '
                            for i in range(6) for j in range(i + 1, 6))
            return (f'<div id="pi-tool" class="stack" hidden data-text="{data}"><article class="card">'
                    f'<h3>{esc(t["weights_heading"])}</h3><p>{esc(t["weights_text"])}</p>{sliders}'
                    + self._slider("pi-quota", t["quota"], 34, 90, 1, 51)
                    + f'<fieldset class="pi-pairs"><legend>{esc(t["pairs_heading"])}</legend><p class="meta">{esc(t["pairs_text"])}</p>{pairs}</fieldset>'
                    f'<svg id="pi-plot" class="ws-plot" viewBox="0 0 480 260" role="img" aria-label="{esc(t["plot"])}"></svg>'
                    f'<p class="meta">{esc(t["plot_key"])}</p>'
                    f'<p id="pi-result" class="meta" aria-live="polite"></p></article>'
                    f'<p class="meta">{esc(t["ranges_note"])}</p></div>')

        def table(t, ref):
            th = "".join(f'<th scope="col">{esc(c)}</th>' for c in (t["case"], t["seats"], "Banzhaf", "Shapley–Shubik"))
            rows = []
            for c in ref["cases"]:
                n = len(c["weights"])
                fb = ", ".join(f"{names[i]}–{names[j]}" for i, j in c["forbidden"])
                head = " ".join(str(w) for w in c["weights"]) + f' · q = {self._num(ctx, c["quota"])}' + (f' · {t["forbidden"]}: {fb}' if fb else "")
                if not c["grand_coalition_wins"]:
                    rows.append(f'<tr><th scope="row">{esc(head)}</th><td colspan="3">{esc(t["js"]["no_majority"])}</td></tr>')
                    continue
                fmt = lambda xs: " · ".join(f"{names[i]} {self._num(ctx, xs[i], 3)}" for i in range(n))
                rows.append(f'<tr><th scope="row">{esc(head)}</th><td>{esc(fmt(c["weight_share"]))}</td>'
                            f'<td>{esc(fmt(c["banzhaf"]))}</td><td>{esc(fmt(c["shapley_shubik"]))}</td></tr>')
            return f'<div class="table-wrap"><table><thead><tr>{th}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'
        return self._ppir_page(ctx, "power_index", self.POWER_INDEX_TOOL, "power-index", tool, table, "lab-power-index.js")

    def conflict_feedback(self, ctx):
        def tool(t, data):
            s = self._slider
            return (f'<div id="cf-tool" class="stack" hidden data-text="{data}"><article class="card">'
                    f'<h3>{esc(t["model_heading"])}</h3><p>{esc(t["model_text"])}</p>'
                    + s("cf-a", t["a"], 0, 1.2, 0.01, 0.5) + s("cf-b", t["b"], -0.5, 0.8, 0.01, 0.2)
                    + s("cf-c", t["c"], 0, 1.2, 0.01, 0.5) + s("cf-d", t["d"], -0.5, 0.8, 0.01, 0.2)
                    + s("cf-ua", "u_A", -0.2, 0.3, 0.01, 0.05) + s("cf-ub", "u_B", -0.2, 0.3, 0.01, 0.05)
                    + s("cf-a0", "A(0)", 0, 1, 0.01, 0.1) + s("cf-b0", "B(0)", 0, 1, 0.01, 0.1)
                    + f'<svg id="cf-plot" class="ws-plot" viewBox="0 0 480 260" role="img" aria-label="{esc(t["plot"])}"></svg>'
                    f'<p class="meta">{esc(t["plot_key"])}</p>'
                    f'<p id="cf-result" class="meta" aria-live="polite"></p></article>'
                    f'<p class="meta">{esc(t["ranges_note"])}</p></div>')

        def table(t, ref):
            th = "".join(f'<th scope="col">{esc(c)}</th>' for c in ("a, b, c, d; u_A, u_B", "ρ(M)", t["fixed"], t["clipped_steps"], t["after"]))
            rows = []
            for c in ref["cases"]:
                p = c["params"]
                head = ", ".join(self._num(ctx, p[k], 2) for k in "abcd") + "; " + ", ".join(self._num(ctx, p[k], 2) for k in ("uA", "uB"))
                fp = c["fixed_point_unclipped"]
                fps = "–" if fp is None else f"({self._num(ctx, fp[0], 3)}, {self._num(ctx, fp[1], 3)})"
                end = c["path_at"][str(p["steps"])]
                rows.append(f'<tr><th scope="row">{esc(head)}</th><td>{self._num(ctx, c["spectral_radius"], 3)}</td><td>{esc(fps)}</td>'
                            f'<td>{c["clipping"]["steps_with_clipping"]}</td>'
                            f'<td>({self._num(ctx, end[0], 3)}, {self._num(ctx, end[1], 3)})</td></tr>')
            return f'<div class="table-wrap"><table><thead><tr>{th}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'
        return self._ppir_page(ctx, "conflict_feedback", self.CONFLICT_FEEDBACK_TOOL, "conflict-feedback", tool, table,
                               "lab-conflict-feedback.js")

    BRAINSHIFT_TOOL = "FSRI-TOOL-BRAINSHIFT"

    def brainshift(self, ctx):
        """FSRI-B33: BrainShift method lab for a planned module (preview only until G5).

        Every number in the static tables comes from lab/brainshift/reference_results.json and
        recovery_results.json, so the page shows real results without JavaScript.
        """
        t = ctx.t["pages"]["brainshift"]
        lab_t = ctx.t["pages"]["laboratory"]
        ref = read_json(ROOT / "lab" / "brainshift" / "reference_results.json")
        rec_path = ROOT / "lab" / "brainshift" / "recovery_results.json"
        rec = read_json(rec_path) if rec_path.exists() else None
        rates_path = ROOT / "lab" / "brainshift" / "verdict_rates.json"
        rates = read_json(rates_path) if rates_path.exists() else None
        caveat = ""
        if rates:  # FSRI-B34 follow-up: measured verdict rates next to the comparison
            cnt = {"M1": [0, 0], "M2": [0, 0]}
            for sc in rates["scenarios"]:
                cnt[sc["generator"]][0] += sc["h2_verdicts"].get("M2", 0)
                cnt[sc["generator"]][1] += sum(sc["h2_verdicts"].values())
            text = (t["caveat"].replace("{m1_m2}", str(cnt["M1"][0])).replace("{m1_n}", str(cnt["M1"][1]))
                    .replace("{m2_m2}", str(cnt["M2"][0])).replace("{m2_n}", str(cnt["M2"][1])))
            caveat = f'<p class="bs-caveat" id="bs-caveat"><strong>{esc(t["caveat_heading"])}</strong> {esc(text)}</p>'
        _, d = self.statement(self.BRAINSHIFT_TOOL)
        num = lambda x, k=3: self._num(ctx, x, k)
        crumbs = [(ctx.t["nav"]["home"], ctx.page_url("index")),
                  (ctx.t["nav"]["data_tools"], ctx.page_url("data-tools")),
                  (lab_t["title"], ctx.page_url("laboratory/index"))]
        parts = [page_head(ctx, t["title"], t["lead"], crumbs)]
        paras = lambda xs: "".join(f"<p>{esc(x)}</p>" for x in xs)
        lis = lambda xs: "<ul class=\"stack\">" + "".join(f"<li>{esc(x)}</li>" for x in xs) + "</ul>"
        label = (f'<p class="ws-label-box"><strong>{esc(t["result_label"])}</strong>{preview_mark(ctx, d)}</p>'
                 f'<p>{esc(t["label_text"])}</p>')
        status_rows = "".join(f'<tr><th scope="row">{esc(a)}</th><td>{esc(b)}</td></tr>' for a, b in t["status_rows"])
        parts.append(section("overview", t["overview_heading"], label + paras(t["overview"])
                             + f'<div class="table-wrap"><table><caption>{esc(t["status_caption"])}</caption><tbody>{status_rows}</tbody></table></div>'))
        parts.append(self.practical_value_section(ctx, self.BRAINSHIFT_TOOL))
        th = "".join(f'<th scope="col">{esc(h)}</th>' for h in t["models_cols"])
        mrows = "".join(f'<tr><th scope="row">{esc(m[0])}</th>' + "".join(f"<td>{esc(c)}</td>" for c in m[1:]) + "</tr>" for m in t["models"])
        gloss = "".join(f"<dt>{esc(a)}</dt><dd>{esc(b)}</dd>" for a, b in t["glossary"])
        parts.append(section("models", t["models_heading"],
                             f'<div class="table-wrap"><table><thead><tr>{th}</tr></thead><tbody>{mrows}</tbody></table></div>'
                             f'<h3>{esc(t["assumptions_heading"])}</h3>{lis(t["assumptions"])}'
                             f'<h3>{esc(t["glossary_heading"])}</h3><dl class="bs-glossary">{gloss}</dl>'
                             f'<p>{link(ctx, self.site["repository_url"] + "/blob/main/lab/brainshift/MODEL.md", t["model_link"])}</p>', lead=t["models_lead"]))
        # interactive tool
        texts = {k: t["js"][k] for k in sorted(t["js"])}
        data = esc(json.dumps(texts, ensure_ascii=False, sort_keys=True))
        s = self._slider
        opts = "".join(f'<option value="{esc(k)}">{esc(v)}</option>' for k, v in t["scenarios"])
        kinds = "".join(f'<option value="{esc(k)}">{esc(t["js"]["kinds"][k])}</option>' for k in ("stable", "gradual", "regime"))
        sumth = "".join(f'<th scope="col">{esc(h)}</th>' for h in t["summary_cols"])
        cmpth = "".join(f'<th scope="col">{esc(h)}</th>' for h in t["compare_cols"])
        recth = "".join(f'<th scope="col">{esc(h)}</th>' for h in t["recovery_cols"])
        tool = (f'<div id="bs-tool" class="stack" hidden data-text="{data}">'
                f'<article class="card"><h3>{esc(t["explore_heading"])}</h3><p>{esc(t["explore_text"])}</p>'
                f'<p class="ws-control"><label for="bs-scenario">{esc(t["scenario"])}</label> <select id="bs-scenario">{opts}</select></p>'
                f'<p id="bs-scenario-note" class="meta" aria-live="polite"></p>'
                f'<p class="ws-control"><label for="bs-model">{esc(t["model"])}</label> <select id="bs-model">'
                f'<option value="M1">{esc(t["model_m1"])}</option><option value="M2">{esc(t["model_m2"])}</option></select></p>'
                + s("bs-v0", t["v_easy"], -2, 10, 0.1, 2) + s("bs-v1", t["v_hard"], -2, 10, 0.1, 2)
                + s("bs-a", t["a"], 0.5, 3, 0.05, 2) + s("bs-ter", t["ter"], 0.1, 0.6, 0.01, 0.3)
                + s("bs-lam", t["lam"], 0, 10, 0.5, 0) + s("bs-n", t["n"], 20, 1000, 10, 200)
                + f'<p class="ws-control"><label for="bs-seed">{esc(t["seed"])}</label> '
                  f'<input type="number" id="bs-seed" min="0" max="999999" step="1" value="101"></p>'
                f'<p class="bs-buttons"><button type="button" id="bs-run" class="button">{esc(t["run"])}</button> '
                f'<button type="button" id="bs-cancel" class="button secondary">{esc(t["cancel"])}</button> '
                f'<button type="button" id="bs-reset" class="button secondary">{esc(t["reset"])}</button> '
                f'<progress id="bs-progress" hidden aria-label="{esc(t["progress"])}"></progress></p>'
                f'<p id="bs-run-status" class="meta" role="status" aria-live="polite"></p>'
                f'<div id="bs-results" hidden>'
                f'<svg id="bs-plot" class="ws-plot" viewBox="0 0 520 300" role="img" aria-label="{esc(t["plot"])}"></svg>'
                f'<p class="meta">{esc(t["plot_key"])}</p>'
                f'<div class="table-wrap"><table><caption>{esc(t["summary_caption"])}</caption><thead><tr>{sumth}</tr></thead>'
                f'<tbody id="bs-summary-body"></tbody></table></div><p id="bs-analytic" class="meta"></p></div></article>'
                f'<article class="card" id="compare"><h3>{esc(t["compare_heading"])}</h3>{paras(t["compare_text"])}'
                f'{caveat}'
                f'<p class="bs-buttons"><button type="button" id="bs-compare" class="button">{esc(t["compare_run"])}</button> '
                f'<button type="button" id="bs-recovery-run" class="button secondary">{esc(t["recovery_run"])}</button></p>'
                f'<p id="bs-compare-status" class="meta" role="status" aria-live="polite"></p>'
                f'<div class="table-wrap"><table><caption>{esc(t["compare_caption"])}</caption><thead><tr>{cmpth}</tr></thead>'
                f'<tbody id="bs-compare-body"></tbody></table></div>'
                f'<div id="bs-recovery" hidden><div class="table-wrap"><table><caption>{esc(t["recovery_caption"])}</caption>'
                f'<thead><tr>{recth}</tr></thead><tbody id="bs-recovery-body"></tbody></table></div></div></article>'
                f'<article class="card" id="time"><h3>{esc(t["m3_heading"])}</h3>{paras(t["m3_text"])}'
                f'<p class="ws-control"><label for="bs-m3-kind">{esc(t["m3_kind"])}</label> <select id="bs-m3-kind">{kinds}</select> '
                f'<button type="button" id="bs-m3-run" class="button">{esc(t["run"])}</button></p>'
                f'<svg id="bs-m3-plot" class="ws-plot" viewBox="0 0 520 240" role="img" aria-label="{esc(t["m3_plot"])}"></svg>'
                f'<p class="meta">{esc(t["m3_plot_key"])}</p><p id="bs-m3-status" class="meta" role="status" aria-live="polite"></p></article>'
                f'<article class="card" id="export"><h3>{esc(t["io_heading"])}</h3><p>{esc(t["io_text"])}</p>'
                f'<p class="bs-buttons"><button type="button" id="bs-export-json" class="button">{esc(t["export_json"])}</button> '
                f'<button type="button" id="bs-export-csv" class="button secondary">{esc(t["export_csv"])}</button></p>'
                f'<p class="ws-control"><label for="bs-import">{esc(t["import"])}</label> '
                f'<input type="file" id="bs-import" accept="application/json,.json"></p>'
                f'<p id="bs-io-status" class="meta" role="status" aria-live="polite"></p>'
                f'<details><summary>{esc(t["manifest_summary"])}</summary><pre id="bs-manifest" class="bs-manifest"></pre></details></article>'
                f'<p class="meta">{esc(t["ranges_note"])}</p></div>')
        parts.append(section("tool", t["tool_heading"], tool + f'<p class="meta ws-nojs">{esc(t["nojs"])}</p>'))
        # hypotheses
        hyp = "".join(f'<article class="card"><h3><code>{esc(h["id"])}</code> {esc(h["title"])}</h3>'
                      + "".join(f'<p><strong>{esc(t["hyp_fields"][k])}:</strong> {esc(h[k])}</p>'
                                for k in ("statement", "estimand", "outcome", "comparison", "rule", "supports", "weakens", "undecided"))
                      + "</article>" for h in t["hypotheses"])
        parts.append(section("hypotheses", t["hypotheses_heading"], f'<div class="stack">{hyp}</div>', lead=t["hypotheses_lead"]))
        # protocol and evidence
        srcs = "".join(f'<li>{esc(x["text"])} <span class="meta">({esc(x["status"])})</span></li>' for x in t["sources"])
        parts.append(section("protocol", t["protocol_heading"],
                             paras(t["protocol_text"]) + lis(t["protocol_points"])
                             + f'<p>{link(ctx, self.site["repository_url"] + "/blob/main/lab/brainshift/PROTOCOL.md", t["protocol_link"])}</p>'
                             + f'<h3>{esc(t["sources_heading"])}</h3><ul class="stack">{srcs}</ul>'
                             + f'<h3>{esc(t["open_heading"])}</h3>{lis(t["open_questions"])}'
                             + f'<h3>{esc(t["history_heading"])}</h3>{lis(t["history"])}'))
        # reference results (static)
        a = ref["analytic"]
        rows = "".join(f'<tr><th scope="row">{num(c["dt"], 4)}</th><td>{num(c["p_correct"])}</td><td>{num(c["mean_dt_correct"])}</td></tr>'
                       for c in ref["time_step"])
        rows += f'<tr><th scope="row">{esc(t["analytic"])}</th><td>{num(a["p_correct"])}</td><td>{num(a["mean_decision_time"])}</td></tr>'
        th = "".join(f'<th scope="col">{esc(h)}</th>' for h in t["timestep_cols"])
        body = (f'<h3>{esc(t["timestep_heading"])}</h3><p>{esc(t["timestep_text"])}</p>'
                f'<div class="table-wrap"><table><thead><tr>{th}</tr></thead><tbody>{rows}</tbody></table></div>')
        verdict = t["js"]["verdicts"]
        m3rows = "".join(f'<tr><th scope="row">{esc(t["js"]["kinds"][k])}</th><td>{num(v["mse"]["stable"])}</td><td>{num(v["mse"]["gradual"])}</td>'
                         f'<td>{num(v["mse"]["regime"])}</td><td>{esc(verdict[v["h3"]["verdict"]])}</td></tr>' for k, v in ref["m3"].items())
        th = "".join(f'<th scope="col">{esc(h)}</th>' for h in t["m3_cols"])
        body += (f'<h3>{esc(t["m3_ref_heading"])}</h3><div class="table-wrap"><table><thead><tr>{th}</tr></thead>'
                 f'<tbody>{m3rows}</tbody></table></div>')
        if rec:
            th = "".join(f'<th scope="col">{esc(h)}</th>' for h in t["param_cols"])
            prow = "".join(
                f'<tr><th scope="row">v = {num(x["true"]["v"][0], 2)} / {num(x["true"]["v"][1], 2)}, a = {num(x["true"]["a"], 2)}, '
                f'Ter = {num(x["true"]["ter"], 2)} · {esc(t["seed"])} {x["seed"]}</th>'
                f'<td>{num(x["fit"]["params"]["v"][0], 2)} / {num(x["fit"]["params"]["v"][1], 2)}</td>'
                f'<td>{num(x["fit"]["params"]["a"], 2)}</td><td>{num(x["fit"]["params"]["ter"], 3)}</td></tr>'
                for x in rec["parameter_recovery"])
            body += (f'<h3>{esc(t["param_heading"])}</h3><p>{esc(t["param_text"])}</p>'
                     f'<div class="table-wrap"><table><thead><tr>{th}</tr></thead><tbody>{prow}</tbody></table></div>')
            th = "".join(f'<th scope="col">{esc(h)}</th>' for h in t["recovery_cols"])
            crow = ""
            for n, conf in rec["model_recovery"]["confusion"].items():
                for g in ("M1", "M2"):
                    crow += (f'<tr><th scope="row">{esc(t["js"]["generated_by"].replace("{m}", g))}, n = {esc(n)}</th>'
                             + "".join(f"<td>{conf[g].get(v, 0)}</td>" for v in ("M1", "M2", "NOT_DISTINGUISHABLE", "INSUFFICIENT_DATA"))
                             + "</tr>")
            body += (f'<h3>{esc(t["model_rec_heading"])}</h3><p>{esc(t["model_rec_text"])}</p>'
                     f'<div class="table-wrap"><table><thead><tr>{th}</tr></thead><tbody>{crow}</tbody></table></div>')
            if "m3_power" in rec:
                th = "".join(f'<th scope="col">{esc(h)}</th>' for h in t["m3_power_cols"])
                prow = ""
                for k, c in rec["m3_power"]["verdicts"].items():
                    other = c.get("STABLE", 0) + c.get("GRADUAL", 0)
                    prow += (f'<tr><th scope="row">{esc(t["js"]["kinds"][k])}</th><td>{c.get("M3", 0)}</td><td>{other}</td>'
                             f'<td>{c.get("NOT_DISTINGUISHABLE", 0)}</td></tr>')
                body += (f'<h3>{esc(t["m3_power_heading"])}</h3><p>{esc(t["m3_power_text"])}</p>'
                         f'<div class="table-wrap"><table><thead><tr>{th}</tr></thead><tbody>{prow}</tbody></table></div>')
        if rates:
            th = "".join(f'<th scope="col">{esc(h)}</th>' for h in t["rates_cols"])
            rrow = ""
            for sc in rates["scenarios"]:
                g, v = sc["params"], sc["h2_verdicts"]
                head = (f'{esc(sc["generator"])}: v = {num(g["v"][0], 1)} / {num(g["v"][1], 1)}, a = {num(g["a"], 1)}, '
                        f'Ter = {num(g["ter"], 1)}' + (f', λ = {num(g["lam"], 1)}' if sc["generator"] == "M2" else ""))
                rrow += (f'<tr><th scope="row">{head}</th>'
                         + "".join(f"<td>{v.get(k, 0)}</td>" for k in ("M1", "M2", "NOT_DISTINGUISHABLE", "INSUFFICIENT_DATA"))
                         + "</tr>")
            body += (f'<h3 id="verdict-rates">{esc(t["rates_heading"])}</h3><p>{esc(t["rates_text"])}</p>'
                     f'<div class="table-wrap"><table><thead><tr>{th}</tr></thead><tbody>{rrow}</tbody></table></div>')
        body += f'<p class="meta">{esc(t["source"])} · {esc(t["model_version"])} {esc(ref["model_version"])}</p>'
        parts.append(section("reference", t["reference_heading"], body, lead=t["reference_lead"]))
        parts.append(f'<script src="{esc(ctx.root)}assets/lab-brainshift.js" defer></script>')
        return t["title"], t["description"], "".join(parts)

    TWO_STAGE_TOOL = "FSRI-TOOL-TWO-STAGE"

    def two_stage(self, ctx):
        """FSRI-DEM-004: two-stage resilience lab for a planned module (published under FSRI-B49).

        The page shows the preregistered question, the four stage-2 variables and the lock of the preregistration.
        The interactive part and the static table use synthetic data only (lab/two-stage-resilience/model.py);
        no real country gets a stage-2 value before the confirmatory test has been run and locked.
        """
        t = ctx.t["pages"]["two_stage"]
        lab_t = ctx.t["pages"]["laboratory"]
        lab_dir = ROOT / "lab" / "two-stage-resilience"
        ref = read_json(lab_dir / "reference_results.json")
        lock = read_json(lab_dir / "prereg.lock")
        _, d = self.statement(self.TWO_STAGE_TOOL)
        num = lambda x, k=3: self._num(ctx, x, k)
        repo = self.site["repository_url"] + "/blob/main/lab/two-stage-resilience/"
        crumbs = [(ctx.t["nav"]["home"], ctx.page_url("index")),
                  (ctx.t["nav"]["data_tools"], ctx.page_url("data-tools")),
                  (lab_t["title"], ctx.page_url("laboratory/index"))]
        paras = lambda xs: "".join(f"<p>{esc(x)}</p>" for x in xs)
        lis = lambda xs: "<ul class=\"stack\">" + "".join(f"<li>{esc(x)}</li>" for x in xs) + "</ul>"
        parts = [page_head(ctx, t["title"], t["lead"], crumbs)]
        label = (f'<p class="ws-label-box"><strong>{esc(t["result_label"])}</strong>{preview_mark(ctx, d)}</p>'
                 f'<p>{esc(t["label_text"])}</p>')
        rows = [(a, b) for a, b in t["status_rows"]] + [(t["lock_row"], f'{lock["sha256"]} · {lock["locked_utc"]}')]
        status_rows = "".join(f'<tr><th scope="row">{esc(a)}</th><td>{esc(b)}</td></tr>' for a, b in rows)
        parts.append(section("question", t["question_heading"], label + paras(t["question"])
                             + f'<div class="table-wrap"><table><caption>{esc(t["status_caption"])}</caption>'
                               f'<tbody>{status_rows}</tbody></table></div>'))
        parts.append(self.practical_value_section(ctx, self.TWO_STAGE_TOOL))
        if t.get("learned"):  # FSRI-B38: the locked result and what it taught
            parts.append(section("learned", t["learned_heading"], lis(t["learned"])))
            parts.append(section("next-step", t["nextstep_heading"], paras(t["nextstep"])))
        stages = "".join(f'<article class="card"><h3>{esc(s["name"])}</h3><p>{esc(s["text"])}</p></article>' for s in t["stages"])
        parts.append(section("idea", t["idea_heading"], paras(t["idea"]) + f'<div class="stack">{stages}</div>'))
        th = "".join(f'<th scope="col">{esc(h)}</th>' for h in t["variables_cols"])
        vrows = "".join(f'<tr><th scope="row">{esc(v[0])}</th>' + "".join(f"<td>{esc(c)}</td>" for c in v[1:]) + "</tr>"
                        for v in t["variables"])
        parts.append(section("variables", t["variables_heading"],
                             f'<div class="table-wrap"><table><thead><tr>{th}</tr></thead><tbody>{vrows}</tbody></table></div>'
                             f'<h3>{esc(t["robustness_heading"])}</h3>{lis(t["robustness"])}'
                             f'<h3>{esc(t["exploratory_heading"])}</h3>{paras(t["exploratory"])}', lead=t["variables_lead"]))
        texts = {k: t["js"][k] for k in sorted(t["js"])}
        data = esc(json.dumps(texts, ensure_ascii=False, sort_keys=True))
        s = self._slider
        cols = "".join(f'<th scope="col">{esc(h)}</th>' for h in t["levels_cols"])
        tool = (f'<div id="ts-tool" class="stack" hidden data-text="{data}">'
                f'<article class="card"><h3>{esc(t["explore_heading"])}</h3>{paras(t["explore_text"])}'
                + s("ts-n", t["n"], 50, 2000, 10, 300) + s("ts-rate", t["rate"], 0.01, 0.3, 0.01, 0.05)
                + s("ts-flag_share", t["flag_share"], 0.05, 1, 0.05, 0.5) + s("ts-noise1", t["noise1"], 0, 3, 0.1, 0.6)
                + s("ts-mix", t["mix"], 0, 3, 0.1, 1) + s("ts-signal", t["signal"], 0, 3, 0.1, 0.8)
                + f'<p class="ws-control"><label for="ts-seed">{esc(t["seed"])}</label> '
                  f'<input type="number" id="ts-seed" min="0" max="999999" step="1" value="2026"></p>'
                f'<p class="bs-buttons"><button type="button" id="ts-run" class="button">{esc(t["run"])}</button> '
                f'<button type="button" id="ts-reset" class="button secondary">{esc(t["reset"])}</button></p>'
                f'<p id="ts-status" class="meta" role="status" aria-live="polite"></p>'
                f'<div id="ts-results" hidden>'
                f'<div class="table-wrap"><table><caption>{esc(t["levels_caption"])}</caption><thead><tr>{cols}</tr></thead>'
                f'<tbody id="ts-levels-body"></tbody></table></div><ul id="ts-summary" class="stack"></ul>'
                f'<svg id="ts-plot" class="ws-plot" viewBox="0 0 520 300" role="img" aria-label="{esc(t["plot"])}"></svg>'
                f'<p class="meta">{esc(t["plot_key"])}</p></div></article>'
                f'<p class="meta">{esc(t["ranges_note"])}</p></div>')
        parts.append(section("tool", t["tool_heading"], tool + f'<p class="meta ws-nojs">{esc(t["nojs"])}</p>'))
        # static reference (synthetic), readable without JavaScript
        th = "".join(f'<th scope="col">{esc(h)}</th>' for h in t["reference_cols"])
        rrows = ""
        for key, name in t["scenarios"]:
            sc = ref["scenarios"][key]
            if sc.get("status") != "OK":
                continue
            te = sc["test"]
            lv = te["levels"]
            rrows += (f'<tr><th scope="row">{esc(name)}</th><td>{te["events_flagged"]}/{te["events"]}</td>'
                      f'<td>{num(te["base_rate_flagged"])}</td>'
                      + "".join(f'<td>{lv[k]["events"]}/{lv[k]["n"]}</td>' for k in ("risk", "decline", "stressed"))
                      + f'<td>{num(te["avg_precision_s2"])}</td><td>{num(te["avg_precision_s1"])}</td></tr>')
        parts.append(section("reference", t["reference_heading"],
                             f'<div class="table-wrap"><table><thead><tr>{th}</tr></thead><tbody>{rrows}</tbody></table></div>'
                             f'<p class="meta">{esc(t["source"])} · {esc(t["model_version"])} {esc(ref["model_version"])}</p>',
                             lead=t["reference_lead"]))
        parts.append(section("preregistration", t["prereg_heading"],
                             paras(t["prereg_text"]) + lis(t["prereg_points"])
                             + f'<p>{link(ctx, repo + "PREREGISTRATION.md", t["prereg_link"])}</p>'
                             + f'<p class="meta">{esc(t["lock_row"])}: <code>{esc(lock["sha256"])}</code> · {esc(lock["locked_utc"])}</p>'))
        steps = "".join(f'<li><strong>{esc(a)}</strong> {esc(b)}</li>' for a, b in t["next"])
        parts.append(section("next", t["next_heading"], f'<ol class="stack">{steps}</ol>'))
        srcs = "".join(f"<li>{esc(x)}</li>" for x in t["sources"])
        parts.append(section("sources", t["sources_heading"], f'<ul class="stack">{srcs}</ul><p class="meta">{esc(t["sources_note"])}</p>'))
        parts.append(f'<script src="{esc(ctx.root)}assets/lab-two-stage.js" defer></script>')
        return t["title"], t["description"], "".join(parts)

    def methodology(self, ctx):
        t = ctx.t["pages"]["methodology"]
        home = (ctx.t["nav"]["home"], ctx.page_url("index"))
        principles = self.stm(ctx, "FSRI-STM-PRINCIPLE") + self.stm(ctx, "FSRI-STM-RULES") + self.stm(ctx, "FSRI-STM-HOW-WE-WORK")
        protocols = self.cards(ctx, self.visible("protocols"), lambda c, e, d: simple_card(c, e, d))
        order = ("DRAFT", "PILOT", "FROZEN", "PREREGISTERED", "EXECUTED", "RESULTS_REPORTED", "REPLICATED", "PEER_REVIEWED")
        steps = "".join(f"<li>{esc(ctx.t['stages'][s])}</li>" for s in order)
        classes = "".join(f"<li>{esc(v)}</li>" for _, v in sorted(t["classes"].items(), key=lambda kv: list(t["classes"]).index(kv[0])))
        parts = [page_head(ctx, t["title"], None, [home]),
                 section("principles", t["principles_heading"], principles),
                 section("protocols", t["protocols_heading"], protocols),
                 section("lifecycle", t["lifecycle_heading"], f'<ol class="steps">{steps}</ol>'),
                 section("classes", t["classes_heading"], f'<ul class="stack">{classes}</ul>')]
        return t["title"], t["description"], "".join(parts)

    def about(self, ctx):
        t = ctx.t["pages"]["about"]
        home = (ctx.t["nav"]["home"], ctx.page_url("index"))
        parts = [page_head(ctx, t["title"], None, [home]),
                 section("institute", self.site["institute"]["name"], self.stm(ctx, "FSRI-STM-INSTITUTE", with_name=False)),
                 section("mission", t["mission_heading"], self.stm(ctx, "FSRI-STM-MISSION", with_name=False)),
                 section("vision", t["vision_heading"], self.stm(ctx, "FSRI-STM-VISION", with_name=False)
                         + self.stm(ctx, "FSRI-STM-NEXT-MAPS")),
                 section("principle", t["principle_heading"], self.stm(ctx, "FSRI-STM-PRINCIPLE", with_name=False)),
                 section("who", t["who_heading"], self.stm(ctx, "FSRI-STM-WHO", with_name=False)
                         + self.stm(ctx, "FSRI-STM-CONTACT") + f'<p>{esc(self.site["contact"]["display"])}</p>',
                         extra_ids=("contact",))]
        return t["title"], t["description"], "".join(parts)

    def forecasts(self, ctx):
        t = ctx.t["pages"]["forecasts"]
        home = (ctx.t["nav"]["home"], ctx.page_url("index"))
        details = []
        for e, d in sorted(self.visible("forecasts"), key=lambda x: (x[0]["election_date"], x[0]["id"])):
            vs = e["voteshift"]
            shares = "".join(
                f"<tr><th scope=\"row\">{esc(k)}</th><td>{vs['shares'][k]:.1f} %</td>"
                f"<td>{vs['interval80'][k][0]:.1f}–{vs['interval80'][k][1]:.1f} %</td></tr>"
                for k in sorted(vs["shares"], key=lambda k: (-vs["shares"][k], k)))
            base = []
            for name, b in sorted(e.get("baselines", {}).items()):
                for item in (b if isinstance(b, list) else [b]):
                    probs = ", ".join(f"{esc(k)} {v * 100:.1f} %" for k, v in
                                      sorted(item.get("winner_probs", {}).items(), key=lambda kv: (-kv[1], kv[0])) if v >= 0.0005)
                    src = f" ({esc(item['source'])})" if item.get("source") else ""
                    base.append(f"<li><strong>{esc(name)}</strong>{src}: {probs}</li>")
            commit = e["commit"]
            commit_link = link(ctx, f"{self.site['repository_url']}/commit/{commit}", commit[:12])
            lock_link = link(ctx, f"{self.site['repository_url']}/blob/{commit}/{e['url']}", e["url"].rsplit("/", 1)[-1])
            cls = "card is-preview" if d.preview_only else "card"
            details.append(
                f'<article class="{cls}" id="{esc(e["id"].lower())}"><h3>{esc(ctx.bi(e["name"]))}{preview_mark(ctx, d)}</h3>'
                f'<dl class="facts"><dt>{esc(t["class"])}</dt><dd>{esc(e["forecast_class"])}</dd>'
                f'<dt>{esc(t["lock"])}</dt><dd>{esc(e["lock_date"])} ({esc(e["locked_utc"])})</dd>'
                f'<dt>{esc(t["lock_sha"])}</dt><dd><code class="hash">{esc(e["lock_sha256"])}</code></dd>'
                f'<dt>{esc(t["protocol"])}</dt><dd><code class="hash">{esc(e["protocol_sha256"])}</code></dd>'
                f'<dt>{esc(t["commit"])}</dt><dd>{commit_link} · {lock_link}</dd>'
                f'<dt>{esc(t["outcome"])}</dt><dd>{esc(outcome_text(t, e))}</dd></dl>'
                + (f'<p class="caveat">{esc(fallback_text(t, vs))}</p>' if vs.get("kind") == "fallback" else "")
                + f'<div class="table-wrap"><table><caption>{esc(t["shares"])}</caption><tbody>{shares}</tbody></table></div>'
                + (f'<p><strong>{esc(t["baselines"])}</strong></p><ul class="stack">{"".join(base)}</ul>' if base else "")
                + "</article>")
        board = read_json(REGISTRY / "forecasts.json").get("board", {}) if (REGISTRY / "forecasts.json").exists() else {}
        scored = board.get("scored_elections", 0)
        parts = [page_head(ctx, t["title"], t["lead"], [home]),
                 section("scorecard", t["scored"], f'<p><strong>{esc(str(scored))}</strong></p><p>{esc(t["verdict_pending"])}</p>'),
                 section("overview", t["title"], self.forecast_summary_table(ctx, full=True)),
                 section("locked", t["lock"], '<div class="stack">' + "".join(details) + "</div>" if details else empty(ctx))]
        return t["title"], t["description"], "".join(parts)

    def programme_page(self, entry, decision):
        def fn(ctx):
            home = (ctx.t["nav"]["home"], ctx.page_url("index"))
            research = (ctx.t["nav"]["research"], ctx.page_url("research"))
            title = ctx.bi(entry["name"])
            projects = self.cards(ctx, self.visible("projects", programme=entry["id"]), project_card)
            studies = [(e, d) for e, d in self.visible("studies") if e.get("programme") == entry["id"]]
            body = (f'<p class="eyebrow">{esc(ctx.bi(entry["status_label"]))}{preview_mark(ctx, decision)}</p>'
                    f'<p>{esc(ctx.bi(entry["summary"]))}</p>')
            parts = [page_head(ctx, title, None, [home, research]), section("overview", title, body),
                     section("tracks", ctx.t["pages"]["research"]["tracks_heading"], projects)]
            if studies:
                parts.append(section("studies", ctx.t["pages"]["research"]["studies_heading"], self.studies_table(ctx)))
            return title, ctx.bi(entry["summary"])[:300], "".join(parts)
        return fn

    def study_page(self, entry, decision):
        def fn(ctx):
            home = (ctx.t["nav"]["home"], ctx.page_url("index"))
            research = (ctx.t["nav"]["research"], ctx.page_url("research"))
            ui = ctx.t["ui"]
            xw = self.crosswalk.get(entry["id"], {})
            proj = self.reg.get(entry.get("project", ""))
            proj_txt = ""
            if proj and self.decide(proj).publish:
                proj_txt = f'<dt>{esc(ui["programme"])}</dt><dd>{esc(ctx.bi(proj["name"]))}</dd>'
            body = (f'<dl class="facts"><dt>{esc(ui["study_id"])}</dt><dd>{esc(entry["id"])}{preview_mark(ctx, decision)}</dd>'
                    f'<dt>{esc(ui["fsri_id"])}</dt><dd>{esc(xw.get("fsri_id", "–"))}</dd>'
                    f'<dt>{esc(ui["stage"])}</dt><dd>{esc(ctx.t["stages"].get(entry.get("study_stage", "UNSTAGED"), ""))}</dd>'
                    f'{proj_txt}</dl><p>{esc(ctx.bi(entry["summary"]))}</p>')
            return entry["id"], ctx.bi(entry["summary"])[:300], page_head(ctx, entry["id"], None, [home, research]) + section(
                "study", ui["evidence"], body)
        return fn

    def not_found(self):
        ctx = Ctx("en", self.text["en"], "404", "404.html", self.site, self.mode == "preview",
                  {"registry_digest": self.registry_digest})
        sv = self.text["sv"]
        main = (page_head(ctx, "Page not found") +
                section("not-found", "Page not found",
                        f'<p><a href="{ctx.href("index.html")}">{esc(ctx.t["nav"]["home"])}</a></p>'
                        f'<p lang="sv">Sidan finns inte. <a href="{ctx.href("index_sv.html")}">{esc(sv["nav"]["home"])}</a></p>'))
        self.emit("404.html", self.render(ctx, "Page not found", "Page not found", main, "index_sv.html", "404.html")
                  .replace('<link rel="canonical" href="https://fieldshift.org/404.html">\n', ""))

    # ---------- legacy ----------
    def git_bytes(self, path, ref=None):
        ref = ref or self.git_ref
        res = subprocess.run(["git", "-C", str(ROOT), "show", f"{ref}:{path}"], capture_output=True)
        if res.returncode:
            raise BuildBlocked(f"allowlisted file {path} is not in {ref}: {res.stderr.decode(errors='ignore').strip()}")
        return res.stdout

    def legacy(self):
        for path in self.allow["files"]:
            self.emit(path, self.git_bytes(path))
        # Archived start pages are the dated versions that were live at the baseline, not later edits.
        for src, dst in sorted(self.allow["archived_copies"].items()):
            self.emit(dst, self.git_bytes(src, self.allow["baseline_commit"]))

    # ---------- run ----------
    def build(self):
        self.check_content()
        # FSRI-B39: preview only, except the pages in ppir.PRODUCTION_PAGES that pass the owner's approval, the
        # page-content hash and the module's publication status (owner request 2026-12-10). The hub decides.
        self.ppir = ppirmod.Hub(self)
        self.icd = icdmod.Entrance(self)  # FSRI-B45: preview only, fail-closed in production
        self.acr = acrmod.Lab(self)  # FS-ACR-01: production only with an approved entry and matching page hash
        self.nvc = nvcmod.Lab(self)  # FS-NVC-01: the same rule
        # FSRI-B20: the start pages are kept byte for byte from the repository when the allowlist says so,
        # and the engine then generates no start page of its own.
        kept = set(self.allow.get("kept_start_pages", {}).get("files", []))
        nav_pages = [("home", "index", self.home), ("research", "research", self.research),
                     ("publications", "publications", self.publications), ("data_tools", "data-tools", self.data_tools),
                     ("methodology", "methodology", self.methodology), ("about", "about", self.about),
                     ("forecasts", "forecasts", self.forecasts)]
        for key, base, fn in nav_pages:
            if f"{base}.html" in kept:
                continue
            self.page(key, base, fn)
        if self.visible("lab"):  # FSRI-B24: no laboratory page without a publishable lab register
            self.page("data_tools", "laboratory/index", self.laboratory)
            self.emit("assets/lab-cards.css", (ASSETS / "lab-cards.css").read_bytes())
            for page, entry, decision in self.lab_pages().values():
                self.page("data_tools", f'laboratory/{page["slug"]}', self.lab_module_page(page, entry, decision))
        if any(e["id"] == self.WATER_STAIRCASE_TOOL for e, _ in self.visible("tools")):  # FSRI-B24 (A3), preview until G5
            self.page("data_tools", "laboratory/water-staircase", self.water_staircase)
            self.emit("assets/lab-water-staircase.js", (ASSETS / "lab-water-staircase.js").read_bytes())
        visible_tools = {e["id"] for e, _ in self.visible("tools")}  # FSRI-B31, preview until G5
        for tid, base, fn, asset in ((self.POWER_INDEX_TOOL, "laboratory/power-index", self.power_index, "lab-power-index.js"),
                                     (self.CONFLICT_FEEDBACK_TOOL, "laboratory/conflict-feedback", self.conflict_feedback,
                                      "lab-conflict-feedback.js"),
                                     (self.BRAINSHIFT_TOOL, "laboratory/brainshift", self.brainshift, "lab-brainshift.js"),
                                     (self.TWO_STAGE_TOOL, "laboratory/two-stage", self.two_stage, "lab-two-stage.js")):
            if tid in visible_tools:
                self.page("data_tools", base, fn)
                self.emit(f"assets/{asset}", (ASSETS / asset).read_bytes())
        proof_tool, proof_decision = self.statement(wsproof.TOOL)
        if proof_tool:
            if proof_tool.get("page_content_sha256") != wsproof.content_digest():
                raise BuildBlocked(f"{wsproof.TOOL}: proof-first module inputs do not match the reviewed digest")
            water_lab_visible = self.WATER_STAIRCASE_TOOL in visible_tools
            module = read_json(wsproof.DIRECTORY / "module.json")["module_card"]

            def proof_page(ctx):
                title = ctx.t["pages"]["laboratory"]["pv_heading"]
                value = section("practical-value", title, self.practical_value(ctx, module, True))
                return wsproof.render(ctx, proof_decision, water_lab_visible, value)

            self.page("data_tools", wsproof.BASE, proof_page)
            for name in wsproof.FILES:
                self.emit(f"{wsproof.BASE}/{name}", (wsproof.DIRECTORY / name).read_bytes())
        if self.ppir:
            self.ppir.build()
        self.icd.build()
        self.acr.build()
        self.nvc.build()
        for e, d in self.visible("programmes"):
            self.page("research", f"programmes/{e['slug']}", self.programme_page(e, d))
        for e, d in self.visible("studies"):
            self.page("research", f"studies/{e['id'].lower()}", self.study_page(e, d))
        self.not_found()
        self.emit("assets/fsri.css", (ASSETS / "fsri.css").read_bytes())
        self.emit("assets/fsri.js", (ASSETS / "fsri.js").read_bytes())
        self.emit("assets/fsri-theme.js", (ASSETS / "fsri-theme.js").read_bytes())
        self.emit("favicon.svg", FAVICON)
        generated_pages = sorted(p for p in self.files if p.endswith(".html") and p != "404.html")
        if self.mode == "production":
            allowed = {f"{ppirmod.path_of(s)}{lang}.html" for _k, s, _x in self.ppir.pages for lang in ("", "_sv")}
            allowed |= {f"assets/{a}" for k, _s, _x in self.ppir.pages for a in ppirmod.PAGE_SCRIPTS.get(k, ())}
            allowed |= {"assets/lab-ppir.css"} if self.ppir.pages else set()
            stray = [p for p in self.files if (ppirmod.SLUG in p or p.startswith("assets/lab-ppir")) and p not in allowed]
            if stray:
                raise BuildBlocked(f"FSRI-B39: PPIR files without an owner approval in a production build: {sorted(stray)[:3]}")
            icd_stray = sorted(p for p in self.files if icdmod.is_icd_file(p))
            if icd_stray:
                raise BuildBlocked(f"FSRI-B45: preview-only ICD files in a production build: {icd_stray[:3]}")
            acr_stray = self.acr.stray(self.files)
            if acr_stray:
                raise BuildBlocked(f"FS-ACR-01: files without an owner approval in a production build: {acr_stray[:3]}")
            nvc_stray = self.nvc.stray(self.files)
            if nvc_stray:
                raise BuildBlocked(f"FS-NVC-01: files without an owner approval in a production build: {nvc_stray[:3]}")
        self.legacy()
        if self.mode == "production":
            self.check_ppir_links()
        base = self.site["base_url"]
        urls = "".join(f"<url><loc>{esc(base if p == 'index.html' else base + p)}</loc></url>\n"
                       for p in sorted(kept) + generated_pages)
        self.emit("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n'
                  f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n')
        self.emit("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {base}sitemap.xml\n")
        manifest = self.manifest(generated_pages)
        self.emit("build-manifest.json", json.dumps(manifest, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
        self.write()
        return manifest

    def manifest(self, generated_pages):
        files = {p: {"sha256": sha256_bytes(b), "bytes": len(b)} for p, b in sorted(self.files.items())}
        digest = sha256_bytes("".join(f"{p}\t{v['sha256']}\n" for p, v in files.items()).encode())
        return {
            "schema": "fsri-build-manifest/1", "engine_version": ENGINE_VERSION, "mode": self.mode,
            "deployable": self.mode == "production", "registry_digest": self.registry_digest,
            "legacy_ref": self.git_ref, "artifact_digest": digest,
            "artifact_digest_rule": "sha256 over 'path<TAB>sha256<LF>' for every file except build-manifest.json, sorted by path",
            "generated_pages": generated_pages, "files": files,
            "decisions": {k: {"publish": v.publish, "preview_only": v.preview_only, "state": v.state, "reason": v.reason}
                          for k, v in sorted(self.decisions.items())},
            "withheld": sorted(self.blocked, key=lambda x: x["id"]),
        }

    def write(self):
        out = self.out
        if out.exists():
            if not (out / "build-manifest.json").exists() and any(out.iterdir()):
                raise BuildBlocked(f"{out} exists and is not a previous build; refusing to overwrite")
            shutil.rmtree(out)
        for rel, data in sorted(self.files.items()):
            target = out / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)


def build(mode="preview", out=None, git_ref="HEAD"):
    with run_lock("build"):
        return Builder(mode, out, git_ref).build()


def verify_artifact(site_dir):
    """Recompute every file hash and the artifact digest of a built site. Returns a list of problems."""
    site_dir = Path(site_dir)
    man = read_json(site_dir / "build-manifest.json")
    problems = []
    on_disk = sorted(p.relative_to(site_dir).as_posix() for p in site_dir.rglob("*") if p.is_file())
    on_disk = [p for p in on_disk if p != "build-manifest.json"]
    listed = sorted(man["files"])
    for p in sorted(set(on_disk) - set(listed)):
        problems.append(f"unlisted file {p}")
    for p in sorted(set(listed) - set(on_disk)):
        problems.append(f"missing file {p}")
    for p in sorted(set(listed) & set(on_disk)):
        if sha256_bytes((site_dir / p).read_bytes()) != man["files"][p]["sha256"]:
            problems.append(f"changed file {p}")
    digest = sha256_bytes("".join(f"{p}\t{v['sha256']}\n" for p, v in sorted(man["files"].items())).encode())
    if digest != man["artifact_digest"]:
        problems.append("artifact digest mismatch")
    return problems
