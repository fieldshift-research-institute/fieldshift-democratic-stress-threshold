"""Parliamentary decision engine v0.1 (FSRI-LAB-PMRC-001, section 10; FSRI-B32). Version in VERSION.

Model: lab/decision-engine/MODEL.md (Definition 1-6, Sats 1-4). Standard library only.

A decision is always evaluated under a rule from rules.json that is bound to an institution, a jurisdiction and a
decision type. There is no universal majority rule: evaluate() refuses a decision whose rule does not match it.

Three things are kept strictly apart (MODEL.md, section "What the engine does not measure"):
  counterfactual decisive capacity   computed here from recorded votes, holding everyone else fixed
  actual decisive capacity           needs the observed vote of the decision itself (outcome snapshot, later)
  observed policy influence          never computed here; it needs process evidence in the evidence register

    python -I lab/decision-engine/engine.py           # rewrite reference_results.json
    python -I lab/decision-engine/engine.py --check   # exit 1 if the committed file differs
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERSION = (HERE / "VERSION").read_text(encoding="utf-8").strip()
RULES = {r["rule_id"]: r for r in json.loads((HERE / "rules.json").read_text(encoding="utf-8"))["rules"]}
CATS = ("Ja", "Nej", "Avstår", "Frånvarande")
KINDS = {"NEGATIVE_PARLIAMENTARISM", "POSITIVE_PARLIAMENTARISM", "SIMPLE_MAJORITY_OF_VOTES_CAST",
         "PLURALITY", "SEQUENTIAL_PAIRWISE"}


class EngineError(ValueError):
    pass


def rule_for(decision):
    rid = decision.get("rule_id")
    if rid not in RULES:
        raise EngineError(f"unknown rule {rid!r}: every decision needs a rule from rules.json")
    rule = RULES[rid]
    for key in ("institution", "jurisdiction"):
        if decision.get(key) != rule[key]:
            raise EngineError(f"rule {rid} is for {key} {rule[key]!r}, not {decision.get(key)!r}")
    if decision.get("decision_type") not in rule["decision_types"]:
        raise EngineError(f"rule {rid} does not cover decision type {decision.get('decision_type')!r}")
    if rule["kind"] not in KINDS:
        raise EngineError(f"rule {rid} has unknown kind {rule['kind']!r}")
    return rule


def totals(groups):
    t = dict.fromkeys(CATS, 0)
    for g, votes in groups.items():
        for k, v in votes.items():
            if k not in CATS or not isinstance(v, int) or v < 0:
                raise EngineError(f"group {g}: bad count {k}={v!r}")
            t[k] += v
    return t


def binary_outcome(rule, t, members):
    """Outcome of a yes/no decision. Returns APPROVED, REJECTED or TIE_UNRESOLVED."""
    kind = rule["kind"]
    if kind == "NEGATIVE_PARLIAMENTARISM":       # rejected only if more than half of ALL members vote No
        return "REJECTED" if 2 * t["Nej"] > members else "APPROVED"
    if kind == "POSITIVE_PARLIAMENTARISM":       # approved only if more than half of ALL members vote Yes
        return "APPROVED" if 2 * t["Ja"] > members else "REJECTED"
    if kind == "SIMPLE_MAJORITY_OF_VOTES_CAST":  # abstentions and absences do not count
        if t["Ja"] == t["Nej"]:
            return "TIE_UNRESOLVED"              # the rule's tie-break (for example lot) is applied outside
        return "APPROVED" if t["Ja"] > t["Nej"] else "REJECTED"
    raise EngineError(f"{kind} is not a yes/no rule")


def evaluate(decision):
    rule = rule_for(decision)
    members = decision["members"]
    if rule["kind"] in ("PLURALITY", "SEQUENTIAL_PAIRWISE"):
        return evaluate_alternatives(decision, rule)
    t = totals(decision["groups"])
    if sum(t.values()) != members:
        raise EngineError(f"votes add up to {sum(t.values())}, not {members} members")
    return {"rule_id": rule["rule_id"], "totals": t, "outcome": binary_outcome(rule, t, members)}


def min_switches(decision, group):
    """Smallest number of the group's own members whose recorded vote must change, with every other vote fixed,
    to reverse the outcome (Definition 4). None if no reallocation of the group's members can do it."""
    rule = rule_for(decision)
    members = decision["members"]
    base = evaluate(decision)["outcome"]
    g = decision["groups"][group]
    size = sum(g.values())
    best = None
    # try every reallocation of the group's members over the categories; keep the one with fewest moves
    for ja in range(size + 1):
        for nej in range(size - ja + 1):
            for av in range(size - ja - nej + 1):
                fr = size - ja - nej - av
                new = {"Ja": ja, "Nej": nej, "Avstår": av, "Frånvarande": fr}
                groups = dict(decision["groups"], **{group: new})
                out = binary_outcome(rule, totals(groups), members)
                if out == base or out == "TIE_UNRESOLVED":
                    continue
                moved = sum(max(0, g.get(k, 0) - new[k]) for k in CATS)
                if best is None or moved < best[0]:
                    best = (moved, new, out)
    if best is None:
        return {"group": group, "counterfactually_decisive": False, "min_switches": None}
    return {"group": group, "counterfactually_decisive": True, "min_switches": best[0],
            "reallocation": best[1], "outcome_after": best[2]}


def counterfactual(decision, group, new_votes, label):
    """Named scenario: replace one group's votes, keep everything else fixed."""
    if sum(new_votes.values()) != sum(decision["groups"][group].values()):
        raise EngineError("a counterfactual may move a group's members between categories, not add or remove members")
    d = dict(decision, groups=dict(decision["groups"], **{group: new_votes}))
    r = evaluate(d)
    return {"id": label, "group": group, "votes": new_votes, "totals": r["totals"], "outcome": r["outcome"]}


def evaluate_alternatives(decision, rule):
    """PLURALITY: most first-round votes wins. SEQUENTIAL_PAIRWISE: a stated order of pairwise votes, the winner of
    each stage meets the next alternative (Definition 5). Without a stated order the result is BLOCKED."""
    ballots = decision.get("ballots")
    if rule["kind"] == "PLURALITY":
        counts = {}
        for grp in ballots:
            counts[grp["first"]] = counts.get(grp["first"], 0) + grp["n"]
        top = max(counts.values())
        winners = sorted(a for a, c in counts.items() if c == top)
        return {"rule_id": rule["rule_id"], "counts": counts,
                "outcome": winners[0] if len(winners) == 1 else "TIE_UNRESOLVED"}
    order = decision.get("order")
    if not order:
        return {"rule_id": rule["rule_id"], "outcome": "BLOCKED",
                "reason": "the order of votes (propositionsordning) is not known; it is not guessed"}
    stages = []
    current = order[0]
    for challenger in order[1:]:
        yes = sum(b["n"] for b in ballots if prefers(b, current, challenger))
        no = sum(b["n"] for b in ballots if prefers(b, challenger, current))
        abstain = sum(b["n"] for b in ballots) - yes - no
        if yes == no:
            return {"rule_id": rule["rule_id"], "stages": stages, "outcome": "TIE_UNRESOLVED",
                    "tie": [current, challenger]}
        winner = current if yes > no else challenger
        stages.append({"pair": [current, challenger], "for_first": yes, "for_second": no, "abstain": abstain,
                       "winner": winner})
        current = winner
    return {"rule_id": rule["rule_id"], "stages": stages, "outcome": current}


def prefers(ballot, a, b):
    """True if the group votes for a over b. A group abstains on a pair unless both are in its stated ranking."""
    rank = ballot["ranking"]
    return a in rank and b in rank and rank.index(a) < rank.index(b)


# ---------------------------------------------------------------- reference cases

def c2026_pm_vote():
    """The 30 November 2026 vote on the Speaker's proposal for prime minister, from the frozen baseline v0.1."""
    base = json.loads((HERE.parent / "capacityshift-cases" / "c2026" / "budget-2026-12" / "baseline_v0.1"
                       / "baseline.json").read_text(encoding="utf-8"))
    d = next(x for x in base["decisions"] if x["dok_id"] == "HE191130-1")
    return {"decision_id": d["decision_id"], "institution": "Sveriges riksdag", "jurisdiction": "SE",
            "decision_type": "pm_confirmation", "rule_id": "SE-RIKSDAG-RF-6-4", "members": d["seats_total"],
            "date": d["date"], "groups": d["by_party"], "evidence_status": d["evidence_status"]}


def reference():
    pm = c2026_pm_vote()
    pm_result = evaluate(pm)
    out = {"version": VERSION, "cases": []}
    out["cases"].append({
        "id": "C2026-PM-2026-11-30", "data_type": "EMPIRICAL", "source": "baseline_v0.1 (frozen, commit 341b7c0)",
        "result": pm_result,
        "pivot_analysis": [min_switches(pm, g) for g in sorted(pm["groups"])],
        "named_counterfactuals": [
            counterfactual(pm, "SD", {"Ja": 0, "Nej": 17, "Avstår": 44, "Frånvarande": 1}, "CF-PM-SD-17"),
            counterfactual(pm, "C", {"Ja": 0, "Nej": 25, "Avstår": 0, "Frånvarande": 0}, "CF-PM-C-ALL"),
        ],
        "note": "Counterfactual decisive capacity only. It is not actual decisive capacity in a later decision and "
                "not evidence of policy influence. Political feasibility of any reallocation is not assumed.",
    })
    synth = {"institution": "Synthetic assembly", "jurisdiction": "SYNTH", "members": 101}
    cases = [
        ("SYN-POS-1", dict(synth, decision_type="investiture", rule_id="SYNTH-POSITIVE",
                           groups={"A": {"Ja": 50, "Nej": 0, "Avstår": 0, "Frånvarande": 0},
                                   "B": {"Ja": 0, "Nej": 20, "Avstår": 31, "Frånvarande": 0}})),
        ("SYN-NEG-1", dict(synth, decision_type="investiture", rule_id="SYNTH-NEGATIVE",
                           groups={"A": {"Ja": 50, "Nej": 0, "Avstår": 0, "Frånvarande": 0},
                                   "B": {"Ja": 0, "Nej": 20, "Avstår": 31, "Frånvarande": 0}})),
        ("SYN-SIMPLE-TIE", dict(synth, decision_type="ordinary", rule_id="SYNTH-SIMPLE",
                                groups={"A": {"Ja": 40, "Nej": 0, "Avstår": 10, "Frånvarande": 0},
                                        "B": {"Ja": 0, "Nej": 40, "Avstår": 0, "Frånvarande": 11}})),
    ]
    for cid, d in cases:
        out["cases"].append({"id": cid, "data_type": "SYNTHETIC", "result": evaluate(d),
                             "pivot_analysis": [min_switches(d, g) for g in sorted(d["groups"])]})
    alts = dict(synth, decision_type="budget_framework", rule_id="SYNTH-SEQUENTIAL",
                ballots=[{"group": "A", "n": 40, "ranking": ["X", "Y", "Z"]},
                         {"group": "B", "n": 35, "ranking": ["Y", "Z", "X"]},
                         {"group": "C", "n": 26, "ranking": ["Z", "X", "Y"]}])
    for i, order in enumerate((["X", "Y", "Z"], ["Y", "Z", "X"], ["Z", "X", "Y"]), 1):  # a majority cycle (Sats 3)
        out["cases"].append({"id": f"SYN-SEQ-ORDER-{i}", "data_type": "SYNTHETIC", "order": order,
                             "result": evaluate(dict(alts, order=order))})
    out["cases"].append({"id": "SYN-SEQ-NO-ORDER", "data_type": "SYNTHETIC", "result": evaluate(alts)})
    plur = dict(synth, decision_type="budget_framework", rule_id="SYNTH-PLURALITY",
                ballots=[{"group": "A", "n": 40, "first": "X"}, {"group": "B", "n": 35, "first": "Y"},
                         {"group": "C", "n": 26, "first": "Z"}])
    out["cases"].append({"id": "SYN-PLURALITY", "data_type": "SYNTHETIC", "result": evaluate(plur)})
    return out


def main(argv):
    text = json.dumps(reference(), ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    path = HERE / "reference_results.json"
    if "--check" in argv:
        if path.read_text(encoding="utf-8") != text:
            print("reference_results.json differs from a fresh run")
            return 1
        print("reference results are current")
        return 0
    path.write_text(text, encoding="utf-8", newline="\n")
    print("wrote", path.name)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
