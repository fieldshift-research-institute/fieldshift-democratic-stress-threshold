# BrainShift method lab: two-choice decisions with response times

Model 0.1.0 · planned module FSRI-LAB-BRAINSHIFT · tool FSRI-TOOL-BRAINSHIFT · decision FSRI-B33

> Synthetic demonstration model. Parameters are illustrative and are not estimates of real people's cognition, personality, empathy or intentions.

## Scope

This is a behavioural method track within the BrainShift idea. It is not BrainShift as a whole. BrainShift stays an idea under the published principle "Depth before breadth": no new Shift area opens until an existing area has passed a blind, preregistered test. The module is therefore planned, with no project and no level (FSRI-B33).

The lab asks two separate questions about one narrow task: a choice between two answers, with the response time recorded.

1. **Between individuals.** Can observed differences be described as different parameters of one shared model? Or does another specified model forecast held-out trials better?
2. **Within one individual over time.** Is a change in behaviour better described as stable, as gradual drift, or as a switch between two regimes?

Response times and choices are behaviour. They are not measurements of neural organisation, and nothing here shows how brains work. Stable individual differences are not in themselves "shifts". No index, threshold, asymmetry ratio or constant from FieldShift's institutional research is carried over to cognition.

## Notation

The models share one state-space form:

- x[i,t+1] = f_m(x[i,t], u[i,t], θ[i], c[i,t]) + process noise
- y[i,t] = g_m(x[i,t]) + measurement noise

Here i is a person, t a time step, u the stimulus, θ the parameters and c the condition. The form is only a way to write the models down; it explains nothing by itself.

## Assumptions

- **A1 (scale).** The noise scale is σ = 1. Theorem 4 shows that this choice is necessary.
- **A2 (design).** There are two conditions, *easy* and *hard*, presented in alternation: trial 2k is easy and trial 2k+1 is hard. Only the drift differs between conditions. The boundary a and the non-decision time Ter are shared.
- **A3 (start).** The start point is x₀ = a/2, written zr = 1/2. It is fixed, not fitted.
- **A4 (independence).** Trials are independent given the parameters, except in M3, where the drift may change between blocks.
- **A5 (numerics).** The time step is Δ = 5 ms and the longest decision time is t_max = 2.5 s.
  - A trial that reaches no boundary by t_max is an **omission**. Omissions are censored observations: they stay in the data and have their own bin.
- **A6 (random numbers).** The increments are zₖ = (u₁ + u₂ + u₃ + u₄ − 2)·√3.
  - The u values are consecutive outputs of the 32-bit generator mulberry32, divided by 2³².
  - zₖ has mean 0, variance 1 and third moment 0. Its fourth moment is 2.6, against 3 for a normal variable.
  - It uses only +, −, ×, ÷ and √, which IEEE 754 rounds exactly. Python and JavaScript therefore produce the same bits from the same seed.

## Definitions

**Definition 1 (M1, drift diffusion).** The evidence starts at X₀ = a/2 and follows

X(t+Δ) = X(t) + v·Δ + √Δ·z,

with drift v and boundaries 0 and a > 0. The trial ends at the first step k with X ≥ a (answer "correct", choice 1) or X ≤ 0 (answer "error", choice 0). The response time is RT = Ter + kΔ. In the continuous limit, X is a Brownian motion with drift v and diffusion coefficient 1, stopped at T = inf{t : X(t) ∉ (0, a)}. This is the two-choice diffusion model of Ratcliff and McKoon (2008), with across-trial variability left out.

**Definition 2 (M2, leaky accumulator).** As M1, but with

X(t+Δ) = X(t) + (v − λ·X(t))·Δ + √Δ·z, with λ ≥ 0.

In the continuous limit this is an Ornstein–Uhlenbeck process with the same boundaries. Leaky accumulation is discussed by Busemeyer and Townsend (1993) and Usher and McClelland (2001); FSRI has checked their bibliographic data but has not read the full texts. M2 is fitted as a profile over λ ∈ {0, 2, 4, 8}.

**Definition 3 (M0, baseline).** For each condition the response-time bin edges are computed from the training trials:

- The correct responses get edges at their 10, 30, 50, 70 and 90 % quantiles if there are at least 20 of them, at the median if there are 10–19, and no edges below 10.
- The errors get edges by the same rule.
- Omissions form one more bin.

If K is the number of bins and nⱼ the training count in bin j, M0 predicts bin j with p̂ⱼ = (nⱼ + ½)/(n + K/2). M0 has no process model. It is a reference, not a definition of personality.

**Definition 4 (score).** For a model that predicts bin probabilities p̂, a test trial that falls in bin j scores log p̂ⱼ (natural logarithm).

- M1 and M2 predict by simulating 2 000 trials per condition and applying the same smoothing as M0.
- When fitting, the score is estimated from 500 simulated trials per condition. Every evaluation uses the same seed (common random numbers).
- This is a simulated, binned likelihood. It is not an exact likelihood, so no AIC, BIC or Bayes factor is derived from it.

**Definition 5 (decision rule, fixed before any analysis).** For two models A (simpler) and B (more complex), let dᵢ be B's log score minus A's on held-out trial i. Let d̄ be the mean of the dᵢ and SE = s_d/√n the paired standard error.

- **Insufficient data** if there are fewer than 40 training trials or fewer than 20 test trials in some condition.
- **B is preferred** if d̄ > δ and d̄/SE > 2.
- **A is preferred** if d̄ < −δ and −d̄/SE > 2.
- **Cannot be distinguished** otherwise.

δ = 0.01 per trial is the smallest relevant gain. "Cannot be distinguished" does not show that A and B are equivalent; showing equivalence would need a predefined tolerance and enough precision.

**Definition 6 (M3, block series).** One simulated person does B blocks of K trials, with drift v_b in block b.

- The observation per block is y_b = log((c_b + ½)/(r_b − c_b + ½)), where c_b is the number of correct answers and r_b the number of answers given.
- Three rules forecast y_t **only from y₀ … y_{t−1}**:
  - *stable:* the mean;
  - *gradual:* the least-squares line, extrapolated one step;
  - *regime:* the mean after the best split into two segments of at least 2 blocks each. The split is adopted only if it at least halves the squared error, otherwise the mean is used.
- M3 is the regime rule. It is compared with the better of *stable* and *gradual* by Definition 5, applied to minus the squared one-step errors at every origin t ≥ 4. Here δ = 0.05, and at least 8 origins are required.

## Results

**Sats 1 (choice probability, M1).** In the continuous limit, the probability of reaching a before 0 from x₀ is

P(x₀) = (1 − e^(−2v·x₀)) / (1 − e^(−2v·a)) for v ≠ 0, and P(x₀) = x₀/a for v = 0.

With x₀ = a/2 this simplifies to P = 1/(1 + e^(−v·a)), so logit P = v·a.

*Bevis.* Let M(t) = exp(−2v·X(t)). By Itô's formula, dM = M·(−2v·dX + 2v²·dt) = −2v·M·dW, because dX = v·dt + dW. M is therefore a martingale. It is bounded on [0, a] and T is finite almost surely, so optional stopping gives E[M(T)] = M(0) = e^(−2v·x₀). Write P for the probability of stopping at a. Then E[M(T)] = P·e^(−2v·a) + (1 − P)·1. Solving gives the formula. For v = 0, X itself is a bounded martingale, and x₀ = P·a. Finally, (1 − e^(−va))/(1 − e^(−2va)) = 1/(1 + e^(−va)). ∎

**Sats 2 (mean decision time, M1).** From x₀ = a/2, E[T] = (a/(2v))·tanh(v·a/2) for v ≠ 0, and E[T] = a²/4 for v = 0.

*Bevis.* Let g solve ½g″ + v·g′ = −1 on (0, a) with g(0) = g(a) = 0. By Itô's formula, g(X(t)) + t is a martingale up to T, so E[T] = g(x₀). The solution is g(x) = (a·P(x) − x)/v, with P from Sats 1. Check: ½(aP″) + v·(aP′ − 1) = a·(½P″ + vP′) − v = −v, and dividing by v gives −1. With x₀ = a/2, a·P − a/2 = (a/2)·(2P − 1) = (a/2)·tanh(va/2). Dividing by v gives the claim. For v = 0, solve ½g″ = −1 directly: g(x) = x·(a − x), and g(a/2) = a²/4. ∎

By the symmetry of the start point, correct and error decision times then have the same mean. The lab compares Sats 1–2 with the simulation at four time steps (reference results, `time_step`). The discrete step lets the path overshoot the boundary, so simulated decision times are a little too long; the bias shrinks as Δ shrinks (Numerics, below).

**Sats 3 (nesting).** M2 with λ = 0 produces exactly the same trials as M1 from the same seed.

*Bevis.* For finite x, λ·x = 0·x = ±0, and v − (±0) = v in IEEE arithmetic. The update of Definition 2 is then the update of Definition 1, operation by operation, with the same random numbers. ∎

Two consequences follow. First, a fitted M2 cannot have a worse training score than M1 on the λ = 0 part of its profile, so the λ = 0 case is taken directly from M1's fit, at no extra cost. Second, M2 can beat M1 only through λ > 0, never through extra search.

**Sats 4 (scale is not identified).** For every c > 0, the parameters (v, a, x₀, σ, λ) and (cv, ca, cx₀, cσ, λ) give the same joint distribution of choice and response time.

*Bevis.* If X solves dX = (v − λX)dt + σdW on (0, a) from x₀, then Y = cX solves dY = (cv − λY)dt + cσ·dW on (0, ca) from cx₀. Y leaves its interval at the same time and through the corresponding boundary as X. ∎

So one of the scale parameters must be fixed, and A1 fixes σ = 1. Without that, "different parameters" would be partly an artefact of the scale. A sufficiently flexible model is unidentifiable in the same way: if it contains another model as a special case, data that fit the special case cannot single it out.

**Sats 5 (noise-free leaky accumulator).** Without noise, M2 started at x₀ < a follows x(t) = v/λ + (x₀ − v/λ)·e^(−λt).

- If v/λ ≤ a, the path never reaches a.
- If v/λ > a, the path reaches a at t* = (1/λ)·ln((v/λ − x₀)/(v/λ − a)).

*Bevis.* The equation x′ = v − λx is linear, and its solution is the one given. Its limit is v/λ, approached monotonically. Setting x(t*) = a and solving gives t*. ∎

Leakage therefore stretches the slow end of the response-time distribution, and with v/λ near a, only the noise drives answers across. This is where M1 and M2 differ most. With few trials it is also where they are hardest to tell apart.

**Sats 6 (no look-ahead in M3).** The forecast for block t depends only on y₀ … y_{t−1}.

*Bevis.* Each rule in Definition 6 is a function of the list it receives, and the code passes it `ys[:t]`. Changing y_t or any later value therefore leaves the forecast unchanged. The test suite checks this. ∎

## Fitting

The fit uses a pattern search on the score from Definition 4. It starts from moments, with these starting values:

- Ter₀ = 0.75 × the smallest 10 % quantile of correct RT;
- L = logit of the smoothed accuracy;
- a₀ from Sats 1–2: a₀² = 2·L·(mean RT − Ter₀)·(e^L + 1)/(e^L − 1), averaged over the conditions;
- v₀ = L/a₀.

All starting values are rounded to 0.001.

The search then proceeds in fixed steps:

1. The initial steps are 0.5 for v, 0.25 for a and 0.05 for Ter.
2. Each parameter is tried at plus and minus its step, and the first improvement is accepted.
3. When a round brings no improvement, every step is halved.
4. The search stops after 60 evaluations.

For M2, each λ in {2, 4, 8} gets its own search with the same budget. It starts from the M1 optimum with every drift raised by λ·a/2, so that the drift at the midpoint is unchanged. The λ = 0 case is M1's fit itself.

Evaluations are reported separately for M1 and M2. The recovery results also report the training score of the generating parameters, so that an optimiser that falls short is not mistaken for a model that cannot be identified.

## Numerics

| Quantity | Value |
|---|---|
| Time step | 5 ms (allowed: 1, 2.5, 5, 10, 20 ms) |
| Longest decision time | 2.5 s (allowed 0.5–5 s); later trials are omissions |
| Generator | mulberry32, seed given per run |
| Increments | Irwin–Hall with 4 terms, scaled to variance 1 |
| Python–JavaScript parity | bit-identical generator, simulation and SHA-256; derived numbers within 1e-9 (rounding to 12 digits in the reference file) |
| Discretisation bias | see `time_step` in reference_results.json: P(correct) and mean decision time approach Sats 1–2 as Δ decreases; at Δ = 5 ms the mean decision time is about 0.03 s too long for v = 2, a = 1.5 |

The fit uses the same Δ as the data, so the bias affects data and model alike. Parameters estimated this way are parameters of the discretised model.

## What the results show, and what they do not

- **Parameter recovery** (M1, 3 points × 2 seeds, 200 trials per condition) is reported with the generating values, so that bias and spread can be seen directly, not only as correlations.
- **Model recovery** (M1 and M2 with λ = 8, 2 seeds each, at 240 and 900 trials per condition) is reported as a confusion table, together with the optimisation check.
  - In this version, every M1 and M2 data set gives "cannot be distinguished" at both data sizes. That is a result: with these trial numbers, this design and this optimiser, a leak cannot be identified.
  - It does not show that leakage is absent in people, or that M1 is right.
  - The optimisation check speaks against a pure optimiser failure. In 7 of 8 runs, the best fitted model scores at least as well on the training trials as the generating parameters do (negative shortfall). In one run (M2, 240 trials, seed 21) it scores 1.0 worse. M1, or M2 with a small λ, can therefore mimic the leaky data in this design. The training score of the generating parameters is itself simulated (500 trials per condition), so shortfalls of about ±1 are within its noise.
  - M1 against M0 (BS-H1) also gives "cannot be distinguished" in every run. With many trials, the smoothed bin proportions forecast about as well as the process model.
- **Parameter recovery** shows clear spread at 200 trials per condition. For example, the hard drift 1.0 is recovered as 1.21 and 1.59, and the boundary 2.0 as 1.71 and 1.90.
- **Verdict rates with the tool's own settings** (`verdict_rates.json`): 200 trials per condition, 40 seeds for each of six generating settings.
  - On data generated by M1, the rule says "M2 preferred" in 3 of 160 runs, about 2 %.
  - On data generated by M2, it says "M2 preferred" in 2 of 80 runs.
  - At this data size an "M2 preferred" verdict is therefore almost uninformative about which model generated the data. The wrong verdicts are the small error rate that the rule (more than two standard errors) accepts by design.
  - One example is the tool's default scenario. Its seed 101 lies outside the 40-seed study (seeds 1–40) and gives "M2 preferred" on M1 data.
  - A check found that giving M1 the same total search budget as M2 did not lower the rate: 6 of 160 against 3 of 160. Under-fitting is therefore not the main cause.
- **M3** is weak in this design. The reference run (seed 300) detects the built-in switch, but over 40 seeds (`m3_power` in recovery_results.json) the switch is detected in only about one run in three. A false M3 verdict is rare in stable series (1 of 40 in the check run) and absent in gradual series, where the gradual reference is usually preferred. A single run in the tool can therefore land on either side.
- A simulation shows what the model assumptions can generate. It is no confirmation of anything about human neurobiology. Showing that M2 beats M1 in some data set would not show anatomical differences either, nor that every common-process model is wrong.

## Files

- `model.py`: the reference implementation (standard library only).
  - `python -I lab/brainshift/model.py --check` checks `reference_results.json` (about 10 s).
  - `python -I lab/brainshift/model.py --recovery --check` checks `recovery_results.json` (several minutes).
  - `python -I lab/brainshift/model.py --rates --check` checks `verdict_rates.json`. It runs 240 comparisons in parallel processes and takes about 15 minutes on 32 cores.
- `website/assets/lab-brainshift.js`: the browser port. `website/tests/test_brainshift.py` checks it against both files.
- `PROTOCOL.md`: the draft pilot protocol and analysis plan.
