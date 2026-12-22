"""FS-ACR-01: evidence register. Validates evidence.json and seals each record with the SHA-256 of its content.

  python -I register.py --check   validate records and hashes
  python -I register.py --seal    recompute the hashes after an edit (add a correction entry when a claim changes)
"""
import hashlib
import json
import re
import sys
from pathlib import Path

PATH = Path(__file__).resolve().parent / "evidence.json"
FIELDS = {"id", "group", "date", "claim", "source", "url", "definition", "method", "strength", "limits", "scope", "status", "check",
          "retrieved", "corrections", "timeline", "version_hash"}
STATUSES = {"CONFIRMED", "PROBABLE", "UNKNOWN", "HYPOTHESIS"}
CHECKS = {"SEARCH_INDEX", "NOT_REACHED", "COMPUTED"}
BILINGUAL = ("claim", "definition", "method", "strength", "limits", "scope")


def digest(rec):
    body = {k: v for k, v in rec.items() if k != "version_hash"}
    return hashlib.sha256(json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def problems(records):
    out, seen = [], set()
    for r in records:
        rid = r.get("id", "?")
        if set(r) != FIELDS:
            out.append(f"{rid}: fields {sorted(set(r) ^ FIELDS)}")
            continue
        if rid in seen or not re.fullmatch(r"ACR-[NRC]\d{2}", rid):
            out.append(f"{rid}: bad or repeated id")
        seen.add(rid)
        for k in BILINGUAL:
            if set(r[k]) != {"en", "sv"} or not all(r[k].values()):
                out.append(f"{rid}: {k} needs both languages")
        if r["status"] not in STATUSES or r["check"] not in CHECKS:
            out.append(f"{rid}: unknown status or check")
        if r["check"] == "NOT_REACHED" and r["status"] in ("CONFIRMED", "PROBABLE"):
            out.append(f"{rid}: a source that was not reached cannot confirm a claim")
        if r["url"] and not r["url"].startswith("https://"):
            out.append(f"{rid}: url is not https")
        if r["version_hash"] != digest(r):
            out.append(f"{rid}: content differs from its hash")
    return out


def load():
    return json.loads(PATH.read_text(encoding="utf-8"))


def main(argv):
    data = load()
    if "--seal" in argv:
        for r in data["records"]:
            r["version_hash"] = digest(r)
        PATH.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    bad = problems(data["records"])
    print("\n".join(bad) or f"evidence.json is valid ({len(data['records'])} records)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
