# Model

## 1. Movement

Four separate quantities on one fixed scale from 0 (least restrictive) to 10 (most restrictive), at two times.

- A: a political actor's position on one issue. O: a respondent's own position.
- R_demo: where the respondent believes a typical voter stands. B_demo: the upper limit of what the respondent believes is accepted.
- Change: ΔA, ΔO, ΔR, ΔB. Relative position: O − R_demo.

No quantity is computed from another. A missing value stays missing. A value outside the scale is refused, never clamped.
R_demo and B_demo are demonstration values and not the Moving Map survey instrument.

## 2. Capacity

One cohort, one defined step, one time limit. E = X + N + M: formally entitled, timely access, documented non-access, unknown.

- M = 0: C = X / E and G = 1 − C.
- M > 0: only bounds. C lies in [X/E, (X+M)/E] and G in [N/E, (N+M)/E].
- E = 0: undefined. Entitlement unknown: no share.
- Change in percentage points: a point if both sides are points, otherwise bounds. A changed definition blocks the comparison.
- People who are formally excluded are shown apart. The institution's mandate, resources and workload are a separate series.

## 3. Commitment and action

A pair matches only if actor, issue, target group, condition, mandate and time all agree. One known difference gives no match. Any
unknown field gives an unknown match. Without a match the verdict is blocked. A verdict is a coder's judgement, one of fulfilled,
partly, contradicted, undecidable or not applicable. Two reports of one event count once; reports that disagree make it undecidable.
Shares: contradicted and partly of the decidable pairs, undecidable of the relevant pairs.

## 4. Boundary cases

Four procedures: legal certainty and correction, equal treatment, oversight and transparency, freedom to take part. A state counts
only with an independent source. The policy direction is stored but never read. The result is never an alarm and is passed to nothing.

## 5. Simulation bench

Random numbers: mulberry32 with separate streams for training, calibration, test and permutation.

- H1: R(t+1) = a + φR(t) + βΔA(t) + γO(t) + event + common cause + context shock + noise. M0 leaves out ΔA; M1 has it. OLS with standard
  errors clustered on context and t(K − 1). Test data: 12 new contexts, last period only. Options: reverse order (R drives A), a common
  cause, measurement error, shared shocks, and missing data (MCAR, MAR, MNAR).
- H3: access or non-access per office and period, logistic in burden, staffing and case mix. The test also reports whether the true share
  lies inside the bounds of part 2.
- H4: illustration only. The later outcome has its own random draw and is not computed from the predictor's coding rule. The alarm limit
  is set on calibration data and frozen before the test data are read.

Shares have 95 % Wilson intervals. Means have a Monte Carlo standard error and the middle 95 % of the replications.
