"""Conflict feedback: a two-actor linear map with clipping (FSRI-B31). Version in VERSION.

Model (lab/conflict-feedback/MODEL.md, Definition 1-2):

  A(t+1) = clip[a A(t) + b B(t) + uA],   B(t+1) = clip[c B(t) + d A(t) + uB],   clip[x] = min(1, max(0, x))

  M = [[a, b], [d, c]] is the linear part. The eigenvalues of M and its spectral radius rho(M) describe the
  unclipped linear system only. Clipping is counted separately for each actor and each step.

A and B are separate series with their own coefficients: nothing forces symmetry, and the model says
nothing about coordination, intent or equal responsibility. Synthetic demonstration model. Parameters are
illustrative and do not represent empirical estimates of real-world political actors. Standard library only.

    python -I lab/conflict-feedback/model.py           # rewrite reference_results.json
    python -I lab/conflict-feedback/model.py --check   # exit 1 if the committed file differs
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


def r(x):
    return None if x is None else round(x, DIGITS) + 0.0


def clip(x):
    return 1.0 if x > 1 else (0.0 if x < 0 else x)


def spectrum(a, b, c, d):
    """Eigenvalues of [[a, b], [d, c]]: trace T, determinant D, lambda = (T +- sqrt(T^2 - 4D)) / 2 (Sats 1)."""
    tr, det = a + c, a * c - b * d
    disc = tr * tr - 4 * det
    if disc >= 0:
        s = math.sqrt(disc)
        lam = [{"re": (tr + s) / 2, "im": 0.0}, {"re": (tr - s) / 2, "im": 0.0}]
    else:
        s = math.sqrt(-disc)
        lam = [{"re": tr / 2, "im": s / 2}, {"re": tr / 2, "im": -s / 2}]
    rho = max(math.hypot(e["re"], e["im"]) for e in lam)
    return tr, det, disc, lam, rho


def fixed_point(a, b, c, d, ua, ub):
    """Fixed point of the unclipped system, x* = (I - M)^-1 u, or None when I - M is singular."""
    det = (1 - a) * (1 - c) - b * d
    if abs(det) < 1e-12:
        return None
    return [((1 - c) * ua + b * ub) / det, (d * ua + (1 - a) * ub) / det]


def simulate(a, b, c, d, ua, ub, a0, b0, steps=40):
    A, B = clip(a0), clip(b0)
    path = [[A, B]]
    clipped = {"A_upper": 0, "A_lower": 0, "B_upper": 0, "B_lower": 0, "steps_with_clipping": 0}
    for _ in range(steps):
        ra, rb = a * A + b * B + ua, c * B + d * A + ub
        hit = False
        for key, raw in (("A", ra), ("B", rb)):
            if raw > 1:
                clipped[key + "_upper"] += 1
                hit = True
            elif raw < 0:
                clipped[key + "_lower"] += 1
                hit = True
        clipped["steps_with_clipping"] += hit
        A, B = clip(ra), clip(rb)
        path.append([A, B])
    return path, clipped


def analyse(a, b, c, d, ua, ub, a0, b0, steps=40):
    tr, det, disc, lam, rho = spectrum(a, b, c, d)
    fp = fixed_point(a, b, c, d, ua, ub)
    path, clipped = simulate(a, b, c, d, ua, ub, a0, b0, steps)
    inside = fp is not None and all(0 <= x <= 1 for x in fp)
    return {
        "params": {"a": a, "b": b, "c": c, "d": d, "uA": ua, "uB": ub, "A0": a0, "B0": b0, "steps": steps},
        "trace": r(tr), "determinant": r(det), "discriminant": r(disc),
        "eigenvalues": [{"re": r(e["re"]), "im": r(e["im"])} for e in lam],
        "spectral_radius": r(rho),
        "linear_stable": rho < 1,
        "cross_feedback_positive": b > 0 and d > 0,
        "fixed_point_unclipped": None if fp is None else [r(x) for x in fp],
        "fixed_point_inside_box": inside,
        "row_sum_norm": r(max(abs(a) + abs(b), abs(d) + abs(c))),
        "clipping": clipped,
        "path_at": {str(k): [r(x) for x in path[k]] for k in (1, 5, 10, steps) if k < len(path)},
    }


CASES = [
    (0.5, 0.2, 0.5, 0.2, 0.05, 0.05, 0.1, 0.1),
    (0.6, 0.0, 0.6, 0.0, 0.1, 0.1, 0.9, 0.0),
    (0.9, 0.3, 0.8, 0.3, 0.05, 0.05, 0.2, 0.2),
    (0.7, 0.4, 0.5, 0.1, 0.0, 0.1, 0.5, 0.5),
    (0.2, -0.5, 0.2, 0.5, 0.2, 0.2, 0.5, 0.5),
    (1.1, 0.2, 0.9, 0.1, -0.1, 0.0, 0.3, 0.6),
]


def reference():
    return {
        "schema": "fsri-lab-reference/1", "module_id": "FSRI-LAB-CAPACITYSHIFT", "tool_id": "FSRI-TOOL-CONFLICT-FEEDBACK",
        "model_version": VERSION, "label": LABEL, "source": "lab/conflict-feedback/MODEL.md (FSRI-B31)",
        "rounding_digits": DIGITS,
        "cases": [analyse(*c) for c in CASES],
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
