"""Normative Congruence & Protection Capacity Lab (FS-NVC-01).

Movement, capacity bounds, matching, boundary cases and the status rules; the Monte Carlo bench (null worlds, recovery, splits,
leakage, seeds); the browser port; the evidence register; flags; the fail-closed production build; the pages.
"""
import copy
import hashlib
import importlib.util
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from fsri_engine import nvc  # noqa: E402
from fsri_engine import policy as pol  # noqa: E402
from fsri_engine.build import Builder, build  # noqa: E402
from fsri_engine.sanitize import esc  # noqa: E402

D = ROOT / "lab" / "normative-congruence-protection-capacity"


def _load(name):
    spec = importlib.util.spec_from_file_location(f"nvc_test_{name}", D / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M, B, R = _load("model"), _load("bench"), _load("register")
STORED = json.loads((D / "bench_results.json").read_text(encoding="utf-8"))["scenarios"]
TMP = SITE = PROD = None
PAGES = [nvc.BASE + s for _k, s, _x in nvc.PAGES]


def setUpModule():
    global TMP, SITE, PROD
    TMP = Path(tempfile.mkdtemp(prefix="fsri-nvc-"))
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


class Movement(unittest.TestCase):
    def test_presets(self):
        want = {"S1": ([2, 0, 1, 1], -1), "S2": ([0, 2, 0, 0], 2), "S3": ([1, 1, 1, 1], 0), "S4": ([0, 0, 0, 0], 0), "S5": ([2, 0, 1, None], -1)}
        for k, (delta, rel) in want.items():
            r = M.movement(**M.MOVEMENT_PRESETS[k])
            self.assertEqual((r["delta"], r["relative_change"]), (delta, rel), k)
        self.assertTrue(M.movement(**M.MOVEMENT_PRESETS["S1"])["own_position_unchanged_but_relative_moved"])
        self.assertFalse(M.movement(**M.MOVEMENT_PRESETS["S2"])["own_position_unchanged_but_relative_moved"])

    def test_layers_do_not_drive_each_other(self):
        base = M.movement([4, 3, 4, 6], [4, 3, 4, 6])["delta"]
        for i in range(4):
            t1 = [4, 3, 4, 6]
            t1[i] += 2
            d = M.movement([4, 3, 4, 6], t1)["delta"]
            self.assertEqual([x != y for x, y in zip(d, base)], [j == i for j in range(4)])

    def test_missing_is_never_zero_and_bad_values_are_refused(self):
        r = M.movement([4, None, 4, 6], [6, 3, 5, 7])
        self.assertEqual((r["delta"][1], r["relative"][0], r["relative_change"], r["own_position_unchanged_but_relative_moved"]), (None,) * 4)
        for bad in (11, -0.1, math.nan, math.inf, "4", True):
            r = M.movement([bad, 3, 4, 6], [4, 3, 4, 6])
            self.assertEqual(r["status"], "INVALID", bad)
            self.assertNotIn("delta", r)
        self.assertEqual(M.movement([1], [1, 2, 3, 4])["reasons"], ["SHAPE_t0"])


class Capacity(unittest.TestCase):
    def test_presets(self):
        def run(k):
            p = M.CAPACITY_PRESETS[k]
            return M.compare(p["t0"], p["t1"], p["same_definition"], p["same_mix"])
        self.assertAlmostEqual(run("A")["pp"][0], -20)
        self.assertEqual(run("B")["pp"], [0, 0])
        self.assertEqual((run("C")["status"], run("C")["reasons"]), ("NOT_COMPARABLE", ["DEFINITION_CHANGED"]))
        d = run("D")
        self.assertEqual(d["status"], "BOUNDS")
        self.assertAlmostEqual(d["pp"][0], -20)
        self.assertAlmostEqual(d["pp"][1], 0)
        self.assertEqual(run("E")["reasons"], ["POINT", "UNDEFINED_E0"])

    def test_identity_bounds_and_point_values(self):
        g = B.Rng(3)
        for _ in range(2000):
            X, N, U = (int(60 * g.u()) for _ in range(3))
            r = M.cohort(X + N + U, X, N, U)
            if X + N + U == 0:
                self.assertEqual(r["status"], "UNDEFINED_E0")
                continue
            for k in ("C_bounds", "G_bounds"):
                self.assertTrue(0 <= r[k][0] <= r[k][1] <= 1)
            self.assertAlmostEqual(r["C_bounds"][0] + r["G_bounds"][1], 1)
            self.assertEqual(r["status"] == "POINT", U == 0)
            if U:
                self.assertIsNone(r["C"])
                truth = (X + int(U * g.u())) / (X + N + U)
                self.assertTrue(r["C_bounds"][0] <= truth <= r["C_bounds"][1])

    def test_invalid_input_is_refused_not_repaired(self):
        for args, why in (((10, 5, 5, 1), "SUM_MISMATCH"), ((10, 5.5, 4.5, 0), "NOT_A_COUNT_X"), ((10, -1, 11, 0), "NOT_A_COUNT_X"),
                          ((10, None, 5, 5), "NOT_A_COUNT_X"), ((math.nan, 0, 0, 0), "NOT_A_COUNT_E")):
            r = M.cohort(*args)
            self.assertEqual(r["status"], "INVALID")
            self.assertIn(why, r["reasons"])

    def test_unknown_denominator_and_all_unknown(self):
        r = M.cohort(None, 6, 2, 2, eligibility_known=False)
        self.assertEqual((r["status"], r["C"]), ("DENOMINATOR_UNKNOWN", None))
        self.assertEqual(M.cohort(10, 0, 0, 10)["C_bounds"], [0, 1])
        self.assertIsNone(M.cohort(10, 0, 0, 10)["observed_share"])

    def test_institution_state_never_enters_the_access_measure(self):
        p = M.CAPACITY_PRESETS["B"]
        self.assertNotEqual(p["state"]["t0"], p["state"]["t1"])
        self.assertEqual(M.cohort(**p["t0"]), M.cohort(**p["t1"]))
        self.assertNotIn("state", M.cohort.__code__.co_varnames)

    def test_excluded_people_are_shown_but_never_part_of_the_gap(self):
        a, b = M.cohort(60, 54, 6, 0), M.cohort(60, 54, 6, 0, excluded=40)
        self.assertEqual((a["C"], a["G"], b["excluded"]), (b["C"], b["G"], 40))


class Matching(unittest.TestCase):
    def setUp(self):
        self.d = copy.deepcopy(M.RECORDS)

    def pair(self, **action):
        return {**self.d["commitments"][0]}, {**self.d["actions"][0], **action}

    def test_each_difference_blocks_the_verdict(self):
        for change, field in (({"actor": "Actor Z"}, "actor"), ({"policy": "x"}, "policy"), ({"target": "x"}, "target"), ({"condition": "x"}, "condition"),
                              ({"mandate": "local"}, "mandate"), ({"date": "2036-01-01"}, "time")):
            j = M.judge(*self.pair(**change), "contradicted")
            self.assertEqual((j["match"], j["differs"], j["verdict"], j["blocked"]), ("no_match", [field], None, "NO_MATCH"))

    def test_unknown_is_never_a_contradiction(self):
        for change in ({"actor": None}, {"date": None}, {"mandate": None}, {"date": "sometime"}):
            j = M.judge(*self.pair(**change), "contradicted")
            self.assertEqual((j["match"], j["verdict"], j["blocked"]), ("unknown", None, "MATCH_UNKNOWN"))

    def test_verdicts(self):
        for v in M.VERDICTS:
            self.assertEqual(M.judge(*self.pair(), v)["verdict"], v)
        self.assertEqual(M.judge(*self.pair(), None)["verdict"], "undecidable")
        self.assertEqual(M.judge(*self.pair(), "hypocrisy")["blocked"], "UNKNOWN_VERDICT")

    def test_party_names_can_be_swapped(self):
        before = M.tally(self.d)
        text = json.dumps(self.d).replace("Actor P", "#").replace("Actor Q", "Actor P").replace("#", "Actor Q")
        self.assertEqual(M.tally(json.loads(text)), before)

    def test_tally_counts_events_once(self):
        t = M.tally(self.d)
        self.assertEqual((t["decidable"], t["duplicates"], t["no_match"], t["match_unknown"]), (3, 1, 3, 1))
        self.assertAlmostEqual(t["contradicted_share"], 1 / 3)
        self.assertAlmostEqual(t["undecidable_share"], 1 / 4)
        self.d["pairs"][2]["verdict"] = "fulfilled"  # two reports of one event disagree
        t = M.tally(self.d)
        self.assertEqual((t["conflicts"], t["counts"]["contradicted"], t["counts"]["undecidable"]), (1, 0, 2))
        self.d["pairs"] = []
        self.assertIsNone(M.tally(self.d)["contradicted_share"])

    def test_record_files_are_checked_strictly(self):
        self.assertEqual(M.check_records(self.d), [])
        def bad(fn):
            d = copy.deepcopy(self.d)
            fn(d)
            return M.check_records(d)
        self.assertTrue(bad(lambda d: d.update(data_category="REAL")))
        self.assertTrue(bad(lambda d: d.update(extra=1)))
        self.assertTrue(bad(lambda d: d["actions"][0].update(person="x")))
        self.assertTrue(bad(lambda d: d["actions"][1].update(action_id="H1")))
        self.assertTrue(bad(lambda d: d["pairs"][0].update(action_id="H99")))
        self.assertTrue(bad(lambda d: d["pairs"][0].update(verdict="guilty")))
        self.assertTrue(bad(lambda d: d["actions"][0].update(text="x" * 301)))
        self.assertTrue(bad(lambda d: d["commitments"][0].update(source_status="sure")))
        self.assertEqual(M.check_records([]), ["FIELDS"])

    def test_order_of_events(self):
        self.assertIsNone(M.order_known(M.TIMELINE))
        self.assertTrue(M.order_known(M.TIMELINE[:4]))
        self.assertFalse(M.order_known([["statement", "2031-01-01", ""], ["decision", "2030-01-01", ""], ["outcome", None, ""]]))


class Boundary(unittest.TestCase):
    def test_policy_direction_changes_nothing(self):
        for k, p in M.BOUNDARY_PRESETS.items():
            self.assertEqual(M.boundary({**p, "policy": "more_restrictive"}), M.boundary({**p, "policy": "less_restrictive"}), k)

    def test_presets_and_no_alarm(self):
        want = {"restrictive_ok": "NO_PROCESS_PROBLEM_FOUND", "generous_weakened": "PROCESS_EVIDENCE", "analogy": "DISCOURSE_ONLY", "unknown": "INSUFFICIENT_EVIDENCE"}
        for k, kind in want.items():
            r = M.boundary(M.BOUNDARY_PRESETS[k])
            self.assertEqual((r["class"], r["alarm"], r["demshift_signal"]), (kind, False, None))

    def test_a_weakness_needs_an_independent_source(self):
        case = copy.deepcopy(M.BOUNDARY_PRESETS["generous_weakened"])
        case["procedures"]["oversight"]["independent_sources"] = ["", " "]
        r = M.boundary(case)
        self.assertEqual((r["panels"]["oversight"], r["class"]), ("ALLEGED_ONLY", "INSUFFICIENT_EVIDENCE"))
        case["procedures"]["oversight"]["state"] = "bad"
        self.assertEqual(M.boundary(case)["status"], "INVALID")


class Status(unittest.TestCase):
    def setUp(self):
        self.s = json.loads((D / "governance" / "status.json").read_text(encoding="utf-8"))

    def test_current_status_is_modest_and_valid(self):
        self.assertEqual(M.check_status(self.s), {"decision": "ALLOW", "errors": [], "registration": "NONE"})
        self.assertEqual((self.s["research"], self.s["evidence"], self.s["empirically_validated"], self.s["fsri_id"]), ("CASE_CANDIDATE", "SYNTHETIC_ONLY", False, None))
        self.assertEqual((self.s["preregistration"]["registered"], self.s["preregistration"]["receipt"]), (False, None))

    # Synthetic fixtures: reserved example addresses and an explicit mark. They pass only with fixture=True, which the build never uses.
    H, NOW = hashlib.sha256(b"synthetic fixture").hexdigest(), datetime(2027, 6, 1, tzinfo=timezone.utc)

    def registered(self):
        s = copy.deepcopy(self.s)
        ok = {"decision": "APPROVED", "by": "Synthetic Fixture", "at": "2027-01-01T00:00:00Z", "protocol_sha256": self.H}
        s.update(synthetic_fixture=True, research="REGISTERED")
        s["preregistration"] = {"state": "REGISTERED", "registered": True, "draft_sha256": self.H, "approvals": {k: dict(ok) for k in M.APPROVALS}, "receipt": {
            "registration_url": "https://registry.example.org/abc12", "registration_id": "abc12", "registered_at": "2027-01-02T00:00:00Z", "protocol_sha256": self.H,
            "verification": {"method": "PUBLIC_RECORD_OPENED_AND_COMPARED", "checked_by": "Synthetic Fixture", "checked_at": "2027-01-03T00:00:00+01:00",
                             "registration_id": "abc12", "protocol_sha256": self.H}}}
        return s

    def codes(self, s, fixture=True):
        r = M.check_status(s, fixture=fixture, now=self.NOW)
        self.assertEqual(r["decision"], "DENY" if r["errors"] else "ALLOW")
        self.assertTrue(all(set(e) == {"code", "field"} for e in r["errors"]))
        return {e["code"] for e in r["errors"]}

    def test_no_field_is_stated_twice(self):
        """JSON keeps the last of two equal keys, so a repeated field could hide a contradiction."""
        def once(pairs):
            self.assertEqual(len({k for k, _v in pairs}), len(pairs), [k for k, _v in pairs])
            return dict(pairs)
        for f in ("governance/status.json", "feature_flags.json"):
            json.loads((D / f).read_text(encoding="utf-8"), object_pairs_hook=once)

    def test_a_complete_fixture_passes_only_as_a_fixture(self):
        s = self.registered()
        r = M.check_status(s, fixture=True, now=self.NOW)
        self.assertEqual((r["decision"], r["registration"]), ("ALLOW", "ATTESTED_BY_A_PERSON_NOT_VERIFIED_BY_CODE"))
        self.assertIn("UNKNOWN_FIELD", self.codes(s, fixture=False))
        del s["synthetic_fixture"]
        self.assertIn("BAD_RECEIPT", self.codes(s, fixture=False))   # reserved address in a real status
        self.assertIn("MISSING_FIELD", self.codes(s))
        s = self.registered()
        s["preregistration"]["receipt"]["registration_url"] = "https://osf.io/abc12"
        self.assertIn("BAD_RECEIPT", self.codes(s))                  # a real address cannot pose as a fixture
        for f in (ROOT / "tools/fsri_engine/nvc.py", D / "bench.py", D / "register.py"):
            self.assertNotIn("fixture", f.read_text(encoding="utf-8"), f.name)

    def test_the_three_registered_fields_must_agree(self):
        for flag in (True, False):
            for state in ("DRAFT", "REGISTERED"):
                for research in M.RESEARCH:
                    s = self.registered()
                    s["research"] = research
                    s["preregistration"].update(registered=flag, state=state)
                    all_yes = flag and state == "REGISTERED" and research == "REGISTERED"
                    self.assertEqual(self.codes(s) == set(), all_yes, (flag, state, research))
                    if not all_yes and (flag or state == "REGISTERED" or research == "REGISTERED"):
                        self.assertIn("REGISTERED_CONTRADICTION", self.codes(s))

    def test_malformed_receipts_are_denied(self):
        bad = {"registration_url": ("http://registry.example.org/a", "https://", "https://registry", "https://registry.example.org", "https://registry.example.org/",
                                    "https://u:p@registry.example.org/a", "https://registry.example.org:8443/a", "https://registry.example.org:x/a", "https://registry.example.org/a b",
                                    "https://127.0.0.1/a", "https://[::1]/a", "https://[/a", "https://-a.example.org/a", "https://registry..example.org/a", " https://registry.example.org/a",
                                    "https://registry.example.org/a\n", "HTTPS", "x", "", None, 1, True, ["https://registry.example.org/a"]),
               "registration_id": ("", "x", "a b c", None, 7, True), "registered_at": ("t", "", "2027-01-02", "2027-01-02T00:00:00", "2027-02-30T00:00:00Z", "2027-01-02 00:00:00Z",
                                                                               "2027-01-02T25:00:00Z", "2027-01-02T00:00:00+99:00", "2028-01-01T00:00:00Z", "0001-01-01T00:00:00+23:00\n", None, 1),
               "protocol_sha256": ("h", "", "0" * 64, self.H[:63], self.H + "a", "g" * 64, self.H.upper(), self.H + "\n", None, 0)}
        for k, values in bad.items():
            for v in values:
                s = self.registered()
                s["preregistration"]["receipt"][k] = v
                self.assertIn("BAD_RECEIPT", self.codes(s), (k, v))

    def test_syntax_is_not_verification(self):
        s = self.registered()
        r = s["preregistration"]["receipt"]
        self.assertEqual({k: M.check_receipt(r, True, self.NOW)[k] for k in ("syntax_ok", "attested", "externally_verified")},
                         {"syntax_ok": True, "attested": True, "externally_verified": False})
        for v in (None, True, "checked", {}, {**r["verification"], "method": "URL_SYNTAX"}, {**r["verification"], "registration_id": "other"},
                  {**r["verification"], "protocol_sha256": "0" * 64}, {**r["verification"], "checked_at": "2027-01-01T00:00:00Z"}, {**r["verification"], "checked_by": " "}):
            r["verification"] = v
            self.assertEqual(self.codes(s), {"RECEIPT_NOT_ATTESTED"}, v)
            self.assertFalse(M.check_receipt(r, True, self.NOW)["externally_verified"])

    def test_registration_needs_every_approval_for_the_same_hash(self):
        for k in M.APPROVALS:
            for v, code in ((None, "APPROVAL_MISSING"), ("yes", "BAD_DECISION"), (True, "BAD_DECISION"), ({"decision": "APPROVED"}, "BAD_DECISION")):
                s = self.registered()
                s["preregistration"]["approvals"][k] = v
                self.assertIn(code, self.codes(s), (k, v))
            for change, code in (({"decision": "PENDING"}, "BAD_DECISION"), ({"protocol_sha256": hashlib.sha256(b"other").hexdigest()}, "HASH_MISMATCH"), ({"at": "2027-01-05T00:00:00Z"}, "APPROVED_AFTER_REGISTRATION")):
                s = self.registered()
                s["preregistration"]["approvals"][k].update(change)
                self.assertEqual(self.codes(s), {code}, (k, change))
        s = self.registered()
        s["preregistration"]["draft_sha256"] = hashlib.sha256(b"other").hexdigest()
        self.assertEqual(self.codes(s), {"HASH_MISMATCH"})

    def test_anything_unclear_is_denied_without_an_exception(self):
        junk = (None, True, False, 0, 1, 1.5, float("nan"), "", "x", [], ["x"], {}, {"x": 1})
        for s in junk:
            self.assertEqual(M.check_status(s)["decision"], "DENY", s)
        nullable = {"fsri_id", "receipt", "approvals"}
        for box in (lambda s: s, lambda s: s["preregistration"]):
            for k in box(self.s):
                s = copy.deepcopy(self.s)
                del box(s)[k]
                self.assertIn("MISSING_FIELD", self.codes(s, fixture=False), k)
                for v in junk:
                    if v == box(self.s)[k] and type(v) is type(box(self.s)[k]) or k in ("history", "rules") and v == ["x"]:
                        continue
                    s = copy.deepcopy(self.s)
                    box(s)[k] = v
                    self.assertTrue(self.codes(s, fixture=False), (k, v))
            s = copy.deepcopy(self.s)
            box(s)["extra"] = 1
            self.assertEqual(self.codes(s, fixture=False), {"UNKNOWN_FIELD"})
        s = copy.deepcopy(self.s)
        s["research"] = "unknown"
        self.assertEqual(M.check_status(s)["errors"], [{"code": "UNKNOWN_STATUS", "field": "research"}])
        s = copy.deepcopy(self.s)
        s["preregistration"]["receipt"] = self.registered()["preregistration"]["receipt"]
        self.assertEqual(self.codes(s, fixture=False), {"RECEIPT_WITHOUT_REGISTRATION"})

    def test_tests_and_commits_never_raise_the_status(self):
        eng = dict.fromkeys(M.ENGINEERING, True)
        for new in M.RESEARCH[1:]:
            self.assertFalse(M.status_change("CASE_CANDIDATE", new, eng)["allowed"], new)

    def test_status_changes_reject_placeholders(self):
        go = lambda e, old="READY_FOR_REVIEW", new="REGISTERED", fixture=True: M.status_change(old, new, e, fixture=fixture, now=self.NOW)
        full = {**self.registered()["preregistration"]["receipt"], "owner_decision": {"decision": "APPROVED", "by": "Synthetic Fixture", "at": "2027-01-01T00:00:00Z"}}
        self.assertEqual(go(full), {"allowed": True, "missing": []})
        self.assertEqual(go(full, fixture=False)["missing"], ["registration_url"])
        self.assertFalse(go(full, old="CASE_CANDIDATE")["allowed"])
        for k, v in (("registration_url", "internal"), ("registration_url", "https://osf.io/x"), ("registration_id", "x"), ("registered_at", "t"), ("protocol_sha256", "h"), ("owner_decision", "d"), ("owner_decision", True)):
            self.assertEqual(go({**full, k: v}), {"allowed": False, "missing": [k]})
        old = {"registration_url": "https://osf.io/x", "registration_id": "x", "registered_at": "t", "protocol_sha256": "h", "owner_decision": "d"}
        self.assertEqual(len(go(old, fixture=False)["missing"]), 4)
        for e in (None, [], "x", True):
            self.assertFalse(go(e)["allowed"])
        for bad in (None, [], {}, "x", 1):
            self.assertEqual((go(full, old=bad)["missing"], go(full, new=bad)["missing"]), (["UNKNOWN_STATUS"], ["UNKNOWN_STATUS"]))
        self.assertFalse(go({"draft_sha256": self.H, "complete_plan": "yes"}, "PREREG_DRAFT", "READY_FOR_REVIEW")["allowed"])
        for i, new in enumerate(M.RESEARCH[1:]):
            self.assertFalse(go(dict.fromkeys(M.NEEDS[new], "x"), M.RESEARCH[i], new)["allowed"], new)


class Bench(unittest.TestCase):
    def share(self, k, m="rejected"):
        return STORED[k]["full"]["measures"][m]["share"]

    def test_stored_results_are_reproduced(self):
        for f in ("model.py", "bench.py", "register.py"):
            r = subprocess.run([sys.executable, "-I", str(D / f), "--check"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, f + r.stdout + r.stderr)

    def test_every_scenario_has_a_full_run(self):
        self.assertEqual(set(STORED), set(B.SCENARIOS))
        for k, v in STORED.items():
            self.assertEqual((v["parameters"], v["full"]["replications"], v["full"]["failed"]), (json.loads(json.dumps(B.params(k))), 1000, 0), k)

    def test_null_worlds_hold_the_error_rate(self):
        """5 % nominal. The tolerance is four Monte Carlo standard errors plus one point for few clusters."""
        for k in ("h1_null", "h1_few_contexts_null", "h1_strong_shocks_null", "h3_null", "h3_mix_adjusted", "h4_null"):
            self.assertLess(abs(self.share(k) - 0.05), 4 * math.sqrt(0.05 * 0.95 / 1000) + 0.01, k)
            self.assertLess(abs(STORED[k]["full"]["measures"]["gain"]["mean"]), 0.006, k)

    def test_known_effects_are_recovered(self):
        for k in ("h1_small", "h1_large", "h1_many_contexts", "h1_missing_mcar", "h1_missing_mar", "h3_effect", "h3_missing_mcar"):
            m = STORED[k]["full"]["measures"]["estimate"]
            self.assertLess(abs(STORED[k]["full"]["bias"]), 4 * m["mcse"] + 0.005, k)
            self.assertGreater(self.share(k, "covered"), 0.92, k)

    def test_known_failures_stay_visible(self):
        self.assertGreater(self.share("h1_common_cause"), 0.9)
        self.assertLess(self.share("h1_error_in_A", "covered"), 0.2)
        self.assertGreater(self.share("h3_mix_ignored"), 0.5)
        self.assertGreater(self.share("h1_strong_shocks_null", "rejected_naive"), 0.3)
        self.assertGreater(self.share("h1_reverse", "reverse_flag"), 0.9)
        self.assertGreater(self.share("h1_many_contexts") - self.share("h1_more_respondents"), 0.4)
        self.assertEqual(STORED["h3_missing_mnar"]["full"]["measures"]["truth_inside_bounds"]["mean"], 1)

    def test_seeds_and_streams(self):
        p = B.params("h1_small")
        self.assertEqual(B.simulate(p, 3, 7), B.simulate(p, 3, 7))
        self.assertNotEqual(B.simulate(p, 3, 7), B.simulate(p, 3, 8))
        draws = {n: tuple(B.stream(1, 0, n).u() for _ in range(5)) for n in B.STREAMS}
        self.assertEqual(len(set(draws.values())), len(B.STREAMS))

    def test_training_never_sees_the_last_period_or_the_test_contexts(self):
        p = B.params("h1_small")
        log = []
        tr = B.panel(B.stream(1, 0, "train"), p, p["K"], False, log)
        self.assertEqual(len(tr["d"]), p["K"] * (p["T"] - 1))
        self.assertEqual(max(r[1] for r in log), p["T"] - 1)
        now = {(c, t, i): r for c, t, i, *r in log}
        for (c, t, i), r in now.items():  # the outcome of a period is the predictor of the next one, never of the same
            if t + 1 < p["T"]:
                self.assertEqual(r[5], now[(c, t + 1, i)][0])
        for name, change in (("h3_effect", {}), ("h4_effect", {"drift": 1.0, "test": 900, "alarm_budget": 0.3})):
            a = B.REP[name[:2]](B.params(name), 5, 0)
            with mock.patch.dict(B.STREAMS, test=0x1234567):  # other test data, same training data
                b = B.REP[name[:2]](B.params(name, change), 5, 0)
            self.assertEqual(a["estimate"], b["estimate"], name)
            self.assertNotEqual(a["gain"], b["gain"], name)

    def test_the_outcome_of_h4_is_not_the_coding_rule(self):
        rows = B.cases(B.stream(1, 0, "train"), B.params("h4_null"), 3000, 0.0)
        hit = [y for _i, x, y, _n, _w in rows if x[6]]
        miss = [y for _i, x, y, _n, _w in rows if not x[6]]
        self.assertLess(abs(sum(hit) / len(hit) - sum(miss) / len(miss)), 0.09)

    def test_invalid_settings_are_refused(self):
        p = B.params("h1_null")
        for change in ({"K": 7}, {"N": 3}, {"N": 12.5}, {"noise": 0}, {"beta": math.nan}, {"missing": 0.9}, {"missing_type": "x"}, {"family": "h9"}, {"extra": 1}):
            with self.assertRaises(ValueError, msg=change):
                B.simulate({**p, **change}, 1)
        for reps in (0, 1.5, 10**6):
            with self.assertRaises(ValueError):
                B.simulate(p, reps)

    def test_manifest(self):
        r = subprocess.run([sys.executable, "-I", str(D / "bench.py"), "--run", "h3_null", "--reps", "20"], capture_output=True, text=True)
        m = json.loads(r.stdout)
        self.assertLessEqual({"scenario", "seed", "parameters", "split", "commit", "command", "output_sha256", "dgp_version", "model_version", "code_sha256"}, set(m))
        self.assertEqual((m["data_category"], m["output_sha256"]), ("SYNTHETIC_ONLY", B.digest(m["result"])))
        self.assertTrue(B.close(m["result"], STORED["h3_null"]["smoke"]))

    def test_the_page_states_the_result_that_was_found(self):
        html = visible(read(nvc.BASE + "-simulation-bench.html"))
        for k, m in (("h1_null", "rejected"), ("h1_null", "rejected_naive"), ("h1_common_cause", "rejected"), ("h3_mix_ignored", "rejected")):
            self.assertIn(f"{100 * self.share(k, m):.1f}".removesuffix(".0") + " %", html)


class BrowserPort(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "node is not installed: NOT RUN")
    def test_js_reproduces_python(self):
        js = """
const M=require(process.argv[1]),fs=require('fs'),D=process.argv[2],out={};
const r=JSON.parse(fs.readFileSync(D+'/reference_results.json')),m=M.reference();
out.keys=Object.keys(m).length;out.reference=Object.keys(m).filter(k=>!M.close(m[k],r[k],1e-9));
const b=JSON.parse(fs.readFileSync(D+'/bench_results.json')).scenarios;
out.scenarios=Object.keys(M.SCENARIOS).length;out.bench=Object.keys(b).filter(k=>!M.close(M.params(k),b[k].parameters)||!M.close(M.simulate(M.params(k),20),b[k].smoke,1e-7));
out.data={};for(const k of ['h1_missing_mar','h3_missing_mnar','h4_effect'])out.data[k]=M.dataset(M.params(k),5).slice(0,300);
const c=JSON.parse(JSON.stringify(M.RECORDS));c.data_category='REAL';out.refused=M.checkRecords(c).length>0;out.badparams=M.checkParams({...M.params('h1_null'),K:7});
console.log(JSON.stringify(out));"""
        r = subprocess.run(["node", "-e", js, str(ROOT / "website/assets/lab-nvc-model.js"), str(D)], capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual((out["reference"], out["bench"], out["refused"], out["badparams"]), ([], [], True, ["K"]))
        self.assertEqual((out["keys"], out["scenarios"]), (len(M.reference()), len(B.SCENARIOS)))
        for k, rows in out["data"].items():
            self.assertTrue(B.close(rows, B.dataset(B.params(k), 5)[:300]), k)

    def test_scripts_have_no_way_out(self):
        for f in nvc.SCRIPTS:
            src = (ROOT / "website/assets" / f).read_text(encoding="utf-8")
            self.assertNotRegex(src, r"fetch\(|XMLHttpRequest|WebSocket|sendBeacon|EventSource|localStorage|sessionStorage|indexedDB|document\.cookie|\beval\(|new Function|innerHTML|outerHTML|insertAdjacentHTML|document\.write|\.style\b|import\(", f)


class Evidence(unittest.TestCase):
    def test_register(self):
        data = R.load()
        self.assertEqual(R.problems(data), [])
        for change in ({"read_level": "guess"}, {"claim": {"en": "changed", "sv": "ändrad"}}, {"url": "http://x"}):
            bad = copy.deepcopy(data)
            bad["sources"][0].update(change)
            self.assertTrue(R.problems(bad), change)

    def test_no_source_is_called_verified_without_being_opened(self):
        for s in R.load()["sources"]:
            if s["read_level"] not in R.OPENED:
                self.assertNotEqual(s["status"], "VERIFIED", s["id"])
                self.assertIn(s["strength"], ("none", "low"), s["id"])

    def test_the_article_proves_no_decision_or_motive(self):
        data = R.load()
        case = [c for c in data["claims"] if c["source_id"] == "NVC-S01"]
        self.assertTrue(case)
        self.assertFalse([c for c in case if c["claim_type"] in ("adopted_decision", "implementation")])

    def test_the_article_is_attributed_to_supplied_text_and_not_to_a_reading(self):
        s = next(s for s in R.load()["sources"] if s["id"] == "NVC-S01")
        self.assertEqual((s["status"], s["read_level"], s["strength"], s["retrieved"]), ("NOT_REACHED", "none", "none", None))
        for k, v in (("retrieved", "2026-12-25"), ("status", "PARTLY")):
            bad = R.load()
            bad["sources"][0][k] = v
            bad["sources"][0]["version_hash"] = R.digest(bad["sources"][0])
            self.assertTrue(R.problems(bad), k)
        for ext, says, never in (("", "article text supplied by the user", r"owner's reading|owner read"), ("_sv", "artikeltext som användaren har tillhandahållit", r"ägarens läsning|ägaren läste")):
            html = read(f"{nvc.BASE}-case-observatory{ext}.html")
            self.assertIn(says, html)
            self.assertNotRegex(html, never)
            card = html.split('id="nvc-s01"', 1)[1].split("</article>", 1)[0]
            self.assertNotRegex(card, r"2026-12-25")

    def test_no_private_links_addresses_or_case_ids(self):
        for f in [*D.rglob("*"), *(ROOT / "website/assets").glob("lab-nvc*"), ROOT / "tools/fsri_engine/nvc.py"]:
            if f.is_file() and f.suffix != ".pyc":
                self.assertNotRegex(f.read_text(encoding="utf-8"), r"(drive|docs)\.google\.com|/home/|/tmp/|[\w.]+@[\w-]+\.\w{2,}|CS-MM-CASE", f.name)


class FlagsAndProduction(unittest.TestCase):
    def test_flags_fail_closed(self):
        good = json.loads((D / "feature_flags.json").read_text(encoding="utf-8"))
        nvc.load_flags()
        path = TMP / "flags.json"
        for change in ({"NVC_EMPIRICAL_DATA": True}, {"NVC_LIVE_SIGNAL": True}, {"NVC_DATA_COLLECTION": True}, {"NVC_PREVIEW": "yes"}, {"EXTRA": False}):
            path.write_text(json.dumps({"flags": {**good["flags"], **change}}), encoding="utf-8")
            with self.assertRaises(nvc.FlagError, msg=change):
                nvc.load_flags(path)

    def test_a_false_status_stops_the_build(self):
        real = nvc.read_json
        def lie(path):
            s = real(path)
            return {**s, "empirically_validated": True} if Path(path).name == "status.json" else s
        with mock.patch.object(nvc, "read_json", lie), self.assertRaises(RuntimeError):
            nvc.Lab(Builder("preview", TMP / "lie"))

    def test_the_build_refuses_every_unclear_status(self):
        real, b = nvc.read_json, Builder("preview", TMP / "lie2")
        f = Status("registered")
        f.setUp()
        for s in (f.registered(), {**f.s, "research": "unknown"}, {**f.s, "preregistration": None}, {}, []):
            with mock.patch.object(nvc, "read_json", lambda p, s=s: s if Path(p).name == "status.json" else real(p)), self.assertRaises(RuntimeError):
                nvc.Lab(b)

    def test_entry_binds_the_page_inputs(self):
        entry = json.loads((ROOT / "website/registry/tools.json").read_text(encoding="utf-8"))["entries"]
        entry = [e for e in entry if e["id"] == nvc.TOOL]
        self.assertEqual(len(entry), 1)
        self.assertEqual(entry[0]["page_content_sha256"], nvc.content_sha256())
        on_disk = {f"lab/{nvc.SLUG}/{p.relative_to(D).as_posix()}" for p in D.rglob("*") if p.suffix in (".py", ".json") or p.name == "VERSION"}
        self.assertLessEqual(on_disk, set(nvc.PAGE_INPUTS))

    def test_production_without_approval_shows_nothing(self):
        approved = {a["entry_id"] for a in json.loads((ROOT / "website/registry/approvals.json").read_text(encoding="utf-8"))["approvals"]}
        shown = [n for n in (p.relative_to(PROD).as_posix() for p in PROD.rglob("*") if p.is_file()) if nvc.is_nvc_file(n)]
        if nvc.TOOL in approved:
            self.assertEqual(len(shown), 2 * len(PAGES) + len(nvc.ASSET_FILES))
        else:
            self.assertEqual(shown, [])
            for page in ("laboratory/index.html", "laboratory/index_sv.html", "data-tools.html", "sitemap.xml"):
                self.assertNotIn(nvc.SLUG, read(page, PROD))

    def test_production_after_approval_needs_the_same_hash(self):
        """Simulated approval in memory only: nothing is written to the approvals file."""
        yes = pol.decide
        def approve(entry, *a, **k):
            return pol.Decision(nvc.TOOL, True, False, "simulated", "APPROVED_FOR_PUBLICATION") if entry["id"] == nvc.TOOL else yes(entry, *a, **k)
        with mock.patch.object(pol, "decide", approve):
            b = Builder("production", TMP / "sim")
            self.assertEqual(len(nvc.Lab(b).pages), len(PAGES))
            with mock.patch.object(nvc, "content_sha256", return_value="0" * 64):
                lab = nvc.Lab(b)
                self.assertEqual(lab.pages, ())
                self.assertEqual(lab.stray([PAGES[0] + ".html", "index.html"]), [PAGES[0] + ".html"])


class Pages(unittest.TestCase):
    def each(self):
        for p in PAGES:
            for lang, ext in (("en", ""), ("sv", "_sv")):
                yield lang, f"{p}{ext}.html", read(f"{p}{ext}.html")

    def test_structure_and_labels(self):
        want = {"en": ("CASE CANDIDATE", "HYPOTHESIS-GENERATING", "SYNTHETIC DEMO", "NOT EMPIRICALLY VALIDATED", "NOT REGISTERED"),
                "sv": ("FALLKANDIDAT", "HYPOTESGENERERANDE", "SYNTETISK DEMONSTRATION", "INTE EMPIRISKT VALIDERAD", "INTE REGISTRERAD")}
        for lang, name, html in self.each():
            self.assertEqual(re.findall(r'<section class="section" id="([^"]+)"', html)[:2], ["about-module", "practical-value"], name)
            section = html.split('id="practical-value"', 1)[1].split("</section>", 1)[0]
            text = json.loads((D / "text" / f"{lang}.json").read_text(encoding="utf-8"))
            self.assertIn({"en": "Potential practical value", "sv": "Presumtiv praktisk nytta"}[lang], section, name)
            for point in text["practical_value"]:
                self.assertIn(esc(point), section, name)
            tags = html.split('class="nvc-tags"', 1)[1].split("</ul>", 1)[0]
            for w in want[lang]:
                self.assertIn(w, tags, name)
            self.assertNotRegex(visible(html), r"\{\w+\}|undefined|NaN", name)

    def test_text_files_have_the_same_shape(self):
        def shape(x):
            return {k: shape(v) for k, v in x.items()} if isinstance(x, dict) else [shape(v) for v in x] if isinstance(x, list) else sorted(re.findall(r"\{\w+\}", x))
        en, sv = (json.loads((D / "text" / f"{l}.json").read_text(encoding="utf-8")) for l in ("en", "sv"))
        self.assertEqual(shape(en), shape(sv))
        shown = {v for r in M.RECORDS["commitments"] + M.RECORDS["actions"] for k, v in r.items() if k in (*M.MATCH_FIELDS, "text") and v} | {p["reason"] for p in M.RECORDS["pairs"]}
        self.assertLessEqual(shown, set(sv["commitment_action"]["js"]["examples"]))

    def test_no_false_claims(self):
        for _lang, name, html in self.each():
            text = visible(html).lower()
            for phrase in ("hypothesis confirmed", "hypotesen bekräftad", "is preregistered", "är förregistrerad", "real-time risk", "threat level", "hotnivå", "country score"):
                self.assertNotIn(phrase, text, name)

    def test_every_source_is_linked_with_its_reading_level(self):
        for lang, ext in (("en", ""), ("sv", "_sv")):
            html = read(f"{nvc.BASE}-case-observatory{ext}.html")
            levels = json.loads((D / "text" / f"{lang}.json").read_text(encoding="utf-8"))["case_observatory"]["read"]
            for s in R.load()["sources"]:
                card = html.split(f'data-id="{s["id"]}"', 1)[1].split("</article>", 1)[0]
                self.assertIn(levels[s["read_level"]], card)
                self.assertIn('href="https://', card)

    def test_card_catalogue_and_presets(self):
        known = {**M.MOVEMENT_PRESETS, **M.CAPACITY_PRESETS, **M.BOUNDARY_PRESETS, **B.SCENARIOS}
        for ext in ("", "_sv"):
            card = read(f"laboratory/index{ext}.html").split('id="fsri-lab-capacityshift"', 1)[1].split("</article>", 1)[0]
            self.assertIn('id="nvc-card"', card)
            self.assertIn(f"{nvc.SLUG}{ext}.html", read(f"data-tools{ext}.html"))
        for _lang, name, html in self.each():
            for p in re.findall(r"\?preset=([^\"&]+)", html):
                self.assertIn(p, known, name)

    def test_internal_links_resolve(self):
        for _lang, name, html in self.each():
            for href in re.findall(r'href="([^"#?:]+\.html)', html):
                self.assertTrue((SITE / name).parent.joinpath(href).resolve().exists(), f"{name}: {href}")


if __name__ == "__main__":
    unittest.main()
