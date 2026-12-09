"""Democratic Recovery: ten institutional dimensions, each with three separate series (FSRI-B39, preview only).

Synthetic demonstration model. Parameters are illustrative and do not represent empirical estimates of
real-world political actors. Experimental: the model is not approved by the owner (FSRI-B39 (2)).
Specification: MODEL.md in this folder (Definition 1-4, Sats 1-3). Standard library only, deterministic.

For each dimension k and step t the model keeps three series that are never merged:
  F_k(t)  formal rules (de jure), set by the scenario schedule
  P_k(t)  institutional practice (de facto)
  Q_k(t)  public perception of the dimension
  P_k(t+1) = clip[P_k(t) + r_P * g(t) * (F_k(t) - P_k(t)) + sP_k(t)]
  Q_k(t+1) = clip[Q_k(t) + r_Q * (P_ref(t) - Q_k(t)) + v(t) + sQ(t)]
where g(t) is implementation capacity, v(t) a leader-change signal, sP and sQ scheduled shocks, and P_ref = P_k for
institutional dimensions. "Public trust" is a perception-only dimension: F and P are NOT_APPLICABLE (None), and its
P_ref is the practice of "accountability" (assumption A4). There is no composite index (Definition 4).

    python -I recovery/model.py           # rewrite reference_results.json
    python -I recovery/model.py --check   # exit 1 if the committed file differs
"""
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERSION = (HERE / "VERSION").read_text(encoding="utf-8").strip()
DIGITS = 12
LABEL = ("Synthetic demonstration model. Parameters are illustrative and do not represent empirical estimates "
         "of real-world political actors.")
DATA_CATEGORY = "SYNTHETIC_DEMONSTRATION"
MAX_STEPS = 240

# key, kind, formal start, formal target, practice start, perception start (all synthetic, illustrative)
DIMENSIONS = (
    ("judicial_independence", "institutional", 0.40, 0.85, 0.35, 0.45),
    ("electoral_integrity", "institutional", 0.60, 0.90, 0.55, 0.50),
    ("legislative_oversight", "institutional", 0.45, 0.80, 0.40, 0.40),
    ("executive_constraints", "institutional", 0.35, 0.80, 0.30, 0.35),
    ("accountability", "institutional", 0.40, 0.80, 0.35, 0.40),
    ("media_independence", "institutional", 0.50, 0.85, 0.45, 0.45),
    ("civil_society_capacity", "institutional", 0.55, 0.80, 0.50, 0.55),
    ("institutional_autonomy", "institutional", 0.40, 0.85, 0.35, 0.40),
    ("public_trust", "perception", None, None, None, 0.35),
    ("correction_capacity", "institutional", 0.35, 0.80, 0.30, 0.35),
)
KEYS = tuple(d[0] for d in DIMENSIONS)
TRUST_REFERENCE = "accountability"


def r(x):
    return None if x is None else round(x, DIGITS) + 0.0


def clip(x):
    return 1.0 if x > 1 else (0.0 if x < 0 else x)


def _ramp(t, t0, t1, a, b):
    if t <= t0:
        return a
    if t >= t1:
        return b
    return a + (b - a) * (t - t0) / (t1 - t0)


def progress(scenario, t):
    """Share of the way from formal start to formal target at step t (Definition 2)."""
    if scenario == "leader_change_only":
        return 0.0
    if scenario == "gradual_recovery":
        return _ramp(t, 6, 30, 0.0, 1.0)
    if scenario == "formal_reform_without_practice":
        return 0.0 if t < 6 else 1.0
    if scenario == "recovery_then_backsliding":
        return _ramp(t, 6, 18, 0.0, 0.9) if t < 24 else -0.2
    if scenario == "recovery_despite_instability":
        return _ramp(t, 6, 30, 0.0, 1.0)
    raise ValueError(f"unknown scenario {scenario!r}")


SCENARIOS = {  # default parameters of the five scenarios (synthetic)
    "leader_change_only": {"r_P": 0.15, "r_Q": 0.10, "implementation": 0.0, "leader_signal": 0.15},
    "gradual_recovery": {"r_P": 0.15, "r_Q": 0.10, "implementation": 0.6, "leader_signal": 0.05},
    "formal_reform_without_practice": {"r_P": 0.15, "r_Q": 0.10, "implementation": 0.0, "leader_signal": 0.08},
    "recovery_then_backsliding": {"r_P": 0.15, "r_Q": 0.10, "implementation": 0.6, "leader_signal": 0.05},
    "recovery_despite_instability": {"r_P": 0.15, "r_Q": 0.10, "implementation": 0.5, "leader_signal": 0.0},
}
LEADER_CHANGE_STEP = 6
# Scheduled shocks (step -> size). Only the instability scenario has them; they are deterministic.
SHOCKS_P = {"recovery_despite_instability": {12: -0.05, 20: -0.05}}
SHOCKS_Q = {"recovery_despite_instability": {10: -0.10, 16: -0.10, 22: -0.10}}


def check_params(p, steps):
    for k in ("r_P", "r_Q", "implementation"):
        x = p.get(k)
        if not isinstance(x, (int, float)) or isinstance(x, bool) or not math.isfinite(x) or not 0 <= x <= 1:
            raise ValueError(f"{k} must be a finite number in [0, 1]")
    x = p.get("leader_signal")
    if not isinstance(x, (int, float)) or isinstance(x, bool) or not math.isfinite(x) or not -0.5 <= x <= 0.5:
        raise ValueError("leader_signal must be a finite number in [-0.5, 0.5]")
    if not isinstance(steps, int) or isinstance(steps, bool) or not 1 <= steps <= MAX_STEPS:
        raise ValueError(f"steps must be an integer in [1, {MAX_STEPS}]")


def simulate(scenario, params=None, steps=36):
    """Run one scenario. Returns {key: {"F": [...], "P": [...], "Q": [...]}} with None for NOT_APPLICABLE."""
    p = dict(SCENARIOS[scenario]) if scenario in SCENARIOS else None
    if p is None:
        raise ValueError(f"unknown scenario {scenario!r}")
    p.update(params or {})
    check_params(p, steps)
    sp, sq = SHOCKS_P.get(scenario, {}), SHOCKS_Q.get(scenario, {})
    state = {}
    for key, kind, f0, f1, p0, q0 in DIMENSIONS:
        state[key] = {"F": [None if f0 is None else f0], "P": [p0], "Q": [q0]}
    for t in range(steps):
        g = progress(scenario, t)
        v = p["leader_signal"] if t == LEADER_CHANGE_STEP else 0.0
        practice_now = {k: state[k]["P"][-1] for k in KEYS}
        for key, kind, f0, f1, _p0, _q0 in DIMENSIONS:
            s = state[key]
            if kind == "institutional":
                F = clip(f0 + (f1 - f0) * g)
                P = s["P"][-1]
                s["P"].append(clip(P + p["r_P"] * p["implementation"] * (F - P) + sp.get(t, 0.0)))
                s["F"].append(clip(f0 + (f1 - f0) * progress(scenario, t + 1)))
                ref = P
            else:
                s["F"].append(None)
                s["P"].append(None)
                ref = practice_now[TRUST_REFERENCE]
            Q = s["Q"][-1]
            s["Q"].append(clip(Q + p["r_Q"] * (ref - Q) + v + sq.get(t, 0.0)))
    return state


def gaps(state, t):
    """Per dimension at step t: formal minus practice, and perception minus practice. None when undefined."""
    out = {}
    for key in KEYS:
        s = state[key]
        F, P, Q = s["F"][t], s["P"][t], s["Q"][t]
        out[key] = {"formal_minus_practice": None if F is None or P is None else F - P,
                    "perception_minus_practice": None if P is None else Q - P}
    return out


SAMPLE_STEPS = (0, 6, 7, 12, 18, 24, 30, 36)


def reference():
    cases = []
    for name in SCENARIOS:
        st = simulate(name)
        cases.append({
            "scenario": name, "params": SCENARIOS[name], "steps": 36,
            "at": {str(t): {k: [r(st[k]["F"][t]), r(st[k]["P"][t]), r(st[k]["Q"][t])] for k in KEYS} for t in SAMPLE_STEPS},
            "gaps_at_end": {k: {g: r(v) for g, v in d.items()} for k, d in gaps(st, 36).items()},
        })
    return {"schema": "fsri-lab-reference/1", "module_key": "lab.political_power_institutional_resilience",
            "simulator": "democratic_recovery", "model_version": VERSION, "label": LABEL,
            "data_category": DATA_CATEGORY, "presentation": "EXPERIMENTAL", "rounding_digits": DIGITS,
            "dimensions": [{"key": d[0], "kind": d[1]} for d in DIMENSIONS], "composite_index": None,
            "cases": cases}


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


if __name__ == "__main__":
    target = HERE / "reference_results.json"
    text = dump(reference())
    if "--check" in sys.argv:
        ok = target.exists() and target.read_text(encoding="utf-8") == text
        print("reference_results.json is current" if ok else "reference_results.json differs from model.py")
        sys.exit(0 if ok else 1)
    target.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {target.name} (model {VERSION})")
