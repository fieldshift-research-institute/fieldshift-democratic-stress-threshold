"""Normative Congruence & Protection Capacity Lab (working ID FS-NVC-01): a synthetic deepening under CapacityShift.

It is not a lab module of its own and has no FSRI identifier. Preview builds show it. A production build shows it only
when its registry entry (TOOL) passes the publication policy, i.e. the owner has approved the entry, and the entry's
page_content_sha256 equals the hash of every file the pages are made of. Otherwise production renders nothing from it,
and the builder refuses a production build with stray files of the lab.

The generator reads only committed files. Every value passes through esc(). The flags for empirical data, live signals and
data collection stop the build when switched on, and so does a research status without its evidence (model.check_status).
"""
import hashlib
import importlib.util
import json
from pathlib import Path

from .components import page_head, section
from .sanitize import esc
from .util import ROOT, ASSETS, read_json

TOOL = "FSRI-TOOL-NORMATIVE-CONGRUENCE"
PARENT_MODULE = "FSRI-LAB-CAPACITYSHIFT"
SLUG = "normative-congruence-protection-capacity"
DIR = ROOT / "lab" / SLUG
BASE = f"laboratory/{SLUG}"
FLAGS = ("NVC_PREVIEW", "NVC_EMPIRICAL_DATA", "NVC_LIVE_SIGNAL", "NVC_DATA_COLLECTION")
# page key, file suffix, is an interactive page
PAGES = (("overview", "", False), ("moving_map", "-moving-map", True), ("capacity", "-capacity", True), ("commitment_action", "-commitment-action", True),
         ("boundary_cases", "-boundary-cases", True), ("case_observatory", "-case-observatory", True), ("methods", "-methods", True),
         ("simulation_bench", "-simulation-bench", True))
SUFFIX = {k: s for k, s, _x in PAGES}
SCRIPTS = ("lab-nvc-model.js", "lab-nvc-ui.js")
ASSET_FILES = SCRIPTS + ("lab-nvc.css",)
PAGE_INPUTS = tuple(f"lab/{SLUG}/{f}" for f in (
    "VERSION", "bench.py", "bench_results.json", "evidence.json", "feature_flags.json", "governance/status.json", "model.py",
    "reference_results.json", "register.py", "text/en.json", "text/sv.json")) + tuple(f"website/assets/{a}" for a in ASSET_FILES) + (
    "tools/fsri_engine/nvc.py",)


class FlagError(RuntimeError):
    pass


def load_flags(path=None):
    flags = read_json(Path(path) if path else DIR / "feature_flags.json").get("flags")
    if not isinstance(flags, dict) or set(flags) != set(FLAGS):
        raise FlagError(f"feature_flags.json must define exactly {FLAGS}")
    if any(not isinstance(v, bool) for v in flags.values()):
        raise FlagError("feature flags must be true or false")
    for name in FLAGS[1:]:
        if flags[name]:
            raise FlagError(f"{name} is on: this lab is synthetic only")
    return flags


def content_sha256(root=ROOT):
    """SHA-256 over path and SHA-256 of every page input, in a fixed order. Line endings are normalised."""
    h = hashlib.sha256()
    for rel in PAGE_INPUTS:
        data = (Path(root) / rel).read_bytes().replace(b"\r\n", b"\n")
        h.update(f"{rel}\n{hashlib.sha256(data).hexdigest()}\n".encode())
    return h.hexdigest()


def is_nvc_file(rel):
    return rel.startswith(BASE) or rel.startswith("assets/lab-nvc")


def _module(name):
    spec = importlib.util.spec_from_file_location(f"nvc_{name}", DIR / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _ul(items):
    return '<ul class="stack nvc-list">' + "".join(f"<li>{esc(x)}</li>" for x in items) + "</ul>"


def _table(head, rows, caption=None):
    """Cells are plain text, or (html,) when the caller has already escaped the parts."""
    def cell(c):
        return c[0] if isinstance(c, tuple) else esc(c)
    th = "".join(f'<th scope="col">{esc(h)}</th>' for h in head)
    body = "".join(f'<tr><th scope="row">{cell(r[0])}</th>' + "".join(f"<td>{cell(c)}</td>" for c in r[1:]) + "</tr>" for r in rows)
    cap = f"<caption>{esc(caption)}</caption>" if caption else ""
    return f'<div class="table-wrap"><table>{cap}<thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>'


def _note(text):
    return f'<p class="nvc-note">{esc(text)}</p>'


class Lab:
    def __init__(self, builder):
        self.b = builder
        self.flags = load_flags()
        self.pages, self.reason = (), "NVC_PREVIEW is off"
        if self.flags["NVC_PREVIEW"]:
            self.pages, self.reason = self._enabled()
        if not self.pages:
            return
        self.text = {lang: read_json(DIR / "text" / f"{lang}.json") for lang in ("en", "sv")}
        self.status = read_json(DIR / "governance" / "status.json")
        self.ref = read_json(DIR / "reference_results.json")
        self.bench = read_json(DIR / "bench_results.json")
        bad = _module("model").check_status(self.status)
        if bad.get("decision") != "ALLOW":
            raise RuntimeError(f"governance/status.json: {bad.get('errors')}")
        reg = _module("register")
        self.evidence = reg.load()
        bad = reg.problems(self.evidence)
        if bad:
            raise RuntimeError(f"evidence.json: {bad[:3]}")

    def _enabled(self):
        if self.b.mode != "production":
            return PAGES, ""
        entry = self.b.reg.get(TOOL)
        if entry is None:
            return (), f"no registry entry {TOOL}"
        d = self.b.decide(entry)
        if not d.publish:
            return (), f"{TOOL}: {d.reason}"
        if entry.get("page_content_sha256") != content_sha256():
            return (), f"{TOOL}: the page inputs changed after the approval (page_content_sha256)"
        return PAGES, ""

    # ---------- shared pieces ----------
    def T(self, ctx):
        return self.text[ctx.lang]

    def url(self, ctx, key):
        return ctx.page_url(BASE + SUFFIX[key])

    def link(self, ctx, key, text=None):
        return f'<a href="{ctx.href(self.url(ctx, key))}">{esc(text or self.T(ctx)["pages"][key]["title"])}</a>'

    def preset_link(self, ctx, key, name, text):
        """The tool reads ?preset=...; without JavaScript the link still opens the page."""
        return (f'<a href="{ctx.href(self.url(ctx, key))}?preset={esc(name)}">{esc(text)}</a>',)

    def num(self, ctx, x, digits=1):
        if x is None:
            return self.T(ctx)["na"]
        s = f"{x:.{digits}f}"
        if "." in s:
            s = s.rstrip("0").rstrip(".")
        s = "0" if s == "-0" else s
        return (s.replace(".", ",") if ctx.lang == "sv" else s).replace("-", "−")

    def pct(self, ctx, x, digits=1):
        return self.num(ctx, 100 * x, digits) + " %"

    def frame(self, ctx, key, sections):
        t = self.T(ctx)
        p, lab_t = t["pages"][key], ctx.t["pages"]["laboratory"]
        crumbs = [(ctx.t["nav"]["home"], ctx.page_url("index")), (ctx.t["nav"]["data_tools"], ctx.page_url("data-tools")),
                  (lab_t["title"], ctx.page_url("laboratory/index"))]
        if key != "overview":
            crumbs.append((t["module_name"], self.url(ctx, "overview")))
        nav = "".join(f'<li><a href="{ctx.href(self.url(ctx, k))}"{" aria-current=" + chr(34) + "page" + chr(34) if k == key else ""}>'
                      f'{esc(t["pages"][k]["nav"])}</a></li>' for k, _s, _x in self.pages)
        tags = "".join(f"<li>{esc(x)}</li>" for x in t["tags"]) + f'<li class="nvc-prereg">{esc(t["prereg_tag"])}</li>'
        about = (f'<p class="nvc-banner"><strong>{esc(t["banner"])}</strong> {esc(t["label"])}</p>'
                 f'<ul class="nvc-tags" aria-label="{esc(t["tags_label"])}">{tags}</ul>'
                 f'<nav class="nvc-subnav" aria-label="{esc(t["subnav_label"])}"><ul>{nav}</ul></nav>')
        if key == "overview":
            st = t["overview"]["status"]
            now = {**self.status, "preregistration": self.status["preregistration"]["state"], "publication": "PRODUCTION" if self.b.mode == "production" else "PREVIEW"}
            about = f'<p>{esc(t["ingress"])}</p>' + about + _table(st["cols"], [(n, st["values"][now[a]]) for a, n in st["axes"].items()], caption=st["caption"]) + _note(st["note"])
        parts = [page_head(ctx, p["title"], p["lead"], crumbs), f'<link rel="stylesheet" href="{esc(ctx.root)}assets/lab-nvc.css">',
                 section("about-module", t["about_heading"], about),
                 section("practical-value", lab_t["pv_heading"], _note(t["pv_note"]) + _ul(t["practical_value"]) + _note(lab_t["pv_motto"]))]
        parts += sections
        if dict((k, x) for k, _s, x in PAGES)[key]:
            parts += [f'<script src="{esc(ctx.root)}assets/{js}" defer></script>' for js in SCRIPTS]
        return p["title"], p["description"], "".join(parts)

    def tool_box(self, ctx, key, data=None):
        """Empty container that the browser code fills; texts and data travel in data attributes (no inline script)."""
        t = self.T(ctx)
        attrs = {"text": t[key]["js"], "controls": t["controls"], **(data or {})}
        more = "".join(f' data-{k}="{esc(json.dumps(v, ensure_ascii=False, separators=(",", ":")))}"' for k, v in attrs.items())
        return (f'<div id="nvc-{key}" class="stack nvc-tool" hidden data-lang="{ctx.lang}"{more}></div>'
                f'<p class="meta ws-nojs">{esc(t["nojs"])}</p>')

    # ---------- pages ----------
    def overview(self, ctx):
        t = self.T(ctx)
        o = t["overview"]
        layers = [(r[0], r[1], r[2], (self.link(ctx, r[3]),)) for r in o["layers_rows"]]
        rel = "".join(f'<li><span class="nvc-node">{esc(a)}</span><span class="nvc-arrow"><strong>{esc(h)}</strong> {esc(o["map_arrow"])} →</span>'
                      f'<span class="nvc-node">{esc(b)}</span></li>' for h, a, b in o["map_rows"])
        parts = "".join(f'<li>{self.link(ctx, k)}: {esc(t["pages"][k]["description"])}</li>' for k, _s, _x in PAGES if k != "overview")
        return self.frame(ctx, "overview", [
            section("question", o["question_heading"], f'<p>{esc(o["question"])}</p>'),
            section("layers", o["layers_heading"], _table(o["layers_cols"], layers) + _note(o["layers_note"])),
            section("relations", o["map_heading"], f'<ol class="nvc-relations">{rel}</ol>', lead=o["map_lead"]),
            section("kinds", o["kinds_heading"], _table(o["kinds_cols"], o["kinds_rows"])),
            section("limits", o["limits_heading"], _ul(o["limits"])),
            section("parts", o["parts_heading"], f'<ul class="stack nvc-list">{parts}</ul>')])

    def moving_map(self, ctx):
        t = self.T(ctx)
        m, names = t["moving_map"], t["preset_names"]["movement"]
        rows = [(self.preset_link(ctx, "moving_map", k, names[k]), *(t["controls"]["na"] if x is None else self.num(ctx, x) for x in [*r["delta"], r["relative_change"]]))
                for k, r in self.ref["movement"].items()]
        return self.frame(ctx, "moving_map", [
            section("tool", m["tool_heading"], self.tool_box(ctx, "moving_map", {"names": names}) + '<div class="ws-nojs">' + _table(m["js"]["cmp_cols"], rows, caption=m["js"]["compare"]) + "</div>"),
            section("definitions", m["ref_heading"], _table(m["ref_cols"], m["ref_rows"])),
            section("reading", m["read_heading"], _ul(m["read"]))])

    def capacity(self, ctx):
        t = self.T(ctx)
        c, names = t["capacity"], t["preset_names"]["capacity"]

        def share(r, k):
            if r["status"] == "BOUNDS":
                return " – ".join(self.pct(ctx, x) for x in r[k + "_bounds"])
            return self.pct(ctx, r[k]) if r["status"] == "POINT" else t["na"]
        rows = []
        for k, r in self.ref["capacity"].items():
            d = r["change"]
            pp = c["ref_nocmp"] if d["status"] == "NOT_COMPARABLE" else self.num(ctx, d["pp"][0]) if d["status"] == "POINT" else t["interval"].format(a=self.num(ctx, d["pp"][0]), b=self.num(ctx, d["pp"][1]))
            rows.append((self.preset_link(ctx, "capacity", k, names[k]), share(r["t0"], "C"), share(r["t1"], "C"), share(r["t1"], "G"), pp))
        return self.frame(ctx, "capacity", [
            section("tool", c["tool_heading"], self.tool_box(ctx, "capacity", {"names": names})),
            section("examples", c["ref_heading"], _table(c["ref_cols"], rows)),
            section("reading", c["read_heading"], _ul(c["read"]))])

    def commitment_action(self, ctx):
        x = self.T(ctx)["commitment_action"]
        rows = [(x["stages"][s], d or x["certainty"]["unknown"], x["certainty"][q]) for s, d, q in self.ref["presets"]["timeline"]]
        order = x["order"][json.dumps(self.ref["order_known"][0])]
        return self.frame(ctx, "commitment_action", [
            section("tool", x["tool_heading"], self.tool_box(ctx, "commitment_action")),
            section("rules", x["rules_heading"], _ul(x["rules"])),
            section("timeline", x["time_heading"], _table(x["time_cols"], rows) + _note(order), lead=x["time_lead"])])

    def boundary_cases(self, ctx):
        t = self.T(ctx)
        g, names = t["boundary_cases"], t["preset_names"]["boundary"]
        rows = [(self.preset_link(ctx, "boundary_cases", k, names[k]), g["js"]["policies"][self.ref["presets"]["boundary"][k]["policy"]], g["js"]["classes"][r["class"]])
                for k, r in self.ref["boundary"].items()]
        return self.frame(ctx, "boundary_cases", [
            section("tool", g["tool_heading"], self.tool_box(ctx, "boundary_cases", {"names": names})),
            section("examples", g["ref_heading"], _table(g["ref_cols"], rows)),
            section("rules", g["rules_heading"], _ul(g["rules"]))])

    def source_card(self, ctx, s):
        c = self.T(ctx)["case_observatory"]
        k = c["card"]
        meta = " · ".join(str(x) for x in (s["authors"], s["year"], s["venue"]) if x)
        facts = [(k["claim"], s["claim"][ctx.lang]), (k["interpretation"], s["interpretation"][ctx.lang]), (k["limits"], s["limits"][ctx.lang]),
                 (k["read"], c["read"][s["read_level"]]), (k["strength"], c["strength"][s["strength"]])]
        dl = "".join(f"<dt>{esc(a)}</dt><dd>{esc(b)}</dd>" for a, b in facts)
        checked = f'{k["checked"]} {s["retrieved"]}' if s["retrieved"] else c["read"]["none"]
        own = "" if s["independent_of_case"] else _note(k["not_independent"])
        return (f'<article class="card nvc-source" id="{esc(s["id"].lower())}" data-id="{esc(s["id"])}"><p class="meta">{esc(s["id"])} · {esc(c["groups"][s["group"]])}</p>'
                f'<h3>{esc(s["title"])}</h3><p class="nvc-note">{esc(meta)}</p>{own}<dl>{dl}</dl>'
                f'<p><a href="{esc(s["url"])}" rel="noopener noreferrer">{esc(k["open"])}<span class="visually-hidden">: {esc(s["title"])}</span></a></p>'
                f'<p class="nvc-note">{esc(checked)} · {esc(k["hash"])} <code>{esc(s["version_hash"][:10])}</code></p></article>')

    def case_observatory(self, ctx):
        c, ev = self.T(ctx)["case_observatory"], self.evidence
        ref = lambda sid: (f'<a href="#{esc(sid.lower())}">{esc(sid)}</a>',)
        claims = [(x["text"][ctx.lang], c["types"][x["claim_type"]], x["conclusion"][ctx.lang], c["match"][x["match_status"]], c["evidence"][x["evidence_status"]], ref(x["source_id"]))
                  for x in ev["claims"]]
        events = [(e["date"] or c["undated"], c["stages"][e["stage"]], e["text"][ctx.lang], ref(e["source_id"])) for e in ev["events"]]
        empty = "".join(f'<div class="nvc-empty"><h3>{esc(a)}</h3><p>{esc(b)}</p></div>' for a, b in c["empty"])
        slim = [{k: s[k] for k in ("id", "group", "type", "authors", "year", "title", "venue", "doi", "url", "read_level", "status", "strength", "version_hash")} for s in ev["sources"]]
        return self.frame(ctx, "case_observatory", [
            section("case", c["case_heading"], "".join(f"<p>{esc(x)}</p>" for x in c["case"])),
            section("claims", c["claims_heading"], _table(c["claims_cols"], claims)),
            section("timeline", c["time_heading"], _table(c["time_cols"], events), lead=c["time_lead"]),
            section("empirical", c["empty_heading"], f'<div class="nvc-cards">{empty}</div>', lead=c["empty_lead"]),
            section("sources", c["reg_heading"], self.tool_box(ctx, "case_observatory", {"groups": c["groups"], "read": c["read"], "sources": slim})
                    + f'<div class="nvc-cards">{"".join(self.source_card(ctx, s) for s in ev["sources"])}</div>', lead=c["reg_lead"])])

    def methods(self, ctx):
        h = self.T(ctx)["methods"]
        f = h["hyp_fields"]
        cards = "".join(f'<article class="card"><h3>{esc(x["id"])}. {esc(x["title"])}</h3><dl>' + "".join(f"<dt>{esc(f[k])}</dt><dd>{esc(x[k])}</dd>" for k in f) + "</dl></article>" for x in h["hyp"])
        draft = self.status["preregistration"]["draft_sha256"]
        code = f'<p class="nvc-note">{esc(h["fingerprint"])}: <code class="nvc-url">{esc(draft)}</code></p>' if draft else ""
        cmds = "".join(f"<li><code>python -I lab/{SLUG}/{x}</code></li>" for x in ("model.py --check", "bench.py --check", "bench.py --run h1_null --reps 1000", "bench.py --data h1_small", "register.py --check"))
        reference = {k: v for k, v in self.ref.items() if k in h["js"]["parts"]}
        return self.frame(ctx, "methods", [
            section("hypotheses", h["hyp_heading"], f'<div class="nvc-cards">{cards}</div>', lead=h["hyp_lead"]),
            section("preregistration", h["prereg_heading"], f'<p>{esc(h["prereg"])}</p>{code}<h3>{esc(h["blockers_heading"])}</h3>{_ul(h["blockers"])}'),
            section("plan", h["plan_heading"], _ul(h["plan"])),
            section("codebook", h["code_heading"], _table(h["code_cols"], h["code_rows"])),
            section("process-tracing", h["trace_heading"], _ul(h["trace"])),
            section("interviews", h["guide_heading"], '<ol class="nvc-list">' + "".join(f"<li>{esc(x)}</li>" for x in h["guide"]) + "</ol>" + _note(h["guide_note"]), lead=h["guide_lead"]),
            section("tool", h["tool_heading"], self.tool_box(ctx, "methods", {"reference": reference})),
            section("model-card", h["model_heading"], _table(h["model_cols"], h["model_rows"])),
            section("reproduce", h["repro_heading"], f'<p>{esc(h["repro"])}</p><ul class="stack nvc-list">{cmds}</ul>')])

    def simulation_bench(self, ctx):
        t = self.T(ctx)
        n, sc = t["simulation_bench"], self.bench["scenarios"]
        full = {k: v["full"] for k, v in sc.items()}
        rej = lambda k, m="rejected": self.pct(ctx, full[k]["measures"][m]["share"])
        values = {"null": rej("h1_null"), "naive": rej("h1_null", "rejected_naive"), "few": rej("h1_few_contexts"), "more": rej("h1_more_respondents"),
                  "many": rej("h1_many_contexts"), "common": rej("h1_common_cause"), "mix": rej("h3_mix_ignored")}

        def with_interval(m):
            return f'{self.pct(ctx, m["share"])} ({t["interval"].format(a=self.pct(ctx, m["interval"][0]), b=self.pct(ctx, m["interval"][1]))})'
        tables = ""
        for fam, title in n["js"]["families"].items():
            rows = []
            for k, r in full.items():
                if k.startswith(fam):
                    m = r["measures"]
                    rows.append((self.preset_link(ctx, "simulation_bench", k, n["scenarios"][k]), self.num(ctx, sc[k]["parameters"]["beta"], 2), self.num(ctx, r["bias"], 3),
                                 with_interval(m["rejected"]), with_interval(m["covered"]), f'{self.num(ctx, m["gain"]["mean"], 5)} (± {self.num(ctx, 1.96 * m["gain"]["mcse"], 5)})'))
            tables += _table(n["table_cols"], rows, caption=title)
        stored = {k: {part: [v[part]["measures"]["estimate"]["mean"], v[part]["measures"]["estimate"]["sd"], v[part]["measures"]["rejected"]["share"], v[part]["measures"]["gain"]["mean"]]
                      for part in ("smoke", "full")} for k, v in sc.items()}
        reps = full["h1_null"]["replications"]
        return self.frame(ctx, "simulation_bench", [
            section("answer", n["answer_heading"], _ul(x.format(**values) for x in n["findings"]) + f'<p class="nvc-banner">{esc(n["answer_note"])}</p>'),
            section("tool", n["tool_heading"], self.tool_box(ctx, "simulation_bench", {"names": n["scenarios"], "stored": stored})),
            section("stored", n["table_heading"], f'<div class="stack">{tables}</div>', lead=n["table_lead"].format(n=self.num(ctx, reps, 0), s=self.bench["seed"])),
            section("how", n["how_heading"], _ul(n["how"]))])

    def card(self, ctx):
        """Card inside the CapacityShift card. Empty when the build may not show the lab."""
        if not self.pages:
            return ""
        t = self.T(ctx)
        return (f'<div class="card" id="nvc-card"><h4>{esc(t["module_name"])}</h4><p class="meta">{esc(t["card"]["meta"])}</p>'
                f'<div class="practical-value"><h4>{esc(ctx.t["pages"]["laboratory"]["pv_heading"])}</h4><p class="meta">{esc(t["pv_note"])}</p>'
                f'{_ul(t["practical_value"])}</div><p>{esc(t["ingress"])}</p><p><strong>{esc(t["banner"])}</strong> {esc(t["prereg_tag"])}</p>'
                f'<p><a href="{ctx.href(self.url(ctx, "overview"))}">{esc(t["card"]["enter"])}</a></p></div>')

    def build(self):
        for key, suffix, _x in self.pages:
            self.b.page("data_tools", BASE + suffix, getattr(self, key))
        if self.pages:
            for a in ASSET_FILES:
                self.b.emit(f"assets/{a}", (ASSETS / a).read_bytes())

    def stray(self, files):
        """Files of the lab in a build that may not show it."""
        return [] if self.pages else sorted(p for p in files if is_nvc_file(p))
