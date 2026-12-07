# Conflict feedback: two series, a linear part and clipping

Model 0.1.0 · module FSRI-LAB-CAPACITYSHIFT · tool FSRI-TOOL-CONFLICT-FEEDBACK · decision FSRI-B31

> Synthetic demonstration model. Parameters are illustrative and do not represent empirical estimates of real-world political actors.

The model shows what *mutual reinforcement* between two antagonistic actors means mathematically. It follows the conflict module in the CapacityShift working paper on change of power and conflict feedback (v0.1, 2026-12-07, sections 3–4). The paper treats feedback as a hypothesis, not as a claim of coordination, equivalence or intent. It requires each direction to be tested separately. Positive cross-terms in both directions are *consistent with* feedback but prove no causality.

The model therefore has its own coefficients for each actor, and nothing forces symmetry. It is not estimated on data.

## Assumptions

- **A1.** The mobilisation of actors A and B is a number in [0, 1] at each time step.
- **A2.** The dynamics are linear up to the bounds. The bounds are enforced by clipping.
- **A3.** The parameters a, b, c, d, u_A and u_B are constant over time. There are no shocks, lags beyond one step, or third parties. These are all things the working paper says a real analysis must include.

## Definitions

**Definition 1 (map).** clip(x) = min(1, max(0, x)).
- A(t+1) = clip[a·A(t) + b·B(t) + u_A]
- B(t+1) = clip[c·B(t) + d·A(t) + u_B]

**Definition 2 (linear part).**
- M = [[a, b], [d, c]] and u = (u_A, u_B).
- The *unclipped system* is x(t+1) = M·x(t) + u.
- T = a + c is the trace, D = ac − bd the determinant and Δ = T² − 4D the discriminant.
- The spectral radius ρ(M) is the largest |λ| over the eigenvalues of M.
- b > 0 and d > 0 together are called *positive cross-feedback*.

## Results

**Sats 1 (eigenvalues).** The eigenvalues of M are λ = (T ± √Δ)/2. If Δ < 0 they form a complex pair, T/2 ± i√(−Δ)/2, with |λ|² = D.

*Bevis.* The characteristic polynomial is det(M − λI) = λ² − Tλ + D. The quadratic formula gives the roots. For Δ < 0 the roots are conjugate, and their product, D, equals |λ|². ∎

**Sats 2 (the unclipped system).** If ρ(M) < 1, then I − M is invertible. Every orbit of the unclipped system then converges to x* = (I − M)⁻¹u.

*Bevis.* ρ(M) < 1 means 1 is not an eigenvalue, so I − M is invertible. The error e(t) = x(t) − x* satisfies e(t+1) = M·e(t), so e(t) = Mᵗ·e(0). By Gelfand's formula, ‖Mᵗ‖^{1/t} → ρ(M) < 1, so Mᵗ → 0. ∎

**Sats 3 (clipping is non-expansive).** For all x and y, |clip(x) − clip(y)| ≤ |x − y|.

*Bevis.* clip is monotone with slope 0 or 1 in each piece, so it is 1-Lipschitz. ∎

**Sats 4 (a sufficient condition for the clipped system).** If ‖M‖∞ = max(|a| + |b|, |d| + |c|) < 1, then the clipped map has exactly one fixed point in [0, 1]². Every orbit converges to it.

*Bevis.* Let F(x) = clip(Mx + u), applied coordinate by coordinate. By Sats 3, ‖F(x) − F(y)‖∞ ≤ ‖M(x − y)‖∞ ≤ ‖M‖∞·‖x − y‖∞. F is therefore a contraction on the complete set [0, 1]², and Banach's fixed-point theorem gives the result. ∎

**Remark (why clipping is reported separately).**
- ρ(M) < 1 does not by itself guarantee Sats 4, because ρ(M) ≤ ‖M‖∞ and the inequality can be strict.
- If ρ(M) ≥ 1, the unclipped system grows without bound. Clipping then stops the growth at the bound 1 (or 0), and the clipped path can settle *at the bound*.
- A path that settles at the bound is a property of the clipping, not of the linear system. The tool therefore counts the number of steps in which each actor was clipped upward and downward, and reports this apart from the eigenvalues.
- If x* lies outside [0, 1]², the clipped system cannot reach it either.

## Verification

- `model.py` is the reference implementation. It uses only the standard library.
- `reference_results.json` holds six fixed cases: stable, uncoupled, unstable with clipping, asymmetric, complex eigenvalues, and a = 1.1. `--check` fails if the file is out of date.
- `website/tests/test_ppir_tools.py` checks Sats 1, Sats 2 (|λ|² = D for a complex pair, and x* against the end of the path when no clipping occurs) and Sats 4. It also checks that the browser port `website/assets/lab-conflict-feedback.js` gives the same numbers, within 1e-9.

## Not covered

- Estimation on real time series, lags and cross-lags beyond one step, shared shocks, and third parties.
- Any statement about real actors, about responsibility, or about the share of a conflict for which each side is responsible.
