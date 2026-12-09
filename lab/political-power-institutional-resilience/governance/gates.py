"""Research and publication gates A-E of the PPIR entrance (FSRI-B39). Names: PPIR-A ... PPIR-E.

The prefix keeps them apart from the infrastructure gates G1-G5 and the PMRC gates PMRC-G0 ... PMRC-G12 (FSRI-B32 (4)).
gates.json declares every criterion with a status. This module refuses a declaration that claims more than its
evidence shows:

  * PASS needs evidence: repository paths that exist (a test file, a model, a results file);
  * a criterion of kind "approval" can only be PASS with an owner approval (Thomas Hedlund Leijon, FSRI-B<n>);
  * a criterion of kind "result" takes its status from the committed results file, not from the declaration;
  * a gate is PASS only when every criterion is PASS. Otherwise it is AWAITING_APPROVAL (only approvals missing),
    BLOCKED (something blocks it) or NOT_MET.

    python -I governance/gates.py   # validate gates.json and print the gate states
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
STATES = ("PASS", "NOT_MET", "AWAITING_APPROVAL", "BLOCKED")
KINDS = ("evidence", "approval", "result")
GATES = ("PPIR-A", "PPIR-B", "PPIR-C", "PPIR-D", "PPIR-E")
OWNER = "Thomas Hedlund Leijon"
DECISION = re.compile(r"^FSRI-B\d+$")


class GateError(ValueError):
    pass


def _exists(p, root):
    return isinstance(p, str) and p and ".." not in Path(p).parts and not Path(p).is_absolute() and (root / p).exists()


def criterion_status(c, root=ROOT):
    st, kind = c.get("status"), c.get("kind")
    if st not in STATES:
        raise GateError(f"{c.get('id')}: unknown status {st!r}")
    if kind not in KINDS:
        raise GateError(f"{c.get('id')}: unknown kind {kind!r}")
    if kind == "result":
        path = c.get("results")
        if not _exists(path, root):
            raise GateError(f"{c['id']}: results file missing")
        verdict = json.loads((root / path).read_text(encoding="utf-8")).get("gate_verdict")
        derived = "PASS" if verdict == "PASS" else ("NOT_MET" if verdict == "FAIL" else "BLOCKED")
        if st != derived:
            raise GateError(f"{c['id']}: declared {st} but the committed result says {verdict}")
        return derived
    if st == "PASS":
        ev = c.get("evidence")
        if not ev or not all(_exists(p, root) for p in ev):
            raise GateError(f"{c['id']}: PASS without evidence that exists in the repository")
        if kind == "approval":
            a = c.get("approval") or {}
            if a.get("approved_by") != OWNER or not DECISION.match(a.get("reference", "")):
                raise GateError(f"{c['id']}: PASS needs an owner approval with a decision reference")
    if kind == "approval" and st == "NOT_MET":
        raise GateError(f"{c['id']}: an approval criterion is AWAITING_APPROVAL or PASS, never NOT_MET")
    return st


def gate_status(states):
    if all(s == "PASS" for s in states):
        return "PASS"
    if "BLOCKED" in states:
        return "BLOCKED"
    if "NOT_MET" in states:
        return "NOT_MET"
    return "AWAITING_APPROVAL"


def evaluate(doc=None, root=ROOT):
    doc = doc or json.loads((HERE / "gates.json").read_text(encoding="utf-8"))
    gates = doc.get("gates", [])
    if [g.get("gate") for g in gates] != list(GATES):
        raise GateError(f"gates must be exactly {GATES} in order")
    out = []
    for g in gates:
        ids = [c.get("id") for c in g["criteria"]]
        if len(ids) != len(set(ids)) or not all(i and i.startswith(g["gate"] + ".") for i in ids):
            raise GateError(f"{g['gate']}: criterion ids must be unique and start with the gate name")
        crit = [dict(c, status=criterion_status(c, root)) for c in g["criteria"]]
        out.append({"gate": g["gate"], "status": gate_status([c["status"] for c in crit]), "criteria": crit})
    return out


if __name__ == "__main__":
    try:
        for g in evaluate():
            print(g["gate"], g["status"], " ".join(f'{c["id"]}={c["status"]}' for c in g["criteria"]))
    except GateError as e:
        print(f"gates invalid: {e}")
        sys.exit(1)
