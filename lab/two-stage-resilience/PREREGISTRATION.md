# FSRI-DEM-004: A second signal after the CDRS screen. Preregistration of a two-stage model

**Status:** Hypothesis, preregistered. No result exists, and no test data has been opened.
**Version:** 1.0.0, 2026-12-08.
**Lock:** `prereg.lock` holds the SHA-256 of this file and the UTC time of the lock. A Zenodo DOI is only minted after Thomas Hedlund Leijon approves it himself.
**Owner:** FieldShift Research Institute (FSRI), Thomas Hedlund Leijon. The request came from the owner on 2026-12-08 ("Yes, preregister").
**Lab:** planned module `FSRI-LAB-TWO-STAGE` in the DemShift Lab. Tool `FSRI-TOOL-TWO-STAGE` (synthetic demonstration only).
**Hypothesis IDs:** `DS2-H1` (primary), `DS2-H2` and `DS2-H3` (secondary), `DS2-E1` (exploratory).

---

## 0. Why

The CDRS early-warning screen catches the breakdowns it is meant to catch. Its specificity, however, is low.

- **Data:** CDRS v2 with V-Dem v16. The warning line W = 0.263 was calibrated on base years 1996–2006, with h = 3.
- **Test setup:** 88 democracies in 2023, with 2024–2025 as the outcome window.
- **Recall:** all 7 democracies that became autocracies were above W (sensitivity 7/7).
- **False alarms:** 38 of the 81 democracies that stayed stable were also above W (specificity 43/81 = 0.531).
- **Precision:** among the 45 flagged countries, only 7 broke down, a hit rate of 7/45 ≈ 0.156.

Source: `FieldShift_FS-ADS-002_Claude_2026-11-21/23_CDRS_VDem_v16/results/kalibrering_v2.json` (SHA-256 `503a162c…35bf5`), produced by `calibrate_v2.py` (SHA-256 `488d4138…7861d`).

Boese et al. (2021) describe democratic resilience as two separate stages: (1) whether an autocratization episode starts at all (onset resilience) and (2) whether a democracy that has entered such an episode avoids breakdown (breakdown resilience). CDRS is read here as stage 1: a broad screen whose high sensitivity is to be kept. The question in this study is whether a small, fixed set of stage-2 variables can rank the flagged democracies so that precision rises while no breakdown is lost from the screen.

## 1. Assumptions (separate from the definitions)

- **A1.** V-Dem v16 Country-Year Full+Others (`V-Dem-CY-Full+Others-v16.csv`, SHA-256 `d65f32bacb7b358c58ca9c908424444170058fc283acb625f3a6bce74faa1994`) is the source for regime type, LDI, constraints on the executive and the robustness variables.
- **A2.** V-Party version 2 (February 2022), read from `vparty.RData` in the vdemdata package (SHA-256 `a4bde75e84c01ddfe5fc1fe8b32a87df2c13158eb658769f8a4ceb8f3ca5b964`), is the source for anti-pluralism. Its expert-coded data cover elections from 1970 to 2019. No later V-Party version is used in this study, even if one is released before the test is run.
- **A3.** The CDRS series and the warning line W = 0.263 are taken as they are and are not re-estimated. The CDRS series is `countries_v2_1996_2025.json` from `23_CDRS_VDem_v16`, with the screen rule CDRS(t) ≥ W from `calibrate_v2.py`.
- **A4.** World Bank GDP per capita (`data/worldbank_1996_2009.json`; for test years, the corresponding World Bank series) is the income measure.
- **A5.** The 2010–2022 country-years are reserved for FS-004 (FSRI-B02, FSRI-B25). The study design is written without opening them, and they are opened only through §7.
- **A6.** Declared contamination: according to `12_desinformation_FS-ADS-005/README_materialpaket.md`, the August 2026 work used V-Dem libdem and polyarchy for 2010–2025. The 2010–2022 period is therefore not untouched in an absolute sense. The investigator has seen published aggregate CDRS results but no stage-2 variables for 2010–2022.

## 2. Definitions

**Definition 1 (unit and population).** The unit is a country-year (i, t). The population P is the set of country-years with V-Dem `v2x_regime`(i, t) ∈ {2, 3} (electoral or liberal democracy) and with CDRS(i, t) available.

**Definition 2 (event).** Y(i, t) = 1 if `v2x_regime`(i, t + k) ≤ 1 for some k ∈ {1, …, h}; otherwise Y(i, t) = 0. A country-year where a future regime value is missing is left out. This is the event definition in `calibrate_v2.py`.

**Definition 3 (stage 1: screen).** F = { (i, t) ∈ P : CDRS(i, t) ≥ W }, with W = 0.263. A country-year in F is *flagged*.

**Definition 4 (stage-2 variables).** For a flagged country-year, the four primary variables are defined below. The sign of each is fixed in advance so that a higher value means more risk.

| Var | Name | Definition | Sign | Source and motivation |
|---|---|---|---|---|
| V1 | Direction and speed | ΔLDI₃ = LDI(t) − LDI(t − 3), with LDI = V-Dem `v2x_libdem`. Risk = −ΔLDI₃. | − | An ongoing decline is the strongest marker of an autocratization episode that is already under way (Lührmann & Lindberg 2019; Boese et al. 2021). |
| V2 | Anti-pluralism in the governing party | V-Party `v2xpa_antiplural` for the senior governing party (`v2pagovsup` = 0) at the most recent election covered by V-Party at or before t. Missing values follow Rule M below. | + | Anti-pluralist parties in government are the main actors of autocratization (Medzihorsky & Lindberg 2024). |
| V3 | Constraints on the executive | C = mean of V-Dem `v2x_jucon` (judicial constraints) and `v2xlg_legcon` (legislative constraints) at t. Risk = −C. | − | Boese et al. (2021) single out judicial constraints on the executive as decisive for breakdown resilience. Laebens & Lührmann (2021) point to accountability, which is tested in robustness check R4. |
| V4 | Not consolidated | 1 − P(consolidated), from a split-population model (Svolik 2008). The covariates are log GDP per capita at t, a presidential executive (V-Dem `v2exhoshog` = 1: head of state is also head of government) and the number of years of autocracy (`v2x_regime` ≤ 1) from 1946 to the start of the current democratic spell. The model is estimated only on democratic country-years 1996–2009 (§5). | + | Svolik (2008) shows that the risk of authoritarian reversal is concentrated among unconsolidated democracies, and that income, executive type and an authoritarian past predict which democracies are consolidated. |

**Rule M (missing V-Party values; coverage ends in 2019).**

1. V2 takes the value from the most recent covered election e ≤ t, provided that t − e ≤ 6. A value more than 6 years old counts as missing. Six years matches the longest regular term of a legislature.
2. For the base year t = 2023, the covered elections are those in 2017–2019. Anything older is missing.
3. A missing V2 is replaced by the median of V2 among the flagged country-years in the calibration sample. The number of replaced values is reported for each sample.
4. Robustness R6 repeats the analysis on complete cases only, and with the age limit lowered to 2 years.
5. Known limitation: a value carried forward may describe a party that is no longer in government. This cannot be checked inside V-Party v2 after 2019.

**Definition 5 (stage-2 score).** Let z_j be variable V_j with its sign applied and then standardised with the mean and standard deviation of the flagged country-years in the calibration sample. Then

  S2(i, t) = (z₁ + z₂ + z₃ + z₄) / 4.

The weights are equal and fixed in advance, not estimated. With few events, equal weights overfit less than fitted coefficients, because no parameter of S2 is chosen with outcome data. The standardisation uses only the variables, not the outcome.

**Definition 6 (probabilities for the Brier score).** p₂ = logit⁻¹(a₂ + b₂·S2). For the comparator, p₁ = logit⁻¹(a₁ + b₁·CDRS). Both are fitted by maximum likelihood on the flagged calibration country-years. Each model has exactly two parameters, so the comparison is fair.

**Definition 7 (three levels among the flagged).** Two thresholds are fixed on the calibration sample:

- τ_hi = the highest S2 threshold at which at least 80 % of the flagged calibration events have S2 ≥ τ_hi;
- τ_lo = the highest S2 threshold at which at least 95 % do.

A flagged country-year is placed in one of three levels:

- **Breakdown risk** if S2 ≥ τ_hi;
- **In decline** if τ_lo ≤ S2 < τ_hi;
- **Stressed** if S2 < τ_lo.

The rule for τ_lo mirrors the lead-time line c_L in `calibrate_v2.py`.

**Definition 8 (metrics).** All metrics are computed within F:

- PPV for each level and for the two upper levels together;
- AUC-PR for S2 and for CDRS;
- the Brier score for p₂ and p₁;
- specificity at the fixed sensitivities 0.80 and 0.95, using the calibration thresholds τ_hi and τ_lo without re-tuning;
- the base rate π = P(Y = 1 | F).

## 3. Results that follow from the definitions

**Sats 1 (stage 2 cannot lower the sensitivity of the screen).** Stage 2 only sorts country-years within F and removes nothing from F. The sensitivity of the screen, |{Y = 1} ∩ F| / |{Y = 1}|, is therefore the same with and without stage 2.

*Bevis.* The levels in Definition 7 partition F. Every flagged country-year stays flagged, so the numerator and the denominator are unchanged. ∎

**Sats 2 (the levels share the base rate).** Let n_k and PPV_k be the number of country-years and the PPV of level k. Then Σ_k n_k·PPV_k / Σ_k n_k = π. So if the upper level has a PPV above π, some lower level must have a PPV below π.

*Bevis.* Σ_k n_k·PPV_k is the number of events in F, and Σ_k n_k = |F|. Their ratio is π by definition. ∎

Sats 2 explains why a single level with high PPV is not enough as a result on its own. The test asks whether the sorting separates the levels, not whether one level happens to look good.

## 4. Hypotheses and decision rules (fixed in advance)

**DS2-H1 (primary).** Among CDRS-flagged democracies, the stage-2 score predicts breakdown better than CDRS alone.

- **Primary measure.** ΔB = Brier(p₂) − Brier(p₁) on the confirmatory sample. The 95 % interval comes from a country-cluster bootstrap with 2 000 draws and seed 20261208.
- **Support.** The upper limit of the interval is below 0, and AUC-PR(S2) > AUC-PR(CDRS).
- **No support.** The interval contains 0, or the two conditions point in different directions.
- **Negative result.** The lower limit of the interval is above 0, meaning stage 2 is worse than CDRS alone.
- **Too few events.** If the confirmatory sample holds fewer than 10 events, the verdict is still computed but is labelled "underpowered". It is then never reported as support on its own.

**DS2-H2 (secondary).** PPV(breakdown risk) ≥ 2π. At the same time, PPV(stressed) < π, and the stressed level must not contain more than 5 % of the events. Each part is reported separately as met or not met.

**DS2-H3 (secondary, descriptive, not blind).** On base year 2023 with outcomes in 2024–2025 (h = 2, the 7 known breakdowns and 81 stable democracies), the following are reported:

- the levels of the 45 flagged democracies;
- how many of the 7 breakdowns fall in each level;
- the number of stable democracies in each level.

These outcomes are already known, so DS2-H3 can neither confirm nor refute anything. It is reported as an illustration of what the frozen rule gives.

**DS2-E1 (exploratory).** Critical slowing down (Scheffer et al. 2009): the variance and lag-1 autocorrelation of LDI over a rolling 10-year window up to t, and their Kendall trend. These are reported next to S2 and never enter S2 or any verdict.

Negative and "no support" results are published on the same page and in the same format as any support.

## 5. Calibration (1996–2009 only)

1. **Calibration sample.** Flagged country-years with t = 1996–2006 and h = 3, so the outcomes reach at most 2009. This matches the calibration of W.
2. **Steps run on the calibration sample:**
   - standardisation of V1–V4;
   - the split-population model for V4;
   - the logistic fits in Definition 6;
   - the thresholds τ_hi and τ_lo.
3. **Split-population model.**
   - Unit: democratic country-years 1996–2009, with breakdown the following year as the event.
   - Fit: maximum likelihood.
   - Fallback: if the consolidated fraction is not identified (a fraction at 0 or 1, or a Hessian that is not positive definite), V4 is replaced by the predicted probability from an ordinary logistic regression of breakdown on the same covariates. This is called V4-fallback, and it is reported.
   - Svolik's own estimation window (up to 2001) is not reused, because only 1996–2009 may be used here.
4. **Lock.** The parameters, thresholds and sample sizes are written to `calibration.json`, and its SHA-256 and UTC time to `calibration.lock`, before any test country-year is opened.
5. **No search.** No threshold, weight, variable choice or horizon is searched for, apart from the two thresholds defined in Definition 7.

## 6. Robustness (does not change the verdict)

- **R1, outcome outside V-Dem.** The outcome is replaced with a drop in the Freedom House Freedom in the World status from Free or Partly Free to Not Free within h years (`sources/raw/fh`). This guards against shared measurement error between CDRS and the outcome.
- **R2, executive constraints outside V-Dem.** V3 is replaced with BTI "Rule of Law" (biennial, with values carried forward at most 2 years). Country-years without BTI coverage drop out of R2.
- **R3, polarisation.** A fifth variable is added: V-Dem `v2cacamps` > 3 (pernicious polarisation, following McCoy & Press 2022). It is reported both as an extra variable and alone.
- **R4, accountability.** V3 is replaced with the mean of `v2x_veracc`, `v2x_horacc` and `v2x_diagacc` (Laebens & Lührmann 2021).
- **R5, factionalism (Goldstone et al. 2010).** This runs only if a pre-existing coding with full coverage of the calibration and test years can be found. If none exists, R5 is reported as not run.
- **R6, V-Party missing values.** As described under Rule M.
- **R7, protest data.** Mass Mobilization project counts in year t are added as a fifth variable. This is only possible for t ≤ 2020, so R7 covers only the confirmatory sample.

## 7. Confirmatory test and when it runs

1. **The confirmatory sample** consists of the flagged country-years with t = 2010–2019 and h = 3, so the outcomes reach at most 2022. These years are reserved for FS-004.
2. **Thomas decides first.** The test is run only after a written owner decision, which must also say how it relates to FS-004's own plan.
3. **Execution:**
   - one run with the frozen code and `calibration.json`;
   - the result is written to `test_results.json`, with SHA-256 and UTC time;
   - if the hashes do not match the locks, the run is refused.
4. **DS2-H3.** It needs V1 for 2023, and so LDI for 2020. It therefore runs only in the same session as the confirmatory test, after the confirmatory result has been locked.
5. **Deviations.** Any deviation from this plan is written to `DEVIATIONS.md` before the result is known. A deviation found afterwards is reported as such.
6. **No FS-004 protocol exists.** No locked FS-004 document with its own test rules has been found. "According to FS-004's rules" is therefore made concrete in this document:
   - the reserved years are not used before the owner decides;
   - there is one primary comparison, with a country-cluster bootstrap interval for a Brier difference (as in the V&V v0.2 design in `fieldshift-principle-manuscript.html`);
   - secondary measures are reported without correction but are labelled secondary.

## 8. Protection against overfitting

- **Few, fixed choices.** There are 4 variables, all chosen and given a sign in advance, with equal weights. Only 2 thresholds and 2 × 2 logistic parameters are estimated, and all of them on 1996–2009.
- **No searching.** No threshold is searched for on test data.
- **Few events.** The secondary sample has only 7 events, and the number of events in the confirmatory sample is unknown until the test is run. Every result is reported with its number of events and its interval.
- **No real-country stage-2 values before the test.** No stage-2 value for a real country is published before the confirmatory test has been run and locked. The lab page uses synthetic data only.

## 9. What a result can and cannot show

- **Support** shows that these four fixed variables rank flagged democracies better than CDRS alone in 2010–2022. It does not show that the variables cause breakdown, and it does not show that the levels can be applied to a particular country without the uncertainty given here.
- **"No support"** does not show that a second stage is pointless. It shows that this specification did not help.
- **DS2-H3** can never be used as evidence, because its outcomes were known when this plan was written.

## 10. Sources (bibliographic data checked against Crossref and the V-Dem Institute, 2026-12-08)

- Boese, V. A., Edgell, A. B., Hellmeier, S., Maerz, S. F., & Lindberg, S. I. (2021). How democracies prevail: democratic resilience as a two-stage process. *Democratization*, 28(5), 885–907. https://doi.org/10.1080/13510347.2021.1891413
- Laebens, M. G., & Lührmann, A. (2021). What halts democratic erosion? The changing role of accountability. *Democratization*, 28(5), 908–928. https://doi.org/10.1080/13510347.2021.1897109
- Svolik, M. (2008). Authoritarian reversals and democratic consolidation. *American Political Science Review*, 102(2), 153–168. https://doi.org/10.1017/S0003055408080143
- Medzihorsky, J., & Lindberg, S. I. (2024). Walking the talk: How to identify anti-pluralist parties. *Party Politics*, 30(3), 420–434. https://doi.org/10.1177/13540688231153092
- Morgan, R. K., Beger, A., & Glynn, A. (2019). *Varieties of forecasts: Predicting adverse regime transitions*. V-Dem Working Paper 2019:89. V-Dem Institute.
- Goldstone, J. A., Bates, R. H., Epstein, D. L., Gurr, T. R., Lustik, M. B., Marshall, M. G., Ulfelder, J., & Woodward, M. (2010). A global model for forecasting political instability. *American Journal of Political Science*, 54(1), 190–208. https://doi.org/10.1111/j.1540-5907.2009.00426.x
- Nord, M., & Lindberg, S. I. (2025). *U-turns: The hope for democratic resilience*. V-Dem Policy Brief No. 42. V-Dem Institute.
- Lührmann, A., & Lindberg, S. I. (2019). A third wave of autocratization is here: what is new about it? *Democratization*, 26(7), 1095–1113. https://doi.org/10.1080/13510347.2019.1582029
- Scheffer, M., Bascompte, J., Brock, W. A., Brovkin, V., Carpenter, S. R., Dakos, V., Held, H., van Nes, E. H., Rietkerk, M., & Sugihara, G. (2009). Early-warning signals for critical transitions. *Nature*, 461(7260), 53–59. https://doi.org/10.1038/nature08227
- McCoy, J., & Press, B. (2022). *What happens when democracies become perniciously polarized?* Carnegie Endowment for International Peace.

Note on the request: the first draft of the request gave 10.1080/13510347.2021.1928081 for Boese et al. (2021). That DOI belongs to Merkel & Lührmann (2021), "Resilience of democracies: responses to illiberal and authoritarian challenges", in the same issue. The correct DOI is given above. The full texts have not been read by FSRI. Only the bibliographic data were checked.

## 11. History

- 1.0.0 (2026-12-08): first version, written and locked before any calibration or test data was opened.
