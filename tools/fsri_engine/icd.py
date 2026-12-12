"""Economic Security & Transition Capacity: a deepening under CapacityShift (FSRI-B45), preview only.

Technical key lab.economic_security_transition_capacity. It is not an FSRI identifier, not a lab module and not a
registry entry. The production build renders nothing from it, whatever the flags say (fail-closed), and the builder
stops a production build that contains any of its files. Publication needs a new owner decision (FSRI-B45 (4)).

The generator reads only committed files in lab/economic-security-transition-capacity (texts, rule sets, reference
results, the case's evidence register and status). It never writes to the shared CapacityShift register, whose
content is covered by the owner's approval of the PPIR entrance. Every value passes through esc().
"""
import hashlib
import importlib.util
import json
from pathlib import Path

from .components import page_head, section
from .sanitize import esc
from .util import ROOT, ASSETS, read_json

KEY = "lab.economic_security_transition_capacity"
PARENT_MODULE = "FSRI-LAB-CAPACITYSHIFT"
SLUG = "economic-security-transition-capacity"
DIR = ROOT / "lab" / SLUG
BASE = f"laboratory/{SLUG}"
FLAGS = ("ICD_ENTRANCE_PREVIEW", "ICD_SIMULATORS_PREVIEW", "ICD_EMPIRICAL_DATA", "ICD_DATA_COLLECTION")
# page key, file suffix, is an interactive page
PAGES = (("overview", "", False), ("case", "-case-study-2025", False), ("absorption", "-absorption-test", False),
         ("hypotheses", "-hypotheses", False), ("policy", "-rules-and-margins", True),
         ("transitions", "-transitions", True), ("channels", "-incentive-and-capacity", True),
         ("tests", "-test-panel", True), ("methodology", "-methodology", False))
SCRIPTS = ("lab-icd-model.js", "lab-icd-ui.js")
ASSET_FILES = SCRIPTS + ("lab-icd.css",)
POLICIES = ("SE-UI-2025-10", "HYPOTHETICAL-NO-STEP-DOWN")
POLICY_FILES = {"SE-UI-2025-10": "se-ui-2025-10.json", "HYPOTHETICAL-NO-STEP-DOWN": "hypothetical-no-step-down.json"}


class FlagError(RuntimeError):
    pass


def load_flags(path=None):
    """Read and check the flags. Unknown flags, non-boolean values, empirical data or data collection stop the build."""
    data = read_json(Path(path) if path else DIR / "feature_flags.json")
    flags = data.get("flags")
    if not isinstance(flags, dict) or set(flags) != set(FLAGS):
        raise FlagError(f"feature_flags.json must define exactly {FLAGS}")
    if any(not isinstance(v, bool) for v in flags.values()):
        raise FlagError("feature flags must be true or false")
    if flags["ICD_EMPIRICAL_DATA"]:
        raise FlagError("ICD_EMPIRICAL_DATA is on: no empirical data without an owner decision")
    if flags["ICD_DATA_COLLECTION"]:
        raise FlagError("ICD_DATA_COLLECTION is on: no data collection without an owner decision and an ethics review")
    if flags["ICD_SIMULATORS_PREVIEW"] and not flags["ICD_ENTRANCE_PREVIEW"]:
        raise FlagError("the simulators need the entrance (ICD_ENTRANCE_PREVIEW)")
    return flags


def enabled_pages(mode, flags):
    """Pages this build may render. Production: none (fail-closed)."""
    if mode == "production" or not flags["ICD_ENTRANCE_PREVIEW"]:
        return ()
    return tuple(p for p in PAGES if not p[2] or flags["ICD_SIMULATORS_PREVIEW"])


def path_of(suffix):
    return f"{BASE}{suffix}"


def is_icd_file(rel):
    return SLUG in rel or rel.startswith("assets/lab-icd")


def code_digest():
    """SHA-256 of the browser model, recorded with every test result (line endings normalised)."""
    return hashlib.sha256((ASSETS / "lab-icd-model.js").read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _register():
    spec = importlib.util.spec_from_file_location("icd_register", ROOT / "lab" / "capacityshift-cases" / "register.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    records = mod.load(DIR / "evidence.jsonl")
    return records, mod.validate(records)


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


def _fill(template, **values):
    out = template
    for k, v in values.items():
        out = out.replace("{" + k + "}", str(v))
    return out


class Entrance:
    def __init__(self, builder):
        self.b = builder
        self.flags = load_flags()
        self.pages = enabled_pages(builder.mode, self.flags)
        if not self.pages:
            return
        self.text = {lang: read_json(DIR / "text" / f"{lang}.json") for lang in ("en", "sv")}
        self.status = read_json(DIR / "governance" / "status.json")
        self.policies = {pid: read_json(DIR / "policy" / POLICY_FILES[pid]) for pid in POLICIES}
        self.ref = read_json(DIR / "reference_results.json")
        self.records, self.register_state = _register()

    # ---------- shared pieces ----------
    def T(self, ctx):
        return self.text[ctx.lang]

    def url(self, ctx, suffix):
        return ctx.page_url(path_of(suffix))

    def has(self, key):
        return any(k == key for k, _s, _x in self.pages)

    def num(self, ctx, x, digits=3):
        if x is None:
            return self.T(ctx)["na"]
        s = f"{x:.{digits}f}".rstrip("0").rstrip(".") if digits else f"{x:.0f}"
        s = "0" if s in ("-0", "") else s
        if ctx.lang == "sv":
            s = s.replace(".", ",")
        return s.replace("-", "−")

    def sek(self, ctx, x):
        if x is None:
            return self.T(ctx)["na"]
        s = f"{round(x):,}".replace(",", " ")
        return s.replace("-", "−")

    def subnav(self, ctx, current):
        t = self.T(ctx)
        items = []
        for key, suffix, _x in self.pages:
            cur = ' aria-current="page"' if key == current else ""
            items.append(f'<li><a href="{ctx.href(self.url(ctx, suffix))}"{cur}>{esc(t["pages"][key]["nav"])}</a></li>')
        return f'<nav class="icd-subnav" aria-label="{esc(t["subnav_label"])}"><ul>{"".join(items)}</ul></nav>'

    def status_block(self, ctx):
        t = self.T(ctx)
        rows = [(t["status"]["axes"][a], t["status"]["values"].get(self.status[a], self.status[a]))
                for a in ("software", "scientific", "evidence", "publication")]
        return (f'<p class="icd-status"><strong>{esc(t["status_label"])}</strong></p><p>{esc(t["status_detail"])}</p>'
                + _table((t["status"]["axis"], t["status"]["value"]), rows, caption=t["status"]["caption"])
                + f'<p class="meta">{esc(t["status"]["note"])}</p>')

    def notice(self, ctx, key):
        t = self.T(ctx)
        parts = []
        if key in ("policy", "transitions", "channels", "tests"):
            parts.append(f'<p class="icd-notice"><strong>{esc(t["synthetic_heading"])}</strong> {esc(t["label"])}</p>')
        if key in ("policy", "transitions"):
            parts.append(f'<p class="icd-notice icd-not-calculator"><strong>{esc(t["not_calculator"])}</strong></p>')
        return "".join(parts)

    def practical_value(self, ctx, key):
        """Presumed practical value, second on every page (FSRI-B35). A page may state its own list."""
        lab_t = ctx.t["pages"]["laboratory"]
        t = self.T(ctx)
        own = t.get(key, {}).get("practical_value") if isinstance(t.get(key), dict) else None
        return section("practical-value", lab_t["pv_heading"],
                       f'<p class="meta">{esc(t["pv_presumptive"])}</p>{_ul(own or t["practical_value"])}'
                       f'<p class="meta">{esc(lab_t["pv_motto"])}</p>')

    def frame(self, ctx, key, body_sections):
        t = self.T(ctx)
        p = t["pages"][key]
        lab_t = ctx.t["pages"]["laboratory"]
        crumbs = [(ctx.t["nav"]["home"], ctx.page_url("index")),
                  (ctx.t["nav"]["data_tools"], ctx.page_url("data-tools")),
                  (lab_t["title"], ctx.page_url("laboratory/index"))]
        if key != "overview" and self.has("overview"):
            crumbs.append((t["module_name"], self.url(ctx, "")))
        parts = [page_head(ctx, p["title"], p["lead"], crumbs),
                 f'<link rel="stylesheet" href="{esc(ctx.root)}assets/lab-icd.css">',
                 section("about-module", t["about_heading"], self.status_block(ctx) + self.notice(ctx, key) + self.subnav(ctx, key)),
                 self.practical_value(ctx, key)]
        parts += body_sections
        if any(k == key for k, _s, x in self.pages if x):
            for js in SCRIPTS:
                parts.append(f'<script src="{esc(ctx.root)}assets/{esc(js)}" defer></script>')
        return p["title"], p["description"], "".join(parts)

    def tool_box(self, ctx, tool_id, inner, key, data=None):
        t = self.T(ctx)
        texts = t[key]["js"]
        attrs = {"data-text": json.dumps({k: texts[k] for k in sorted(texts)}, ensure_ascii=False, sort_keys=True),
                 "data-lang": ctx.lang, "data-controls": json.dumps(t["controls"], ensure_ascii=False, sort_keys=True)}
        attrs.update({f"data-{k}": json.dumps(v, ensure_ascii=False, sort_keys=True) for k, v in (data or {}).items()})
        more = "".join(f' {k}="{esc(v)}"' for k, v in attrs.items())
        return (f'<div id="{tool_id}" class="stack icd-tool" hidden{more}>{inner}</div>'
                f'<p class="meta ws-nojs">{esc(t["nojs"])}</p>')

    def policy_data(self):
        return {pid: self.policies[pid] for pid in POLICIES}

    # ---------- pages ----------
    def overview(self, ctx):
        t = self.T(ctx)
        o = t["overview"]
        parts = []
        for key, suffix, _x in self.pages:
            if key != "overview":
                parts.append(f'<li><a href="{ctx.href(self.url(ctx, suffix))}">{esc(t["pages"][key]["title"])}</a>: '
                             f'{esc(t["pages"][key]["description"])}</li>')
        if not self.flags["ICD_SIMULATORS_PREVIEW"]:
            parts.append(f'<li>{esc(o["simulators_off"])}</li>')
        questions = '<ol class="steps">' + "".join(f"<li>{esc(q)}</li>" for q in o["questions"]) + "</ol>"
        body = [section("purpose", o["purpose_heading"], f'<p>{esc(t["ingress"])}</p><p>{esc(o["purpose"])}</p>'
                        f'<h3>{esc(o["questions_heading"])}</h3>{questions}'),
                section("parts", o["parts_heading"], f'<ul class="stack">{"".join(parts)}</ul>'),
                section("connections", o["connections_heading"], _ul(o["connections"])),
                section("limits", o["limits_heading"], _ul(o["limits"]))]
        return self.frame(ctx, "overview", body)

    def rules_table(self, ctx):
        t = self.T(ctx)["case"]
        r = self.policies["SE-UI-2025-10"]
        ps = r["parameter_sources"]

        def ref(*keys):
            return "; ".join(ps[k] for k in keys if k in ps) or self.T(ctx)["na"]

        pdays = {row["min_months"]: row["days"] for row in r["period_days"]}
        ic = r["income_condition"]
        lv = r["levels_pct"]
        sd = r["step_downs"]
        rows = [
            (t["rule_rows"]["period"], _fill(t["values"]["period"], a=pdays[11], b=pdays[8], c=pdays[4]), ref("period_days")),
            (t["rule_rows"]["alt"], _fill(t["values"]["alt"], d=r["alternative_rule"]["days"]), ref("alternative_rule")),
            (t["rule_rows"]["income"], _fill(t["values"]["income"], t=self.sek(ctx, ic["total_min_sek"]),
                                             m=self.sek(ctx, ic["monthly_min_sek"]), n=ic["min_qualifying_months"]),
             ref("income_condition.total_min_sek", "income_condition.monthly_min_sek", "income_condition.min_qualifying_months")),
            (t["rule_rows"]["levels"], _fill(t["values"]["levels"], x=lv["MEMBER_12"], y=lv["MEMBER_6"], z=lv["OTHER"]), ref("levels_pct")),
            (t["rule_rows"]["steps"], _fill(t["values"]["steps"], p=sd[0]["minus_pct_points"], q=sd[0]["after_days"],
                                            r=sd[1]["minus_pct_points"], s=sd[1]["after_days"]), ref("step_downs")),
            (t["rule_rows"]["cap"], _fill(t["values"]["cap"], c=self.sek(ctx, r["monthly_base_cap_sek"])), ref("monthly_base_cap_sek")),
            (t["rule_rows"]["days_per_month"], _fill(t["values"]["days_per_month"], d=r["days_per_month"]), ref("days_per_month")),
            (t["rule_rows"]["floor"], t["values"]["floor"], self.T(ctx)["na"]),
        ]
        return _table(t["rules_cols"], rows)

    def latest_claims(self):
        latest = {}
        for rec in self.records:
            if rec.get("kind") == "claim":
                latest[rec["claim_id"]] = rec
        return latest

    def case(self, ctx):
        t = self.T(ctx)["case"]
        r = self.policies["SE-UI-2025-10"]
        sources = "".join(f'<li><code>{esc(s["id"])}</code>: {esc(s["title"])}. {esc(s["url"])} ({esc(s["read_on"])})</li>'
                          for s in r["sources"])
        rules = (self.rules_table(ctx) + f'<ul class="stack meta icd-sources">{sources}</ul>'
                 + f'<p>{esc(t["transition_note"])}</p>'
                 + f'<h3>{esc(t["unverified_heading"])}</h3>' + _ul(u[ctx.lang] for u in r["unverified"]))
        rows = []
        for cid, rec in sorted(self.latest_claims().items()):
            if rec.get("public_visibility") == "INTERNAL":  # kept in the register, never shown on a page
                continue
            src = " ".join(x for x in (rec.get("source_ref", ""), rec.get("source_url", "")) if x)
            note = t["claim_notes"].get(cid, "")
            rows.append((f'{cid}: {t["claim_topics"].get(cid, rec["topic"])}', t["evidence_values"][rec["evidence_status"]],
                         " ".join(x for x in (src, note) if x) or self.T(ctx)["na"]))
        case_id = next(r["case_id"] for r in self.records if r.get("kind") == "case")
        obs = (_table(t["obs_cols"], rows) + f'<p class="meta">{esc(t["history_note"])}</p>'
               + f'<p class="meta">{esc(_fill(t["register_meta"], case=case_id, n=len(self.records)))}</p>')
        body = [section("rules", t["rules_heading"], rules, lead=t["rules_lead"]),
                section("observations", t["observations_heading"], obs, lead=t["observations_lead"]),
                section("reading", t["reading_heading"], _ul(t["reading"]))]
        return self.frame(ctx, "case", body)

    def absorption(self, ctx):
        a = self.T(ctx)["absorption"]
        body = [section("crosswalk", self.T(ctx)["pages"]["absorption"]["nav"], _table(a["cols"], a["rows"]), lead=a["lead"]),
                section("verdict", a["verdict_heading"], f'<p>{esc(a["verdict"])}</p>')]
        return self.frame(ctx, "absorption", body)

    def hypotheses(self, ctx):
        h = self.T(ctx)["hypotheses"]
        rows = []
        for rec in self.records:
            if rec.get("kind") == "module_hypothesis":
                title, statement, op = h["items"][rec["hypothesis_id"]]
                rows.append((f'{rec["hypothesis_id"]}: {title}', statement, op, h["status_values"][rec["status"]]))
        body = [section("hypotheses-list", self.T(ctx)["pages"]["hypotheses"]["nav"], _table(h["cols"], rows), lead=h["lead"]),
                section("dag", h["dag_heading"], _ul(h["edges"]), lead=h["dag_lead"]),
                section("rivals", h["rivals_heading"], _ul(h["rivals"]))]
        return self.frame(ctx, "hypotheses", body)

    def policy(self, ctx):
        p = self.T(ctx)["policy"]
        m = self.ref["margins"]
        a, b = m["SE-UI-2025-10"], m["HYPOTHETICAL-NO-STEP-DOWN"]
        rows = [(str(x["month"]), self.sek(ctx, x["gross"]), self.sek(ctx, y["gross"]), self.sek(ctx, x["buffer"]), self.sek(ctx, y["buffer"]))
                for x, y in zip(a["months"], b["months"]) if x["month"] in (1, 4, 5, 9, 10, 12, 14, 15, 18)]
        never = self.T(ctx)["never"]
        summary = _fill(p["ref_summary"], d=a["days"], b=self.sek(ctx, a["base"]),
                        m1=a["buffer_exhausted_month"] or never, m2=b["buffer_exhausted_month"] or never)
        tool = self.tool_box(ctx, "icd-policy", "", "policy", {"policies": self.policy_data()})
        body = [section("simulator", self.T(ctx)["pages"]["policy"]["nav"], tool),
                section("model", p["model_heading"], f'<p>{esc(p["model"])}</p>'),
                section("reference", p["reference_heading"], f'<p>{esc(summary)}</p>' + _table(p["ref_cols"], rows), lead=p["reference_lead"])]
        return self.frame(ctx, "policy", body)

    def transitions(self, ctx):
        p = self.T(ctx)["transitions"]
        rows = [(str(r["t"]),) + tuple(self.num(ctx, r[k]) for k in ("U", "E", "T", "K", "A", "X"))
                for r in self.ref["transitions"]["SE-UI-2025-10"]]
        h = self.ref["selection_hazards"]
        tool = self.tool_box(ctx, "icd-transitions", "", "transitions", {"policies": self.policy_data()})
        body = [section("simulator", self.T(ctx)["pages"]["transitions"]["nav"], tool),
                section("model", p["model_heading"], f'<p>{esc(p["model"])}</p>'),
                section("reference", p["reference_heading"], _table(p["ref_cols"], rows, caption=p["ref_caption"])),
                section("selection", p["selection_heading"],
                        f'<p>{esc(_fill(p["selection"], h0=self.num(ctx, h[0]), h5=self.num(ctx, h[5])))}</p>')]
        return self.frame(ctx, "transitions", body)

    def channels(self, ctx):
        p = self.T(ctx)["channels"]
        c = self.ref["channels"]
        ref = _fill(p["reference"], i=self.num(ctx, c["incentive_marginal"]), c=self.num(ctx, c["capacity_marginal"]),
                    t=self.num(ctx, c["total"]))
        tool = self.tool_box(ctx, "icd-channels", "", "channels")
        body = [section("simulator", self.T(ctx)["pages"]["channels"]["nav"], tool),
                section("model", p["model_heading"], f'<p>{esc(p["model"])}</p>'),
                section("reference", p["reference_heading"], f'<p>{esc(ref)}</p>')]
        return self.frame(ctx, "channels", body)

    def tests(self, ctx):
        p = self.T(ctx)["tests"]
        data = {"policies": self.policy_data(), "reference": self.ref,
                "build": {"code_digest": code_digest(), "model_version": self.ref["model_version"]}}
        tool = self.tool_box(ctx, "icd-tests", "", "tests", data)
        body = [section("panel", self.T(ctx)["pages"]["tests"]["nav"], f'<p>{esc(p["intro"])}</p>' + tool),
                section("categories", p["categories_heading"], _ul(p["categories"])),
                section("statuses", p["statuses_heading"], _ul(p["statuses"])),
                section("limits", p["limits_heading"], _ul(p["limits"]))]
        return self.frame(ctx, "tests", body)

    def methodology(self, ctx):
        m = self.T(ctx)["methodology"]
        body = [section("estimand", m["estimand_heading"], f'<p>{esc(m["estimand"])}</p>'),
                section("designs", m["designs_heading"], _ul(m["designs"])),
                section("not-done", m["not_done_heading"], _ul(m["not_done"])),
                section("preregistration", m["prereg_heading"], f'<p>{esc(m["prereg"])}</p>'),
                section("data", m["data_heading"], f'<p>{esc(m["data"])}</p>'),
                section("reproduce", m["reproduce_heading"], f'<p><code>{esc(m["reproduce"])}</code></p>')]
        return self.frame(ctx, "methodology", body)

    def card(self, ctx):
        """Card inside the CapacityShift card (preview only; empty in production)."""
        if not self.pages:
            return ""
        t = self.T(ctx)
        c = t["card"]
        lab_t = ctx.t["pages"]["laboratory"]
        return (f'<div class="card icd-card" id="icd-card"><h4>{esc(t["module_name"])}</h4><p class="meta">{esc(c["meta"])}</p>'
                f'<div class="practical-value"><h4>{esc(lab_t["pv_heading"])}</h4><p class="meta">{esc(t["pv_presumptive"])}</p>'
                f'{_ul(t["practical_value"])}</div><p>{esc(t["ingress"])}</p><p><strong>{esc(t["status_label"])}</strong></p>'
                f'<p class="meta">{esc(c["validation"])}</p><p><a href="{ctx.href(self.url(ctx, ""))}">{esc(c["enter"])}</a></p></div>')

    def build(self):
        if not self.pages:
            return []
        fns = {"overview": self.overview, "case": self.case, "absorption": self.absorption, "hypotheses": self.hypotheses,
               "policy": self.policy, "transitions": self.transitions, "channels": self.channels, "tests": self.tests,
               "methodology": self.methodology}
        for key, suffix, _x in self.pages:
            self.b.page("data_tools", path_of(suffix), fns[key])
        needed = {"lab-icd.css"} | (set(SCRIPTS) if any(x for _k, _s, x in self.pages) else set())
        for asset in sorted(needed):
            self.b.emit(f"assets/{asset}", (ASSETS / asset).read_bytes())
        return [k for k, _s, _x in self.pages]
