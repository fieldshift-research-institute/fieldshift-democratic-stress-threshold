"""FS-NVC-01: Normative Congruence & Protection Capacity Lab. Deterministic reference model (Python standard library).

Synthetic teaching and method model. Five separate parts, never combined into one score:
  1 movement   A, O, R_demo, B_demo on one fixed 0-10 scale at two times; differences only
  2 capacity   E = X + N + M for one cohort and one step; a point value only when nothing is unknown, otherwise bounds
  3 matching   commitment against action of the same actor; no verdict without a match; unknown is never a contradiction
  4 boundary   evidence about procedures; the policy direction is stored but never read by the classification
  5 status     which research status needs which evidence; anything unclear is DENY

  python -I model.py --check   recompute reference_results.json and compare
  python -I model.py --write   write reference_results.json
"""
import json
import math
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
MODEL_VERSION = (HERE / "VERSION").read_text(encoding="utf-8").strip()
SYNTHETIC = "SYNTHETIC_ONLY"


def is_number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def is_count(x):
    return is_number(x) and x >= 0 and x == int(x) and x <= 10**9


# ---------- 1. movement ----------
SCALE = (0, 10)
LAYERS = ("A", "O", "R_demo", "B_demo")
MOVEMENT_PRESETS = {
    "S1": {"t0": [4, 3, 4, 6], "t1": [6, 3, 5, 7]},
    "S2": {"t0": [4, 3, 4, 6], "t1": [4, 5, 4, 6]},
    "S3": {"t0": [4, 3, 4, 6], "t1": [5, 4, 5, 7]},
    "S4": {"t0": [4, 3, 4, 6], "t1": [4, 3, 4, 6]},
    "S5": {"t0": [4, 3, 4, None], "t1": [6, 3, 5, 7]},
}


def movement(t0, t1):
    """Differences per layer and O - R_demo. None means not measured and stays None; nothing is derived from another layer."""
    why = []
    for name, v in (("t0", t0), ("t1", t1)):
        if not isinstance(v, (list, tuple)) or len(v) != 4:
            return {"status": "INVALID", "reasons": [f"SHAPE_{name}"]}
        for k, x in zip(LAYERS, v):
            if x is None:
                continue
            if not is_number(x):
                why.append(f"NOT_FINITE_{k}_{name}")
            elif not SCALE[0] <= x <= SCALE[1]:
                why.append(f"OUT_OF_SCALE_{k}_{name}")
    if why:
        return {"status": "INVALID", "reasons": why}

    def diff(a, b):
        return None if a is None or b is None else b - a
    delta = [diff(a, b) for a, b in zip(t0, t1)]
    rel0, rel1 = diff(t0[2], t0[1]), diff(t1[2], t1[1])
    return {"status": "OK", "delta": delta, "relative": [rel0, rel1], "relative_change": diff(rel0, rel1),
            "own_position_unchanged_but_relative_moved": None if delta[1] is None or diff(rel0, rel1) is None
            else delta[1] == 0 and diff(rel0, rel1) != 0}


# ---------- 2. capacity ----------
def cohort(E, X, N, M, excluded=0, eligibility_known=True):
    """One cohort, one defined step, one time limit. excluded = formally not entitled; reported, never part of the gap."""
    vals = {"E": E, "X": X, "N": N, "M": M, "excluded": excluded}
    if eligibility_known is not True:
        why = [f"NOT_A_COUNT_{k}" for k in ("X", "N", "M", "excluded") if not is_count(vals[k])]
        if why:
            return {"status": "INVALID", "reasons": why}
        seen = X + N + M
        return {"status": "DENOMINATOR_UNKNOWN", "C": None, "G": None, "coverage": (X + N) / seen if seen else None, "excluded": excluded}
    why = [f"NOT_A_COUNT_{k}" for k, v in vals.items() if not is_count(v)]
    if not why and X + N + M != E:
        why = ["SUM_MISMATCH"]
    if why:
        return {"status": "INVALID", "reasons": why}
    if E == 0:
        return {"status": "UNDEFINED_E0", "C": None, "G": None, "coverage": None, "excluded": excluded}
    out = {"coverage": (X + N) / E, "C_bounds": [X / E, (X + M) / E], "G_bounds": [N / E, (N + M) / E],
           "observed_share": X / (X + N) if X + N else None, "excluded": excluded}
    if M == 0:
        return {"status": "POINT", "C": X / E, "G": 1 - X / E, **out}
    return {"status": "BOUNDS", "C": None, "G": None, **out}


def compare(a, b, same_definition=True, same_mix=True):
    """Change of C from cohort a to b in percentage points: a point, or bounds when either side has unknowns."""
    ra, rb = cohort(**a), cohort(**b)
    flags = ([] if same_definition else ["DEFINITION_CHANGED"]) + ([] if same_mix else ["CASE_MIX_CHANGED"])
    if any(r["status"] not in ("POINT", "BOUNDS") for r in (ra, rb)):
        return {"status": "NOT_COMPARABLE", "flags": flags, "reasons": [ra["status"], rb["status"]]}
    if not same_definition:
        return {"status": "NOT_COMPARABLE", "flags": flags, "reasons": ["DEFINITION_CHANGED"]}
    lo = 100 * (rb["C_bounds"][0] - ra["C_bounds"][1])
    hi = 100 * (rb["C_bounds"][1] - ra["C_bounds"][0])
    return {"status": "POINT" if ra["status"] == rb["status"] == "POINT" else "BOUNDS", "flags": flags, "pp": [lo, hi]}


def _c(E, X, N, M, **k):
    return {"E": E, "X": X, "N": N, "M": M, **k}


# state = the institution's own hypothetical series: mandate, resources (hours) and workload (hours). Never used by cohort().
CAPACITY_PRESETS = {
    "A": {"t0": _c(100, 80, 20, 0), "t1": _c(100, 60, 40, 0), "same_definition": True, "same_mix": True,
          "state": {"t0": [True, 100, 100], "t1": [True, 100, 100]}},
    "B": {"t0": _c(100, 80, 20, 0), "t1": _c(100, 80, 20, 0), "same_definition": True, "same_mix": True,
          "state": {"t0": [True, 100, 100], "t1": [True, 140, 100]}},
    "C": {"t0": _c(100, 80, 20, 0), "t1": _c(60, 54, 6, 0, excluded=40), "same_definition": False, "same_mix": False,
          "state": {"t0": [True, 100, 100], "t1": [True, 100, 60]}},
    "D": {"t0": _c(100, 80, 20, 0), "t1": _c(100, 60, 20, 20), "same_definition": True, "same_mix": True,
          "state": {"t0": [True, 100, 100], "t1": [True, 100, 100]}},
    "E": {"t0": _c(100, 80, 20, 0), "t1": _c(0, 0, 0, 0, excluded=100), "same_definition": True, "same_mix": True,
          "state": {"t0": [True, 100, 100], "t1": [True, 100, 0]}},
}


# ---------- 3. matching ----------
MATCH_FIELDS = ("actor", "policy", "target", "condition", "mandate")
VERDICTS = ("fulfilled", "partly", "contradicted", "undecidable", "not_applicable")
DECIDABLE = VERDICTS[:3]
SOURCE_STATUS = ("synthetic", "alleged", "primary_document", "unknown")
RECORD_SCHEMA = "fsri-nvc-records/1"
COMMITMENT_KEYS = {"commitment_id", "event_id", "actor", "policy", "target", "condition", "mandate", "from", "to", "source_status", "text"}
ACTION_KEYS = {"action_id", "event_id", "actor", "policy", "target", "condition", "mandate", "date", "source_status", "text"}
PAIR_KEYS = {"commitment_id", "action_id", "verdict", "reason"}


def _day(s):
    if not isinstance(s, str) or len(s) != 10:
        return None
    try:
        return date.fromisoformat(s)
    except ValueError:
        return None


def match(c, a):
    """match / no_match / unknown for one commitment and one action. One known difference is enough for no_match."""
    differs = [k for k in MATCH_FIELDS if c.get(k) is not None and a.get(k) is not None and c[k] != a[k]]
    unknown = [k for k in MATCH_FIELDS if c.get(k) is None or a.get(k) is None]
    lo, hi, d = _day(c.get("from")), _day(c.get("to")), _day(a.get("date"))
    if lo is None or hi is None or d is None:
        unknown.append("time")
    elif not lo <= d <= hi:
        differs.append("time")
    if differs:
        return {"match": "no_match", "differs": differs, "unknown": unknown}
    return {"match": "unknown" if unknown else "match", "differs": [], "unknown": unknown}


def judge(c, a, verdict):
    """A verdict is a coder's judgement. It is kept only for a valid match; otherwise the conclusion is blocked."""
    m = match(c, a)
    if verdict is not None and verdict not in VERDICTS:
        return {**m, "verdict": None, "blocked": "UNKNOWN_VERDICT"}
    if m["match"] != "match":
        return {**m, "verdict": None, "blocked": "NO_MATCH" if m["match"] == "no_match" else "MATCH_UNKNOWN"}
    return {**m, "verdict": verdict or "undecidable", "blocked": None}


def check_records(d):
    """Strict check of a record file (own records or an import). Returns a list of problems; empty means valid."""
    if not isinstance(d, dict) or set(d) != {"schema", "data_category", "commitments", "actions", "pairs"}:
        return ["FIELDS"]
    if d["schema"] != RECORD_SCHEMA or d["data_category"] != SYNTHETIC:
        return ["SCHEMA_OR_CATEGORY"]
    out = []
    for name, keys, idk in (("commitments", COMMITMENT_KEYS, "commitment_id"), ("actions", ACTION_KEYS, "action_id"), ("pairs", PAIR_KEYS, None)):
        rows = d[name]
        if not isinstance(rows, list) or len(rows) > 200:
            return [f"LIST_{name}"]
        seen = set()
        for i, r in enumerate(rows):
            if not isinstance(r, dict) or set(r) != keys:
                out.append(f"FIELDS_{name}_{i}")
                continue
            if any(v is not None and (not isinstance(v, str) or len(v) > 300) for v in r.values()):
                out.append(f"TEXT_{name}_{i}")
                continue
            if idk:
                if not r[idk] or r[idk] in seen:
                    out.append(f"ID_{name}_{i}")
                seen.add(r[idk])
                if r["source_status"] not in SOURCE_STATUS:
                    out.append(f"SOURCE_{name}_{i}")
            elif r["verdict"] is not None and r["verdict"] not in VERDICTS:
                out.append(f"VERDICT_{name}_{i}")
    if not out:
        cs, acts = {c["commitment_id"] for c in d["commitments"]}, {a["action_id"] for a in d["actions"]}
        out = [f"UNKNOWN_ID_pairs_{i}" for i, p in enumerate(d["pairs"]) if p["commitment_id"] not in cs or p["action_id"] not in acts]
    return out


def tally(d):
    """Counts per commitment and event. Two sources for the same event count once; two verdicts that differ make it undecidable."""
    cs, acts = {c["commitment_id"]: c for c in d["commitments"]}, {a["action_id"]: a for a in d["actions"]}
    seen, order, duplicates, conflicts = {}, [], 0, 0
    for p in d["pairs"]:
        c, a = cs[p["commitment_id"]], acts[p["action_id"]]
        j = judge(c, a, p["verdict"])
        key = (c["commitment_id"], a["event_id"] or a["action_id"])
        if key in seen:
            duplicates += 1
            old = seen[key]
            if j["verdict"] is not None and old["verdict"] is None:
                seen[key] = j
            elif j["verdict"] is not None and j["verdict"] != old["verdict"]:
                conflicts += 1
                seen[key] = {**old, "verdict": "undecidable"}
        else:
            seen[key] = j
            order.append(key)
    js = [seen[k] for k in order]
    n = {v: sum(1 for j in js if j["verdict"] == v) for v in VERDICTS}
    dec = sum(n[v] for v in DECIDABLE)
    relevant = dec + n["undecidable"]
    return {"counts": n, "decidable": dec, "contradicted_share": n["contradicted"] / dec if dec else None,
            "partly_share": n["partly"] / dec if dec else None, "undecidable_share": n["undecidable"] / relevant if relevant else None,
            "no_match": sum(1 for j in js if j["match"] == "no_match"), "match_unknown": sum(1 for j in js if j["match"] == "unknown"),
            "duplicates": duplicates, "conflicts": conflicts}


def _com(i, actor, target="group G1", **k):
    return {"commitment_id": f"C{i}", "event_id": f"EV-C{i}", "actor": actor, "policy": "review of decisions", "target": target,
            "condition": "none", "mandate": "national", "from": "2030-01-01", "to": "2033-12-31", "source_status": "synthetic",
            "text": "Everyone in the group shall be able to have a decision reviewed.", **k}


def _act(i, actor, target="group G1", **k):
    return {"action_id": f"H{i}", "event_id": f"EV-H{i}", "actor": actor, "policy": "review of decisions", "target": target,
            "condition": "none", "mandate": "national", "date": "2031-05-01", "source_status": "synthetic", "text": "Adopted decision.", **k}


def _pair(c, a, v, r):
    return {"commitment_id": f"C{c}", "action_id": f"H{a}", "verdict": v, "reason": r}


RECORDS = {
    "schema": RECORD_SCHEMA, "data_category": SYNTHETIC,
    "commitments": [_com(1, "Actor P"), _com(2, "Actor Q"), _com(3, "Actor P", "group G2"), _com(4, "Actor Q", "group G2"),
                    _com(5, "General public", text="A widely shared value, not a commitment by a party.")],
    "actions": [_act(1, "Actor P", text="The review right is kept and funded."),
                _act(2, "Actor Q", text="The review right is removed for the group."),
                _act(3, "Actor Q", event_id="EV-H2", text="A second report of the same decision."),
                _act(4, "Actor P", "group G2", text="The right is kept, with a shorter time limit."),
                _act(5, "Actor Q", "group G2", date=None, text="A decision with an unknown date."),
                _act(6, "Actor P", mandate="local", text="A local decision outside the national mandate."),
                _act(7, "Actor P", date="2036-02-01", text="A decision after the period of the commitment."),
                _act(8, "Actor P", "group G2", text="A proposal that was never decided.")],
    "pairs": [_pair(1, 1, "fulfilled", "same actor, group, mandate and period"), _pair(2, 2, "contradicted", "the right was removed"),
              _pair(2, 3, "contradicted", "same event, second source"), _pair(3, 4, "partly", "kept, but harder to use"),
              _pair(4, 5, "contradicted", "date unknown, so the match is unknown"), _pair(1, 6, "contradicted", "other mandate"),
              _pair(1, 7, "contradicted", "outside the period"), _pair(3, 8, "undecidable", "no decision was made"),
              _pair(5, 2, "contradicted", "the public is not the acting party")],
}
STAGES = ("statement", "proposal", "decision", "implementation", "outcome")
TIMELINE = [["statement", "2030-02-01", "certain"], ["proposal", "2030-11-15", "certain"], ["decision", "2031-05-01", "certain"],
            ["implementation", "2031-09-01", "approximate"], ["outcome", None, "unknown"]]


def order_known(events):
    """True or False when every dated pair of stages is in, or out of, the expected order; None if any date is unknown."""
    days = [_day(d) for _s, d, _q in sorted(events, key=lambda e: STAGES.index(e[0]))]
    known = [d for d in days if d]
    if any(a > b for a, b in zip(known, known[1:])):
        return False
    return None if None in days else True


# ---------- 4. boundary ----------
PROCEDURES = ("legal_certainty", "equal_treatment", "oversight", "participation")
PROC_STATES = ("preserved", "weakened", "unknown")


def boundary(case):
    """Evidence about procedures. A state counts only with an independent source. case["policy"] is ignored on purpose."""
    panels = {}
    for k in PROCEDURES:
        p = case["procedures"].get(k) or {"state": "unknown", "independent_sources": []}
        if p["state"] not in PROC_STATES:
            return {"status": "INVALID", "reasons": [f"STATE_{k}"]}
        src = len({s for s in p["independent_sources"] if isinstance(s, str) and s.strip()})
        if p["state"] == "unknown":
            panels[k] = "UNKNOWN"
        elif not src:
            panels[k] = "ALLEGED_ONLY" if p["state"] == "weakened" else "CLAIMED_ONLY"
        else:
            panels[k] = "DOCUMENTED_WEAKENED" if p["state"] == "weakened" else "DOCUMENTED_PRESERVED"
    v = list(panels.values())
    if "DOCUMENTED_WEAKENED" in v:
        kind = "PROCESS_EVIDENCE"
    elif all(x == "DOCUMENTED_PRESERVED" for x in v):
        kind = "NO_PROCESS_PROBLEM_FOUND"
    elif case.get("institutional_act") is False:
        kind = "DISCOURSE_ONLY"
    else:
        kind = "INSUFFICIENT_EVIDENCE"
    return {"status": "OK", "panels": panels, "class": kind, "alarm": False, "demshift_signal": None}


def _p(state, *src):
    return {"state": state, "independent_sources": list(src)}


_OK = {k: _p("preserved", "SYN-1") for k in PROCEDURES}
BOUNDARY_PRESETS = {
    "restrictive_ok": {"policy": "more_restrictive", "institutional_act": True, "procedures": _OK},
    "generous_weakened": {"policy": "less_restrictive", "institutional_act": True, "procedures": {**_OK, "oversight": _p("weakened", "SYN-1", "SYN-2")}},
    "analogy": {"policy": "more_restrictive", "institutional_act": False, "procedures": {k: _p("unknown") for k in PROCEDURES}},
    "unknown": {"policy": "more_restrictive", "institutional_act": True, "procedures": {**{k: _p("unknown") for k in PROCEDURES}, "legal_certainty": _p("weakened")}},
}


# ---------- 5. status ----------
RESEARCH = ("CASE_CANDIDATE", "EXPLORATORY_PILOT", "PREREG_DRAFT", "READY_FOR_REVIEW", "REGISTERED", "CONFIRMATORY_DATA_COLLECTION",
            "EMPIRICALLY_EVALUATED", "EXTERNALLY_VALIDATED")
NEEDS = {
    "CASE_CANDIDATE": (), "EXPLORATORY_PILOT": ("owner_decision", "ethics_assessment"), "PREREG_DRAFT": ("draft_sha256",),
    "READY_FOR_REVIEW": ("draft_sha256", "complete_plan"),
    "REGISTERED": ("registration_url", "registration_id", "registered_at", "protocol_sha256", "owner_decision"),
    "CONFIRMATORY_DATA_COLLECTION": ("registration_id", "ethics_approval", "owner_decision"),
    "EMPIRICALLY_EVALUATED": ("registration_id", "report_url", "owner_decision"), "EXTERNALLY_VALIDATED": ("independent_report_url", "owner_decision")}
ENGINEERING = {"tests_passed", "synthetic_results", "engine_tested", "commit"}
APPROVALS = ("plan", "visibility", "ethics", "data_access")
RECEIPT_KEYS = {"registration_url", "registration_id", "registered_at", "protocol_sha256", "verification"}
STATUS_KEYS = {"schema", "working_id", "fsri_id", "parent_module", "software", "research", "evidence", "empirically_validated",
               "preregistration", "history", "rules"}
PREREG_KEYS = {"state", "registered", "receipt", "draft_sha256", "approvals"}
_HOST = re.compile(r"(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{0,61}[a-z0-9]")
_RESERVED = re.compile(r"(^|\.)(example|invalid|test|localhost|local|internal)$|(^|\.)example\.(com|net|org)$")
_TIME = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d{1,6})?(Z|[+-]\d\d:\d\d)")
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{2,99}")


def url_syntax(x, fixture=False):
    """Syntax only: a well-formed public HTTPS address. It says nothing about whether the page exists or what it holds.
    Addresses reserved for examples pass only as unit-test fixtures, and nothing else passes as a fixture."""
    if not isinstance(x, str) or not re.fullmatch(r"https://[!-~]+", x) or any(c in x for c in '\\"<>^`{|}'):
        return False
    try:
        u = urlsplit(x)
        host, port = u.hostname or "", u.port
    except ValueError:
        return False
    return bool(_HOST.fullmatch(host)) and "@" not in u.netloc and port in (None, 443) and len(u.path) > 1 and bool(_RESERVED.search(host)) is fixture


def timestamp(x, now=None):
    """ISO 8601 date and time with an explicit offset, not in the future. Returns an aware datetime or None."""
    if not isinstance(x, str) or not _TIME.fullmatch(x):
        return None
    try:
        t = datetime.fromisoformat(x.replace("Z", "+00:00"))
        return t if t <= (now or datetime.now(timezone.utc)) else None
    except (ValueError, OverflowError):
        return None


def digest(x):
    """64 hexadecimal characters in lower case. One repeated character is a placeholder, not a digest."""
    return isinstance(x, str) and bool(re.fullmatch(r"[0-9a-f]{64}", x)) and len(set(x)) > 1


def identifier(x):
    return isinstance(x, str) and bool(_ID.fullmatch(x))


def decision(x, now=None):
    """A recorded decision by a named person: {"decision": "APPROVED", "by": ..., "at": ...}. A bare string is not a decision."""
    return (isinstance(x, dict) and x.get("decision") == "APPROVED" and isinstance(x.get("by"), str) and len(x["by"].strip()) >= 3
            and timestamp(x.get("at"), now) is not None)


def _evidence_ok(key, x, fixture, now):
    if key.endswith("_url"):
        return url_syntax(x, fixture)
    if key.endswith("_sha256"):
        return digest(x)
    if key == "registered_at":
        return timestamp(x, now) is not None
    if key == "registration_id":
        return identifier(x)
    if key == "complete_plan":
        return x is True
    return key in ("owner_decision", "ethics_assessment", "ethics_approval") and decision(x, now)


def status_change(old, new, evidence, fixture=False, now=None):
    """Is the form of the evidence enough to propose a change? One step up at a time, or any step down. Passing tests is never
    evidence. ALLOWED here records nothing and verifies nothing outside this file: the stored status must pass check_status."""
    if not isinstance(old, str) or not isinstance(new, str) or old not in RESEARCH or new not in RESEARCH:
        return {"allowed": False, "missing": ["UNKNOWN_STATUS"]}
    if not isinstance(evidence, dict):
        return {"allowed": False, "missing": ["EVIDENCE_NOT_A_RECORD"]}
    i, j = RESEARCH.index(old), RESEARCH.index(new)
    if j <= i:
        return {"allowed": True, "missing": []}
    if j > i + 1 and not (old == "CASE_CANDIDATE" and new == "PREREG_DRAFT"):
        return {"allowed": False, "missing": ["ONE_STEP_AT_A_TIME"]}
    missing = [k for k in NEEDS[new] if k in ENGINEERING or not _evidence_ok(k, evidence.get(k), fixture, now)]
    return {"allowed": not missing, "missing": missing}


def check_receipt(r, fixture=False, now=None):
    """Two separate answers. syntax_ok: the fields are well formed. attested: a named person records having opened the public
    registry record and compared identifier and hash. This code never contacts a registry, so externally_verified is always False."""
    bad = []
    if not isinstance(r, dict) or set(r) != RECEIPT_KEYS:
        return {"syntax_ok": False, "attested": False, "externally_verified": False, "bad": ["receipt"]}
    for k in ("registration_url", "registration_id", "registered_at", "protocol_sha256"):
        if not _evidence_ok(k, r[k], fixture, now):
            bad.append(k)
    v, attested = r["verification"], False
    if not bad and isinstance(v, dict) and set(v) == {"method", "checked_by", "checked_at", "registration_id", "protocol_sha256"}:
        t = timestamp(v["checked_at"], now)
        attested = (v["method"] == "PUBLIC_RECORD_OPENED_AND_COMPARED" and isinstance(v["checked_by"], str) and len(v["checked_by"].strip()) >= 3
                    and t is not None and t >= timestamp(r["registered_at"], now)
                    and v["registration_id"] == r["registration_id"] and v["protocol_sha256"] == r["protocol_sha256"])
    return {"syntax_ok": not bad, "attested": attested, "externally_verified": False, "bad": bad}


def check_status(s, fixture=False, now=None):
    """Check governance/status.json. Returns {"decision": "ALLOW" | "DENY", "errors": [{"code", "field"}], "registration": ...}.
    Never raises on bad content. A missing, unknown, wrongly typed or contradictory field is DENY. The build uses fixture=False."""
    errors = []

    def deny(code, field):
        errors.append({"code": code, "field": field})

    def result(registration="NONE"):
        return {"decision": "DENY" if errors else "ALLOW", "errors": errors, "registration": "INVALID" if errors else registration}

    if not isinstance(s, dict):
        deny("NOT_A_RECORD", "status")
        return result()
    keys = STATUS_KEYS | ({"synthetic_fixture"} if fixture else set())
    for k in sorted(keys ^ set(s), key=str):
        deny("MISSING_FIELD" if k in keys else "UNKNOWN_FIELD", str(k))
    p = s.get("preregistration")
    if not isinstance(p, dict):
        deny("NOT_A_RECORD", "preregistration")
    else:
        for k in sorted(PREREG_KEYS ^ set(p), key=str):
            deny("MISSING_FIELD" if k in PREREG_KEYS else "UNKNOWN_FIELD", f"preregistration.{k}")
    if errors:
        return result()

    if fixture and s["synthetic_fixture"] is not True:
        deny("NOT_MARKED_AS_FIXTURE", "synthetic_fixture")
    for k, want in (("schema", "fsri-nvc-status/2"), ("working_id", "FS-NVC-01"), ("parent_module", "FSRI-LAB-CAPACITYSHIFT")):
        if s[k] != want:
            deny("WRONG_VALUE", k)
    if s["fsri_id"] is not None and not identifier(s["fsri_id"]):
        deny("WRONG_VALUE", "fsri_id")
    if s["software"] not in ("TESTED", "NOT_TESTED"):
        deny("UNKNOWN_STATUS", "software")
    for k in ("history", "rules"):
        if not isinstance(s[k], list) or not s[k]:
            deny("WRONG_TYPE", k)
    # This version holds synthetic data only, so nothing in it can be validated or carry a status that needs collected data.
    if s["evidence"] != SYNTHETIC:
        deny("ONLY_SYNTHETIC_DATA_HERE", "evidence")
    if s["empirically_validated"] is not False:
        deny("SYNTHETIC_CANNOT_VALIDATE", "empirically_validated")
    known = isinstance(s["research"], str) and s["research"] in RESEARCH
    if not known:
        deny("UNKNOWN_STATUS", "research")
    elif RESEARCH.index(s["research"]) > RESEARCH.index("REGISTERED"):
        deny("SYNTHETIC_CANNOT_VALIDATE", "research")
    if not isinstance(p["registered"], bool):
        deny("WRONG_TYPE", "preregistration.registered")
    if p["state"] not in ("DRAFT", "REGISTERED"):
        deny("UNKNOWN_STATUS", "preregistration.state")
    if not digest(p["draft_sha256"]):
        deny("BAD_DIGEST", "preregistration.draft_sha256")
    says = (p["registered"] is True, p["state"] == "REGISTERED", s["research"] == "REGISTERED")
    if len(set(says)) != 1:
        deny("REGISTERED_CONTRADICTION", "registered, state, research")

    ap = p["approvals"]
    if not isinstance(ap, dict) or set(ap) != set(APPROVALS):
        deny("WRONG_TYPE", "preregistration.approvals")
        ap = {}
    for k in APPROVALS:
        if ap.get(k) is not None and not decision(ap[k], now):
            deny("BAD_DECISION", f"preregistration.approvals.{k}")
    if not any(says):
        if p["receipt"] is not None:
            deny("RECEIPT_WITHOUT_REGISTRATION", "preregistration.receipt")
        return result()

    r = check_receipt(p["receipt"], fixture, now)
    for k in r["bad"]:
        deny("BAD_RECEIPT", f"preregistration.receipt.{k}")
    if r["syntax_ok"] and not r["attested"]:
        deny("RECEIPT_NOT_ATTESTED", "preregistration.receipt.verification")
    if r["syntax_ok"] and p["receipt"]["protocol_sha256"] != p["draft_sha256"]:
        deny("HASH_MISMATCH", "preregistration.receipt.protocol_sha256")
    for k in APPROVALS:
        a = ap.get(k)
        if a is None:
            deny("APPROVAL_MISSING", f"preregistration.approvals.{k}")
        elif decision(a, now) and a.get("protocol_sha256") != p["draft_sha256"]:
            deny("HASH_MISMATCH", f"preregistration.approvals.{k}")
        elif decision(a, now) and r["syntax_ok"] and timestamp(a["at"], now) > timestamp(p["receipt"]["registered_at"], now):
            deny("APPROVED_AFTER_REGISTRATION", f"preregistration.approvals.{k}")
    return result("ATTESTED_BY_A_PERSON_NOT_VERIFIED_BY_CODE")


# ---------- reference ----------
def reference():
    return {
        "movement": {k: movement(v["t0"], v["t1"]) for k, v in MOVEMENT_PRESETS.items()},
        "movement_invalid": [movement([1, 2, 3], [1, 2, 3, 4]), movement([11, 3, 4, 6], [4, 3, -1, 6])],
        "capacity": {k: {"t0": cohort(**v["t0"]), "t1": cohort(**v["t1"]),
                         "change": compare(v["t0"], v["t1"], v["same_definition"], v["same_mix"])} for k, v in CAPACITY_PRESETS.items()},
        "capacity_edge": [cohort(10, 5, 5, 1), cohort(10, 5.5, 4.5, 0), cohort(10, -1, 11, 0), cohort(10, 0, 0, 10), cohort(None, 6, 2, 2, eligibility_known=False)],
        "judgements": [judge(next(c for c in RECORDS["commitments"] if c["commitment_id"] == p["commitment_id"]),
                             next(a for a in RECORDS["actions"] if a["action_id"] == p["action_id"]), p["verdict"]) for p in RECORDS["pairs"]],
        "tally": tally(RECORDS),
        "order_known": [order_known(TIMELINE), order_known(TIMELINE[:4]), order_known([["statement", "2031-01-01", "certain"], ["decision", "2030-01-01", "certain"]])],
        "boundary": {k: boundary(v) for k, v in BOUNDARY_PRESETS.items()},
        "presets": {"movement": MOVEMENT_PRESETS, "capacity": CAPACITY_PRESETS, "boundary": BOUNDARY_PRESETS, "records": RECORDS, "timeline": TIMELINE},
    }


def close(a, b, tol=1e-9):
    if is_number(a) and is_number(b):
        return abs(a - b) <= tol * max(1, abs(a), abs(b))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(close(a[k], b[k], tol) for k in a)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(close(x, y, tol) for x, y in zip(a, b))
    return type(a) is type(b) and a == b


def main(argv):
    path = HERE / "reference_results.json"
    now = {"schema": "fsri-nvc-reference/1", "model_version": MODEL_VERSION, "data_category": SYNTHETIC, **reference()}
    if "--write" in argv:
        path.write_text(json.dumps(now, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    ok = close(json.loads(path.read_text(encoding="utf-8")), json.loads(json.dumps(now)))
    print("reference_results.json", "matches" if ok else "DIFFERS")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
