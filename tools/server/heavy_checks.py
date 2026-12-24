"""Run the slow reproducibility checks: weekly on GitHub, or on a server of our own. Python standard library and git only.

  python3 -I heavy_checks.py --work DIR

Fetches main from the public repository into DIR/repo and runs the checks below side by side. They compare a fresh
calculation with the committed results; nothing is written to the repository and no credential is used. Only main is
run, never a pull request. The report is DIR/reports/<commit>.json. Exit code 0 only if every check passed.
"""
import argparse
import datetime as dt
import json
import os
import subprocess
import sys
import time
from pathlib import Path

URL = "https://github.com/fieldshift-research-institute/fieldshift-democratic-stress-threshold"
CHECKS = {
    "brainshift-recovery": ["lab/brainshift/model.py", "--recovery", "--check"],
    "brainshift-verdict-rates": ["lab/brainshift/model.py", "--rates", "--check"],
    "ai-cyber-resilience-benchmark": ["lab/ai-cyber-resilience/benchmark.py", "--check"],
}
LIMIT = 4 * 3600


def git(*args, cwd=None):
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    return subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True, text=True, timeout=900).stdout.strip()


def checkout(repo, url=URL):
    if not (repo / ".git").is_dir():
        git("clone", "--quiet", "--branch", "main", "--single-branch", url, str(repo))
    git("fetch", "--quiet", "origin", "main", cwd=repo)
    git("checkout", "--quiet", "--force", "--detach", "FETCH_HEAD", cwd=repo)
    return git("rev-parse", "HEAD", cwd=repo)


def run(repo, checks=None, limit=LIMIT):
    checks = CHECKS if checks is None else checks
    began, out = time.monotonic(), {}
    procs = {n: subprocess.Popen([sys.executable, "-I", "-B", *c], cwd=repo, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
             for n, c in checks.items()}
    for name, p in procs.items():
        try:
            text, _ = p.communicate(timeout=max(1, limit - (time.monotonic() - began)))
            status = "PASS" if p.returncode == 0 else "FAIL"
        except subprocess.TimeoutExpired:
            p.kill()
            text, _ = p.communicate()
            status = "TIMEOUT"
        out[name] = {"status": status, "exit_code": p.returncode, "output_end": (text or "")[-2000:]}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--work", required=True, type=Path)
    work = ap.parse_args(argv).work.resolve()
    (work / "reports").mkdir(parents=True, exist_ok=True)
    started = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    commit = checkout(work / "repo")
    results = run(work / "repo")
    report = {"schema": "fsri-heavy-checks/1", "commit": commit, "started_utc": started,
              "finished_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "checks": results}
    (work / "reports" / f"{commit}.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for name, r in results.items():
        print(f"{r['status']:8} {name}")
    return 0 if all(r["status"] == "PASS" for r in results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
