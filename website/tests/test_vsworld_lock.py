"""VS-WORLD: lock rules (population, window, no overwrite), the monitor's lock alarm and the RFC 3161 request.

Offline: no network call is made. The timestamp test only checks the DER request and the status parser.
"""
import datetime as dt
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


if __name__ == "__main__":
    unittest.main()
