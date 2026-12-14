"""FSRI external monitor (FSRI-INFRA-001, phase J / section 34). Standard library only, read-only.

Checks public endpoints and the repository itself against website/ops/monitor.json:
  domain      HTTPS on the apex answers 200 with a valid certificate that is not about to expire;
              www answers; the A records match the expected phase (configuration drift)
  pages       the GitHub Pages site of the organisation answers 200 on the listed paths
  legacy      the K-4 redirect pages on the old addresses point to the same path at the organisation
  doi         each DOI resolves (doi.org redirects to Zenodo)
  links       no tracked HTML file links to a forbidden host (K-1)
  voteshift   age of the last commit under voteshift-world/ (warning only; scientific runs are not judged here),
              and the VS-WORLD lock alarm (deviations.md D3): an election in the protocol population needs a
              prepared input two days before its lock day and a lock from the day after it (the autolock job
              locks it in each daily run). Otherwise the run fails and GitHub notifies the owner, who starts the
              weekly task by hand. Lock files must still match their SHA-256.

It never writes to the network, never deploys, never changes DNS and never retries in a loop: each request
is made once with a timeout. Statuses: PASS, WARN, FAIL, BLOCKED. Exit code 1 only on FAIL.

Usage: python -I tools/fsri_monitor.py [--out report.json] [--summary summary.md] [--offline]
"""
import argparse
import datetime as dt
import hashlib
import json
import socket
import ssl
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "website" / "ops" / "monitor.json"
UA = "fsri-monitor/1 (+https://fieldshift.org)"
TIMEOUT = 20


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def fetch(url, follow=True, limit=200_000):
    """One request, no retries. Returns (status, final_url, headers, body_text) or (None, error, {}, "")."""
    opener = urllib.request.build_opener() if follow else urllib.request.build_opener(NoRedirect)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with opener.open(req, timeout=TIMEOUT) as r:
            return r.status, r.geturl(), dict(r.headers), r.read(limit).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, url, dict(e.headers or {}), ""
    except Exception as e:  # network, TLS, timeout
        return None, f"{type(e).__name__}: {e}", {}, ""


def cert_days(host):
    ctx = ssl.create_default_context()
    with socket.create_connection((host, 443), timeout=TIMEOUT) as s:
        with ctx.wrap_socket(s, server_hostname=host) as t:
            exp = dt.datetime.strptime(t.getpeercert()["notAfter"], "%b %d %H:%M:%S %Y %Z").replace(tzinfo=dt.timezone.utc)
    return (exp - dt.datetime.now(dt.timezone.utc)).days


def doh_a(name):
    st, _, _, body = fetch(f"https://dns.google/resolve?name={name}&type=A")
    if st != 200:
        return None
    return sorted(a["data"] for a in json.loads(body).get("Answer", []) if a.get("type") == 1)


def check(name, status, detail, evidence=None):
    return {"check": name, "status": status, "detail": detail, "evidence": evidence or {}}


def domain_checks(cfg):
    d, out = cfg["domain"], []
    st, final, _, _ = fetch(f"https://{d['apex']}/")
    out.append(check("domain.https", "PASS" if st == 200 else "FAIL", f"https://{d['apex']}/ -> {st}", {"final": final}))
    try:
        days = cert_days(d["apex"])
        out.append(check("domain.certificate", "PASS" if days >= d["min_certificate_days"] else "FAIL",
                         f"certificate valid {days} more days", {"days": days}))
    except Exception as e:
        out.append(check("domain.certificate", "FAIL", f"{type(e).__name__}: {e}"))
    st, final, _, _ = fetch(f"https://{d['www']}/")
    out.append(check("domain.www", "PASS" if st == 200 else "FAIL", f"https://{d['www']}/ -> {st}", {"final": final}))
    a = doh_a(d["apex"])
    expected = sorted(d["expected_a"] if d["dns_phase"] == "pre-migration" else d["expected_a_after_migration"])
    if a is None:
        out.append(check("domain.dns_drift", "BLOCKED", "DNS-over-HTTPS lookup failed"))
    else:
        out.append(check("domain.dns_drift", "PASS" if a == expected else "FAIL",
                         f"A {a} (expected {expected}, phase {d['dns_phase']})", {"a": a, "expected": expected}))
    return out


def pages_checks(cfg):
    p, out = cfg["pages"], []
    for path in p["paths"]:
        st, final, _, body = fetch(p["base"] + path)
        out.append(check(f"pages.{path or 'index'}", "PASS" if st == 200 and "<html" in body.lower() else "FAIL",
                         f"{p['base'] + path} -> {st}"))
    if p.get("org_redirect"):
        # After the DNS move the organisation's github.io address must send visitors to the domain.
        st, _, hdr, _ = fetch(p["org_redirect"], follow=False)
        loc = hdr.get("Location") or hdr.get("location") or ""
        ok = st in (301, 302, 307, 308) and loc.startswith(p["base"])
        out.append(check("pages.org_redirect", "PASS" if ok else "FAIL", f"{p['org_redirect']} -> {st} {loc[:60]}"))
    return out


def legacy_checks(cfg):
    lr, out = cfg["legacy_redirects"], []
    base = lr.get("target", cfg["pages"]["base"])
    for path in lr["paths"]:
        st, _, _, body = fetch(lr["base"] + path, follow=False)
        target = base + path
        ok = st == 200 and f"url={target}" in body
        out.append(check(f"legacy.{path or 'index'}", "PASS" if ok else "FAIL",
                         f"{lr['base'] + path} -> {st}, points to {'the organisation' if ok else 'something else'}"))
    return out


def doi_checks(cfg):
    out = []
    for doi in cfg["dois"]:
        st, _, hdr, _ = fetch(f"https://doi.org/{doi}", follow=False)
        loc = hdr.get("Location") or hdr.get("location") or ""
        ok = st in (301, 302, 303, 307, 308) and "zenodo.org" in loc
        out.append(check(f"doi.{doi}", "PASS" if ok else "FAIL", f"doi.org -> {st} {loc[:80]}"))
    return out


def tracked(pattern):
    res = subprocess.run(["git", "-C", str(ROOT), "ls-files", pattern], capture_output=True, text=True)
    return [ROOT / p for p in res.stdout.split("\n") if p]


def link_checks(cfg):
    hits = []
    for f in tracked("*.html"):
        text = f.read_text(encoding="utf-8", errors="ignore")
        for host in cfg["forbidden_links"]["hosts"]:
            if host in text:
                hits.append(f"{f.relative_to(ROOT).as_posix()}: {host}")
    return [check("links.forbidden_hosts", "FAIL" if hits else "PASS",
                  f"{len(hits)} tracked HTML files link to a forbidden host", {"hits": hits})]


def voteshift_checks(cfg):
    v = cfg["voteshift"]
    res = subprocess.run(["git", "-C", str(ROOT), "log", "-1", "--format=%cI", "--", v["path"]],
                         capture_output=True, text=True)
    if not res.stdout.strip():
        return [check("voteshift.last_commit", "BLOCKED", "no history available (shallow clone?)")]
    when = dt.datetime.fromisoformat(res.stdout.strip())
    age = (dt.datetime.now(dt.timezone.utc) - when).days
    return [check("voteshift.last_commit", "WARN" if age > v["warn_after_days"] else "PASS",
                  f"last commit under {v['path']}/ is {age} days old", {"date": when.isoformat(), "days": age})]


def _lock_ok(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    h = data.pop("sha256", None)
    return h == hashlib.sha256(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True).encode("utf-8")).hexdigest()


def lock_alarms(elections, locked, not_locked, today, population_from, inputs=None):
    """Elections in the protocol population that need the owner (deviations.md D3).

    Locks are made by the autolock job in each daily run from prepared inputs (data/polls/<id>.json), after the
    protocol's lock time (election day minus 7, 23:59 UTC). The alarm fails
      - "no_input" from two days before the lock day, while no input is prepared and nothing is locked;
      - "not_locked" from the day after the lock day, while nothing is locked.
    Elections recorded in results/not_locked.json are left alone. With inputs=None only "not_locked" is checked.
    """
    due = []
    for e in elections:
        rounds = [(e.get("date"), e.get("office"))]
        if e.get("runoff_date") and e.get("runoff_needed") is True:  # a planned runoff date alone is not a runoff
            rounds.append((e["runoff_date"], f"{e.get('office')}-r2"))
        for day, office in rounds:
            if not day or e.get("date_status", "scheduled") != "scheduled":
                continue
            election = dt.date.fromisoformat(day[:10])
            if election < population_from:
                continue
            eid = f"{election.isoformat()}_{e.get('iso3')}_{office}"
            if eid in locked or eid in not_locked:
                continue
            lock_day = election - dt.timedelta(days=7)
            if today > lock_day:
                due.append({"id": eid, "election": election.isoformat(), "kind": "not_locked", "late": today >= election})
            elif inputs is not None and eid not in inputs and today >= lock_day - dt.timedelta(days=2):
                due.append({"id": eid, "election": election.isoformat(), "kind": "no_input", "late": False})
    return due


def vsworld_lock_checks(cfg):
    v = cfg["voteshift"]
    base = ROOT / v["path"]
    elections = []
    for p in sorted((base / "data").glob("calendar_*.json")):
        elections += json.loads(p.read_text(encoding="utf-8")).get("elections", [])
    lock_files = sorted((base / "locks").glob("*.json"))
    bad = [p.name for p in lock_files if not _lock_ok(p)]
    out = [check("voteshift.lock_hashes", "FAIL" if bad else "PASS",
                 f"{len(lock_files) - len(bad)} of {len(lock_files)} lock files match their SHA-256", {"bad": bad})]
    nl_path = base / "results" / "not_locked.json"
    nl = json.loads(nl_path.read_text(encoding="utf-8")) if nl_path.exists() else []
    not_locked = set(nl) if isinstance(nl, dict) else {x["id"] if isinstance(x, dict) else x for x in nl}
    today = dt.datetime.now(dt.timezone.utc).date()
    inputs = {p.stem for p in (base / "data" / "polls").glob("*.json")}
    due = lock_alarms(elections, {p.stem for p in lock_files}, not_locked, today,
                      dt.date.fromisoformat(v["population_from"]), inputs)
    out.append(check("voteshift.lock_due", "FAIL" if due else "PASS",
                     (f"{len(due)} election(s) need the weekly VS-WORLD task (start it now): "
                      + ", ".join(f"{d['id']} ({d['kind']})" for d in due)) if due
                     else "every due election is locked or has its input prepared", {"due": due}))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    ap.add_argument("--summary")
    ap.add_argument("--offline", action="store_true", help="only the repository checks")
    a = ap.parse_args(argv)
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    checks = link_checks(cfg) + voteshift_checks(cfg) + vsworld_lock_checks(cfg)
    if not a.offline:
        checks = domain_checks(cfg) + pages_checks(cfg) + legacy_checks(cfg) + doi_checks(cfg) + checks
    order = ["PASS", "WARN", "BLOCKED", "FAIL"]
    overall = max((c["status"] for c in checks), key=order.index)
    report = {"schema": "fsri-monitor/1", "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
              "overall": overall, "checks": checks}
    for c in checks:
        print(f"{c['status']:8} {c['check']:34} {c['detail']}")
    print(f"OVERALL  {overall}")
    if a.out:
        Path(a.out).write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    if a.summary:
        rows = "\n".join(f"| {c['status']} | `{c['check']}` | {c['detail']} |" for c in checks)
        Path(a.summary).write_text(f"## FSRI monitor: {overall}\n\n| Status | Check | Detail |\n|---|---|---|\n{rows}\n",
                                   encoding="utf-8")
    return 1 if overall == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())
