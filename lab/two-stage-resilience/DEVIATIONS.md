# FSRI-DEM-004: deviations and specifications (written before the calibration was run)

Preregistration v1.0.0 (`PREREGISTRATION.md`, SHA-256 in `prereg.lock`, DOI 10.5281/zenodo.24983805) is unchanged.
Its §7.5 asks that any deviation is written down before the result is known. The items below were written and committed
on 2026-12-08, before `calibrate.py` was run for the first time. Owner decision: Thomas Hedlund Leijon asked for the
calibration on 2026-12-08 ("Genomför detta: Nästa forskningssteg är kalibreringen på 1996–2009"), after FSRI-B35 and FSRI-B36.

## D1. V-Party is read from its CSV export

A2 names `vparty.RData` (SHA-256 `a4bde75e…b964`). No R reader is available in the analysis environment, so the
calibration reads `vparty.csv`, the CSV export of the same file made for FS-ADS-010 and kept next to it
(SHA-256 `5f15a14736aa226fab0bbd3ac63db0ea5a57fa5ef8f03f3c1e383128ce0f26b0`, 11 898 rows, last election year 2019).
The variables used are `country_text_id`, `year`, `v2pagovsup` and `v2xpa_antiplural`.

## D2. Income measure

A4 names `data/worldbank_1996_2009.json`, but that file holds governance indicators and military and education
spending, not GDP per capita. The income measure is therefore `e_gdppc` (GDP per capita, in the V-Dem v16 file
of A1, the same file that gives all other V-Dem variables). V4 uses log(`e_gdppc`).

## D3. Unit of the split-population model

§5.3 says "democratic country-years 1996–2009, with breakdown the following year as the event". For t = 2009 the
event lies in 2010, which is reserved (A5). The unit is therefore the democratic country-years t = 1996–2008, with the
event in t + 1 ≤ 2009. No regime value after 2009 is read.

## D4. Specification of the split-population model (not fixed in the preregistration)

- **Spells.** A spell is a run of consecutive democratic years (`v2x_regime` ∈ {2, 3}) of one country inside t = 1996–2008.
  A spell ends with an event if `v2x_regime`(t + 1) ≤ 1; otherwise it is censored.
- **Consolidation.** Each spell is consolidated with probability 1 − δ, where δ = logit⁻¹(γ₀ + γ₁·log GDP + γ₂·presidential
  + γ₃·autocracy years / 10), with the covariates of the first year of the spell inside the window.
- **Hazard.** An unconsolidated spell breaks down in each year with the constant probability λ = logit⁻¹(β₀).
- **Likelihood.** A spell with n years and an event: δ·(1 − λ)^(n−1)·λ. A censored spell: (1 − δ) + δ·(1 − λ)^n.
- **Fit.** Maximum likelihood with Newton steps on numerical derivatives, from γ = 0, β₀ = logit(event share).
- **Identification check.** The fit counts as not identified, and V4-fallback is used (§5.3), if the optimiser does not
  converge, if the mean δ over the spells is below 0.01 or above 0.99, or if the Hessian of the negative log-likelihood
  is not positive definite.
- **V4.** V4(i, t) = δ evaluated with the covariates of (i, t).

## D5. Covariate details

- **Presidential.** `v2exhoshog` ≥ 0.5 counts as 1 (V-Dem codes it 0 or 1).
- **Autocracy years.** The number of years from 1946 to the year before the start of the current democratic run
  (which may begin before 1996) with `v2x_regime` ≤ 1. Years without a V-Dem value count as 0.
- **Senior governing party (V2).** Rows with `v2pagovsup` = 0. If an election has more than one such row, their mean is used.

## D6. Missing values outside Rule M

Rule M covers V2. A missing V1, V3 or V4 in a flagged calibration country-year is replaced by the median of that
variable among the flagged calibration country-years, and the number of replaced values is reported. A country-year
without CDRS or without a known outcome is left out, as in Definition 2.

## D7. What is published

`calibration.json` holds only parameters, thresholds, medians, means and standard deviations, sample sizes and
in-sample summary measures. No stage-2 value of a real country is written to the repository or the website before the
confirmatory test (§8).
