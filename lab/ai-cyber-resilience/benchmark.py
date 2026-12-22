"""FS-ACR-01: synthetic early-warning benchmark, M0 against M1. Standard library only.

It checks the evaluation pipeline on made-up organisations with a known data-generating process. It says nothing about any
real organisation. The outcome is a future breach of a backlog limit that was fixed beforehand (queue above half a week of
nominal capacity), read h weeks ahead (h = 1 or 4).

  M0  load, staffing, sector, current queue, breach history
  M1  M0 + estimated margin, verified quality, share of capacity on a shared supplier

Splits: weeks are divided in time (train, validation, final test) with a gap of h weeks, and a quarter of the organisations
is held out from training and validation entirely. The alert threshold is chosen on validation only and then frozen.

  python -I benchmark.py            write benchmark_results.json
  python -I benchmark.py --check    recompute the main run and the null run and compare
"""
import importlib.util
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("acr_model", HERE / "model.py")
MD = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(MD)

SETUP = {"seed": 4101, "organisations": 48, "held_out_every": 4, "burn_in": 10, "train_weeks": [11, 60], "validation_weeks": [61, 80],
         "test_weeks": [81, 120], "horizons": [1, 4], "limit_weeks_of_capacity": 0.5, "verified_sample": 40, "missing_share": 0.05,
         "ridge": 1.0, "false_positive_budget": 0.1, "bootstrap": 400, "replication_seeds": 12}
M0 = ["load", "staffing", "sector_b", "sector_c", "queue", "breach_now", "breach_share_4w"]
M1 = M0 + ["margin", "verified_quality", "supplier_share"]


def sigmoid(z):
    return 1 / (1 + math.exp(-max(-35.0, min(35.0, z))))


def generate(seed, null=False):
    """Weekly panel. null=True: quality is constant and there is no AI capacity, so M1's additions carry no information."""
    rng, rows, last = MD.Rng(seed), [], SETUP["test_weeks"][1]
    suppliers = [[False] * (last + 1) for _ in range(2)]
    for s in suppliers:  # outages hit every organisation on the same supplier at once
        left = 0
        for w in range(last + 1):
            left = left - 1 if left else (2 + int(rng.uniform() * 4) if rng.uniform() < 0.05 else 0)
            s[w] = left > 0
    for org in range(SETUP["organisations"]):
        staff0, sector = 80 + 40 * rng.uniform(), org % 3
        ai = 0.0 if null else rng.uniform() * 0.8
        supplier = suppliers[int(rng.uniform() * 2)]
        zq0 = math.log(0.85 / 0.15)
        zq = zq0 + 0.4 * rng.normal()
        level, drift, Q, hist = 0.0, 0.0, 0.0, []
        base = staff0 * (1 + ai) * (0.62 + 0.12 * rng.uniform())
        for w in range(1, last + 1):
            drift = 0.95 * drift + 0.02 * rng.normal()
            level = 0.8 * level + 0.08 * rng.normal()
            L = base * math.exp(drift + level) * rng.gamma_mean1(25)
            staff = staff0 * (0.8 if rng.uniform() < 0.12 else 1.0)
            zq = zq0 + 0.93 * (zq - zq0) + 0.28 * rng.normal()
            q = 0.85 if null else sigmoid(zq)
            down = supplier[w]
            H = staff + staff0 * ai * (0.2 if down else 1.0)
            nominal = staff0 * (1 + ai)
            surge = 1.35 if Q > nominal else 1.0  # an organisation far behind brings in extra help
            Q = MD.step(Q, L, H * surge, q)["Q_next"]
            breach = Q > SETUP["limit_weeks_of_capacity"] * nominal
            hist.append(breach)
            ok = sum(1 for _ in range(SETUP["verified_sample"]) if rng.uniform() < q)
            missing = rng.uniform() < SETUP["missing_share"]
            qhat = ok / SETUP["verified_sample"]
            rows.append({"org": org, "week": w, "breach": breach, "missing": missing, "overload": L > H,
                         "x": [L / nominal, staff / staff0, float(sector == 1), float(sector == 2), Q / nominal, float(breach),
                               sum(hist[-4:]) / min(4, len(hist)), (H * qhat - L) / nominal, qhat, ai / (1 + ai)]})
    return rows


def split(rows, h):
    """Training and validation never see a held-out organisation, nor an outcome week beyond their own window."""
    at = {(r["org"], r["week"]): r["breach"] for r in rows}
    out = {"train": [], "validation": [], "test_known": [], "test_new": []}
    for r in rows:
        y = at.get((r["org"], r["week"] + h))
        if y is None or r["week"] <= SETUP["burn_in"]:
            continue
        new = r["org"] % SETUP["held_out_every"] == 0
        item = {**r, "y": int(y), "target_week": r["week"] + h}
        for name in ("train", "validation"):
            a, b = SETUP[f"{name}_weeks"]
            if not new and a <= r["week"] and r["week"] + h <= b:
                out[name].append(item)
        a, b = SETUP["test_weeks"]
        if a <= r["week"] and r["week"] + h <= b:
            out["test_new" if new else "test_known"].append(item)
    return out


def solve(A, b):
    n = len(b)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for i in range(n):
        p = max(range(i, n), key=lambda k: abs(M[k][i]))
        M[i], M[p] = M[p], M[i]
        for k in range(i + 1, n):
            f = M[k][i] / M[i][i]
            for j in range(i, n + 1):
                M[k][j] -= f * M[i][j]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        x[i] = (M[i][n] - sum(M[i][j] * x[j] for j in range(i + 1, n))) / M[i][i]
    return x


def newton(X, y, ridge):
    """Ridge logistic regression; the first column is the intercept and is not penalised."""
    k = len(X[0])
    b = [0.0] * k
    for _ in range(25):
        g = [0.0] * k
        A = [[0.0] * k for _ in range(k)]
        for x, t in zip(X, y):
            p = sigmoid(sum(u * v for u, v in zip(b, x)))
            w, e = p * (1 - p), t - p
            for i in range(k):
                g[i] += e * x[i]
                wi = w * x[i]
                Ai = A[i]
                for j in range(i + 1):
                    Ai[j] += wi * x[j]
        for i in range(k):
            for j in range(i):
                A[j][i] = A[i][j]
        for i in range(1, k):
            g[i] -= ridge * b[i]
            A[i][i] += ridge
        for i in range(k):
            A[i][i] += 1e-9
        d = solve(A, g)
        b = [u + v for u, v in zip(b, d)]
        if max(abs(v) for v in d) < 1e-9:
            break
    return b


def fit(train, names):
    """Scaling comes from the training rows only."""
    k = len(names)
    use = [r for r in train if not r["missing"]]
    mean = [sum(r["x"][i] for r in use) / len(use) for i in range(k)]
    sd = [math.sqrt(sum((r["x"][i] - mean[i]) ** 2 for r in use) / len(use)) or 1.0 for i in range(k)]
    sd = [s if s > 1e-9 else 1.0 for s in sd]
    X = [[1.0] + [(r["x"][i] - mean[i]) / sd[i] for i in range(k)] for r in use]
    b = newton(X, [r["y"] for r in use], SETUP["ridge"])
    return {"mean": mean, "sd": sd, "coef": b, "names": names}


def predict(m, r):
    """None (abstain) when the data-quality gate fails."""
    if r["missing"] or not all(math.isfinite(v) for v in r["x"]):
        return None
    k = len(m["names"])
    return sigmoid(m["coef"][0] + sum(m["coef"][i + 1] * (r["x"][i] - m["mean"][i]) / m["sd"][i] for i in range(k)))


def choose_threshold(p, y):
    """Validation only: the lowest threshold whose false-positive rate stays inside the budget."""
    neg = sorted((a for a, t in zip(p, y) if not t), reverse=True)
    allowed = int(SETUP["false_positive_budget"] * len(neg))
    return neg[allowed] if allowed < len(neg) else 0.0  # alert when p > threshold


def auc(p, y):
    pairs = sorted(zip(p, y))
    n1 = sum(y)
    n0 = len(y) - n1
    if not n1 or not n0:
        return None
    rank, i = 0.0, 0
    while i < len(pairs):
        j = i
        while j < len(pairs) and pairs[j][0] == pairs[i][0]:
            j += 1
        rank += sum(t for _p, t in pairs[i:j]) * (i + 1 + j) / 2
        i = j
    return (rank - n1 * (n1 + 1) / 2) / (n1 * n0)


def pr_curve(p, y):
    """Precision-recall points at distinct scores, and average precision."""
    pairs, n1 = sorted(zip(p, y), reverse=True), sum(y)
    tp = fp = 0
    ap, last, pts, i = 0.0, 0.0, [], 0
    while i < len(pairs):
        s = pairs[i][0]
        while i < len(pairs) and pairs[i][0] == s:
            tp, fp, i = tp + pairs[i][1], fp + 1 - pairs[i][1], i + 1
        rec, pre = tp / n1, tp / (tp + fp)
        ap += (rec - last) * pre
        last = rec
        pts.append([rec, pre])
    keep = [pts[int(round(k * (len(pts) - 1) / 24))] for k in range(25)] if len(pts) > 25 else pts
    return ap, keep


def clip(p):
    return min(1 - 1e-12, max(1e-12, p))


def alerts_quality(flag, rows):
    tp = sum(1 for f, r in zip(flag, rows) if f and r["y"])
    fp = sum(1 for f, r in zip(flag, rows) if f and not r["y"])
    fn = sum(1 for f, r in zip(flag, rows) if not f and r["y"])
    tn = len(rows) - tp - fp - fn
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": tp / (tp + fp) if tp + fp else None,
            "recall": tp / (tp + fn) if tp + fn else None, "false_alerts_per_week": fp / len({r["week"] for r in rows})}


def lead_times(flag, rows):
    """For each breach that starts inside the window: weeks from the first alert of the unbroken run before it (at most 8)."""
    alert = {(r["org"], r["week"]): f for f, r in zip(flag, rows)}
    breach = {(r["org"], r["week"]): r["breach"] for r in rows}
    first, lead, onsets = SETUP["test_weeks"][0], [], 0
    for (org, w), b in sorted(breach.items()):
        if not b or w - 1 < first or breach.get((org, w - 1), True):
            continue
        onsets += 1
        k = 0
        while k < 8 and alert.get((org, w - k - 1), False):
            k += 1
        if k:
            lead.append(k)
    return {"onsets": onsets, "warned": len(lead), "median_lead_weeks": MD.quantile(lead, 0.5) if lead else None}


def score(m, rows, threshold):
    ps = [predict(m, r) for r in rows]
    kept = [(p, r) for p, r in zip(ps, rows) if p is not None]
    p, rr = [a for a, _ in kept], [r for _, r in kept]
    y = [r["y"] for r in rr]
    cal = newton([[1.0, math.log(clip(a) / (1 - clip(a)))] for a in p], y, 0.0)
    order = sorted(range(len(p)), key=lambda i: (p[i], i))
    bins = [order[i * len(p) // 10:(i + 1) * len(p) // 10] for i in range(10)]
    ap, curve = pr_curve(p, y)
    flag = [a > threshold for a in p]
    return {"n": len(p), "abstained": len(rows) - len(p), "events": sum(y), "prevalence": sum(y) / len(y),
            "brier": sum((a - t) ** 2 for a, t in zip(p, y)) / len(y),
            "log_loss": -sum(math.log(clip(a if t else 1 - a)) for a, t in zip(p, y)) / len(y),
            "calibration_intercept": cal[0], "calibration_slope": cal[1], "roc_auc": auc(p, y), "average_precision": ap,
            "pr_curve": curve, "reliability": [[sum(p[i] for i in b) / len(b), sum(y[i] for i in b) / len(b), len(b)] for b in bins],
            **alerts_quality(flag, rr), **lead_times(flag, rr)}


def brier_gain(m0, m1, rows, boot_seed):
    """Brier(M0) - Brier(M1), with a 95 % interval from resampling whole organisations (positive: M1 is better)."""
    by = {}
    for r in rows:
        a, b = predict(m0, r), predict(m1, r)
        if a is not None:
            s = by.setdefault(r["org"], [0.0, 0])
            s[0] += (a - r["y"]) ** 2 - (b - r["y"]) ** 2
            s[1] += 1
    v = [by[k] for k in sorted(by)]
    est = sum(a for a, _ in v) / sum(n for _, n in v)
    if not boot_seed:
        return {"gain": est}
    rng, reps = MD.Rng(boot_seed), []
    for _ in range(SETUP["bootstrap"]):
        pick = [v[int(rng.uniform() * len(v))] for _ in v]
        reps.append(sum(a for a, _ in pick) / sum(n for _, n in pick))
    return {"gain": est, "low": MD.quantile(reps, 0.025), "high": MD.quantile(reps, 0.975)}


def run(seed, null=False, full=True):
    rows, out = generate(seed, null), {}
    for h in SETUP["horizons"]:
        s = split(rows, h)
        models = {"M0": fit(s["train"], M0), "M1": fit(s["train"], M1)}
        if not full:
            out[f"h{h}"] = {t: brier_gain(models["M0"], models["M1"], s[t], 0)["gain"] for t in ("test_known", "test_new")}
            continue
        thr = {}
        for k, m in models.items():
            v = [(predict(m, r), r["y"]) for r in s["validation"]]
            v = [(p, y) for p, y in v if p is not None]
            thr[k] = choose_threshold([p for p, _ in v], [y for _, y in v])
        used = [r for r in s["train"] if not r["missing"]]
        base = sum(r["y"] for r in used) / len(used)
        res = {"threshold": thr, "train_prevalence": base, "coefficients": {k: dict(zip(["intercept"] + m["names"], m["coef"])) for k, m in models.items()},
               "sizes": {k: len(v) for k, v in s.items()}}
        for t in ("test_known", "test_new"):
            kept = [r for r in s[t] if not r["missing"]]
            res[t] = {k: score(m, s[t], thr[k]) for k, m in models.items()}
            res[t]["null_model"] = {"brier": sum((base - r["y"]) ** 2 for r in kept) / len(kept),
                                    "log_loss": -sum(math.log(base if r["y"] else 1 - base) for r in kept) / len(kept)}
            res[t]["simple_alarms"] = {"overload_now": alerts_quality([r["overload"] for r in kept], kept),
                                       "breach_now": alerts_quality([r["breach"] for r in kept], kept)}
            res[t]["brier_gain"] = brier_gain(models["M0"], models["M1"], s[t], 900 + h)
        out[f"h{h}"] = res
    if full:  # one organisation the models never saw, for the time-series view
        s = split(rows, 1)
        m = {"M0": fit(s["train"], M0), "M1": fit(s["train"], M1)}
        org = max(range(0, SETUP["organisations"], SETUP["held_out_every"]),
                  key=lambda o: (sum(1 for r in s["test_new"] if r["org"] == o and r["y"]) in range(6, 20), -o))
        out["example"] = {"organisation": org, "rows": [[r["week"], r["x"][4], predict(m["M0"], r), predict(m["M1"], r), r["y"]]
                                                        for r in s["test_new"] if r["org"] == org]}
    return out


def results(seeds=True):
    out = {"model_version": MD.MODEL_VERSION, "data_category": "SYNTHETIC_DEMONSTRATION", "setup": SETUP, "features": {"M0": M0, "M1": M1},
           "main": run(SETUP["seed"]), "null": run(SETUP["seed"] + 1, null=True)}
    if seeds:
        for key, null in (("replications", False), ("replications_null", True)):
            runs = [run(7000 + i, null, full=False) for i in range(SETUP["replication_seeds"])]
            out[key] = {h: {t: [r[h][t] for r in runs] for t in ("test_known", "test_new")} for h in runs[0]}
    return out


def main(argv):
    path = HERE / "benchmark_results.json"
    if "--check" in argv:
        old, new = json.loads(path.read_text(encoding="utf-8")), json.loads(json.dumps(results(seeds=False)))
        ok = all(MD.close(new[k], old[k], 1e-7) for k in new)
        print("benchmark_results.json is current" if ok else "benchmark_results.json DIFFERS")
        return 0 if ok else 1
    path.write_text(json.dumps(results(), ensure_ascii=False, sort_keys=True, indent=1) + "\n", encoding="utf-8")
    print("wrote", path.name)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
