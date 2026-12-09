# Democratic Recovery: ten dimensions, three series each

Model 0.1.0 · technical key `lab.political_power_institutional_resilience` (not an FSRI identifier) · decision FSRI-B39 · **preview only, experimental, not approved as a model**

> Synthetic demonstration model. Parameters are illustrative and do not represent empirical estimates of real-world political actors.

The simulator shows *how institutional recovery could unfold over time* under five stylised scenarios. It does not describe any real country. It is built so that three things that are easy to confuse stay apart:

- **formal rules** (de jure), for example a law that restores a court's independence;
- **institutional practice** (de facto), meaning what the institution actually does;
- **public perception** of the dimension.

A change of leader is a perception signal in the model. It is not an institutional change (hypothesis H4).

## Dimensions

| Key | Kind |
|---|---|
| judicial_independence | institutional |
| electoral_integrity | institutional |
| legislative_oversight | institutional |
| executive_constraints | institutional |
| accountability | institutional |
| media_independence | institutional |
| civil_society_capacity | institutional |
| institutional_autonomy | institutional |
| public_trust | perception only (F and P are NOT_APPLICABLE) |
| correction_capacity | institutional |

## Assumptions

- **A1.** Every series is a number in [0, 1] at each step. Clipping keeps it there.
- **A2.** Formal rules follow a scenario schedule g(t). They move from a start level F⁰ₖ towards a target F¹ₖ: F_k(t) = clip[F⁰ₖ + (F¹ₖ − F⁰ₖ)·g(t)].
- **A3.** Practice adjusts towards the formal rules. The speed of adjustment is r_P, scaled by an implementation capacity γ ∈ [0, 1]. With γ = 0, a reform on paper has no effect in practice.
- **A4.** Perception adjusts towards practice at rate r_Q, and also reacts to a one-time leader-change signal v at step 6. For public trust, the reference is the practice of *accountability*. This is an illustrative choice, not a finding.
- **A5.** Shocks are deterministic and scheduled, so every run is reproducible. Only the instability scenario has shocks.
- **A6.** The start and target levels in `model.py` are invented for the demonstration.

## Definitions

**Definition 1 (state).** For each dimension k: F_k(t), P_k(t) and Q_k(t). Where a series does not apply (public trust), it is None and is shown as "not applicable", never as 0.

**Definition 2 (update).**
- P_k(t+1) = clip[P_k(t) + r_P·γ·(F_k(t) − P_k(t)) + s^P(t)]
- Q_k(t+1) = clip[Q_k(t) + r_Q·(P_ref(t) − Q_k(t)) + v·𝟙[t = 6] + s^Q(t)]

P_ref is P_k for an institutional dimension, and P_accountability for public trust.

**Definition 3 (scenarios).**

| Scenario | g(t) | γ | v | Shocks |
|---|---|---|---|---|
| leader change only | 0 | 0.0 | 0.15 | none |
| gradual recovery | 0 → 1 linearly over t = 6…30 | 0.6 | 0.05 | none |
| formal reform without practical effect | 0, then 1 from t = 6 | 0.0 | 0.08 | none |
| recovery followed by backsliding | 0 → 0.9 over t = 6…18, then −0.2 from t = 24 | 0.6 | 0.05 | none |
| recovery despite instability | 0 → 1 over t = 6…30 | 0.5 | 0 | P: −0.05 at t = 12 and 20; Q: −0.10 at t = 10, 16 and 22 |

In all scenarios r_P = 0.15 and r_Q = 0.10. The user can change γ, r_P, r_Q and the horizon (12–120 steps).

**Definition 4 (no composite index).** The model returns the ten dimensions separately. It does not compute any weighted sum or average across dimensions or across series, and `reference_results.json` records `composite_index: null`. A composite index would need a theoretical justification, documented weights and a sensitivity analysis (order §13), and none of these exist.

## Results

**Sats 1 (bounds).** If every series starts in [0, 1], it stays in [0, 1] for every parameter in the allowed ranges.

*Bevis.* Every update is wrapped in clip, and clip maps ℝ to [0, 1]. ∎

**Sats 2 (no practice without implementation).** If γ = 0 and the scenario has no shocks on P, then P_k(t) = P_k(0) for all t, whatever F does.

*Bevis.* With γ = 0 and s^P = 0, the increment in Definition 2 is 0. Since P_k(0) ∈ [0, 1], clip leaves it unchanged. Induction on t. ∎

**Sats 3 (convergence of practice).** Assume F_k is constant from some step t₀, there are no shocks on P, and 0 < r_P·γ ≤ 1. Then P_k(t) → F_k.

*Bevis.* Let e(t) = P_k(t) − F_k. Without clipping, e(t+1) = (1 − r_P·γ)·e(t), and |1 − r_P·γ| < 1. Clipping cannot be active, because P_k(t) + r_P·γ·(F_k − P_k(t)) is a convex combination of two numbers in [0, 1]. So e(t) → 0. ∎

The scenario "leader change only" is a direct illustration. Perception moves at t = 6, while practice does not (g = 0 and γ = 0, so Sats 2 applies), and perception then returns towards practice at rate r_Q.

## Verification

- `model.py` is the reference implementation. It uses only the standard library and is deterministic.
- `reference_results.json` holds all five scenarios at the steps 0, 6, 7, 12, 18, 24, 30 and 36. `--check` fails if the file is out of date.
- `website/tests/test_ppir_hub.py` checks Sats 1–3, that there is no aggregate, that public trust has no formal or practice series, and that invalid parameters are rejected. It also checks that the browser port `website/assets/lab-ppir-recovery.js` gives the same numbers, within 1e-9.

## Not covered

- Any estimate for a real country, any weights, any ranking, and any forecast.
- Interaction between dimensions, apart from the trust reference in A4.
- The owner has not approved the model (FSRI-B39 (2)). It stays in the preview build.
