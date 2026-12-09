# Moving Map Explorer: eight layers, case-specific occasions, explicit gaps

Model 0.1.0 · technical key `lab.political_power_institutional_resilience` · decision FSRI-B39 · **preview only, experimental presentation model**

> Synthetic demonstration model. Parameters are illustrative and do not represent empirical estimates of real-world political actors.

FSRI's Moving Map module (`FSRI-LAB-MOVING-MAP`) is at level CONCEPT. It has no published mathematical definition of a map, a distance or a geometry. This explorer therefore defines nothing new about Moving Map. It is an **experimental presentation model**: a way to lay out values that keeps the layers apart, shows uncertainty, and refuses to turn a gap into a number.

## Layers

1. Formal institutional power
2. Electoral mandate
3. Communicated political position
4. Coalition and negotiation capacity
5. Realized policy influence
6. Perceived political power
7. Institutional resilience
8. Evidence confidence

The layers are analytically separate. Nothing in the model combines them.

## Definitions

**Definition 1 (cell).** A cell is one of three things:
- a pair {value v ∈ [0, 1], half-width h ∈ [0, 0.5]}, meaning v ± h;
- the token MISSING, meaning no observation was made or kept;
- the token UNKNOWN, meaning an observation exists but cannot be coded.

A token is never converted to 0. `check_cell` rejects everything else, including NaN, infinite values and booleans.

**Definition 2 (difference).** For one layer and one actor, the change from occasion a to occasion b is v_b − v_a ± (h_a + h_b) if both cells are numbers. Otherwise it is UNKNOWN. The half-widths are added because this is the conservative interval for a difference when nothing is known about the dependence between the two errors.

**Definition 3 (synthetic surface).** The demonstration values are v = clip[0.25 + 0.12·i_actor + 0.03·i_layer + 0.12·sin(0.9·i_occ + 0.7·i_actor + 0.4·i_layer)]. Cells are made MISSING where (i_layer + i_actor + i_occ) mod 11 = 5, and UNKNOWN where (3·i_layer + i_actor + i_occ) mod 13 = 7. The formula has no empirical meaning. It exists so that the explorer has lines, gaps and uncertainty to show.

**Definition 4 (measurement occasions).** The occasions are: before the election, certified result, government formation, government vote, and 30, 90 and 180 days after the vote. Each case has its own schedule:
- **C2026 (Sweden).** The government vote of 30 November 2026 is verified in the frozen baseline (`lab/capacityshift-cases/c2026/budget-2026-12/baseline_v0.1`). The 30-, 90- and 180-day occasions are counted from that date. They are PLANNED while they lie after the model's reference date (2026-12-09), and DUE_NOT_CODED once they have passed without being coded. All other dates are DATE_UNKNOWN, because they are not verified in the repository.
- **Israel (provisional case).** No date is verified, so every occasion is DATE_UNKNOWN.

No schedule carries values (`observed_values: null`), because empirical data are switched off (`PPIR_EMPIRICAL_DATA = false`). The synthetic scenario is laid out on the same occasion *labels*, but it is not tied to any calendar date.

## Results

**Sats 1 (no silent zero).** For any scenario that passes `validate`, the number of cells that are MISSING or UNKNOWN is the same before and after `difference`, `coverage` and `export`. No function returns 0 for a token.

*Bevis.* `difference` returns UNKNOWN unless both cells are numbers. `coverage` counts tokens separately. `export` copies cells unchanged after validation. None of them write 0 in place of a token. ∎

**Sats 2 (no aggregation).** No function in the model takes more than one layer as input to a computed value.

*Bevis.* By inspection, every function that returns a computed value (`difference`, `coverage`) takes exactly one layer argument. The tests check that the module defines nothing else that computes. ∎

## Verification

- `model.py` is the reference implementation. `reference_results.json` holds the scenario, the schedules, the coverage per layer and the differences from "before the election" to "180 days".
- `website/tests/test_ppir_hub.py` checks the browser port `website/assets/lab-ppir-moving-map.js` against the reference. It also checks that tokens survive, that invalid cells are rejected, that planned occasions are never shown as observed, and that the export carries model and provenance metadata.

## Not covered

- A geometric Moving Map model, distances between actors, or any claim that the layers are measured on a common scale.
- Real actors or real values. The actor labels are "Actor 1" to "Actor 4".
