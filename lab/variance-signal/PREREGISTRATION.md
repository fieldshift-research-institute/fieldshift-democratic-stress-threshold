# FSRI-DEM-005: Rising variance of the Liberal Democracy Index after the CDRS screen. Preregistration of a prospective test

**Status:** Hypothesis, preregistered. No result exists. The primary outcomes (regime values for 2026–2030) do not exist yet in any data release.
**Version:** 1.0.0, 2026-12-09.
**Lock:** `prereg.lock` holds the SHA-256 of this file and the UTC time of the lock. A Zenodo DOI is only minted after Thomas Hedlund Leijon approves it himself.
**Owner:** FieldShift Research Institute (FSRI), Thomas Hedlund Leijon. The request came from the owner on 2026-12-09 ("Förregistrera nästa hypotes om LDI-varians"). Decision FSRI-B40.
**Predecessor:** FSRI-DEM-004 (`lab/two-stage-resilience/`, concept DOI 10.5281/zenodo.24983804). Its preregistration, results and locks are not changed by this document.
**Hypothesis IDs:** `DS5-H1` (primary, prospective), `DS5-H2` (secondary, retrospective), `DS5-H3` (secondary, prospective), `DS5-E1` (exploratory).

---

## 0. Why

FSRI-DEM-004 tested a stage-2 score among democracies flagged by the CDRS screen and found no support (Brier difference +0.004, 95 % interval −0.006 to +0.015; `lab/two-stage-resilience/test_results.json`, SHA-256 `9a0e792b…`). Its exploratory analysis DS2-E1, computed once on the confirmatory sample t = 2010–2019, gave one observation that was not part of any hypothesis:

- Before breakdowns (59 flagged country-years with a complete series), the variance of the Liberal Democracy Index over a rolling 10-year window had a mean Kendall trend of 0.23.
- Before non-breakdowns (312 flagged country-years), the same mean was 0.02.
- The trend of the lag-1 autocorrelation did not differ (0.03 against −0.01).

Rising variance before a transition is one of the early-warning signals of critical slowing down (Scheffer et al. 2009). The observation was made after looking at the data, so it proves nothing. This study turns it into a hypothesis that is fixed before any of the data that will test it exist.

## 1. Assumptions (separate from the definitions)

- **A1.** V-Dem Country-Year Full+Others is the source of `v2x_regime` and `v2x_libdem` (LDI). Version 16 (`V-Dem-CY-Full+Others-v16.csv`, SHA-256 `d65f32bacb7b358c58ca9c908424444170058fc283acb625f3a6bce74faa1994`) is used for calibration and for cohort 2025. Later cohorts and the outcomes use later versions under the release rule in §5.
- **A2.** The CDRS screen is taken as it is: recipe v2 (`23_CDRS_VDem_v16/build_cdrs_v2.py`, SHA-256 `4c2f624cabeefa92d086bdde890331ec93703fd9185259c0e928ca17af03ed0a`), warning line W = 0.263 from `calibrate_v2.py` (SHA-256 `488d413833b2b5181863b78ae39367c15945261f64ad0b373feca1818fe7861d`). For 1996–2025 the series is `countries_v2_1996_2025.json` (SHA-256 `805c0fea80de1d18be808d0821e432e2451572e1454db6eb355c6923bc5892f1`). Neither the recipe nor W is re-estimated.
- **A3.** The reserved years 2010–2022 (FSRI-B02, FSRI-B25) are not used by this study for calibration or testing. They were opened once, for FSRI-DEM-004 (FSRI-B36), and the observation in §0 comes from that single run. It is the motivation and is not counted as evidence.
- **A4.** Declared contamination: the investigator has seen the aggregate DS2-E1 numbers in §0 and the DS2-H3 table for base year 2023 (outcomes 2024–2025). No value of the variance signal has been computed for any country-year outside 2010–2019, and none for any cohort in §5.
- **A5.** V-Dem publishes one release a year, usually in March, covering the previous calendar year. If V-Dem stops, renames or redefines `v2x_regime` or `v2x_libdem`, the change is written to `DEVIATIONS.md` before any outcome is read (§7).

## 2. Definitions

**Definition 1 (unit and population).** The unit is a country-year (i, t). The population P is the set of country-years with `v2x_regime`(i, t) ∈ {2, 3} (electoral or liberal democracy) and CDRS(i, t) available.

**Definition 2 (screen).** F = { (i, t) ∈ P : CDRS(i, t) ≥ W }, W = 0.263. A country-year in F is *flagged*.

**Definition 3 (event).** Y(i, t) = 1 if `v2x_regime`(i, t + k) ≤ 1 for some k ∈ {1, 2, 3}; otherwise Y(i, t) = 0. A country-year whose future regime values are missing is left out. This is the event definition of `calibrate_v2.py` and FSRI-DEM-004 with h = 3.

**Definition 4 (LDI series).** L(i, s) = `v2x_libdem`(i, s). The variance signal for (i, t) needs the 19 values L(i, t − 18), …, L(i, t). A country-year with any of them missing has no signal and is left out of every analysis that uses the signal. The number left out is reported.

**Definition 5 (rolling variance).** For m = 1, …, 10 let the window be the 10 years t − 19 + m, …, t − 10 + m, and let v_m be the sample variance of L over the window (divisor 9). The first window ends at t − 9 and the last at t.

**Definition 6 (variance signal).** The variance signal is Kendall's τ_a of the sequence v_1, …, v_10 against its order:

  τ_V(i, t) = Σ_{m<n} sign(v_n − v_m) / 45,

where sign(0) = 0. τ_V ∈ [−1, 1]. A higher value means the variance has risen more consistently over the decade, and is read as more risk. This is exactly the variance part of DS2-E1 in `lab/two-stage-resilience/test.py` (function `e1`, SHA-256 of the file `744cfd15…`), so the definition was fixed by code before this document and is not tuned.

**Definition 7 (probabilities).** Within F:

- p_V = logit⁻¹(a_V + b_V·τ_V) (variance alone, two parameters);
- p_C = logit⁻¹(a_C + b_C·CDRS) (CDRS alone, two parameters);
- p_CV = logit⁻¹(a + b·CDRS + c·τ_V) (both, three parameters).

All are fitted once by maximum likelihood on the calibration sample (§4) and frozen.

**Definition 8 (metrics).** Within F, on flagged country-years with a signal:

- the Brier score of p_V, p_C and p_CV;
- AUC-PR (average precision) of τ_V and of CDRS;
- AUC-ROC of τ_V (the probability that a random event has a higher τ_V than a random non-event, ties counted as one half);
- the base rate π = P(Y = 1 | F, signal available).

## 3. Results that follow from the definitions

**Sats 1 (the signal cannot lower the sensitivity of the screen).** τ_V is used only to rank country-years within F. It removes nothing from F, so the screen's sensitivity |{Y = 1} ∩ F| / |{Y = 1}| is the same with and without the signal.

*Bevis.* No rule in this document moves a country-year out of F on the basis of τ_V. The numerator and the denominator of the sensitivity are therefore unchanged. ∎

**Sats 2 (the signal is invariant to the level and scale of LDI).** If L(i, s) is replaced by α + β·L(i, s) with β ≠ 0, then τ_V(i, t) is unchanged.

*Bevis.* Each v_m is multiplied by β² > 0, and the constant α drops out of a variance. Multiplying every v_m by the same positive number keeps the sign of every difference v_n − v_m, so every term of τ_V is unchanged. ∎

Sats 2 means that a uniform rescaling of LDI between V-Dem releases cannot by itself change the signal. A non-uniform revision of past values can, which is why the release rule in §5 fixes which release is read.

**Sats 3 (the resolution of the signal).** τ_V takes values in { k/45 : k ∈ ℤ, |k| ≤ 45 }, so there are at most 91 distinct values. Ties between country-years are therefore possible, and every rank-based metric must count ties explicitly (Definition 8 counts them as one half).

*Bevis.* Each of the 45 pairs (m, n) adds −1, 0 or +1 to the numerator, so the numerator is an integer between −45 and 45. ∎

## 4. Calibration (1996–2006 only; outcomes up to 2009)

1. **Calibration sample.** Flagged country-years with t = 1996–2006, h = 3, using V-Dem v16 and the CDRS series in A2. This is the same sample frame as FSRI-DEM-004 (357 flagged country-years, 51 events, before the signal's missing values are removed). The LDI series reach back to 1978 at most, which V-Dem v16 covers.
2. **Fitted on it, and nothing else:** the logistic parameters in Definition 7.
3. **Lock.** The parameters, the sample sizes and the number of country-years without a signal are written to `calibration.json`, and its SHA-256 and UTC time to `calibration.lock`. The calibration code refuses to read any year after 2009.
4. **No search.** The window length (10 years), the number of windows (10), the horizon (h = 3) and the trend statistic (Kendall's τ_a) are fixed by Definitions 3–6. No other value is tried for any verdict.

## 5. The prospective test

**Cohorts.** The confirmatory sample consists of the flagged country-years in the three cohorts t = 2025, 2026 and 2027.

**Release rule.**

1. For cohort t, CDRS(i, t), `v2x_regime`(i, t) and τ_V(i, t) are computed from the first V-Dem release that covers year t: v16 for 2025, the next release for 2026, and the one after that for 2027. CDRS for 2026 and 2027 is computed with recipe v2 unchanged and the latest editions of its other sources available at that time. A source that has not yet published year t is treated as missing; the recipe already requires at least three of five layers.
2. The outcomes Y(i, t) for all three cohorts are read from the first V-Dem release that covers 2030 (expected in 2031). That release, and no earlier one, is used for every outcome.

**Prospective lock of each cohort.** As soon as the release for cohort t is out, the cohort's flagged country-years, their CDRS, τ_V, p_V, p_C and p_CV are computed once and written to `cohort_<t>.json`, with SHA-256 and UTC time in `cohort_<t>.lock`. The lock file (hash and time) is committed and pushed to the public repository at once. The cohort file itself is kept outside the repository and is not published before §6.3 has run, because it ranks real countries (as in FSRI-DEM-004 §8). This turns each cohort into a dated forecast whose outcome nobody can know when it is locked.

**Expected size.** In the CDRS series for 2025 (A2), 84 democracies have a CDRS value and 40 are flagged. With three cohorts of similar size and the calibration base rate, the expected number of flagged events is roughly 10–20, and the test may turn out underpowered (§6).

## 6. Hypotheses and decision rules (fixed in advance)

**DS5-H1 (primary, prospective).** Among CDRS-flagged democracies, the variance signal predicts breakdown within three years better than CDRS alone.

- **Primary measure.** ΔB = Brier(p_V) − Brier(p_C) on the confirmatory sample (cohorts 2025–2027). The 95 % interval comes from a country-cluster bootstrap with 2 000 draws and seed 20261209 (Python `random.Random`), taking the values at positions 50 and 1 949 of the sorted draws (counting from 0), as in FSRI-DEM-004.
- **Support.** The upper limit of the interval is below 0, and AUC-PR(τ_V) > AUC-PR(CDRS).
- **No support.** The interval contains 0, or the two conditions point in different directions.
- **Negative result.** The lower limit of the interval is above 0.
- **Too few events.** If the confirmatory sample holds fewer than 10 events, the verdict is still computed but is labelled "underpowered" and is never reported as support on its own.

**DS5-H2 (secondary, retrospective, runs with the calibration).** In the calibration sample (1996–2006), where no variance signal has ever been computed, events have higher τ_V than non-events: AUC-ROC(τ_V) > 0.5, with the lower limit of a country-cluster bootstrap interval (2 000 draws, seed 20261209) above 0.5. It is reported as met or not met. It is a check on older data of the observation in §0, not a forecast, and it cannot confirm DS5-H1.

**DS5-H3 (secondary, prospective).** Adding the signal to CDRS helps: Brier(p_CV) − Brier(p_C) on the confirmatory sample, with the same bootstrap. Reported as an interval and labelled secondary.

**DS5-E1 (exploratory).** The trend of the lag-1 autocorrelation over the same windows, and τ_V with 8- and 12-year windows. Reported next to the results, never part of a verdict.

Negative, "no support" and "underpowered" results are published on the same page and in the same format as any support.

## 7. Order of work and deviations

1. This document is locked (`prereg.lock`) and committed before any code for §4 or §5 is written.
2. The calibration (§4) and DS5-H2 run once, after an owner decision to run them, and are locked in `calibration.lock`.
3. Cohort 2025 is computed and locked under §5 after the calibration lock. Cohorts 2026 and 2027 follow when their releases appear.
4. The confirmatory test (§6, DS5-H1 and DS5-H3) runs once, with the frozen code, after the release covering 2030 is available and after a written owner decision. The result is written to `test_results.json` with its SHA-256 and UTC time. A run whose hashes do not match the locks is refused.
5. Every deviation is written to `DEVIATIONS.md` before the data it concerns are read; a deviation found afterwards is reported as such. Changes of file format in a source, which do not change any value, are recorded there too.
6. No interim verdict. Nothing about DS5-H1 is computed from partial outcomes before step 4.

## 8. Protection against overfitting

- **One signal, defined by existing code.** τ_V is the function that produced the observation, unchanged. The study does not search over windows, lags or thresholds.
- **Few parameters.** Two logistic parameters for each two-parameter model and three for the combined model, all on 1996–2006.
- **Outcomes that do not exist yet.** The primary outcomes lie in 2026–2030. Each cohort is locked before its outcomes can be observed.
- **Reporting.** Every result is given with its number of events and its interval.

## 9. What a result can and cannot show

- **Support** shows that rising LDI variance ranked flagged democracies better than CDRS alone in 2026–2030. It does not show that variance causes breakdown, and it says nothing about a single country without the uncertainty given here.
- **"No support"** does not show that critical-slowing-down signals are useless for democracies. It shows that this signal, with this window, did not help in this period.
- **DS5-H2** on its own can support or weaken the motivation, but never the hypothesis.

## 10. Sources

- Scheffer, M., Bascompte, J., Brock, W. A., Brovkin, V., Carpenter, S. R., Dakos, V., Held, H., van Nes, E. H., Rietkerk, M., & Sugihara, G. (2009). Early-warning signals for critical transitions. *Nature*, 461(7260), 53–59. https://doi.org/10.1038/nature08227
- Boese, V. A., Edgell, A. B., Hellmeier, S., Maerz, S. F., & Lindberg, S. I. (2021). How democracies prevail: democratic resilience as a two-stage process. *Democratization*, 28(5), 885–907. https://doi.org/10.1080/13510347.2021.1891413
- Lührmann, A., & Lindberg, S. I. (2019). A third wave of autocratization is here: what is new about it? *Democratization*, 26(7), 1095–1113. https://doi.org/10.1080/13510347.2019.1582029
- FSRI-DEM-004 preregistration, calibration and confirmatory test, version 1.1.0. Zenodo. https://doi.org/10.5281/zenodo.24987411

The bibliographic data above are the same as those checked for FSRI-DEM-004 on 2026-12-08. The full texts have not been read by FSRI.

## 11. History

- 1.0.0 (2026-12-09): first version, written and locked before any variance signal was computed outside 2010–2019 and before any outcome for 2026–2030 exists.
