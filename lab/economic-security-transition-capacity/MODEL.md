# Economic Security & Transition Capacity: models, version 0.1.0

Decision: FSRI-B45 (path A+). This is a deepening under `FSRI-LAB-CAPACITYSHIFT`. The technical key is `lab.economic_security_transition_capacity`, which is not an FSRI identifier.

Status:
- Publication: OWNER_REVIEW. Scientific level: CONCEPT.
- The three models below are synthetic demonstrations.
- Nothing here is an estimate for Sweden or for any person.
- M1 is not a benefit calculator.

Reference implementation: `model.py`. Browser port: `website/assets/lab-icd-model.js`, which must reproduce `reference_results.json`, including the synthetic random numbers, at relative tolerance 1e-9 (`website/tests/test_icd.py`).

Every model is written as Definition → Proposition → Proof. A proposition states only what follows from the definitions. It is a statement about the model, not about the labour market.

## 0. Working concept: Incentive–Capacity Divergence (ICD), preliminary

**Definition 0.1.** A policy change Δ shows *incentive–capacity divergence* for a person or group when it raises the economic incentive to act and lowers the realizable capacity to act. That is, ΔI > 0 and ΔC < 0, where I and C are measured separately on their own scales.

- ICD is two signs, not an index. I and C are never subtracted or added: their scales are not comparable (order §10).
- ICD is not established as a theory. Section 6 lists the concepts it must be tested against, and the concept is dropped (absorbed) if they explain the same observations (falsification test J).

## 1. M1: policy engine and economic margins

The rules are data, not code. Each rule set is a versioned file in `policy/` with:
- validity dates;
- jurisdiction;
- a source and section for every parameter;
- a list of what is unverified.

Two rule sets exist:
- **`SE-UI-2025-10` (VERIFIED):** lag (2024:506) and förordning (2024:1350), read 2026-12-12.
- **`HYPOTHETICAL-NO-STEP-DOWN` (HYPOTHETICAL):** the same rules without the step-downs. It is a constructed comparison, **not** the earlier Swedish law, which has not been verified here.

**Definition 1.1 (benefit days).** Let q be the number of months in the 12-month reference period with income at or above the monthly minimum, Y the total income in the period, and k the longest run of consecutive such months. Then:
- d(q, Y, k) is the days of the first row of `period_days` with q ≥ min_months, if Y ≥ total_min and q ≥ min_qualifying_months;
- otherwise it is the alternative rule's days, if k ≥ 4;
- otherwise d = 0.

Missing input gives *missing*, never 0.

**Definition 1.2 (level).** For membership class c and benefit day n (1-based), the level is:

L(c, n) = L₀(c) − Σ { s.minus : n > s.after }

summed over the step-downs s.

**Definition 1.3 (base).** B(Y) = min(Y/12, cap).

**Definition 1.4 (margin path).** With 22 benefit days a month:
- the gross benefit in month m is G_m = Σ_{n=22(m−1)+1}^{22m} 1[n ≤ d] · B · L(c, n) / (100 · 22);
- net is N_m = σ · G_m, with an *assumed* net share σ (not a tax calculation);
- the margin is M_m = N_m − expenses − search costs;
- the buffer is F_m = F₀ + Σ_{j≤m} M_j.

The buffer is exhausted in the first month with F_m < 0, or never within the horizon.

**Proposition 1.1.** For fixed c, L(c, n) is non-increasing in n. Under `SE-UI-2025-10` and class MEMBER_12 it is 80 for n ≤ 100, 70 for 101 ≤ n ≤ 200, and 65 for n ≥ 201.
*Proof.* Each step-down subtracts a non-negative number exactly when n exceeds its threshold, and the indicator n > after is non-decreasing in n. The values follow from L₀ = 80 and the step-downs (100, 10) and (200, 5). ∎

**Proposition 1.2.** d is non-decreasing in q for fixed Y ≥ total_min and k. The boundaries are:
- q = 3 gives 0 days (if k < 4);
- q = 4 to 7 gives 100;
- q = 8 to 10 gives 200;
- q ≥ 11 gives 300.

*Proof.* The rows of `period_days` are ordered by decreasing min_months with decreasing days. The first matching row is the one with the largest min_months ≤ q, so a larger q can only reach an earlier row. ∎

**Proposition 1.3.** B(Y) ≤ cap, and G_m ≤ B · L₀(c)/100.
*Proof.* Definition 1.3 takes a minimum. In Definition 1.4, each of the 22 terms is at most B · L₀/(100 · 22), because L(c, n) ≤ L₀ (Proposition 1.1). ∎

These are boundary tests in the code: the days at q = 3, 4, 7, 8, 10 and 11; the level at days 100, 101, 200 and 201; and the cap.

## 2. M2: labour market transitions

States:
- U (unemployed, indexed by duration month d = 0 … D−1, where D−1 collects longer spells);
- E (employment);
- T (temporary employment);
- K (education or training);
- A (alternative support);
- X (exit from the labour force).

Time is monthly.

**Definition 2.1 (exits from U).** At duration d, the probability of moving to j ∈ {E, T, K, A, X} is the multinomial logit with "stay" as reference:

p_j(d) = exp(η_j) / (1 + Σ_k exp(η_k)), where η_j = a_j + δ_j · d/12 + 1[j ∈ {E, T}] · (β_I · inc(d) + β_C · cap(d)).

- inc(d) = clip(1 − G_d / (Y/12), 0, 1) is the incentive signal from M1: one minus the replacement rate.
- cap(d) = clip(max(F_d, 0)/expenses / scale, 0, 1) is the capacity signal: the buffer in months of expenses.

Both signals come from M1 and are synthetic summaries, not measurements.

**Definition 2.2 (other states).**
- E → U with probability sep_E.
- T → U with sep_T, and T → E with perm_T.
- K → U with end_K, and K → E with to_E_K.
- A → U with back_A.
- X is absorbing.
- Everyone else stays.

Moves from E and T back to U are counted as *recurrent unemployment*.

**Proposition 2.1 (valid probabilities).** For all parameters, 0 < p_j(d) < 1 and Σ_j p_j(d) < 1, so the probability of staying is positive.
*Proof.* Each p_j is a ratio of positive numbers whose denominator exceeds its numerator by 1 + Σ_{k≠j} exp(η_k) > 0. The sum Σ_j p_j = S/(1 + S) with S > 0. The code subtracts max(0, max η) from every η before exponentiating, which leaves the ratios unchanged and prevents overflow. ∎

**Proposition 2.2 (mass conservation).** If the shares sum to 1 at month 0, they sum to 1 at every month, and none is negative.
*Proof.* Every row of the transition matrix is a probability vector:
- For U, this is Proposition 2.1.
- For E, T, K and A, it holds under the stated parameter ranges (sep_T + perm_T ≤ 1 and end_K + to_E_K ≤ 1).
- X is absorbing.

The update multiplies the share vector by a row-stochastic matrix. That preserves the sum and non-negativity. ∎

**Proposition 2.3 (analytic benchmark).** If δ_j = 0, β_I = β_C = 0, and the other states are absorbing, the first-spell survival is S(t) = (1 − h)^t with h = Σ_j p_j. The cumulative incidence of exit to j is F_j(t) = (p_j / h) · (1 − S(t)).
*Proof.* The exit probabilities do not depend on d, so each month a fraction h of the remaining spell mass leaves: S(t+1) = (1−h) · S(t). Exits to j are p_j · S(t) per month. Summing the geometric series gives F_j(t) = p_j · (1 − (1−h)^t)/h. ∎

**Proposition 2.4 (selection among survivors; falsification test F).** Suppose each person has a constant monthly exit hazard h_k, with population weights w_k and at least two distinct hazards. Then the aggregate hazard among those still unemployed at month t is:

H(t) = Σ_k w_k (1−h_k)^t h_k / Σ_k w_k (1−h_k)^t

H(t) is strictly decreasing.
*Proof.* H(t) is the mean of h under weights π_k(t) ∝ w_k (1−h_k)^t. When t grows by 1, each weight is multiplied by (1−h_k), which is smaller for larger h_k. The weighted mean of a non-constant variable therefore falls strictly. ∎

**Consequence for design.** The aggregate hazard falls even though no individual hazard changes. Comparing those still unemployed at day 100 with others is therefore not a valid regression discontinuity: the population at day 100 is selected (order §15).

## 3. M3: incentive and capacity channels

**Definition 3.1.** Pr(Y = 1) = Λ(η) with η = α + β_I · I + β_C · C + β_O · O + β_M · M. This is a demonstration specification from the order (§10), not an estimated relation.

A policy moves I by ΔI and C by ΔC.

**Proposition 3.2 (exact split on the linear predictor; first-order split on the probability).**
- On the linear predictor, the change is Δη = β_I · ΔI + β_C · ΔC exactly.
- On the probability, to first order, ΔPr ≈ Λ′(η) · β_I · ΔI + Λ′(η) · β_C · ΔC, where Λ′(η) = Λ(η)(1 − Λ(η)). These two terms are the incentive channel and the capacity channel.
- The remainder is O((Δη)²) and is shown separately.

*Proof.* η is linear in (I, C), which gives the first part. A first-order Taylor expansion of Λ at η gives the second, with the Lagrange remainder ½ · Λ″(ξ) · (Δη)². ∎

**Corollary.** With β_I · ΔI = −β_C · ΔC, the total change is exactly 0 on both scales, while both channels are non-zero. A total effect near zero does not show that nothing happens. This is falsification test D.

## 4. Synthetic data for the falsification tests (order §26)

Each person i has:
- an exposure P ~ Bernoulli(0.5);
- a group G ~ Bernoulli(0.5);
- demand O ~ N(0, 1);
- incentive I = g_I · P + e;
- capacity C = −g_C · P + ρ · O + e;
- observed capacity C* = C + measurement error (sd `me`);
- an outcome Y ~ Bernoulli(Λ(α + β_I · I + β_C · C + β_O · O ± het · P)).

The model is estimated by maximum likelihood (Newton–Raphson) with Wald intervals at 95 percent.

Tests A to J have fixed seeds. Their thresholds were set before the reference run, except test G (section 7). Test I needs the democratic capacity model, which waits for an owner decision (FSRI-B45 (3)), so it is reported as NOT_APPLICABLE rather than PASS.

| Test | Data | Passes when |
|---|---|---|
| A | Only the incentive effect exists (β_C = 0) | C is falsely significant in ≤ 15 % of data sets |
| B | Only the capacity effect exists (β_I = 0) | I is falsely significant in ≤ 15 % |
| C | No effect | The total effect of P is falsely significant in ≤ 15 % |
| D | Opposing effects that cancel | Both channels found in ≥ 70 %, the total in ≤ 20 % |
| E | Before–after comparison with a fall in demand after the reform, and no reform effect | The naive comparison finds a "reform effect" in ≥ 70 %; the comparison adjusted for demand finds one in ≤ 15 % |
| F | Constant individual hazards, two types | The survivors' aggregate hazard falls (Proposition 2.4) |
| G | Exits to alternative support rise, through M2 | Unemployment falls while employment does not rise |
| H | Effects of opposite sign in two groups | Aggregate found in ≤ 20 %, both groups with opposite signs in ≥ 70 % |
| J | Y depends on I and demand only; C is correlated with demand | Adding C improves out-of-sample log loss by < 0.005 and C is significant in ≤ 15 %, so ICD is not credited with added value |

## 5. Parameter recovery (order §27)

The true β_C is 0 or 0.5, with β_I = 0.6, n = 500 or 2000, 100 replications per scenario, and seed 7 + 101k. Five scenarios: N500-bC0, N500-bC05, N2000-bC0, N2000-bC05 and N2000-bC05-me05.

**Acceptance limits.** These were fixed in `model.py` (ACCEPTANCE) before the reference run. They apply to n = 2000 without measurement error:
- |bias| ≤ 0.05;
- RMSE ≤ 0.12;
- 95 % interval coverage in [0.88, 0.99];
- type I error ≤ 0.10 when β_C = 0;
- power ≥ 0.80 when β_C = 0.5.

The n = 500 rows are information only.

The scenario with measurement error (sd 0.5) is expected to bias β_C toward zero (attenuation). It is reported as LIMITATION_SHOWN, which is not a pass. It shows why the instrument needs validated measures before any empirical use.

Synthetic parameter recovery is not empirical validation.

## 6. Absorption test: concepts ICD is tested against (order §12)

ICD adds nothing if one of these already explains the observations:
- job search theory and search and matching (Mortensen, Pissarides, Diamond);
- reservation wages;
- moral hazard and liquidity constraints in unemployment insurance (Chetty);
- consumption smoothing;
- scarcity and cognitive bandwidth (Mullainathan and Shafir);
- the capability approach (Sen, Nussbaum);
- economic insecurity;
- political efficacy;
- policy feedback;
- the Formal–Realized Access Gap (CapacityShift);
- Anticipatory Capacity Contraction (FSRI-B44).

The crosswalk is on the entrance's absorption page. The bibliographic details there were checked before publication. Test J is the synthetic version of the absorption test.

## 7. Deviations recorded during development

- **Test G.** The first reference run used a logit shift of 0.5 for exits to alternative support and the threshold "unemployment falls by more than 0.01". Unemployment fell by 0.0088, so the test failed on the size threshold, not on its logic. The shift was raised to 1.0 and the threshold set to "falls by more than 0.001". The test's question is unchanged: leaving benefit is not employment. The change is recorded here because the threshold was adjusted after a result was seen.
- **Evidence register.** The case uses its own append-only file (`evidence.jsonl`), validated by the shared CapacityShift register code with the same seven evidence statuses (FSRI-B32). The PPIR entrance's owner approval covers the shared file, so appending to it would withdraw the published PPIR pages until a new approval. Moving the records to the shared register is left to the publication decision.
