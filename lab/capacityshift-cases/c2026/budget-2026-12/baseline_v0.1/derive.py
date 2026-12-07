"""C2026, budget event series, prospective baseline v0.1: derive baseline.json from the archived raw files.

Everything here comes from the files in raw/, fetched from Sveriges riksdag open data (data.riksdagen.se) on
2026-12-07 at 21:58-21:59 UTC (see raw/retrieval_log.tsv and the server Date headers). Nothing known after that
time is used. The budget vote (2026/27:FiU1, rambeslutet) is PLANNED, not held, in these sources.

Rules applied are stated in RULES and are the analyst's reading, not a statement from the Riksdag:
  RF 6 kap. 4 §: the Speaker's proposal for prime minister is rejected if more than half of the members
  of the Riksdag vote against it. With 349 members, rejection needs at least 175 No votes.

Counterfactuals change only the named group and keep every other recorded vote fixed. They describe
counterfactual decisive capacity under that rule. They are not evidence of actual influence on policy.

    python -I derive.py           # write baseline.json and MANIFEST.json
    python -I derive.py --check   # exit 1 if either file differs from a fresh derivation
"""
import collections
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = HERE / "raw"
MEMBERS = 349
RULES = {
    "pm_vote": {"source": "Regeringsformen 6 kap. 4 §", "rule": "rejected if No > MEMBERS / 2",
                "members": MEMBERS, "no_votes_needed_to_reject": MEMBERS // 2 + 1,
                "status": "analyst reading of the constitution; legal text not archived in this snapshot"},
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(name):
    return json.loads((RAW / name).read_text(encoding="utf-8"))


def pm_vote():
    rows = load("pm_vote_2026-11-30_members.json")["voteringlista"]["votering"]
    by_party = collections.defaultdict(collections.Counter)
    for r in rows:
        by_party[r["parti"]][r["rost"]] += 1
    grouped = {g["parti"]: {k: int(g[k] or 0) for k in ("Ja", "Nej", "Avstår", "Frånvarande")}
               for g in load("pm_vote_2026-11-30_by_party.json")["voteringlista"]["votering"]}
    member_level = {p: {k: c.get(k, 0) for k in ("Ja", "Nej", "Avstår", "Frånvarande")} for p, c in by_party.items()}
    doc = load("pm_vote_2026-11-30_document.json")["votering"]["dokument"]
    totals = collections.Counter()
    for c in member_level.values():
        totals.update(c)
    need = RULES["pm_vote"]["no_votes_needed_to_reject"]
    no = totals["Nej"]
    cf = []
    sd = member_level["SD"]
    k = need - no
    cf.append({"id": "CF-PM-SD", "change": f"{k} SD members who abstained vote No instead; all other votes unchanged",
               "feasible_within_group": sd["Avstår"] >= k, "no_votes": no + k, "rejected": no + k >= need})
    c = member_level["C"]
    moved = c["Ja"] + c["Avstår"]
    cf.append({"id": "CF-PM-C", "change": f"all {moved} C members who voted Yes or abstained vote No instead; all other votes unchanged",
               "feasible_within_group": True, "no_votes": no + moved, "rejected": no + moved >= need})
    return {
        "decision_id": "RD-2026/27-1130-1", "dok_id": doc["dok_id"], "votering_id": doc["sourceid"],
        "title": doc["titel"], "date": doc["datum"][:10], "published": doc["publicerad"],
        "status": "HELD", "evidence_status": "PRIMARY_VERIFIED",
        "rule": RULES["pm_vote"],
        "by_party": dict(sorted(member_level.items())),
        "member_level_matches_party_grouping": member_level == grouped,
        "totals": {k: totals[k] for k in ("Ja", "Nej", "Avstår", "Frånvarande")},
        "seats_by_party_in_this_vote": {p: sum(v.values()) for p, v in sorted(member_level.items())},
        "seats_total": sum(totals.values()),
        "outcome_under_rule": "approved" if no < need else "rejected",
        "counterfactuals": cf,
        "not_implied": ["actual influence on policy", "an agreement between any parties", "budget support",
                        "support or opposition to any later decision"],
    }


def budget():
    lst = load("fiu1_2026-27_dokumentlista.json")["dokumentlista"]["dokument"][0]
    st = load("fiu1_2026-27_dokumentstatus.json")["dokumentstatus"]
    acts = [{"code": a["kod"], "name": a["namn"], "date": a["datum"][:10], "status": a["status"]}
            for a in st["dokaktivitet"]["aktivitet"]]
    refs = st["dokreferens"]["referens"]
    motions = []
    for r in refs:
        if r["ref_dok_typ"] != "mot":
            continue
        sub = r.get("ref_dok_subtitel") or ""
        parties = sub[sub.rfind("(") + 1:sub.rfind(")")].replace(" ", "").split(",") if "(" in sub else []
        motions.append({"dok_id": r["ref_dok_id"], "number": f'{r["ref_dok_rm"]}:{r["ref_dok_bet"]}',
                        "title": r["ref_dok_titel"], "parties": parties})
    props = [{"dok_id": r["ref_dok_id"], "title": r["ref_dok_titel"]} for r in refs if r["ref_dok_typ"] == "prop"]
    cal = load("kammaren_kalender.json")["kalenderlista"]["kalender"]
    chamber = [{"start": x["DTSTART"], "summary": x["SUMMARY"], "start_status": x.get("XRDDTSTARTSTATUS", ""),
                "calendar_id": x["XRDDOKID"], "last_modified": x["LAST-MODIFIED"]}
               for x in cal if x["DTSTART"][:8] in ("20261208", "20261209")]
    return {
        "decision_id": "RD-2026/27-FiU1", "dok_id": lst["dok_id"], "title": lst["titel"],
        "status": "PLANNED", "evidence_status": "PRIMARY_VERIFIED",
        "evidence_note": "The Riksdag lists the decision as planned. The outcome is unknown at the snapshot time and must not be coded here.",
        "register_status": lst["status"], "justering_planned": lst["justeringsdag"],
        "statustext": st["dokuppgift"]["uppgift"]["text"],
        "activities": acts,
        "chamber_calendar_8_9_december": sorted(chamber, key=lambda x: x["start"]),
        "budget_motions_treated": motions,
        "propositions_treated": props,
        "source_discrepancy": "The order reports that the Riksdag budget page gave 7 December for FiU1 and the matter page "
                              "8 December for adjustment and printing. This snapshot archives only the open-data records, "
                              "which list adjustment, tabling and printing permission on 8 December as planned. "
                              "The budget web page itself is not archived here.",
    }


def baseline():
    log = [line.split("\t") for line in (RAW / "retrieval_log.tsv").read_text(encoding="utf-8").splitlines() if line]
    return {
        "schema": "fsri-c2026-baseline/0.1", "case_id": "C2026", "event_series": "budget-2026-12",
        "snapshot": "baseline_v0.1", "data_type": "EMPIRICAL",
        "knowledge_cutoff_utc": max(t for _, t, _ in log),
        "principle": "Prospective baseline: frozen before the planned budget decision of 9 December 2026. "
                     "Later information goes into a new version; this snapshot is never edited.",
        "frozen_pledge_sample": "Not included, not changed. The frozen sample of 48 policy pledges stays where it is.",
        "decisions": [pm_vote(), budget()],
        "not_verified_in_this_snapshot": [
            "Mandate distribution from the Election Authority (Valmyndigheten): not fetched. Seats per party are taken "
            "from the members recorded in the 30 November vote, which includes substitutes serving that day.",
            "Centre Party national council decision of 29 November: not archived.",
            "Change of government on 4 December: not archived.",
            "Public statements of 6 December on budget support (news articles, posts, broadcasts): not archived; "
            "evidence status REPORTED at most.",
            "Individual pledge identifiers (promise_id) in the frozen sample: not resolved here.",
        ],
    }


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


def manifest(baseline_text):
    files = sorted(p for p in RAW.iterdir() if p.is_file())
    return {
        "schema": "fsri-snapshot-manifest/0.1", "case_id": "C2026", "snapshot": "baseline_v0.1",
        "raw_files_sha256": {p.name: sha(p) for p in files},
        "derived_files_sha256": {"baseline.json": hashlib.sha256(baseline_text.encode("utf-8")).hexdigest(),
                                 "derive.py": sha(HERE / "derive.py")},
        "note": "Raw files are byte-exact server responses (git attribute -text). Derived files are recomputed by derive.py.",
    }


if __name__ == "__main__":
    b = dump(baseline())
    m = dump(manifest(b))
    if "--check" in sys.argv:
        ok = (HERE / "baseline.json").read_text(encoding="utf-8") == b and (HERE / "MANIFEST.json").read_text(encoding="utf-8") == m
        print("baseline and manifest are current" if ok else "baseline or manifest differs from the raw files")
        sys.exit(0 if ok else 1)
    (HERE / "baseline.json").write_text(b, encoding="utf-8", newline="\n")
    (HERE / "MANIFEST.json").write_text(m, encoding="utf-8", newline="\n")
    print("wrote baseline.json and MANIFEST.json")
