"""C2026 budget baseline v0.1 (FSRI-LAB-PMRC-001): the frozen prospective snapshot stays frozen and honest.

Checks that every archived raw file still has the hash in MANIFEST.json, that baseline.json is derived from those files
and nothing else, that nothing in the snapshot was learnt after the cutoff, that the planned budget decision is not coded
as held, and that counterfactuals are not presented as influence.
"""
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SNAP = ROOT / "lab" / "capacityshift-cases" / "c2026" / "budget-2026-12" / "baseline_v0.1"
MANIFEST = json.loads((SNAP / "MANIFEST.json").read_text(encoding="utf-8"))
BASE = json.loads((SNAP / "baseline.json").read_text(encoding="utf-8"))
DECISION_DAY_START_UTC = "2026-12-09T08:00:00Z"  # 09:00 Swedish time (CET, UTC+1)


class FrozenSnapshot(unittest.TestCase):
    def test_raw_files_match_manifest(self):
        on_disk = {p.name for p in (SNAP / "raw").iterdir() if p.is_file()}
        self.assertEqual(on_disk, set(MANIFEST["raw_files_sha256"]), "a raw file was added or removed")
        for name, digest in MANIFEST["raw_files_sha256"].items():
            self.assertEqual(hashlib.sha256((SNAP / "raw" / name).read_bytes()).hexdigest(), digest, name)

    def test_baseline_is_derived_from_raw(self):
        r = subprocess.run([sys.executable, "-I", str(SNAP / "derive.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_cutoff_is_before_the_decision(self):
        self.assertLess(BASE["knowledge_cutoff_utc"], DECISION_DAY_START_UTC)
        for line in (SNAP / "raw" / "retrieval_log.tsv").read_text(encoding="utf-8").splitlines():
            self.assertLess(line.split("\t")[1], DECISION_DAY_START_UTC)

    def test_same_case_and_no_pledge_data(self):
        self.assertEqual(BASE["case_id"], "C2026")
        text = json.dumps(BASE, ensure_ascii=False)
        self.assertNotIn("promise_id\":", text)
        self.assertIn("not changed", BASE["frozen_pledge_sample"])


class Content(unittest.TestCase):
    def decision(self, did):
        return next(d for d in BASE["decisions"] if d["decision_id"] == did)

    def test_pm_vote_is_consistent(self):
        d = self.decision("RD-2026/27-1130-1")
        self.assertTrue(d["member_level_matches_party_grouping"])
        self.assertEqual(d["seats_total"], 349)
        self.assertEqual(d["totals"], {"Ja": 127, "Nej": 158, "Avstår": 63, "Frånvarande": 1})
        self.assertEqual(d["outcome_under_rule"], "approved")

    def test_counterfactuals_follow_the_stated_rule_only(self):
        d = self.decision("RD-2026/27-1130-1")
        need = d["rule"]["no_votes_needed_to_reject"]
        self.assertEqual(need, 175)
        for cf in d["counterfactuals"]:
            self.assertEqual(cf["rejected"], cf["no_votes"] >= need)
        self.assertIn("actual influence on policy", d["not_implied"])

    def test_budget_decision_is_planned_not_held(self):
        d = self.decision("RD-2026/27-FiU1")
        self.assertEqual(d["status"], "PLANNED")
        beh = [a for a in d["activities"] if a["code"] == "BEH"]
        self.assertTrue(beh and all(a["status"] == "planerat" for a in beh))
        self.assertNotIn("outcome", d)


if __name__ == "__main__":
    unittest.main()
