"""Tests for tools/fsri_monitor.py (FSRI-INFRA-001, phase J). No network: every request is mocked.

Run: python -I -m unittest discover -s website/tests -v      (from the repository root)
"""
import copy
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import fsri_monitor as m  # noqa: E402

CFG = json.loads((ROOT / "website" / "ops" / "monitor.json").read_text(encoding="utf-8"))


class MonitorTests(unittest.TestCase):
    def test_config_is_complete(self):
        for key in ("domain", "pages", "legacy_redirects", "dois", "forbidden_links", "voteshift"):
            self.assertIn(key, CFG)
        self.assertIn(CFG["domain"]["dns_phase"], ("pre-migration", "post-migration"))

    def test_repository_links_clean(self):
        self.assertEqual(m.link_checks(CFG)[0]["status"], "PASS")

    def test_forbidden_host_is_caught(self):
        cfg = copy.deepcopy(CFG)
        cfg["forbidden_links"]["hosts"] = ["fieldshift.org"]  # present in tracked pages, so it must fail
        self.assertEqual(m.link_checks(cfg)[0]["status"], "FAIL")

    def test_dns_drift_fails_on_unexpected_records(self):
        with mock.patch.object(m, "doh_a", return_value=["192.0.2.1"]), \
             mock.patch.object(m, "fetch", return_value=(200, "x", {}, "<html>")), \
             mock.patch.object(m, "cert_days", return_value=90):
            res = {c["check"]: c["status"] for c in m.domain_checks(CFG)}
        self.assertEqual(res["domain.dns_drift"], "FAIL")
        self.assertEqual(res["domain.https"], "PASS")

    def test_expiring_certificate_fails(self):
        with mock.patch.object(m, "doh_a", return_value=sorted(CFG["domain"]["expected_a"])), \
             mock.patch.object(m, "fetch", return_value=(200, "x", {}, "<html>")), \
             mock.patch.object(m, "cert_days", return_value=3):
            res = {c["check"]: c["status"] for c in m.domain_checks(CFG)}
        self.assertEqual(res["domain.certificate"], "FAIL")

    def test_legacy_redirect_to_wrong_target_fails(self):
        with mock.patch.object(m, "fetch", return_value=(200, "x", {}, '<meta http-equiv="refresh" content="0; url=https://example.org/">')):
            self.assertTrue(all(c["status"] == "FAIL" for c in m.legacy_checks(CFG)))

    def test_doi_must_reach_zenodo(self):
        with mock.patch.object(m, "fetch", return_value=(302, "x", {"Location": "https://example.org/"}, "")):
            self.assertTrue(all(c["status"] == "FAIL" for c in m.doi_checks(CFG)))
        with mock.patch.object(m, "fetch", return_value=(302, "x", {"Location": "https://zenodo.org/doi/1"}, "")):
            self.assertTrue(all(c["status"] == "PASS" for c in m.doi_checks(CFG)))

    def test_org_address_must_redirect_to_the_domain(self):
        def fake(url, follow=True):
            if url == CFG["pages"]["org_redirect"]:
                return (301, url, {"Location": "https://example.org/"}, "")
            return (200, url, {}, "<html>")
        with mock.patch.object(m, "fetch", side_effect=fake):
            res = {c["check"]: c["status"] for c in m.pages_checks(CFG)}
        self.assertEqual(res["pages.org_redirect"], "FAIL")

    def test_network_error_is_reported_not_raised(self):
        with mock.patch.object(m, "fetch", return_value=(None, "URLError: down", {}, "")):
            self.assertTrue(all(c["status"] == "FAIL" for c in m.pages_checks(CFG)))

    def test_exit_code_only_on_fail(self):
        # the VS-WORLD lock alarm depends on today's date, so it is fixed here; lock_alarms has its own tests
        real = m.vsworld_lock_checks
        try:
            m.vsworld_lock_checks = lambda cfg: [m.check("voteshift.lock_due", "PASS", "fixed for the test")]
            self.assertEqual(m.main(["--offline"]), 0)
            m.vsworld_lock_checks = lambda cfg: [m.check("voteshift.lock_due", "FAIL", "fixed for the test")]
            self.assertEqual(m.main(["--offline"]), 1)
        finally:
            m.vsworld_lock_checks = real


if __name__ == "__main__":
    unittest.main()
