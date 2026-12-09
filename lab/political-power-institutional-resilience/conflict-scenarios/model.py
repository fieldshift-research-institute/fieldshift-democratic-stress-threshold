"""Conflict feedback scenarios: time-varying external input and an institutional upper bound (FSRI-B39).

Extends, without changing, the existing reference model lab/conflict-feedback/model.py (FSRI-B31). It imports
clip-free pieces from there (spectrum, fixed point) so the linear analysis has one source. The scenario map is

  A(t+1) = clip_U[a A(t) + b B(t) + uA(t)],   B(t+1) = clip_U[c B(t) + d A(t) + uB(t)],   clip_U[x] = min(U, max(0, x))

with uA(t) = uA + shockA(t), uB(t) = uB + shockB(t) and an upper bound U in (0, 1] (an institutional constraint).
With no shocks and U = 1 it is exactly the FSRI-B31 map (checked by the tests). Stability of the unclipped linear
system is read only from the eigenvalues and spectral radius of M = [[a, b], [d, c]]; clipping and shocks are
counted separately and never reported as stability.

Synthetic demonstration model. Parameters are illustrative and do not represent empirical estimates of
real-world political actors. Standard library only, deterministic.

    python -I conflict-scenarios/model.py           # rewrite reference_results.json
    python -I conflict-scenarios/model.py --check   # exit 1 if the committed file differs
"""
import importlib.util
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
_spec = importlib.util.spec_from_file_location("fsri_conflict_feedback", ROOT / "lab" / "conflict-feedback" / "model.py")
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)

VERSION = (HERE / "VERSION").read_text(encoding="utf-8").strip()
DIGITS = 12
LABEL = base.LABEL
DATA_CATEGORY = "SYNTHETIC_DEMONSTRATION"
MAX_STEPS = 400
LIMITS = {"a": (-1.5, 1.5), "b": (-1.5, 1.5), "c": (-1.5, 1.5), "d": (-1.5, 1.5), "uA": (-1, 1), "uB": (-1, 1),
          "A0": (0, 1), "B0": (0, 1), "upper": (0.05, 1)}


def r(x):
    return None if x is None else round(x, DIGITS) + 0.0


def check(p):
    """Reject anything that could give NaN or Infinity. Returns a clean copy."""
    out = {}
    for k, (lo, hi) in LIMITS.items():
        x = p.get(k, 1.0 if k == "upper" else None)
        if not isinstance(x, (int, float)) or isinstance(x, bool) or not math.isfinite(x) or not lo <= x <= hi:
            raise ValueError(f"{k} must be a finite number in [{lo}, {hi}]")
        out[k] = float(x)
    steps = p.get("steps", 40)
    if not isinstance(steps, int) or isinstance(steps, bool) or not 1 <= steps <= MAX_STEPS:
        raise ValueError(f"steps must be an integer in [1, {MAX_STEPS}]")
    out["steps"] = steps
    shocks = []
    for s in p.get("shocks", []):
        t, who, size = s.get("t"), s.get("actor"), s.get("size")
        if (not isinstance(t, int) or isinstance(t, bool) or not 0 <= t < steps or who not in ("A", "B")
                or not isinstance(size, (int, float)) or isinstance(size, bool) or not math.isfinite(size)
                or not -1 <= size <= 1):
            raise ValueError("a shock is {t: step, actor: 'A' or 'B', size in [-1, 1]}")
        shocks.append({"t": t, "actor": who, "size": float(size)})
    out["shocks"] = shocks
    return out


def simulate(p):
    p = check(p)
    U = p["upper"]

    def clip_u(x):
        return U if x > U else (0.0 if x < 0 else x)
    sa = {s["t"]: 0.0 for s in p["shocks"]}
    sb = dict(sa)
    for s in p["shocks"]:
        (sa if s["actor"] == "A" else sb)[s["t"]] += s["size"]
    A, B = clip_u(p["A0"]), clip_u(p["B0"])
    path = [[A, B]]
    clipped = {"A_upper": 0, "A_lower": 0, "B_upper": 0, "B_lower": 0, "steps_with_clipping": 0}
    for t in range(p["steps"]):
        ra = p["a"] * A + p["b"] * B + p["uA"] + sa.get(t, 0.0)
        rb = p["c"] * B + p["d"] * A + p["uB"] + sb.get(t, 0.0)
        hit = False
        for key, raw in (("A", ra), ("B", rb)):
            if raw > U:
                clipped[key + "_upper"] += 1
                hit = True
            elif raw < 0:
                clipped[key + "_lower"] += 1
                hit = True
        clipped["steps_with_clipping"] += hit
        A, B = clip_u(ra), clip_u(rb)
        path.append([A, B])
    return path, clipped


def analyse(p):
    q = check(p)
    tr, det, disc, lam, rho = base.spectrum(q["a"], q["b"], q["c"], q["d"])
    fp = base.fixed_point(q["a"], q["b"], q["c"], q["d"], q["uA"], q["uB"])
    path, clipped = simulate(q)
    return {
        "linear": {"trace": r(tr), "determinant": r(det), "discriminant": r(disc),
                   "eigenvalues": [{"re": r(e["re"]), "im": r(e["im"])} for e in lam],
                   "spectral_radius": r(rho), "linear_stable": rho < 1,
                   "fixed_point_unclipped": None if fp is None else [r(x) for x in fp]},
        "clipping": clipped, "shocks": len(q["shocks"]), "upper": r(q["upper"]),
        "direction": {"A_to_B": "positive" if q["d"] > 0 else ("negative" if q["d"] < 0 else "none"),
                      "B_to_A": "positive" if q["b"] > 0 else ("negative" if q["b"] < 0 else "none")},
        "path_at": {str(k): [r(x) for x in path[k]] for k in (1, 5, 10, q["steps"]) if k < len(path)},
    }


def sensitivity(p, name, values):
    """Spectral radius and clipped steps as one coefficient varies; the other parameters stay fixed."""
    out = []
    for v in values:
        q = dict(p, **{name: v})
        a = analyse(q)
        out.append({"value": r(v), "spectral_radius": a["linear"]["spectral_radius"],
                    "steps_with_clipping": a["clipping"]["steps_with_clipping"]})
    return out


CASES = [
    {"name": "B31 case 1, no shocks, U = 1", "a": 0.5, "b": 0.2, "c": 0.5, "d": 0.2, "uA": 0.05, "uB": 0.05,
     "A0": 0.1, "B0": 0.1, "steps": 40},
    {"name": "asymmetric: B feeds A, A dampens B", "a": 0.6, "b": 0.3, "c": 0.5, "d": -0.2, "uA": 0.05, "uB": 0.2,
     "A0": 0.2, "B0": 0.4, "steps": 40},
    {"name": "external shock to A at t = 10", "a": 0.6, "b": 0.2, "c": 0.6, "d": 0.2, "uA": 0.05, "uB": 0.05,
     "A0": 0.1, "B0": 0.1, "steps": 40, "shocks": [{"t": 10, "actor": "A", "size": 0.4}]},
    {"name": "institutional upper bound U = 0.6, unstable linear part", "a": 0.9, "b": 0.3, "c": 0.8, "d": 0.3,
     "uA": 0.05, "uB": 0.05, "A0": 0.2, "B0": 0.2, "steps": 40, "upper": 0.6},
    {"name": "zero feedback", "a": 0.7, "b": 0.0, "c": 0.4, "d": 0.0, "uA": 0.1, "uB": 0.3, "A0": 0.5, "B0": 0.5,
     "steps": 40},
]


def reference():
    return {"schema": "fsri-lab-reference/1", "module_key": "lab.political_power_institutional_resilience",
            "simulator": "conflict_feedback_scenarios", "model_version": VERSION, "base_model": "lab/conflict-feedback",
            "base_model_version": base.VERSION, "label": LABEL, "data_category": DATA_CATEGORY,
            "rounding_digits": DIGITS,
            "cases": [{"name": c["name"], "params": {k: v for k, v in c.items() if k != "name"},
                       "result": analyse({k: v for k, v in c.items() if k != "name"})} for c in CASES],
            "sensitivity_b": sensitivity({k: v for k, v in CASES[0].items() if k != "name"}, "b",
                                         [-0.4, -0.2, 0.0, 0.2, 0.4, 0.6])}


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
