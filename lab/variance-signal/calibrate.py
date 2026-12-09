"""FSRI-DEM-005 calibration, DS5-H2 and cohort locks (PREREGISTRATION.md §4-§7, DEVIATIONS.md C1-C5).

  python -I calibrate.py --mode calibrate --vdem V-Dem-CY-Full+Others-v16.csv --cdrs countries_v2_1996_2025.json \
      --private-out <folder outside the repository> [--write]
  python -I calibrate.py --mode cohort --year 2025 --vdem ... --cdrs ... --private-out <folder> [--write]

calibrate  reads V-Dem 1946-2009 only. Fits p_V, p_C and p_CV on the flagged country-years t = 1996-2006 that have
           a signal, and runs DS5-H2. With --write: calibration.json and calibration.lock next to this file.
cohort     needs calibration.lock. Reads V-Dem up to the cohort year only and no outcome. With --write: the cohort
           file goes to --private-out and cohort_<year>.lock next to this file (§5).
Per-country rows never enter the repository. Pure Python, no third-party packages.
"""
import argparse
import csv
import hashlib
import importlib.util
import json
import random
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEM004 = HERE.parent / "two-stage-resilience"
LAST_CAL_YEAR = 2009                  # §4.3
CAL_T0, CAL_T1, H = 1996, 2006, 3     # §4.1, Definition 3
W = 0.263                             # A2
SEED, DRAWS = 20261209, 2000          # §6, C2
COHORTS = {2025: "d65f32bacb7b358c58ca9c908424444170058fc283acb625f3a6bce74faa1994"}  # §5: V-Dem release per cohort
VDEM_V16_SHA = COHORTS[2025]
CDRS_SHA = "805c0fea80de1d18be808d0821e432e2451572e1454db6eb355c6923bc5892f1"
DEM004_TEST_SHA = "744cfd1507a9d5775c96514100a7eb7f854fa25199d5f0854676b6754c02e438"        # C3
DEM004_CALIBRATE_SHA = "2def6ec1984bfd07178d0415749a175535fad3613b554c4d6ee49d02b81f8327"   # C4
STUDY = "FSRI-DEM-005"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_dem004():
    """Import the DEM-004 code only if it is byte-for-byte the code the preregistration names (C3, C4)."""
    if sha256(DEM004 / "test.py") != DEM004_TEST_SHA or sha256(DEM004 / "calibrate.py") != DEM004_CALIBRATE_SHA:
        sys.exit("REFUSED: the FSRI-DEM-004 code has changed")
    def load(name, path):
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    saved = sys.modules.get("calibrate")
    sys.modules["calibrate"] = load("calibrate", DEM004 / "calibrate.py")   # test.py does `import calibrate as C`
    try:
        return load("dem004_test", DEM004 / "test.py")
    finally:
        if saved is None:
            del sys.modules["calibrate"]
        else:
            sys.modules["calibrate"] = saved


T = load_dem004()
C4 = T.C                              # lab/two-stage-resilience/calibrate.py


def stamp():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def read_vdem(path, last):
    """Stream V-Dem and keep 1946..last; later rows are skipped unread."""
    out = {}
    with open(path, encoding="utf-8", newline="") as f:
        r = csv.reader(f)
        head = next(r)
        ix = {k: head.index(k) for k in ("country_text_id", "year", "v2x_regime", "v2x_libdem")}
        for row in r:
            y = int(float(row[ix["year"]]))
            if y < 1946 or y > last:
                continue
            out[(row[ix["country_text_id"]], y)] = {k: C4.num(row[ix[k]]) for k in ("v2x_regime", "v2x_libdem")}
    assert max(y for _, y in out) <= last
    return out


def read_cdrs(path, t0, t1):
    out = {}
    for c in json.loads(Path(path).read_text(encoding="utf-8")):
        if not c["available"]:
            continue
        for y, v in c["data"].items():
            if t0 <= int(y) <= t1 and v.get("composite") is not None:
                out[(c["iso"], int(y))] = v["composite"]
    return out


def regime(V, iso, y):
    return (V.get((iso, y)) or {}).get("v2x_regime")


def ldi_windows(V, iso, t, length=10):
    """Definition 5 (length 10) and the DS5-E1 variants: rolling sample variances and lag-1 autocorrelations."""
    n = length + 9
    ldi = [(V.get((iso, y)) or {}).get("v2x_libdem") for y in range(t - n + 1, t + 1)]
    if any(v is None for v in ldi):
        return None
    return [statistics.variance(ldi[e - length + 1:e + 1]) for e in range(length - 1, n)]


def tau_v(V, iso, t):
    """Definition 6: Kendall's tau_a of v_1..v_10, computed with the DS2-E1 function of FSRI-DEM-004 (C3)."""
    vs = ldi_windows(V, iso, t)
    return T.kendall(vs) if vs is not None else None


def auc_roc(scores, ys):
    """Definition 8: P(score of a random event > score of a random non-event), ties counted as one half."""
    pos = [s for s, y in zip(scores, ys) if y]
    neg = [s for s, y in zip(scores, ys) if not y]
    if not pos or not neg:
        return None
    wins = sum((p > q) + 0.5 * (p == q) for p in pos for q in neg)
    return wins / (len(pos) * len(neg))


def bootstrap_auc(rows):
    """C2: country-cluster bootstrap of AUC-ROC(tau_V)."""
    by = {}
    for r in rows:
        by.setdefault(r["iso"], []).append(r)
    clusters = sorted(by)
    rng = random.Random(SEED)
    d, undefined = [], 0
    for _ in range(DRAWS):
        s = [r for c in (rng.choice(clusters) for _ in clusters) for r in by[c]]
        a = auc_roc([r["tau_v"] for r in s], [r["y"] for r in s])
        if a is None:
            undefined += 1
        else:
            d.append(a)
    d.sort()
    n = len(d)
    return d[int(0.025 * n)], d[int(0.975 * n) - 1], undefined


def calibrate(a):
    if sha256(a.vdem) != VDEM_V16_SHA or sha256(a.cdrs) != CDRS_SHA:
        sys.exit("REFUSED: input checksum mismatch")
    V = read_vdem(a.vdem, LAST_CAL_YEAR)
    Cd = read_cdrs(a.cdrs, CAL_T0, CAL_T1)
    pop = []
    for (iso, t), cdrs in sorted(Cd.items()):
        if regime(V, iso, t) not in (2.0, 3.0):
            continue
        fut = [regime(V, iso, t + k) for k in range(1, H + 1)]
        if any(f is None for f in fut):
            continue
        assert t + H <= LAST_CAL_YEAR
        pop.append({"iso": iso, "t": t, "cdrs": cdrs, "y": int(any(f <= 1 for f in fut))})
    flagged = [r for r in pop if r["cdrs"] >= W]
    for r in flagged:
        r["tau_v"] = tau_v(V, r["iso"], r["t"])
    rows = [r for r in flagged if r["tau_v"] is not None]
    no_signal = [r for r in flagged if r["tau_v"] is None]
    ys = [r["y"] for r in rows]
    aV, bV = C4.fit_logit([[1.0, r["tau_v"]] for r in rows], ys)
    aC, bC = C4.fit_logit([[1.0, r["cdrs"]] for r in rows], ys)
    a0, b0, c0 = C4.fit_logit([[1.0, r["cdrs"], r["tau_v"]] for r in rows], ys)
    for r in rows:
        r["p_v"] = C4.logistic(aV + bV * r["tau_v"])
        r["p_c"] = C4.logistic(aC + bC * r["cdrs"])
        r["p_cv"] = C4.logistic(a0 + b0 * r["cdrs"] + c0 * r["tau_v"])
    brier = lambda k: sum((r[k] - r["y"]) ** 2 for r in rows) / len(rows)
    auc = auc_roc([r["tau_v"] for r in rows], ys)
    lo, hi, undefined = bootstrap_auc(rows)
    ev = [r["tau_v"] for r in rows if r["y"]]
    ne = [r["tau_v"] for r in rows if not r["y"]]
    cal = {
        "study": STUDY,
        "preregistration_sha256": json.loads((HERE / "prereg.lock").read_text())["sha256"],
        "deviations_sha256": sha256(HERE / "DEVIATIONS.md"), "code_sha256": sha256(Path(__file__)),
        "dem004_code_sha256": {"test.py": DEM004_TEST_SHA, "calibrate.py": DEM004_CALIBRATE_SHA},
        "inputs_sha256": {"vdem": VDEM_V16_SHA, "cdrs": CDRS_SHA}, "years_read": [1946, LAST_CAL_YEAR],
        "sample": {"t": [CAL_T0, CAL_T1], "h": H, "W": W, "population_country_years": len(pop),
                   "population_events": sum(r["y"] for r in pop), "flagged_country_years": len(flagged),
                   "flagged_events": sum(r["y"] for r in flagged),
                   "flagged_without_signal": len(no_signal),
                   "flagged_without_signal_events": sum(r["y"] for r in no_signal),
                   "fit_country_years": len(rows), "fit_events": sum(ys),
                   "fit_countries": len({r["iso"] for r in rows})},
        "logit_p_v": {"a_v": aV, "b_v": bV},
        "logit_p_c": {"a_c": aC, "b_c": bC},
        "logit_p_cv": {"a": a0, "b": b0, "c": c0},
        "DS5_H2": {
            "label": "secondary, retrospective; a check of the motivation on older data, never evidence for DS5-H1",
            "auc_roc_tau_v": auc, "ci95": [lo, hi], "draws": DRAWS, "seed": SEED, "undefined_draws": undefined,
            "met": auc > 0.5 and lo > 0.5,
            "mean_tau_v_events": statistics.mean(ev), "mean_tau_v_non_events": statistics.mean(ne),
            "n_events": len(ev), "n_non_events": len(ne)},
        "in_sample": {
            "label": "in-sample, calibration data; not a test result",
            "base_rate_pi": sum(ys) / len(ys),
            "brier_p_v": brier("p_v"), "brier_p_c": brier("p_c"), "brier_p_cv": brier("p_cv"),
            "auc_pr_tau_v": C4.avg_precision([r["tau_v"] for r in rows], ys),
            "auc_pr_cdrs": C4.avg_precision([r["cdrs"] for r in rows], ys)},
    }
    text = json.dumps(cal, indent=1, ensure_ascii=False) + "\n"
    print(text)
    a.private_out.mkdir(parents=True, exist_ok=True)
    (a.private_out / "calibration_rows.json").write_bytes(json.dumps(
        {"note": "private; per-country rows of the FSRI-DEM-005 calibration", "rows": rows + no_signal},
        indent=1).encode("utf-8"))
    if a.write:
        (HERE / "calibration.json").write_bytes(text.encode("utf-8"))
        lock = {"file": "calibration.json", "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                "locked_utc": stamp(), "study": STUDY, "code_sha256": cal["code_sha256"]}
        (HERE / "calibration.lock").write_bytes((json.dumps(lock, indent=1) + "\n").encode("utf-8"))
        print(json.dumps(lock))


def check_calibration():
    cl = HERE / "calibration.lock"
    if not cl.exists():
        sys.exit("REFUSED: a cohort is locked only after the calibration lock (§7.3)")
    lock = json.loads(cl.read_text())
    if sha256(HERE / "calibration.json") != lock["sha256"]:
        sys.exit("REFUSED: calibration.json does not match calibration.lock")
    cal = json.loads((HERE / "calibration.json").read_text(encoding="utf-8"))
    if sha256(Path(__file__)) != cal["code_sha256"] or sha256(HERE / "DEVIATIONS.md") != cal["deviations_sha256"]:
        sys.exit("REFUSED: calibrate.py or DEVIATIONS.md changed after the calibration")
    if sha256(HERE / "PREREGISTRATION.md") != cal["preregistration_sha256"]:
        sys.exit("REFUSED: PREREGISTRATION.md does not match the calibration")
    return cal, lock


def cohort(a):
    t = a.year
    if t not in COHORTS:
        sys.exit(f"REFUSED: no V-Dem release is fixed for cohort {t} yet (§5)")
    lockfile = HERE / f"cohort_{t}.lock"
    if lockfile.exists() and a.write:
        sys.exit(f"REFUSED: cohort_{t}.lock exists; the cohort is frozen")
    cal, cal_lock = check_calibration()
    if sha256(a.vdem) != COHORTS[t] or sha256(a.cdrs) != CDRS_SHA:
        sys.exit("REFUSED: input checksum mismatch")
    V = read_vdem(a.vdem, t)                       # nothing after the cohort year; no outcome exists in the file
    Cd = read_cdrs(a.cdrs, t, t)
    pV, pC, pCV = cal["logit_p_v"], cal["logit_p_c"], cal["logit_p_cv"]
    pop, rows = 0, []
    for (iso, y), cdrs in sorted(Cd.items()):
        if regime(V, iso, y) not in (2.0, 3.0):
            continue
        pop += 1
        if cdrs < W:
            continue
        tv = tau_v(V, iso, y)
        rows.append({"iso": iso, "t": y, "cdrs": cdrs, "tau_v": tv,
                     "p_v": C4.logistic(pV["a_v"] + pV["b_v"] * tv) if tv is not None else None,
                     "p_c": C4.logistic(pC["a_c"] + pC["b_c"] * cdrs),
                     "p_cv": C4.logistic(pCV["a"] + pCV["b"] * cdrs + pCV["c"] * tv) if tv is not None else None})
    counts = {"population_democracies_with_cdrs": pop, "flagged": len(rows),
              "flagged_with_signal": sum(1 for r in rows if r["tau_v"] is not None),
              "flagged_without_signal": sum(1 for r in rows if r["tau_v"] is None)}
    body = {"study": STUDY, "cohort": t, "label": "prospective forecast; outcomes are read from the first V-Dem "
            "release covering 2030 (§5). Private until the confirmatory test (§5, §6).",
            "calibration_sha256": cal_lock["sha256"], "code_sha256": sha256(Path(__file__)),
            "inputs_sha256": {"vdem": COHORTS[t], "cdrs": CDRS_SHA}, "years_read": [1946, t],
            "counts": counts, "rows": rows}
    text = json.dumps(body, indent=1, ensure_ascii=False) + "\n"
    print(json.dumps(counts))
    if a.write:
        a.private_out.mkdir(parents=True, exist_ok=True)
        (a.private_out / f"cohort_{t}.json").write_bytes(text.encode("utf-8"))
        lock = {"file": f"cohort_{t}.json", "kept": "outside the repository until the confirmatory test (§5)",
                "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "locked_utc": stamp(), "study": STUDY,
                "cohort": t, "calibration_sha256": cal_lock["sha256"], "code_sha256": body["code_sha256"],
                "inputs_sha256": body["inputs_sha256"], "counts": counts}
        lockfile.write_bytes((json.dumps(lock, indent=1) + "\n").encode("utf-8"))
        print(json.dumps(lock))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("calibrate", "cohort"), required=True)
    ap.add_argument("--year", type=int)
    ap.add_argument("--vdem", required=True)
    ap.add_argument("--cdrs", required=True)
    ap.add_argument("--private-out", required=True, type=lambda s: Path(s).resolve())
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    if HERE.parents[1] in a.private_out.parents or a.private_out == HERE.parents[1]:
        sys.exit("REFUSED: --private-out must lie outside the repository")
    if a.mode == "calibrate":
        if (HERE / "calibration.lock").exists() and a.write:
            sys.exit("REFUSED: calibration.lock exists; the calibration is frozen")
        calibrate(a)
    else:
        if a.year is None:
            sys.exit("REFUSED: --year is required for a cohort")
        cohort(a)


if __name__ == "__main__":
    main()
