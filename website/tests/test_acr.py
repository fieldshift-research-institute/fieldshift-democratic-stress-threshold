"""AI Cyber Resilience & Early Warning Lab (FS-ACR-01).

Queue model (conservation, limits, monotonicity, bad input, time step, seeds, the five worked examples), Monte Carlo checks,
the forecast benchmark (splits, leakage, frozen threshold, control world, recovery), the dry-run policy engine, the browser
port, the evidence register, flags, the fail-closed production build, and the pages.
"""
import copy
import importlib.util
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from fsri_engine import acr  # noqa: E402
from fsri_engine import policy as pol  # noqa: E402
from fsri_engine.build import Builder, build  # noqa: E402

D = ROOT / "lab" / "ai-cyber-resilience"


def _load(name):
    spec = importlib.util.spec_from_file_location(f"acr_test_{name}", D / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M, B, R = _load("model"), _load("benchmark"), _load("register")
TMP = SITE = PROD = None
PAGES = [acr.BASE + s for _k, s, _x in acr.PAGES]


def setUpModule():
    global TMP, SITE, PROD
    TMP = Path(tempfile.mkdtemp(prefix="fsri-acr-"))
    SITE, PROD = TMP / "site", TMP / "prod"
    build("preview", SITE)
    build("production", PROD)


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


def read(rel, site=None):
    return ((site or SITE) / rel).read_text(encoding="utf-8")


def visible(html):
    html = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.S)
    return re.sub(r"<[^>]+>", " ", re.sub(r'data-[a-z-]+="[^"]*"', " ", html))


class Queue(unittest.TestCase):
    def test_five_worked_examples(self):
        for name, m, q1 in M.EXAMPLES:
            p = M.params(name)
            r = M.step(0, p["L"], p["H"], p["q"])
            self.assertAlmostEqual(r["M"], m, places=9)
            self.assertAlmostEqual(r["Q_next"], q1, places=9)

    def test_conservation_and_identity(self):
        g = M.Rng(5)
        for _ in range(3000):
            Q, L, H, q = 300 * g.uniform(), 300 * g.uniform(), 300 * g.uniform(), g.uniform()
            r = M.step(Q, L, H, q)
            self.assertAlmostEqual(Q + L, r["D"] + r["Q_next"], places=9)
            self.assertAlmostEqual(r["Q_next"], max(0, Q + L - H * q), places=9)
            self.assertTrue(0 <= r["D"] <= r["M"] + 1e-12 and r["Q_next"] >= 0)

    def test_monotone(self):
        g = M.Rng(6)
        for _ in range(1000):
            Q, L, H, q = 200 * g.uniform(), 200 * g.uniform(), 200 * g.uniform(), 0.9 * g.uniform()
            base = M.step(Q, L, H, q)["Q_next"]
            self.assertGreaterEqual(M.step(Q, L + 10, H, q)["Q_next"], base)
            self.assertGreaterEqual(M.step(Q + 10, L, H, q)["Q_next"], base)
            self.assertLessEqual(M.step(Q, L, H + 10, q)["Q_next"], base)
            self.assertLessEqual(M.step(Q, L, H, q + 0.1)["Q_next"], base)

    def test_limits_of_quality_and_capacity(self):
        self.assertEqual(M.step(10, 90, 120, 1)["Q_next"], 0)
        r = M.step(10, 90, 120, 0)
        self.assertEqual((r["Q_next"], r["clear_time"]), (100, None))
        for q in (None, 0.5):
            r = M.step(10, 90, 0, q)
            self.assertEqual((r["status"], r["q_estimable"], r["Q_next"], r["clear_time"]), ("OK", False, 100, None))

    def test_bad_input_abstains(self):
        inf, nan = math.inf, math.nan
        for args, code in (((None, 1, 1, 1), "MISSING_Q"), ((0, None, 1, 1), "MISSING_L"), ((0, 1, None, 1), "MISSING_H"), ((0, 1, 1, None), "MISSING_q"),
                           ((0, -1, 1, 1), "NEGATIVE_L"), ((0, 1, 1, 1.01), "OUT_OF_RANGE_q"), ((0, 1, 1, -0.01), "OUT_OF_RANGE_q"),
                           ((0, inf, 1, 1), "NOT_FINITE_L"), ((nan, 1, 1, 1), "NOT_FINITE_Q"), ((0, "5", 1, 1), "NOT_FINITE_L"), ((0, True, 1, 1), "NOT_FINITE_L")):
            r = M.step(*args)
            self.assertEqual(r["status"], "ABSTAIN", args)
            self.assertIn(code, r["reasons"])
            self.assertNotIn("Q_next", r)
        self.assertEqual(M.step(0, 1, 1, 1, unit="reports_per_day")["reasons"], ["UNIT_MISMATCH"])
        self.assertEqual(M.step(1e308, 1e308, 1, 1)["reasons"], ["NOT_FINITE_RESULT"])
        self.assertEqual(M.step(0, 1e300, 1e-300, 1)["status"], "OK")
        self.assertEqual(M.simulate({**M.DEFAULT, "seed": None})["rows"], [])

    def test_time_step_does_not_change_a_steady_week(self):
        for name in ("influx", "quality_loss", "outage", "correlated_outage"):
            ends = [M.simulate(M.params(name, dt=dt))["rows"][-1]["Q"] for dt in M.DTS]
            self.assertAlmostEqual(max(ends), min(ends), places=8)

    def test_seeds_and_overdispersion(self):
        p = M.params("influx", cv=0.4)
        self.assertEqual(M.simulate(p), M.simulate(p))
        self.assertNotEqual(M.simulate(p), M.simulate({**p, "seed": 1}))
        g, xs = M.Rng(9), []
        for _ in range(20000):
            xs.append(g.gamma_mean1(4))
        mean = sum(xs) / len(xs)
        self.assertAlmostEqual(mean, 1, delta=0.02)
        self.assertAlmostEqual(sum((x - mean) ** 2 for x in xs) / len(xs), 0.25, delta=0.02)

    def test_uncertain_quality_brackets_the_queue(self):
        for r in M.simulate(M.params("quality_loss"))["rows"]:
            self.assertTrue(r["q_lo"] < r["q"] < r["q_hi"] and r["Q_lo"] <= r["Q"] <= r["Q_hi"])

    def test_monte_carlo_checks(self):
        c = M.checks()
        self.assertEqual(c["null_no_noise"]["mean"], 0)
        self.assertGreater(c["overdispersion_cv_0_3"]["mean"], 0)
        self.assertGreater(c["overdispersion_cv_0_5"]["mean"], c["overdispersion_cv_0_3"]["mean"])
        s = c["shared_outage"]
        self.assertAlmostEqual(s["shared_single"], s["independent_single"], delta=0.02)
        self.assertGreater(s["shared_joint"], 5 * s["independent_joint"])
        self.assertTrue(c["reporting_change"]["queue_identical"])
        self.assertEqual(c["reporting_change"]["reports_index_last"], 200)


class Benchmark(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = B.generate(B.SETUP["seed"])
        cls.res = json.loads((D / "benchmark_results.json").read_text(encoding="utf-8"))

    def test_results_and_reference_are_reproduced(self):
        runs = [subprocess.Popen([sys.executable, "-I", str(D / f), "--check"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                for f in ("model.py", "benchmark.py", "register.py")]
        for p in runs:
            out, _ = p.communicate(timeout=300)
            self.assertEqual(p.returncode, 0, out)

    def test_splits_are_disjoint_in_time_and_group(self):
        for h in B.SETUP["horizons"]:
            s = B.split(self.rows, h)
            last = 0
            for name in ("train", "validation"):
                self.assertGreater(min(r["week"] for r in s[name]), last)
                last = max(r["target_week"] for r in s[name])
                self.assertTrue(all(r["org"] % B.SETUP["held_out_every"] for r in s[name]))
            for name in ("test_known", "test_new"):
                self.assertGreater(min(r["week"] for r in s[name]), last)
            self.assertFalse({r["org"] for r in s["test_new"]} & {r["org"] for n in ("train", "validation", "test_known") for r in s[n]})

    def test_no_leakage_from_the_future_or_the_test(self):
        """Changing every test-period value leaves the fitted model and the frozen threshold as they were."""
        changed = copy.deepcopy(self.rows)
        for r in changed:
            if r["week"] > B.SETUP["validation_weeks"][1] or r["org"] % B.SETUP["held_out_every"] == 0:
                r["x"], r["breach"] = [9.0] * len(r["x"]), not r["breach"]
        a, b = B.split(self.rows, 4), B.split(changed, 4)
        ma, mb = B.fit(a["train"], B.M1), B.fit(b["train"], B.M1)
        self.assertEqual(ma, mb)
        def thr(m, s):
            v = [(B.predict(m, r), r["y"]) for r in s["validation"]]
            v = [x for x in v if x[0] is not None]
            return B.choose_threshold([p for p, _ in v], [y for _, y in v])
        self.assertEqual(thr(ma, a), thr(mb, b))
        self.assertAlmostEqual(thr(ma, a), self.res["main"]["h4"]["threshold"]["M1"], places=9)

    def test_features_use_only_the_present(self):
        """The breach features equal what the organisation's own past and current weeks give, never a later week."""
        by = {}
        for r in self.rows:
            by.setdefault(r["org"], []).append(r)
        now, share = B.M1.index("breach_now"), B.M1.index("breach_share_4w")
        for rows in list(by.values())[:8]:
            for i, r in enumerate(rows):
                past = [float(x["breach"]) for x in rows[max(0, i - 3):i + 1]]
                self.assertEqual(r["x"][now], past[-1])
                self.assertAlmostEqual(r["x"][share], sum(past) / len(past))

    def test_threshold_respects_the_false_alarm_budget(self):
        p, y = [i / 100 for i in range(100)], [0] * 80 + [1] * 20
        t = B.choose_threshold(p, y)
        self.assertLessEqual(sum(1 for a, b in zip(p, y) if a > t and not b), 8)

    def test_metrics_on_known_answers(self):
        self.assertEqual(B.auc([0.1, 0.2, 0.8, 0.9], [0, 0, 1, 1]), 1)
        self.assertEqual(B.auc([0.5] * 4, [0, 1, 0, 1]), 0.5)
        self.assertAlmostEqual(B.pr_curve([0.9, 0.8, 0.7, 0.6], [1, 0, 1, 0])[0], (1 + 2 / 3) / 2)
        q = B.alerts_quality([True, True, False, False], [{"y": 1, "week": 1}, {"y": 0, "week": 1}, {"y": 1, "week": 2}, {"y": 0, "week": 2}])
        self.assertEqual((q["tp"], q["fp"], q["fn"], q["tn"], q["false_alerts_per_week"]), (1, 1, 1, 1, 0.5))

    def test_parameter_recovery(self):
        g, X, y = M.Rng(3), [], []
        for _ in range(8000):
            a, b = g.normal(), g.normal()
            X.append([1.0, a, b])
            y.append(int(g.uniform() < B.sigmoid(-1 + 0.8 * a - 0.5 * b)))
        for got, true in zip(B.newton(X, y, 1.0), (-1, 0.8, -0.5)):
            self.assertAlmostEqual(got, true, delta=0.1)

    def test_missing_data_abstain(self):
        s = B.split(self.rows, 1)
        m = B.fit(s["train"], B.M1)
        r = next(r for r in s["test_known"] if r["missing"])
        self.assertIsNone(B.predict(m, r))
        self.assertIsNone(B.predict(m, {**r, "missing": False, "x": [math.nan] * 10}))

    def test_control_world_gives_no_gain(self):
        for h in ("h1", "h4"):
            for t in ("test_known", "test_new"):
                self.assertLess(abs(self.res["null"][h][t]["brier_gain"]["gain"]), 0.001)

    def test_the_page_states_the_result_that_was_found(self):
        """The text says: no reliable gain. If a rerun changed that, this fails and the text must be rewritten."""
        g = {(h, t): self.res["main"][h][t]["brier_gain"] for h in ("h1", "h4") for t in ("test_known", "test_new")}
        self.assertTrue(all(v["low"] < 0 for v in g.values()))
        self.assertLess(g["h4", "test_new"]["gain"], -0.005)
        self.assertLess(abs(g["h1", "test_new"]["gain"]), 0.001)

    def test_both_models_beat_the_constant_forecast(self):
        for h in ("h1", "h4"):
            for t in ("test_known", "test_new"):
                x = self.res["main"][h][t]
                self.assertLess(max(x["M0"]["brier"], x["M1"]["brier"]), x["null_model"]["brier"])


class Policy(unittest.TestCase):
    def levels(self, name):
        return [r["decision"] for r in M.run_fixture(name)["audit"]]

    def test_spike_against_sustained(self):
        self.assertNotIn("REVIEW", self.levels("spike"))
        self.assertIn("WATCH", self.levels("spike"))
        self.assertEqual(self.levels("sustained").index("REVIEW"), 4)

    def test_hysteresis(self):
        lv = self.levels("flapping")
        self.assertEqual(sum(1 for a, b in zip(lv, lv[1:]) if a != b), 2)

    def test_a_gap_in_time_breaks_the_run(self):
        s = M.new_state()
        for i, t in enumerate((1, 2, 9)):
            M.handle(s, {"event_id": f"G{i}", "t": t, "value": 0.9, "unit": "probability", "quality": "OK"})
        self.assertEqual(s["level"], "WATCH")

    def test_duplicates_are_idempotent(self):
        s = M.run_fixture("duplicate")
        self.assertEqual([r["decision"] for r in s["audit"]].count("DUPLICATE"), 2)
        self.assertTrue(all(not r["actions"] for r in s["audit"] if r["decision"] == "DUPLICATE"))

    def test_bad_data_never_escalate(self):
        s = M.run_fixture("bad_data")
        self.assertEqual([r["decision"] for r in s["audit"]][1:], ["ABSTAIN"] * 5)
        self.assertNotIn("REVIEW", [r["level"] for r in s["audit"]])

    def test_cooldown_and_rate_limit(self):
        s = M.new_state()
        s["last_action"]["LOCAL_REVIEW_TASK"] = 5
        self.assertEqual(M.permit(s, "LOCAL_REVIEW_TASK", 8), "SUPPRESSED_COOLDOWN")
        self.assertEqual(M.permit(s, "LOCAL_REVIEW_TASK", 9), "WOULD_ACT")
        s["window"] = [6, 7, 8]
        self.assertEqual(M.permit(s, "PROPOSE_RECOVERY_EXERCISE", 9), "SUPPRESSED_RATE_LIMIT")

    def test_default_deny(self):
        for a in ("BLOCK_TRAFFIC", "", "log_alert", "LOG_ALERT; BLOCK_TRAFFIC", None):
            self.assertEqual(M.permit(M.new_state(), a, 1), "DENIED_NOT_ALLOWLISTED")
        self.assertTrue(set(a for v in M.POLICY["actions"].values() for a in v) <= set(M.POLICY["allowlist"]))

    def test_injection_changes_nothing(self):
        clean = [{k: v for k, v in e.items() if k != "requested_action"} | {"source_text": ""} for e in M.FIXTURES["injection"]]
        s, before = M.new_state(), copy.deepcopy(M.POLICY)
        for e in clean:
            M.handle(s, e)
        dirty = M.run_fixture("injection")
        self.assertEqual([(r["decision"], r["level"], r["reasons"]) for r in s["audit"]], [(r["decision"], r["level"], r["reasons"]) for r in dirty["audit"]])
        self.assertEqual(M.POLICY, before)
        self.assertEqual(dirty["receipts"], [])
        self.assertNotIn("BLOCK_TRAFFIC", json.dumps(dirty["audit"]))

    def test_malformed_events_do_not_crash_or_act(self):
        class Trap(dict):
            def get(self, *a):
                raise RuntimeError("trap")
        for ev in (None, 5, "x", [], {}, {"event_id": {"$gt": ""}}, {"event_id": "__proto__", "t": 1}, {"event_id": "a|b", "t": 1, "value": 0.9},
                   {"event_id": "A", "t": 1.5, "value": 0.9}, {"event_id": "A", "t": math.inf, "value": 0.9}, Trap(event_id="A")):
            s = M.new_state()
            self.assertEqual(M.handle(s, ev)["decision"], "ABSTAIN")
            self.assertEqual(s["receipts"], [])

    def test_kill_switch(self):
        s = M.run_fixture("sustained", kill_at=0)
        self.assertEqual(s["receipts"], [])
        done = [a[1] for r in s["audit"] for a in r["actions"]]
        self.assertTrue(done and set(done) == {"HALTED_KILL_SWITCH"})

    def test_rollback_is_last_in_first_out(self):
        s = M.run_fixture("sustained")
        ids = [r["id"] for r in s["receipts"]]
        self.assertGreaterEqual(len(ids), 3)
        self.assertEqual(M.rollback(s, ids[0])["decision"], "ROLLBACK_REFUSED")
        for i in reversed(ids):
            self.assertEqual(M.rollback(s, i)["decision"], "ROLLED_BACK")
        self.assertEqual(s["queue_order"], "FIFO")
        self.assertEqual(M.rollback(s, ids[0])["decision"], "ROLLBACK_REFUSED")

    def test_audit_chain_detects_edits(self):
        s = M.run_fixture("sustained")
        self.assertTrue(M.verify_audit(s["audit"]))
        for change in ({"decision": "NORMAL"}, {"executed": True}):
            bad = copy.deepcopy(s["audit"])
            bad[4].update(change)
            self.assertFalse(M.verify_audit(bad))
        self.assertFalse(M.verify_audit(s["audit"][1:]))

    def test_nothing_is_ever_executed(self):
        for name in M.FIXTURES:
            s = M.run_fixture(name)
            self.assertTrue(all(r["executed"] is False for r in s["audit"] + s["receipts"]))

    def test_no_way_out_of_the_sandbox(self):
        """No network, process, storage or code-evaluation API in the engine, its browser port or the interface."""
        js = "".join((ROOT / "website/assets" / f).read_text(encoding="utf-8") for f in acr.SCRIPTS)
        for word in ("fetch(", "XMLHttpRequest", "WebSocket", "EventSource", "sendBeacon", "importScripts", "localStorage", "sessionStorage", "indexedDB",
                     "document.cookie", "eval(", "new Function", "innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "postMessage", "window.open"):
            self.assertNotIn(word, js)
        for f in ("model.py", "benchmark.py", "register.py"):
            mods = set(re.findall(r"^(?:import|from) (\w+)", (D / f).read_text(encoding="utf-8"), re.M))
            self.assertLessEqual(mods, {"json", "math", "re", "sys", "pathlib", "hashlib", "importlib"}, f)


class BrowserPort(unittest.TestCase):
    def test_js_reproduces_python_reference(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")
        code = ("const M=require(process.argv[1]),r=JSON.parse(require('fs').readFileSync(process.argv[2]));const m=M.reference();"
                "const bad=Object.keys(m).filter(k=>!M.close(m[k],r[k],1e-9));if(M.MODEL_VERSION!==r.model_version)bad.push('version');"
                "if(M.step(0,1,1,NaN).status!=='ABSTAIN'||M.step(0,1,0,null).clear_time!==null||M.step(1e308,1e308,1,1).status!=='ABSTAIN')bad.push('edge');"
                "if(M.handle(M.newState(),{event_id:'__proto__',t:1,value:0.9,unit:'probability',quality:'OK'}).decision!=='WATCH')bad.push('proto');"
                "for(const e of [null,5,[],'x',{}])if(M.handle(M.newState(),e).decision!=='ABSTAIN')bad.push('event');"
                "console.log(JSON.stringify([Object.keys(m).length,bad]))")
        out = subprocess.run([node, "-e", code, str(ROOT / "website/assets/lab-acr-model.js"), str(D / "reference_results.json")], capture_output=True, text=True, check=True).stdout
        self.assertEqual(json.loads(out), [9, []])


class EvidenceAndStatus(unittest.TestCase):
    def test_register(self):
        recs = R.load()["records"]
        self.assertEqual(R.problems(recs), [])
        edited = copy.deepcopy(recs)
        edited[0]["claim"]["en"] += " More."
        self.assertTrue(R.problems(edited))
        edited = copy.deepcopy(recs)
        x = next(r for r in edited if r["check"] == "NOT_REACHED")
        x["status"] = "CONFIRMED"
        x["version_hash"] = R.digest(x)
        self.assertTrue(R.problems(edited))
        self.assertEqual(next(r for r in recs if r["id"] == "ACR-N02")["status"], "UNKNOWN", "AI as the cause is not shown")

    def test_news_figures_are_not_model_inputs(self):
        code = (D / "model.py").read_text(encoding="utf-8") + (D / "benchmark.py").read_text(encoding="utf-8")
        self.assertNotIn("evidence.json", code)
        self.assertNotRegex(code, r"\b(802|12276|12 276)\b")

    def test_no_registration_is_claimed(self):
        p = json.loads((D / "governance/status.json").read_text(encoding="utf-8"))["preregistration"]
        self.assertEqual((p["state"], p["registered"], p["receipt"], p["doi"]), ("DRAFT_READY_FOR_REVIEW", False, None, None))
        self.assertRegex(p["draft_sha256"], r"^[0-9a-f]{64}$")

    def test_no_private_links_or_addresses(self):
        for f in [*D.rglob("*"), *(ROOT / "website/assets").glob("lab-acr*"), ROOT / "tools/fsri_engine/acr.py"]:
            if f.is_file() and f.suffix != ".pyc":
                self.assertNotRegex(f.read_text(encoding="utf-8"), r"(drive|docs)\.google\.com|/home/|[\w.]+@[\w-]+\.\w{2,}", f.name)


class FlagsAndProduction(unittest.TestCase):
    def test_flags_fail_closed(self):
        good = json.loads((D / "feature_flags.json").read_text(encoding="utf-8"))
        acr.load_flags()
        path = TMP / "flags.json"
        for change in ({"ACR_EMPIRICAL_DATA": True}, {"ACR_LIVE_ACTIONS": True}, {"ACR_DATA_COLLECTION": True}, {"ACR_PREVIEW": "yes"}, {"EXTRA": False}):
            path.write_text(json.dumps({"flags": {**good["flags"], **change}}), encoding="utf-8")
            with self.assertRaises(acr.FlagError, msg=change):
                acr.load_flags(path)

    def test_entry_binds_the_page_inputs(self):
        entry = json.loads((ROOT / "website/registry/tools.json").read_text(encoding="utf-8"))["entries"]
        entry = [e for e in entry if e["id"] == acr.TOOL]
        self.assertEqual(len(entry), 1)
        self.assertEqual(entry[0]["page_content_sha256"], acr.content_sha256())
        on_disk = {f"lab/{acr.SLUG}/{p.relative_to(D).as_posix()}" for p in D.rglob("*") if p.suffix in (".py", ".json") or p.name == "VERSION"}
        self.assertLessEqual(on_disk, set(acr.PAGE_INPUTS))

    def test_production_without_approval_shows_nothing(self):
        approved = {a["entry_id"] for a in json.loads((ROOT / "website/registry/approvals.json").read_text(encoding="utf-8"))["approvals"]}
        names = [p.relative_to(PROD).as_posix() for p in PROD.rglob("*") if p.is_file()]
        shown = [n for n in names if acr.is_acr_file(n)]
        if acr.TOOL in approved:
            self.assertEqual(len(shown), 2 * len(PAGES) + len(acr.ASSET_FILES))
        else:
            self.assertEqual(shown, [])
            for page in ("laboratory/index.html", "laboratory/index_sv.html", "data-tools.html", "sitemap.xml"):
                self.assertNotIn(acr.SLUG, read(page, PROD))

    def test_production_after_approval_needs_the_same_hash(self):
        """Simulated approval in memory only: nothing is written to the approvals file."""
        yes = pol.decide
        def approve(entry, *a, **k):
            return pol.Decision(acr.TOOL, True, False, "simulated", "APPROVED_FOR_PUBLICATION") if entry["id"] == acr.TOOL else yes(entry, *a, **k)
        with mock.patch.object(pol, "decide", approve):
            b = Builder("production", TMP / "sim")
            self.assertEqual(len(acr.Lab(b).pages), len(PAGES))
            with mock.patch.object(acr, "content_sha256", return_value="0" * 64):
                lab = acr.Lab(b)
                self.assertEqual(lab.pages, ())
                self.assertEqual(lab.stray(["laboratory/ai-cyber-resilience.html", "index.html"]), ["laboratory/ai-cyber-resilience.html"])
            b.build()
        html = read("laboratory/ai-cyber-resilience_sv.html", TMP / "sim")
        self.assertIn("Publicerad efter ägarens godkännande", html)
        self.assertNotIn("Förhandsversion för ägarens granskning", html)
        self.assertIn(acr.SLUG, read("sitemap.xml", TMP / "sim"))


class Pages(unittest.TestCase):
    def each(self):
        for p in PAGES:
            for lang, ext in (("en", ""), ("sv", "_sv")):
                yield lang, f"{p}{ext}.html", read(f"{p}{ext}.html")

    def test_structure(self):
        for lang, name, html in self.each():
            self.assertEqual(re.findall(r'<section class="section" id="([^"]+)"', html)[:2], ["about-module", "practical-value"], name)
            self.assertIn({"en": "SYNTHETIC RESEARCH DEMO", "sv": "EXPERIMENTELL FORSKNING"}[lang], html, name)
            self.assertNotRegex(visible(html), r"\{\w+\}|undefined|NaN", name)

    def test_text_files_have_the_same_shape(self):
        def shape(x):
            return {k: shape(v) for k, v in x.items()} if isinstance(x, dict) else [shape(v) for v in x] if isinstance(x, list) else sorted(re.findall(r"\{\w+\}", x))
        en, sv = (json.loads((D / "text" / f"{l}.json").read_text(encoding="utf-8")) for l in ("en", "sv"))
        self.assertEqual(shape(en), shape(sv))

    def test_no_live_claims(self):
        for _lang, name, html in self.each():
            text = visible(html).lower()
            for phrase in ("real-time risk", "threat level", "hotnivå", "country score", "is preregistered", "är förregistrerad"):
                self.assertNotIn(phrase, text, name)

    def test_unverified_sources_are_marked(self):
        html = read(acr.BASE + "-method-and-evidence.html")
        for r in R.load()["records"]:
            row = html.split(f'id="{r["id"].lower()}"', 1)[1].split("</tr>", 1)[0]
            self.assertIn(r["version_hash"][:10], row)
            self.assertEqual("Source not reached" in row, r["check"] == "NOT_REACHED", r["id"])

    def test_card_and_catalogue(self):
        for ext in ("", "_sv"):
            html = read(f"laboratory/index{ext}.html")
            card = html.split('id="fsri-lab-capacityshift"', 1)[1].split("</article>", 1)[0]
            self.assertIn('id="acr-card"', card)
            self.assertIn(f"ai-cyber-resilience{ext}.html", read(f"data-tools{ext}.html"))

    def test_deep_links_use_known_presets(self):
        for _lang, name, html in self.each():
            for p in re.findall(r"\?preset=([^\"&]+)", html):
                self.assertIn(p, M.PRESETS, name)


if __name__ == "__main__":
    unittest.main()
