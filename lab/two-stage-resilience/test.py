"""FSRI-DEM-004 confirmatory test (PREREGISTRATION.md §4, §6, §7; DEVIATIONS_TEST.md T1-T12).

Three modes; inputs are the same as for calibrate.py plus the Freedom House ratings file for R1.

  --mode selfcheck   reads 1946-2009 only. Reproduces calibration.json from the data and runs the whole
                     evaluation chain on the calibration sample. Writes nothing. Used to check the code
                     before any test year is opened (T11).
  --mode confirm     reads V-Dem 1946-2022 and runs the confirmatory test (t = 2010-2019, h = 3) once,
                     with the robustness checks and DS2-E1. Writes test_results.json and test_results.lock.
                     Refuses if a lock does not match or if test_results.lock already exists (§7.3).
  --mode h3          only after test_results.lock (§7.4). Reads V-Dem up to 2025 and reports DS2-H3
                     (base year 2023, h = 2). Writes h3_results.json and h3_results.lock.

Pure Python, no third-party packages. Per-country rows go to --rows-out outside the repository.
"""
import argparse
import csv
import hashlib
import json
import math
import random
import re
import statistics
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import calibrate as C  # noqa: E402  (functions only; its main() is not run)

W, H = C.W, C.H
CAL_T0, CAL_T1 = C.CAL_T0, C.CAL_T1
TEST_T0, TEST_T1 = 2010, 2019            # §7.1
H3_T, H3_H = 2023, 2                     # DS2-H3
SEED, DRAWS = 20261208, 2000             # §4 DS2-H1
LAST = {"selfcheck": 2009, "confirm": 2022, "h3": 2025}
VARS = C.VDEM_VARS + ("v2cacamps_osp", "v2x_veracc", "v2x_horacc", "v2x_diagacc")
FH_SHA = "b17283b2b9e96d2aa02fa4d32ff3f9184a50e38292b1891a3448b3ecf91936be"
FH_READER_SHA = "95804595ed08bfb672fa38a889e3fa1b452e44871b48eb791603223632633c06"
LEVELS = ("breakdown_risk", "in_decline", "stressed")


def sha256(p):
    return C.sha256(p)


def stamp():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------- reading ----------
def read_vdem(path, last):
    out = {}
    with open(path, encoding="utf-8", newline="") as f:
        r = csv.reader(f)
        head = next(r)
        ix = {k: head.index(k) for k in ("country_text_id", "year") + VARS}
        for row in r:
            y = int(float(row[ix["year"]]))
            if y < 1946 or y > last:
                continue
            out[(row[ix["country_text_id"]], y)] = {k: C.num(row[ix[k]]) for k in VARS}
    assert max(y for _, y in out) <= last
    return out


def read_vparty(path, last):
    acc = {}
    with open(path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            y = C.num(row["year"])
            if y is None or y > last or C.num(row["v2pagovsup"]) != 0.0:
                continue
            v = C.num(row["v2xpa_antiplural"])
            if v is not None:
                acc.setdefault(row["country_text_id"], {}).setdefault(int(y), []).append(v)
    return {iso: {y: sum(v) / len(v) for y, v in d.items()} for iso, d in acc.items()}


def read_cdrs(path, last):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    out, names = {}, {}
    for c in data:
        names[c["iso"]] = c["name"]
        if not c["available"]:
            continue
        for y, v in c["data"].items():
            if int(y) <= last and v.get("composite") is not None:
                out[(c["iso"], int(y))] = v["composite"]
    return out, names


FH_ALIAS = {"united states": "USA", "russia": "RUS", "south korea": "KOR", "north korea": "PRK", "congo kinshasa": "COD",
            "congo brazzaville": "COG", "cote d ivoire": "CIV", "czechia": "CZE", "czech republic": "CZE", "turkey": "TUR",
            "turkiye": "TUR", "myanmar": "MMR", "the gambia": "GMB", "gambia": "GMB", "eswatini": "SWZ", "swaziland": "SWZ",
            "north macedonia": "MKD", "macedonia": "MKD", "cabo verde": "CPV", "cape verde": "CPV", "timor leste": "TLS",
            "east timor": "TLS", "laos": "LAO", "syria": "SYR", "iran": "IRN", "vietnam": "VNM",
            "bosnia and herzegovina": "BIH", "united kingdom": "GBR", "kyrgyzstan": "KGZ", "slovakia": "SVK",
            "moldova": "MDA", "tanzania": "TZA", "venezuela": "VEN", "bolivia": "BOL", "taiwan": "TWN", "brunei": "BRN",
            "central african republic": "CAF", "dominican republic": "DOM", "sao tome and principe": "STP",
            "united arab emirates": "ARE", "guinea bissau": "GNB", "papua new guinea": "PNG",
            "trinidad and tobago": "TTO", "equatorial guinea": "GNQ", "south sudan": "SSD", "sudan": "SDN", "yemen": "YEM", "egypt": "EGY"}


def fh_key(n):
    n = unicodedata.normalize("NFKD", str(n)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z]+", " ", n).strip()


def read_fh(path, names, last):
    """T8: Freedom House status per (iso, year under review), years <= last only."""
    sys.path.insert(0, str(Path(path).resolve().parents[2]))
    import xlsx_reader as X
    rows = X.read(path, "Country Ratings, Statuses ")
    years = rows[1]
    cols = {}
    for j, v in enumerate(years):
        if re.fullmatch(r"\d{4}", (v or "").strip()) and int(v) <= last:
            cols[int(v)] = j + 2                  # PR, CL, Status
    lookup = {fh_key(n): iso for iso, n in names.items()}
    out, unmatched = {}, []
    for r in rows[3:]:
        name = (r[0] if r else "").strip()
        if not name:
            continue
        iso = FH_ALIAS.get(fh_key(name)) or lookup.get(fh_key(name))
        if not iso:
            unmatched.append(name)
            continue
        for y, j in cols.items():
            s = r[j].strip() if j < len(r) else ""
            if s in ("F", "PF", "NF"):
                out[(iso, y)] = s
    return out, unmatched


# ---------- variables ----------
def antiplural(P, iso, t, age):
    el = [e for e in (P.get(iso) or {}) if e <= t]
    if not el:
        return None
    e = max(el)
    return P[iso][e] if t - e <= age else None


def covariates(V, iso, t, carry_gdp):
    """As calibrate.covariates; with carry_gdp the latest e_gdppc at or before t is used (T10, DS2-H3 only)."""
    if not carry_gdp:
        return C.covariates(V, iso, t)
    hos = (V.get((iso, t)) or {}).get("v2exhoshog")
    gdp = next((V[(iso, y)]["e_gdppc"] for y in range(t, 1945, -1)
                if (iso, y) in V and V[(iso, y)].get("e_gdppc") not in (None, 0.0)), None)
    if gdp is None or gdp <= 0 or hos is None:
        return None
    s = C.spell_start(V, iso, t)
    auto = sum(1 for y in range(1946, s) if (C.regime(V, iso, y) is not None and C.regime(V, iso, y) <= 1))
    return [math.log(gdp), 1.0 if hos >= 0.5 else 0.0, auto / 10]


SPECS = {
    "primary": {"vars": ("V1", "V2", "V3", "V4"), "age": 6, "v3": "jucon_legcon", "complete_v2": False},
    "R3_polarisation": {"vars": ("V1", "V2", "V3", "V4", "V5"), "age": 6, "v3": "jucon_legcon", "complete_v2": False},
    "R4_accountability": {"vars": ("V1", "V2", "V3", "V4"), "age": 6, "v3": "accountability", "complete_v2": False},
    "R6_complete_cases": {"vars": ("V1", "V2", "V3", "V4"), "age": 6, "v3": "jucon_legcon", "complete_v2": True},
    "R6_age_2": {"vars": ("V1", "V2", "V3", "V4"), "age": 2, "v3": "jucon_legcon", "complete_v2": False},
}


def raw_vars(V, P, iso, t, spec, v4b, carry_gdp=False):
    cur, old = V.get((iso, t)) or {}, V.get((iso, t - 3)) or {}
    out = {}
    out["V1"] = (-(cur["v2x_libdem"] - old["v2x_libdem"])
                 if cur.get("v2x_libdem") is not None and old.get("v2x_libdem") is not None else None)
    out["V2"] = antiplural(P, iso, t, spec["age"])
    if spec["v3"] == "jucon_legcon":
        j, l = cur.get("v2x_jucon"), cur.get("v2xlg_legcon")
        out["V3"] = -(j + l) / 2 if j is not None and l is not None else None
    else:
        a = [cur.get(k) for k in ("v2x_veracc", "v2x_horacc", "v2x_diagacc")]
        out["V3"] = -sum(a) / 3 if all(v is not None for v in a) else None
    x = covariates(V, iso, t, carry_gdp)
    out["V4"] = C.logistic(v4b[0] + sum(a * c for a, c in zip(v4b[1:], x))) if x is not None else None
    cc = cur.get("v2cacamps_osp")  # T13
    out["V5"] = (1.0 if cc > 3 else 0.0) if cc is not None else None
    return out


def population(V, Cd, t0, t1, h):
    rows = []
    for (iso, t), cdrs in sorted(Cd.items()):
        if not (t0 <= t <= t1) or C.regime(V, iso, t) not in (2.0, 3.0):
            continue
        fut = [C.regime(V, iso, t + k) for k in range(1, h + 1)]
        if any(f is None for f in fut):
            continue
        rows.append({"iso": iso, "t": t, "cdrs": cdrs, "y": int(any(f <= 1 for f in fut))})
    return rows


def attach(rows, V, P, spec, v4b, carry_gdp=False):
    out = []
    for r in rows:
        r = dict(r)
        r.update(raw_vars(V, P, r["iso"], r["t"], spec, v4b, carry_gdp))
        if spec["complete_v2"] and r["V2"] is None:
            continue
        out.append(r)
    return out


def fit(cal_rows, spec):
    """Calibrate a specification on the flagged calibration rows (§5 steps 2.1, 2.3, 2.4)."""
    vs = spec["vars"]
    medians, replaced, mean_sd = {}, {}, {}
    rows = [dict(r) for r in cal_rows]
    for v in vs:
        vals = [r[v] for r in rows if r[v] is not None]
        medians[v] = statistics.median(vals)
        replaced[v] = sum(1 for r in rows if r[v] is None)
        for r in rows:
            if r[v] is None:
                r[v] = medians[v]
        mean_sd[v] = (statistics.mean(r[v] for r in rows), statistics.stdev(r[v] for r in rows))
    for r in rows:
        r["S2"] = sum((r[v] - mean_sd[v][0]) / mean_sd[v][1] for v in vs) / len(vs)
    ys = [r["y"] for r in rows]
    a2, b2 = C.fit_logit([[1.0, r["S2"]] for r in rows], ys)
    a1, b1 = C.fit_logit([[1.0, r["cdrs"]] for r in rows], ys)
    s2 = [r["S2"] for r in rows]
    return {"vars": vs, "medians": medians, "replaced": replaced,
            "mean_sd": {v: list(m) for v, m in mean_sd.items()}, "a2": a2, "b2": b2, "a1": a1, "b1": b1,
            "tau_hi": C.threshold(s2, ys, 0.80), "tau_lo": C.threshold(s2, ys, 0.95),
            "n": len(rows), "events": sum(ys)}


def frozen_model(cal):
    return {"vars": ("V1", "V2", "V3", "V4"), "medians": cal["medians"],
            "mean_sd": {v: [d["mean"], d["sd"]] for v, d in cal["standardisation"].items()},
            "a2": cal["logit_p2"]["a2"], "b2": cal["logit_p2"]["b2"],
            "a1": cal["logit_p1"]["a1"], "b1": cal["logit_p1"]["b1"],
            "tau_hi": cal["tau_hi"], "tau_lo": cal["tau_lo"]}


def apply(model, rows):
    out, replaced = [], {v: 0 for v in model["vars"]}
    for r in rows:
        r = dict(r)
        for v in model["vars"]:
            if r[v] is None:
                r[v] = model["medians"][v]
                replaced[v] += 1
        r["S2"] = sum((r[v] - model["mean_sd"][v][0]) / model["mean_sd"][v][1] for v in model["vars"]) / len(model["vars"])
        r["p2"] = C.logistic(model["a2"] + model["b2"] * r["S2"])
        r["p1"] = C.logistic(model["a1"] + model["b1"] * r["cdrs"])
        r["level"] = ("breakdown_risk" if r["S2"] >= model["tau_hi"] else
                      "in_decline" if r["S2"] >= model["tau_lo"] else "stressed")
        out.append(r)
    return out, replaced


# ---------- metrics ----------
def brier(rows, key):
    return sum((r[key] - r["y"]) ** 2 for r in rows) / len(rows)


def bootstrap_delta(rows):
    """T4: country-cluster bootstrap of ΔB = Brier(p2) - Brier(p1), percentile interval."""
    by = {}
    for r in rows:
        by.setdefault(r["iso"], []).append(r)
    clusters = sorted(by)
    rng = random.Random(SEED)
    d = []
    for _ in range(DRAWS):
        s = [r for c in (rng.choice(clusters) for _ in clusters) for r in by[c]]
        d.append(brier(s, "p2") - brier(s, "p1"))
    d.sort()
    return d[int(0.025 * DRAWS)], d[int(0.975 * DRAWS) - 1]


def evaluate(rows, model):
    ys = [r["y"] for r in rows]
    n_ev = sum(ys)
    pi = n_ev / len(rows) if rows else None
    levels = {}
    for k in LEVELS:
        sel = [r["y"] for r in rows if r["level"] == k]
        levels[k] = {"n": len(sel), "events": sum(sel), "ppv": sum(sel) / len(sel) if sel else None}
    upper = [r["y"] for r in rows if r["level"] != "stressed"]
    neg = [r for r in rows if not r["y"]]
    res = {
        "n_flagged": len(rows), "events": n_ev, "countries": len({r["iso"] for r in rows}), "base_rate_pi": pi,
        "levels": levels, "ppv_upper_two": sum(upper) / len(upper) if upper else None,
        "auc_pr_s2": C.avg_precision([r["S2"] for r in rows], ys),
        "auc_pr_cdrs": C.avg_precision([r["cdrs"] for r in rows], ys),
        "brier_p2": brier(rows, "p2"), "brier_p1": brier(rows, "p1"),
        "specificity_at_tau_hi": sum(1 for r in neg if r["S2"] < model["tau_hi"]) / len(neg) if neg else None,
        "specificity_at_tau_lo": sum(1 for r in neg if r["S2"] < model["tau_lo"]) / len(neg) if neg else None,
        "sensitivity_at_tau_hi": sum(1 for r in rows if r["y"] and r["S2"] >= model["tau_hi"]) / n_ev if n_ev else None,
        "sensitivity_at_tau_lo": sum(1 for r in rows if r["y"] and r["S2"] >= model["tau_lo"]) / n_ev if n_ev else None,
    }
    res["delta_brier"] = res["brier_p2"] - res["brier_p1"]
    lo, hi = bootstrap_delta(rows)
    res["delta_brier_ci95"] = [lo, hi]
    if lo > 0:
        verdict = "negative"
    elif hi < 0 and res["auc_pr_s2"] > res["auc_pr_cdrs"]:
        verdict = "support"
    else:
        verdict = "no_support"
    res["DS2_H1"] = {"verdict": verdict, "underpowered": n_ev < 10,
                     "ci_upper_below_0": hi < 0, "ci_lower_above_0": lo > 0,
                     "auc_pr_s2_gt_cdrs": res["auc_pr_s2"] > res["auc_pr_cdrs"]}
    ppv_br, ppv_st = levels["breakdown_risk"]["ppv"], levels["stressed"]["ppv"]
    res["DS2_H2"] = {
        "ppv_breakdown_risk_ge_2pi": (ppv_br >= 2 * pi) if ppv_br is not None else False,
        "ppv_stressed_lt_pi": (ppv_st < pi) if ppv_st is not None else False,
        "stressed_events_share_le_5pct": (levels["stressed"]["events"] / n_ev <= 0.05) if n_ev else None,
        "stressed_events_share": levels["stressed"]["events"] / n_ev if n_ev else None,
    }
    return res


def kendall(xs):
    n, s = len(xs), 0
    for i in range(n):
        for j in range(i + 1, n):
            s += (xs[j] > xs[i]) - (xs[j] < xs[i])
    return s / (n * (n - 1) / 2)


def e1(V, rows):
    """DS2-E1 (T9): rolling 10-year variance and lag-1 autocorrelation of LDI, Kendall trend over 10 windows."""
    acc = {0: {"var": [], "ar1": []}, 1: {"var": [], "ar1": []}}
    for r in rows:
        ldi = [(V.get((r["iso"], y)) or {}).get("v2x_libdem") for y in range(r["t"] - 18, r["t"] + 1)]
        if any(v is None for v in ldi):
            continue
        vs, ars = [], []
        for e in range(9, 19):
            w = ldi[e - 9:e + 1]
            vs.append(statistics.variance(w))
            a, b = w[:-1], w[1:]
            ma, mb = statistics.mean(a), statistics.mean(b)
            den = math.sqrt(sum((x - ma) ** 2 for x in a) * sum((x - mb) ** 2 for x in b))
            ars.append(sum((x - ma) * (z - mb) for x, z in zip(a, b)) / den if den > 0 else 0.0)
        acc[r["y"]]["var"].append(kendall(vs))
        acc[r["y"]]["ar1"].append(kendall(ars))
    out = {"label": "exploratory; never part of S2 or any verdict"}
    for y, name in ((1, "events"), (0, "non_events")):
        out[name] = {"n": len(acc[y]["var"]),
                     "mean_kendall_tau_variance": statistics.mean(acc[y]["var"]) if acc[y]["var"] else None,
                     "mean_kendall_tau_ar1": statistics.mean(acc[y]["ar1"]) if acc[y]["ar1"] else None}
    return out


def r1_fh(rows, fh, h):
    """R1 (T8): outcome = FH status F/PF at t and NF in some year t+1..t+h."""
    out = []
    for r in rows:
        s0 = fh.get((r["iso"], r["t"]))
        fut = [fh.get((r["iso"], r["t"] + k)) for k in range(1, h + 1)]
        if s0 not in ("F", "PF") or any(s is None for s in fut):
            continue
        r = dict(r)
        r["y"] = int(any(s == "NF" for s in fut))
        out.append(r)
    return out


def r3_alone(cal_rows, test_rows):
    """R3 alone: the polarisation indicator by itself (cases with a known value)."""
    c = [r for r in cal_rows if r["V5"] is not None]
    t = [r for r in test_rows if r["V5"] is not None]
    a, b = C.fit_logit([[1.0, r["V5"]] for r in c], [r["y"] for r in c])
    on, off = [r["y"] for r in t if r["V5"] == 1.0], [r["y"] for r in t if r["V5"] == 0.0]
    return {"n": len(t), "events": sum(r["y"] for r in t),
            "n_polarised": len(on), "ppv_polarised": sum(on) / len(on) if on else None,
            "n_not_polarised": len(off), "ppv_not_polarised": sum(off) / len(off) if off else None,
            "brier_logit_v5": sum((C.logistic(a + b * r["V5"]) - r["y"]) ** 2 for r in t) / len(t) if t else None}


# ---------- checks ----------
def check_locks():
    pl = json.loads((HERE / "prereg.lock").read_text())
    if sha256(HERE / "PREREGISTRATION.md") != pl["sha256"]:
        sys.exit("REFUSED: PREREGISTRATION.md does not match prereg.lock")
    cl = json.loads((HERE / "calibration.lock").read_text())
    if sha256(HERE / "calibration.json") != cl["sha256"]:
        sys.exit("REFUSED: calibration.json does not match calibration.lock")
    cal = json.loads((HERE / "calibration.json").read_text(encoding="utf-8"))
    if sha256(HERE / "calibrate.py") != cal["code_sha256"] or cal["code_sha256"] != cl["code_sha256"]:
        sys.exit("REFUSED: calibrate.py does not match the calibration lock")
    if sha256(HERE / "DEVIATIONS.md") != cal["deviations_sha256"]:
        sys.exit("REFUSED: DEVIATIONS.md changed after the calibration")
    if cal["v4"]["kind"] != "fallback_logit":
        sys.exit("REFUSED: this script implements the V4-fallback only")
    return cal


def reproduce(cal, V, P, Cd):
    """T11: rebuild the calibration from the data (years <= 2009) and compare with calibration.json."""
    Vc = {k: v for k, v in V.items() if k[1] <= C.LAST_YEAR}
    Pc = {iso: {y: v for y, v in d.items() if y <= C.LAST_YEAR} for iso, d in P.items()}
    Cc = {k: v for k, v in Cd.items() if CAL_T0 <= k[1] <= CAL_T1}
    v4b = cal["v4"]["split_population"]["fallback"]["coefficients"]
    pop = population(Vc, Cc, CAL_T0, CAL_T1, H)
    flagged = [r for r in pop if r["cdrs"] >= W]
    got = fit(attach(flagged, Vc, Pc, SPECS["primary"], v4b), SPECS["primary"])
    want = frozen_model(cal)
    diffs = [abs(got[k] - want[k]) for k in ("a2", "b2", "a1", "b1", "tau_hi", "tau_lo")]
    diffs += [abs(got["mean_sd"][v][i] - want["mean_sd"][v][i]) for v in want["vars"] for i in (0, 1)]
    diffs += [abs(got["medians"][v] - want["medians"][v]) for v in want["vars"]]
    ok = (max(diffs) < 1e-9 and len(pop) == cal["sample"]["population_country_years"]
          and len(flagged) == cal["sample"]["flagged_country_years"] and got["events"] == cal["sample"]["flagged_events"])
    if not ok:
        sys.exit(f"REFUSED: the calibration could not be reproduced (max diff {max(diffs)})")
    return Vc, Pc, flagged, v4b


def write_locked(name, obj, extra):
    text = json.dumps(obj, indent=1, ensure_ascii=False) + "\n"
    (HERE / f"{name}.json").write_bytes(text.encode("utf-8"))
    lock = {"file": f"{name}.json", "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "locked_utc": stamp(), "study": "FSRI-DEM-004", **extra}
    (HERE / f"{name}.lock").write_bytes((json.dumps(lock, indent=1) + "\n").encode("utf-8"))
    return lock


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("selfcheck", "confirm", "h3"), required=True)
    ap.add_argument("--vdem", required=True)
    ap.add_argument("--vparty", required=True)
    ap.add_argument("--cdrs", required=True)
    ap.add_argument("--fh", required=True)
    ap.add_argument("--rows-out", required=True)
    a = ap.parse_args()
    rows_out = Path(a.rows_out).resolve()
    if HERE.parents[1] in rows_out.parents:
        sys.exit("REFUSED: --rows-out must lie outside the repository")
    cal = check_locks()
    shas = {"vdem": sha256(a.vdem), "vparty_csv": sha256(a.vparty), "cdrs": sha256(a.cdrs), "fh": sha256(a.fh),
            "fh_reader": sha256(Path(a.fh).resolve().parents[2] / "xlsx_reader.py")}
    if (shas["vdem"] != C.VDEM_SHA or shas["vparty_csv"] != C.VPARTY_CSV_SHA or shas["cdrs"] != cal["inputs_sha256"]["cdrs"]
            or shas["fh"] != FH_SHA or shas["fh_reader"] != FH_READER_SHA):
        sys.exit(f"REFUSED: input checksum mismatch {shas}")
    tl = HERE / "test_results.lock"
    if a.mode == "confirm" and tl.exists():
        sys.exit("REFUSED: test_results.lock exists; the confirmatory test has been run (§7.3)")
    if a.mode == "h3":
        if not tl.exists() or sha256(HERE / "test_results.json") != json.loads(tl.read_text())["sha256"]:
            sys.exit("REFUSED: DS2-H3 runs only after the confirmatory result is locked (§7.4)")
        if (HERE / "h3_results.lock").exists():
            sys.exit("REFUSED: h3_results.lock exists")

    last = LAST[a.mode]
    V = read_vdem(a.vdem, last)
    P = read_vparty(a.vparty, last)
    Cd, names = read_cdrs(a.cdrs, last)
    Vc, Pc, cal_flagged, v4b = reproduce(cal, V, P, Cd)
    model = frozen_model(cal)
    head = {"study": "FSRI-DEM-004", "preregistration_sha256": cal["preregistration_sha256"],
            "calibration_sha256": json.loads((HERE / "calibration.lock").read_text())["sha256"],
            "deviations_test_sha256": sha256(HERE / "DEVIATIONS_TEST.md"), "code_sha256": sha256(Path(__file__)),
            "inputs_sha256": shas, "years_read": [1946, last]}

    if a.mode == "h3":
        pop = population(V, Cd, H3_T, H3_T, H3_H)
        flagged = [r for r in pop if r["cdrs"] >= W]
        rows, replaced = apply(model, attach(flagged, V, P, SPECS["primary"], v4b, carry_gdp=True))
        lv = {k: {"n": sum(1 for r in rows if r["level"] == k),
                  "breakdowns": sum(r["y"] for r in rows if r["level"] == k),
                  "stable": sum(1 - r["y"] for r in rows if r["level"] == k)} for k in LEVELS}
        out = {**head, "hypothesis": "DS2-H3", "label": "descriptive, not blind; outcomes were known (§4, §9)",
               "base_year": H3_T, "h": H3_H, "population_democracies": len(pop),
               "population_breakdowns": sum(r["y"] for r in pop), "flagged": len(rows),
               "flagged_breakdowns": sum(r["y"] for r in rows), "missing_replaced_by_calibration_median": replaced,
               "levels": lv,
               "countries": sorted(({"iso": r["iso"], "level": r["level"], "breakdown": bool(r["y"])} for r in rows),
                                   key=lambda d: (LEVELS.index(d["level"]), d["iso"]))}
        lock = write_locked("h3_results", out, {"code_sha256": head["code_sha256"]})
        print(json.dumps(out, indent=1, ensure_ascii=False))
        print(json.dumps(lock))
        return

    if a.mode == "selfcheck":
        t0, t1, Vt, Pt = CAL_T0, CAL_T1, Vc, Pc
    else:
        t0, t1, Vt, Pt = TEST_T0, TEST_T1, V, P
    pop = population(Vt, {k: v for k, v in Cd.items() if t0 <= k[1] <= t1}, t0, t1, H)
    assert all(r["t"] + H <= last for r in pop)
    flagged = [r for r in pop if r["cdrs"] >= W]
    test_rows, replaced = apply(model, attach(flagged, Vt, Pt, SPECS["primary"], v4b))
    primary = evaluate(test_rows, model)
    primary["missing_replaced_by_calibration_median"] = replaced
    primary["population_country_years"] = len(pop)
    primary["population_events"] = sum(r["y"] for r in pop)
    primary["screen_sensitivity"] = primary["events"] / max(primary["population_events"], 1)

    rob = {}
    cal_attached = {}
    for name, spec in SPECS.items():
        if name == "primary":
            continue
        c_rows = attach(cal_flagged, Vc, Pc, spec, v4b)
        m = fit(c_rows, spec)
        rows_v, rep = apply(m, attach(flagged, Vt, Pt, spec, v4b))
        rob[name] = {"calibration": {k: m[k] for k in ("n", "events", "a2", "b2", "tau_hi", "tau_lo", "replaced")},
                     "test": {**evaluate(rows_v, m), "missing_replaced": rep}}
        cal_attached[name] = c_rows
    rob["R3_polarisation"]["alone"] = r3_alone(cal_attached["R3_polarisation"],
                                               attach(flagged, Vt, Pt, SPECS["R3_polarisation"], v4b))
    fh, unmatched = read_fh(a.fh, names, last)
    r1_rows = r1_fh(test_rows, fh, H)
    rob["R1_freedom_house_outcome"] = {"test": evaluate(r1_rows, model) if r1_rows else None,
                                      "fh_names_unmatched": len(unmatched)}
    for k, why in (("R2_bti", "BTI data are not in the analysis environment (T7)"),
                   ("R5_factionalism", "no pre-existing coding with full coverage was found (T7)"),
                   ("R7_protest", "Mass Mobilization data are not in the analysis environment (T7)")):
        rob[k] = {"run": False, "reason": why}

    out = {**head, "mode": a.mode,
           "label": ("SELFCHECK on calibration data; not a test result" if a.mode == "selfcheck"
                     else "confirmatory test, t = 2010-2019, h = 3, run once (§7)"),
           "sample": {"t": [t0, t1], "h": H, "W": W},
           "primary": primary, "robustness": rob, "DS2_E1": e1(Vt, test_rows)}
    text = json.dumps(out, indent=1, ensure_ascii=False)
    print(text)
    if a.mode == "confirm":
        rows_out.parent.mkdir(parents=True, exist_ok=True)
        rows_out.write_bytes(json.dumps({"note": "private per-country rows of the confirmatory test",
                                         "rows": test_rows}, indent=1).encode("utf-8"))
        lock = write_locked("test_results", out, {"code_sha256": head["code_sha256"]})
        print(json.dumps(lock))


if __name__ == "__main__":
    main()
