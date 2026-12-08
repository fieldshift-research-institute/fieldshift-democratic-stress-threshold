"""BrainShift method lab: two-choice decisions with response times (FSRI-B33). Version in VERSION.

Model (lab/brainshift/MODEL.md):

  M0  baseline without a process model: per condition, the training proportions and training RT quantiles
  M1  drift diffusion:        x[k+1] = x[k] + v dt + sqrt(dt) z[k]            (sigma = 1, Sats 4)
  M2  leaky accumulator:      x[k+1] = x[k] + (v - lam x[k]) dt + sqrt(dt) z[k]   (M2 with lam = 0 is M1, Sats 3)
      both start at x[0] = zr a, stop at the first k with x[k] >= a (upper, "correct") or x[k] <= 0 (lower, "error"),
      RT = ter + k dt; no crossing within t_max is an omission (censored, kept in the data)
  M3  block series y[b] = logit of the block's corrected proportion correct; one-step forecasts by three rules:
      stable (mean), gradual drift (least-squares line) and two regimes (one change point), using only past blocks

  z[k] = (u1 + u2 + u3 + u4 - 2) * sqrt(3) with u from the 32-bit generator mulberry32. This increment has mean 0,
  variance 1 and third moment 0. It uses only +, -, *, / and sqrt, so Python and JavaScript give the same bits.

Synthetic demonstration model. Parameters are illustrative and are not estimates for real people. Fitting maximises
a binned log score estimated by simulation (fixed pattern search); it is not an exact likelihood, so no AIC, BIC or
Bayes factor is given. Models are compared by their mean log score per held-out trial.
Standard library only.

    python -I lab/brainshift/model.py                       # rewrite reference_results.json (about a minute)
    python -I lab/brainshift/model.py --check               # exit 1 if the committed file differs
    python -I lab/brainshift/model.py --recovery [--check]  # the same for recovery_results.json (slow)
"""
import hashlib
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERSION = (HERE / "VERSION").read_text(encoding="utf-8").strip()
DIGITS = 12
LABEL = ("Synthetic demonstration model. Parameters are illustrative and are not estimates of real people's "
         "cognition, personality, empathy or intentions.")
SCHEMA = "brainshift-run/1"
MASK = 0xFFFFFFFF
SQRT3 = math.sqrt(3.0)
QUANTILES = (0.1, 0.3, 0.5, 0.7, 0.9)
MIN_CATEGORY = 5          # fewer responses than this in a category: its quantiles are not shown
DELTA = 0.01              # smallest relevant gain in mean held-out log score per trial (nats), fixed in advance
Z_CRIT = 2.0              # the gain must also exceed Z_CRIT paired standard errors
MARGIN_M3 = 0.05          # smallest relevant reduction in mean squared one-step forecast error (logit units)
MIN_ORIGINS = 8           # M3 needs at least this many forecast origins
MIN_TRAIN, MIN_TEST = 40, 20   # per condition; below this the decision is INSUFFICIENT_DATA
REGIME_RATIO = 0.5        # a change point is adopted when it at least halves the squared error
MIN_SEGMENT = 2
LIMITS = {"n_per_condition": (10, 2000), "conditions": (1, 4), "t_max": (0.5, 5.0), "blocks": (4, 40),
          "block_trials": (10, 400), "fit_sims": (50, 2000), "budget": (5, 400)}
DTS = (0.001, 0.0025, 0.005, 0.01, 0.02)
BOUNDS = {"v": (-4.0, 12.0), "a": (0.5, 3.0), "zr": (0.2, 0.8), "ter": (0.1, 0.6), "lam": (0.0, 10.0)}
STEPS = {"v": 0.5, "a": 0.25, "ter": 0.05, "lam": 1.0}


def r(x):
    return None if x is None else round(float(x), DIGITS) + 0.0


def total(xs):
    """Plain left-to-right float sum. Python's sum() is compensated from 3.12 on; JavaScript's reduce is not."""
    t = 0.0
    for x in xs:
        t += x
    return t


# ---------------------------------------------------------------------------------------------------- random numbers
class Rng:
    """mulberry32. Same integer recurrence as the JavaScript port; u() is the 32-bit output divided by 2**32."""

    def __init__(self, seed):
        self.s = int(seed) & MASK

    def u(self):
        self.s = (self.s + 0x6D2B79F5) & MASK
        a = self.s
        t = ((a ^ (a >> 15)) * (1 | a)) & MASK
        t = ((t + (((t ^ (t >> 7)) * (61 | t)) & MASK)) & MASK) ^ t
        return ((t ^ (t >> 14)) & MASK) / 4294967296.0

    def z(self):
        return (self.u() + self.u() + self.u() + self.u() - 2.0) * SQRT3


# -------------------------------------------------------------------------------------------------------- simulation
def check_params(p, model):
    for k in ("a", "zr", "ter"):
        lo, hi = BOUNDS[k]
        x = p[k]
        if not isinstance(x, (int, float)) or isinstance(x, bool) or not math.isfinite(x) or not lo <= x <= hi:
            raise ValueError(f"{k} must be a number in [{lo}, {hi}]")
    lo, hi = BOUNDS["v"]
    for x in p["v"]:
        if not isinstance(x, (int, float)) or isinstance(x, bool) or not math.isfinite(x) or not lo <= x <= hi:
            raise ValueError(f"v must be numbers in [{lo}, {hi}]")
    lam = p.get("lam", 0.0)
    if model == "M1" and lam != 0:
        raise ValueError("M1 has no leak")
    lo, hi = BOUNDS["lam"]
    if not isinstance(lam, (int, float)) or not math.isfinite(lam) or not lo <= lam <= hi:
        raise ValueError(f"lam must be in [{lo}, {hi}]")


def check_numerics(dt, t_max):
    if dt not in DTS:
        raise ValueError(f"dt must be one of {DTS}")
    lo, hi = LIMITS["t_max"]
    if not isinstance(t_max, (int, float)) or not math.isfinite(t_max) or not lo <= t_max <= hi:
        raise ValueError(f"t_max must be in [{lo}, {hi}]")


def trial(rng, v, a, zr, ter, lam, dt, nmax, sq):
    """One trial of M2 (M1 when lam = 0). Returns (choice, rt): choice 1 upper, 0 lower, None omission.

    The generator is inlined for speed; the arithmetic is exactly that of Rng.z().
    """
    x = zr * a
    k = 0
    st = rng.s
    while k < nmax:
        k += 1
        acc = 0.0
        for _ in range(4):
            st = (st + 0x6D2B79F5) & MASK
            t = ((st ^ (st >> 15)) * (1 | st)) & MASK
            t = ((t + (((t ^ (t >> 7)) * (61 | t)) & MASK)) & MASK) ^ t
            acc = acc + ((t ^ (t >> 14)) & MASK) / 4294967296.0
        x = x + (v - lam * x) * dt + sq * ((acc - 2.0) * SQRT3)
        if x >= a:
            rng.s = st
            return 1, ter + k * dt
        if x <= 0:
            rng.s = st
            return 0, ter + k * dt
    rng.s = st
    return None, None


def simulate(model, p, conditions, n_per_condition, seed, dt=0.005, t_max=2.5):
    """Interleaved design: trial i*C + c is condition c in round i. One generator stream for the whole data set."""
    check_params(p, model)
    check_numerics(dt, t_max)
    if len(p["v"]) != len(conditions):
        raise ValueError("one drift per condition")
    lo, hi = LIMITS["n_per_condition"]
    if not lo <= n_per_condition <= hi:
        raise ValueError(f"n_per_condition must be in [{lo}, {hi}]")
    rng = Rng(seed)
    nmax = int(round(t_max / dt))
    sq = math.sqrt(dt)
    lam = p.get("lam", 0.0) if model == "M2" else 0.0
    out = []
    for i in range(n_per_condition):
        for c, name in enumerate(conditions):
            ch, rt = trial(rng, p["v"][c], p["a"], p["zr"], p["ter"], lam, dt, nmax, sq)
            out.append({"trial": len(out), "condition": name, "choice": ch, "rt": rt})
    return out


# ----------------------------------------------------------------------------------------------------------- summary
def quantile(sorted_xs, q):
    """Linear interpolation between order statistics (type 7)."""
    h = (len(sorted_xs) - 1) * q
    lo = int(math.floor(h))
    if lo + 1 >= len(sorted_xs):
        return sorted_xs[-1]
    return sorted_xs[lo] + (h - lo) * (sorted_xs[lo + 1] - sorted_xs[lo])


def summarise(data, conditions):
    out = {}
    for name in conditions:
        rows = [d for d in data if d["condition"] == name]
        n = len(rows)
        cor = sorted(d["rt"] for d in rows if d["choice"] == 1)
        err = sorted(d["rt"] for d in rows if d["choice"] == 0)
        om = n - len(cor) - len(err)
        out[name] = {"n": n, "p_correct": len(cor) / n if n else 0.0, "p_error": len(err) / n if n else 0.0,
                     "p_omission": om / n if n else 0.0,
                     "q_correct": [quantile(cor, q) for q in QUANTILES] if len(cor) >= MIN_CATEGORY else None,
                     "q_error": [quantile(err, q) for q in QUANTILES] if len(err) >= MIN_CATEGORY else None,
                     "mean_rt_correct": total(cor) / len(cor) if cor else None}
    return out


def bin_edges(train, conditions):
    """RT bin edges per condition, fixed from the training trials only (no test data is used)."""
    out = {}
    for name in conditions:
        rows = [d for d in train if d["condition"] == name]
        edges = {}
        for key, ch in (("correct", 1), ("error", 0)):
            xs = sorted(d["rt"] for d in rows if d["choice"] == ch)
            if len(xs) >= 20:
                qs = QUANTILES
            elif len(xs) >= 10:
                qs = (0.5,)
            else:
                qs = ()
            edges[key] = [quantile(xs, q) for q in qs]
        out[name] = edges
    return out


def n_bins(e):
    return len(e["correct"]) + 1 + len(e["error"]) + 1 + 1


def bin_of(d, e):
    """Bins in order: correct RT bins, error RT bins, omission. A bin is (previous edge, edge]."""
    if d["choice"] is None:
        return n_bins(e) - 1
    edges = e["correct"] if d["choice"] == 1 else e["error"]
    j = 0
    while j < len(edges) and d["rt"] > edges[j]:
        j += 1
    return j if d["choice"] == 1 else len(e["correct"]) + 1 + j


def bin_probs(data, conditions, edges):
    """Smoothed bin probabilities per condition: (count + 1/2) / (n + K/2)."""
    out = {}
    for name in conditions:
        e = edges[name]
        k = n_bins(e)
        counts = [0] * k
        n = 0
        for d in data:
            if d["condition"] == name:
                counts[bin_of(d, e)] += 1
                n += 1
        out[name] = [(c + 0.5) / (n + 0.5 * k) for c in counts]
    return out


def trial_scores(data, probs, edges):
    """Log score of each trial: log of the predicted probability of the bin it fell in (natural log)."""
    return [math.log(probs[d["condition"]][bin_of(d, edges[d["condition"]])]) for d in data]


def neg_log_score(data, probs, edges):
    total = 0.0
    for x in trial_scores(data, probs, edges):
        total += x
    return -total


# --------------------------------------------------------------------------------------------------------- fitting
def clamp(k, x):
    lo, hi = BOUNDS[k]
    return lo if x < lo else hi if x > hi else x


def round3(x):
    return math.floor(x * 1000 + 0.5) / 1000


def moment_start(obs, conditions):
    """Starting values from Sats 1 and 2: logit(P_correct) = v a and the mean decision time, with zr = 1/2."""
    q10 = [obs[c]["q_correct"][0] for c in conditions if obs[c]["q_correct"] is not None]
    ter = clamp("ter", round3(0.75 * min(q10))) if q10 else 0.3
    ls, aa = [], []
    for c in conditions:
        o = obs[c]
        resp = o["p_correct"] + o["p_error"]
        pc = (o["p_correct"] * o["n"] + 0.5) / (resp * o["n"] + 1.0)
        L = math.log(pc / (1 - pc))
        if abs(L) < 0.05:
            L = 0.05 if L >= 0 else -0.05
        mdt = (o["mean_rt_correct"] if o["mean_rt_correct"] is not None else 1.0) - ter
        if mdt < 0.05:
            mdt = 0.05
        e = math.exp(L)
        aa.append(math.sqrt(2 * L * mdt * (e + 1) / (e - 1)))
        ls.append(L)
    a = clamp("a", round3(total(aa) / len(aa)))
    out = {f"v{i}": clamp("v", round3(ls[i] / a)) for i in range(len(conditions))}
    out.update({"a": a, "ter": ter})
    return out


LAM_GRID = (2.0, 4.0, 8.0)


def fit(model, train, conditions, fit_seed, start=None, budget=60, sims=500, dt=0.005, t_max=2.5, zr=0.5, lam=0.0):
    """Pattern search on the simulated binned log score with common random numbers (one seed for every evaluation).

    The objective is minus the sum over training trials of log p(bin), where p comes from a simulation of `sims`
    trials per condition with smoothing (bin_probs). It estimates a binned likelihood by simulation; it is not an
    exact likelihood, so no AIC, BIC or Bayes factor is derived from it.

    Free parameters: one drift per condition, a and ter. zr is fixed (assumption A3) and so is lam: M2 is fitted
    by fit_m2 as a profile over lam. The search is deterministic, so Python and JavaScript reach the same point.
    """
    names = [f"v{c}" for c in range(len(conditions))] + ["a", "ter"]

    def params(xx):
        return {"v": [xx[f"v{c}"] for c in range(len(conditions))], "a": xx["a"], "zr": zr, "ter": xx["ter"], "lam": lam}

    def f(xx):
        sim = simulate(model, params(xx), conditions, sims, fit_seed, dt, t_max)
        return neg_log_score(train, bin_probs(sim, conditions, edges), edges)

    edges = bin_edges(train, conditions)
    if start is None:
        start = moment_start(summarise(train, conditions), conditions)
    x = {k: start[k] for k in names}
    best = f(x)
    evals = 1
    step = {k: STEPS["v" if k.startswith("v") else k] for k in names}
    while evals < budget:
        improved = False
        for k in names:
            for sign in (1.0, -1.0):
                if evals >= budget:
                    break
                key = "v" if k.startswith("v") else k
                cand = dict(x)
                cand[k] = clamp(key, x[k] + sign * step[k])
                if cand[k] == x[k]:
                    continue
                val = f(cand)
                evals += 1
                if val < best:
                    best, x, improved = val, cand, True
                    break
        if not improved:
            for k in names:
                step[k] = step[k] / 2.0
    return {"params": params(x), "train_neg_log_score": best, "evaluations": evals}


def fit_m2(train, conditions, fit_seed, m1, budget=60, sims=500, dt=0.005, t_max=2.5):
    """Profile over the leak. lam = 0 is M1's own fit (Sats 3), so M2 cannot win through extra search at lam = 0.

    For every lam in LAM_GRID the other parameters are fitted with the same budget as M1, starting from the M1
    optimum with every drift raised by lam a / 2 (the drift at the midpoint a / 2 is then unchanged). The best
    training score wins. Evaluations are reported apart from M1's.
    """
    best = dict(m1, evaluations=0)
    total = 0
    for lam in LAM_GRID:
        st = {f"v{c}": clamp("v", round3(m1["params"]["v"][c] + lam * m1["params"]["a"] / 2)) for c in range(len(conditions))}
        st.update({"a": m1["params"]["a"], "ter": m1["params"]["ter"]})
        m = fit("M2", train, conditions, fit_seed, start=st, budget=budget, sims=sims, dt=dt, t_max=t_max, lam=lam)
        total += m["evaluations"]
        if m["train_neg_log_score"] < best["train_neg_log_score"]:
            best = m
    return dict(best, evaluations=total)


def compare(data, conditions, fit_seed, eval_seed, budget=60, sims=500, eval_sims=2000, dt=0.005, t_max=2.5):
    """Time-ordered split: the first two thirds of the rounds train, the last third test.

    Bins come from the training trials. M0 predicts the training bin proportions. M1 and M2 are fitted on the
    training trials and predict by a fresh simulation (eval_seed). Every model is scored on the same test trials.
    """
    rounds = len(data) // len(conditions)
    cut = rounds * 2 // 3 * len(conditions)
    train, test = data[:cut], data[cut:]
    edges = bin_edges(train, conditions)
    n_train = min(sum(1 for d in train if d["condition"] == c) for c in conditions)
    n_test = min(sum(1 for d in test if d["condition"] == c) for c in conditions)
    res = {"split": {"rule": "time-ordered; first 2/3 of rounds train, last 1/3 test",
                     "train_trials": len(train), "test_trials": len(test)}}
    scores = {"m0": trial_scores(test, bin_probs(train, conditions, edges), edges)}
    m1 = fit("M1", train, conditions, fit_seed, budget=budget, sims=sims, dt=dt, t_max=t_max)
    m2 = fit_m2(train, conditions, fit_seed, m1, budget=budget, sims=sims, dt=dt, t_max=t_max)
    res["m0"] = {}
    for key, m, model in (("m1", m1, "M1"), ("m2", m2, "M2")):
        pred = simulate(model, m["params"], conditions, eval_sims, eval_seed, dt, t_max)
        scores[key] = trial_scores(test, bin_probs(pred, conditions, edges), edges)
        res[key] = dict(m)
    for key in ("m0", "m1", "m2"):
        res[key]["test_mean_log_score"] = total(scores[key]) / len(scores[key])
    res["h1"] = decide(scores["m0"], scores["m1"], n_train, n_test, "M0", "M1")
    res["h2"] = decide(scores["m1"], scores["m2"], n_train, n_test, "M1", "M2")
    return res


def decide(simple, complex_, n_train, n_test, a, b, delta=DELTA, z=Z_CRIT):
    """Paired comparison of per-trial test log scores (complex minus simple), fixed before any analysis."""
    diffs = [y - x for x, y in zip(simple, complex_)]
    n = len(diffs)
    mean = total(diffs) / n
    var = 0.0
    for d in diffs:
        var += (d - mean) * (d - mean)
    se = math.sqrt(var / (n - 1) / n) if n > 1 else float("inf")
    if n_train < MIN_TRAIN or n_test < MIN_TEST:
        verdict = "INSUFFICIENT_DATA"
    elif se == 0:
        verdict = "NOT_DISTINGUISHABLE"
    elif mean > delta and mean / se > z:
        verdict = b
    elif mean < -delta and -mean / se > z:
        verdict = a
    else:
        verdict = "NOT_DISTINGUISHABLE"
    return {"mean_difference": mean, "standard_error": se, "verdict": verdict}


# ----------------------------------------------------------------------------------------------------- M3: blocks
def block_series(kind, v0, v1, a, ter, blocks, block_trials, seed, change_block=None, dt=0.005, t_max=2.5):
    """Drift per block: stable v0; gradual v0 -> v1 linearly; regime v0 before change_block and v1 from it."""
    lo, hi = LIMITS["blocks"]
    if not lo <= blocks <= hi:
        raise ValueError(f"blocks must be in [{lo}, {hi}]")
    lo, hi = LIMITS["block_trials"]
    if not lo <= block_trials <= hi:
        raise ValueError(f"block_trials must be in [{lo}, {hi}]")
    check_numerics(dt, t_max)
    rng = Rng(seed)
    nmax, sq = int(round(t_max / dt)), math.sqrt(dt)
    drifts, ys = [], []
    for b in range(blocks):
        if kind == "stable":
            v = v0
        elif kind == "gradual":
            v = v0 + (v1 - v0) * b / (blocks - 1)
        elif kind == "regime":
            v = v0 if b < change_block else v1
        else:
            raise ValueError("kind must be stable, gradual or regime")
        cor = resp = 0
        for _ in range(block_trials):
            ch, _rt = trial(rng, v, a, 0.5, ter, 0.0, dt, nmax, sq)
            if ch is not None:
                resp += 1
                cor += ch
        drifts.append(v)
        ys.append(math.log((cor + 0.5) / (resp - cor + 0.5)))
    return {"drift": drifts, "y": ys}


def forecast(rule, ys):
    """One-step forecast from past values only (Sats 6)."""
    b = len(ys)
    mean = total(ys) / b
    if rule == "stable" or b < 2:
        return mean
    if rule == "gradual":
        xm = (b - 1) / 2.0
        sxx = sxy = 0.0
        for i in range(b):
            sxx += (i - xm) * (i - xm)
            sxy += (i - xm) * (ys[i] - mean)
        return mean + sxy / sxx * (b - xm)
    if rule == "regime":
        sse1 = 0.0
        for y in ys:
            sse1 += (y - mean) * (y - mean)
        best, best_s = sse1, None
        for s in range(MIN_SEGMENT, b - MIN_SEGMENT + 1):
            m1 = total(ys[:s]) / s
            m2 = total(ys[s:]) / (b - s)
            sse = 0.0
            for y in ys[:s]:
                sse += (y - m1) * (y - m1)
            for y in ys[s:]:
                sse += (y - m2) * (y - m2)
            if sse < best:
                best, best_s = sse, s
        if best_s is not None and best <= REGIME_RATIO * sse1:
            return total(ys[best_s:]) / (b - best_s)
        return mean
    raise ValueError("unknown rule")


def compare_m3(ys, first_origin=4):
    """One-step forecasts at every origin t >= first_origin, each from y[0..t-1] only.

    M3 (regime rule) is compared with the better of the two references (stable, gradual) by a paired comparison of
    minus the squared forecast errors, with the same rule as decide(); at least MIN_ORIGINS origins are required.
    """
    origins = list(range(first_origin, len(ys)))
    sq = {}
    for rule in ("stable", "gradual", "regime"):
        sq[rule] = []
        for t in origins:
            e = forecast(rule, ys[:t]) - ys[t]
            sq[rule].append(-(e * e))
    mse = {k: -total(v) / len(v) if v else None for k, v in sq.items()}
    ref = "stable" if mse["stable"] <= mse["gradual"] else "gradual"
    enough = len(origins) >= MIN_ORIGINS
    d = decide(sq[ref], sq["regime"], MIN_TRAIN if enough else 0, MIN_TEST, ref.upper(), "M3", delta=MARGIN_M3)
    return {"mse": mse, "reference_rule": ref, "h3": d}


# ---------------------------------------------------------------------------------------------- analytic and export
def ddm_upper_probability(v, a, x0):
    """Sats 1 (sigma = 1)."""
    if v == 0:
        return x0 / a
    return (1 - math.exp(-2 * v * x0)) / (1 - math.exp(-2 * v * a))


def ddm_mean_decision_time(v, a):
    """Sats 2 (sigma = 1, start a/2)."""
    if v == 0:
        return a * a / 4
    return a / (2 * v) * math.tanh(v * a / 2)


def deterministic_crossing(v, lam, a, x0):
    """Sats 5: noise-free leaky accumulator; time to reach a, or None if it never does."""
    if lam == 0:
        return (a - x0) / v if v > 0 else None
    target = v / lam
    if target <= a:
        return None
    return math.log((target - x0) / (target - a)) / lam


def csv_text(data):
    lines = ["trial,condition,choice,rt_ms"]
    for d in data:
        ch = "" if d["choice"] is None else str(d["choice"])
        rt = "" if d["rt"] is None else str(int(math.floor(d["rt"] * 1000 + 0.5)))
        lines.append(f'{d["trial"]},{d["condition"]},{ch},{rt}')
    return "\n".join(lines) + "\n"


def data_sha256(data):
    return hashlib.sha256(csv_text(data).encode("ascii")).hexdigest()


# --------------------------------------------------------------------------------------------------------- reference
def rsum(s):
    return {c: {k: (r(v) if not isinstance(v, list) else [r(x) for x in v]) if v is not None else None
                for k, v in d.items()} for c, d in s.items()}


def rd(d):
    return {"mean_difference": r(d["mean_difference"]), "standard_error": r(d["standard_error"]), "verdict": d["verdict"]}


def rfit(m):
    p = m["params"]
    out = {"params": {"v": [r(x) for x in p["v"]], "a": r(p["a"]), "zr": r(p["zr"]), "ter": r(p["ter"]), "lam": r(p["lam"])},
           "evaluations": m["evaluations"]}
    for k in ("train_neg_log_score", "test_mean_log_score"):
        if k in m:
            out[k] = r(m[k])
    return out


RECOVERY_GRID = ({"v": [2.5, 1.0], "a": 1.5, "ter": 0.3}, {"v": [1.5, 0.5], "a": 1.0, "ter": 0.25},
                 {"v": [3.0, 1.5], "a": 2.0, "ter": 0.35})
RECOVERY_SEEDS = (1001, 1002)
M3_POWER_SEEDS = tuple(range(1, 41))
MODEL_RECOVERY = (("M1", {"v": [2.5, 1.0], "a": 1.5, "zr": 0.5, "ter": 0.3, "lam": 0.0}),
                  ("M2", {"v": [6.0, 3.0], "a": 1.0, "zr": 0.5, "ter": 0.3, "lam": 8.0}))
MODEL_RECOVERY_SEEDS = (21, 22)
MODEL_RECOVERY_N = (240, 900)


def reference():
    rng = Rng(42)
    rng_vec = [rng.u() for _ in range(5)]
    z = Rng(7)
    z_vec = [z.z() for _ in range(5)]
    conds = ["easy", "hard"]

    # Sats 1-2 against simulation for four time steps (MODEL.md, Numerics)
    conv = []
    for dt in (0.02, 0.01, 0.005, 0.0025):
        d = simulate("M1", {"v": [2.0], "a": 1.5, "zr": 0.5, "ter": 0.1}, ["c"], 2000, 11, dt, 4.0)
        s = summarise(d, ["c"])["c"]
        conv.append({"dt": dt, "p_correct": r(s["p_correct"]), "mean_dt_correct": r(s["mean_rt_correct"] - 0.1),
                     "p_omission": r(s["p_omission"])})
    analytic = {"v": 2.0, "a": 1.5, "p_correct": r(ddm_upper_probability(2.0, 1.5, 0.75)),
                "mean_decision_time": r(ddm_mean_decision_time(2.0, 1.5)), "monte_carlo_trials": 2000}

    # Sats 3: M2 with lam = 0 reproduces M1 bit for bit
    p = {"v": [2.0, 0.8], "a": 1.4, "zr": 0.5, "ter": 0.3, "lam": 0.0}
    nest = simulate("M1", p, conds, 50, 3) == simulate("M2", p, conds, 50, 3)

    # censoring: a short t_max produces omissions that stay in the data
    cens = simulate("M1", {"v": [0.2], "a": 2.5, "zr": 0.5, "ter": 0.3}, ["c"], 200, 5, 0.005, 0.5)
    censoring = {"t_max": 0.5, "omissions": sum(1 for d in cens if d["choice"] is None), "trials": len(cens)}

    # small vector for the JavaScript parity test
    sp = {"v": [1.5, 0.5], "a": 1.2, "zr": 0.5, "ter": 0.25, "lam": 2.0}
    small = simulate("M2", sp, conds, 20, 99)

    # scenarios S1, S2 and S4 (S3 and S5 are in the browser tool and in m3 below)
    s1a = simulate("M1", {"v": [2.0, 2.0], "a": 2.0, "zr": 0.5, "ter": 0.3}, conds, 200, 101)
    s1b = simulate("M1", {"v": [2.0, 2.0], "a": 0.9, "zr": 0.5, "ter": 0.3}, conds, 200, 101)
    s2a = simulate("M1", {"v": [1.2, 1.2], "a": 1.4, "zr": 0.5, "ter": 0.3}, conds, 200, 202)
    s2b = simulate("M2", {"v": [1.8, 1.8], "a": 1.4, "zr": 0.5, "ter": 0.3, "lam": 1.0}, conds, 200, 202)
    scen = {"S1_same_process_different_parameters": {"cautious": rsum(summarise(s1a, conds)), "fast": rsum(summarise(s1b, conds))},
            "S2_different_models_similar_data": {"m1": rsum(summarise(s2a, conds)), "m2": rsum(summarise(s2b, conds))}}

    # a complete small comparison for the JavaScript parity test (small budget; not a scientific result)
    pc_data = simulate("M1", dict(RECOVERY_GRID[0], zr=0.5), conds, 60, 4242)
    pc = compare(pc_data, conds, fit_seed=5, eval_seed=6, budget=8, sims=60, eval_sims=200)
    parity_compare = {"data_seed": 4242, "n_per_condition": 60, "fit_seed": 5, "eval_seed": 6, "budget": 8, "sims": 60,
                      "eval_sims": 200, "m0": {"test_mean_log_score": r(pc["m0"]["test_mean_log_score"])},
                      "m1": rfit(pc["m1"]), "m2": rfit(pc["m2"]), "h1": rd(pc["h1"]), "h2": rd(pc["h2"])}

    # M3: stable, gradual drift and one regime switch over 30 blocks of 80 trials
    m3 = {}
    for kind, kw in (("stable", {}), ("gradual", {}), ("regime", {"change_block": 15})):
        bs = block_series(kind, 2.0, 0.4, 1.5, 0.3, 30, 80, 300, **kw)
        c = compare_m3(bs["y"])
        m3[kind] = {"drift": [r(x) for x in bs["drift"]], "y": [r(x) for x in bs["y"]],
                    "mse": {k: r(v) for k, v in c["mse"].items()}, "reference_rule": c["reference_rule"], "h3": rd(c["h3"])}

    return {
        "label": LABEL, "model_version": VERSION, "schema": SCHEMA, "data_type": "SYNTHETIC",
        "decision": "FSRI-B33", "module_id": "FSRI-LAB-BRAINSHIFT", "tool_id": "FSRI-TOOL-BRAINSHIFT",
        "constants": {"quantiles": list(QUANTILES), "delta": DELTA, "z_crit": Z_CRIT, "margin_m3": MARGIN_M3,
                      "min_train": MIN_TRAIN, "min_test": MIN_TEST, "min_origins": MIN_ORIGINS,
                      "regime_ratio": REGIME_RATIO, "rng": "mulberry32",
                      "increment": "(u1+u2+u3+u4-2)*sqrt(3)", "sigma": 1.0, "dt": 0.005, "t_max": 2.5,
                      "fit_budget": 60, "lam_grid": list(LAM_GRID), "fit_sims": 500, "eval_sims": 2000},
        "rng_vector": {"seed": 42, "u": [r(x) for x in rng_vec]},
        "z_vector": {"seed": 7, "z": [r(x) for x in z_vec]},
        "small_simulation": {"model": "M2", "params": sp, "conditions": conds, "n_per_condition": 20, "seed": 99,
                             "trials": [{"trial": d["trial"], "condition": d["condition"], "choice": d["choice"], "rt": r(d["rt"])} for d in small],
                             "csv_sha256": data_sha256(small)},
        "analytic": analytic, "time_step": conv, "nesting_bit_identical": nest, "censoring": censoring,
        "scenarios": scen,
        "parity_compare": parity_compare,
        "m3": m3,
    }


def recovery():
    """Parameter and model recovery (slow: several minutes in Python). Written to recovery_results.json."""
    conds = ["easy", "hard"]
    # parameter recovery (M1): three generating points, two seeds each, 200 trials per condition
    recovery = []
    for g in RECOVERY_GRID:
        for seed in RECOVERY_SEEDS:
            data = simulate("M1", dict(g, zr=0.5), conds, 200, seed)
            recovery.append({"true": g, "seed": seed, "fit": rfit(fit("M1", data, conds, fit_seed=777))})
    few = simulate("M1", dict(RECOVERY_GRID[0], zr=0.5), conds, 20, 1003)
    few_fit = rfit(fit("M1", few, conds, fit_seed=777))

    # model recovery: generate from M1 and from M2, fit both on training trials, decide on held-out trials
    confusion = {str(n): {"M1": {}, "M2": {}} for n in MODEL_RECOVERY_N}
    runs = []
    for n in MODEL_RECOVERY_N:
        for gen_model, gen in MODEL_RECOVERY:
            for seed in MODEL_RECOVERY_SEEDS:
                data = simulate(gen_model, gen, conds, n, seed)
                c = compare(data, conds, fit_seed=555, eval_seed=556)
                v = c["h2"]["verdict"]
                # optimisation check: the generating parameters scored like a fitted model on the training trials
                train = data[:(n * 2 // 3) * len(conds)]
                edges = bin_edges(train, conds)
                true_score = neg_log_score(train, bin_probs(simulate(gen_model, gen, conds, 500, 555), conds, edges), edges)
                best_fit = min(c["m1"]["train_neg_log_score"], c["m2"]["train_neg_log_score"])
                confusion[str(n)][gen_model][v] = confusion[str(n)][gen_model].get(v, 0) + 1
                runs.append({"generator": gen_model, "n_per_condition": n, "seed": seed, "h1": rd(c["h1"]), "h2": rd(c["h2"]),
                             "m0": {"test_mean_log_score": r(c["m0"]["test_mean_log_score"])},
                             "m1": rfit(c["m1"]), "m2": rfit(c["m2"]),
                             "generating_params_train_neg_log_score": r(true_score),
                             "optimisation_shortfall": r(best_fit - true_score)})
    short = compare(simulate("M2", MODEL_RECOVERY[1][1], conds, 30, 23), conds, fit_seed=555, eval_seed=556, budget=20)

    # M3 power: the same block design as the reference results, 40 seeds per generated series
    m3_power = {}
    for kind in ("stable", "gradual", "regime"):
        counts = {}
        for seed in M3_POWER_SEEDS:
            bs = block_series(kind, 2.0, 0.4, 1.5, 0.3, 30, 80, seed, change_block=15 if kind == "regime" else None)
            v = compare_m3(bs["y"])["h3"]["verdict"]
            counts[v] = counts.get(v, 0) + 1
        m3_power[kind] = {k: counts[k] for k in sorted(counts)}

    return {"label": LABEL, "model_version": VERSION, "data_type": "SYNTHETIC", "decision": "FSRI-B33",
            "settings": {"n_per_condition": 200, "fit_budget": 60, "fit_sims": 500, "eval_sims": 2000,
                         "model_recovery_n_per_condition": list(MODEL_RECOVERY_N), "lam_grid": list(LAM_GRID)},
            "parameter_recovery": recovery, "few_trials": {"n_per_condition": 20, "fit": few_fit},
            "model_recovery": {"confusion": confusion, "runs": runs,
                               "short_data": {"n_per_condition": 30, "h1": rd(short["h1"]), "h2": rd(short["h2"])}},
            "m3_power": {"design": {"v0": 2.0, "v1": 0.4, "a": 1.5, "ter": 0.3, "blocks": 30, "block_trials": 80,
                                    "change_block": 15, "seeds": [M3_POWER_SEEDS[0], M3_POWER_SEEDS[-1]]},
                         "verdicts": m3_power}}


# Verdict rates (FSRI-B34 follow-up): how often the fixed decision rule gives each verdict for H2 when the data
# come from a known model, with the tool's own settings (200 trials per condition, fit seed 555, eval seed 556).
RATE_SCENARIOS = (
    ("s1_cautious", "M1", {"v": [2.0, 2.0], "a": 2.0, "zr": 0.5, "ter": 0.3, "lam": 0.0}),
    ("s1_fast", "M1", {"v": [2.0, 2.0], "a": 0.9, "zr": 0.5, "ter": 0.3, "lam": 0.0}),
    ("s3_accuracy", "M1", {"v": [2.5, 1.0], "a": 1.8, "zr": 0.5, "ter": 0.3, "lam": 0.0}),
    ("s2_m1", "M1", {"v": [1.2, 1.2], "a": 1.4, "zr": 0.5, "ter": 0.3, "lam": 0.0}),
    ("s2_m2", "M2", {"v": [1.8, 1.8], "a": 1.4, "zr": 0.5, "ter": 0.3, "lam": 1.0}),
    ("leak_strong", "M2", {"v": [6.0, 3.0], "a": 1.0, "zr": 0.5, "ter": 0.3, "lam": 8.0}),
)
RATE_SEEDS = tuple(range(1, 41))
RATE_N = 200


def _rate_job(job):
    name, gen_model, gen, seed = job
    conds = ["easy", "hard"]
    c = compare(simulate(gen_model, gen, conds, RATE_N, seed), conds, fit_seed=555, eval_seed=556)
    return name, c["h2"]["verdict"]


def verdict_rates(workers=None):
    """H2 verdicts for 40 seeds per scenario. Deterministic: the jobs are independent and the counts do not
    depend on the order in which parallel workers finish."""
    jobs = [(name, m, g, seed) for name, m, g in RATE_SCENARIOS for seed in RATE_SEEDS]
    if workers == 1:
        results = [_rate_job(j) for j in jobs]
    else:
        from multiprocessing import Pool
        with Pool(workers) as pool:
            results = pool.map(_rate_job, jobs)
    counts = {name: {} for name, _, _ in RATE_SCENARIOS}
    for name, v in results:
        counts[name][v] = counts[name].get(v, 0) + 1
    return {"label": LABEL, "model_version": VERSION, "data_type": "SYNTHETIC", "decision": "FSRI-B34",
            "settings": {"n_per_condition": RATE_N, "seeds": [RATE_SEEDS[0], RATE_SEEDS[-1]], "fit_seed": 555,
                         "eval_seed": 556, "fit_budget": 60, "fit_sims": 500, "eval_sims": 2000,
                         "delta": DELTA, "z_crit": Z_CRIT},
            "scenarios": [{"scenario": name, "generator": m, "params": g,
                           "h2_verdicts": {k: counts[name][k] for k in sorted(counts[name])}}
                          for name, m, g in RATE_SCENARIOS]}


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


if __name__ == "__main__":
    if "--rates" in sys.argv:
        out, text = HERE / "verdict_rates.json", dump(verdict_rates())
    elif "--recovery" in sys.argv:
        out, text = HERE / "recovery_results.json", dump(recovery())
    else:
        out, text = HERE / "reference_results.json", dump(reference())
    if "--check" in sys.argv:
        if out.read_text(encoding="utf-8") != text:
            print(f"{out.name} is out of date")
            sys.exit(1)
        print(f"{out.name} is current")
    else:
        out.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {out}")
