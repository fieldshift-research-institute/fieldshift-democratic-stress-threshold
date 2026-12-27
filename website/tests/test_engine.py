"""Regression tests for the FSRI Website Engine: the 45 cases of FSRI-WEB-AUTOMATION-001 section 26, plus negative
tests that inject faults and check that the gate catches them.

Run: python -I -m unittest discover -s website/tests -v      (from the repository root)
No test writes outside a temporary directory, talks to the network, or touches git refs. External writes are mocked.
A test that cannot run is reported as skipped with the reason, never as passed.
"""
import copy
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from fsri_engine import gate, policy, quotes, sync, voteshift, zenodo  # noqa: E402
from fsri_engine import registry as regmod  # noqa: E402
from fsri_engine.build import BuildBlocked, Builder, build, registry_digest, verify_artifact  # noqa: E402
from fsri_engine.components import Ctx, link  # noqa: E402
from fsri_engine.sanitize import UnsafeURL, check_url, esc, site_config  # noqa: E402
from fsri_engine.schema import validate  # noqa: E402
from fsri_engine.util import LockBusy, REGISTRY, WEBSITE, read_json, run_lock, sha256_bytes  # noqa: E402
import release  # noqa: E402

BASELINE_MAIN = read_json(WEBSITE / "publish_allowlist.json")["baseline_commit"]
KEPT_START_PAGES = set(read_json(WEBSITE / "publish_allowlist.json").get("kept_start_pages", {}).get("files", []))
LOCAL_EVIDENCE = os.environ.get("FSRI_LOCAL_EVIDENCE") == "1"
TMP = None
SITE = None
REPORT = None
PROTECTED_BEFORE = None


def setUpModule():
    global TMP, SITE, REPORT, PROTECTED_BEFORE
    TMP = Path(tempfile.mkdtemp(prefix="fsri-tests-"))
    SITE = TMP / "site"
    PROTECTED_BEFORE = gate.protected_hashes()
    build("preview", SITE)
    REPORT = gate.run(SITE, PROTECTED_BEFORE)


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


def page(name):
    return (SITE / name).read_text(encoding="utf-8")


def rewrite_manifest(site):
    """Make a tampered site self-consistent again, so that only the injected fault can fail the gate."""
    man = read_json(site / "build-manifest.json")
    files = {}
    for rel in sorted(p.relative_to(site).as_posix() for p in site.rglob("*") if p.is_file()):
        if rel != "build-manifest.json":
            files[rel] = {"sha256": sha256_bytes((site / rel).read_bytes()), "bytes": (site / rel).stat().st_size}
    man["files"] = files
    man["artifact_digest"] = sha256_bytes("".join(f"{k}\t{v['sha256']}\n" for k, v in files.items()).encode())
    (site / "build-manifest.json").write_text(json.dumps(man, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def tampered_site(name):
    dst = TMP / name
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(SITE, dst)
    return dst


def entry(**kw):
    e = {"id": "FSRI-TEST-1", "type": "project", "name": {"en": "Test", "sv": "Test"},
         "summary": {"en": "A summary.", "sv": "En sammanfattning."}, "publication_status": "PUBLISHED",
         "change_category": "C", "source_refs": [], "last_verified": "2026-12-04"}
    e.update(kw)
    return e


INACTIVE = {"verbatim_reuse": {"active": False, "mandate": None}, "automated_flows": {}}


def owner_approval(e, **kw):
    rec = {"entry_id": e["id"], "kind": "OWNER_DECISION", "content_sha256": policy.content_hash(e),
           "reference": "FSRI-B99", "approved_by": "Thomas Hedlund Leijon"}
    rec.update(kw)
    return {e["id"]: [rec]}


class T01_Identity(unittest.TestCase):
    def test_01_name_and_tagline_both_languages(self):
        for p in ("index.html", "index_sv.html", "about.html", "about_sv.html"):
            html = page(p)
            self.assertIn("FieldShift Research Institute", html, p)
            # Generated pages escape the apostrophe; the kept start pages (FSRI-B20) write it plainly.
            self.assertTrue("Expanding Humanity&#x27;s Atlas" in html or "Expanding Humanity's Atlas" in html, p)


class T02_Structure(unittest.TestCase):
    def test_02_shared_information_architecture(self):
        nav = site_config()["nav"]
        self.assertEqual(nav, ["home", "research", "publications", "data_tools", "methodology", "about"])
        for lang in ("", "_sv"):
            for base in ("index", "research", "publications", "data-tools", "methodology", "about"):
                if f"{base}{lang}.html" in KEPT_START_PAGES:
                    continue  # FSRI-B20: the live start page keeps its own section bar
                html = page(f"{base}{lang}.html")
                nav_html = html.split('id="site-nav"', 1)[1].split("</nav>", 1)[0]
                self.assertEqual(nav_html.count('aria-current="page"'), 1, f"{base}{lang}")
                self.assertEqual(nav_html.count("<li>"), 6)

    def test_03_language_parity(self):
        self.assertEqual(REPORT["checks"]["parity"]["status"], "PASS", REPORT["checks"]["parity"]["items"])

    def test_04_language_switch(self):
        self.assertIn('href="research_sv.html" hreflang="sv"', page("research.html"))
        self.assertIn('href="research.html" hreflang="en"', page("research_sv.html"))
        self.assertIn('href="../programmes/fieldshift.html" hreflang="en"', page("programmes/fieldshift_sv.html"))

    def test_05_historical_language_parameter(self):
        js = (SITE / "assets" / "fsri.js").read_text(encoding="utf-8")
        self.assertIn('params.get("lang")', js)
        self.assertIn('data-alt-sv="index_sv.html"', page("index.html"))
        self.assertIn('data-alt-en="index.html"', page("index_sv.html"))

    def test_06_historical_urls(self):
        rows = REPORT["url_matrix"]
        self.assertGreater(len(rows), 200)
        self.assertEqual([r["old"] for r in rows if not r["ok"]], [])
        self.assertTrue((SITE / "start-2026-12-02.html").exists())
        for src, dst in read_json(WEBSITE / "publish_allowlist.json")["archived_copies"].items():
            base = subprocess.run(["git", "-C", str(ROOT), "show", f"{BASELINE_MAIN}:{src}"],
                                  capture_output=True, check=True).stdout
            self.assertEqual((SITE / dst).read_bytes(), base, f"{dst} must be the baseline {src}, byte for byte")

    def test_07_anchors_and_relative_links(self):
        self.assertEqual(REPORT["checks"]["html"]["status"], "PASS", REPORT["checks"]["html"]["items"])
        for a in gate.LEGACY_ANCHORS:
            self.assertIn(f'id="{a}"', page("index.html"))
            self.assertIn(f'id="{a}"', page("index_sv.html"))


class T03_ResearchSurface(unittest.TestCase):
    def test_08_existing_dashboards_byte_identical(self):
        for f in ("dashboard.html", "dashboard_sv.html"):
            committed = subprocess.run(["git", "-C", str(ROOT), "show", f"HEAD:{f}"], capture_output=True, check=True).stdout
            self.assertEqual((SITE / f).read_bytes(), committed)

    def test_09_research_tools_listed_and_present(self):
        for e in read_json(REGISTRY / "tools.json")["entries"]:
            self.assertTrue((SITE / e["url"]).exists(), e["url"])
            self.assertIn(f'href="{e["url"]}"', page("data-tools.html"))

    def test_10_doi_and_zenodo_links(self):
        html = page("publications.html")
        for e in read_json(REGISTRY / "publications.json")["entries"]:
            self.assertIn(f'https://doi.org/{e["concept_doi"]}', html)
            for v in e["versions"]:
                self.assertIn(f'https://doi.org/{v["doi"]}', html)
        self.assertRaises(UnsafeURL, check_url, "https://doi.org/10.1234/not-zenodo")

    def test_11_research_artifacts_unchanged(self):
        self.assertEqual(gate.protected_hashes(), PROTECTED_BEFORE)
        self.assertEqual(REPORT["checks"]["research_integrity"]["status"], "PASS",
                         REPORT["checks"]["research_integrity"]["items"])

    def test_12_vsworld_hashes_unchanged(self):
        _sha, entries, _b, problems = voteshift.read_forecasts("HEAD")
        self.assertEqual(problems, [])
        reg = {e["id"]: e for e in read_json(REGISTRY / "forecasts.json")["entries"]}
        for e in entries:
            self.assertEqual(reg[e["id"]]["lock_sha256"], e["lock_sha256"])
            self.assertIn(e["lock_sha256"], page("forecasts.html"))


class T04_SyncAndBuild(unittest.TestCase):
    def _state(self):
        p = TMP / "state.json"
        p.write_text(json.dumps({"schema": "fsri-sync-state/1", "fingerprints": sync.fingerprints("HEAD")}), encoding="utf-8")
        return p

    def test_13_idempotent_registry_update(self):
        st = self._state()
        before = {p.name: p.read_bytes() for p in REGISTRY.glob("*.json")}
        r1 = sync.run(online=False, state_file=st, write=False)
        r2 = sync.run(online=False, state_file=st, write=False)
        self.assertEqual(r1["overall"], r2["overall"])
        self.assertEqual(before, {p.name: p.read_bytes() for p in REGISTRY.glob("*.json")})

    def test_14_duplicate_protection(self):
        reg = regmod.load()
        dup = copy.deepcopy(reg.by_type["projects"][0])
        reg.by_type["projects"].append(dup)
        reg.files["projects"]["entries"].append(dup)
        self.assertTrue(any("duplicate id" in e for e in regmod.check(reg)))

    def test_15_deterministic_build(self):
        other = TMP / "site2"
        build("preview", other)
        self.assertEqual(read_json(other / "build-manifest.json")["artifact_digest"],
                         read_json(SITE / "build-manifest.json")["artifact_digest"])

    def test_16_no_change_when_unchanged(self):
        self.assertEqual(sync.run(online=False, state_file=self._state(), write=False)["overall"], "NO_CHANGE")

    def test_17_new_approved_research_entry(self):
        e = entry()
        d = policy.decide(e, "production", owner_approval(e), INACTIVE, quotes.verify_entry)
        self.assertTrue(d.publish and not d.preview_only, d.reason)
        d2 = policy.decide(e, "production", {}, INACTIVE, quotes.verify_entry)
        self.assertFalse(d2.publish)

    def test_18_new_approved_publication_version(self):
        allow = read_json(REGISTRY / "zenodo_allowlist.json")
        concept = allow["concepts"][0]
        new = {"id": 99999999, "doi": "10.5281/zenodo.99999999", "conceptrecid": concept["concept_recid"],
               "conceptdoi": concept["concept_doi"], "files": [],
               "metadata": {"title": "New edition", "version": "3.0", "publication_date": "2027-01-15",
                            "creators": [{"name": allow["expected_creators"][0]}], "license": {"id": "cc-by-4.0"},
                            "resource_type": {"type": "publication"}}}
        listing = {"hits": {"total": 1, "hits": [new]}}
        with mock.patch.object(zenodo, "store_cached"):
            recs, events, problems = zenodo.reconcile(allowlist={"expected_creators": allow["expected_creators"],
                                                                  "concepts": [concept]},
                                                       fetch=lambda url: listing, online=True, sleep=lambda s: None)
        self.assertTrue(any(ev["class"] == "NEW_PUBLICATION" for ev in events))
        proj = zenodo.publications_projection(recs)["entries"][0]
        self.assertEqual(proj["versions"][-1]["recid"], "99999999")
        self.assertTrue(proj["versions"][-1]["latest"])
        self.assertGreaterEqual(len(proj["versions"]), 2, "earlier versions must stay listed")

    def test_19_new_verified_forecast(self):
        body = {"election_id": "2099-01-01_TST_test", "models": {}}
        good = dict(body, sha256=sha256_bytes(json.dumps(body, ensure_ascii=False, indent=1, sort_keys=True).encode()))
        self.assertTrue(voteshift.verify_lock(good))
        bad = dict(good, election_id="2099-01-02_TST_test")
        self.assertFalse(voteshift.verify_lock(bad))


class T05_Blocking(unittest.TestCase):
    def test_20_private_content_blocked(self):
        for state in ("PRIVATE", "INTERNAL_RESEARCH", "DRAFT", "WORKING_PAPER", "BLOCKED"):
            e = entry(publication_status=state)
            for mode in ("preview", "production"):
                self.assertFalse(policy.decide(e, mode, owner_approval(e), INACTIVE, quotes.verify_entry).publish)

    def test_21_missing_mandate_blocked(self):
        e = entry(verbatim=["name.en", "name.sv", "summary.en", "summary.sv"])
        rec = owner_approval(e, kind="PUBLISHED_SOURCE_VERBATIM")
        d = policy.decide(e, "production", rec, INACTIVE, lambda x: (True, "ok"))
        self.assertFalse(d.publish)
        self.assertIn("mandate", d.reason)
        flow = owner_approval(e, kind="AUTOMATED_FLOW", flow="vsworld-locked-forecasts")
        e2 = entry(change_category="B")
        flow = {e2["id"]: [dict(flow[e["id"]][0], content_sha256=policy.content_hash(e2))]}
        self.assertFalse(policy.decide(e2, "production", flow, INACTIVE, quotes.verify_entry).publish)
        ai = owner_approval(e, approved_by="Claude (assessment)")
        self.assertFalse(policy.decide(e, "production", ai, INACTIVE, quotes.verify_entry).publish)
        # The real policy now carries the FSRI-B19 mandate and the interface text is
        # approved, so take the mandate away and put the text back in review:
        # production must then refuse to build.
        b = Builder("production", TMP / "prod")
        b.policy = INACTIVE
        b.text = {lang: dict(t, publication_status="OWNER_REVIEW") for lang, t in b.text.items()}
        self.assertRaises(BuildBlocked, b.build)

    def test_22_changed_content_old_approval_blocked(self):
        e = entry()
        appr = owner_approval(e)
        e2 = entry(summary={"en": "A changed claim.", "sv": "Ett ändrat påstående."})
        d = policy.decide(e2, "production", appr, INACTIVE, quotes.verify_entry)
        self.assertFalse(d.publish)
        self.assertIn("content changed after approval", d.reason)
        e3 = entry(last_verified="2027-01-01")  # volatile field: the approval still holds
        self.assertTrue(policy.decide(e3, "production", appr, INACTIVE, quotes.verify_entry).publish)

    def test_23_streamlit_blocked(self):
        self.assertRaises(UnsafeURL, check_url, "https://fieldshift.streamlit.app/")
        s = tampered_site("t23")
        (s / "index.html").write_text(page("index.html").replace("</main>", '<a href="https://fieldshift.streamlit.app">x</a></main>'), encoding="utf-8")
        rewrite_manifest(s)
        res = gate.run(s, PROTECTED_BEFORE)
        self.assertEqual(res["checks"]["blocked_hosts"]["status"], "FAIL")
        self.assertEqual(res["overall"], "FAIL")

    def test_24_forbidden_business_links_blocked(self):
        s = tampered_site("t24")
        (s / "about.html").write_text(page("about.html").replace("</main>", "<p>zz-forbidden-example-identifier</p></main>"), encoding="utf-8")
        rewrite_manifest(s)
        with mock.patch.dict(os.environ, {"FSRI_SEPARATION_PATTERN": r"zz-forbidden-example-\w+"}):
            res = gate.run(s, PROTECTED_BEFORE)
        self.assertEqual(res["checks"]["separation"]["status"], "FAIL")
        with mock.patch.dict(os.environ, {"FSRI_SEPARATION_PATTERN": ""}):
            self.assertEqual(gate.run(SITE, PROTECTED_BEFORE)["checks"]["separation"]["status"], "BLOCKED")

    def test_25_university_names_blocked(self):
        s = tampered_site("t25")
        (s / "about_sv.html").write_text(page("about_sv.html").replace("</main>", "<p>" + "K" + "arlstads universitet</p></main>"), encoding="utf-8")
        rewrite_manifest(s)
        self.assertEqual(gate.run(s, PROTECTED_BEFORE)["checks"]["affiliations"]["status"], "FAIL")
        self.assertEqual(REPORT["checks"]["affiliations"]["status"], "PASS")

    def test_26_schema_error(self):
        schema = read_json(WEBSITE / "schemas" / "projects.schema.json")
        data = copy.deepcopy(read_json(REGISTRY / "projects.json"))
        data["entries"][0]["publication_status"] = "SOMETIMES"
        self.assertTrue(validate(data, schema))
        data = copy.deepcopy(read_json(REGISTRY / "projects.json"))
        data["entries"][0]["unexpected_field"] = 1
        self.assertTrue(validate(data, schema))

    def test_27_missing_language_field(self):
        reg = regmod.load()
        reg.by_type["projects"][0]["summary"] = {"en": "Only English", "sv": ""}
        self.assertTrue(any("missing language field summary.sv" in e for e in regmod.check(reg)))

    def test_28_broken_internal_link(self):
        s = tampered_site("t28")
        (s / "research.html").write_text(page("research.html").replace("</main>", '<a href="no-such-page.html">x</a></main>'), encoding="utf-8")
        rewrite_manifest(s)
        res = gate.run(s, PROTECTED_BEFORE)
        self.assertEqual(res["checks"]["html"]["status"], "FAIL")
        self.assertTrue(any("broken link" in i for i in res["checks"]["html"]["items"]))


class T05b_OwnerApprovedPartialVerbatim(unittest.TestCase):
    """An owner decision bound to the content hash covers a partial verbatim claim; quoted fields still must match."""

    class _Reg:
        def __init__(self, entries):
            self._e = entries

        def all(self):
            return iter(self._e)

    def _hexagon(self, **kw):
        src = next(e for e in read_json(REGISTRY / "projects.json")["entries"] if e["id"] == "FSRI-PRJ-HEXAGON")
        e = copy.deepcopy(src)
        e.update(publication_status="APPROVED_FOR_PUBLICATION", **kw)
        return e

    def test_owner_decision_covers_partial_claim(self):
        e = self._hexagon()
        self.assertFalse(quotes.verify_entry(e)[0], "fixture must have an incomplete verbatim claim")
        r = gate.check_verbatim(self._Reg([e]), owner_approval(e), INACTIVE)
        self.assertEqual(r["status"], "PASS", r["items"])

    def test_without_owner_decision_still_fails(self):
        e = self._hexagon()
        self.assertEqual(gate.check_verbatim(self._Reg([e]), {}, INACTIVE)["status"], "FAIL")
        ai = owner_approval(e, approved_by="Claude (assessment)")
        self.assertEqual(gate.check_verbatim(self._Reg([e]), ai, INACTIVE)["status"], "FAIL")
        stale = owner_approval(e, content_sha256="0" * 64)
        self.assertEqual(gate.check_verbatim(self._Reg([e]), stale, INACTIVE)["status"], "FAIL")

    def test_wrong_quote_fails_even_with_owner_decision(self):
        e = self._hexagon()
        e["summary"] = dict(e["summary"], en=e["summary"]["en"] + " Invented addition.")
        r = gate.check_verbatim(self._Reg([e]), owner_approval(e), INACTIVE)
        self.assertEqual(r["status"], "FAIL", r["items"])


class T06_Resilience(unittest.TestCase):
    def test_29_external_source_error(self):
        def boom(url):
            raise zenodo.SourceUnavailable("HTTP 503")
        allow = read_json(REGISTRY / "zenodo_allowlist.json")
        recs, events, problems = zenodo.reconcile(allowlist=allow, fetch=boom, online=True, sleep=lambda s: None)
        self.assertTrue(all(ev["class"] == "SOURCE_UNAVAILABLE" for ev in events))
        self.assertTrue(all(recs[c["concept_recid"]][1] for c in allow["concepts"]), "cached versions are kept")

    def test_30_partial_sync_failure(self):
        allow = read_json(REGISTRY / "zenodo_allowlist.json")
        good_concept = allow["concepts"][0]

        def fetch(url):
            if good_concept["known_versions"][-1] in url:
                return {"hits": {"total": 0, "hits": []}}
            raise zenodo.SourceUnavailable("timeout")
        with mock.patch.object(zenodo, "store_cached"):
            recs, events, problems = zenodo.reconcile(allowlist=allow, fetch=fetch, online=True, sleep=lambda s: None)
        self.assertEqual(sum(1 for e in events if e["class"] == "SOURCE_UNAVAILABLE"), len(allow["concepts"]) - 1)
        self.assertTrue(recs[good_concept["concept_recid"]][1])

    def test_31_concurrent_research_runs(self):
        with run_lock("sync", lock_dir=TMP / "locks"):
            with self.assertRaises(LockBusy):
                with run_lock("sync", lock_dir=TMP / "locks"):
                    pass
        with run_lock("sync"):
            self.assertRaises(LockBusy, sync.run, online=False, write=False, state_file=TMP / "s31.json")

    def test_32_concurrent_builds(self):
        with run_lock("build"):
            self.assertRaises(LockBusy, build, "preview", TMP / "site32")

    def test_33_stale_release_candidate(self):
        store = TMP / "store33"
        digest = release.candidate(SITE, store, allow_preview=True)
        with self.assertRaises(release.ReleaseError):
            release.deploy(store, TMP / "www33", digest, allow_preview=True, current_registry="0" * 64)
        release.deploy(store, TMP / "www33", digest, allow_preview=True, current_registry=registry_digest())

    def test_34_wrong_artifact_hash(self):
        s = tampered_site("t34")
        with open(s / "methodology.html", "a", encoding="utf-8") as fh:
            fh.write("<!-- changed -->")
        self.assertIn("changed file methodology.html", verify_artifact(s))
        self.assertEqual(gate.run(s, PROTECTED_BEFORE)["checks"]["artifact"]["status"], "FAIL")
        store = TMP / "store34"
        d = release.candidate(SITE, store, allow_preview=True)
        with open(store / "candidates" / d / "index.html", "a", encoding="utf-8") as fh:
            fh.write("x")
        self.assertRaises(release.ReleaseError, release.deploy, store, TMP / "www34", d, True)

    def test_35_failed_deployment_leaves_live_folder(self):
        store, www = TMP / "store35", TMP / "www35"
        d = release.candidate(SITE, store, allow_preview=True)
        release.deploy(store, www, d, allow_preview=True)
        before = verify_artifact(www)
        with mock.patch.object(release, "verify_artifact", side_effect=[[], ["simulated copy error"]]):
            self.assertRaises(release.ReleaseError, release.deploy, store, www, d, True)
        self.assertEqual(verify_artifact(www), before)
        self.assertEqual(before, [])
        self.assertRaises(release.ReleaseError, release.candidate, SITE, TMP / "store35b")  # preview is no candidate

    def test_36_rollback_local(self):
        store, www = TMP / "store36", TMP / "www36"
        a = release.candidate(SITE, store, allow_preview=True)
        s = tampered_site("t36")
        with open(s / "about.html", "a", encoding="utf-8") as fh:
            fh.write("<!-- release B -->")
        rewrite_manifest(s)
        b = release.candidate(s, store, allow_preview=True)
        release.deploy(store, www, a, allow_preview=True)
        release.deploy(store, www, b, allow_preview=True)
        self.assertEqual(read_json(www / "build-manifest.json")["artifact_digest"], b)
        release.rollback(store, www)
        self.assertEqual(read_json(www / "build-manifest.json")["artifact_digest"], a)
        self.assertEqual(verify_artifact(www), [])
        h = release.health(None, REPORT, www)
        self.assertIn(h["overall"], release.HEALTH)
        with open(www / "index.html", "a", encoding="utf-8") as fh:
            fh.write("x")
        self.assertEqual(release.health(None, REPORT, www)["components"]["deployment"]["status"], "ROLLBACK_REQUIRED")


class T07_Leaks(unittest.TestCase):
    def test_37_secret_leak_in_artifact(self):
        self.assertEqual(REPORT["checks"]["secrets"]["status"], "PASS")
        s = tampered_site("t37")
        fake = "gh" + "p_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8"
        (s / "assets" / "leak.js").write_text(f"var t = '{fake}';", encoding="utf-8")
        rewrite_manifest(s)
        self.assertEqual(gate.run(s, PROTECTED_BEFORE)["checks"]["secrets"]["status"], "FAIL")

    def test_38_private_metadata_in_artifact(self):
        s = tampered_site("t38")
        (s / "publications.html").write_text(page("publications.html").replace("</main>", r"<p>C:\Users\someone\OneDrive\x</p></main>"), encoding="utf-8")
        rewrite_manifest(s)
        self.assertEqual(gate.run(s, PROTECTED_BEFORE)["checks"]["private_paths"]["status"], "FAIL")
        man = read_json(SITE / "build-manifest.json")
        self.assertNotIn("Users", json.dumps(man))

    def test_39_html_injection_from_external_source(self):
        allow = read_json(REGISTRY / "zenodo_allowlist.json")
        concept = allow["concepts"][0]
        raw = {"id": 1, "doi": "10.5281/zenodo.1", "conceptrecid": concept["concept_recid"], "files": [],
               "metadata": {"title": '<script>alert(1)</script>Title" onmouseover="x', "version": "1",
                            "publication_date": "2027-01-01", "creators": [{"name": allow["expected_creators"][0]}]}}
        clean = zenodo.sanitise(raw, concept, allow["expected_creators"])
        self.assertNotIn("<script", clean["title"])
        self.assertNotIn('"', esc(clean["title"]))
        ctx = Ctx("en", read_json(WEBSITE / "content" / "en" / "site.json"), "home", "index.html", site_config(), True,
                  {"registry_digest": "0" * 64})
        self.assertRaises(UnsafeURL, link, ctx, "javascript:alert(1)", "x")
        self.assertRaises(UnsafeURL, check_url, "https://evil.example/")
        self.assertRaises(UnsafeURL, check_url, "//doi.org/10.5281/zenodo.1")
        bad = dict(raw, conceptrecid="123")
        self.assertRaises(zenodo.Rejected, zenodo.sanitise, bad, concept, allow["expected_creators"])


def _chrome():
    """CHROME_PATH first; then a local Playwright Chromium (Windows); then Chrome or Chromium on PATH.

    google-chrome-stable comes before chromium because on Ubuntu `chromium-browser` can be a snap shim.
    """
    env = os.environ.get("CHROME_PATH")
    if env:
        return env
    base = Path(os.environ.get("LOCALAPPDATA", "")) / "ms-playwright"
    for p in sorted(base.glob("chromium_headless_shell-*/*/headless_shell.exe")) + sorted(base.glob("chromium-*/*/chrome.exe")):
        return str(p)
    for name in ("google-chrome-stable", "google-chrome", "chromium", "chromium-browser"):
        if shutil.which(name):
            return shutil.which(name)
    return None


class T07b_NameForm(unittest.TestCase):
    """FSRI-B16: FieldShift is one word. No trademark sign (owner request 2026-12-08)."""

    def test_two_word_form_fails_the_gate(self):
        self.assertEqual(REPORT["checks"]["name_form"]["status"], "PASS", REPORT["checks"]["name_form"]["items"])
        s = tampered_site("t16a")
        (s / "about.html").write_text(page("about.html").replace("</main>", "<p>Field Shift Research Institute</p></main>"),
                                      encoding="utf-8")
        rewrite_manifest(s)
        res = gate.run(s, PROTECTED_BEFORE)["checks"]["name_form"]
        self.assertEqual(res["status"], "FAIL")
        self.assertTrue(any("about.html" in i for i in res["items"]))

    def test_start_pages_carry_name_and_tagline(self):
        for p in ("index.html", "index_sv.html"):
            html = page(p)
            self.assertIn("FieldShift Research Institute", html, p)
            self.assertNotRegex(html, r"Field[ -]Shift")

    def test_start_pages_lead_to_all_research_modules(self):
        """Owner request 2026-12-27: menu, hero and site map link to the laboratory, in the reader's language."""
        base = "https://fieldshift.org/"
        en, sv = "laboratory/index.html", "laboratory/index_sv.html"
        for p, own in (("index.html", en), ("index_sv.html", sv)):
            link = f'href="{base}{own}" data-href-en="{base}{en}" data-href-sv="{base}{sv}"'
            self.assertEqual(page(p).count(link), 3, p)
            self.assertIn("<main", page(own), "the linked page is part of the built site")

    def test_no_trademark_sign_anywhere(self):
        """Owner request 2026-12-08: no trademark sign on fieldshift.org; the gate fails if one comes back."""
        from fsri_engine.components import wordmark
        self.assertNotIn("\u2122", wordmark("span"))
        self.assertNotIn("\u2122", wordmark("p", stacked=True))
        self.assertEqual(REPORT["checks"]["no_trademark"]["status"], "PASS", REPORT["checks"]["no_trademark"]["items"])
        for name in ("index.html", "index_sv.html", "about.html", "about_sv.html"):
            self.assertNotIn("\u2122", page(name), name)
        self.assertIn("\u00a9 2026 FieldShift.org", page("about.html"))

    def test_trademark_sign_fails_the_gate(self):
        for k, mark in enumerate(("\u2122", "&trade;", "&#8482;", "&#x2122;", "\\u2122")):
            s = tampered_site(f"tm{k}")
            (s / "about.html").write_text(page("about.html").replace("</main>", f"<p>FieldShift{mark}</p></main>"),
                                          encoding="utf-8")
            rewrite_manifest(s)
            res = gate.run(s, PROTECTED_BEFORE)["checks"]["no_trademark"]
            self.assertEqual(res["status"], "FAIL", mark)
            self.assertTrue(any("about.html" in i for i in res["items"]), mark)

    def test_verbatim_accepts_only_the_name_form(self):
        self.assertEqual(quotes.normalise("Field Shift Research Institute"), quotes.normalise("FieldShift\u2122 Research Institute"))
        self.assertNotEqual(quotes.normalise("Field Shift Research Institute"), quotes.normalise("FieldShift Research Centre"))


class T08_Browser(unittest.TestCase):
    """Cases 40-43 run in a real headless Chromium over the DevTools protocol (website/tests/browser/cdp_check.mjs)."""
    report = None

    @classmethod
    def setUpClass(cls):
        chrome, node = _chrome(), shutil.which("node")
        if not chrome or not node:
            missing = f"no headless Chromium ({chrome!r}) or Node.js ({node!r})"
            if os.environ.get("CI"):
                raise AssertionError(f"{missing} on CI: the browser cases must run here")
            raise unittest.SkipTest(f"{missing}: browser cases NOT RUN (not a pass)")
        out = TMP / "browser"
        (out / "browser-report.json").unlink(missing_ok=True)
        res = subprocess.run([node, str(WEBSITE / "tests" / "browser" / "cdp_check.mjs"), chrome, str(SITE), str(out)],
                             capture_output=True, text=True, timeout=900)
        if not (out / "browser-report.json").exists():
            raise AssertionError(f"browser check did not run (exit {res.returncode}, chrome {chrome}): "
                                 f"{res.stderr[-1500:]}")
        cls.report = read_json(out / "browser-report.json")

    def test_40_keyboard_navigation(self):
        k = self.report["keyboard"]
        self.assertRegex(k["desktop_path"][0]["text"], "Skip")
        self.assertEqual(k["skip_link_target"], "main")
        self.assertTrue(all(s["outline"] for s in k["desktop_path"] if s["visible"]))
        self.assertEqual(k["mobile_menu"]["expanded_after_enter"], "true")
        self.assertEqual(k["mobile_menu"]["expanded_after_escape"], "false")

    def test_41_wcag_where_applicable(self):
        self.assertEqual(REPORT["checks"]["html"]["status"], "PASS")
        for p, widths in self.report["pages"].items():
            for w, m in widths.items():
                self.assertEqual(m["h1"], 1, f"{p}@{w}")
                self.assertIn(m["lang"], ("en", "sv"))
        css = (WEBSITE / "assets" / "fsri.css").read_text(encoding="utf-8")
        self.assertIn("prefers-reduced-motion", css)
        self.assertIn(":focus-visible", css)

    def test_42_responsive(self):
        bad = [f for f in self.report["failures"] if "overflow" in f]
        self.assertEqual(bad, [])
        self.assertEqual(sorted(int(w) for w in self.report["widths"]), [320, 375, 768, 1024, 1440, 1920])

    def test_43_javascript_errors(self):
        self.assertEqual(self.report["errors"], [])
        self.assertTrue(all(v.split("#")[1] == "voteshift" for v in self.report["lang_redirect"].values()))
        self.assertEqual(self.report["failures"], [])


class T08b_BrowserLaunchFailsLoudly(unittest.TestCase):
    """A browser that cannot start must fail with a clear message, never hang or pass silently."""

    def test_missing_browser_binary_fails_clearly(self):
        node = shutil.which("node")
        if not node:
            if os.environ.get("CI"):
                self.fail("Node.js missing on CI")
            self.skipTest("no Node.js: NOT RUN (not a pass)")
        out = TMP / "browser-missing"
        res = subprocess.run([node, str(WEBSITE / "tests" / "browser" / "cdp_check.mjs"),
                              str(TMP / "no-such-chrome-binary"), str(SITE), str(out)],
                             capture_output=True, text=True, timeout=120)
        self.assertEqual(res.returncode, 3, res.stderr)
        self.assertIn("chrome could not be launched", res.stderr)
        self.assertFalse((out / "browser-report.json").exists())


class T09_External(unittest.TestCase):
    def test_44_main_unchanged(self):
        if not LOCAL_EVIDENCE:
            self.skipTest("set FSRI_LOCAL_EVIDENCE=1 to compare against the recorded baseline (NOT RUN, not a pass)")
        for ref in ("refs/heads/main", "refs/remotes/origin/main"):
            sha = subprocess.run(["git", "-C", str(ROOT), "rev-parse", ref], capture_output=True, text=True).stdout.strip()
            self.assertEqual(sha, BASELINE_MAIN, ref)

    def test_45_external_refs_and_systems_untouched(self):
        """The whole offline sync + build + gate cycle opens no network connection and leaves git refs as they were."""
        refs = subprocess.run(["git", "-C", str(ROOT), "for-each-ref", "--format=%(refname) %(objectname)"],
                              capture_output=True, text=True).stdout
        calls = []

        def guard(*a, **k):
            calls.append(a)
            raise OSError("network disabled in tests")
        with mock.patch.object(socket, "create_connection", guard), mock.patch.object(socket.socket, "connect", guard):
            sync.run(online=False, write=False, state_file=TMP / "s45.json")
            build("preview", TMP / "site45")
            gate.run(TMP / "site45", PROTECTED_BEFORE)
        self.assertEqual(calls, [])
        after = subprocess.run(["git", "-C", str(ROOT), "for-each-ref", "--format=%(refname) %(objectname)"],
                               capture_output=True, text=True).stdout
        self.assertEqual(refs, after)
        wf = (ROOT / ".github" / "workflows")
        for f in wf.glob("fsri-*.yml"):
            text = f.read_text(encoding="utf-8")
            if "deploy-pages" in text:
                self.assertIn("vars.FSRI_PRODUCTION_AUTHORIZED == 'true'", text, f.name)


class T10_GateOverall(unittest.TestCase):
    def test_gate_has_no_fail_on_preview(self):
        fails = {k: c["items"][:3] for k, c in REPORT["checks"].items() if c["status"] == "FAIL"}
        self.assertEqual(fails, {})

    def test_preview_is_never_deployable(self):
        self.assertEqual(REPORT["checks"]["deployable"]["status"], "BLOCKED")

    def test_verbatim_quotes_hold(self):
        self.assertEqual(REPORT["checks"]["verbatim"]["status"], "PASS", REPORT["checks"]["verbatim"]["items"])
        e = copy.deepcopy(regmod.load().by_type["statements"][0])
        e["summary"]["en"] += " An added sentence."
        self.assertFalse(quotes.verify_entry(e)[0])

    def test_concurrent_lock_threads(self):
        results = []

        def worker():
            try:
                with run_lock("thread-test", lock_dir=TMP / "tl"):
                    threading.Event().wait(0.3)
                    results.append("ran")
            except LockBusy:
                results.append("busy")
        ts = [threading.Thread(target=worker) for _ in range(4)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.assertEqual(results.count("ran"), 1)


if __name__ == "__main__":
    unittest.main()
