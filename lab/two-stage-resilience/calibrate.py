"""FSRI-DEM-004 calibration (PREREGISTRATION.md §5, DEVIATIONS.md D1-D7). Uses 1946-2009 only.

  python -I calibrate.py --vdem V-Dem-CY-Full+Others-v16.csv --vparty vparty.csv \
      --cdrs countries_v2_1996_2025.json --rows-out <private folder>/calibration_rows.json [--write]

Writes calibration.json (aggregates only, D7) and calibration.lock next to this file with --write.
The per-country rows go to --rows-out, which must lie outside the repository: no stage-2 value of a real
country is published before the confirmatory test (§8).
Pure Python, no third-party packages.
"""
import argparse
import csv
import hashlib
import json
import math
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAST_YEAR = 2009                      # A5: nothing after 2009 is read
W = 0.263                             # A3
CAL_T0, CAL_T1, H = 1996, 2006, 3     # §5.1
SP_T0, SP_T1 = 1996, 2008             # D3
VDEM_SHA = "d65f32bacb7b358c58ca9c908424444170058fc283acb625f3a6bce74faa1994"
VPARTY_CSV_SHA = "5f15a14736aa226fab0bbd3ac63db0ea5a57fa5ef8f03f3c1e383128ce0f26b0"
VDEM_VARS = ("v2x_regime", "v2x_libdem", "v2x_jucon", "v2xlg_legcon", "v2exhoshog", "e_gdppc")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def num(s):
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


def read_vdem(path):
    """Stream the V-Dem file and keep 1946-2009 only; later rows are skipped unread (A5)."""
    out = {}
    with open(path, encoding="utf-8", newline="") as f:
        r = csv.reader(f)
        head = next(r)
        ix = {k: head.index(k) for k in ("country_text_id", "year") + VDEM_VARS}
        for row in r:
            y = int(float(row[ix["year"]]))
            if y < 1946 or y > LAST_YEAR:
                continue
            out[(row[ix["country_text_id"]], y)] = {k: num(row[ix[k]]) for k in VDEM_VARS}
    assert max(y for _, y in out) <= LAST_YEAR
    return out


def read_vparty(path):
    """Senior governing party's anti-pluralism per country and election year (D5), elections up to 2009."""
    acc = {}
    with open(path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            y = num(row["year"])
            if y is None or y > LAST_YEAR or num(row["v2pagovsup"]) != 0.0:
                continue
            v = num(row["v2xpa_antiplural"])
            if v is not None:
                acc.setdefault(row["country_text_id"], {}).setdefault(int(y), []).append(v)
    return {iso: {y: sum(v) / len(v) for y, v in d.items()} for iso, d in acc.items()}


def read_cdrs(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    out = {}
    for c in data:
        if not c["available"]:
            continue
        for y, v in c["data"].items():
            if CAL_T0 <= int(y) <= CAL_T1 and v.get("composite") is not None:
                out[(c["iso"], int(y))] = v["composite"]
    return out


def logistic(x):
    return 1 / (1 + math.exp(-x)) if x >= 0 else math.exp(x) / (1 + math.exp(x))


def logit(p):
    return math.log(p / (1 - p))


# ---------- small linear algebra ----------
def solve(A, b):
    n = len(b)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        if abs(M[p][c]) < 1e-14:
            raise ZeroDivisionError("singular")
        M[c], M[p] = M[p], M[c]
        for r in range(n):
            if r != c:
                f = M[r][c] / M[c][c]
                for k in range(c, n + 1):
                    M[r][k] -= f * M[c][k]
    return [M[i][n] / M[i][i] for i in range(n)]


def positive_definite(A):
    n = len(A)
    L = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1):
            s = A[i][j] - sum(L[i][k] * L[j][k] for k in range(j))
            if i == j:
                if s <= 0:
                    return False
                L[i][i] = math.sqrt(s)
            else:
                L[i][j] = s / L[j][j]
    return True


def num_grad_hess(f, x, h=1e-4):
    n = len(x)
    g = [0.0] * n
    H = [[0.0] * n for _ in range(n)]
    f0 = f(x)
    for i in range(n):
        xp = x[:]; xp[i] += h
        xm = x[:]; xm[i] -= h
        fp, fm = f(xp), f(xm)
        g[i] = (fp - fm) / (2 * h)
        H[i][i] = (fp - 2 * f0 + fm) / h ** 2
        for j in range(i):
            xpp = x[:]; xpp[i] += h; xpp[j] += h
            xpm = x[:]; xpm[i] += h; xpm[j] -= h
            xmp = x[:]; xmp[i] -= h; xmp[j] += h
            xmm = x[:]; xmm[i] -= h; xmm[j] -= h
            H[i][j] = H[j][i] = (f(xpp) - f(xpm) - f(xmp) + f(xmm)) / (4 * h * h)
    return g, H


def newton(f, x0, iters=200):
    """Minimise f with damped Newton steps on numerical derivatives. Returns (x, converged, hessian)."""
    x = x0[:]
    fx = f(x)
    for _ in range(iters):
        g, H = num_grad_hess(f, x)
        try:
            step = solve(H, g) if positive_definite(H) else g
        except ZeroDivisionError:
            step = g
        t = 1.0
        while t > 1e-10:
            xn = [xi - t * si for xi, si in zip(x, step)]
            fn = f(xn)
            if fn <= fx:
                break
            t /= 2
        else:
            break
        moved = max(abs(a - b) for a, b in zip(xn, x))
        x, fx = xn, fn
        if moved < 1e-8 and max(abs(v) for v in g) < 1e-5:
            return x, True, num_grad_hess(f, x)[1]
    g, H = num_grad_hess(f, x)
    return x, max(abs(v) for v in g) < 1e-4, H


def fit_logit(X, y):
    """Logistic regression by maximum likelihood (IRLS). X rows include the intercept."""
    k = len(X[0])
    b = [0.0] * k
    for _ in range(100):
        g = [0.0] * k
        H = [[0.0] * k for _ in range(k)]
        for xi, yi in zip(X, y):
            p = logistic(sum(a * c for a, c in zip(b, xi)))
            w = p * (1 - p)
            for r in range(k):
                g[r] += (yi - p) * xi[r]
                for c in range(k):
                    H[r][c] += w * xi[r] * xi[c]
        d = solve(H, g)
        b = [a + c for a, c in zip(b, d)]
        if max(abs(v) for v in d) < 1e-10:
            break
    return b


# ---------- data assembly ----------
def regime(V, iso, y):
    return (V.get((iso, y)) or {}).get("v2x_regime")


def spell_start(V, iso, t):
    s = t
    while s - 1 >= 1946 and regime(V, iso, s - 1) in (2.0, 3.0):
        s -= 1
    return s


def covariates(V, iso, t):
    row = V.get((iso, t)) or {}
    gdp, hos = row.get("e_gdppc"), row.get("v2exhoshog")
    if gdp is None or gdp <= 0 or hos is None:
        return None
    s = spell_start(V, iso, t)
    auto = sum(1 for y in range(1946, s) if (regime(V, iso, y) is not None and regime(V, iso, y) <= 1))
    return [math.log(gdp), 1.0 if hos >= 0.5 else 0.0, auto / 10]


def split_population(V):
    """D3/D4: spells of democratic country-years 1996-2008, event = autocracy in t+1."""
    isos = sorted({iso for iso, _ in V})
    spells, dropped = [], 0
    for iso in isos:
        run = []
        for t in range(SP_T0, SP_T1 + 1):
            nxt = regime(V, iso, t + 1)
            if regime(V, iso, t) in (2.0, 3.0) and nxt is not None:
                run.append((t, nxt <= 1))
                if nxt <= 1:
                    spells.append((iso, run)); run = []
            else:
                if run:
                    spells.append((iso, run)); run = []
        if run:
            spells.append((iso, run))
    data = []
    for iso, run in spells:
        x = covariates(V, iso, run[0][0])
        if x is None:
            dropped += 1
            continue
        data.append((x, len(run), run[-1][1]))

    def nll(th):
        g, b0 = th[:4], th[4]
        lam = logistic(b0)
        s = 0.0
        for x, n, ev in data:
            d = logistic(g[0] + sum(a * c for a, c in zip(g[1:], x)))
            if ev:
                L = d * (1 - lam) ** (n - 1) * lam
            else:
                L = (1 - d) + d * (1 - lam) ** n
            s -= math.log(max(L, 1e-300))
        return s

    events = sum(ev for *_, ev in data)
    years = sum(n for _, n, _ in data)
    x0 = [0.0, 0.0, 0.0, 0.0, logit(max(events, 1) / years)]
    th, conv, H = newton(nll, x0)
    mean_delta = statistics.mean(logistic(th[0] + sum(a * c for a, c in zip(th[1:4], x))) for x, _, _ in data)
    pd = positive_definite(H)
    identified = conv and pd and 0.01 <= mean_delta <= 0.99
    info = {"spells": len(data), "spells_dropped_missing_covariates": dropped, "events": events, "spell_years": years,
            "converged": conv, "hessian_positive_definite": pd, "mean_delta": mean_delta, "identified": identified,
            "gamma": th[:4], "beta0": th[4], "neg_log_likelihood": nll(th)}
    if identified:
        return (lambda x: logistic(th[0] + sum(a * c for a, c in zip(th[1:4], x)))), "split_population", info
    # V4-fallback (§5.3): ordinary logistic regression of breakdown in t+1 on the same covariates
    X, y = [], []
    for iso in isos:
        for t in range(SP_T0, SP_T1 + 1):
            nxt = regime(V, iso, t + 1)
            if regime(V, iso, t) in (2.0, 3.0) and nxt is not None:
                x = covariates(V, iso, t)
                if x is not None:
                    X.append([1.0] + x); y.append(1 if nxt <= 1 else 0)
    b = fit_logit(X, y)
    info["fallback"] = {"country_years": len(X), "events": sum(y), "coefficients": b}
    return (lambda x: logistic(b[0] + sum(a * c for a, c in zip(b[1:], x)))), "fallback_logit", info


def antiplural(P, iso, t):
    """Rule M (1): most recent covered election e <= t with t - e <= 6."""
    el = [e for e in (P.get(iso) or {}) if e <= t]
    if not el:
        return None
    e = max(el)
    return P[iso][e] if t - e <= 6 else None


def avg_precision(scores, ys):
    order = sorted(range(len(scores)), key=lambda i: -scores[i])
    tp, s, npos = 0, 0.0, sum(ys)
    for rank, i in enumerate(order, 1):
        if ys[i]:
            tp += 1
            s += tp / rank
    return s / npos if npos else None


def threshold(scores, ys, target):
    pos = sorted(s for s, y in zip(scores, ys) if y)
    return pos[math.floor((1 - target) * len(pos))] if pos else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vdem", required=True)
    ap.add_argument("--vparty", required=True)
    ap.add_argument("--cdrs", required=True)
    ap.add_argument("--rows-out", required=True)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    rows_out = Path(a.rows_out).resolve()
    if HERE.parents[1] in rows_out.parents:
        sys.exit("REFUSED: --rows-out must lie outside the repository (§8, D7)")
    if (HERE / "calibration.lock").exists() and a.write:
        sys.exit("REFUSED: calibration.lock exists; the calibration is frozen")
    shas = {"vdem": sha256(a.vdem), "vparty_csv": sha256(a.vparty), "cdrs": sha256(a.cdrs)}
    if shas["vdem"] != VDEM_SHA or shas["vparty_csv"] != VPARTY_CSV_SHA:
        sys.exit(f"REFUSED: input checksum mismatch {shas}")

    V = read_vdem(a.vdem)
    P = read_vparty(a.vparty)
    C = read_cdrs(a.cdrs)

    # Calibration sample (Definitions 1-3, §5.1)
    rows = []
    for (iso, t), cdrs in sorted(C.items()):
        if regime(V, iso, t) not in (2.0, 3.0):
            continue
        fut = [regime(V, iso, t + k) for k in range(1, H + 1)]
        if any(f is None for f in fut):
            continue
        assert t + H <= LAST_YEAR
        rows.append({"iso": iso, "t": t, "cdrs": cdrs, "y": int(any(f <= 1 for f in fut))})
    flagged = [r for r in rows if r["cdrs"] >= W]

    v4fun, v4kind, spinfo = split_population(V)
    for r in flagged:
        iso, t = r["iso"], r["t"]
        cur, old = V.get((iso, t)) or {}, V.get((iso, t - 3)) or {}
        r["V1"] = -(cur["v2x_libdem"] - old["v2x_libdem"]) if cur.get("v2x_libdem") is not None and old.get("v2x_libdem") is not None else None
        r["V2"] = antiplural(P, iso, t)
        j, l = cur.get("v2x_jucon"), cur.get("v2xlg_legcon")
        r["V3"] = -(j + l) / 2 if j is not None and l is not None else None
        x = covariates(V, iso, t)
        r["V4"] = v4fun(x) if x is not None else None

    medians, replaced, mean_sd = {}, {}, {}
    for v in ("V1", "V2", "V3", "V4"):
        vals = [r[v] for r in flagged if r[v] is not None]
        medians[v] = statistics.median(vals)
        replaced[v] = sum(1 for r in flagged if r[v] is None)
        for r in flagged:
            if r[v] is None:
                r[v] = medians[v]
        mean_sd[v] = (statistics.mean(r[v] for r in flagged), statistics.stdev(r[v] for r in flagged))
    for r in flagged:
        r["S2"] = sum((r[v] - mean_sd[v][0]) / mean_sd[v][1] for v in ("V1", "V2", "V3", "V4")) / 4

    ys = [r["y"] for r in flagged]
    s2 = [r["S2"] for r in flagged]
    cd = [r["cdrs"] for r in flagged]
    a2, b2 = fit_logit([[1.0, s] for s in s2], ys)
    a1, b1 = fit_logit([[1.0, c] for c in cd], ys)
    tau_hi, tau_lo = threshold(s2, ys, 0.80), threshold(s2, ys, 0.95)

    def level(s):
        return "breakdown_risk" if s >= tau_hi else ("in_decline" if s >= tau_lo else "stressed")

    n_ev = sum(ys)
    pi = n_ev / len(flagged)
    levels = {}
    for k in ("breakdown_risk", "in_decline", "stressed"):
        sel = [y for s, y in zip(s2, ys) if level(s) == k]
        levels[k] = {"n": len(sel), "events": sum(sel), "ppv": (sum(sel) / len(sel)) if sel else None}
    neg = [s for s, y in zip(s2, ys) if not y]
    brier = lambda ps: sum((p - y) ** 2 for p, y in zip(ps, ys)) / len(ys)
    insample = {
        "label": "in-sample, calibration data; not a test result",
        "base_rate_pi": pi,
        "levels": levels,
        "ppv_upper_two": (lambda sel: sum(sel) / len(sel) if sel else None)([y for s, y in zip(s2, ys) if s >= tau_lo]),
        "auc_pr_s2": avg_precision(s2, ys), "auc_pr_cdrs": avg_precision(cd, ys),
        "brier_p2": brier([logistic(a2 + b2 * s) for s in s2]), "brier_p1": brier([logistic(a1 + b1 * c) for c in cd]),
        "specificity_at_tau_hi": sum(1 for s in neg if s < tau_hi) / len(neg),
        "specificity_at_tau_lo": sum(1 for s in neg if s < tau_lo) / len(neg),
    }
    sens_screen = sum(r["y"] for r in flagged) / max(sum(r["y"] for r in rows), 1)
    cal = {
        "study": "FSRI-DEM-004", "preregistration_sha256": json.loads((HERE / "prereg.lock").read_text())["sha256"],
        "deviations_sha256": sha256(HERE / "DEVIATIONS.md"), "code_sha256": sha256(Path(__file__)),
        "inputs_sha256": shas, "years_read": [1946, LAST_YEAR],
        "sample": {"t": [CAL_T0, CAL_T1], "h": H, "W": W, "population_country_years": len(rows),
                   "population_events": sum(r["y"] for r in rows), "flagged_country_years": len(flagged),
                   "flagged_events": n_ev, "flagged_countries": len({r["iso"] for r in flagged}),
                   "screen_sensitivity": sens_screen,
                   "underpowered_below_10_events": n_ev < 10},
        "v4": {"kind": v4kind, "split_population": spinfo},
        "missing_replaced_by_median": replaced, "medians": medians,
        "standardisation": {v: {"mean": m, "sd": s} for v, (m, s) in mean_sd.items()},
        "logit_p2": {"a2": a2, "b2": b2}, "logit_p1": {"a1": a1, "b1": b1},
        "tau_hi": tau_hi, "tau_lo": tau_lo,
        "in_sample": insample,
    }
    text = json.dumps(cal, indent=1, ensure_ascii=False) + "\n"
    print(text)
    rows_out.parent.mkdir(parents=True, exist_ok=True)
    rows_out.write_text(json.dumps({"note": "private; not for publication before the confirmatory test (§8)",
                                    "flagged": flagged}, indent=1), encoding="utf-8")
    if a.write:
        (HERE / "calibration.json").write_bytes(text.encode("utf-8"))  # bytes: no CRLF translation on Windows
        lock = {"file": "calibration.json", "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                "locked_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "study": "FSRI-DEM-004",
                "code_sha256": cal["code_sha256"]}
        (HERE / "calibration.lock").write_bytes((json.dumps(lock, indent=1) + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
