"""Tests for the hash-locked separation exceptions in tools/quality_gate.py.

The real separation pattern is a secret and never appears here; the tests use a synthetic word.
"""
import hashlib
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import quality_gate as qg  # noqa: E402

RX = re.compile(r"zebrafoo", re.IGNORECASE)
CONTENT = b"<p>zebrafoo trim</p>\n<p>ZebraFoo cuff</p>\n"


class SeparationExceptions(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="qg-"))
        self.f = self.tmp / "assets" / "page.html"
        self.f.parent.mkdir(parents=True)
        self.f.write_bytes(CONTENT)
        self.ok_ex = {"assets/page.html": {"sha256": hashlib.sha256(CONTENT).hexdigest(),
                                           "matches": 2, "status": "OWNER_REVIEW"}}

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_gate(self, ex):
        return qg.separation_hits([self.f], RX, ex, root=self.tmp)

    def test_exact_exception_is_reviewed_not_failed(self):
        hard, reviewed = self.run_gate(self.ok_ex)
        self.assertEqual(hard, [])
        self.assertEqual(len(reviewed), 1)

    def test_unlisted_file_fails(self):
        hard, _ = self.run_gate({})
        self.assertEqual(hard, ["assets/page.html: 2 matches"])

    def test_changed_file_fails(self):
        self.f.write_bytes(CONTENT + b" ")  # same match count, different hash
        hard, reviewed = self.run_gate(self.ok_ex)
        self.assertEqual(hard, ["assets/page.html: 2 matches"])
        self.assertEqual(reviewed, [])

    def test_more_matches_fail(self):
        grown = CONTENT + b"<p>zebrafoo again</p>\n"
        self.f.write_bytes(grown)
        ex = {"assets/page.html": {"sha256": hashlib.sha256(grown).hexdigest(), "matches": 2}}
        hard, reviewed = self.run_gate(ex)  # hash matches, but 3 found where 2 were reviewed
        self.assertEqual(hard, ["assets/page.html: 3 matches"])
        self.assertEqual(reviewed, [])

    def test_crlf_checkout_of_the_same_file_is_still_reviewed(self):
        self.f.write_bytes(CONTENT.replace(b"\n", b"\r\n"))
        hard, reviewed = self.run_gate(self.ok_ex)
        self.assertEqual((hard, len(reviewed)), ([], 1))

    def test_every_recorded_exception_matches_its_committed_file(self):
        # The merchandise wording was changed on 2026-12-10, so it needs no exception; any later one must match.
        for rel, rec in qg.load_separation_exceptions().items():
            data = (ROOT / rel).read_bytes().replace(b"\r\n", b"\n")
            self.assertEqual(hashlib.sha256(data).hexdigest(), rec["sha256"], rel)


if __name__ == "__main__":
    unittest.main()
