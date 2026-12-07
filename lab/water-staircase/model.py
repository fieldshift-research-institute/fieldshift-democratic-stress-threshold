"""Water Staircase Lab, reference implementation (FSRI-B24, A3). Version in VERSION.

Implements only the two normal forms published in the FieldShift Principle manuscript
(fieldshift-principle-manuscript.html, sections 4-5, and the symbolic certificate table of V&V v0.2):

  saddle-node   dq/dt = mu - q^2              equilibria +-sqrt(mu), f'(q) = -2q
  cusp          dq/dt = -(q^3 + a q + b)      U(q;a,b) = q^4/4 + a q^2/2 + b q, discriminant -4a^3 - 27b^2

Everything here is a synthetic demonstration of the mathematics. Nothing is fitted to data, and no output says
anything about a real country. Standard library only, so there are no dependencies to lock.

    python -I lab/water-staircase/model.py           # rewrite reference_results.json
    python -I lab/water-staircase/model.py --check   # exit 1 if the committed file differs
"""
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERSION = (HERE / "VERSION").read_text(encoding="utf-8").strip()
DIGITS = 12  # values are rounded before they are stored, so the file is identical on every platform


def r(x):
    return None if x is None else round(x, DIGITS) + 0.0


def saddle_node(mu):
    """Equilibria and their stability for dq/dt = mu - q^2 (manuscript section 5, Sats 3)."""
    if mu > 0:
        s = math.sqrt(mu)
        return {"mu": r(mu), "equilibria": [
            {"q": r(s), "derivative": r(-2 * s), "stable": True},
            {"q": r(-s), "derivative": r(2 * s), "stable": False}],
            "recovery_time": r(1 / (2 * s))}
    if mu == 0:
        return {"mu": 0.0, "equilibria": [{"q": 0.0, "derivative": 0.0, "stable": None}], "recovery_time": None}
    return {"mu": r(mu), "equilibria": [], "recovery_time": None}


def saddle_path(mu, q0, dt=0.01, steps=2000, bound=10.0):
    """Explicit Euler path of dq/dt = mu - q^2. Stops when |q| passes `bound` (the state has left the basin)."""
    q, out = q0, [q0]
    for _ in range(steps):
        q = q + dt * (mu - q * q)
        out.append(q)
        if abs(q) > bound:
            break
    return out


def cusp_roots(a, b):
    """Real roots of q^3 + a q + b = 0, ascending. Trigonometric form when three real roots exist, Cardano otherwise."""
    disc = -4 * a ** 3 - 27 * b ** 2
    if a == 0 and b == 0:
        return [0.0]
    if disc > 0:
        m = 2 * math.sqrt(-a / 3)
        arg = max(-1.0, min(1.0, 3 * b / (a * m)))
        th = math.acos(arg) / 3
        return sorted(m * math.cos(th - 2 * math.pi * k / 3) for k in range(3))
    if disc == 0:
        # a double root and a simple root: q = 3b/a (simple) and -3b/(2a) (double)
        return sorted({3 * b / a, -3 * b / (2 * a)})
    s = math.sqrt(-disc / 108)
    return [math.copysign(abs(-b / 2 + s) ** (1 / 3), -b / 2 + s) + math.copysign(abs(-b / 2 - s) ** (1 / 3), -b / 2 - s)]


def cusp(a, b):
    """Equilibria of dq/dt = -(q^3 + a q + b): f'(q) = -(3q^2 + a); negative means stable (manuscript section 4)."""
    disc = -4 * a ** 3 - 27 * b ** 2
    eq = []
    for q in cusp_roots(a, b):
        d = -(3 * q * q + a)
        eq.append({"q": r(q), "derivative": r(d), "stable": True if d < 0 else (False if d > 0 else None),
                   "potential": r(q ** 4 / 4 + a * q * q / 2 + b * q)})
    return {"a": r(a), "b": r(b), "discriminant": r(disc), "equilibria": eq}


def fold_points(a):
    """Values of b where the discriminant is zero for a < 0, so two equilibria meet: b = +-2(-a/3)^(3/2)."""
    if a >= 0:
        return None
    v = 2 * (-a / 3) ** 1.5
    return [r(-v), r(v)]


SADDLE_CASES = [1.0, 0.25, 0.04, 0.0, -0.1]
PATH_CASES = [(0.25, 0.0), (0.04, 0.5), (-0.1, 0.5)]
CUSP_CASES = [(-3.0, 0.0), (-3.0, 1.0), (-3.0, 2.0), (-3.0, 3.0), (-1.0, 0.0), (1.0, 0.5), (0.0, 0.0), (0.0, -1.0)]
FOLD_CASES = [-3.0, -1.0, 0.5]


def reference():
    paths = []
    for mu, q0 in PATH_CASES:
        p = saddle_path(mu, q0)
        paths.append({"mu": mu, "q0": q0, "dt": 0.01, "steps_taken": len(p) - 1, "q_end": r(p[-1]),
                      "q_at": {str(k): r(p[k]) for k in (1, 10, 100) if k < len(p)}})
    return {
        "schema": "fsri-lab-reference/1", "module_id": "FSRI-LAB-WATER-STAIRCASE", "model_version": VERSION,
        "label": "Synthetic demonstration",
        "source": "fieldshift-principle-manuscript.html, sections 4-5; V&V v0.2 symbolic certificate",
        "rounding_digits": DIGITS,
        "saddle_node": [saddle_node(mu) for mu in SADDLE_CASES],
        "saddle_paths": paths,
        "cusp": [cusp(a, b) for a, b in CUSP_CASES],
        "fold_points": [{"a": a, "b": fold_points(a)} for a in FOLD_CASES],
    }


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
