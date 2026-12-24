"""Read-only VS-WORLD adapter (section 13).

The site never reads the VS-WORLD working tree. It reads committed git objects of one commit: the weekly run
(`publish.py`) commits lock files only after `vsworld.py` has written and hashed them, so a commit is a completed
run and a half-finished run can never be published. Lock files are verified with the same rule as
`vsworld.py verify` (SHA-256 of the canonical JSON without its own `sha256` field). Nothing is written back.
"""
import hashlib
import json
import subprocess

from .util import ROOT

PREFIX = "voteshift-world"


def _git(*args, check=True):
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True)
    if check and r.returncode:
        raise RuntimeError(f"git {' '.join(args)} failed: {r.stderr.decode(errors='ignore').strip()}")
    return r


def resolve(commit="HEAD"):
    return _git("rev-parse", "--verify", f"{commit}^{{commit}}").stdout.decode().strip()


def list_files(commit, sub):
    r = _git("ls-tree", "-r", "--name-only", commit, "--", f"{PREFIX}/{sub}", check=False)
    return sorted(p for p in r.stdout.decode().splitlines() if p.endswith(".json"))


def read_blob(commit, path):
    return _git("show", f"{commit}:{path}").stdout.decode("utf-8")


def verify_lock(obj):
    f = dict(obj)
    h = f.pop("sha256", None)
    body = json.dumps(f, ensure_ascii=False, indent=1, sort_keys=True)
    return h is not None and h == hashlib.sha256(body.encode("utf-8")).hexdigest()


def introduced_in(commit, path):
    """The commit that first added a lock file: the public, timestamped proof that the forecast existed."""
    r = _git("log", "--diff-filter=A", "--format=%H", commit, "--", path, check=False)
    shas = r.stdout.decode().split()
    return shas[-1] if shas else commit


def tree_fingerprint(commit):
    """Git tree id of voteshift-world/ at the commit: changes iff any committed VS-WORLD file changes."""
    r = _git("rev-parse", f"{commit}:{PREFIX}", check=False)
    return r.stdout.decode().strip() if r.returncode == 0 else None


def read_forecasts(commit="HEAD"):
    """Return (entries, problems). Every lock that fails verification is reported and left out (fail-closed)."""
    sha = resolve(commit)
    # Every committed protocol version (deviations.md D5): a lock must carry the hash of one of them.
    names = _git("ls-tree", "-r", "--name-only", sha, "--", f"{PREFIX}/config").stdout.decode().splitlines()
    protocols = {json.loads(read_blob(sha, p))["sha256"] for p in names if p.endswith(".lock")}
    entries, problems = [], []
    scores = {p.rsplit("/", 1)[-1]: p for p in list_files(sha, "scores")}
    for path in list_files(sha, "locks"):
        try:
            lock = json.loads(read_blob(sha, path))
        except (ValueError, RuntimeError) as exc:
            problems.append(f"{path}: unreadable ({exc})")
            continue
        if not verify_lock(lock):
            problems.append(f"{path}: SHA-256 does not match (lock rejected)")
            continue
        if lock.get("protocol_sha256") not in protocols:
            problems.append(f"{path}: protocol hash matches no config/*.lock")
            continue
        vs = lock["models"].get("VoteShift", {})
        score = None
        name = path.rsplit("/", 1)[-1]
        if name in scores:
            score = json.loads(read_blob(sha, scores[name]))
        entries.append({
            "id": "FSRI-FC-" + lock["id"].upper().replace("_", "-"),
            "type": "forecast",
            "project": "FSRI-PRJ-VSWORLD",
            "election_id": lock["id"],
            "forecast_class": "FORECAST",
            "country": lock["country"],
            "office": lock.get("office", ""),
            "election_date": lock["date"],
            "lock_date": lock["lock_date"],
            "locked_utc": lock["locked_utc"],
            "lock_sha256": lock["sha256"],
            "protocol_sha256": lock["protocol_sha256"],
            "commit": introduced_in(sha, path),
            "voteshift": {"kind": vs.get("kind", "polls"), "label": vs.get("label", ""),
                          "winner_probs": vs.get("winner_probs", {}), "shares": vs.get("shares", {}),
                          "interval80": vs.get("interval80", {})},
            "baselines": {k: v for k, v in lock["models"].items() if k != "VoteShift"},
            "score": score,
            "name": {"en": f"{lock['country']} {lock['date']}", "sv": f"{lock['country']} {lock['date']}"},
            "source_refs": [],
            "url": f"{path}",
            "publication_status": "PUBLISHED",
            "change_category": "B",
            "last_verified": lock["locked_utc"][:10],
        })
    board = None
    try:
        board = json.loads(read_blob(sha, f"{PREFIX}/results/board.json"))
    except RuntimeError:
        problems.append("results/board.json missing")
    return sha, entries, board, problems
