"""AI Cyber Resilience & Early Warning Lab (working ID FS-ACR-01): a synthetic deepening under CapacityShift.

It is not a lab module of its own and has no FSRI identifier. Preview builds show it. A production build shows it only
when its registry entry (TOOL) passes the publication policy, i.e. the owner has approved the entry, and the entry's
page_content_sha256 equals the hash of every file the pages are made of. Otherwise production renders nothing from it,
and the builder refuses a production build with stray files of the lab.

The generator reads only committed files. Every value passes through esc(). Nothing here, and nothing in the browser
code, has network access or can act on any system; the flags for empirical data, live actions and data collection stop
the build when switched on.
"""
import hashlib
import importlib.util
import json
from pathlib import Path

from .components import page_head, section
from .sanitize import esc
from .util import ROOT, ASSETS, read_json

TOOL = "FSRI-TOOL-AI-CYBER-RESILIENCE"
PARENT_MODULE = "FSRI-LAB-CAPACITYSHIFT"
SLUG = "ai-cyber-resilience"
DIR = ROOT / "lab" / SLUG
BASE = f"laboratory/{SLUG}"
FLAGS = ("ACR_PREVIEW", "ACR_EMPIRICAL_DATA", "ACR_LIVE_ACTIONS", "ACR_DATA_COLLECTION")
# page key, file suffix, is an interactive page
PAGES = (("overview", "", False), ("simulator", "-simulator", True), ("benchmark", "-early-warning-benchmark", True),
         ("safety", "-safety-response", True), ("institutions", "-institutions-and-map", False),
         ("method", "-method-and-evidence", True), ("demo", "-guided-demo", True))
SCRIPTS = ("lab-acr-model.js", "lab-acr-ui.js")
ASSET_FILES = SCRIPTS + ("lab-acr.css",)
PAGE_INPUTS = tuple(f"lab/{SLUG}/{f}" for f in (
    "VERSION", "benchmark.py", "benchmark_results.json", "evidence.json", "feature_flags.json", "governance/status.json", "model.py",
    "reference_results.json", "register.py", "text/en.json", "text/sv.json")) + tuple(f"website/assets/{a}" for a in ASSET_FILES) + (
    "tools/fsri_engine/acr.py",)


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
            raise FlagError(f"{name} is on: this lab is synthetic and dry-run only")
    return flags


def content_sha256(root=ROOT):
    """SHA-256 over path and SHA-256 of every page input, in a fixed order. Line endings are normalised."""
    h = hashlib.sha256()
    for rel in PAGE_INPUTS:
        data = (Path(root) / rel).read_bytes().replace(b"\r\n", b"\n")
        h.update(f"{rel}\n{hashlib.sha256(data).hexdigest()}\n".encode())
    return h.hexdigest()


def is_acr_file(rel):
    return rel.startswith(BASE) or rel.startswith("assets/lab-acr")


def _register():
    spec = importlib.util.spec_from_file_location("acr_register", DIR / "register.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    records = mod.load()["records"]
    bad = mod.problems(records)
    if bad:
        raise RuntimeError(f"evidence.json: {bad[:3]}")
    return records


def _ul(items):
    return '<ul class="stack acr-list">' + "".join(f"<li>{esc(x)}</li>" for x in items) + "</ul>"


def _table(head, rows, caption=None):
    """Cells are plain text, or (html,) when the caller has already escaped the parts."""
    def cell(c):
        return c[0] if isinstance(c, tuple) else esc(c)
    th = "".join(f'<th scope="col">{esc(h)}</th>' for h in head)
    body = "".join(f'<tr><th scope="row">{cell(r[0])}</th>' + "".join(f"<td>{cell(c)}</td>" for c in r[1:]) + "</tr>" for r in rows)
    cap = f"<caption>{esc(caption)}</caption>" if caption else ""
    return f'<div class="table-wrap"><table>{cap}<thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>'


def _trim(x, digits=4):
    """Rounded copy for the page: the full precision stays in the committed results file."""
    if isinstance(x, float):
        return round(x, digits)
    if isinstance(x, dict):
        return {k: _trim(v, digits) for k, v in x.items() if k != "coefficients"}
    if isinstance(x, list):
        return [_trim(v, digits) for v in x]
    return x


class Lab:
    def __init__(self, builder):
        self.b = builder
        self.flags = load_flags()
        self.pages, self.reason = (), "ACR_PREVIEW is off"
        if self.flags["ACR_PREVIEW"]:
            self.pages, self.reason = self._enabled()
        if not self.pages:
            return
        self.text = {lang: read_json(DIR / "text" / f"{lang}.json") for lang in ("en", "sv")}
        self.status = read_json(DIR / "governance" / "status.json")
        self.ref = read_json(DIR / "reference_results.json")
        self.bench = read_json(DIR / "benchmark_results.json")
        self.records = _register()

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
        return ctx.page_url(BASE + dict((k, s) for k, s, _x in PAGES)[key])

    def preset_link(self, ctx, name):
        """The simulator reads ?preset=...; without JavaScript the link still opens the page."""
        return f'<a href="{ctx.href(self.url(ctx, "simulator"))}?preset={esc(name)}">{esc(self.T(ctx)["presets"][name])}</a>'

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
        about = (f'<p class="acr-banner"><strong>{esc(t["banner"])}</strong> {esc(t["label"])}</p>'
                 f'<nav class="acr-subnav" aria-label="{esc(t["subnav_label"])}"><ul>{nav}</ul></nav>')
        if key == "overview":
            st = t["status"]
            now = {**self.status, "publication": "PRODUCTION" if self.b.mode == "production" else "PREVIEW"}
            about = f'<p>{esc(t["ingress"])}</p>' + about + _table(
                (st["axis"], st["value"]), [(st["axes"][a], st["values"][now[a]]) for a in ("software", "scientific", "evidence", "publication")],
                caption=st["caption"]) + f'<p class="acr-note">{esc(st["note"])}</p>'
        parts = [page_head(ctx, p["title"], p["lead"], crumbs), f'<link rel="stylesheet" href="{esc(ctx.root)}assets/lab-acr.css">',
                 section("about-module", t["about_heading"], about),
                 section("practical-value", lab_t["pv_heading"], f'<p class="acr-note">{esc(t["pv_note"])}</p>{_ul(t["practical_value"])}'
                         f'<p class="acr-note">{esc(lab_t["pv_motto"])}</p>')]
        parts += sections
        if dict((k, x) for k, _s, x in PAGES)[key]:
            parts += [f'<script src="{esc(ctx.root)}assets/{js}" defer></script>' for js in SCRIPTS]
        return p["title"], p["description"], "".join(parts)

    def tool_box(self, ctx, key, data=None):
        """Empty container that the browser code fills; texts and data travel in data attributes (no inline script)."""
        t = self.T(ctx)
        attrs = {"text": t[key]["js"], "controls": t["controls"], **(data or {})}
        more = "".join(f' data-{k}="{esc(json.dumps(v, ensure_ascii=False, separators=(",", ":")))}"' for k, v in attrs.items())
        return (f'<div id="acr-{key}" class="stack acr-tool" hidden data-lang="{ctx.lang}"{more}></div>'
                f'<p class="meta ws-nojs">{esc(t["nojs"])}</p>')

    # ---------- pages ----------
    def overview(self, ctx):
        t = self.T(ctx)
        o, c = t["overview"], self.ref["checks"]
        rows = []
        for name in t["presets"]:
            r = self.ref["presets"][name][-1]
            rows.append(((self.preset_link(ctx, name),), self.num(ctx, r["M"]), self.num(ctx, r["margin"]), self.num(ctx, r["Q"]),
                         f'{self.num(ctx, r["Q_lo"], 0)}–{self.num(ctx, r["Q_hi"], 0)}', self.num(ctx, r["clear_time"])))
        values = {"share": self.pct(ctx, c["overdispersion_cv_0_3"]["share_with_queue"]),
                  "shared": self.pct(ctx, c["shared_outage"]["shared_joint"]), "indep": self.pct(ctx, c["shared_outage"]["independent_joint"])}
        parts = "".join(f'<li><a href="{ctx.href(self.url(ctx, k))}">{esc(t["pages"][k]["title"])}</a>: {esc(t["pages"][k]["description"])}</li>'
                        for k, _s, _x in PAGES if k != "overview")
        return self.frame(ctx, "overview", [
            section("scenarios", o["scenarios_heading"], _table(o["scenario_cols"], rows) + f'<p class="acr-note">{esc(o["scenario_note"])}</p>',
                    lead=o["scenarios_lead"]),
            section("findings", o["findings_heading"], _ul(x.format(**values) for x in o["findings"])),
            section("four-quantities", o["data_heading"], _table(o["data_cols"], o["data_rows"]), lead=o["data_lead"]),
            section("limits", o["limits_heading"], _ul(o["limits"])),
            section("parts", o["parts_heading"], f'<ul class="stack acr-list">{parts}</ul>')])

    def simulator(self, ctx):
        t = self.T(ctx)
        s = t["simulator"]
        rows = []
        for e in self.ref["examples"]:
            r = self.ref["presets"][e["preset"]][0]
            rows.append(((self.preset_link(ctx, e["preset"]),), self.num(ctx, r["L"]), self.num(ctx, r["H"]), self.pct(ctx, r["q"], 0),
                         self.num(ctx, e["M"]), self.num(ctx, e["Q_next"])))
        return self.frame(ctx, "simulator", [
            section("tool", s["tool_heading"], self.tool_box(ctx, "simulator", {"presets": t["presets"], "notes": t["preset_notes"]})),
            section("examples", s["ref_heading"], _table(s["ref_cols"], rows), lead=s["ref_lead"]),
            section("reading", s["read_heading"], _ul(s["read"]))])

    def benchmark(self, ctx):
        t = self.T(ctx)
        m, js = t["benchmark"], t["benchmark"]["js"]
        rows = []
        for h in ("h1", "h4"):
            for k in ("test_known", "test_new"):
                g, seeds = self.bench["main"][h][k]["brier_gain"], self.bench["replications"][h][k]
                rows.append((f'{js[h]}. {js[k]}', self.num(ctx, g["gain"], 4),
                             t["interval"].format(a=self.num(ctx, g["low"], 4), b=self.num(ctx, g["high"], 4)),
                             self.num(ctx, sum(seeds) / len(seeds), 4), js["of"].format(a=sum(1 for x in seeds if x > 0), b=len(seeds))))
        data = {"results": _trim({k: self.bench[k] for k in ("main", "null", "model_version")}), "seed": self.bench["setup"]["seed"]}
        data["results"]["null"].pop("example", None)
        return self.frame(ctx, "benchmark", [
            section("answer", m["answer_heading"], f'<p>{esc(m["answer"])}</p><p>{esc(m["answer2"])}</p>' + _table(m["gain_cols"], rows)
                    + f'<p class="acr-note">{esc(m["gain_note"])}</p>'),
            section("tool", m["tool_heading"], self.tool_box(ctx, "benchmark", data)),
            section("how", m["how_heading"], _ul(m["how"]))])

    def safety(self, ctx):
        s, p = self.T(ctx)["safety"], self.ref["policy"]
        limits = {k: self.num(ctx, v, 2) for k, v in p.items() if isinstance(v, (int, float))}
        rules = [(a, b.format(**limits)) for a, b in s["rules"]]
        steps = "".join(f"<li>{esc(x)}</li>" for x in s["path"])
        return self.frame(ctx, "safety", [
            section("cannot", s["limits_heading"], f'<p>{esc(s["limits"])}</p>'),
            section("tool", s["tool_heading"], self.tool_box(ctx, "safety", {"codes": s["codes"]})),
            section("rules", s["rules_heading"], _table(s["rules_cols"], rules)),
            section("before-real-use", s["path_heading"], f'<ol class="acr-list">{steps}</ol>', lead=s["path_lead"])])

    def institutions(self, ctx):
        t = self.T(ctx)
        i, m = t["institutions"], t["method"]
        method_url = ctx.href(self.url(ctx, "method"))
        rows = []
        for r in sorted((r for r in self.records if r["timeline"]), key=lambda r: r["date"]):
            rows.append((r["date"], r["timeline"]["who"], r["timeline"][ctx.lang], m["checks"][r["check"]],
                         (f'<a href="{method_url}#{r["id"].lower()}">{esc(r["id"])}</a>',)))
        return self.frame(ctx, "institutions", [
            section("capacityshift", i["capacity_heading"], _table(i["capacity_cols"], i["capacity_rows"]), lead=i["capacity_lead"]),
            section("demshift", i["dem_heading"], _table(i["dem_cols"], i["dem_rows"]), lead=i["dem_lead"]),
            section("moving-map", i["map_heading"], _table(i["map_cols"], rows) + f'<p class="acr-note">{esc(i["map_note"])}</p>', lead=i["map_lead"])])

    def register_table(self, ctx, group):
        m, rows = self.T(ctx)["method"], []
        for r in self.records:
            if r["group"] != group:
                continue
            fixes = "".join(f'<br><strong>{esc(m["corrections"])} {esc(c["date"])}:</strong> {esc(c[ctx.lang])}' for c in r["corrections"])
            source = esc(r["source"]) + (f'<br><span class="acr-url">{esc(r["url"])}</span>' if r["url"] else "")
            rows.append(((f'<span id="{esc(r["id"].lower())}">{esc(r["id"])}</span><br><span class="acr-note">{esc(r["date"])}</span>',),
                         (f'{esc(r["claim"][ctx.lang])}<br><span class="acr-note">{esc(r["definition"][ctx.lang])}. {esc(r["strength"][ctx.lang])}. '
                          f'{esc(r["limits"][ctx.lang])}</span>{fixes}',), (source,), m["statuses"][r["status"]],
                         (f'{esc(m["checks"][r["check"]])}<br><span class="acr-note">{esc(m["retrieved"])} {esc(r["retrieved"])}, {esc(m["hash"])} '
                          f'<code>{esc(r["version_hash"][:10])}</code></span>',)))
        return _table(m["reg_cols"], rows, caption=m["reg_groups"][group])

    def method(self, ctx):
        m = self.T(ctx)["method"]
        draft = self.status["preregistration"]["draft_sha256"]
        code = f'<p class="acr-note">{esc(m["fingerprint"])}: <code class="acr-url">{esc(draft)}</code></p>' if draft else ""
        wanted = ("rng_first_five", "examples", "presets", "noisy_path", "monte_carlo", "wilson", "policy", "fixtures", "fixture_kill_switch")
        cmds = "".join(f"<li><code>python -I lab/{SLUG}/{f} --check</code></li>" for f in ("model.py", "benchmark.py", "register.py"))
        return self.frame(ctx, "method", [
            section("model", m["model_heading"], _ul(m["model"])),
            section("hypotheses", m["hyp_heading"], _table(m["hyp_cols"], m["hyp_rows"]) + f'<p class="acr-note">{esc(m["hyp_note"])}</p>', lead=m["hyp_lead"]),
            section("preregistration", m["prereg_heading"], f'<p>{esc(m["prereg"])}</p>{code}<h3>{esc(m["prereg_block_heading"])}</h3>{_ul(m["prereg_blockers"])}'),
            section("tool", m["check_heading"], f'<p>{esc(m["check_text"])}</p>' + self.tool_box(ctx, "method", {"reference": {k: self.ref[k] for k in wanted}})),
            section("evidence", m["reg_heading"], '<div class="stack acr-register">' + "".join(self.register_table(ctx, g) for g in ("news", "research", "computed"))
                    + "</div>", lead=m["reg_lead"]),
            section("model-card", m["card_heading"], _table(m["card_cols"], m["card_rows"])),
            section("limits", m["limits_heading"], _ul(m["limits"])),
            section("reproduce", m["repro_heading"], f'<p>{esc(m["repro"])}</p><ul class="stack acr-list">{cmds}</ul>')])

    def demo(self, ctx):
        d = self.T(ctx)["demo"]
        path = self.ref["presets"]["correlated_outage"]
        values = {"peak": self.num(ctx, max(r["Q"] for r in path), 0), "left": self.num(ctx, path[-1]["Q"], 0)}
        steps = []
        for i, s in enumerate(d["steps"]):
            items = "".join(f'<li><span class="acr-kind acr-kind-{esc(k)}">{esc(d["kinds"][k])}</span> {esc(x.format(**values))}</li>' for k, x in s["items"])
            steps.append(f'<li class="acr-step" data-preset="{esc(s["preset"])}"><h3>{i + 1}. {esc(s["title"])}</h3><ul class="stack acr-list">{items}</ul>'
                         f'<p><a href="{ctx.href(self.url(ctx, "simulator"))}?preset={esc(s["preset"])}">{esc(d["open"])}</a></p></li>')
        kinds = [((f'<span class="acr-kind acr-kind-{k}">{esc(d["kinds"][k])}</span>',), d["kind_notes"][k]) for k in d["kinds"]]
        return self.frame(ctx, "demo", [
            section("legend", d["legend_heading"], _table(d["legend_cols"], kinds)),
            section("tool", d["steps_heading"], self.tool_box(ctx, "demo") + f'<ol class="acr-steps" id="acr-demo-steps">{"".join(steps)}</ol>')])

    def card(self, ctx):
        """Card inside the CapacityShift card. Empty when the build may not show the lab."""
        if not self.pages:
            return ""
        t = self.T(ctx)
        return (f'<div class="card" id="acr-card"><h4>{esc(t["module_name"])}</h4><p class="meta">{esc(t["card"]["meta"])}</p>'
                f'<div class="practical-value"><h4>{esc(ctx.t["pages"]["laboratory"]["pv_heading"])}</h4><p class="meta">{esc(t["pv_note"])}</p>'
                f'{_ul(t["practical_value"])}</div><p>{esc(t["ingress"])}</p><p><strong>{esc(t["banner"])}</strong></p>'
                f'<p><a href="{ctx.href(self.url(ctx, "overview"))}">{esc(t["card"]["enter"])}</a></p></div>')

    def build(self):
        for key, suffix, _x in self.pages:
            self.b.page("data_tools", BASE + suffix, getattr(self, key))
        if self.pages:
            for a in ASSET_FILES:
                self.b.emit(f"assets/{a}", (ASSETS / a).read_bytes())

    def stray(self, files):
        """Files of the lab in a build that may not show it."""
        return [] if self.pages else sorted(p for p in files if is_acr_file(p))
