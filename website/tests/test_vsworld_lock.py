"""VS-WORLD: lock rules (population, window, no overwrite), the monitor's lock alarm and the RFC 3161 request.

Offline: no network call is made. The timestamp test only checks the DER request and the status parser.
"""
import datetime as dt
import hashlib
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import fsri_monitor as mon  # noqa: E402

_spec = importlib.util.spec_from_file_location("vsworld_under_test", ROOT / "voteshift-world" / "vsworld.py")
vs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vs)
sys.modules.setdefault("vsworld", vs)
_spec2 = importlib.util.spec_from_file_location("vsworld_autolock_under_test", ROOT / "voteshift-world" / "autolock.py")
al = importlib.util.module_from_spec(_spec2)
_spec2.loader.exec_module(al)

UTC = dt.timezone.utc
POP = dt.date(2026, 12, 8)


def election(day, iso3="DMA", office="legislative", **extra):
    return {"country": "Test", "iso3": iso3, "office": office, "date": day, "date_status": "scheduled",
            "runoff_date": None, **extra}


class LockRules(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write_input(self, day):
        e = {"id": f"{day}_TST_legislative", "country": "Test", "iso3": "TST", "office": "legislative", "date": day,
             "threshold": None, "competitive": True, "parties": [{"id": "A", "name": "A"}, {"id": "B", "name": "B"}],
             "previous": {"date": "2022-01-01", "shares": {"A": 55.0, "B": 45.0}}, "polls": []}
        p = self.dir / f"{e['id']}.json"
        p.write_text(json.dumps(e), encoding="utf-8")
        return p

    def lock(self, path, when):
        return vs.lock(path, now=dt.datetime(*when, tzinfo=UTC), locks_dir=self.dir / "locks")

    def test_election_before_the_population_is_refused(self):
        with self.assertRaisesRegex(SystemExit, "utanför protokollets urval"):
            self.lock(self.write_input("2026-12-05"), (2026, 12, 2, 1, 0))

    def test_window_too_early_ok_and_too_late(self):
        path = self.write_input("2026-12-16")
        with self.assertRaisesRegex(SystemExit, "för tidigt"):
            self.lock(path, (2026, 12, 8, 23, 0))
        out = self.lock(path, (2026, 12, 14, 5, 15))
        self.assertTrue(vs.verify(out))
        with self.assertRaisesRegex(SystemExit, "redan låst"):
            self.lock(path, (2026, 12, 15, 5, 0))
        late = self.write_input("2026-12-17")
        with self.assertRaisesRegex(SystemExit, "för sent"):
            self.lock(late, (2026, 12, 17, 0, 1))

    def test_published_lock_still_verifies(self):
        for p in (ROOT / "voteshift-world" / "locks").glob("*.json"):
            self.assertTrue(vs.verify(p), p.name)


class NewCandidates(unittest.TestCase):
    """Protocol v1.1 (deviations.md D5): model_fallback_new, and v1 forecasts that must not move."""

    CONFIG = ROOT / "voteshift-world" / "config"

    def forecast(self, previous, ids=None, polls=(), **extra):
        ids = ids or list(previous)
        e = {"id": "2027-06-01_TST_presidential", "country": "Test", "office": "presidential", "date": "2027-06-01",
             "parties": [{"id": j, "name": j} for j in ids], "previous": {"shares": previous}, "polls": list(polls), **extra}
        return vs.forecast(e, 7)

    def test_both_protocol_versions_match_their_locks_and_v1_is_unchanged(self):
        for name in ("protocol", "protocol_v1_1"):
            lock = json.loads((self.CONFIG / f"{name}.lock").read_text(encoding="utf-8"))
            self.assertEqual(hashlib.sha256((self.CONFIG / lock["file"]).read_bytes()).hexdigest(), lock["sha256"])
        v1 = json.loads((self.CONFIG / "protocol.lock").read_text(encoding="utf-8"))["sha256"]
        self.assertEqual(v1, "9b0e6b1ac82c3b7183b860d94297c2109eb57cfd2ef0a129e70a2afbea28f5b4")
        self.assertNotEqual(vs.PROTOCOL_SHA, v1)

    def test_committed_v1_forecasts_are_reproduced_except_where_the_new_rule_applies(self):
        base = ROOT / "voteshift-world"
        same = 0
        for p in sorted((base / "locks").glob("*.json")):
            lock = json.loads(p.read_text(encoding="utf-8"))
            raw = (base / "data" / "polls" / p.name).read_bytes()
            if hashlib.sha256(raw).hexdigest() != lock["input_sha256"] or lock["protocol_sha256"] == vs.PROTOCOL_SHA:
                continue
            seed = int(hashlib.sha256(lock["id"].encode()).hexdigest(), 16) % 100000
            now = vs.forecast(json.loads(raw), seed)
            self.assertEqual(now["models"]["M0_previous"], lock["models"]["M0_previous"], p.name)
            if now["group"] == "b_new":
                self.assertEqual(lock["id"], "2026-12-27_SRB_presidential")
            else:
                self.assertEqual(now["models"]["VoteShift"], lock["models"]["VoteShift"], p.name)
            same += 1
        self.assertGreaterEqual(same, 1)

    def test_only_new_candidates_share_the_vote_equally(self):
        f = self.forecast({"A": 0, "B": 0, "C": 0, "OTH": 100}, ballot_complete=True)
        m = f["models"]["VoteShift"]
        self.assertEqual(f["group"], "b_new")
        self.assertEqual((m["shares"]["OTH"], m["winner_probs"]["OTH"], m["interval80"]["OTH"]), (0, 0, [0.0, 0.0]))
        for j in "ABC":
            self.assertAlmostEqual(m["shares"][j], 33.33, places=2)
            self.assertAlmostEqual(m["winner_probs"][j], 1 / 3, delta=0.02)
            self.assertAlmostEqual(m["interval80"][j][0], 5.1, delta=1)    # Beta(1, 2): 1 - sqrt(0.9)
            self.assertAlmostEqual(m["interval80"][j][1], 68.4, delta=1)   # Beta(1, 2): 1 - sqrt(0.1)
        self.assertEqual(f["models"]["M0_previous"]["winner_probs"]["OTH"], 1.0)

    def test_a_small_returning_candidate_keeps_its_share(self):
        m = self.forecast({"A": 2.1, "B": 0, "C": 0, "OTH": 97.9}, ballot_complete=True)["models"]["VoteShift"]
        self.assertEqual(m["shares"], {"A": 2.1, "B": 48.95, "C": 48.95, "OTH": 0.0})
        self.assertLess(m["winner_probs"]["A"], 0.01)

    def test_incomplete_ballot_counts_others_as_one_new_candidate(self):
        f = self.forecast({"A": 0, "B": 0, "OTH": 100})
        self.assertAlmostEqual(f["models"]["VoteShift"]["shares"]["OTH"], 33.33, places=2)
        self.assertEqual(len(f["notes"]), 1)

    def test_the_limit_is_strictly_below_fifty_percent(self):
        self.assertEqual(self.forecast({"A": 50, "B": 0, "OTH": 50}, ballot_complete=True)["group"], "b")
        self.assertEqual(self.forecast({"A": 49.9, "B": 0, "OTH": 50.1}, ballot_complete=True)["group"], "b_new")

    def test_complete_ballot_without_new_candidates_is_normalised(self):
        m = self.forecast({"A": 30, "B": 10, "OTH": 60}, ballot_complete=True)["models"]["VoteShift"]
        self.assertEqual(m["shares"], {"A": 75.0, "B": 25.0, "OTH": 0.0})

    def test_polls_and_non_competitive_elections_keep_their_groups(self):
        polls = [{"pollster": f"P{i}", "field_end": "2027-05-20", "published": "2027-05-21", "n": 1000,
                  "shares": {"A": 60, "B": 40, "OTH": 0}} for i in range(3)]
        prev = {"A": 0, "B": 0, "OTH": 100}
        self.assertEqual(self.forecast(prev, polls=polls, ballot_complete=True)["group"], "a")
        self.assertEqual(self.forecast(prev, competitive=False, ballot_complete=True)["group"], "c")


class ForecastPageText(unittest.TestCase):
    """The forecasts page explains the rule that made the forecast and names the winner of a scored election."""

    def test_texts_in_both_languages(self):
        from fsri_engine.build import fallback_text, outcome_text
        for lang in ("en", "sv"):
            t = json.loads((ROOT / "website" / "content" / lang / "site.json").read_text(encoding="utf-8"))["pages"]["forecasts"]
            old = {"kind": "fallback", "label": "reservmodell – inga mätningar"}
            new = {"kind": "fallback", "label": "reservmodell – nya kandidater, ingen information om styrkeförhållandet"}
            self.assertEqual(fallback_text(t, old), t["fallback"])
            self.assertEqual(fallback_text(t, new), t["fallback_new"])
            self.assertEqual(fallback_text(t, {"kind": "polls"}), "")
            self.assertEqual(outcome_text(t, {"score": None}), t["outcome_pending"])
            self.assertTrue(outcome_text(t, {"score": {"winner": "DLP"}}).endswith(": DLP"))


class LockAlarm(unittest.TestCase):
    def alarms(self, elections, today, locked=(), not_locked=(), inputs=()):
        return [(d["id"], d["kind"]) for d in
                mon.lock_alarms(elections, set(locked), set(not_locked), today, POP, set(inputs))]

    def test_dominica_input_and_lock_deadlines(self):
        dma = [election("2026-12-16")]  # lock day 2026-12-09
        eid = "2026-12-16_DMA_legislative"
        self.assertEqual(self.alarms(dma, dt.date(2026, 12, 6)), [])
        self.assertEqual(self.alarms(dma, dt.date(2026, 12, 7)), [(eid, "no_input")])
        self.assertEqual(self.alarms(dma, dt.date(2026, 12, 7), inputs=[eid]), [])
        self.assertEqual(self.alarms(dma, dt.date(2026, 12, 9), inputs=[eid]), [])
        self.assertEqual(self.alarms(dma, dt.date(2026, 12, 10), inputs=[eid]), [(eid, "not_locked")])
        self.assertEqual(self.alarms(dma, dt.date(2026, 12, 10), locked=[eid]), [])
        self.assertEqual(self.alarms(dma, dt.date(2026, 12, 20), not_locked=[eid]), [])

    def test_outside_population_unscheduled_and_unconfirmed_runoff_are_ignored(self):
        today = dt.date(2027, 3, 1)
        elections = [election("2026-12-05", "GMB", "presidential"),
                     election("2027-01-27", "KGZ", "presidential", runoff_date="2027-02-10"),
                     {**election("2027-02-11", "SSD"), "date_status": "tentative"},
                     {**election(None, "XXX")}]
        self.assertEqual(self.alarms(elections, today, locked=["2027-01-27_KGZ_presidential"]), [])
        confirmed = [election("2027-01-27", "KGZ", "presidential", runoff_date="2027-02-10", runoff_needed=True)]
        self.assertEqual(self.alarms(confirmed, today, locked=["2027-01-27_KGZ_presidential"]),
                         [("2027-02-10_KGZ_presidential-r2", "not_locked")])

    def test_monitor_checks_pass_on_the_repository(self):
        cfg = json.loads(mon.CONFIG.read_text(encoding="utf-8"))
        statuses = {c["check"]: c["status"] for c in mon.vsworld_lock_checks(cfg)}
        self.assertEqual(statuses["voteshift.lock_hashes"], "PASS")


class Autolock(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        (self.base / "data" / "polls").mkdir(parents=True)
        (self.base / "locks").mkdir()
        cal = {"elections": [election("2026-12-16"), election("2026-12-27", "SRB", "presidential"),
                             election("2026-12-05", "GMB", "presidential")]}
        (self.base / "data" / "calendar_test.json").write_text(json.dumps(cal), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, eid, day):
        (self.base / "data" / "polls" / f"{eid}.json").write_text(json.dumps({"id": eid, "date": day}), encoding="utf-8")

    def due(self, today):
        return [p.stem for p in al.due(self.base, today)]

    def test_locks_after_the_lock_time_until_the_day_before(self):
        self.put("2026-12-16_DMA_legislative", "2026-12-16")
        self.assertEqual(self.due(dt.date(2026, 12, 9)), [])           # lock day: 23:59 UTC not yet passed
        self.assertEqual(self.due(dt.date(2026, 12, 10)), ["2026-12-16_DMA_legislative"])
        self.assertEqual(self.due(dt.date(2026, 12, 15)), ["2026-12-16_DMA_legislative"])
        self.assertEqual(self.due(dt.date(2026, 12, 16)), [])           # election day: too late
        (self.base / "locks" / "2026-12-16_DMA_legislative.json").write_text("{}", encoding="utf-8")
        self.assertEqual(self.due(dt.date(2026, 12, 12)), [])           # never twice

    def test_inputs_not_in_the_calendar_or_outside_the_population_are_skipped(self):
        self.put("2026-12-20_DMA_legislative", "2026-12-20")          # moved date: not in the calendar
        self.put("2026-12-05_GMB_presidential", "2026-12-05")
        self.assertEqual(self.due(dt.date(2026, 12, 14)), [])
        self.assertEqual(self.due(dt.date(2026, 12, 1)), [])


class TimestampRequest(unittest.TestCase):
    def test_request_is_der_with_sha256_imprint(self):
        data = b"vsworld"
        req = vs.stamp_request(data, nonce=5)
        self.assertEqual(req[0], 0x30)
        self.assertEqual(req[1], len(req) - 2)
        self.assertIn(bytes.fromhex("0609608648016503040201"), req)
        self.assertIn(__import__("hashlib").sha256(data).digest(), req)
        self.assertTrue(req.endswith(b"\x01\x01\xff"))

    def test_status_parser(self):
        granted = bytes.fromhex("3009300302010030020500")
        rejected = bytes.fromhex("30053003020102")
        self.assertEqual(vs.stamp_status(granted), 0)
        self.assertEqual(vs.stamp_status(rejected), 2)
        self.assertIsNone(vs.stamp_status(b""))


class ScoreGroupsOnThePage(unittest.TestCase):
    """Every score group vsworld.py can assign has a label in both languages and a table on voteshift.html."""

    def test_every_group_is_shown(self):
        import re
        code = (ROOT / "voteshift-world" / "vsworld.py").read_text(encoding="utf-8")
        page = (ROOT / "voteshift.html").read_text(encoding="utf-8")
        assigned = {g for line in code.splitlines() if 'res["group"] =' in line
                    for g in re.findall(r'"([a-z_]+)"(?= if| *$|\s*#)', line.split("=", 1)[1])}
        self.assertLessEqual({"a", "b", "b_new", "c"}, assigned)
        shown = set(re.findall(r"'([a-z_]+)'", re.search(r"var gs=\[([^\]]*)\]", page).group(1)))
        self.assertEqual(shown, assigned)
        labels = [set(re.findall(r"([a-z_]+):", x)) for x in re.findall(r"groups:\{([^}]*)\}", page)]
        self.assertEqual(labels, [assigned, assigned])
        self.assertIn("gs.push(r.group)", page)     # a group the page does not know is still shown


if __name__ == "__main__":
    unittest.main()
