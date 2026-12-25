"""FS-NVC-01: source and evidence register. Validates evidence.json and seals each source with the SHA-256 of its content.

A source whose page was not opened can be PARTLY checked at most, and its strength is at most "low".
  python -I register.py --check   validate records and hashes
  python -I register.py --seal    recompute the hashes after an edit (add a correction entry when a claim changes)
"""
import hashlib
import json
import re
import sys
from pathlib import Path

PATH = Path(__file__).resolve().parent / "evidence.json"
SOURCE = {"id", "group", "type", "authors", "year", "title", "venue", "doi", "url", "locator", "published_at", "published_precision", "read_level", "status",
          "independent_of_case", "strength", "claim", "interpretation", "limits", "retrieved", "corrections", "version_hash"}
GROUPS = {"case", "law", "theory", "rival", "data", "method"}
READ = ("none", "metadata", "search_snippet", "abstract", "official_decision", "fulltext")
OPENED = READ[3:]
STATUS = {"VERIFIED", "PARTLY", "NOT_REACHED"}
STRENGTH = ("none", "low", "moderate", "high")
CLAIM = {"claim_id", "source_id", "claim_type", "actor", "attributable", "text", "conclusion", "match_status", "evidence_status", "reviewed_level"}
CLAIM_TYPES = {"normative_judgement", "checkable_claim", "policy_proposal", "adopted_decision", "implementation", "hypothetical_analogy", "reception"}
EVENT = {"event_id", "stage", "date", "precision", "text", "source_id"}
STAGES = {"statement", "proposal", "decision", "in_force", "implementation", "outcome", "publication"}


def digest(rec):
    body = {k: v for k, v in rec.items() if k != "version_hash"}
    return hashlib.sha256(json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def both(x):
    return isinstance(x, dict) and set(x) == {"en", "sv"} and all(isinstance(v, str) and v for v in x.values())


def problems(data):
    out, seen = [], set()
    for r in data["sources"]:
        rid = r.get("id", "?")
        if set(r) != SOURCE:
            out.append(f"{rid}: fields {sorted(set(r) ^ SOURCE)}")
            continue
        if rid in seen or not re.fullmatch(r"NVC-S\d{2}", rid):
            out.append(f"{rid}: bad or repeated id")
        seen.add(rid)
        if r["group"] not in GROUPS or r["read_level"] not in READ or r["status"] not in STATUS or r["strength"] not in STRENGTH:
            out.append(f"{rid}: unknown group, read level, status or strength")
            continue
        if not all(both(r[k]) for k in ("claim", "interpretation", "limits")):
            out.append(f"{rid}: both languages are needed")
        if r["status"] == "VERIFIED" and r["read_level"] not in OPENED:
            out.append(f"{rid}: a source that was not opened cannot be VERIFIED")
        if (r["status"] == "NOT_REACHED") != (r["read_level"] == "none") or (r["read_level"] == "none" and r["strength"] != "none"):
            out.append(f"{rid}: status, read level and strength disagree")
        if (r["read_level"] == "none") != (r["retrieved"] is None):
            out.append(f"{rid}: a source that was not reached has no retrieval date, and every other source has one")
        if r["read_level"] not in OPENED and r["strength"] not in ("none", "low"):
            out.append(f"{rid}: strength above low without opening the source")
        if not str(r["url"]).startswith("https://"):
            out.append(f"{rid}: url is not https")
        if r["published_precision"] == "unknown" and r["published_at"] is not None:
            out.append(f"{rid}: a date without a known precision")
        if r["version_hash"] != digest(r):
            out.append(f"{rid}: content differs from its hash")
    for c in data["claims"]:
        if set(c) != CLAIM or c["claim_type"] not in CLAIM_TYPES or c["source_id"] not in seen or not both(c["text"]) or not both(c["conclusion"]):
            out.append(f"{c.get('claim_id')}: bad claim")
        elif c["claim_type"] in ("normative_judgement", "hypothetical_analogy") and c["evidence_status"] != "not_applicable":
            out.append(f"{c['claim_id']}: a judgement or an analogy is not evidence of an outcome")
    for e in data["events"]:
        if set(e) != EVENT or e["stage"] not in STAGES or e["source_id"] not in seen or not both(e["text"]) or (e["date"] is None) != (e["precision"] == "unknown"):
            out.append(f"{e.get('event_id')}: bad event")
    ids = [c["claim_id"] for c in data["claims"]] + [e["event_id"] for e in data["events"]]
    if len(ids) != len(set(ids)):
        out.append("repeated claim or event id")
    return out


def load():
    return json.loads(PATH.read_text(encoding="utf-8"))


def main(argv):
    data = load()
    if "--seal" in argv:
        for r in data["sources"]:
            r["version_hash"] = digest(r)
        PATH.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    bad = problems(data)
    print("\n".join(bad) or f"evidence.json is valid ({len(data['sources'])} sources, {len(data['claims'])} claims, {len(data['events'])} events)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
