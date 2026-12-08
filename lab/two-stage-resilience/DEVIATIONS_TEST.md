# FSRI-DEM-004: deviations and specifications for the confirmatory test (written before the test is run)

This file continues `DEVIATIONS.md` (D1–D7). That file is left unchanged so that the calibration lock, which records
its SHA-256, can still be checked. Preregistration §7.5 asks that deviations are written down before the result is known.
The items below were written and committed on 2026-12-08, after the calibration was locked (`calibration.lock`) and before
`test.py --mode confirm` was run. No country-year after 2009 had been read for stage 2 when they were written.

Owner decision (§7.2): FSRI-B36 (2026-12-08) allows the reserved years 2010–2022 for this test, once, after the locked
calibration, and states how this relates to FS-004 (it amends FSRI-B02 and FSRI-B03 for this test only). Thomas Hedlund
Leijon asked for the run on 2026-12-08 ("Kör det bekräftande testet på 2010–2019").

## T1. Frozen inputs

The test uses `calibration.json` exactly as locked: medians, means and standard deviations, a₂, b₂, a₁, b₁, τ_hi, τ_lo and
the V4-fallback coefficients. Nothing is re-estimated for the primary analysis. Before the test, `test.py` rebuilds the
calibration from the data (years ≤ 2009 only) and refuses to run unless every frozen number is reproduced to 1e-9 (T11).

## T2. Data read

V-Dem v16 (A1) is read for 1946–2022 in `confirm` mode and for 1946–2025 in `h3` mode. V-Party (D1) is read for
elections up to 2019, which is all it covers. CDRS is read from the same file as in the calibration. The inputs are checked
against the checksums of the calibration.

## T3. Missing values in the test sample

Rule M and D6 apply unchanged. A missing V1–V4 in a test country-year is replaced by the calibration median recorded in
`calibration.json`. The number of replaced values is reported.

## T4. Bootstrap

ΔB = Brier(p₂) − Brier(p₁) over the flagged test country-years. Country-cluster bootstrap: the countries in the flagged test
sample, sorted by ISO code, are drawn with replacement as many times as there are countries, and all their flagged
country-years are kept. 2 000 draws with Python's `random.Random(20261208)`. The 95 % interval is the percentile interval:
the 51st and the 1 950th smallest of the 2 000 sorted values.

## T5. Verdict rule as coded

If the lower limit is above 0, the verdict is "negative". Otherwise it is "support" if the upper limit is below 0 and
AUC-PR(S2) > AUC-PR(CDRS). Otherwise it is "no support". If there are fewer than 10 events, "underpowered" is set as well.
AUC-PR is average precision, computed as in `calibrate.py`.

## T6. DS2-H2 as coded

Each part is reported as true or false: PPV(breakdown risk) ≥ 2π; PPV(stressed) < π; the stressed level holds at most 5 %
of the events. An empty level makes its PPV part false.

## T7. Robustness checks that can and cannot be run

- **R1:** run with Freedom House, *Country and Territory Ratings and Statuses 1973–2024* (T8).
- **R3:** run. The fifth variable V5 = 1 if `v2cacamps_osp` > 3, otherwise 0 (T13).
- **R4:** run.
- **R6:** run in two forms: complete cases for V2, and an age limit of 2 years.
- Every robustness variant is calibrated again on the flagged calibration country-years 1996–2006, with the same steps as §5, before it is applied to the test sample. The V4-fallback coefficients stay frozen.
- **R2 (BTI):** not run. No BTI data are in the analysis environment.
- **R5 (factionalism):** not run. No pre-existing coding with full coverage was found.
- **R7 (Mass Mobilization):** not run. Those data are not in the analysis environment.

Robustness checks never change the verdict.

## T8. R1 outcome

The data are the Freedom House status for each country and year under review (`F`, `PF`, `NF`), in the file
`sources/raw/fh/Country_and_Territory_Ratings_and_Statuses_FIW_1973-2024.xlsx` in `23_CDRS_VDem_v16`
(SHA-256 `b17283b2…36be`). The file is read with that folder's `xlsx_reader.py`, and names are matched to ISO codes
as in `build_fh_electoral.py`.

A flagged test country-year enters R1 if its status at t is F or PF and its status is known for t+1 to t+3. Y = 1 if any of
those three years is NF. The frozen S2, p₂ and p₁ are used.

## T9. DS2-E1

For a flagged test country-year, LDI is taken from t−18 to t. For each of the 10 windows of 10 years that end at t−9, …, t,
the sample variance and the lag-1 autocorrelation are computed. The Kendall τ of each series against time is reported as a
mean over events and over non-events. These values never enter S2 or any verdict.

## T10. GDP for DS2-H3

`e_gdppc` in V-Dem v16 ends in 2019. For the base year 2023, V4 uses the latest value of `e_gdppc` at or before 2023
(normally 2019). The confirmatory sample (t ≤ 2019) does not need this rule.

## T11. Checking the code without opening the test years

`test.py --mode selfcheck` reads only 1946–2009. It reproduces the calibration and runs the whole evaluation chain, with
the bootstrap, the robustness variants and E1, on the calibration sample. It writes nothing. The confirmatory run is made
only after the self-check has passed and the code has been committed. It is run once.

## T12. What is published

`test_results.json` holds only aggregates. Per-country rows go to a private folder. After the confirmatory result is locked,
`h3_results.json` lists the level of each of the flagged democracies in 2023, as DS2-H3 asks (§4). These are levels, not
values of the variables.

## T13. Scale of the polarisation variable (R3)

R3 says `v2cacamps` > 3. In V-Dem v16, `v2cacamps` is the latent measurement-model score. In the flagged-calibration years
1996–2006 it never exceeds 2.83, so the indicator would be constant and R3 could not be computed. The self-check (T11) found
this. The threshold 3 refers to V-Dem's answer scale 0–4 ("Yes, to a large extent" = 4). R3 therefore uses `v2cacamps_osp`,
the same variable on the 0–4 scale, with V5 = 1 if `v2cacamps_osp` > 3. This was decided from the calibration years only,
before any test year was read.
