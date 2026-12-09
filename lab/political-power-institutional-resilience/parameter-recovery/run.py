"""Synthetic parameter-recovery gate for the two-actor feedback map (FSRI-B39, gate PPIR-D.3).

Reads protocol.json (written and committed before the first run), simulates every condition with fixed seeds,
estimates the coefficients by OLS and writes results.json. The acceptance limits come only from the protocol.
Classification: SYNTHETIC_STRESS_TEST. Standard library only.

    python -I parameter-recovery/run.py           # rewrite results.json
    python -I parameter-recovery/run.py --check   # exit 1 if the committed results differ from a fresh run
"""
import hashlib
import json
import math
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROTOCOL = HERE / "protocol.json"
PARAMS = ("a", "b", "uA", "c", "d", "uB")
Z = 1.959963984540054
DIGITS = 6


def solve3(m, v):
    """Solve a 3x3 system by Gaussian elimination with partial pivoting. Returns None if singular."""
    a = [row[:] + [v[i]] for i, row in enumerate(m)]
    for col in range(3):
        piv = max(range(col, 3), key=lambda r: abs(a[r][col]))
        if abs(a[piv][col]) < 1e-14:
            return None
        a[col], a[piv] = a[piv], a[col]
        for r in range(3):
            if r != col:
                f = a[r][col] / a[col][col]
                for k in range(col, 4):
                    a[r][k] -= f * a[col][k]
    return [a[i][3] / a[i][i] for i in range(3)]


def inverse3(m):
    cols = [solve3(m, [1.0 if i == j else 0.0 for i in range(3)]) for j in range(3)]
    if any(c is None for c in cols):
        return None
    return [[cols[j][i] for j in range(3)] for i in range(3)]


def ols(y, x1, x2):
    """y on (x1, x2, 1). Returns coefficients, standard errors and a conditioning flag, or None."""
    n = len(y)
    X = [(p, q, 1.0) for p, q in zip(x1, x2)]
    xtx = [[sum(r[i] * r[j] for r in X) for j in range(3)] for i in range(3)]
    xty = [sum(r[i] * yy for r, yy in zip(X, y)) for i in range(3)]
    inv = inverse3(xtx)
    if inv is None or n <= 3:
        return None
    beta = [sum(inv[i][j] * xty[j] for j in range(3)) for i in range(3)]
    rss = sum((yy - sum(b * xx for b, xx in zip(beta, r))) ** 2 for r, yy in zip(X, y))
    s2 = rss / (n - 3)
    se = [math.sqrt(max(s2 * inv[i][i], 0.0)) for i in range(3)]
    # conditioning: smallest variance of a centred regressor relative to the noise; near zero = weak identification
    mx1, mx2 = sum(x1) / n, sum(x2) / n
    v1 = sum((p - mx1) ** 2 for p in x1) / n
    v2 = sum((q - mx2) ** 2 for q in x2) / n
    c12 = sum((p - mx1) * (q - mx2) for p, q in zip(x1, x2)) / n
    det = v1 * v2 - c12 * c12
    weak = det <= 1e-10 or v1 <= 1e-10 or v2 <= 1e-10
    return beta, se, weak


def simulate(cond, sd, rng):
    p = cond["params"]
    T = cond["T"]
    rho = cond.get("noise_correlation", 0.0)
    clip = cond.get("clip", False)
    shock = cond.get("shock")
    # start at the unclipped fixed point when it exists and lies in the box, else at 0.5
    det = (1 - p["a"]) * (1 - p["c"]) - p["b"] * p["d"]
    if abs(det) > 1e-9:
        A = ((1 - p["c"]) * p["uA"] + p["b"] * p["uB"]) / det
        B = (p["d"] * p["uA"] + (1 - p["a"]) * p["uB"]) / det
        if not (0 <= A <= 1 and 0 <= B <= 1):
            A = B = 0.5
    else:
        A = B = 0.5
    burn = 50
    xs = []
    for t in range(T + 1 + burn):
        xs.append((A, B))
        e1 = rng.gauss(0.0, sd)
        e2 = rho * e1 + math.sqrt(1 - rho * rho) * rng.gauss(0.0, sd)
        uA = p["uA"] + (shock["size"] if shock and shock["actor"] == "A" and t - burn >= shock["at"] else 0.0)
        uB = p["uB"] + (shock["size"] if shock and shock["actor"] == "B" and t - burn >= shock["at"] else 0.0)
        nA = p["a"] * A + p["b"] * B + uA + e1
        nB = p["c"] * B + p["d"] * A + uB + e2
        if clip:
            nA, nB = min(1.0, max(0.0, nA)), min(1.0, max(0.0, nB))
        A, B = nA, nB
    xs = xs[burn:]
    m_sd = cond.get("measurement_sd", 0.0)
    obs = [(a + rng.gauss(0.0, m_sd), b + rng.gauss(0.0, m_sd)) if m_sd else (a, b) for a, b in xs]
    miss = cond.get("missing", 0.0)
    keep = [rng.random() >= miss for _ in obs] if miss else [True] * len(obs)
    return obs, keep


def estimate(obs, keep):
    pairs = [(obs[t], obs[t + 1]) for t in range(len(obs) - 1) if keep[t] and keep[t + 1]]
    A0 = [p[0][0] for p in pairs]
    B0 = [p[0][1] for p in pairs]
    A1 = [p[1][0] for p in pairs]
    B1 = [p[1][1] for p in pairs]
    ea, eb = ols(A1, A0, B0), ols(B1, B0, A0)
    if ea is None or eb is None:
        return None
    est = {"a": ea[0][0], "b": ea[0][1], "uA": ea[0][2], "c": eb[0][0], "d": eb[0][1], "uB": eb[0][2]}
    se = {"a": ea[1][0], "b": ea[1][1], "uA": ea[1][2], "c": eb[1][0], "d": eb[1][1], "uB": eb[1][2]}
    return est, se, ea[2] or eb[2]


def rnd(x):
    return None if x is None else round(x, DIGITS) + 0.0


def run_condition(k, cond, proto):
    R, sd, seed = proto["replications"], proto["process_noise_sd"], proto["seed"]
    truth = cond["params"]
    ests = {p: [] for p in PARAMS}
    cover = {p: 0 for p in PARAMS}
    excl_zero = {p: 0 for p in PARAMS}
    failed = weak = 0
    for r in range(R):
        rng = random.Random(seed + 1000 * k + r)
        obs, keep = simulate(cond, sd, rng)
        res = estimate(obs, keep)
        if res is None:
            failed += 1
            continue
        est, se, w = res
        weak += w
        for p in PARAMS:
            ests[p].append(est[p])
            lo, hi = est[p] - Z * se[p], est[p] + Z * se[p]
            cover[p] += lo <= truth[p] <= hi
            excl_zero[p] += not (lo <= 0 <= hi)
    n = R - failed
    out = {"condition": cond["name"], "role": cond["role"], "T": cond["T"], "replications": R, "estimation_failed": failed,
           "weakly_identified": weak, "parameters": {}}
    if n == 0:
        out.update(max_abs_bias=None, max_rmse=None, min_coverage=None, false_positive_rate=None,
                   false_negative_rate=None, identification="NOT_IDENTIFIED")
        return out
    for p in PARAMS:
        xs = ests[p]
        bias = sum(xs) / n - truth[p]
        rmse = math.sqrt(sum((x - truth[p]) ** 2 for x in xs) / n)
        out["parameters"][p] = {"true": truth[p], "bias": rnd(bias), "rmse": rnd(rmse), "coverage": rnd(cover[p] / n),
                                "rejects_zero": rnd(excl_zero[p] / n)}
    out["identification"] = "WEAK" if weak else "IDENTIFIED"
    out["max_abs_bias"] = rnd(max(abs(v["bias"]) for v in out["parameters"].values()))
    out["max_rmse"] = rnd(max(v["rmse"] for v in out["parameters"].values()))
    out["min_coverage"] = rnd(min(v["coverage"] for v in out["parameters"].values()))
    zero = [p for p in ("b", "d") if truth[p] == 0]
    nonzero = [p for p in ("b", "d") if truth[p] != 0]
    out["false_positive_rate"] = rnd(max(out["parameters"][p]["rejects_zero"] for p in zero)) if zero else None
    out["false_negative_rate"] = rnd(max(1 - out["parameters"][p]["rejects_zero"] for p in nonzero)) if nonzero else None
    return out


def verdicts(results, acc):
    by = {c["condition"]: c for c in results}
    checks = []
    b = acc["baseline"]
    c = by["baseline"]
    checks.append(("baseline max |bias|", c["max_abs_bias"] is not None and c["max_abs_bias"] <= b["max_abs_bias"]))
    checks.append(("baseline max RMSE", c["max_rmse"] is not None and c["max_rmse"] <= b["max_rmse"]))
    checks.append(("baseline coverage", c["min_coverage"] is not None and b["coverage_min"] <= c["min_coverage"]
                   and max(v["coverage"] for v in c["parameters"].values()) <= b["coverage_max"]))
    nf = by["null_feedback"]
    checks.append(("null feedback false positives", nf["false_positive_rate"] is not None
                   and nf["false_positive_rate"] <= acc["null_feedback"]["max_false_positive_rate"]))
    af = by["asymmetric_feedback"]
    checks.append(("asymmetric feedback false negatives", af["false_negative_rate"] is not None
                   and af["false_negative_rate"] <= acc["asymmetric_feedback"]["max_false_negative_rate"]))
    owner = {"baseline": ("baseline max |bias|", "baseline max RMSE", "baseline coverage"),
             "null_feedback": ("null feedback false positives",), "asymmetric_feedback": ("asymmetric feedback false negatives",)}
    passed = dict(checks)
    for c in results:
        if c["role"] == "acceptance":
            c["verdict"] = "PASS" if all(passed[n] for n in owner[c["condition"]]) else "FAIL"
        else:
            c["verdict"] = "DIAGNOSTIC"
    return checks


def results():
    proto_bytes = PROTOCOL.read_bytes()
    proto = json.loads(proto_bytes)
    res = [run_condition(k, cond, proto) for k, cond in enumerate(proto["conditions"])]
    checks = verdicts(res, proto["acceptance"])
    return {"schema": "fsri-ppir-parameter-recovery-results/1", "classification": proto["classification"],
            "protocol_sha256": hashlib.sha256(proto_bytes).hexdigest(), "seed": proto["seed"],
            "replications": proto["replications"], "estimator": proto["estimator"],
            "checks": [{"check": n, "passed": ok} for n, ok in checks],
            "gate_verdict": "PASS" if all(ok for _, ok in checks) else "FAIL", "conditions": res}


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


if __name__ == "__main__":
    target = HERE / "results.json"
    text = dump(results())
    if "--check" in sys.argv:
        ok = target.exists() and target.read_text(encoding="utf-8") == text
        print("results.json is current" if ok else "results.json differs from a fresh run")
        sys.exit(0 if ok else 1)
    target.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {target.name}: gate {json.loads(text)['gate_verdict']}")
