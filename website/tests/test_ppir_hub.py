"""Political Power, Institutional Resilience & Conflict Dynamics: the shared entrance under CapacityShift (FSRI-B39).

Checks the three new reference models and their browser ports (tolerance 1e-9), the feature flags and the
fail-closed production build, the status machine and the gates (including negative cases), the module hypotheses
and the order section 17 evidence fields in the shared case register, the parameter-recovery result, the pages
(label, practical value second, language parity, no internal links) and that the existing CapacityShift tools,
the C2026 case and the registries are unchanged.
"""
import copy
from html import escape
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "lab" / "capacityshift-cases"))

from fsri_engine import ppir  # noqa: E402
from fsri_engine.build import BuildBlocked, Builder, build  # noqa: E402
import register as R  # noqa: E402

D = ROOT / "lab" / "political-power-institutional-resilience"
A = ROOT / "website" / "assets"
LABEL = ("Synthetic demonstration model. Parameters are illustrative and do not represent empirical estimates "
         "of real-world political actors.")
TOL = 1e-9
TMP = SITE = PROD = None
PAGES = [ppir.path_of(s) for _k, s, _sim in ppir.PAGES]
SIM_PAGES = [ppir.path_of(s) for _k, s, sim in ppir.PAGES if sim]


def mod(name, rel):
    return ppir._module(name, rel)


RC = mod("ppir_test_recovery", "recovery/model.py")
MM = mod("ppir_test_moving_map", "moving-map/model.py")
CS = mod("ppir_test_conflict", "conflict-scenarios/model.py")
SM = mod("ppir_test_status", "governance/status_machine.py")
GT = mod("ppir_test_gates", "governance/gates.py")


def setUpModule():
    global TMP, SITE, PROD
    TMP = Path(tempfile.mkdtemp(prefix="fsri-ppir-hub-"))
    SITE, PROD = TMP / "site", TMP / "prod"
    build("preview", SITE)
    build("production", PROD)


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


def read(rel, site=None):
    return ((site or SITE) / rel).read_text(encoding="utf-8")


def close(test, a, b, where):
    if isinstance(a, dict):
        test.assertEqual(set(a), set(b), where)
        for k in a:
            close(test, a[k], b[k], f"{where}.{k}")
    elif isinstance(a, list):
        test.assertEqual(len(a), len(b), where)
        for i, (x, y) in enumerate(zip(a, b)):
            close(test, x, y, f"{where}[{i}]")
    elif isinstance(a, bool) or a is None or isinstance(a, str):
        test.assertEqual(a, b, where)
    else:
        test.assertLessEqual(abs(a - b), TOL, where)


class ReferenceModels(unittest.TestCase):
    def test_reference_results_are_current(self):
        for rel in ("recovery/model.py", "moving-map/model.py", "conflict-scenarios/model.py"):
            r = subprocess.run([sys.executable, "-I", str(D / rel), "--check"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, rel + r.stdout + r.stderr)

    def test_labels_versions_and_no_composite_index(self):
        for rel in ("recovery", "moving-map", "conflict-scenarios"):
            ref = json.loads((D / rel / "reference_results.json").read_text(encoding="utf-8"))
            self.assertEqual(ref["label"], LABEL)
            self.assertEqual(ref["data_category"], "SYNTHETIC_DEMONSTRATION")
            self.assertEqual(ref["model_version"], (D / rel / "VERSION").read_text(encoding="utf-8").strip())
        self.assertIsNone(json.loads((D / "recovery/reference_results.json").read_text(encoding="utf-8"))["composite_index"])
        self.assertFalse(hasattr(MM, "aggregate") or hasattr(MM, "composite"), "layers are never combined")

    def test_recovery_series_stay_apart_and_bounded(self):
        for name in RC.SCENARIOS:
            st = RC.simulate(name, steps=60)
            for k in RC.KEYS:
                for s in ("F", "P", "Q"):
                    for x in st[k][s]:
                        self.assertTrue(x is None or 0 <= x <= 1, (name, k, s, x))
            self.assertTrue(all(x is None for x in st["public_trust"]["F"] + st["public_trust"]["P"]))
        # Sats: without implementation capacity practice does not move, whatever the formal rules do
        st = RC.simulate("formal_reform_without_practice")
        for k in RC.KEYS:
            if k != "public_trust":
                self.assertEqual(len(set(st[k]["P"])), 1, k)
                self.assertGreater(st[k]["F"][36], st[k]["P"][36])
        # a change of leader alone moves perception, not formal rules or practice
        st = RC.simulate("leader_change_only")
        k = "judicial_independence"
        self.assertEqual(len(set(st[k]["F"])), 1)
        self.assertEqual(len(set(st[k]["P"])), 1)
        self.assertGreater(st[k]["Q"][7], st[k]["Q"][6])

    def test_recovery_rejects_invalid_parameters(self):
        for bad in ({"r_P": float("nan")}, {"r_Q": float("inf")}, {"implementation": 1.5}, {"implementation": -0.1},
                    {"leader_signal": 0.9}, {"r_P": True}, {"r_P": "0.1"}):
            with self.assertRaises(ValueError, msg=bad):
                RC.simulate("gradual_recovery", bad)
        for steps in (0, RC.MAX_STEPS + 1, 1.5, True):
            with self.assertRaises(ValueError):
                RC.simulate("gradual_recovery", steps=steps)
        with self.assertRaises(ValueError):
            RC.simulate("no_such_scenario")
        st = RC.simulate("recovery_despite_instability", {"r_P": 1, "r_Q": 1, "implementation": 1, "leader_signal": 0.5},
                         steps=RC.MAX_STEPS)
        self.assertTrue(all(x is None or 0 <= x <= 1 for k in RC.KEYS for s in "FPQ" for x in st[k][s]))

    def test_moving_map_tokens_are_never_zero(self):
        sc = MM.scenario()
        MM.validate(sc)
        cov = {layer: MM.coverage(sc, layer) for layer in MM.LAYERS}
        self.assertGreater(sum(c["MISSING"] for c in cov.values()), 0)
        self.assertGreater(sum(c["UNKNOWN"] for c in cov.values()), 0)
        for layer in MM.LAYERS:
            for a in MM.ACTORS:
                for oi, c in enumerate(sc[layer][a]):
                    if c in MM.TOKENS:
                        for ob in MM.OCCASIONS:
                            self.assertEqual(MM.difference(sc, layer, a, MM.OCCASIONS[oi], ob), "UNKNOWN")
        for bad in (0, None, {"value": float("nan"), "half_width": 0.1}, {"value": 1.2, "half_width": 0.1},
                    {"value": 0.5, "half_width": 0.8}, {"value": True, "half_width": 0.1}, "0"):
            with self.assertRaises(ValueError, msg=repr(bad)):
                MM.check_cell(bad)
        broken = copy.deepcopy(sc)
        del broken[MM.LAYERS[0]]
        with self.assertRaises(ValueError):
            MM.validate(broken)

    def test_moving_map_schedule_never_claims_observations(self):
        s = {o["occasion"]: o for o in MM.schedule("C2026")}
        self.assertEqual(s["government_vote"], {"occasion": "government_vote", "date": "2026-11-30",
                                                "status": "VERIFIED_DATE", "observed_values": None})
        for o in ("day_30", "day_90", "day_180"):
            self.assertEqual(s[o]["status"], "PLANNED")
        self.assertTrue(all(o["status"] == "DATE_UNKNOWN" and o["date"] is None for o in MM.schedule("PROVISIONAL-IL-POWER-2026")))
        self.assertTrue(all(o["observed_values"] is None for c in MM.CASES for o in MM.schedule(c)))
        self.assertEqual(MM.schedule("C2026", "2027-06-01")[-1]["status"], "DUE_NOT_CODED")

    def test_conflict_scenarios_reduce_to_the_b31_model(self):
        p = dict(a=0.5, b=0.2, c=0.5, d=0.2, uA=0.05, uB=0.05, A0=0.1, B0=0.1, steps=40)
        path, clipped = CS.simulate(p)
        base = CS.base.simulate(0.5, 0.2, 0.5, 0.2, 0.05, 0.05, 0.1, 0.1, 40)
        base_path = base[0] if isinstance(base, tuple) else base["path"]
        close(self, [list(x) for x in path], [list(x) for x in base_path], "path")

    def test_conflict_stability_is_not_clipping(self):
        ref = json.loads((D / "conflict-scenarios/reference_results.json").read_text(encoding="utf-8"))
        upper = next(c for c in ref["cases"] if c["params"].get("upper") == 0.6)["result"]
        self.assertFalse(upper["linear"]["linear_stable"])
        self.assertGreater(upper["clipping"]["steps_with_clipping"], 0)
        for bad in ({"a": float("nan")}, {"upper": 0}, {"b": 2}, {"steps": 0}, {"steps": 401},
                    {"shocks": [{"t": 99, "actor": "A", "size": 0.1}]}, {"shocks": [{"t": 1, "actor": "C", "size": 0.1}]},
                    {"shocks": [{"t": 1, "actor": "A", "size": float("inf")}]}):
            p = dict(a=0.5, b=0.2, c=0.5, d=0.2, uA=0.05, uB=0.05, A0=0.1, B0=0.1, steps=40)
            p.update(bad)
            with self.assertRaises(ValueError, msg=repr(bad)):
                CS.simulate(p)


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class BrowserPorts(unittest.TestCase):
    def node(self, script):
        r = subprocess.run(["node", "-e", script, str(A)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_recovery_port(self):
        ref = json.loads((D / "recovery/reference_results.json").read_text(encoding="utf-8"))
        got = self.node("""const m=require(require('path').join(process.argv[1],'lab-ppir-recovery.js'));
            const o={version:m.VERSION, composite:m.composite_index, cases:{}};
            for (const s of Object.keys(m.SCENARIOS)) { o.cases[s]=m.simulate(s, {}, 36); o.cases[s].gaps=m.gaps(o.cases[s],36); }
            console.log(JSON.stringify(o));""")
        self.assertEqual(got["version"], ref["model_version"])
        self.assertIsNone(got["composite"])
        for c in ref["cases"]:
            st = got["cases"][c["scenario"]]
            for t, row in c["at"].items():
                for k, v in row.items():
                    close(self, [st[k]["F"][int(t)], st[k]["P"][int(t)], st[k]["Q"][int(t)]], v, f'{c["scenario"]}.{t}.{k}')
            close(self, st["gaps"], c["gaps_at_end"], c["scenario"] + ".gaps")

    def test_moving_map_port(self):
        ref = json.loads((D / "moving-map/reference_results.json").read_text(encoding="utf-8"))
        got = self.node("""const m=require(require('path').join(process.argv[1],'lab-ppir-moving-map.js'));
            const sc=m.scenario(), o={version:m.VERSION, scenario:sc, schedules:{}, coverage:{}, differences:{}};
            for (const c of ['C2026','PROVISIONAL-IL-POWER-2026']) o.schedules[c]=m.schedule(c);
            for (const l of m.LAYERS) { o.coverage[l]=m.coverage(sc,l); o.differences[l]={};
              for (const a of m.ACTORS) o.differences[l][a]=m.difference(sc,l,a,'pre_election','day_180'); }
            let rejected=0; for (const bad of [0,null,{value:NaN,half_width:0.1},{value:2,half_width:0.1}]) { try { m.checkCell(bad); } catch(e) { rejected++; } }
            o.rejected=rejected; console.log(JSON.stringify(o));""")
        self.assertEqual(got["version"], ref["model_version"])
        for k in ("scenario", "schedules", "coverage", "differences"):
            close(self, got[k], ref[k], k)
        self.assertEqual(got["rejected"], 4)

    def test_conflict_port(self):
        ref = json.loads((D / "conflict-scenarios/reference_results.json").read_text(encoding="utf-8"))
        cases = json.dumps([c["params"] for c in ref["cases"]])
        got = self.node("""const m=require(require('path').join(process.argv[1],'lab-ppir-conflict.js'));
            const cases=%s, o={version:m.VERSION, cases:[], sens:null, rejected:0};
            for (const p of cases) { const r=m.analyse(p); delete r.path; o.cases.push(r); }
            o.sens=m.sensitivity(cases[0],'b',[-0.4,-0.2,0.0,0.2,0.4,0.6]);
            for (const bad of [{a:NaN},{upper:0},{steps:0}]) { try { m.analyse(Object.assign({}, cases[0], bad)); } catch(e) { o.rejected++; } }
            console.log(JSON.stringify(o));""" % cases)
        self.assertEqual(got["version"], ref["model_version"])
        self.assertEqual(got["rejected"], 3)
        for c, r in zip(ref["cases"], got["cases"]):
            e = c["result"]
            close(self, r["linear"]["spectral_radius"], e["linear"]["spectral_radius"], c["name"])
            self.assertEqual(r["linear"]["linear_stable"], e["linear"]["linear_stable"])
            close(self, r["linear"]["fixed_point_unclipped"], e["linear"]["fixed_point_unclipped"], c["name"] + ".fp")
            close(self, r["clipping"], e["clipping"], c["name"] + ".clip")
            close(self, r["direction"], e["direction"], c["name"] + ".dir")
            close(self, r["path_at"], e["path_at"], c["name"] + ".path")
        close(self, got["sens"], ref["sensitivity_b"], "sensitivity_b")

    def test_riksdag_2026_uses_the_official_seats(self):
        """The Riksdag module uses the official final seats (Valmyndigheten, 2026-09-19) and only seats and vote shares."""
        import json as _json
        data = _json.loads((ROOT / "lab" / "political-power-institutional-resilience" / "riksdag-2026" / "seats.json").read_text(encoding="utf-8"))
        seats = {x["abbr"]: x["seats"] for x in data["parties"]}
        self.assertEqual(seats, {"S": 99, "M": 70, "SD": 62, "V": 30, "C": 25, "KD": 22, "MP": 22, "L": 19})
        self.assertEqual(sum(seats.values()), data["total_seats"])
        self.assertTrue(data["sources"][0].startswith("https://www.val.se/"))
        for x in data["parties"]:
            self.assertEqual(set(x), {"abbr", "name_sv", "name_en", "seats", "vote_percent"}, "nothing else about the parties is coded")
        for lang, name in (("en", "political-power-institutional-resilience-mandate-vs-power.html"),
                           ("sv", "political-power-institutional-resilience-mandate-vs-power_sv.html")):
            html = read("laboratory/" + name)
            self.assertIn('id="rd-tool"', html, lang)
            self.assertIn('data-prefix="rd"', html, lang)
            for i, (abbr, n) in enumerate(seats.items()):
                self.assertIn(f'id="rd-w{i}" min="0" max="200" step="1" value="{n}"', html, (lang, abbr))
            self.assertIn('id="rd-quota" min="34" max="90" step="1" value="50"', html, lang)
        got = self.node("""const p=require('path'), m=require(p.join(process.argv[1],'lab-ppir-mandate.js'));
            const W=[99,70,62,30,25,22,22,19], r=m.analyse(W,0.5,[]), f=m.analyse(W,0.5,[[0,1]]);
            console.log(JSON.stringify({quota:r.quota, bz:r.indices.banzhaf, fz:f.indices.banzhaf}));""")
        self.assertAlmostEqual(got["quota"], 174.5)
        pct = lambda v: [round(100 * x, 1) for x in v]
        # the figures quoted in the "try it yourself" texts
        self.assertEqual(pct(got["bz"])[:5], [32.2, 20.3, 20.3, 6.8, 6.8])
        self.assertEqual(pct(got["fz"])[:3], [22.4, 10.3, 30.2])

    def test_riksdag_2022_uses_the_official_seats(self):
        """The Riksdag 2022 module uses the seats of Valmyndigheten's decision of 2022-09-17 (VAL-537)."""
        data = json.loads((D / "riksdag-2022" / "seats.json").read_text(encoding="utf-8"))
        seats = {x["abbr"]: x["seats"] for x in data["parties"]}
        self.assertEqual(seats, {"S": 107, "SD": 73, "M": 68, "V": 24, "C": 24, "KD": 19, "MP": 18, "L": 16})
        self.assertEqual(sum(seats.values()), data["total_seats"])
        self.assertTrue(all(u.startswith(("https://www.val.se/", "https://val.se/")) for u in data["sources"]))
        for x in data["parties"]:
            self.assertEqual(set(x), {"abbr", "name_sv", "name_en", "seats", "vote_percent"}, "nothing else about the parties is coded")
        for lang, name in (("en", "political-power-institutional-resilience-mandate-vs-power.html"),
                           ("sv", "political-power-institutional-resilience-mandate-vs-power_sv.html")):
            html = read("laboratory/" + name)
            self.assertIn('id="rd22-tool"', html, lang)
            for i, (abbr, n) in enumerate(seats.items()):
                self.assertIn(f'id="rd22-w{i}" min="0" max="200" step="1" value="{n}"', html, (lang, abbr))
        got = self.node("""const p=require('path'), m=require(p.join(process.argv[1],'lab-ppir-mandate.js'));
            const W=[107,73,68,24,24,19,18,16], r=m.analyse(W,0.5,[]), f=m.analyse(W,0.5,[[0,2]]);
            console.log(JSON.stringify({bz:r.indices.banzhaf, fz:f.indices.banzhaf}));""")
        pct = lambda v: [round(100 * x, 1) for x in v]
        # the figures quoted in the "try it yourself" texts
        self.assertEqual(pct(got["bz"]), [34.5, 23.6, 23.6, 3.6, 3.6, 3.6, 3.6, 3.6])
        self.assertEqual(pct(got["fz"])[:2], [23.4, 36.4])

    def test_expert_positions_are_copied_unchanged(self):
        """The party positions are the CHES 2024 means (version 2) for the Swedish parties, copied unchanged."""
        d = json.loads((D / "party-positions" / "ches-2024-sweden.json").read_text(encoding="utf-8"))
        self.assertEqual(d["data_category"], "PUBLISHED_EXPERT_SURVEY")
        self.assertEqual(d["doi"], "https://doi.org/10.1016/j.electstud.2025.102981")
        self.assertEqual([p["abbr"] for p in d["parties"]], ["S", "SD", "M", "V", "C", "KD", "MP", "L"])
        v = {p["abbr"]: p["values"] for p in d["parties"]}
        # spot checks against CHES_2024_final_v2.csv (country 16)
        self.assertEqual(v["S"]["lrecon"], 3.6842105)
        self.assertEqual(v["SD"]["immigrate_policy"], 9.9473686)
        self.assertEqual(v["MP"]["climate_change"], 0.375)
        self.assertEqual(v["L"]["eu_position"], 6.8421054)
        self.assertEqual(v["KD"]["galtan"], 7.7894735)
        self.assertEqual(v["V"]["spendvtax"], 0.5)
        self.assertEqual(v["C"]["urban_rural"], 6.7777777)
        self.assertEqual(v["M"]["civlib_laworder"], 8.6999998)
        for a in d["areas"]:
            for p in d["parties"]:
                lo, hi = (1, 7) if a["scale"] == "1-7" else (0, 10)
                self.assertTrue(lo <= p["values"][a["variable"]] <= hi, (a["key"], p["abbr"]))
                if a["salience"]:
                    self.assertTrue(0 <= p["values"][a["salience"]] <= 10)
        for lang, name in (("en", "political-power-institutional-resilience-mandate-vs-power.html"),
                           ("sv", "political-power-institutional-resilience-mandate-vs-power_sv.html")):
            html = read("laboratory/" + name)
            self.assertIn('id="gv-tool"', html, lang)
            self.assertIn("10.1016/j.electstud.2025.102981", html, lang)

    def test_government_ranking_figures(self):
        """The figures quoted in the government-formation texts come from the model with its default assumptions."""
        got = self.node("""const p=require('path'), g=require(p.join(process.argv[1],'lab-ppir-government.js'));
            const lab=%s, D=require(lab+'/party-positions/ches-2024-sweden.json'), P=g.prepare(D);
            const ix=a=>P.names.indexOf(a), nm=l=>l.map(i=>P.names[i]).join('+'), key=l=>l.map(i=>P.names[i]).sort().join();
            function seats(y){const S=require(lab+'/riksdag-'+y+'/seats.json'), m={}; S.parties.forEach(x=>m[x.abbr]=x.seats); return P.names.map(a=>m[a]);}
            function top(y,f,tol){return g.rank(P,seats(y),f.map(q=>q.map(ix)),{},true,tol!==false);}
            function at(L,G,S,T){return L.findIndex(c=>key(c.gov)===G.sort().join()&&key(c.sup)===S.sort().join()&&key(c.tol)===T.sort().join())+1;}
            function areas(y,G,S,T){const e=g.evaluate(P,seats(y),G.map(ix),S.map(ix),{},T.map(ix)), o={};
              e.areas.forEach(x=>o[x.key]=Math.round(1000*x.agreement)/10);
              return {o:o, score:Math.round(10*e.score)/10, order:e.areas.slice().sort((a,b)=>b.agreement-a.agreement).map(x=>x.key)};}
            const a26=top('2026',[]), n26=top('2026',[],false), a22=top('2022',[]), b22=top('2022',[['S','M'],['S','SD']]);
            const r=x=>({c:nm(x.gov)+'|'+nm(x.sup)+'|'+nm(x.tol), s:Math.round(10*x.score)/10});
            const roles=(G,S,T)=>P.names.map(a=>G.includes(a)?'gov':S.includes(a)?'sup':T.includes(a)?'abstain':'against');
            console.log(JSON.stringify({a26:a26.slice(0,2).map(r), n:a26.length, f26:at(a26,['M','C','KD','L'],[],['SD']),
              f26off:at(n26,['M','C','KD','L'],[],['SD']), n22:a22.length, f22:at(a22,['M','KD','L'],['SD'],[]), nb22:b22.length,
              fb22:at(b22,['M','KD','L'],['SD'],[]), x26:areas('2026',['M','C','KD','L'],[],['SD']), x22:areas('2022',['M','KD','L'],['SD'],[]),
              v26:g.votes(seats('2026'),roles(['M','C','KD','L'],[],['SD'])), v22:g.votes(seats('2022'),roles(['M','KD','L'],['SD'],[])),
              w:a26.reduce((s,c)=>s+c.model_weight,0)}));""" % json.dumps(D.as_posix()))
        self.assertEqual(got["a26"], [{"c": "S+M|L|", "s": 60.1}, {"c": "S+M+L||", "s": 60.0}])
        self.assertEqual((got["n"], got["f26"], got["x26"]["score"], got["f26off"]), (3943, 645, 40.6, 0))
        self.assertEqual((got["n22"], got["f22"], got["nb22"], got["fb22"]), (3385, 57, 1975, 37))
        self.assertEqual(got["x26"]["order"][:3], ["economy", "redistribution", "tax_services"])
        self.assertEqual([got["x26"]["o"][k] for k in ("economy", "redistribution", "tax_services")], [93.7, 89.5, 85.0])
        self.assertEqual(got["x26"]["order"][-3:], ["immigration", "integration", "law_order"])
        self.assertEqual(got["x22"]["order"][:3], ["economy", "redistribution", "tax_services"])
        self.assertEqual([got["x22"]["o"][k] for k in ("economy", "redistribution", "tax_services")], [92.1, 89.5, 85.0])
        self.assertEqual(got["x22"]["order"][-3:], ["nationalism", "values", "eu"])
        # the current government: SD abstains, 151 against, approved; no budget majority, S or SD decisive
        v = got["v26"]
        self.assertEqual((v["totals"]["gov"], v["totals"]["abstain"], v["totals"]["against"], v["pm_approved"], v["budget"]),
                         (136, 62, 151, True, "falls"))
        self.assertEqual(sorted(v["decisive"]), [0, 1], "S and SD (party order S, SD, M, ...)")
        # 2022: M+KD+L with SD has 176 seats, 173 against: approved, own budget majority
        self.assertEqual((got["v22"]["totals"]["against"], got["v22"]["pm_approved"], got["v22"]["budget"]), (173, True, "own_majority"))
        self.assertAlmostEqual(got["w"], 1.0, places=9)

    def test_government_statements_filter_figures(self):
        """The pre-election statements (2026) as a filter: the figures quoted in the texts and the comparison table."""
        got = self.node("""const p=require('path'), g=require(p.join(process.argv[1],'lab-ppir-government.js'));
            const lab=%s, D=require(lab+'/party-positions/ches-2024-sweden.json'), P=g.prepare(D), ST=require(lab+'/riksdag-2026/statements.json');
            const ix=a=>P.names.indexOf(a), key=l=>l.map(i=>P.names[i]).sort().join(), nm=l=>l.map(i=>P.names[i]).join('+');
            const S=require(lab+'/riksdag-2026/seats.json'), m={}; S.parties.forEach(x=>m[x.abbr]=x.seats); const se=P.names.map(a=>m[a]);
            const all=g.rank(P,se,[],{},true,true), before=g.rank(P,se,[],{},true,true,g.compile(ST.statements,P.names,false)),
                  RA=g.compile(ST.statements,P.names,true), after=g.rank(P,se,[],{},true,true,RA);
            const out={n:[all.length,before.length,after.length], top:nm(before[0].gov)+'|'+nm(before[0].sup)+'|'+nm(before[0].tol), alt:{}};
            ST.alternatives.forEach(a=>{const G=a.gov.map(ix),Su=a.sup.map(ix),T=a.tol.map(ix), e=g.evaluate(P,se,G,Su,{},T), roles=g.rolesFor(P.names.length,G,Su,T);
              const at=L=>L.findIndex(c=>key(c.gov)===key(G)&&key(c.sup)===key(Su)&&key(c.tol)===key(T))+1, would=L=>1+L.filter(c=>c.score>e.score).length;
              out.alt[a.id]={all:at(all), before:at(before), after:at(after), would_all:would(all), would_before:would(before), score:Math.round(10*e.score)/10,
                agreement:Math.round(1000*e.agreement)/10, against:g.votes(se,roles).totals.against, breach_before:g.breaches(g.compile(ST.statements,P.names,false),roles),
                breach_after:g.breaches(RA,roles)};});
            console.log(JSON.stringify(out));""" % json.dumps(D.as_posix()))
        self.assertEqual(got["n"], [3943, 383, 796])
        self.assertEqual(got["top"], "M+KD||S")
        a = got["alt"]
        self.assertEqual((a["current"]["all"], a["current"]["before"], a["current"]["would_before"], a["current"]["after"]), (645, 0, 23, 55))
        self.assertEqual(a["current"]["breach_before"], ["sd-government-or-no"])
        self.assertEqual(a["current"]["breach_after"], [])
        self.assertEqual((a["s-c-mp-v"]["all"], a["s-c-mp-v"]["score"], a["s-c-mp-v"]["agreement"], a["s-c-mp-v"]["against"]), (153, 49.7, 62.2, 173))
        self.assertEqual(a["s-c-mp-v"]["breach_before"], ["v-government-or-no"])
        self.assertEqual((a["centre"]["all"], a["centre"]["would_all"]), (0, 767))
        self.assertEqual(a["centre"]["breach_before"], ["tido-no-andersson", "kd-no-andersson"])
        self.assertEqual((a["s-alone"]["against"], a["tido-four"]["against"]), (250, 176))

    def test_government_statements_are_sourced(self):
        """Every statement and alternative names a party of the Riksdag, a known rule and an https source; dates are ISO dates."""
        d = json.loads((D / "riksdag-2026" / "statements.json").read_text(encoding="utf-8"))
        self.assertEqual((d["schema"], d["data_category"]), ("fsri-ppir-cooperation-statements/1", "PUBLISHED_STATEMENTS"))
        parties = {"S", "SD", "M", "V", "C", "KD", "MP", "L"}
        ids = set()
        for st in d["statements"]:
            self.assertNotIn(st["id"], ids); ids.add(st["id"])
            self.assertLessEqual(set(st["parties"]), parties)
            self.assertIn(st["type"], d["rule_types"])
            self.assertIn(st["phase"], ("before", "after"))
            if st["phase"] == "before":
                self.assertLess(st["date"], d["election_date"], st["id"])
            self.assertRegex(st["date"], r"^\d{4}-\d{2}-\d{2}$")
            self.assertTrue(st["source"]["url"].startswith("https://"), st["id"])
            for k in ("summary_sv", "summary_en", "short_sv", "short_en"):
                self.assertTrue(st[k].strip(), (st["id"], k))
        for a in d["alternatives"]:
            self.assertLessEqual(set(a["gov"] + a["sup"] + a["tol"]), parties)
            self.assertTrue(a["url"].startswith("https://"))

    def test_mandate_coalitions_and_export_guard(self):
        got = self.node("""const p=require('path'), m=require(p.join(process.argv[1],'lab-ppir-mandate.js')),
              u=require(p.join(process.argv[1],'lab-ppir-common.js'));
            const r=m.analyse([30,25,15,12,10,8],0.51,[[0,1]]), r0=m.analyse([30,25,15,12,10,8],0.51,[]);
            const meta=u.meta('x','0.1.0');
            console.log(JSON.stringify({minimal:r.coalitions.minimal, winning:r.coalitions.winning, bz:r.indices.banzhaf,
              bz0:r.unrestricted.banzhaf, bz0b:r0.indices.banzhaf, bargaining:r.bargaining_power, meta:meta,
              cells:[u.csvCell('=1+1'), u.csvCell('-2'), u.csvCell('@x'), u.csvCell('a,b'), u.csvCell(NaN), u.csvCell(0.5)],
              fmt:[u.fmt(NaN,'sv'), u.fmt(-0.25,'sv'), u.fmt(1/3,'en')],
              csv:u.csvWithMeta(meta,[['a',1]])}));""")
        for m in got["minimal"]:
            self.assertFalse(m & 1 and m & 2, "a forbidden pair is never in a coalition")
        for m in got["winning"]:
            self.assertFalse(m & 1 and m & 2)
        close(self, got["bz0"], got["bz0b"], "unrestricted")
        self.assertAlmostEqual(sum(got["bz"]), 1.0, places=12)
        self.assertIsNone(got["bargaining"])
        self.assertEqual(got["meta"]["data_category"], "SYNTHETIC_DEMONSTRATION")
        self.assertEqual(got["meta"]["label"], LABEL)
        self.assertIs(got["meta"]["empirical_data"], False)
        self.assertEqual(got["cells"], ["'=1+1", "-2", "'@x", '"a,b"', "", "0.5"])
        self.assertEqual(got["fmt"], ["–", "−0,25", "0.333"])
        self.assertIn("SYNTHETIC_DEMONSTRATION", got["csv"].splitlines()[0])
        self.assertIn(LABEL, got["csv"])


class FlagsAndProduction(unittest.TestCase):
    def write_flags(self, flags):
        p = TMP / "flags.json"
        p.write_text(json.dumps({"flags": flags}), encoding="utf-8")
        return p

    def test_committed_flags(self):
        f = ppir.load_flags()
        self.assertFalse(f["PPIR_EMPIRICAL_DATA"])

    def test_invalid_flags_stop_the_build(self):
        good = {"PPIR_HUB_PREVIEW": True, "PPIR_SIMULATORS_PREVIEW": True, "PPIR_EMPIRICAL_DATA": False}
        for bad in (dict(good, PPIR_EMPIRICAL_DATA=True), dict(good, PPIR_EXTRA=True), {"PPIR_HUB_PREVIEW": True},
                    dict(good, PPIR_HUB_PREVIEW="yes"), dict(good, PPIR_HUB_PREVIEW=False)):
            with self.assertRaises(ppir.FlagError, msg=repr(bad)):
                ppir.load_flags(self.write_flags(bad))

    def test_enabled_pages(self):
        on = {"PPIR_HUB_PREVIEW": True, "PPIR_SIMULATORS_PREVIEW": True, "PPIR_EMPIRICAL_DATA": False}
        self.assertEqual(ppir.enabled_pages("production", on), ())
        self.assertEqual(ppir.enabled_pages("preview", dict(on, PPIR_HUB_PREVIEW=False, PPIR_SIMULATORS_PREVIEW=False)), ())
        no_sims = ppir.enabled_pages("preview", dict(on, PPIR_SIMULATORS_PREVIEW=False))
        self.assertTrue(no_sims and not any(sim for _k, _s, sim in no_sims))
        self.assertEqual(len(ppir.enabled_pages("preview", on)), len(ppir.PAGES))

    def test_production_build_has_only_the_approved_page(self):
        """FSRI-B42 and FSRI-B43: only pages with the owner's hash-bound approval reach production: none, Mandat och
        makt alone, the other pages alone, or all of them. Nothing else from the entrance does."""
        files = [p.relative_to(PROD).as_posix() for p in PROD.rglob("*") if p.is_file()]
        ours = sorted(f for f in files if ppir.SLUG in f or f.startswith("assets/lab-ppir"))
        html_ = {f"laboratory/{ppir.SLUG}{s}{lang}.html": k for k, s, _x in ppir.PAGES for lang in ("", "_sv")}
        published = {html_[f] for f in ours if f in html_}
        mandate, rest = {"mandate"}, set(ppir.PRODUCTION_PAGES) - {"mandate"}
        self.assertIn(published, (set(), mandate, rest, mandate | rest))
        expected = {f for f, k in html_.items() if k in published}
        expected |= {f"assets/{a}" for k in published for a in ppir.PAGE_SCRIPTS.get(k, ()) if a.startswith("lab-ppir")}
        expected |= {"assets/lab-ppir.css"} if published else set()
        self.assertEqual(set(ours), expected)
        allowed_html = set(expected) | {"laboratory/index.html", "laboratory/index_sv.html",
                                        "data-tools.html", "data-tools_sv.html"}  # the approved tools' cards
        for f in files:
            if f.endswith(".html") and f not in allowed_html:
                self.assertNotIn(ppir.SLUG, read(f, PROD), f)

    def test_production_guard(self):
        b = Builder("production", TMP / "guard")
        b.files[f"laboratory/{ppir.SLUG}.html"] = b""
        with self.assertRaises(BuildBlocked):
            b.build()

    def test_production_page_is_bound_to_its_inputs(self):
        """FSRI-B39 lifted for one page only (owner request 2026-12-10): the tool entry records the SHA-256 of the page's
        inputs. If this fails, a text, data file, script or the generator changed: record the new hash in
        website/registry/tools.json, which also withdraws any earlier owner approval of the entry."""
        tools = json.loads((ROOT / "website/registry/tools.json").read_text(encoding="utf-8"))["entries"]
        # FSRI-B43: every page reaches production through one of two entries; the standalone tools do not
        self.assertEqual(set(ppir.PRODUCTION_PAGES), {k for k, _s, _x in ppir.PAGES})
        self.assertEqual(set(ppir.PRODUCTION_PAGES.values()), {"FSRI-TOOL-PPIR-MANDATE", ppir.ENTRANCE_TOOL})
        for key, url in (("mandate", f"laboratory/{ppir.SLUG}-mandate-vs-power.html"), ("overview", f"laboratory/{ppir.SLUG}.html")):
            e = next(x for x in tools if x["id"] == ppir.PRODUCTION_PAGES[key])
            self.assertEqual(e["page_content_sha256"], ppir.page_inputs_sha256(key), key)
            self.assertEqual(e["url"], url)
        for key in ppir.PRODUCTION_PAGES:
            self.assertEqual(ppir.page_inputs_sha256(key), ppir.page_inputs_sha256("mandate" if key == "mandate" else "overview"))
            for rel in ppir.PAGE_INPUTS[key]:
                self.assertTrue((ROOT / rel).is_file(), rel)
        # the entrance approval covers every text, data file and script the pages read
        for rel in (f"lab/{ppir.SLUG}/text/sv.json", f"lab/{ppir.SLUG}/mctg.json", f"lab/{ppir.SLUG}/governance/status.json",
                    "website/assets/lab-ppir-recovery.js", "website/assets/lab-conflict-feedback.js", "tools/fsri_engine/ppir.py"):
            self.assertIn(rel, ppir.ENTRANCE_INPUTS)

    def _approved_build(self, out, inputs_hash=None, publication="APPROVED_FOR_PUBLICATION", approved=None):
        """A production build as it would be after the owner's three steps, simulated in memory only: the module's
        publication transition, the tool entry's status and an approval bound to it. Nothing is written to the registry."""
        from fsri_engine import policy as pol
        orig_module, orig_decide, orig_hash = ppir._module, Builder.decide, ppir.page_inputs_sha256

        def module(name, rel):
            m = orig_module(name, rel)
            if rel == "governance/status_machine.py":
                class S:
                    def __init__(self, m): self.m = m
                    def current(self, doc=None): return dict(self.m.current(doc), publication=publication)
                return S(m)
            return m

        ours = set(ppir.PRODUCTION_PAGES.values())
        chosen = ours if approved is None else set(approved)

        def decide(self, entry):
            # the PPIR entries follow the simulation only, whatever approvals the registry holds
            if entry["id"] in chosen:
                return pol.Decision(entry["id"], True, False, "approved (simulated in the test)", "APPROVED_FOR_PUBLICATION")
            if entry["id"] in ours:
                return pol.Decision(entry["id"], False, False, "not approved (simulated in the test)", "OWNER_REVIEW")
            return orig_decide(self, entry)
        ppir._module, Builder.decide = module, decide
        if inputs_hash:
            ppir.page_inputs_sha256 = lambda key, root=None: inputs_hash
        try:
            build("production", out)
        finally:
            ppir._module, Builder.decide, ppir.page_inputs_sha256 = orig_module, orig_decide, orig_hash
        return sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file())

    def test_production_after_owner_approval_has_every_page(self):
        files = self._approved_build(TMP / "prod-approved")
        ours = [f for f in files if ppir.SLUG in f or f.startswith("assets/lab-ppir")]
        want = {f"laboratory/{ppir.SLUG}{s}{lang}.html" for _k, s, _x in ppir.PAGES for lang in ("", "_sv")}
        self.assertEqual({f for f in ours if f.endswith(".html")}, want)
        self.assertEqual({f for f in ours if f.startswith("assets/")}, {f"assets/{a}" for a in ppir.ASSET_FILES})
        self.assertIn("assets/lab-power-index.js", files)
        self.assertIn("assets/lab-conflict-feedback.js", files)
        page = f"laboratory/{ppir.SLUG}-mandate-vs-power"
        sv = (TMP / "prod-approved" / f"{page}_sv.html").read_text(encoding="utf-8")
        self.assertIn(f"{ppir.SLUG}_sv.html", sv, "the overview is published and linked")
        self.assertIn('id="government"', sv)
        for f in want:
            html_ = (TMP / "prod-approved" / f).read_text(encoding="utf-8")
            lang = "sv" if f.endswith("_sv.html") else "en"
            # the stand-alone tools are published (FSRI-B49): linked from their own page only, and the target exists
            for tool, suffix in (("power-index", "-mandate-vs-power"), ("conflict-feedback", "-conflict-feedback")):
                target = f"laboratory/{tool}{'_sv' if lang == 'sv' else ''}.html"
                own = f == f"laboratory/{ppir.SLUG}{suffix}{'_sv' if lang == 'sv' else ''}.html"
                self.assertEqual(f'href="../{target}"' in html_, own, (f, target))
                self.assertIn(target, files)
            t = json.loads((D / f"text/{lang}.json").read_text(encoding="utf-8"))
            self.assertIn(escape(t["status_detail_all"], quote=False), html_.replace("&#x27;", "'"), f)
            text = ppir.Hub._visible(html_).lower()
            for bad in (("endast förhandsv", "förhandsversion för granskning", "bara i förhandsvisningen", "inte på den publika")
                        if lang == "sv" else ("preview only", "preview for review", "only in the preview", "not shown on the public")):
                self.assertNotIn(bad, text, (f, bad))
        for name in ("recovery", "moving_map", "conflict"):
            suffix = dict((k, s) for k, s, _x in ppir.PAGES)[name]
            html_ = (TMP / "prod-approved" / f"laboratory/{ppir.SLUG}{suffix}_sv.html").read_text(encoding="utf-8")
            self.assertIn("syntetisk", ppir.Hub._visible(html_).lower(), name)
        lab = (TMP / "prod-approved" / "laboratory/index_sv.html").read_text(encoding="utf-8")
        self.assertIn(f"{ppir.SLUG}_sv.html", lab, "the CapacityShift card links to the overview")
        self.assertNotIn("endast förhandsversion", ppir.Hub._visible(lab))

    def test_production_with_only_the_mandate_approved_says_so(self):
        files = self._approved_build(TMP / "prod-mandate-only", approved={ppir.PRODUCTION_PAGES["mandate"]})
        ours = sorted(f for f in files if ppir.SLUG in f and f.endswith(".html"))
        page = f"laboratory/{ppir.SLUG}-mandate-vs-power"
        self.assertEqual(ours, [f"{page}.html", f"{page}_sv.html"])
        sv = (TMP / "prod-mandate-only" / f"{page}_sv.html").read_text(encoding="utf-8")
        t = json.loads((D / "text/sv.json").read_text(encoding="utf-8"))
        self.assertIn(escape(t["status_detail_approved"], quote=False), sv)
        self.assertNotIn(f"{ppir.SLUG}_sv.html", sv, "no link to the unpublished overview")

    def test_production_withholds_the_page_when_inputs_changed_or_status_not_raised(self):
        for out, kw in (("prod-changed", {"inputs_hash": "0" * 64}), ("prod-status", {"publication": "OWNER_REVIEW"})):
            files = self._approved_build(TMP / out, **kw)
            self.assertFalse([f for f in files if ppir.SLUG in f or f.startswith("assets/lab-ppir")], out)

    def test_simulators_off_means_no_simulator_pages(self):
        original = ppir.load_flags
        ppir.load_flags = lambda path=None: {"PPIR_HUB_PREVIEW": True, "PPIR_SIMULATORS_PREVIEW": False,
                                             "PPIR_EMPIRICAL_DATA": False}
        try:
            out = TMP / "nosim"
            build("preview", out)
        finally:
            ppir.load_flags = original
        for p in SIM_PAGES:
            self.assertFalse((out / f"{p}.html").exists(), p)  # a direct address gives 404
            self.assertFalse((out / f"{p}_sv.html").exists(), p)
        self.assertTrue((out / f"{ppir.path_of('')}.html").exists())
        self.assertIn("The simulators are switched off in this build.", read(f"{ppir.path_of('')}.html", out))
        self.assertFalse((out / "assets/lab-ppir-recovery.js").exists())


class Agency(unittest.TestCase):
    """FSRI-B44: the ACC sub-study is descriptive only, with the ethics gate and the explicit non-assessment."""

    def test_descriptive_without_data_simulator_or_charts(self):
        self.assertIn(("agency", "-psychological-agency", False), ppir.PAGES)
        self.assertNotIn("agency", ppir.PAGE_SCRIPTS)
        for lang in ("sv", "en"):
            t = json.loads((D / f"text/{lang}.json").read_text(encoding="utf-8"))
            html = read(f"laboratory/{ppir.SLUG}-psychological-agency{'_sv' if lang == 'sv' else ''}.html")
            self.assertNotIn("<svg", html)
            self.assertNotIn("<canvas", html)
            self.assertNotIn("<script", html.split("</main>")[0].split("<main", 1)[1])
            text = ppir.Hub._visible(html)
            self.assertIn(t["agency"]["not_assessment"], text)
            for x in t["agency"]["ethics"]:
                self.assertIn(x, text)
            self.assertEqual([r[0] for r in t["agency"]["hyp"]], ["H1", "H2", "H3", "H4", "H5"])
            self.assertEqual([r[0] for r in t["agency"]["parts"]], ["F", "R", "P", "S", "B"])
            head = (t["pages"]["agency"]["title"] + " " + t["pages"]["agency"]["lead"]).lower()
            for word in ("nazi", "dröm", "dream", "aftonbladet", "upcoming"):
                self.assertNotIn(word, head, (lang, word))
            for word in ("Aftonbladet", "UPCOMING_RESEARCH", "BrainShift", "Kommande forskning"):
                self.assertNotIn(word, text, (lang, word))


class Pages(unittest.TestCase):
    def test_all_pages_exist_in_both_languages(self):
        for p in PAGES:
            for lang in ("", "_sv"):
                self.assertTrue((SITE / f"{p}{lang}.html").exists(), p + lang)

    def test_practical_value_is_second_and_label_present(self):
        for p in PAGES:
            for lang in ("", "_sv"):
                html = read(f"{p}{lang}.html")
                ids = re.findall(r'<section[^>]* id="([^"]+)"', html)
                self.assertEqual(ids[:2], ["about-module", "practical-value"], p + lang)
                t = json.loads((D / f"text/{lang[1:] or 'en'}.json").read_text(encoding="utf-8"))
                sec = html.split('id="practical-value"', 1)[1].split("</section>", 1)[0]
                # the ACC sub-study states its own value (FSRI-B44); every other page the entrance's
                own = t["agency"]["practical_value"] if p.endswith("-psychological-agency") else t["practical_value"]
                for point in own + [t["pv_presumptive"]]:
                    self.assertIn(escape(point, quote=True), sec, p + lang)
                self.assertEqual(html.count("<h1"), 1)
                self.assertNotIn("style=", html)
                self.assertNotRegex(html, r"<script(?![^>]*\ssrc=)", "no inline script")
        sv_label = json.loads((D / "text/sv.json").read_text(encoding="utf-8"))["label"]
        for p in SIM_PAGES:
            self.assertIn(LABEL, read(f"{p}.html"))
            self.assertIn(sv_label, read(f"{p}_sv.html"))

    def test_language_parity(self):
        en = json.loads((D / "text/en.json").read_text(encoding="utf-8"))
        sv = json.loads((D / "text/sv.json").read_text(encoding="utf-8"))

        def keys(x, pre=""):
            if isinstance(x, dict):
                return {k2 for k, v in x.items() for k2 in keys(v, f"{pre}.{k}")} | {pre}
            if isinstance(x, list):
                if pre.endswith(".match"):  # glossary match strings are language-specific detection keys
                    return {pre}
                return {k2 for i, v in enumerate(x) for k2 in keys(v, f"{pre}[{i}]")} | {pre}
            return {pre}
        self.assertEqual(keys(en), keys(sv))
        for p in PAGES:
            a = re.findall(r' id="([^"]+)"', read(f"{p}.html"))
            b = re.findall(r' id="([^"]+)"', read(f"{p}_sv.html"))
            if p == ppir.path_of("-glossary"):  # alphabetical order differs by language
                a, b = sorted(a), sorted(b)
            self.assertEqual(a, b, p)

    def test_contribution_page_covers_every_model(self):
        """Each simulator has a section with the four categories, real-data steps, a comparison and the
        reasons, and every simulator page links to its own section."""
        page = ppir.path_of("-contribution-and-next-steps")
        sims = {k: s for k, s, sim in ppir.PAGES if sim}
        for lang in ("en", "sv"):
            t = json.loads((D / f"text/{lang}.json").read_text(encoding="utf-8"))
            co = t["contribution"]
            self.assertEqual([m["key"] for m in co["models"]], list(sims))
            sfx = "_sv" if lang == "sv" else ""
            html = read(f"{page}{sfx}.html")
            for m in co["models"]:
                anchor = "model-" + m["key"].replace("_", "-")
                sec = html.split(f'id="{anchor}"', 1)[1].split("</section>", 1)[0]
                for field in ("established", "synthetic", "not_yet", "never", "real_data", "weaker"):
                    self.assertTrue(m[field], (lang, m["key"], field))
                    self.assertIn(escape(co["labels"][field], quote=True), sec, (lang, m["key"], field))
                    for item in m[field]:
                        self.assertIn(escape(item, quote=True), sec, (lang, m["key"], field))
                self.assertGreaterEqual(len(m["compare"]), 3, (lang, m["key"]))
                for row in m["compare"]:
                    self.assertEqual(len(row), 3)
                    self.assertIn(escape(row[2], quote=True), sec)
                for claim, reason in m["contributes"]:
                    self.assertTrue(claim and reason)
                    self.assertIn(escape(reason, quote=True), sec)
                self.assertEqual(len(m["summary"]), 3)
                sim_html = read(f"{ppir.path_of(sims[m['key']])}{sfx}.html")
                self.assertIn(f'{page.split("/")[-1]}{sfx}.html#{anchor}"', sim_html, (lang, m["key"]))
            for sid in ("how-to-read", "summary", "common", "research-path", "reproduce"):
                self.assertIn(f'id="{sid}"', html, (lang, sid))

    def test_glossary_explains_terms_on_every_page(self):
        """The glossary page lists every term in both languages, every other page explains the terms it uses,
        and every term is used somewhere in the entrance."""
        gpage = ppir.path_of("-glossary")
        en = json.loads((D / "text/en.json").read_text(encoding="utf-8"))["glossary"]["terms"]
        sv = json.loads((D / "text/sv.json").read_text(encoding="utf-8"))["glossary"]["terms"]
        self.assertEqual([x["id"] for x in en], [x["id"] for x in sv])
        self.assertEqual(len({x["id"] for x in en}), len(en))
        for lang, terms in (("en", en), ("sv", sv)):
            sfx = "_sv" if lang == "sv" else ""
            html = read(f"{gpage}{sfx}.html")
            for term in terms:
                self.assertTrue(term["text"] and term["match"], (lang, term["id"]))
                self.assertIn(f'id="term-{term["id"]}"', html)
                self.assertIn(escape(term["text"], quote=True), html)
            used = set()
            for p in PAGES:
                if p == gpage:
                    continue
                page = read(f"{p}{sfx}.html")
                self.assertIn('id="terms"', page, p + sfx)
                box = page.split('id="terms"', 1)[1].split("</section>", 1)[0]
                for term in terms:
                    if escape(term["text"], quote=True) in box:
                        used.add(term["id"])
            self.assertEqual(used, {x["id"] for x in terms}, f"{lang}: terms used on no page")
        for p in PAGES:
            if "C2026" in ppir.Hub._visible(read(f"{p}_sv.html").split('id="terms"', 1)[0]):
                self.assertIn("FSRI:s beteckning för fallet Sverige", read(f"{p}_sv.html"), p)

    def test_development_page_has_a_plan_for_every_model(self):
        page = ppir.path_of("-model-development")
        sims = [(k, s) for k, s, sim in ppir.PAGES if sim]
        for lang in ("en", "sv"):
            t = json.loads((D / f"text/{lang}.json").read_text(encoding="utf-8"))
            dv = t["development"]
            sfx = "_sv" if lang == "sv" else ""
            html = read(f"{page}{sfx}.html")
            self.assertEqual(sorted(dv["plan"]), sorted(k for k, _s in sims))
            for key, suffix in sims:
                anchor = "plan-" + key.replace("_", "-")
                self.assertIn(f'id="{anchor}"', html)
                self.assertGreaterEqual(len(dv["plan"][key]), 3)
                for what, why, test in dv["plan"][key]:
                    self.assertTrue(what and why and test)
                    self.assertIn(escape(test, quote=True), html)
                self.assertIn(f'{page.split("/")[-1]}{sfx}.html#{anchor}"', read(f"{ppir.path_of(suffix)}{sfx}.html"))
            for sid in ("ongoing", "puzzle", "plan", "method", "contribute"):
                self.assertIn(f'id="{sid}"', html)

    def test_card_sits_inside_capacityshift_on_the_preview_lab_page(self):
        html = read("laboratory/index.html")
        self.assertEqual(html.count('id="ppir-hub-card"'), 1)
        art = re.search(r'<article[^>]*id="fsri-lab-capacityshift"[^>]*>(.*?)</article>', html, re.S)
        self.assertIsNotNone(art, "CapacityShift card")
        self.assertIn('id="ppir-hub-card"', art.group(1))

    def test_no_internal_links_or_paths_in_the_built_site(self):
        bad = re.compile(r"drive\.google|docs\.google|onedrive|1drv\.ms|00_Styrning|C:/Users|C:\\\\Users|sharepoint", re.I)
        for f in list(SITE.rglob("*.html")) + list(SITE.rglob("lab-ppir*")):
            if ppir.SLUG in f.name or f.name.startswith("lab-ppir") or f.name.startswith("index"):
                self.assertIsNone(bad.search(f.read_text(encoding="utf-8")), f.name)
        for f in D.rglob("*"):
            if f.is_file() and f.suffix in (".json", ".md", ".py", ".jsonl"):
                self.assertIsNone(bad.search(f.read_text(encoding="utf-8")), str(f))

    def test_israel_case_keeps_levels_apart(self):
        for lang in ("en", "sv"):
            t = json.loads((D / f"text/{lang}.json").read_text(encoding="utf-8"))
            il = next(c for c in t["cases"] if c["case_id"] == "PROVISIONAL-IL-POWER-2026")
            self.assertGreaterEqual(len(il["rules"]), 3)


class Governance(unittest.TestCase):
    def doc(self):
        return json.loads((D / "governance/status.json").read_text(encoding="utf-8"))

    def test_committed_status(self):
        s = SM.current()
        self.assertEqual(s["scientific"], "CONCEPT")
        # FSRI-B42 (owner decision 2026-12-10): the publication axis is approved, for the page Mandat och makt only
        self.assertEqual(s["publication"], "APPROVED_FOR_PUBLICATION")
        self.assertEqual([h["approval"]["reference"] for h in self.doc()["history"] if h["axis"] == "publication"], ["FSRI-B42"])
        self.assertEqual(set(ppir.PRODUCTION_PAGES), {k for k, _s, _x in ppir.PAGES})  # FSRI-B43
        self.assertEqual(s["evidence"], "NO_VERIFIED_EVIDENCE")

    def test_status_negative_transitions(self):
        base = self.doc()
        ok_ev = ["tools/fsri_engine/ppir.py"]
        cases = [
            {"axis": "scientific", "from": "CONCEPT", "to": "EXPERIMENTAL", "evidence": ok_ev},  # no approval
            {"axis": "scientific", "from": "CONCEPT", "to": "RESEARCH_VALIDATED", "evidence": ok_ev,
             "approval": {"approved_by": "Thomas Hedlund Leijon", "reference": "FSRI-B39"}},  # skips a level
            {"axis": "scientific", "from": "CONCEPT", "to": "EXPERIMENTAL", "evidence": ok_ev,
             "approval": {"approved_by": "Thomas Hedlund Leijon", "reference": "FSRI-B39", "recorded_by": "Claude Code"}},
            {"axis": "publication", "from": "OWNER_REVIEW", "to": "APPROVED_FOR_PUBLICATION", "evidence": ok_ev,
             "approval": {"approved_by": "someone else", "reference": "FSRI-B39"}},
            {"axis": "software", "from": "IMPLEMENTED", "to": "VERIFIED_IN_PREVIEW", "evidence": []},
            {"axis": "software", "from": "IMPLEMENTED", "to": "VERIFIED_IN_PREVIEW", "evidence": ["no/such/file"]},
            {"axis": "software", "from": "IMPLEMENTED", "to": "VERIFIED_IN_PREVIEW", "evidence": ["../outside"]},
            {"axis": "evidence", "from": "NO_VERIFIED_EVIDENCE", "to": "SOME_VERIFIED", "evidence": ok_ev},
            {"axis": "software", "from": "NOT_STARTED", "to": "IN_DEVELOPMENT", "evidence": ok_ev},  # wrong start
        ]
        for tr in cases:
            d = copy.deepcopy(base)
            d["history"].append(dict(tr, seq=len(d["history"]) + 1, date="2026-12-09", by="test"))
            with self.assertRaises(SM.StatusError, msg=repr(tr)):
                SM.replay(d)
        d = copy.deepcopy(base)
        d["history"][0]["seq"] = 5
        with self.assertRaises(SM.StatusError):
            SM.replay(d)

    def test_gates_negative_cases(self):
        gates = json.loads((D / "governance/gates.json").read_text(encoding="utf-8"))
        states = {g["gate"]: g["status"] for g in GT.evaluate()}
        self.assertEqual(states["PPIR-E"] in ("NOT_MET", "AWAITING_APPROVAL", "BLOCKED"), True)
        crit = {c["id"]: c for g in GT.evaluate() for c in g["criteria"]}
        self.assertEqual(crit["PPIR-D.3"]["status"], "PASS")
        for mutate in (
                lambda c: c.update(status="PASS", evidence=[]) if c["kind"] == "evidence" else None,
                lambda c: c.update(status="PASS", evidence=["no/such/file"]) if c["kind"] == "evidence" else None,
                lambda c: c.update(status="PASS", evidence=["README.md"]) if c["kind"] == "approval" else None,
                lambda c: c.update(status="NOT_MET") if c["kind"] == "approval" else None,
                lambda c: c.update(status="NOT_MET") if c["kind"] == "result" else None):
            d = copy.deepcopy(gates)
            for g in d["gates"]:
                for c in g["criteria"]:
                    mutate(c)
            with self.assertRaises(GT.GateError):
                GT.evaluate(d)

    def test_parameter_recovery_result_is_current_and_protocol_unchanged(self):
        r = subprocess.run([sys.executable, "-I", str(D / "parameter-recovery/run.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        res = json.loads((D / "parameter-recovery/results.json").read_text(encoding="utf-8"))
        self.assertEqual(res["gate_verdict"], "PASS")
        self.assertEqual(res["classification"], "SYNTHETIC_STRESS_TEST")
        proto = (D / "parameter-recovery/protocol.json").read_bytes()
        self.assertEqual(res["protocol_sha256"], hashlib.sha256(proto).hexdigest(), "protocol changed after the run")


class Register(unittest.TestCase):
    def setUp(self):
        self.recs = R.load()

    def test_module_hypotheses(self):
        state = R.validate(self.recs)
        mh = [r for r in self.recs if r["kind"] == "module_hypothesis"]
        self.assertEqual([r["hypothesis_id"] for r in mh], [f"PPIR-H{i}" for i in range(1, 7)])
        for r in mh:
            self.assertEqual(r["design"], "EXPLORATORY")
            self.assertEqual(state["hypotheses"][r["hypothesis_id"]], "PROPOSED")
        self.assertEqual(state["cases"], ["C2026", "PROVISIONAL-IL-POWER-2026"])

    def test_confirmatory_needs_preregistration(self):
        h = copy.deepcopy(next(r for r in self.recs if r["kind"] == "module_hypothesis"))
        for k in ("seq", "prev", "sha256"):
            h.pop(k)
        h["hypothesis_id"] = "PPIR-HX"
        with self.assertRaises(R.RegisterError):
            R.append(self.recs, dict(h, design="CONFIRMATORY"))
        with self.assertRaises(R.RegisterError):
            R.append(self.recs, dict(h, cases=["NO-SUCH-CASE"]))

    def test_evidence_fields(self):
        claim = copy.deepcopy(next(r for r in self.recs if r["kind"] == "claim"))
        for k in ("seq", "prev", "sha256"):
            claim.pop(k)
        claim["evidence_status"] = claim["evidence_status"]
        for bad in ({"source_url": "https://drive.google.com/x"}, {"source_url": "http://example.org"},
                    {"retrieval_date": "9 Dec 2026"}, {"document_sha256": "abc"}, {"public_visibility": "SECRET"},
                    {"supersedes": "0" * 64}):
            with self.assertRaises(R.RegisterError, msg=repr(bad)):
                R.append(self.recs, dict(claim, **bad))

    def test_edited_history_is_detected(self):
        recs = copy.deepcopy(self.recs)
        recs[-1]["status"] = "SUPPORTED"
        with self.assertRaises(R.RegisterError):
            R.validate(recs)


# Registry files the owner-mandated automated flows (FSRI-B22) and the VS-WORLD lock chain may change on any
# branch. Their own guards are record_flow_approvals.py, test_flow_approvals.py and the production gate.
FLOW_REGISTRY_FILES = ("website/registry/forecasts.json", "website/registry/sync_state.json")
LAB_TOOLS = {"FSRI-TOOL-POWER-INDEX", "FSRI-TOOL-CONFLICT-FEEDBACK", "FSRI-TOOL-TWO-STAGE"}  # FSRI-B49
FLOW_APPROVAL_FLOWS = ("vsworld-locked-forecasts", "metadata-reconciliation")


def _flow_record(x):
    return x.get("kind") == "AUTOMATED_FLOW" and x.get("flow") in FLOW_APPROVAL_FLOWS


class Unchanged(unittest.TestCase):
    def test_registries_and_frozen_sample_untouched(self):
        def changed(paths):
            r = subprocess.run(["git", "-C", str(ROOT), "diff", "--name-only", "origin/main", "--", *paths],
                               capture_output=True, text=True)
            if r.returncode != 0:
                self.skipTest("origin/main is not available")
            return r.stdout.split()
        self.assertEqual([p for p in changed(["website/registry", "website/text", "lab/capacityshift-cases/c2026",
                                              "lab/power-index", "lab/conflict-feedback", "website/assets/fsri.css",
                                              "website/assets/lab-power-index.js", "website/assets/lab-conflict-feedback.js"])
                          if p not in ("website/registry/tools.json", "website/registry/approvals.json",
                                       "website/registry/site.json") + FLOW_REGISTRY_FILES], [])
        # The proof-first page permits only the sources declared for that module.
        site_rel = "website/registry/site.json"
        if site_rel in changed([site_rel]):
            from fsri_engine import water_staircase_proof as proof
            from urllib.parse import urlsplit
            previous = json.loads(subprocess.check_output(
                ["git", "-C", str(ROOT), "show", f"origin/main:{site_rel}"], text=True))
            current = json.loads((ROOT / site_rel).read_text(encoding="utf-8"))
            sources = json.loads((proof.DIRECTORY / "module.json").read_text(encoding="utf-8"))["sources"]
            additions = [{"host": urlsplit(s["url"]).hostname, "path_prefix": urlsplit(s["url"]).path}
                         for s in sources]
            current["external_allowlist"] = [rule for rule in current["external_allowlist"]
                                              if rule not in additions]
            previous["external_allowlist"] = [rule for rule in previous["external_allowlist"]
                                               if rule not in additions]
            self.assertEqual(current, previous)
        # Only owner approvals of the PPIR production pages, the proof-first tool, the AI cyber resilience lab
        # the interface texts (FSRI-UI-*) the three lab tools of FSRI-B49 or the module page texts of FSRI-B53 may differ.
        r = subprocess.run(["git", "-C", str(ROOT), "show", "origin/main:website/registry/approvals.json"],
                           capture_output=True, text=True, encoding="utf-8")
        if r.returncode == 0:
            from fsri_engine import acr, nvc, policy, water_staircase_proof as proof
            interface = set(policy.INTERFACE_IDS.values())
            ours = set(ppir.PRODUCTION_PAGES.values()) | {proof.TOOL, acr.TOOL, nvc.TOOL} | interface | LAB_TOOLS | {"FSRI-REG-LAB-PAGES"}
            old = json.loads(r.stdout)["approvals"]
            new = json.loads((ROOT / "website/registry/approvals.json").read_text(encoding="utf-8"))["approvals"]
            # Automated flow records (FSRI-B22) may be added, never removed or changed.
            self.assertEqual([x for x in old if _flow_record(x) and x not in new], [])
            # Interface approvals may be added, never removed or changed.
            self.assertEqual([x for x in old if x["entry_id"] in interface and x not in new], [])
            self.assertEqual([x for x in new if x["entry_id"] not in ours and not _flow_record(x)],
                             [x for x in old if x["entry_id"] not in ours and not _flow_record(x)])
            for x in new:
                if x["entry_id"] in ours:
                    self.assertEqual((x["approved_by"], x["kind"]), ("Thomas Hedlund Leijon", "OWNER_DECISION"))
        # tools.json: PPIR production entries and the new proof-first tool may differ.
        r = subprocess.run(["git", "-C", str(ROOT), "show", "origin/main:website/registry/tools.json"],
                           capture_output=True, text=True, encoding="utf-8")
        if r.returncode == 0:
            ours = set(ppir.PRODUCTION_PAGES.values())
            from fsri_engine import water_staircase_proof as proof
            ours.add(proof.TOOL)
            from fsri_engine import acr  # FS-ACR-01: one added entry, checked in test_acr.py
            ours.add(acr.TOOL)
            from fsri_engine import nvc  # FS-NVC-01: one added entry, checked in test_nvc.py
            ours.add(nvc.TOOL)
            # FSRI-B49: for the three lab tools only the publication status may differ.
            def without_status(entries):
                return [{k: v for k, v in e.items() if k != "publication_status"} for e in entries if e["id"] in LAB_TOOLS]
            current = json.loads((ROOT / "website/registry/tools.json").read_text(encoding="utf-8"))["entries"]
            self.assertEqual(without_status(current), without_status(json.loads(r.stdout)["entries"]))
            ours |= LAB_TOOLS
            old = [e for e in json.loads(r.stdout)["entries"] if e["id"] not in ours]
            new = json.loads((ROOT / "website/registry/tools.json").read_text(encoding="utf-8"))
            self.assertEqual([e for e in new["entries"] if e["id"] not in ours], old)
            self.assertEqual({k: v for k, v in new.items() if k != "entries"},
                             {k: v for k, v in json.loads(r.stdout).items() if k != "entries"})

    def test_register_only_grows(self):
        r = subprocess.run(["git", "-C", str(ROOT), "show", "origin/main:lab/capacityshift-cases/register.jsonl"],
                           capture_output=True, text=True, encoding="utf-8")
        if r.returncode != 0:
            self.skipTest("origin/main is not available")
        old = r.stdout
        new = (ROOT / "lab/capacityshift-cases/register.jsonl").read_text(encoding="utf-8")
        self.assertTrue(new.startswith(old), "the register is append-only")


if __name__ == "__main__":
    unittest.main()
