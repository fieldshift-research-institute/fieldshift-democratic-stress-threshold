"""FSRI-DEM-004 two-stage demonstration model (synthetic data only).

This file illustrates the preregistered two-stage logic in PREREGISTRATION.md on a synthetic world. It never reads
real country data. The browser tool (website/assets/lab-two-stage.js) is a line-by-line port: the generator and every
derived number use only +, -, *, / and comparisons, so Python and JavaScript give identical bits.

Synthetic world, one per seed:
  f_i      latent stress level, approximately standard normal (Irwin-Hall: sum of 12 uniforms minus 6)
  g_i      latent direction (is the country already sliding?), independent of f_i; the screen does not see it
  Y_i      breakdown = 1 for the round(rate * N) countries with the highest f_i + mix * g_i + 0.5 * e_i
  s1_i     stage-1 screen score = f_i + noise1 * e1_i; the round(flag_share * N) highest are flagged
  V1..V4   stage-2 variables = signal * g_i + e_ji (four independent noise draws)
  S2_i     mean of the four variables after standardisation within the flagged set (Definition 5)
Thresholds tau_hi and tau_lo are set on a calibration world (seed) and applied unchanged to a test world (seed + 1),
as Definition 7 prescribes for the real study.

Usage:
  python -I model.py --write   write reference_results.json
  python -I model.py --check   recompute and compare with reference_results.json (exit 1 on any difference)
"""
import argparse
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERSION = (HERE / "VERSION").read_text(encoding="utf-8").strip()
LABEL = "SYNTHETIC DEMONSTRATION: not real countries, not a result of FSRI-DEM-004"

DEFAULTS = {"n": 300, "rate": 0.05, "flag_share": 0.5, "noise1": 0.6, "mix": 1.0, "signal": 0.8, "seed": 2026}
LIMITS = {"n": (50, 2000), "rate": (0.01, 0.3), "flag_share": (0.05, 1.0), "noise1": (0.0, 3.0),
          "mix": (0.0, 3.0), "signal": (0.0, 3.0), "seed": (0, 999999)}


class Rng:
    """mulberry32, 32-bit integer arithmetic; identical in JavaScript."""

    def __init__(self, seed):
        self.s = seed & 0xFFFFFFFF

    def u(self):
        self.s = (self.s + 0x6D2B79F5) & 0xFFFFFFFF
        t = self.s
        t = ((t ^ (t >> 15)) * (t | 1)) & 0xFFFFFFFF
        t ^= (t + (((t ^ (t >> 7)) * (t | 61)) & 0xFFFFFFFF)) & 0xFFFFFFFF
        t &= 0xFFFFFFFF
        return ((t ^ (t >> 14)) & 0xFFFFFFFF) / 4294967296.0

    def z(self):
        s = 0.0
        for _ in range(12):
            s += self.u()
        return s - 6.0


def validate(p):
    out = dict(DEFAULTS)
    for k, v in p.items():
        if k not in DEFAULTS:
            raise ValueError(f"unknown parameter {k}")
        if not isinstance(v, (int, float)) or isinstance(v, bool) or v != v or v in (float("inf"), float("-inf")):
            raise ValueError(f"{k} must be a finite number")
        lo, hi = LIMITS[k]
        if not lo <= v <= hi:
            raise ValueError(f"{k} must be between {lo} and {hi}")
        out[k] = v
    for k in ("n", "seed"):
        if out[k] != int(out[k]):
            raise ValueError(f"{k} must be an integer")
        out[k] = int(out[k])
    return out


def top(values, k):
    """Indices of the k largest values; ties go to the lower index, so the order is deterministic."""
    order = sorted(range(len(values)), key=lambda i: (-values[i], i))
    return set(order[:k])


def world(p, seed):
    n = p["n"]
    r = Rng(seed)
    f, g, ey, e1, v = [], [], [], [], [[], [], [], []]
    for _ in range(n):
        f.append(r.z())
        g.append(r.z())
        ey.append(r.z())
        e1.append(r.z())
        for j in range(4):
            v[j].append(r.z())
    k_events = max(1, int(p["rate"] * n + 0.5))
    k_flag = max(1, int(p["flag_share"] * n + 0.5))
    y_set = top([f[i] + p["mix"] * g[i] + 0.5 * ey[i] for i in range(n)], k_events)
    s1 = [f[i] + p["noise1"] * e1[i] for i in range(n)]
    flag = top(s1, k_flag)
    vars_ = [[p["signal"] * g[i] + v[j][i] for i in range(n)] for j in range(4)]
    idx = sorted(flag)
    s2 = {}
    zs = []
    for j in range(4):
        xs = [vars_[j][i] for i in idx]
        m = sum(xs) / len(xs)
        var = sum((x - m) * (x - m) for x in xs) / len(xs)
        sd = math.sqrt(var) if var > 0 else 1.0
        zs.append({i: (vars_[j][i] - m) / sd for i in idx})
    for i in idx:
        s2[i] = (zs[0][i] + zs[1][i] + zs[2][i] + zs[3][i]) / 4.0
    return {"y": [1 if i in y_set else 0 for i in range(n)], "s1": s1, "flag": [1 if i in flag else 0 for i in range(n)],
            "s2": s2}


def threshold_for(scores_pos, share):
    """Highest threshold t with at least `share` of the positive scores >= t (as c_L in calibrate_v2.py)."""
    pos = sorted(scores_pos)
    if not pos:
        return None
    k = int((1.0 - share) * len(pos) + 1e-12)
    return pos[k]


def avg_precision(scores, ys):
    """AUC-PR as average precision: mean over events of the precision at the event's rank (ties broken by order)."""
    order = sorted(range(len(scores)), key=lambda i: (-scores[i], i))
    hits, total, s = 0, sum(ys), 0.0
    if total == 0:
        return None
    for rank, i in enumerate(order, start=1):
        if ys[i]:
            hits += 1
            s += hits / rank
    return s / total


def tiers(w, tau_hi, tau_lo):
    out = {}
    for i, s in w["s2"].items():
        out[i] = "risk" if s >= tau_hi else ("decline" if s >= tau_lo else "stressed")
    return out


def evaluate(w, tau_hi, tau_lo):
    n = len(w["y"])
    events = sum(w["y"])
    flagged = [i for i in range(n) if w["flag"][i]]
    caught = sum(w["y"][i] for i in flagged)
    t = tiers(w, tau_hi, tau_lo)
    levels = {}
    for k in ("risk", "decline", "stressed"):
        members = [i for i in flagged if t[i] == k]
        ev = sum(w["y"][i] for i in members)
        levels[k] = {"n": len(members), "events": ev, "ppv": (ev / len(members)) if members else None}
    ys = [w["y"][i] for i in flagged]
    base = caught / len(flagged)
    stable_flagged = len(flagged) - caught
    spec = {}
    for name, cut in (("at_0_80", tau_hi), ("at_0_95", tau_lo)):
        fp = sum(1 for i in flagged if not w["y"][i] and w["s2"][i] >= cut)
        tp = sum(1 for i in flagged if w["y"][i] and w["s2"][i] >= cut)
        spec[name] = {"sensitivity_within_flagged": (tp / caught) if caught else None,
                      "specificity_within_flagged": ((stable_flagged - fp) / stable_flagged) if stable_flagged else None}
    return {
        "n": n, "events": events, "flagged": len(flagged), "events_flagged": caught,
        "screen_sensitivity": caught / events if events else None,
        "screen_specificity": (n - events - (len(flagged) - caught)) / (n - events),
        "base_rate_flagged": base, "levels": levels,
        "avg_precision_s2": avg_precision([w["s2"][i] for i in flagged], ys),
        "avg_precision_s1": avg_precision([w["s1"][i] for i in flagged], ys),
        "fixed_sensitivity": spec,
    }


def run(params):
    p = validate(params)
    cal = world(p, p["seed"])
    test = world(p, p["seed"] + 1)
    pos = [s for i, s in cal["s2"].items() if cal["y"][i]]
    tau_hi, tau_lo = threshold_for(pos, 0.80), threshold_for(pos, 0.95)
    if tau_hi is None:
        return {"params": p, "label": LABEL, "status": "NO_CALIBRATION_EVENTS"}
    return {"params": p, "label": LABEL, "status": "OK", "tau_hi": tau_hi, "tau_lo": tau_lo,
            "calibration": evaluate(cal, tau_hi, tau_lo), "test": evaluate(test, tau_hi, tau_lo)}


def sats_checks(res):
    """Sats 1 and 2 of PREREGISTRATION.md on a result: stage 2 keeps the screen; the levels share the base rate."""
    out = {}
    for part in ("calibration", "test"):
        e = res[part]
        lv = e["levels"]
        n_sum = sum(v["n"] for v in lv.values())
        ev_sum = sum(v["events"] for v in lv.values())
        out[part] = {"sats1_partition": n_sum == e["flagged"] and ev_sum == e["events_flagged"],
                     "sats2_weighted_ppv_equals_base_rate": abs(ev_sum / n_sum - e["base_rate_flagged"]) < 1e-12}
    return out


def rounded(x):
    if isinstance(x, float):
        return round(x, 12)
    if isinstance(x, dict):
        return {k: rounded(v) for k, v in x.items()}
    if isinstance(x, list):
        return [rounded(v) for v in x]
    return x


SCENARIOS = {
    "default": {},
    "no_signal": {"signal": 0.0},
    "strong_signal": {"signal": 1.5},
    "noisy_screen": {"noise1": 1.5},
    "screen_sees_all": {"mix": 0.0},
}


def reference():
    r = Rng(7)
    scen = {k: run(v) for k, v in SCENARIOS.items()}
    return rounded({
        "schema": "fsri-two-stage-reference/1", "model_version": VERSION, "label": LABEL,
        "rng_vector": {"seed": 7, "u": [r.u() for _ in range(5)]},
        "scenarios": scen, "sats": {k: sats_checks(v) for k, v in scen.items()},
    })


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    ref = reference()
    path = HERE / "reference_results.json"
    if a.write:
        path.write_text(json.dumps(ref, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        print(f"wrote {path.name}")
        return 0
    if a.check:
        old = json.loads(path.read_text(encoding="utf-8"))
        if old != ref:
            print("reference_results.json is out of date")
            return 1
        print("reference_results.json is current")
        return 0
    json.dump(ref["scenarios"]["default"], sys.stdout, ensure_ascii=False, indent=1)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
