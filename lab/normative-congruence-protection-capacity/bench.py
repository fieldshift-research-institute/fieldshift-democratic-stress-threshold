"""FS-NVC-01: synthetic test bench. Monte Carlo and model comparison on generated data only (Python standard library).

Three separate data-generating processes, each with known truth:
  H1  panel: change in actor position (dA, one value per context and period) -> next perceived reference point R
  H3  cohorts: independently measured administrative burden -> practical access, with E = X + N + M per cohort
  H4  illustration: a procedure predictor and a separate, later binary outcome
M0 is the baseline, M1 adds the candidate. Both see the same data. Test data are new contexts and the last period.
A result says something about the method. It says nothing about Sweden, a party or a person.

  python -I bench.py --check                    rerun the 20-replication smoke set and compare with bench_results.json
  python -I bench.py --check-full               rerun everything (minutes)
  python -I bench.py --write                    rerun everything and write bench_results.json
  python -I bench.py --run h1_null --reps 100 [--seed N]   one scenario with a run manifest on standard output
  python -I bench.py --data h3_null [--seed N]             the generated rows of one replication as CSV on standard output
"""
import hashlib
import json
import math
import multiprocessing
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODEL_VERSION = (HERE / "VERSION").read_text(encoding="utf-8").strip()
DGP_VERSION, SEED, FULL, SMOKE = "1", 20261225, 1000, 20
M32 = 0xFFFFFFFF
T95 = {6: 2.570582, 8: 2.364624, 12: 2.200985, 24: 2.068658, 48: 2.011741}  # two-sided 95 %, K - 1 degrees of freedom
STREAMS = {"train": 0, "test": 0x5BD1E995, "permutation": 0x2545F491, "calibration": 0x1B873593}


class Rng:
    """mulberry32; the browser port gives the same sequence."""
    def __init__(self, seed):
        self.a, self.spare = seed & M32, None

    def u(self):
        self.a = (self.a + 0x6D2B79F5) & M32
        a = self.a
        t = ((a ^ (a >> 15)) * (a | 1)) & M32
        t = ((t + (((t ^ (t >> 7)) * (t | 61)) & M32)) ^ t) & M32
        return ((t ^ (t >> 14)) & M32) / 4294967296

    def n(self):
        if self.spare is not None:
            z, self.spare = self.spare, None
            return z
        r = math.sqrt(-2 * math.log(1 - self.u()))
        w = 2 * math.pi * self.u()
        self.spare = r * math.sin(w)
        return r * math.cos(w)


def stream(seed, rep, name):
    return Rng((seed + rep * 0x9E3779B1 + STREAMS[name]) & M32)


def logistic(x):
    return 1 / (1 + math.exp(-x)) if x >= 0 else math.exp(x) / (1 + math.exp(x))


def inverse(a):
    """Gauss-Jordan with partial pivoting. None when the matrix is singular."""
    n = len(a)
    m = [list(a[i]) + [1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        if abs(m[p][c]) < 1e-10:
            return None
        m[c], m[p] = m[p], m[c]
        d = m[c][c]
        m[c] = [x / d for x in m[c]]
        for r in range(n):
            if r != c and m[r][c] != 0:
                f = m[r][c]
                m[r] = [x - f * y for x, y in zip(m[r], m[c])]
    return [row[n:] for row in m]


def mat_vec(a, v):
    return [sum(x * y for x, y in zip(row, v)) for row in a]


def sandwich(inv, scores, last, factor):
    """Cluster-robust standard error of coefficient `last`."""
    s = 0.0
    for sc in scores:
        z = sum(x * y for x, y in zip(inv[last], sc))
        s += z * z
    return math.sqrt(factor * s)


# ---------- linear model from cell moments ----------
def moments():
    return {"n": 0, "xx": [[0.0] * 4 for _ in range(4)], "xy": [0.0] * 4, "yy": 0.0}


def add(m, x, y):
    m["n"] += 1
    for i in range(4):
        xi = x[i]
        m["xy"][i] += xi * y
        row = m["xx"][i]
        for j in range(4):
            row[j] += xi * x[j]
    m["yy"] += y * y


def ols(cells, d, k):
    """cells: [(context, moments)], d: the added regressor per cell. k = 4 gives M0 and k = 5 gives M1. Errors clustered on context."""
    by, n, yy = {}, 0, 0.0
    for (c, m), dv in zip(cells, d):
        a, b = by.setdefault(c, ([[0.0] * k for _ in range(k)], [0.0] * k))
        for i in range(4):
            for j in range(4):
                a[i][j] += m["xx"][i][j]
            b[i] += m["xy"][i]
        if k == 5:
            for i in range(4):
                a[i][4] += dv * m["xx"][0][i]
                a[4][i] += dv * m["xx"][0][i]
            a[4][4] += dv * dv * m["n"]
            b[4] += dv * m["xy"][0]
        n += m["n"]
        yy += m["yy"]
    G = len(by)
    xx = [[sum(a[i][j] for a, _b in by.values()) for j in range(k)] for i in range(k)]
    xy = [sum(b[i] for _a, b in by.values()) for i in range(k)]
    inv = inverse(xx)
    if inv is None or n <= k:
        return None
    beta = mat_vec(inv, xy)
    sse = max(0.0, yy - sum(b * v for b, v in zip(beta, xy)))
    scores = [[bi - ai for bi, ai in zip(b, mat_vec(a, beta))] for a, b in by.values()]
    return {"b": beta, "se": sandwich(inv, scores, k - 1, G / (G - 1) * (n - 1) / (n - k)), "se_naive": math.sqrt(sse / (n - k) * inv[k - 1][k - 1])}


# ---------- H1 ----------
H1_DEFAULT = {"family": "h1", "beta": 0.0, "K": 24, "N": 12, "T": 6, "noise": 0.6, "context_shock": 0.3, "event": 0.15, "reverse": 0.0, "common": 0.0,
              "error_R": 0.2, "error_A": 0.0, "missing": 0.0, "missing_type": "MCAR"}
PHI, GAMMA, BETA_B = 0.6, 0.15, 0.5  # carry-over, own position, and effect on B_demo as a share of beta
K_TEST = 12


def panel(rng, p, K, last_only, log=None):
    """Rows for R and B_demo per cell (context, period). The scale is an unbounded latent scale: no truncation is used."""
    T, N, R_cells, B_cells, dA, rows, order = p["T"], p["N"], [], [], [], [], []
    base = math.log(p["missing"] / (1 - p["missing"])) if p["missing"] > 0 else None
    for c in range(K):
        u, W = 0.3 * rng.n(), rng.n()
        O = [5 + 1.2 * rng.n() for _ in range(N)]
        R = [5 + 0.3 * (o - 5) + 0.8 * rng.n() for o in O]
        B = [r + 2 + 0.5 * rng.n() for r in R]
        Ro = [r + p["error_R"] * rng.n() for r in R]
        prev, prev_o = sum(R) / N, None
        for t in range(T):
            W, E = 0.6 * W + 0.8 * rng.n(), rng.n()
            mean, mean_o = sum(R) / N, sum(Ro) / N
            d = 0.3 * E + p["reverse"] * (mean - prev) + p["common"] * W + 0.5 * rng.n()
            seen = d + p["error_A"] * rng.n()
            if prev_o is not None:
                order.append((c, mean_o - prev_o, seen))
            prev, prev_o = mean, mean_o
            shock = p["context_shock"] * rng.n()
            mr, mb = moments(), moments()
            use = t == T - 1 if last_only else t < T - 1
            for i in range(N):
                r1 = (5 + u) * (1 - PHI) - GAMMA * 5 + PHI * R[i] + p["beta"] * d + GAMMA * O[i] + p["event"] * E + p["common"] * W + shock + p["noise"] * rng.n()
                b1 = 7 * 0.4 + 0.6 * B[i] + BETA_B * p["beta"] * d + p["event"] * E + shock + p["noise"] * rng.n()
                ro = r1 + p["error_R"] * rng.n()
                gone = False
                if base is not None:
                    z = {"MCAR": 0.0, "MAR": O[i] - 5, "MNAR": r1 - 5}[p["missing_type"]]
                    gone = rng.u() < logistic(base + z)
                if log is not None:
                    log.append([c, t, i, Ro[i], B[i], O[i], E, seen, None if gone else ro, None if gone else b1])
                if use and not gone:
                    add(mr, (1.0, Ro[i], O[i], E), ro)
                    add(mb, (1.0, B[i], O[i], E), b1)
                    if last_only:
                        rows.append((Ro[i], O[i], E, seen, ro))
                O[i] += 0.1 * rng.n()
                R[i], B[i], Ro[i] = r1, b1, ro
            if use and mr["n"]:
                R_cells.append((c, mr))
                B_cells.append((c, mb))
                dA.append(seen)
    return {"R": R_cells, "B": B_cells, "d": dA, "rows": rows, "order": order}


def simple_slope(points):
    """Slope of y on x with standard error clustered on context."""
    n, sx, sy = len(points), sum(p[1] for p in points), sum(p[2] for p in points)
    mx, my = sx / n, sy / n
    xx = sum((p[1] - mx) ** 2 for p in points)
    b = sum((p[1] - mx) * (p[2] - my) for p in points) / xx
    by = {}
    for c, x, y in points:
        by[c] = by.get(c, 0.0) + (x - mx) * (y - my - b * (x - mx))
    G = len(by)
    return b, math.sqrt(G / (G - 1) * (n - 1) / (n - 2) * sum(v * v for v in by.values())) / xx


def errors(rows, b):
    e = [y - (b[0] + b[1] * r + b[2] * o + b[3] * ev + (b[4] * d if len(b) == 5 else 0)) for r, o, ev, d, y in rows]
    return math.sqrt(sum(x * x for x in e) / len(e)), sum(abs(x) for x in e) / len(e)


def rep_h1(p, seed, rep):
    tr, te = panel(stream(seed, rep, "train"), p, p["K"], False), panel(stream(seed, rep, "test"), p, K_TEST, True)
    m0, m1, mb = ols(tr["R"], tr["d"], 4), ols(tr["R"], tr["d"], 5), ols(tr["B"], tr["d"], 5)
    if not (m0 and m1 and mb and te["rows"]):
        return None
    crit, b, se = T95[p["K"]], m1["b"][4], m1["se"]
    r0, a0 = errors(te["rows"], m0["b"])
    r1, a1 = errors(te["rows"], m1["b"])
    persist = math.sqrt(sum((y - r) ** 2 for r, _o, _e, _d, y in te["rows"]) / len(te["rows"]))
    # null comparison: shuffle dA over all context-period cells, refit, score on the same test rows with shuffled dA
    rng, d = stream(seed, rep, "permutation"), list(tr["d"])
    for i in range(len(d) - 1, 0, -1):
        j = int(rng.u() * (i + 1))
        d[i], d[j] = d[j], d[i]
    mp = ols(tr["R"], d, 5)
    shuffled = [x[3] for x in te["rows"]]
    for i in range(len(shuffled) - 1, 0, -1):
        j = int(rng.u() * (i + 1))
        shuffled[i], shuffled[j] = shuffled[j], shuffled[i]
    rp = errors([(r, o, e, s, y) for (r, o, e, _d, y), s in zip(te["rows"], shuffled)], mp["b"])[0]
    slope, sse = simple_slope(tr["order"])
    return {"estimate": b, "covered": abs(b - p["beta"]) <= crit * se, "rejected": abs(b) > crit * se, "rejected_naive": abs(b) > 1.96 * m1["se_naive"],
            "estimate_B": mb["b"][4], "rmse_M0": r0, "rmse_M1": r1, "mae_M0": a0, "mae_M1": a1, "rmse_persistence": persist, "gain": r0 - r1, "gain_positive": r1 < r0,
            "gain_permuted": r0 - rp, "reverse_flag": abs(slope) > crit * sse}


# ---------- logistic model on grouped rows ----------
RIDGE = 1e-3  # keeps the fit finite if a small sample separates the outcomes


def logit_fit(rows, k):
    """rows: (cluster, x, successes, failures). Newton steps with a small ridge on everything but the intercept."""
    b = [0.0] * k
    for _ in range(30):
        g, h = [0.0] * k, [[0.0] * k for _ in range(k)]
        for _c, x, s, f in rows:
            q = logistic(sum(b[i] * x[i] for i in range(k)))
            w, r = (s + f) * q * (1 - q), s - (s + f) * q
            for i in range(k):
                g[i] += r * x[i]
                for j in range(k):
                    h[i][j] += w * x[i] * x[j]
        for i in range(1, k):
            g[i] -= RIDGE * b[i]
            h[i][i] += RIDGE
        inv = inverse(h)
        if inv is None:
            return None
        step = mat_vec(inv, g)
        b = [x + max(-5.0, min(5.0, y)) for x, y in zip(b, step)]
        if max(abs(x) for x in step) < 1e-9:
            break
    by = {}
    for c, x, s, f in rows:
        q = logistic(sum(b[i] * x[i] for i in range(k)))
        sc = by.setdefault(c, [0.0] * k)
        for i in range(k):
            sc[i] += (s - (s + f) * q) * x[i]
    G = len(by)
    return {"b": b, "se": sandwich(inv, by.values(), k - 1, G / (G - 1))}


def scores(rows, b):
    """[(risk, events, non-events)] for the outcome coded as success."""
    return [(logistic(sum(b[i] * x[i] for i in range(len(b)))), s, f) for _c, x, s, f in rows]


def brier(sc):
    n = sum(s + f for _q, s, f in sc)
    return sum(s * (1 - q) ** 2 + f * q * q for q, s, f in sc) / n


def average_precision(sc):
    """Equal risks are one step, so the order of ties cannot matter. None without events."""
    pos, by = sum(s for _q, s, _f in sc), {}
    if not pos:
        return None
    for q, s, f in sc:
        a = by.setdefault(q, [0, 0])
        a[0] += s
        a[1] += f
    tp = fp = 0
    ap = 0.0
    for q in sorted(by, reverse=True):
        s, f = by[q]
        tp += s
        fp += f
        ap += s / pos * tp / (tp + fp)
    return ap


def calibration(sc):
    """Intercept and slope of the outcome on the logit of the forecast; 0 and 1 are ideal."""
    fit = logit_fit([(0, (1.0, math.log(q / (1 - q))), s, f) for q, s, f in sc] + [(1, (1.0, 0.0), 0, 0)], 2)
    return (None, None) if fit is None else (fit["b"][0], fit["b"][1])


# ---------- H3 ----------
H3_DEFAULT = {"family": "h3", "beta": 0.0, "K": 24, "T": 4, "size": 60, "staffing": 0.4, "difficult": 0.8, "mix_with_burden": 0.0, "omit_mix": False,
              "missing": 0.0, "missing_type": "MCAR"}


def offices(rng, p, K, last_only, log=None):
    rows, checks, burdens = [], [0, 0, 0.0, 0.0], []
    for c in range(K):
        u, prev = 0.3 * rng.n(), None
        for t in range(p["T"] + 1):
            burden, staff = rng.u(), rng.n()
            share = 0.2 + p["mix_with_burden"] * burden
            cell = [[0, 0, 0], [0, 0, 0]]  # difficult no/yes -> X, N, M
            true_x = 0
            for _ in range(p["size"]):
                hard = 1 if rng.u() < share else 0
                ok = rng.u() < logistic(1.2 - p["beta"] * burden + p["staffing"] * staff - p["difficult"] * hard + u)
                miss = p["missing"] * (1.0 if p["missing_type"] == "MCAR" else (0.4 if ok else 2.0))
                true_x += ok
                cell[hard][2 if rng.u() < miss else (0 if ok else 1)] += 1
            X, N, M = (cell[0][i] + cell[1][i] for i in range(3))
            E = X + N + M
            if log is not None:
                log.append([c, t, burden, staff, E, X, N, M])
            checks[0] += 1
            checks[1] += E == p["size"] and X <= true_x <= X + M
            if X + N:
                checks[2] += X / (X + N) - true_x / E
            checks[3] += (X + N) / E
            now = X / (X + N) if X + N else 0.5
            if prev is not None and (t == p["T"] if last_only else t < p["T"]):
                for hard in (0, 1):
                    if cell[hard][0] + cell[hard][1]:
                        x = (1.0, prev, staff) + (() if p["omit_mix"] else (float(hard),)) + (burden,)
                        rows.append((c, x, cell[hard][1], cell[hard][0]))  # event = no access
            prev = now
    return rows, checks


def rep_h3(p, seed, rep):
    tr, chk = offices(stream(seed, rep, "train"), p, p["K"], False)
    te, _ = offices(stream(seed, rep, "test"), p, K_TEST, True)
    k = 4 if p["omit_mix"] else 5
    m0, m1 = logit_fit(tr, k - 1), logit_fit(tr, k)
    if not (m0 and m1 and te):
        return None
    crit, b, se = T95[p["K"]], m1["b"][k - 1], m1["se"]
    s0, s1 = scores(te, m0["b"]), scores(te, m1["b"])
    ev, tot = sum(r[2] for r in te), sum(r[2] + r[3] for r in te)
    base = sum(r[2] for r in tr) / sum(r[2] + r[3] for r in tr)
    b0, b1 = brier(s0), brier(s1)
    ci, cs = calibration(s1)
    return {"estimate": b, "covered": abs(b - p["beta"]) <= crit * se, "rejected": abs(b) > crit * se, "brier_M0": b0, "brier_M1": b1,
            "brier_base_rate": brier([(base, s, f) for _q, s, f in s0]), "gain": b0 - b1, "gain_positive": b1 < b0, "base_rate": ev / tot,
            "ap_M0": average_precision(s0), "ap_M1": average_precision(s1), "calibration_intercept": ci, "calibration_slope": cs,
            "truth_inside_bounds": chk[1] / chk[0], "observed_share_bias": chk[2] / chk[0], "coverage": chk[3] / chk[0]}


# ---------- H4 ----------
H4_DEFAULT = {"family": "h4", "beta": 0.0, "train": 400, "calibration": 200, "test": 400, "alarm_budget": 0.1, "horizon": 4, "drift": 0.3}


def cases(rng, p, n, drift):
    """The outcome is drawn later from its own process. It is not computed from the coding rule of the predictor."""
    out = []
    for i in range(n):
        hist, policy, event = float(rng.u() < 0.2), rng.n(), rng.n()
        proc, denial = float(rng.u() < 0.3), float(rng.u() < 0.3)
        y = rng.u() < logistic(-2.2 + drift + hist + 0.3 * event + p["beta"] * proc * denial)
        when = 1 + int(rng.u() * p["horizon"])
        out.append((i, (1.0, hist, policy, event, proc, denial, proc * denial), int(y), int(not y), when))
    return out


def rep_h4(p, seed, rep):
    tr = cases(stream(seed, rep, "train"), p, p["train"], 0.0)
    ca = cases(stream(seed, rep, "calibration"), p, p["calibration"], 0.0)
    te = cases(stream(seed, rep, "test"), p, p["test"], p["drift"])
    out = {}
    cut = lambda rows: [r[:4] for r in rows]
    for name, k in (("M0", 4), ("M1", 7)):
        fit = logit_fit(cut(tr), k)
        if fit is None:
            return None
        risk = sorted((q for q, _s, _f in scores(cut(ca), fit["b"])), reverse=True)
        limit = risk[int(p["alarm_budget"] * len(risk))]  # frozen before the test data are read
        sc = scores(cut(te), fit["b"])
        tp = sum(s for q, s, _f in sc if q > limit)
        fp = sum(f for q, _s, f in sc if q > limit)
        ev = sum(s for _q, s, _f in sc)
        lead = [r[4] for r, (q, s, _f) in zip(te, sc) if q > limit and s]
        out.update({f"brier_{name}": brier(sc), f"ap_{name}": average_precision(sc), f"precision_{name}": tp / (tp + fp) if tp + fp else None,
                    f"recall_{name}": tp / ev if ev else None, f"false_alarms_per_100_{name}": 100 * fp / len(te), f"lead_{name}": sum(lead) / len(lead) if lead else None})
    b, se = fit["b"][6], fit["se"]
    base = sum(r[2] for r in tr) / len(tr)
    ci, cs = calibration(sc)
    out.update({"estimate": b, "covered": abs(b - p["beta"]) <= 1.96 * se, "rejected": abs(b) > 1.96 * se, "gain": out["brier_M0"] - out["brier_M1"],
                "gain_positive": out["brier_M1"] < out["brier_M0"], "brier_base_rate": brier([(base, s, f) for _q, s, f in sc]),
                "base_rate": sum(r[2] for r in te) / len(te), "calibration_intercept": ci, "calibration_slope": cs})
    return out


# ---------- rows for export ----------
COLUMNS = {"h1": ["context", "period", "respondent", "R_demo_observed", "B_demo", "O", "shared_event", "dA_observed", "R_demo_next_observed", "B_demo_next"],
           "h3": ["office", "period", "burden", "staffing", "E", "X", "N", "M"],
           "h4": ["case", "history", "policy_direction", "shared_event", "procedure_weakened", "explicit_denial", "outcome_later", "outcome_time"]}


def dataset(p, seed):
    """The training rows of replication 0, one list per row in the order of COLUMNS. None means missing."""
    rng, log = stream(seed, 0, "train"), []
    if p["family"] == "h1":
        panel(rng, p, p["K"], False, log)
    elif p["family"] == "h3":
        offices(rng, p, p["K"], False, log)
    else:
        log = [[i, *x[1:6], y, when if y else None] for i, x, y, _n, when in cases(rng, p, p["train"], 0.0)]
    return log


# ---------- scenarios and summaries ----------
SCENARIOS = {
    "h1_null": {}, "h1_small": {"beta": 0.15}, "h1_large": {"beta": 0.4},
    "h1_few_contexts_null": {"K": 6}, "h1_few_contexts": {"beta": 0.15, "K": 6}, "h1_many_contexts": {"beta": 0.15, "K": 48},
    "h1_more_respondents": {"beta": 0.15, "K": 6, "N": 48}, "h1_noisy": {"beta": 0.15, "noise": 1.2}, "h1_strong_shocks_null": {"context_shock": 0.8},
    "h1_reverse": {"reverse": 1.5}, "h1_common_cause": {"common": 0.4}, "h1_error_in_A": {"beta": 0.4, "error_A": 0.5},
    "h1_missing_mcar": {"beta": 0.4, "missing": 0.3}, "h1_missing_mar": {"beta": 0.4, "missing": 0.3, "missing_type": "MAR"},
    "h1_missing_mnar": {"beta": 0.4, "missing": 0.3, "missing_type": "MNAR"},
    "h3_null": {**H3_DEFAULT}, "h3_effect": {**H3_DEFAULT, "beta": 1.0}, "h3_mix_adjusted": {**H3_DEFAULT, "mix_with_burden": 0.6},
    "h3_mix_ignored": {**H3_DEFAULT, "mix_with_burden": 0.6, "omit_mix": True}, "h3_missing_mcar": {**H3_DEFAULT, "beta": 1.0, "missing": 0.2},
    "h3_missing_mnar": {**H3_DEFAULT, "beta": 1.0, "missing": 0.2, "missing_type": "MNAR"},
    "h4_null": {**H4_DEFAULT}, "h4_effect": {**H4_DEFAULT, "beta": 1.5},
}
DEFAULTS = {"h1": H1_DEFAULT, "h3": H3_DEFAULT, "h4": H4_DEFAULT}
REP = {"h1": rep_h1, "h3": rep_h3, "h4": rep_h4}
LIMITS = {"beta": (-2, 2), "N": (4, 60), "T": (3, 12), "noise": (0.1, 3), "context_shock": (0, 2), "event": (0, 1), "reverse": (0, 3), "common": (0, 1),
          "error_R": (0, 1), "error_A": (0, 2), "missing": (0, 0.45), "size": (10, 200), "staffing": (0, 2), "difficult": (0, 2), "mix_with_burden": (0, 0.7),
          "train": (100, 2000), "calibration": (50, 1000), "test": (50, 2000), "alarm_budget": (0.02, 0.5), "horizon": (1, 12), "drift": (0, 1)}


def params(name, over=None):
    s = SCENARIOS[name]
    return {**DEFAULTS[s.get("family", "h1")], **s, **(over or {})}


def check_params(p):
    d = DEFAULTS.get(p.get("family"))
    if d is None or set(p) != set(d):
        return ["FIELDS"]
    out = []
    for k, v in p.items():
        if k == "K" and v not in T95:
            out.append("K")
        elif k == "missing_type" and v not in ("MCAR", "MNAR") + (("MAR",) if p["family"] == "h1" else ()):
            out.append(k)
        elif k == "omit_mix" and not isinstance(v, bool):
            out.append(k)
        elif k in LIMITS:
            number = isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
            if not number or not LIMITS[k][0] <= v <= LIMITS[k][1] or (isinstance(d[k], int) and v != int(v)):
                out.append(k)
    return out


def quantile(v, q):
    h = (len(v) - 1) * q
    i = int(h)
    return v[i] + (h - i) * (v[min(i + 1, len(v) - 1)] - v[i])


def wilson(k, n):
    z = 1.959963984540054
    c, h = (k / n + z * z / (2 * n)) / (1 + z * z / n), z * math.sqrt(k / n * (1 - k / n) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [max(0.0, c - h), min(1.0, c + h)]


def summarize(p, results):
    """Shares get a Wilson interval; other measures a mean, Monte Carlo standard error and the 2.5 and 97.5 % quantiles."""
    ok = [r for r in results if r is not None]
    out = {"replications": len(results), "failed": len(results) - len(ok), "measures": {}}
    for k in ok[0] if ok else ():
        v = [r[k] for r in ok if r[k] is not None]
        if not v:
            out["measures"][k] = {"n": 0}
        elif isinstance(v[0], bool):
            out["measures"][k] = {"n": len(v), "share": sum(v) / len(v), "interval": wilson(sum(v), len(v))}
        else:
            m, s = sum(v) / len(v), sorted(v)
            sd = math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1)) if len(v) > 1 else 0.0
            out["measures"][k] = {"n": len(v), "mean": m, "sd": sd, "mcse": sd / math.sqrt(len(v)), "q025": quantile(s, 0.025), "q975": quantile(s, 0.975)}
    if ok:
        out["bias"] = out["measures"]["estimate"]["mean"] - p["beta"]
    return out


def one(job):
    p, seed, r = job
    return REP[p["family"]](p, seed, r)


def simulate(p, reps, seed=SEED, pool=None):
    bad = check_params(p)
    if bad or not isinstance(reps, int) or not 1 <= reps <= 100000:
        raise ValueError(f"invalid input: {bad or ['reps']}")
    jobs = [(p, seed, r) for r in range(reps)]
    return summarize(p, pool.map(one, jobs, chunksize=max(1, reps // 32)) if pool else [one(j) for j in jobs])


def rounded(x, digits=10):
    if isinstance(x, float):
        return float(f"{x:.{digits}g}")
    if isinstance(x, dict):
        return {k: rounded(v, digits) for k, v in x.items()}
    return [rounded(v, digits) for v in x] if isinstance(x, list) else x


def digest(x):
    return hashlib.sha256(json.dumps(rounded(x, 8), sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def close(a, b, tol=1e-7):
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(close(a[k], b[k], tol) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(close(x, y, tol) for x, y in zip(a, b))
    if isinstance(a, float) or isinstance(b, float):
        return a is not None and b is not None and abs(a - b) <= tol * max(1, abs(a), abs(b))
    return a == b


def manifest(name, p, reps, seed, result, command):
    r = subprocess.run(["git", "-C", str(HERE), "rev-parse", "HEAD"], capture_output=True, text=True)
    return {"schema": "fsri-nvc-run/1", "data_category": "SYNTHETIC_ONLY", "label": "ENGINE VERIFIED ON SYNTHETIC DATA is the strongest claim this run can support",
            "model_version": MODEL_VERSION, "dgp_version": DGP_VERSION, "scenario": name, "parameters": p, "replications": reps, "seed": seed,
            "split": {"train": "contexts of stream train, all periods but the last", "test": "new contexts of stream test, last period only", "streams": STREAMS},
            "commit": r.stdout.strip() or None, "code_sha256": hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
            "command": command, "result": result, "output_sha256": digest(result)}


def main(argv):
    path = HERE / "bench_results.json"
    opt = lambda k, d: type(d)(argv[argv.index(k) + 1]) if k in argv else d
    if "--data" in argv:
        name, seed = opt("--data", ""), opt("--seed", SEED)
        p = params(name)
        print(f"# data_category,SYNTHETIC_ONLY\n# schema,fsri-nvc-data/1\n# dgp_version,{DGP_VERSION}\n# scenario,{name}\n# seed,{seed}")
        for row in [COLUMNS[p["family"]], *dataset(p, seed)]:
            print(",".join("" if x is None else str(x) for x in row))
        return 0
    with multiprocessing.Pool() as pool:
        if "--run" in argv:
            name, reps, seed = opt("--run", ""), opt("--reps", FULL), opt("--seed", SEED)
            p = params(name)
            print(json.dumps(manifest(name, p, reps, seed, rounded(simulate(p, reps, seed, pool)), "python -I bench.py " + " ".join(argv)), indent=1))
            return 0
        full = "--write" in argv or "--check-full" in argv
        now = {"schema": "fsri-nvc-bench/1", "model_version": MODEL_VERSION, "dgp_version": DGP_VERSION, "data_category": "SYNTHETIC_ONLY", "seed": SEED,
               "scenarios": {n: {"parameters": params(n), "smoke": rounded(simulate(params(n), SMOKE, SEED, pool)),
                                 **({"full": rounded(simulate(params(n), FULL, SEED, pool))} if full else {})} for n in SCENARIOS}}
    if "--write" in argv:
        path.write_text(json.dumps(now, indent=1) + "\n", encoding="utf-8")
    old = json.loads(path.read_text(encoding="utf-8"))
    if not full:
        for s in old["scenarios"].values():
            s.pop("full")
    ok = close(old, json.loads(json.dumps(now)))
    print("bench_results.json", "matches" if ok else "DIFFERS", f"({len(SCENARIOS)} scenarios, {FULL if full else SMOKE} replications)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
