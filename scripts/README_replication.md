# Replication Package

This folder contains the empirical data and analysis scripts that produce
all numerical results reported in the manuscript Tables 1–3.

## Contents

### CSV files (derived results)

**`Hemp_summary_both_definitions.csv`** — produces manuscript Tables 2 and 3.

Six rows: three episode definitions × two magnitude operationalisations.

| Definition | N pairs | Hemp | 95% CI |
|---|---|---|---|
| Liberal (≥2 yr) (abs sum) | 1305 | 1.682 | [1.510, 1.881] |
| Liberal (≥2 yr) (net) | 1305 | 1.962 | [1.709, 2.258] |
| Standard (≥5 yr, ≥0.10) (abs sum) | 35 | 1.551 | [1.359, 1.778] |
| Standard (≥5 yr, ≥0.10) (net) | 35 | 1.576 | [1.366, 1.820] |
| Strict (≥8 yr, ≥0.20) (abs sum) | 10 | 1.727 | [1.462, 2.076] |
| Strict (≥8 yr, ≥0.20) (net) | 10 | 1.706 | [1.429, 2.060] |

Additional columns indicate whether each of five competing hypothesis
values (H = 1, √3/2, √3, 2√3, 3√3) falls within the 95% bootstrap
confidence interval. Only √3 ≈ 1.732 falls within all six CIs; the
four alternatives are excluded in every specification.

**`early_warning_results.csv`** — produces manuscript Table 1.

Test statistics for the critical slowing down analysis:

- Test 1 (above vs below S₂): variance β = −1.47 × 10⁻³ (p = 1.4 × 10⁻¹²⁷);
  AR(1) β = −5.07 × 10⁻² (p = 3.1 × 10⁻²¹). The naïve CSD prediction
  is falsified.
- Test 2 (pre-collapse vs stable, within S ≥ S₂): variance β = +1.26 × 10⁻³
  (p = 2.0 × 10⁻⁶⁶); AR(1) β = +8.14 × 10⁻² (p = 3.1 × 10⁻¹³). The
  refined CSD prediction is supported.
- Test 3 (trend before collapse): variance trend β = 6.71 × 10⁻⁵ (p = 0.086);
  AR(1) trend β = −4.97 × 10⁻³ (p = 0.828).
- Placebo (1000 permutations): variance p = 0.093; AR(1) p = 0.915.

### R scripts (analysis pipeline)

**`hemp_calculation_v3.R`** — computes the recovery–erosion asymmetry
constant ℋ across three episode definitions and two magnitude
operationalisations. Output: `Hemp_summary_both_definitions.csv`.

**`Demshift_analysis.R`** — runs the complete early-warning analysis:
critical slowing down tests (Test 1, Test 2, Test 3), placebo permutations,
and pre-collapse trend analysis. Output: `early_warning_results.csv`.

**`hl_ratio_of_sums.R`** (and the identical **`hl_ratio_of_sums.py`** for
readers without R) — reproduces the headline figure ℋ = 1.724 shown on
fieldshift.org: the sum of all annual increases of `v2x_libdem` divided by
the sum of all annual decreases, 1789–2024. Output: `HL_ratio_of_sums.csv`.
See the next section for why this number differs from the ones above.

## Which number is ℋ = 1.724? Three estimators of one question

All three ask the same question – *is democratic recovery larger than the
erosion before it?* – but they measure it in different ways, so they give
different numbers. None of them is wrong; they answer slightly different
versions of the question.

| Estimator | What is divided by what | Script | Result |
|---|---|---|---|
| **D4, ratio of sums** (most likely source of the headline 1.724, see note) | all annual increases ÷ all annual decreases, every country and year 1789–2024 | `hl_ratio_of_sums.R` / `.py` | 109.38 / 63.46 = **1.724** (published) |
| **D3, paired episodes** | mean size of a recovery episode ÷ mean size of the erosion episode just before it | `hemp_calculation_v3.R` | **1.55–1.96** depending on episode definition (table above) |
| **Same as D4, Freedom House data** | as D4, on Freedom House instead of V-Dem | (dashboard, FIW comparison) | **0.97** – no asymmetry |

**Source of 1.724 (found 2026-12-01).** The earliest document, "The
Hedlund-Leijon Law of Democracy" (20 March 2026), states the method: every
year-to-year change in `v2x_libdem`, V-Dem **v15**, 1789–2024 (202 countries,
25,709 observations), ignoring changes smaller than **0.01**; all increases
summed (109.4) and all declines summed (63.5). 1.724 is the **median of a
country bootstrap** (point ratio 1.73). This is definition D4 with a 0.01
threshold, and it is a ratio of magnitudes, not of time. The separate time
ratio 8.3 / 4.7 = 1.77 comes from V-Dem's ERT episodes. The scripts use the
0.01 threshold by default; V-Dem v16 revises earlier years, so a small
difference from 1.724 is expected.

**Reproduction on V-Dem v16 (run 2026-12-01, `hl_ratio_of_sums.py`).**

| Setting | Σ increases | Σ declines | ℋ | 95 % country bootstrap |
|---|---|---|---|---|
| Source method: changes ≥ 0.01 | 103.77 | 61.63 | **1.684** | 1.577–1.809 |
| Every change counted | 120.01 | 72.65 | 1.652 | 1.558–1.759 |
| Published (V-Dem v15) | 109.38 | 63.46 | 1.724 | 1.53–1.96 |

The published 1.724 lies inside the interval from v16, so the figure is
reproduced within its uncertainty but not to the third decimal. The likely
reason is the data version: v16 revises earlier years. With V-Dem data the
asymmetry is clearly above 1 in every setting tried (1.62–1.78 across
year ranges, indices and gap handling).

**Earlier note on the source of 1.724.** The two source documents describe the
same pair of numbers differently: K1 as a ratio of mean episode sizes (D3),
K2 as 109.38 / 63.46, a ratio of sums of annual changes (D4). Proposition
S1 in `hl_calc.html` shows that one pair of numbers cannot be both unless
the number of recovery and erosion episodes is equal. `hl_ratio_of_sums`
tests the K2 reading. If it reproduces 109.38 / 63.46, the headline figure
is D4; if not, the source of 1.724 remains unresolved and is reported as
such.

### Definition, proposition and proof

**Definition (D4).** For country *c* with an unbroken series of years
*t₀, …, t₁*, let Δ(c,t) = D(c,t) − D(c,t−1). Then
ℋ₂ = Σ Δ⁺ / Σ |Δ⁻|, where Δ⁺ are the positive and Δ⁻ the negative changes,
pooled over all countries and years.

**Proposition.** Σ Δ⁺ − Σ |Δ⁻| = Σ_c [D(c,t₁) − D(c,t₀)], so
ℋ₂ = 1 + N / Σ |Δ⁻|, where N is the net change summed over countries.

**Proof.** For each country the annual changes telescope:
Σ_t Δ(c,t) = D(c,t₁) − D(c,t₀). Every Δ is either positive, negative or
zero, so Σ_t Δ(c,t) = Σ Δ⁺(c) − Σ |Δ⁻(c)|. Summing over countries gives the
first identity; dividing by Σ |Δ⁻| gives the second. ∎

### What this means in plain words

- ℋ₂ = 1.724 says that, added up over two centuries and about 200 countries,
  democracy rose by 109 index points and fell by 63. Because the world as a
  whole became more democratic over 1789–2024, the rises must outweigh the
  falls. **D4 therefore measures the long-run upward trend at least as much
  as an asymmetry between falling and recovering.**
- D3 is closer to the question "after a country falls, does it climb back
  further than it fell?", because it compares each erosion with the recovery
  that follows. With V-Dem it gives 1.55–1.96, all above 1, which is the
  stronger evidence for the asymmetry.
- With Freedom House data the asymmetry disappears (0.97). The result
  depends on how democracy is measured, and that is an open question.
- The scripts print a check of the identity above, so anyone can see it
  hold in the data.

**Status of the reproduction.** The Python version has been tested on
synthetic data (the identity check holds). Neither version has yet been run
on V-Dem v16 by anyone other than the author; if your run does not give
109.38 / 63.46 = 1.7236, please report the difference (V-Dem version, year
range or handling of gaps in a country's series) via REPLICATION_CALL.md.

## Reproducing the analysis

### Prerequisites

- R version 4.0 or higher
- V-Dem Country-Year Full+Others Dataset v16 (filename:
  `V-Dem-CY-Full+Others-v16.csv`). Available after registration at
  https://v-dem.net/data/
- R packages: tidyverse, zoo, sandwich, lmtest, ggplot2, patchwork

### Steps

1. Place `V-Dem-CY-Full+Others-v16.csv` in the working directory.
2. Run `hemp_calculation_v3.R` to produce `Hemp_summary_both_definitions.csv`.
3. Run `Demshift_analysis.R` to produce `early_warning_results.csv`.
4. Run `hl_ratio_of_sums.R` (or `python hl_ratio_of_sums.py`) to reproduce ℋ = 1.724.

Each script is self-contained and reads V-Dem v16 directly.

### Verification

After running both scripts, the produced CSV files should match the
versions included in this folder to within numerical precision. Any
substantive deviation indicates either a different V-Dem version, missing
packages, or modified script parameters.

## Contact

For questions about replication or to report issues:

Thomas Hedlund Leijon  
FieldShift Research, Stockholm  
thomas@fieldshift.org
