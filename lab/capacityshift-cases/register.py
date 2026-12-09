"""CapacityShift case register: append-only evidence and hypothesis records (FSRI-B31).

One JSON record per line in register.jsonl. Each record carries seq (1, 2, ...), prev (the sha256 of the previous
record, "" for the first) and sha256 (of the record's canonical JSON without the sha256 field). Changing or deleting
an earlier line breaks the chain, so the file can only grow. A status change is a new record for the same claim or
hypothesis, never an edit.

Evidence status (FSRI-B32, shared by all CapacityShift cases): UNKNOWN, REPORTED (secondary source or provided
article only), PRIMARY_VERIFIED, INDEPENDENTLY_CORROBORATED, CONTRADICTED, DISPUTED, NOT_APPLICABLE. A primary source
can verify that a statement was made; it does not by itself verify that the content of the statement is true.
Hypothesis status: PROPOSED, PREREGISTERED, then SUPPORTED, NOT_SUPPORTED or ABSORBED (absorbed by existing measures).

FSRI-B39 extensions (backwards compatible, every earlier record stays valid):
  * kind "module_hypothesis": a hypothesis of the shared PPIR entrance that spans cases (PPIR-H1 ... PPIR-H6), with the
    full field set of the order (section 19). design is EXPLORATORY or CONFIRMATORY; CONFIRMATORY needs a
    preregistration reference and cannot be recorded at PROPOSED.
  * optional evidence fields on claims (order section 17), checked when present: UTC timestamps, https source URLs
    that are not internal document links, a 64-hex document hash, public visibility, and "supersedes", which must
    name the sha256 of an earlier record of the same claim. A correction is always a new record.

    python -I lab/capacityshift-cases/register.py --check    # exit 1 if the register is invalid
"""
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REGISTER = HERE / "register.jsonl"

KINDS = {"case", "claim", "hypothesis", "module_hypothesis"}
EVIDENCE = {"UNKNOWN", "REPORTED", "PRIMARY_VERIFIED", "INDEPENDENTLY_CORROBORATED", "CONTRADICTED", "DISPUTED",
            "NOT_APPLICABLE"}
EVIDENCE_START = {"UNKNOWN", "REPORTED", "NOT_APPLICABLE"}
EVIDENCE_NEXT = {
    "UNKNOWN": {"REPORTED", "PRIMARY_VERIFIED", "INDEPENDENTLY_CORROBORATED", "CONTRADICTED", "DISPUTED", "NOT_APPLICABLE"},
    "REPORTED": {"PRIMARY_VERIFIED", "INDEPENDENTLY_CORROBORATED", "CONTRADICTED", "DISPUTED"},
    "PRIMARY_VERIFIED": {"INDEPENDENTLY_CORROBORATED", "CONTRADICTED", "DISPUTED"},
    "INDEPENDENTLY_CORROBORATED": {"CONTRADICTED", "DISPUTED"},
    "DISPUTED": {"PRIMARY_VERIFIED", "INDEPENDENTLY_CORROBORATED", "CONTRADICTED"},
    "CONTRADICTED": {"DISPUTED"},
    "NOT_APPLICABLE": set(),
}
NEEDS_SOURCE = {"PRIMARY_VERIFIED", "INDEPENDENTLY_CORROBORATED", "CONTRADICTED", "DISPUTED"}
HYPOTHESIS = {"PROPOSED", "PREREGISTERED", "SUPPORTED", "NOT_SUPPORTED", "ABSORBED"}
HYPOTHESIS_START = {"PROPOSED"}
HYPOTHESIS_NEXT = {"PROPOSED": {"PREREGISTERED", "ABSORBED"}, "PREREGISTERED": {"SUPPORTED", "NOT_SUPPORTED", "ABSORBED"},
                   "SUPPORTED": set(), "NOT_SUPPORTED": set(), "ABSORBED": set()}
REQUIRED = {"case": {"case_id", "name", "status_note"},
            "claim": {"case_id", "claim_id", "topic", "evidence_status", "primary_source_to_obtain", "recorded_at"},
            "hypothesis": {"case_id", "hypothesis_id", "statement", "rival", "status", "recorded_at"},
            "module_hypothesis": {"hypothesis_id", "cases", "title", "statement", "rationale", "operationalisation",
                                  "independent_variables", "dependent_variables", "rival_explanations", "falsification",
                                  "evidence_requirements", "analysis_plan", "status", "design", "case_hypotheses",
                                  "limitations", "recorded_at"}}
DESIGNS = {"EXPLORATORY", "CONFIRMATORY"}
UTC = re.compile(r"^\d{4}-\d{2}-\d{2}(T\d{2}:\d{2}(:\d{2})?Z)?$")
DATE_FIELDS = ("publication_date", "event_date", "observation_date", "retrieval_date", "verification_date")
INTERNAL_HOSTS = ("drive.google.", "docs.google.", "sharepoint.", "onedrive.", "1drv.ms", "dropbox.")
VISIBILITY = {"PUBLIC", "INTERNAL"}


class RegisterError(ValueError):
    pass


def digest(record):
    body = {k: v for k, v in record.items() if k != "sha256"}
    return hashlib.sha256(json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def check_evidence_fields(rec, where, history):
    """Order section 17 fields on a claim record. Only fields that are present are checked."""
    for f in DATE_FIELDS:
        if f in rec and not (isinstance(rec[f], str) and UTC.match(rec[f])):
            raise RegisterError(f"{where}: {f} must be a UTC date or timestamp (YYYY-MM-DD or YYYY-MM-DDThh:mm[:ss]Z)")
    url = rec.get("source_url")
    if url is not None:
        low = str(url).lower()
        if not low.startswith("https://") or any(h in low for h in INTERNAL_HOSTS):
            raise RegisterError(f"{where}: source_url must be a public https address, not an internal document link")
    h = rec.get("document_sha256")
    if h is not None and not re.fullmatch(r"[0-9a-f]{64}", str(h)):
        raise RegisterError(f"{where}: document_sha256 must be 64 lowercase hex digits")
    vis = rec.get("public_visibility")
    if vis is not None and vis not in VISIBILITY:
        raise RegisterError(f"{where}: public_visibility must be PUBLIC or INTERNAL")
    sup = rec.get("supersedes")
    if sup is not None and sup not in history.get(rec["claim_id"], ()):
        raise RegisterError(f"{where}: supersedes must name the sha256 of an earlier record of the same claim")


def validate(records):
    """Raise RegisterError on the first broken rule. Returns the latest status per claim and hypothesis."""
    prev, cases, claims, hyps, history = "", set(), {}, {}, {}
    for n, rec in enumerate(records, 1):
        where = f"record {n}"
        if rec.get("seq") != n:
            raise RegisterError(f"{where}: seq must be {n}")
        if rec.get("prev") != prev:
            raise RegisterError(f"{where}: prev does not match the previous record (history changed)")
        if rec.get("sha256") != digest(rec):
            raise RegisterError(f"{where}: sha256 does not match the content (record changed)")
        kind = rec.get("kind")
        if kind not in KINDS:
            raise RegisterError(f"{where}: unknown kind {kind!r}")
        missing = REQUIRED[kind] - set(rec)
        if missing:
            raise RegisterError(f"{where}: missing {sorted(missing)}")
        if kind == "case":
            if rec["case_id"] in cases:
                raise RegisterError(f"{where}: case {rec['case_id']} already registered")
            cases.add(rec["case_id"])
        elif kind == "module_hypothesis":
            if not rec["cases"] or any(c not in cases for c in rec["cases"]):
                raise RegisterError(f"{where}: every case of {rec['hypothesis_id']} must be registered")
            if rec["design"] not in DESIGNS:
                raise RegisterError(f"{where}: design must be EXPLORATORY or CONFIRMATORY")
            if rec["design"] == "CONFIRMATORY" and (not rec.get("preregistration") or rec["status"] == "PROPOSED"):
                raise RegisterError(f"{where}: a confirmatory hypothesis needs a preregistration and cannot be PROPOSED")
        elif rec["case_id"] not in cases:
            raise RegisterError(f"{where}: case {rec['case_id']} is not registered")
        if kind == "claim":
            cid, st = rec["claim_id"], rec["evidence_status"]
            if st not in EVIDENCE:
                raise RegisterError(f"{where}: unknown evidence status {st!r}")
            if cid not in claims and st not in EVIDENCE_START:
                raise RegisterError(f"{where}: claim {cid} must start at UNKNOWN, REPORTED or NOT_APPLICABLE")
            if cid in claims and st not in EVIDENCE_NEXT[claims[cid]]:
                raise RegisterError(f"{where}: {claims[cid]} -> {st} is not allowed for {cid}")
            if st in NEEDS_SOURCE and not rec.get("source_ref"):
                raise RegisterError(f"{where}: {st} needs a source_ref")
            check_evidence_fields(rec, where, history)
            claims[cid] = st
            history.setdefault(cid, []).append(rec["sha256"])
        if kind in ("hypothesis", "module_hypothesis"):
            hid, st = rec["hypothesis_id"], rec["status"]
            if st not in HYPOTHESIS:
                raise RegisterError(f"{where}: unknown hypothesis status {st!r}")
            if hid not in hyps and st not in HYPOTHESIS_START:
                raise RegisterError(f"{where}: hypothesis {hid} must start at PROPOSED")
            if hid in hyps and st not in HYPOTHESIS_NEXT[hyps[hid]]:
                raise RegisterError(f"{where}: {hyps[hid]} -> {st} is not allowed for {hid}")
            hyps[hid] = st
        prev = rec["sha256"]
    return {"cases": sorted(cases), "claims": claims, "hypotheses": hyps}


def append(records, record):
    """Return records plus one new record, chained and validated. Never modifies earlier records."""
    rec = dict(record, seq=len(records) + 1, prev=records[-1]["sha256"] if records else "")
    rec.pop("sha256", None)
    rec["sha256"] = digest(rec)
    out = list(records) + [rec]
    validate(out)
    return out


def load(path=REGISTER):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def dump(records):
    return "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records)


if __name__ == "__main__":
    try:
        state = validate(load())
    except RegisterError as e:
        print(f"register invalid: {e}")
        sys.exit(1)
    print(f"register valid: {len(state['cases'])} cases, {len(state['claims'])} claims, {len(state['hypotheses'])} hypotheses")
