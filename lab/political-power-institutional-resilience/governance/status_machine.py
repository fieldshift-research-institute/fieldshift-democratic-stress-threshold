"""Research status of the PPIR entrance: four separate axes and the transitions allowed between them (FSRI-B39).

No new taxonomy (FSRI-B31 (4)). The axes reuse what FSRI already has:
  software     NOT_STARTED, IN_DEVELOPMENT, IMPLEMENTED, VERIFIED_IN_PREVIEW          (engineering only)
  scientific   the FSRI-B21 maturity levels, plus SUSPENDED and ARCHIVED                (owner decision only)
  evidence     derived from the shared CapacityShift case register (FSRI-B32); never set by hand
  publication  the publication states of the website policy (tools/fsri_engine/policy.py)  (owner decision for raises)

Rules (MODEL.md section "Status"):
  R1 every transition needs evidence: one or more repository paths that exist;
  R2 a scientific or publication transition needs an owner approval: approved_by "Thomas Hedlund Leijon" and a
     decision reference FSRI-B<n>; an AI or automated actor can never approve one;
  R3 scientific levels move one step at a time; nothing jumps to RESEARCH_VALIDATED or above;
  R4 a software transition never changes another axis: finished code does not raise scientific status;
  R5 history is append-only: transitions are replayed from the initial state, and seq must be 1, 2, ...

    python -I governance/status_machine.py   # validate status.json, print the current state
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OWNER = "Thomas Hedlund Leijon"
DECISION = re.compile(r"^FSRI-B\d+$")

SOFTWARE = ("NOT_STARTED", "IN_DEVELOPMENT", "IMPLEMENTED", "VERIFIED_IN_PREVIEW")
SOFTWARE_NEXT = {"NOT_STARTED": {"IN_DEVELOPMENT"}, "IN_DEVELOPMENT": {"IMPLEMENTED"},
                 "IMPLEMENTED": {"IN_DEVELOPMENT", "VERIFIED_IN_PREVIEW"}, "VERIFIED_IN_PREVIEW": {"IN_DEVELOPMENT"}}
LEVELS = ("UNASSESSED", "CONCEPT", "EXPERIMENTAL", "PROTOTYPE", "RESEARCH_VALIDATED", "REPRODUCIBLE", "PEER_REVIEWED")
SCIENTIFIC = LEVELS + ("SUSPENDED", "ARCHIVED")
PUBLICATION = ("PRIVATE", "INTERNAL_RESEARCH", "DRAFT", "WORKING_PAPER", "OWNER_REVIEW", "APPROVED_FOR_PUBLICATION",
               "PUBLISHED", "SUPERSEDED", "WITHDRAWN", "BLOCKED")
PUBLICATION_NEXT = {"PRIVATE": {"INTERNAL_RESEARCH", "DRAFT"}, "INTERNAL_RESEARCH": {"DRAFT", "WORKING_PAPER"},
                    "DRAFT": {"WORKING_PAPER", "OWNER_REVIEW"}, "WORKING_PAPER": {"OWNER_REVIEW"},
                    "OWNER_REVIEW": {"APPROVED_FOR_PUBLICATION", "DRAFT", "BLOCKED", "WITHDRAWN"},
                    "APPROVED_FOR_PUBLICATION": {"PUBLISHED", "WITHDRAWN"}, "PUBLISHED": {"SUPERSEDED", "WITHDRAWN"},
                    "SUPERSEDED": set(), "WITHDRAWN": set(), "BLOCKED": {"OWNER_REVIEW"}}
AXES = ("software", "scientific", "publication")
OWNER_AXES = {"scientific", "publication"}


class StatusError(ValueError):
    pass


def scientific_allowed(a, b):
    if b in ("SUSPENDED", "ARCHIVED"):
        return a != "ARCHIVED"
    if a == "SUSPENDED":
        return b in LEVELS
    if a == "ARCHIVED" or a not in LEVELS or b not in LEVELS:
        return False
    return abs(LEVELS.index(b) - LEVELS.index(a)) == 1  # R3: one step at a time, up or down


def allowed(axis, a, b):
    if axis == "software":
        return b in SOFTWARE_NEXT.get(a, set())
    if axis == "scientific":
        return scientific_allowed(a, b)
    if axis == "publication":
        return b in PUBLICATION_NEXT.get(a, set())
    return False


def check_transition(state, tr, root=ROOT):
    axis, a, b = tr.get("axis"), tr.get("from"), tr.get("to")
    if axis not in AXES:
        raise StatusError(f"unknown or derived axis {axis!r} (evidence status comes from the case register)")
    if state[axis] != a:
        raise StatusError(f"{axis}: transition starts at {a!r} but the current state is {state[axis]!r}")
    if not allowed(axis, a, b):
        raise StatusError(f"{axis}: {a} -> {b} is not allowed")
    ev = tr.get("evidence")
    if not ev or not isinstance(ev, list) or not all(isinstance(p, str) and p for p in ev):
        raise StatusError(f"{axis}: {a} -> {b} needs evidence (R1)")
    for p in ev:
        if ".." in Path(p).parts or Path(p).is_absolute() or not (root / p).exists():
            raise StatusError(f"{axis}: evidence path {p!r} does not exist in the repository (R1)")
    if axis in OWNER_AXES:
        appr = tr.get("approval") or {}
        who, ref = appr.get("approved_by", ""), appr.get("reference", "")
        if who != OWNER or not DECISION.match(ref):
            raise StatusError(f"{axis}: {a} -> {b} needs an owner approval with a decision reference (R2)")
        if str(appr.get("recorded_by", "")).lower().startswith(("ai", "claude", "auto", "bot")):
            raise StatusError("an approval recorded by an AI or automated actor is not an owner approval (R2)")
    new = dict(state)
    new[axis] = b
    return new


def replay(doc, root=ROOT):
    state = dict(doc["initial"])
    if set(state) != set(AXES):
        raise StatusError(f"initial state must name exactly {AXES}")
    if state["software"] not in SOFTWARE or state["scientific"] not in SCIENTIFIC or state["publication"] not in PUBLICATION:
        raise StatusError("unknown initial state")
    for n, tr in enumerate(doc.get("history", []), 1):
        if tr.get("seq") != n:
            raise StatusError(f"history entry {n}: seq must be {n} (append-only)")
        before = dict(state)
        state = check_transition(state, tr, root)
        changed = {k for k in AXES if before[k] != state[k]}
        if changed != {tr["axis"]}:
            raise StatusError("a transition changes exactly one axis (R4)")
    return state


def evidence_summary():
    """Derived evidence axis: the weakest description that is true of every claim in the shared register."""
    sys.path.insert(0, str(ROOT / "lab" / "capacityshift-cases"))
    try:
        import register as reg
        claims = reg.validate(reg.load())["claims"]
    finally:
        sys.path.pop(0)
        sys.modules.pop("register", None)
    states = set(claims.values())
    if not states or states <= {"UNKNOWN", "REPORTED", "NOT_APPLICABLE"}:
        return "NO_VERIFIED_EVIDENCE"
    if states & {"CONTRADICTED", "DISPUTED"}:
        return "SOME_CONTESTED"
    return "SOME_VERIFIED"


def current(doc=None):
    doc = doc or json.loads((HERE / "status.json").read_text(encoding="utf-8"))
    state = replay(doc)
    state["evidence"] = evidence_summary()
    return state


if __name__ == "__main__":
    try:
        print(json.dumps(current(), sort_keys=True))
    except StatusError as e:
        print(f"status invalid: {e}")
        sys.exit(1)
