"""tools/server: the slow checks, run weekly on GitHub or on a server of our own. No network."""
import importlib.util
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
D = ROOT / "tools" / "server"


def _load(name):
    spec = importlib.util.spec_from_file_location(f"server_{name}", D / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


H = _load("heavy_checks")


class Heavy(unittest.TestCase):
    def test_status_of_each_check(self):
        with tempfile.TemporaryDirectory() as t:
            r = H.run(Path(t), {"a": ["-c", "print('ok')"], "b": ["-c", "raise SystemExit(1)"], "c": ["-c", "import time;time.sleep(60)"]}, limit=3)
        self.assertEqual({k: v["status"] for k, v in r.items()}, {"a": "PASS", "b": "FAIL", "c": "TIMEOUT"})

    @unittest.skipUnless(shutil.which("git"), "git is not installed")
    def test_only_main_is_checked_out_and_local_edits_are_discarded(self):
        with tempfile.TemporaryDirectory() as t:
            src, dst = Path(t) / "src", Path(t) / "dst"
            def g(*a):
                subprocess.run(["git", "-C", str(src), "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", *a], check=True, capture_output=True)
            src.mkdir()
            g("init", "-q", "-b", "main")
            (src / "f").write_text("1")
            g("add", "f"), g("commit", "-qm", "1")
            first = H.checkout(dst, str(src))
            g("checkout", "-qb", "other")
            (src / "f").write_text("evil")
            g("commit", "-qam", "x"), g("checkout", "-q", "main")
            (dst / "f").write_text("edited")
            self.assertEqual(H.checkout(dst, str(src)), first)
            self.assertEqual((dst / "f").read_text(), "1")

    def test_checks_exist_and_only_compare(self):
        for c in H.CHECKS.values():
            self.assertTrue((ROOT / c[0]).is_file())
            self.assertIn("--check", c)


class Separation(unittest.TestCase):
    def test_no_workflow_uses_a_runner_of_our_own(self):
        """Public repository: pull requests must never reach the owner's server."""
        for f in (ROOT / ".github/workflows").glob("*.yml"):
            text = f.read_text(encoding="utf-8")
            self.assertNotIn("self-hosted", text, f.name)
            self.assertEqual(set(re.findall(r"runs-on:\s*(.+)", text)), {"ubuntu-24.04"}, f.name)

    def test_the_heavy_workflow_is_scheduled_read_only_and_never_runs_on_pull_requests(self):
        text = (ROOT / ".github/workflows/fsri-heavy-checks.yml").read_text(encoding="utf-8")
        on = text.split("\non:\n", 1)[1].split("\npermissions:", 1)[0]
        self.assertEqual(re.findall(r"^  (\w+):", on, re.M), ["schedule", "workflow_dispatch"])
        self.assertEqual(re.findall(r"permissions:\n((?: +.+\n)+)", text), ["  contents: read\n"])
        self.assertNotIn("secrets.", text)
        self.assertIn("ref: main", text)
        minutes = int(re.search(r"timeout-minutes: (\d+)", text)[1])
        self.assertTrue(H.LIMIT / 60 < minutes < 360, minutes)

    def test_heavy_checks_have_no_credential(self):
        self.assertNotIn("LoadCredential", (D / "fsri-heavy-checks.service").read_text())
        self.assertNotRegex((D / "heavy_checks.py").read_text(), r"(?i)token|authorization|\bpush\b")


if __name__ == "__main__":
    unittest.main()
