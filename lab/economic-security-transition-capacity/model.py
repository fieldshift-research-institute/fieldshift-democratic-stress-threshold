"""Economic Security & Transition Capacity: reference implementation, model version 0.1.0 (FSRI-B45).

Three models, documented in MODEL.md (Definition, Proposition, Proof), and the synthetic test suite:

  M1  policy engine and economic margins: benefit days, level by day, monthly gross benefit, buffer path. Purely
      mechanical; no behaviour.
  M2  labour market transitions: a monthly, duration-structured Markov chain with competing exits.
  M3  incentive and capacity channels: a logistic demonstration specification, with the change in the linear
      predictor split into an incentive channel and a capacity channel.

Everything is synthetic. Nothing here is an estimate for Sweden or for anyone, and M1 is not a benefit calculator.
The browser implementation (website/assets/lab-icd-model.js) must reproduce reference_results.json; the random
numbers come from the same 32-bit generator (mulberry32) in both languages so that synthetic data are identical.

    python -I lab/economic-security-transition-capacity/model.py            # writes reference_results.json
    python -I lab/economic-security-transition-capacity/model.py --check    # exit 1 if it differs
"""
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODEL_VERSION = "0.1.0"
MASK = 0xFFFFFFFF


# ---------------------------------------------------------------- random numbers (identical in JS)
def _imul(a, b):
    return (a * b) & MASK


class Rng:
    """mulberry32: a 32-bit generator with a published, tiny state. Not for cryptography."""

    def __init__(self, seed):
        self.a = seed & MASK
        self.spare = None

    def uniform(self):
        self.a = (self.a + 0x6D2B79F5) & MASK
        a = self.a
        t = _imul(a ^ (a >> 15), a | 1)
        t = ((t + _imul(t ^ (t >> 7), t | 61)) & MASK) ^ t
        return ((t ^ (t >> 14)) & MASK) / 4294967296.0

    def normal(self):
        """Box-Muller; both values of a pair are used, in the same order as the JS version."""
        if self.spare is not None:
            z, self.spare = self.spare, None
            return z
        u1 = 1.0 - self.uniform()
        u2 = self.uniform()
        r = math.sqrt(-2.0 * math.log(u1))
        self.spare = r * math.sin(2.0 * math.pi * u2)
        return r * math.cos(2.0 * math.pi * u2)


def logistic(x):
    if x >= 0:
        return 1.0 / (1.0 + math.exp(-x))
    e = math.exp(x)
    return e / (1.0 + e)


# ---------------------------------------------------------------- M1: policy engine and margins
def load_policy(pid):
    name = {"SE-UI-2025-10": "se-ui-2025-10.json", "HYPOTHETICAL-NO-STEP-DOWN": "hypothetical-no-step-down.json"}[pid]
    return json.loads((HERE / "policy" / name).read_text(encoding="utf-8"))


def benefit_days(rules, qualifying_months, total_income, consecutive_months):
    """Definition 1.1. Days of the benefit period; 0 means not eligible. Missing input gives None, never 0."""
    if None in (qualifying_months, total_income, consecutive_months):
        return None
    ic = rules["income_condition"]
    if total_income >= ic["total_min_sek"] and qualifying_months >= ic["min_qualifying_months"]:
        for row in rules["period_days"]:
            if qualifying_months >= row["min_months"]:
                return row["days"]
    if consecutive_months >= rules["alternative_rule"]["consecutive_months"]:
        return rules["alternative_rule"]["days"]
    return 0


def level_pct(rules, membership, day):
    """Definition 1.2. Percent of the monthly base paid on benefit day `day` (1-based)."""
    pct = rules["levels_pct"][membership]
    for s in rules["step_downs"]:
        if day > s["after_days"]:
            pct -= s["minus_pct_points"]
    return pct


def monthly_base(rules, total_income):
    """Definition 1.3. One twelfth of the income in the reference period, capped."""
    if total_income is None:
        return None
    base = total_income / rules["reference_period_months"]
    cap = rules["monthly_base_cap_sek"]
    return min(base, cap) if cap is not None else base


def margin_path(rules, p):
    """Definition 1.4. Month-by-month gross and net benefit, margin and buffer, for `p["horizon"]` months.
    Assumes full unemployment with benefit on every payable day (22 days a month) and no work income.
    net = gross * net_share is an assumption, not a tax calculation."""
    days = benefit_days(rules, p["qualifying_months"], p["total_income"], p["consecutive_months"])
    base = monthly_base(rules, p["total_income"])
    dpm = rules["days_per_month"]
    out, buffer, exhausted = [], float(p["buffer"]), None
    for m in range(1, p["horizon"] + 1):
        gross = 0.0
        for day in range((m - 1) * dpm + 1, m * dpm + 1):
            if days and day <= days:
                gross += base * level_pct(rules, p["membership"], day) / 100.0 / dpm
        net = gross * p["net_share"]
        margin = net - p["expenses"] - p["search_costs"]
        buffer += margin
        if exhausted is None and buffer < 0:
            exhausted = m
        out.append({"month": m, "gross": gross, "net": net, "margin": margin, "buffer": buffer})
    return {"days": days, "base": base, "months": out, "buffer_exhausted_month": exhausted}


# ---------------------------------------------------------------- M2: transitions
STATES = ("E", "T", "K", "A", "X")  # employment, temporary employment, education/training, alternative support, exit


def exit_probs(p, d, inc, cap):
    """Definition 2.1. Probabilities of leaving unemployment at duration month d (0-based) to each state in STATES,
    multinomial logit with 'stay' as reference. inc and cap are the incentive and capacity signals in [0, 1]."""
    eta = []
    for j in STATES:
        e = p["a"][j] + p["delta"][j] * d / 12.0
        if j in ("E", "T"):
            e += p["beta_I"] * inc + p["beta_C"] * cap
        eta.append(e)
    m = max(0.0, max(eta))
    w = [math.exp(x - m) for x in eta]
    den = math.exp(-m) + sum(w)
    return [x / den for x in w]


def signals(rules, p, months):
    """Incentive and capacity signals per duration month, from M1: incentive = 1 - replacement rate, capacity =
    buffer in months of expenses / buffer_scale, both clipped to [0, 1]."""
    path = margin_path(rules, dict(p, horizon=months))
    prior = p["total_income"] / 12.0 if p["total_income"] else None
    inc, cap = [], []
    for row in path["months"]:
        r = row["gross"] / prior if prior else 0.0
        inc.append(min(1.0, max(0.0, 1.0 - r)))
        months_left = max(0.0, row["buffer"]) / p["expenses"] if p["expenses"] > 0 else 1.0
        cap.append(min(1.0, max(0.0, months_left / p["buffer_scale"])))
    return inc, cap


def transitions(rules, p, horizon):
    """Definition 2.2. Population shares over `horizon` months for a cohort entering unemployment at month 0.
    Unemployment is split by duration month 0..D-1; D-1 collects longer durations."""
    D = p["max_duration"]
    inc, cap = signals(rules, p, D)
    u = [0.0] * D
    u[0] = 1.0
    s = {j: 0.0 for j in STATES}
    rows, recurrent, first_exit = [], 0.0, {j: 0.0 for j in STATES}
    still_first = 1.0  # probability mass that has not left unemployment yet (first spell)
    for t in range(horizon + 1):
        rows.append({"t": t, "U": sum(u), **{j: s[j] for j in STATES}, "recurrent": recurrent,
                     "first_spell_survival": still_first, **{f"cif_{j}": first_exit[j] for j in STATES}})
        nu = [0.0] * D
        ns = {j: 0.0 for j in STATES}
        # first spell: those who have not left unemployment yet are at duration min(t, D-1)
        dt = min(t, D - 1)
        pf = exit_probs(p, dt, inc[dt], cap[dt])
        for j, x in zip(STATES, pf):
            first_exit[j] += still_first * x
        still_first *= 1.0 - sum(pf)
        for d in range(D):
            if u[d] == 0.0:
                continue
            pr = exit_probs(p, d, inc[d], cap[d])
            for j, x in zip(STATES, pr):
                ns[j] += u[d] * x
            nu[min(d + 1, D - 1)] += u[d] * (1.0 - sum(pr))
        back = s["E"] * p["sep_E"] + s["T"] * p["sep_T"] + s["K"] * p["end_K"] + s["A"] * p["back_A"]
        recurrent += s["E"] * p["sep_E"] + s["T"] * p["sep_T"]
        ns["E"] += s["E"] * (1 - p["sep_E"]) + s["T"] * p["perm_T"]
        ns["T"] += s["T"] * (1 - p["sep_T"] - p["perm_T"])
        ns["K"] += s["K"] * (1 - p["end_K"] - p["to_E_K"])
        ns["E"] += s["K"] * p["to_E_K"]
        ns["A"] += s["A"] * (1 - p["back_A"])
        ns["X"] += s["X"]
        nu[0] += back
        u, s = nu, ns
    return rows


# ---------------------------------------------------------------- M3: incentive and capacity channels
def channels(q):
    """Definition 3.1 and Proposition 3.2. Probability of a transition and the split of its change when a policy
    moves I by dI and C by dC. Linear predictor eta = alpha + bI*I + bC*C + bO*O + bM*M."""
    eta0 = q["alpha"] + q["bI"] * q["I"] + q["bC"] * q["C"] + q["bO"] * q["O"] + q["bM"] * q["M"]
    eta1 = eta0 + q["bI"] * q["dI"] + q["bC"] * q["dC"]
    p0, p1 = logistic(eta0), logistic(eta1)
    slope = p0 * (1 - p0)
    return {"p0": p0, "p1": p1, "total": p1 - p0,
            "incentive_linear": q["bI"] * q["dI"], "capacity_linear": q["bC"] * q["dC"],
            "incentive_marginal": slope * q["bI"] * q["dI"], "capacity_marginal": slope * q["bC"] * q["dC"],
            "divergence": q["dI"] > 0 and q["dC"] < 0}


# ---------------------------------------------------------------- estimation (logistic regression, IRLS)
def _solve(a, b):
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for c in range(n):
        piv = max(range(c, n), key=lambda r: abs(m[r][c]))
        if abs(m[piv][c]) < 1e-300:
            raise ArithmeticError("singular")
        m[c], m[piv] = m[piv], m[c]
        for r in range(n):
            if r != c:
                f = m[r][c] / m[c][c]
                for k in range(c, n + 1):
                    m[r][k] -= f * m[c][k]
    return [m[i][n] / m[i][i] for i in range(n)]


def _inverse(a):
    n = len(a)
    cols = [_solve(a, [1.0 if i == j else 0.0 for i in range(n)]) for j in range(n)]
    return [[cols[j][i] for j in range(n)] for i in range(n)]


def fit_logit(X, y, iters=50, tol=1e-10):
    """Maximum likelihood by Newton-Raphson. X rows include the intercept. Returns coefficients, standard errors,
    convergence flag and iterations."""
    k = len(X[0])
    b = [0.0] * k
    converged = False
    it = 0
    for it in range(1, iters + 1):
        g = [0.0] * k
        h = [[0.0] * k for _ in range(k)]
        for xi, yi in zip(X, y):
            eta = sum(bj * xj for bj, xj in zip(b, xi))
            pi = logistic(eta)
            w = pi * (1 - pi)
            r = yi - pi
            for a_ in range(k):
                g[a_] += xi[a_] * r
                xa = xi[a_] * w
                for c in range(a_, k):
                    h[a_][c] += xa * xi[c]
        for a_ in range(k):
            for c in range(a_):
                h[a_][c] = h[c][a_]
        step = _solve(h, g)
        b = [bj + sj for bj, sj in zip(b, step)]
        if max(abs(s) for s in step) < tol:
            converged = True
            break
    # standard errors at the final estimate
    h = [[0.0] * k for _ in range(k)]
    for xi in X:
        pi = logistic(sum(bj * xj for bj, xj in zip(b, xi)))
        w = pi * (1 - pi)
        for a_ in range(k):
            for c in range(k):
                h[a_][c] += xi[a_] * w * xi[c]
    cov = _inverse(h)
    se = [math.sqrt(max(cov[i][i], 0.0)) for i in range(k)]
    return {"b": b, "se": se, "converged": converged, "iterations": it}


def log_loss(X, y, b):
    s = 0.0
    for xi, yi in zip(X, y):
        pi = min(1 - 1e-12, max(1e-12, logistic(sum(bj * xj for bj, xj in zip(b, xi)))))
        s -= yi * math.log(pi) + (1 - yi) * math.log(1 - pi)
    return s / len(y)


Z95 = 1.959963984540054


def ci_covers(est, se, value):
    return est - Z95 * se <= value <= est + Z95 * se


def significant(est, se):
    return abs(est) > Z95 * se


# ---------------------------------------------------------------- synthetic data
def simulate(rng, n, g):
    """Data-generating process of the falsification tests and parameter recovery (MODEL.md, section 4).
    P exposure (0/1), I = gI*P + e, C = -gC*P + rhoCO*O + e, O demand, Y ~ Bernoulli(logistic(...)).
    The observed capacity is C + measurement error with sd g['me']."""
    rows = []
    for _ in range(n):
        P = 1.0 if rng.uniform() < 0.5 else 0.0
        grp = 1.0 if rng.uniform() < 0.5 else 0.0
        O = rng.normal()
        I = g["gI"] * P + g["sd"] * rng.normal()
        C = -g["gC"] * P + g["rhoCO"] * O + g["sd"] * rng.normal()
        Cobs = C + g["me"] * rng.normal()
        het = g["het"] * (1.0 if grp == 0.0 else -1.0) * P
        eta = g["alpha"] + g["bI"] * I + g["bC"] * C + g["bO"] * O + het
        Y = 1.0 if rng.uniform() < logistic(eta) else 0.0
        rows.append({"P": P, "G": grp, "O": O, "I": I, "C": Cobs, "Y": Y})
    return rows


BASE_DGP = {"alpha": -0.4, "bI": 0.0, "bC": 0.0, "bO": 0.6, "gI": 1.0, "gC": 1.0, "rhoCO": 0.0, "sd": 1.0, "me": 0.0,
            "het": 0.0}


def design(rows, cols):
    return [[1.0] + [r[c] for c in cols] for r in rows], [r["Y"] for r in rows]


def _rate(flags):
    return sum(1 for f in flags if f) / len(flags)


def mechanism_test(seed, reps, n, dgp, check):
    """Run `reps` synthetic data sets and return the share of data sets for which `check(fit)` is true."""
    rng = Rng(seed)
    flags, conv = [], 0
    for _ in range(reps):
        rows = simulate(rng, n, dgp)
        X, y = design(rows, ("I", "C", "O"))
        f = fit_logit(X, y)
        conv += f["converged"]
        Xp, yp = design(rows, ("P", "O"))
        ft = fit_logit(Xp, yp)
        flags.append(check(f, ft))
    return {"share": _rate(flags), "converged": conv / reps}


def falsification_suite(seed=20261212, reps=40, n=800):
    """Tests A to J of the order (section 26), synthetic. Each returns expected, actual and status. Test I needs
    the democratic capacity model, which waits for an owner decision (FSRI-B45 (3))."""
    d = dict(BASE_DGP)
    out = []

    def add(tid, name, expected, actual, ok, params):
        out.append({"id": tid, "name": name, "expected": expected, "actual": actual,
                    "status": "PASS" if ok else "FAIL", "params": params, "seed": seed, "reps": reps, "n": n})

    # A: incentive only. Capacity coefficient falsely significant in at most 15 percent of data sets.
    a = mechanism_test(seed + 1, reps, n, dict(d, bI=0.8), lambda f, ft: significant(f["b"][2], f["se"][2]))
    add("A", "incentive_only", "false capacity findings <= 0.15", a["share"], a["share"] <= 0.15, {"bI": 0.8, "bC": 0.0})
    # B: capacity only.
    b = mechanism_test(seed + 2, reps, n, dict(d, bC=0.8), lambda f, ft: significant(f["b"][1], f["se"][1]))
    add("B", "capacity_only", "false incentive findings <= 0.15", b["share"], b["share"] <= 0.15, {"bI": 0.0, "bC": 0.8})
    # C: null. Total effect of P falsely significant in at most 15 percent of data sets.
    c = mechanism_test(seed + 3, reps, n, d, lambda f, ft: significant(ft["b"][1], ft["se"][1]))
    add("C", "null_mechanism", "false total effects <= 0.15", c["share"], c["share"] <= 0.15, {"bI": 0.0, "bC": 0.0})
    # D: opposing mechanisms. Total near zero, both channels found in at least 70 percent of data sets.
    dd = mechanism_test(seed + 4, reps, n, dict(d, bI=0.8, bC=0.8),
                        lambda f, ft: significant(f["b"][1], f["se"][1]) and significant(f["b"][2], f["se"][2]))
    dt = mechanism_test(seed + 4, reps, n, dict(d, bI=0.8, bC=0.8), lambda f, ft: significant(ft["b"][1], ft["se"][1]))
    add("D", "opposing_mechanisms", "both channels found >= 0.70; total effect found <= 0.20",
        [dd["share"], dt["share"]], dd["share"] >= 0.70 and dt["share"] <= 0.20, {"bI": 0.8, "bC": 0.8, "gI": 1, "gC": 1})
    # E: common external shock in a before-after comparison. The reform has no effect; demand falls after it.
    rng = Rng(seed + 5)
    naive_flags, adj_flags = [], []
    for _ in range(reps):
        rows = []
        for t in (0.0, 1.0):
            part = simulate(rng, n // 2, dict(d, bO=0.8))
            for r in part:
                r["P"] = t
                r["O"] = r["O"] - 0.8 * t
                r["Y"] = 1.0 if rng.uniform() < logistic(d["alpha"] + 0.8 * r["O"]) else 0.0
            rows += part
        Xn, yn = design(rows, ("P",))
        Xa, ya = design(rows, ("P", "O"))
        fn, fa = fit_logit(Xn, yn), fit_logit(Xa, ya)
        naive_flags.append(significant(fn["b"][1], fn["se"][1]) and fn["b"][1] < 0)
        adj_flags.append(significant(fa["b"][1], fa["se"][1]))
    add("E", "common_external_shock", "naive before-after finds a 'reform effect' >= 0.70; adjusted <= 0.15",
        [_rate(naive_flags), _rate(adj_flags)], _rate(naive_flags) >= 0.70 and _rate(adj_flags) <= 0.15, {"shock": -0.8})
    # F: selection after 100 days. Constant individual hazards, two types: the survivors' hazard falls anyway.
    h = selection_hazards([0.25, 0.05], [0.5, 0.5], 12)
    add("F", "selection_after_day_100", "aggregate hazard falls although no individual hazard changes",
        [h[0], h[5]], h[5] < h[0] - 0.02, {"hazards": [0.25, 0.05], "weights": [0.5, 0.5]})
    # G: displacement. The step-down raises exits to other support only; benefit receipt falls, employment does not rise.
    g = displacement_check()
    add("G", "displacement", "unemployment share falls while the employment share does not rise",
        g, g["unemployed_change"] < -0.001 and g["employed_change"] <= 1e-12, {"logit_shift_A": 1.0})
    # H: heterogeneous effects of opposite sign. Aggregate rarely significant; subgroups found with opposite signs.
    rng = Rng(seed + 8)
    agg_flags, sub_flags = [], []
    for _ in range(reps):
        rows = simulate(rng, n, dict(d, het=0.8))
        Xp, yp = design(rows, ("P",))
        fa = fit_logit(Xp, yp)
        agg_flags.append(significant(fa["b"][1], fa["se"][1]))
        g0 = [r for r in rows if r["G"] == 0.0]
        g1 = [r for r in rows if r["G"] == 1.0]
        f0, f1 = fit_logit(*design(g0, ("P",))), fit_logit(*design(g1, ("P",)))
        sub_flags.append(f0["b"][1] > 0 and f1["b"][1] < 0 and significant(f0["b"][1], f0["se"][1])
                         and significant(f1["b"][1], f1["se"][1]))
    add("H", "heterogeneous_effects", "aggregate found <= 0.20; both subgroups found with opposite signs >= 0.70",
        [_rate(agg_flags), _rate(sub_flags)], _rate(agg_flags) <= 0.20 and _rate(sub_flags) >= 0.70, {"het": 0.8})
    out.append({"id": "I", "name": "democratic_mobilization", "expected": None, "actual": None, "status": "NOT_APPLICABLE",
                "params": {}, "seed": None, "reps": 0, "n": 0,
                "reason": "The democratic capacity model waits for an owner decision (FSRI-B45 (3))."})
    # J: absorption failure. Y depends on I and demand only; C is correlated with demand but has no effect of its own.
    rng = Rng(seed + 10)
    gains, cflags = [], []
    for _ in range(reps):
        train = simulate(rng, n, dict(d, bI=0.8, rhoCO=0.6))
        test = simulate(rng, n, dict(d, bI=0.8, rhoCO=0.6))
        f0 = fit_logit(*design(train, ("I", "O")))
        f3 = fit_logit(*design(train, ("I", "O", "C")))
        gains.append(log_loss(*design(test, ("I", "O")), f0["b"]) - log_loss(*design(test, ("I", "O", "C")), f3["b"]))
        cflags.append(significant(f3["b"][3], f3["se"][3]))
    mean_gain = sum(gains) / len(gains)
    add("J", "absorption_failure", "mean out-of-sample log-loss gain of adding C < 0.005; C found <= 0.15",
        [mean_gain, _rate(cflags)], mean_gain < 0.005 and _rate(cflags) <= 0.15, {"bI": 0.8, "bC": 0.0, "rhoCO": 0.6})
    return out


def selection_hazards(hazards, weights, months):
    """Proposition 2.4. Aggregate exit hazard among those still unemployed, for a mixture of constant hazards."""
    out = []
    for t in range(months):
        surv = [w * (1 - h) ** t for h, w in zip(hazards, weights)]
        out.append(sum(s * h for s, h in zip(surv, hazards)) / sum(surv))
    return out


def displacement_check():
    """Test G with M2: raise exits to alternative support only (logit of A + 1.0). Reports the change in the
    unemployment share and in the employment share (E + T) after 12 months. Leaving benefit is not employment."""
    rules = load_policy("SE-UI-2025-10")
    p = dict(DEFAULT_PROFILE)
    base = transitions(rules, p, 12)[-1]
    q = dict(p, a=dict(p["a"], A=p["a"]["A"] + 1.0))
    alt = transitions(rules, q, 12)[-1]
    return {"unemployed_change": alt["U"] - base["U"], "employed_change": (alt["E"] + alt["T"]) - (base["E"] + base["T"])}


# ---------------------------------------------------------------- parameter recovery (order section 27)
RECOVERY_SCENARIOS = (
    {"id": "N500-bC0", "n": 500, "bC": 0.0, "me": 0.0},
    {"id": "N500-bC05", "n": 500, "bC": 0.5, "me": 0.0},
    {"id": "N2000-bC0", "n": 2000, "bC": 0.0, "me": 0.0},
    {"id": "N2000-bC05", "n": 2000, "bC": 0.5, "me": 0.0},
    {"id": "N2000-bC05-me05", "n": 2000, "bC": 0.5, "me": 0.5},
)
# Fixed before the final run (MODEL.md, section 5). Applies to scenarios without measurement error and n = 2000.
ACCEPTANCE = {"abs_bias_max": 0.05, "rmse_max": 0.12, "coverage_min": 0.88, "coverage_max": 0.99,
              "type1_max": 0.10, "power_min": 0.80}


def parameter_recovery(seed=7, reps=100, scenarios=RECOVERY_SCENARIOS):
    out = []
    for k, sc in enumerate(scenarios):
        rng = Rng(seed + 101 * k)
        dgp = dict(BASE_DGP, bI=0.6, bC=sc["bC"], me=sc["me"])
        ests, covers, rejects, conv = [], [], [], 0
        for _ in range(reps):
            rows = simulate(rng, sc["n"], dgp)
            f = fit_logit(*design(rows, ("I", "C", "O")))
            conv += f["converged"]
            est, se = f["b"][2], f["se"][2]
            ests.append(est)
            covers.append(ci_covers(est, se, sc["bC"]))
            rejects.append(significant(est, se))
        bias = sum(e - sc["bC"] for e in ests) / reps
        rmse = math.sqrt(sum((e - sc["bC"]) ** 2 for e in ests) / reps)
        row = dict(sc, reps=reps, seed=seed + 101 * k, true_bC=sc["bC"], bias=bias, rmse=rmse, coverage=_rate(covers),
                   rejection_rate=_rate(rejects), converged=conv / reps)
        if sc["me"] > 0:
            row["status"] = "LIMITATION_SHOWN" if abs(bias) > ACCEPTANCE["abs_bias_max"] else "PASS"
        elif sc["n"] < 2000:
            row["status"] = "INFORMATION"
        else:
            ok = abs(bias) <= ACCEPTANCE["abs_bias_max"] and rmse <= ACCEPTANCE["rmse_max"] and \
                ACCEPTANCE["coverage_min"] <= row["coverage"] <= ACCEPTANCE["coverage_max"]
            ok = ok and (row["rejection_rate"] <= ACCEPTANCE["type1_max"] if sc["bC"] == 0 else row["rejection_rate"] >= ACCEPTANCE["power_min"])
            row["status"] = "PASS" if ok else "FAIL"
        out.append(row)
    return out


# ---------------------------------------------------------------- defaults and reference results
DEFAULT_MARGIN = {"qualifying_months": 12, "total_income": 360000, "consecutive_months": 12, "membership": "MEMBER_12",
                  "net_share": 0.75, "expenses": 16000, "search_costs": 800, "buffer": 30000, "horizon": 18}
DEFAULT_PROFILE = dict(DEFAULT_MARGIN, buffer_scale=6.0, max_duration=24,
                       a={"E": -2.6, "T": -3.2, "K": -4.0, "A": -4.6, "X": -5.0},
                       delta={"E": -0.4, "T": -0.2, "K": 0.0, "A": 0.4, "X": 0.4},
                       beta_I=0.8, beta_C=0.8, sep_E=0.01, sep_T=0.08, perm_T=0.03, end_K=0.08, to_E_K=0.05,
                       back_A=0.03)
DEFAULT_CHANNELS = {"alpha": -0.5, "bI": 0.8, "bC": 0.8, "bO": 0.6, "bM": 0.4, "I": 0.3, "C": 0.6, "O": 0.0, "M": 0.0,
                    "dI": 0.2, "dC": -0.2}


def boundary_cases():
    r = load_policy("SE-UI-2025-10")
    days = {f"months_{m}": benefit_days(r, m, 132000, m) for m in (3, 4, 7, 8, 10, 11, 12)}
    days["alt_rule_4_consecutive_low_total"] = benefit_days(r, 4, 60000, 4)
    days["not_eligible"] = benefit_days(r, 3, 60000, 3)
    days["missing"] = benefit_days(r, None, 132000, 12)
    levels = {f"day_{d}": level_pct(r, "MEMBER_12", d) for d in (1, 100, 101, 200, 201, 300)}
    levels.update({f"member6_day_{d}": level_pct(r, "MEMBER_6", d) for d in (1, 101, 201)})
    caps = {f"income_{i}": monthly_base(r, i) for i in (120000, 408000, 600000)}
    return {"days": days, "levels": levels, "monthly_base": caps}


def reference_results():
    r = load_policy("SE-UI-2025-10")
    h = load_policy("HYPOTHETICAL-NO-STEP-DOWN")
    m1 = margin_path(r, DEFAULT_MARGIN)
    m1h = margin_path(h, DEFAULT_MARGIN)
    m2 = transitions(r, DEFAULT_PROFILE, 36)
    m2h = transitions(h, DEFAULT_PROFILE, 36)
    rng = Rng(12345)
    return {
        "model_version": MODEL_VERSION,
        "rng_first_five": [rng.uniform() for _ in range(5)],
        "rng_normals": _normals(99, 4),
        "boundary": boundary_cases(),
        "margins": {"SE-UI-2025-10": m1, "HYPOTHETICAL-NO-STEP-DOWN": m1h},
        "transitions": {"SE-UI-2025-10": [m2[t] for t in (0, 3, 6, 12, 24, 36)],
                        "HYPOTHETICAL-NO-STEP-DOWN": [m2h[t] for t in (0, 3, 6, 12, 24, 36)]},
        "channels": channels(DEFAULT_CHANNELS),
        "selection_hazards": selection_hazards([0.25, 0.05], [0.5, 0.5], 12),
        "falsification": falsification_suite(),
        "parameter_recovery": parameter_recovery(),
        "acceptance": ACCEPTANCE,
    }


def _normals(seed, k):
    g = Rng(seed)
    return [g.normal() for _ in range(k)]


def _close(a, b, tol=1e-9):
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_close(a[k], b[k], tol) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_close(x, y, tol) for x, y in zip(a, b))
    if isinstance(a, float) or isinstance(b, float):
        return isinstance(a, (int, float)) and isinstance(b, (int, float)) and abs(a - b) <= tol * max(1.0, abs(a), abs(b))
    return a == b


if __name__ == "__main__":
    target = HERE / "reference_results.json"
    res = json.loads(json.dumps(reference_results()))
    if "--check" in sys.argv:
        old = json.loads(target.read_text(encoding="utf-8"))
        if not _close(res, old):
            print("reference_results.json differs from the model")
            sys.exit(1)
        print("reference results reproduced")
    else:
        target.write_text(json.dumps(res, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print("wrote", target.name)
