# FSRI-DEM-005: clarifications written before the calibration was run

Preregistration v1.0.0 (`PREREGISTRATION.md`, SHA-256 in `prereg.lock`) is unchanged. Its §7.5 asks that any
deviation is written down before the data it concerns are read. The items below were written on 2026-12-09, before
`calibrate.py` was run for the first time and before any variance signal was computed outside 2010–2019. They fill gaps
in the plan; none of them changes a definition, a window, a horizon or a decision rule. Owner decision: Thomas Hedlund
Leijon asked on 2026-12-09 for the calibration, DS5-H2 and the lock of cohort 2025 ("Kör kalibreringen och DS5-H2").

## C1. One fit sample for all three models

Definition 7 fits p_V, p_C and p_CV "on the calibration sample", and Definition 8 evaluates them "on flagged
country-years with a signal". All three models are therefore fitted on the same rows: the flagged calibration
country-years that have a signal (Definition 4). The flagged country-years without a signal are counted and reported,
and are not used for any fit. This keeps ΔB a comparison of two models on identical rows.

## C2. The interval for DS5-H2

§6 gives DS5-H2 a country-cluster bootstrap with 2 000 draws and seed 20261209 but does not repeat the positions.
The positions are those of DS5-H1: 50 and 1 949 of the sorted draws, counting from 0. Clusters are drawn with
`random.Random(20261209).choice`, once per country in the sample, as in FSRI-DEM-004. A draw that holds no event or no
non-event has no AUC-ROC; such draws are counted, reported and left out, and the positions are then taken as
int(0.025·n) and int(0.975·n) − 1 of the n defined draws.

## C3. The signal code is imported, not copied

`calibrate.py` computes τ_V with the function `kendall` of `lab/two-stage-resilience/test.py` (SHA-256
`744cfd1507a9d5775c96514100a7eb7f854fa25199d5f0854676b6754c02e438`), and with the same windows and the same
`statistics.variance`. It refuses to run if that file has changed.

## C4. Logistic fits

The fits use `fit_logit` (iteratively reweighted least squares, maximum likelihood) of
`lab/two-stage-resilience/calibrate.py` (SHA-256 `2def6ec1984bfd07178d0415749a175535fad3613b554c4d6ee49d02b81f8327`).

## C5. What a cohort file holds and where it is kept

For each cohort t, `calibrate.py --mode cohort` reads V-Dem up to year t only and no outcome. Population: Definition 1
for year t (no future regime value is needed, because outcomes are read later under §5). The cohort file holds, for
each flagged country-year, the country code, CDRS, τ_V (or none), p_V, p_C and p_CV, together with the counts. It is
written outside the repository; only `cohort_<t>.lock` (SHA-256, UTC time, counts, code SHA-256) is committed. The
LDI values of 2007–2025 that τ_V(i, 2025) needs are predictor values; they include years of the reserved range
2010–2022, but no regime value of those years is read as an outcome (A3).
