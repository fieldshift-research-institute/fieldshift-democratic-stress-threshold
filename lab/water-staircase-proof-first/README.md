# Water Staircase proof-first method module

This module applies the FieldShift Water Staircase Formal Framework v0.1, §3.2 and §§4.10, 9. It extends the existing Water Staircase programme. It supplies a bounded mathematical result and a synthetic example.

## What to verify

1. **Finite observations.** LeanInfoTheory v0.4.0 provides `LeanInfoTheory.Shannon.mutualInfoOf_comp_right_le`. `InformationLoss.lean` applies it to a target, a finite observation, and a deterministic map. The target and observation have a fixed joint law. A new measurement channel would require its own assumptions.
2. **Ordered phase history.** `PhaseHistory.lean` gives a recursive reference specification and proves that a three-state monitor agrees for all finite phase logs. Its summary preserves the query under every common future continuation. The two displayed witness logs have identical final phase and counts and produce opposite answers. They rule out any deterministic answer based only on the final phase and those counts.

The theorem concerns a recovery strictly later than at least one recorded collapse in a fixed window. Missing measurements, multiple labels at the same instant, rolling windows, duration, and real-world thresholds require separate specifications. Each input must already have been assigned a single phase. No empirical data are used.

## Reproduce

Use Lean 4.33.1. Run `lean PhaseHistory.lean`. To check the second file, clone [LeanInfoTheory v0.4.0](https://github.com/serhatemrecoban/LeanInfoTheory/tree/v0.4.0), run `lake exe cache get` and `lake build +LeanInfoTheory.Shannon.SemanticBridge.Theorems` in that checkout, then run `lake env lean /absolute/path/to/InformationLoss.lean` there. The upstream tag supplies its dependency lockfile.

Record the checker version, the exact source digest, and the reported axioms. Independently review whether the strict before/after query corresponds to the research question. Kernel checking and a domain review document different evidence. The latter review and empirical validation are pending.

## Sources

- Serhat Emre Coban, [LeanInfoTheory v0.4.0](https://github.com/serhatemrecoban/LeanInfoTheory/releases/tag/v0.4.0), 7 December 2026. Technical release.
- Zayn Wang and Patrick Cousot, [Abstract Interpretation for Linear Temporal Logic Semantics: Syntax-Directed Congruences for Temporal Verification](https://arxiv.org/abs/2612.15770v1), arXiv v1, 9 December 2026. Preprint.
- Adel Javanmard, Vahab Mirrokni and David P. Woodruff, [A Proof of the Symmetric q-Stability Conjecture for Boolean Functions on [1/2,9]](https://arxiv.org/abs/2612.11578v1), arXiv v1, 7 December 2026, Appendix L. Preprint and author verification record. Methodological reference for separating a check of proof components from a full run.
