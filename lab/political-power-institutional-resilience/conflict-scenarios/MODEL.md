# Conflict feedback scenarios: shocks and an institutional upper bound

Model 0.1.0 · base model `lab/conflict-feedback` 0.1.0 (FSRI-B31) · decision FSRI-B39 · **preview only**

> Synthetic demonstration model. Parameters are illustrative and do not represent empirical estimates of real-world political actors.

This is an extension of the FSRI-B31 conflict-feedback model. It does not change that model. `model.py` imports the eigenvalue and fixed-point functions from `lab/conflict-feedback/model.py`, so the linear analysis has one source. The extension adds three things the order asks for:

- external shocks at chosen steps;
- an institutional upper bound U ≤ 1;
- scenario comparison and a sensitivity curve.

## Definitions

**Definition 1 (scenario map).** clip_U(x) = min(U, max(0, x)) with U ∈ [0.05, 1].
- A(t+1) = clip_U[a·A(t) + b·B(t) + u_A + s_A(t)]
- B(t+1) = clip_U[c·B(t) + d·A(t) + u_B + s_B(t)]

s_A(t) and s_B(t) are the scheduled shocks, and they are 0 at every other step.

**Definition 2 (linear part).** M = [[a, b], [d, c]], as in FSRI-B31. The eigenvalues, the spectral radius ρ(M) and the unclipped fixed point x* = (I − M)⁻¹u are computed from M and the constant u. Shocks and U do not enter M.

**Definition 3 (allowed parameters).**
- a, b, c, d ∈ [−1.5, 1.5]: asymmetric, negative and zero feedback are all allowed.
- u_A, u_B ∈ [−1, 1].
- A(0), B(0) ∈ [0, 1].
- Horizon 1–400 steps.
- A shock size in [−1, 1] at a step inside the horizon.

Anything else, including NaN, infinite values and booleans, is rejected before any computation.

## Results

**Sats 1 (reduces to FSRI-B31).** With no shocks and U = 1, the scenario map equals the FSRI-B31 map step by step.

*Bevis.* clip_1 = clip, and s_A = s_B = 0. ∎ The tests compare the two implementations on the FSRI-B31 cases.

**Sats 2 (what stability means here).** The statement "the linear part is stable" means ρ(M) < 1. It is a property of M alone. Clipping at 0 or U, and shocks, can make a path settle, stop or jump. These effects are counted separately, as clipped steps per actor and direction, and are never reported as stability.

*Bevis.* This is FSRI-B31 Sats 2 together with the remark there. Shocks enter only u(t), not M, so they leave every eigenvalue unchanged. ∎

**Sats 3 (bounded output).** For any allowed parameters, every value of the path lies in [0, U]. Every eigenvalue, and ρ(M), is finite.

*Bevis.* clip_U maps ℝ to [0, U]. The parameters are finite, so the trace, the determinant and the square root of a finite number are finite. ∎

## Verification

- `reference_results.json` holds five cases:
  - FSRI-B31 case 1;
  - asymmetric feedback with a negative coefficient;
  - a shock to A;
  - U = 0.6 with an unstable linear part;
  - zero feedback.
- It also holds a sensitivity curve of ρ(M) over b.
- `website/tests/test_ppir_hub.py` checks the browser port `website/assets/lab-ppir-conflict.js` against the reference, Sats 1, and the rejection of invalid and extreme parameters (no NaN or Infinity).

## Not covered

- Everything the FSRI-B31 model does not cover: estimation on real series, longer lags, third parties, and any statement about real actors, their responsibility, their intentions or any coordination between them.
