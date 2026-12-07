"""Mandate vs power: Banzhaf and Shapley-Shubik indices with coalition restrictions (FSRI-B31). Version in VERSION.

Model (lab/power-index/MODEL.md, Definition 1-3):

  players 0..n-1 with weights w_i >= 0, quota q > 0, and a set F of forbidden pairs {i, j}
  a coalition S is compatible if it contains no forbidden pair
  v(S) = 1 if some compatible T subset of S has w(T) >= q, else 0      (monotone by construction, Sats 1)

  Banzhaf:          swings_i = #{S : i in S, v(S) = 1, v(S minus i) = 0};   beta_i = swings_i / sum_j swings_j
  Shapley-Shubik:   phi_i = sum over S not containing i of |S|! (n-|S|-1)! / n! * (v(S + i) - v(S))

Exact rational arithmetic (fractions) is used, then values are rounded before they are stored.
Synthetic demonstration model. Parameters are illustrative and do not represent empirical estimates of
real-world political actors. Standard library only.

    python -I lab/power-index/model.py           # rewrite reference_results.json
    python -I lab/power-index/model.py --check   # exit 1 if the committed file differs
"""
import json
import sys
from fractions import Fraction
from math import factorial
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERSION = (HERE / "VERSION").read_text(encoding="utf-8").strip()
DIGITS = 12
LABEL = ("Synthetic demonstration model. Parameters are illustrative and do not represent empirical estimates "
         "of real-world political actors.")
MAX_PLAYERS = 10


def r(x):
    return round(float(x), DIGITS) + 0.0


def compatible(mask, forbidden):
    return all(not (mask >> i & 1 and mask >> j & 1) for i, j in forbidden)


def value_table(weights, quota, forbidden):
    """v(S) for every bitmask S. A set wins when a compatible subset of it reaches the quota (Definition 2)."""
    n = len(weights)
    if not 1 <= n <= MAX_PLAYERS:
        raise ValueError("between 1 and %d players" % MAX_PLAYERS)
    if quota <= 0 or any(w < 0 for w in weights):
        raise ValueError("quota must be positive and weights non-negative")
    full = 1 << n
    wsum = [0] * full
    for m in range(1, full):
        low = m & -m
        wsum[m] = wsum[m ^ low] + weights[low.bit_length() - 1]
    win = [1 if (wsum[m] >= quota and compatible(m, forbidden)) else 0 for m in range(full)]
    # monotone closure: v(S) = max over subsets; one pass in increasing order over single-element removals suffices
    for m in range(full):
        if not win[m]:
            k = m
            while k:
                low = k & -k
                if win[m ^ low]:
                    win[m] = 1
                    break
                k ^= low
    return win


def indices(weights, quota, forbidden=()):
    n = len(weights)
    forbidden = [tuple(sorted(p)) for p in forbidden]
    v = value_table(weights, quota, forbidden)
    swings = [0] * n
    shapley = [Fraction(0)] * n
    fact = [factorial(k) for k in range(n + 1)]
    for m in range(1 << n):
        size = bin(m).count("1")
        for i in range(n):
            if m >> i & 1:
                continue
            gain = v[m | 1 << i] - v[m]
            if gain:
                swings[i] += gain
                shapley[i] += Fraction(fact[size] * fact[n - size - 1], fact[n]) * gain
    total = sum(swings)
    banzhaf = [Fraction(s, total) if total else Fraction(0) for s in swings]
    wtot = sum(weights)
    return {
        "weights": list(weights), "quota": quota, "forbidden": [list(p) for p in forbidden],
        "grand_coalition_wins": bool(v[(1 << n) - 1]),
        "weight_share": [r(Fraction(w, wtot)) if wtot else 0.0 for w in weights],
        "swings": swings,
        "banzhaf": [r(b) for b in banzhaf],
        "shapley_shubik": [r(s) for s in shapley],
        "dummies": [i for i in range(n) if swings[i] == 0],
    }


CASES = [
    {"name": "three players, no restriction", "weights": [4, 3, 2], "quota": 5, "forbidden": []},
    {"name": "equal weights", "weights": [1, 1, 1, 1], "quota": 3, "forbidden": []},
    {"name": "dummy player", "weights": [5, 4, 1], "quota": 9, "forbidden": []},
    {"name": "six players, no restriction", "weights": [30, 25, 15, 12, 10, 8], "quota": 51, "forbidden": []},
    {"name": "six players, two forbidden pairs", "weights": [30, 25, 15, 12, 10, 8], "quota": 51,
     "forbidden": [[0, 1], [2, 5]]},
    {"name": "restriction blocks every majority", "weights": [40, 40, 20], "quota": 51, "forbidden": [[0, 1], [0, 2], [1, 2]]},
]


def reference():
    return {
        "schema": "fsri-lab-reference/1", "module_id": "FSRI-LAB-CAPACITYSHIFT", "tool_id": "FSRI-TOOL-POWER-INDEX",
        "model_version": VERSION, "label": LABEL, "source": "lab/power-index/MODEL.md (FSRI-B31)",
        "rounding_digits": DIGITS,
        "cases": [dict(name=c["name"], **indices(c["weights"], c["quota"], c["forbidden"])) for c in CASES],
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
