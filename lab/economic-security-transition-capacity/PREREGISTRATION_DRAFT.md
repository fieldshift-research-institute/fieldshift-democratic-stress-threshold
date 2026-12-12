# Preregistration draft: unemployment insurance design and realized transition capacity

**Status:** DRAFT, version 0.1.0, 2026-12-12.

This is not a registered preregistration. It has no external registration and no identifier (no DOI, no OSF ID). Registering it, or publishing it, needs a new owner decision (FSRI-B45 (4)). It records the plan before any data are requested, so that later deviations can be seen. No data have been requested, received or analysed.

Prior knowledge has to be disclosed. The hypotheses were written after the author had read:
- the rules in SFS 2024:506 and 2024:1350;
- an unemployment fund's descriptive report (October 2026) on benefit days used;
- a union's member survey (August 2026);
- an opinion piece.

None of these is an estimate of a reform effect.

## 1. Questions and estimands

- **Primary outcome.** Work started within 180 days of first benefit payment that lasts at least 90 days (sustainable employment).
- **Primary estimand.** The intention-to-treat effect of being covered by the rules in force from 1 October 2025 (`SE-UI-2025-10`), compared with being covered by the earlier rules. It is measured on the primary outcome, in the population of newly unemployed people who meet the income condition.
- **Secondary outcomes:**
  - time to any employment;
  - exit to other support;
  - exit from the labour force;
  - education;
  - recurrent unemployment within 12 months;
  - job match (a change of occupation or wage relative to the earlier job).
- **Mechanism outcomes.** These are measured separately and never combined into an index:
  - search intensity;
  - search quality (breadth, fit, applications to jobs matching qualifications);
  - liquid buffer.

## 2. Hypotheses

H1 to H8 are recorded in `evidence.jsonl` with status PROPOSED and design EXPLORATORY. All tests are two-sided. A hypothesis is rejected if a two-sided equivalence test (TOST) with the stated smallest effect of interest (SESOI) shows an effect within the equivalence margin, or if the estimate has the opposite sign. H5 (democratic capacity) waits for the democratic capacity model and is not part of this plan.

## 3. Designs

1. **Primary: event study (staggered difference-in-differences).** The design uses the transitional rule: a benefit period that started before 1 October 2025 continues under the earlier rules. Compare cohorts with first payment before and after that date, with event time relative to the first payment. The estimator is robust to heterogeneous effects across cohorts, with cohort and calendar-month fixed effects. Local demand (vacancies per unemployed person by region and occupation) enters as a time-varying covariate.
2. **Duration model with competing risks.** Exit to E, T, K, A and X, with duration dependence. This is a cumulative-incidence analysis, not a naive Kaplan–Meier per exit.
3. **Regression discontinuity around 1 October 2025.** This is used only if a density test shows no sorting of the timing of first payment around the date and pre-reform covariates are balanced. Otherwise it is dropped and the drop is reported.

**Not done:** comparisons of people still unemployed at day 100 or day 200. Selection makes such comparisons invalid (MODEL.md, Proposition 2.4).

## 4. Measures and codebook

Variables, as in the owner's memo:
- `policy_version`
- `benefit_days_used`
- `liquid_assets`
- `essential_costs`
- `search_hours`
- `stress_scale`
- `employment_90d`
- `other_benefit`
- `labour_force_exit`
- `evidence_status`
- `missing_reason`

Missing values are coded as missing with a reason, never as zero. Stress is treated as a mediator, not a control variable.

## 5. Sample size and power

To be set from a simulation with the M2 transition model and the M3 channel model, using fixed seeds before data access. Synthetic parameter recovery (MODEL.md, section 5) shows that a logistic channel coefficient of 0.5 is recovered without bias at n = 2000 when capacity is measured without error. With measurement error (sd 0.5), it is attenuated by about 0.09. Validated capacity measures are therefore a condition for the mechanism analysis.

## 6. Multiple testing

The primary hypothesis H1 is tested at α = 0.05. Secondary outcomes and subgroup analyses (H7) use a Holm correction within each family. Exploratory results are labelled as such.

## 7. Robustness and falsification

- Placebo reform dates: 1 October 2023 and 1 October 2024.
- Placebo outcomes that the reform cannot affect.
- Leave-one-region-out analyses.
- Alternative definitions of sustainable employment: 60 and 120 days.
- Bounds for exits with missing destination.

The synthetic falsification tests A to J in `model.py` must pass on the analysis code before it is run on real data.

## 8. Data access and ethics

Nothing is requested yet. Register data would need:
- approval from the data owners;
- an ethics review;
- a data protection impact assessment.

No survey is planned before an owner decision, and `ICD_DATA_COLLECTION` stays false.

## 9. Deviations

Every deviation from this draft is recorded with date and reason in MODEL.md, section 7, or in a successor document.
