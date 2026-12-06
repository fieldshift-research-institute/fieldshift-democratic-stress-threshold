"""FSRI-B22 automated flows: tools/record_flow_approvals.py approves only what its mandate covers.

The tests work on in-memory registries and approvals; they never write to the real approvals file.
"""
import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import record_flow_approvals as rfa  # noqa: E402
from fsri_engine import policy  # noqa: E402
from fsri_engine import registry as regmod  # noqa: E402
from fsri_engine import voteshift  # noqa: E402

POLICY = {"verbatim_reuse": {"active": False, "mandate": None},
          "automated_flows": {rfa.FORECAST_FLOW: {"category": "B", "active": True, "mandate": "FSRI-B22"},
                              rfa.METADATA_FLOW: {"category": "A", "active": True, "mandate": "FSRI-B22"},
                              "zenodo-approved-series": {"category": "B", "active": False, "mandate": None}}}


def reg_with(fname, entries):
    return regmod.Registry({fname: {"entries": entries}})


def owner_approval(entry):
    return {entry["id"]: [{"entry_id": entry["id"], "kind": "OWNER_DECISION",
                           "content_sha256": policy.content_hash(entry), "change_category": entry["change_category"],
                           "reference": "FSRI-TEST", "approved_by": "Thomas Hedlund Leijon", "date": "2026-12-05"}]}


def tool_entry(**kw):
    e = {"id": "FSRI-TOOL-TEST", "type": "tool", "order": 10, "project": "FSRI-PRJ-TEST", "url": "a.html",
         "name": {"en": "Test tool", "sv": "Testverktyg"}, "source_refs": ["r1"],
         "publication_status": "PUBLISHED", "change_category": "A", "last_verified": "2026-12-01"}
    e.update(kw)
    return e


class Mandate(unittest.TestCase):
    def test_active_flow_has_mandate(self):
        self.assertEqual(rfa.mandate(POLICY, rfa.FORECAST_FLOW), "FSRI-B22")

    def test_inactive_flow_has_none(self):
        self.assertIsNone(rfa.mandate(POLICY, "zenodo-approved-series"))
        self.assertIsNone(rfa.mandate(POLICY, "unknown-flow"))

    def test_real_policy_matches_owner_decision(self):
        real = policy.load_policy()
        self.assertEqual(rfa.mandate(real, rfa.FORECAST_FLOW), "FSRI-B22")
        self.assertEqual(rfa.mandate(real, rfa.METADATA_FLOW), "FSRI-B22")
        self.assertIsNone(rfa.mandate(real, "zenodo-approved-series"))

    def test_flow_approval_is_not_an_owner_decision(self):
        by = rfa.approved_by(rfa.FORECAST_FLOW, "FSRI-B22")
        self.assertTrue(by.startswith("automated flow"))
        self.assertNotIn("Thomas", by)


class Forecasts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _sha, cls.generated, _b, _p = voteshift.read_forecasts("HEAD")

    def verdicts(self, entries):
        return {e["id"]: (ok, why) for e, ok, why in rfa.forecast_candidates(reg_with("forecasts", entries),
                                                                             self.generated)}

    def test_generated_forecast_is_approved(self):
        self.assertTrue(self.generated, "the repository has at least one committed lock")
        g = copy.deepcopy(self.generated[0])
        ok, _ = self.verdicts([g])[g["id"]]
        self.assertTrue(ok)

    def test_volatile_fields_do_not_matter(self):
        g = copy.deepcopy(self.generated[0])
        g["last_verified"] = "2030-01-01"
        g["publication_status"] = "APPROVED_FOR_PUBLICATION"
        self.assertTrue(self.verdicts([g])[g["id"]][0])

    def test_hand_edited_forecast_is_refused(self):
        g = copy.deepcopy(self.generated[0])
        g["voteshift"]["label"] = "edited by hand"
        ok, why = self.verdicts([g])[g["id"]]
        self.assertFalse(ok)
        self.assertIn("differs", why)

    def test_changed_lock_hash_is_refused(self):
        g = copy.deepcopy(self.generated[0])
        g["lock_sha256"] = "0" * 64
        self.assertFalse(self.verdicts([g])[g["id"]][0])

    def test_forecast_without_lock_is_refused(self):
        g = copy.deepcopy(self.generated[0])
        g["id"] = "FSRI-FC-NO-SUCH-LOCK"
        ok, why = self.verdicts([g])[g["id"]]
        self.assertFalse(ok)
        self.assertIn("no verified", why)

    def test_other_category_is_refused(self):
        g = copy.deepcopy(self.generated[0])
        g["change_category"] = "C"
        self.assertFalse(self.verdicts([g])[g["id"]][0])


class Metadata(unittest.TestCase):
    def verdicts(self, current, before, approvals):
        return {e["id"]: (ok, why) for e, ok, why in rfa.metadata_candidates(
            reg_with("tools", current), before, approvals, POLICY)}

    def test_link_change_on_approved_entry_is_approved(self):
        old = tool_entry()
        new = tool_entry(url="b.html", historical_urls=["a.html"], last_verified="2026-12-05")
        ok, why = self.verdicts([new], {old["id"]: old}, owner_approval(old))[new["id"]]
        self.assertTrue(ok, why)

    def test_text_change_is_refused(self):
        old = tool_entry()
        new = tool_entry(name={"en": "New claim", "sv": "Nytt påstående"})
        ok, why = self.verdicts([new], {old["id"]: old}, owner_approval(old))[new["id"]]
        self.assertFalse(ok)
        self.assertIn("name", why)

    def test_new_entry_is_refused(self):
        new = tool_entry()
        ok, why = self.verdicts([new], {}, {})[new["id"]]
        self.assertFalse(ok)
        self.assertIn("new entry", why)

    def test_unapproved_base_is_refused(self):
        old = tool_entry()
        new = tool_entry(url="b.html")
        self.assertFalse(self.verdicts([new], {old["id"]: old}, {})[new["id"]][0])

    def test_category_change_is_refused(self):
        old = tool_entry(change_category="C")
        new = tool_entry(url="b.html")
        self.assertFalse(self.verdicts([new], {old["id"]: old}, owner_approval(old))[new["id"]][0])

    def test_non_a_entries_are_ignored(self):
        new = tool_entry(change_category="C", url="b.html")
        self.assertEqual(self.verdicts([new], {}, {}), {})

    def test_already_approved_entry_is_skipped(self):
        e = tool_entry()
        self.assertEqual(self.verdicts([e], {e["id"]: e}, owner_approval(e)), {})

    def test_flow_approval_is_valid_only_for_a_and_b(self):
        e = tool_entry(url="b.html")
        rec = {e["id"]: [{"entry_id": e["id"], "kind": "AUTOMATED_FLOW", "flow": rfa.METADATA_FLOW,
                          "content_sha256": policy.content_hash(e), "change_category": "A",
                          "reference": "FSRI-B22", "approved_by": rfa.approved_by(rfa.METADATA_FLOW, "FSRI-B22"),
                          "date": "2026-12-05"}]}
        self.assertTrue(policy.decide(e, "production", rec, POLICY, lambda x: (False, "")).publish)
        c = dict(e, change_category="C")
        rec_c = {c["id"]: [dict(rec[e["id"]][0], content_sha256=policy.content_hash(c), change_category="C")]}
        self.assertFalse(policy.decide(c, "production", rec_c, POLICY, lambda x: (False, "")).publish)
        off = {"verbatim_reuse": POLICY["verbatim_reuse"], "automated_flows": {}}
        self.assertFalse(policy.decide(e, "production", rec, off, lambda x: (False, "")).publish)


class Workflow(unittest.TestCase):
    """The flows workflow proposes changes; it must never merge, deploy or run without the owner's switch."""

    def setUp(self):
        self.text = (ROOT / ".github" / "workflows" / "fsri-website-flows.yml").read_text(encoding="utf-8")

    def test_gated_by_owner_variable_and_main(self):
        self.assertIn("vars.FSRI_AUTOMATION_ENABLED == 'true'", self.text)
        self.assertIn("github.ref == 'refs/heads/main'", self.text)

    def test_never_merges_or_deploys(self):
        for forbidden in ("gh pr merge", "deploy-pages", "upload-pages-artifact", "pages: write",
                          "git push origin main", "--admin", "auto-merge"):
            self.assertNotIn(forbidden, self.text, forbidden)

    def test_gate_runs_before_the_proposal(self):
        self.assertLess(self.text.index("gate_website.py --build production"), self.text.index("gh pr create"))

    def test_pushes_only_its_own_branch(self):
        self.assertIn("git push --force origin auto/fsri-flows", self.text)
        self.assertEqual(self.text.count("git push"), 1)


if __name__ == "__main__":
    unittest.main()
