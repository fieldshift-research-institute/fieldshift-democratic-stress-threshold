"""Parliamentary decision engine v0.1 (FSRI-LAB-PMRC-001 section 10, FSRI-B32): rules are bound, counts come from the
frozen C2026 baseline, the theorems in MODEL.md hold, and nothing is presented as influence."""
import copy
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENG = ROOT / "lab" / "decision-engine"
spec = importlib.util.spec_from_file_location("fsri_decision_engine", ENG / "engine.py")
E = importlib.util.module_from_spec(spec)
spec.loader.exec_module(E)


class Reference(unittest.TestCase):
    def test_reference_results_are_current(self):
        r = subprocess.run([sys.executable, "-I", str(ENG / "engine.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class C2026PrimeMinisterVote(unittest.TestCase):
    def setUp(self):
        self.d = E.c2026_pm_vote()

    def test_counts_match_the_frozen_baseline(self):
        r = E.evaluate(self.d)
        self.assertEqual(r["totals"], {"Ja": 127, "Nej": 158, "Avstår": 63, "Frånvarande": 1})
        self.assertEqual(r["outcome"], "APPROVED")
        self.assertEqual(self.d["groups"]["C"], {"Ja": 16, "Nej": 7, "Avstår": 2, "Frånvarande": 0})
        self.assertEqual(self.d["groups"]["SD"], {"Ja": 0, "Nej": 0, "Avstår": 61, "Frånvarande": 1})
        self.assertEqual(self.d["members"], 349)

    def test_order_expectations_17_and_176(self):
        sd = E.counterfactual(self.d, "SD", {"Ja": 0, "Nej": 17, "Avstår": 44, "Frånvarande": 1}, "x")
        self.assertEqual((sd["totals"]["Nej"], sd["outcome"]), (175, "REJECTED"))
        c = E.counterfactual(self.d, "C", {"Ja": 0, "Nej": 25, "Avstår": 0, "Frånvarande": 0}, "x")
        self.assertEqual((c["totals"]["Nej"], c["outcome"]), (176, "REJECTED"))
        one_short = E.counterfactual(self.d, "SD", {"Ja": 0, "Nej": 16, "Avstår": 45, "Frånvarande": 1}, "x")
        self.assertEqual(one_short["outcome"], "APPROVED")

    def test_sats_2_minimum_switches(self):
        t = 349 // 2 + 1 - 158
        for g, votes in self.d["groups"].items():
            p = E.min_switches(self.d, g)
            outside_no = votes["Ja"] + votes["Avstår"] + votes["Frånvarande"]
            self.assertEqual(p["counterfactually_decisive"], outside_no >= t, g)
            if p["counterfactually_decisive"]:
                self.assertEqual(p["min_switches"], t, g)

    def test_counterfactual_cannot_add_members(self):
        with self.assertRaisesRegex(E.EngineError, "not add or remove"):
            E.counterfactual(self.d, "C", {"Ja": 0, "Nej": 26, "Avstår": 0, "Frånvarande": 0}, "x")


class Rules(unittest.TestCase):
    def test_rule_must_match_decision(self):
        d = E.c2026_pm_vote()
        for key, bad in (("institution", "Folketinget"), ("jurisdiction", "DK"), ("decision_type", "ordinary")):
            with self.assertRaises(E.EngineError, msg=key):
                E.evaluate(dict(d, **{key: bad}))
        with self.assertRaisesRegex(E.EngineError, "unknown rule"):
            E.evaluate(dict(d, rule_id="UNIVERSAL-MAJORITY"))

    def test_votes_must_add_up(self):
        d = E.c2026_pm_vote()
        bad = copy.deepcopy(d)
        bad["groups"]["S"]["Nej"] -= 1
        with self.assertRaisesRegex(E.EngineError, "add up"):
            E.evaluate(bad)

    def test_budget_framework_rule_is_blocked_without_order(self):
        rule = E.RULES["SE-RIKSDAG-BUDGET-FRAMEWORK"]
        self.assertEqual(rule["kind"], "SEQUENTIAL_PAIRWISE")
        self.assertIn("BLOCKED", rule["status"])
        d = {"institution": "Sveriges riksdag", "jurisdiction": "SE", "decision_type": "budget_framework",
             "rule_id": "SE-RIKSDAG-BUDGET-FRAMEWORK", "members": 349, "ballots": []}
        self.assertEqual(E.evaluate(d)["outcome"], "BLOCKED")

    def test_every_rule_states_source_and_status(self):
        for r in E.RULES.values():
            for k in ("institution", "jurisdiction", "decision_types", "kind", "statement", "source", "status"):
                self.assertTrue(r.get(k), f"{r['rule_id']} lacks {k}")


class Theorems(unittest.TestCase):
    def ref(self):
        return {c["id"]: c for c in json.loads((ENG / "reference_results.json").read_text(encoding="utf-8"))["cases"]}

    def test_sats_3_order_decides_under_a_cycle(self):
        cases = self.ref()
        outcomes = {cases[f"SYN-SEQ-ORDER-{i}"]["result"]["outcome"] for i in (1, 2, 3)}
        self.assertEqual(outcomes, {"X", "Y", "Z"})
        self.assertEqual(cases["SYN-SEQ-NO-ORDER"]["result"]["outcome"], "BLOCKED")

    def test_positive_and_negative_differ_on_same_votes(self):
        cases = self.ref()
        self.assertEqual(cases["SYN-POS-1"]["result"]["outcome"], "REJECTED")
        self.assertEqual(cases["SYN-NEG-1"]["result"]["outcome"], "APPROVED")

    def test_tie_is_not_resolved_by_the_engine(self):
        self.assertEqual(self.ref()["SYN-SIMPLE-TIE"]["result"]["outcome"], "TIE_UNRESOLVED")


class Honesty(unittest.TestCase):
    def test_no_influence_claims(self):
        ref = json.loads((ENG / "reference_results.json").read_text(encoding="utf-8"))
        c = next(x for x in ref["cases"] if x["id"] == "C2026-PM-2026-11-30")
        self.assertIn("not evidence of policy influence", c["note"])
        model = (ENG / "MODEL.md").read_text(encoding="utf-8")
        for phrase in ("does not measure policy influence", "never treats an arithmetically possible coalition"):
            self.assertIn(phrase, model)

    def test_baseline_is_read_not_changed(self):
        src = (ENG / "engine.py").read_text(encoding="utf-8")
        self.assertNotIn("write_text(", src.split("def main")[0])
        self.assertNotIn("promise_id", src)


if __name__ == "__main__":
    unittest.main()
