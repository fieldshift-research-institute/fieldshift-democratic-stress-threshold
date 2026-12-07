# Mandate vs power: power indices with coalition restrictions

Model 0.1.0 · module FSRI-LAB-CAPACITYSHIFT · tool FSRI-TOOL-POWER-INDEX · decision FSRI-B31

> Synthetic demonstration model. Parameters are illustrative and do not represent empirical estimates of real-world political actors.

The model separates a party's **mandate** (its share of seats) from its **voting power** (how often it is decisive). It belongs to the dimension C of the candidate construction MCTG in the CapacityShift working paper on mandate, capacity and transparency (v0.1, 2026-12-06): the gap between formal and realised capacity. A decisive vote is not evidence that a party shaped a decision (same working paper, section 3). The model measures a structural possibility, not observed influence.

## Assumptions

- **A1.** Every player votes as a bloc, and every compatible coalition is equally possible a priori. This is the standard assumption behind both indices. It is not a claim about how real parties behave.
- **A2.** Restrictions are pairs of players who never sit in the same winning coalition (a declared veto, for example). There are no other restrictions.
- **A3.** At most 10 players. The model enumerates all 2ⁿ coalitions exactly.

## Definitions

**Definition 1 (weighted game).** Players are N = {0, …, n−1} with weights wᵢ ≥ 0 and a quota q > 0. A forbidden set F holds unordered pairs {i, j}. A coalition S ⊆ N is *compatible* if it contains no pair from F.

**Definition 2 (winning).** v(S) = 1 if some compatible T ⊆ S has w(T) = Σ_{i∈T} wᵢ ≥ q. Otherwise v(S) = 0.

**Definition 3 (indices).**
- Player i is a *swing* in S when i ∈ S, v(S) = 1 and v(S∖{i}) = 0.
- The Banzhaf index is βᵢ = sᵢ / Σⱼ sⱼ, where sᵢ is the number of swings of i. If there are no swings, β = 0.
- The Shapley–Shubik index is φᵢ = Σ_{S⊆N∖{i}} |S|!(n−|S|−1)!/n! · (v(S∪{i}) − v(S)).

## Results

**Sats 1 (monotonicity).** If S ⊆ S′, then v(S) ≤ v(S′).

*Bevis.* If v(S) = 1, some compatible T ⊆ S has w(T) ≥ q. Then T ⊆ S′ as well, so v(S′) = 1. ∎

Sats 1 is why Definition 2 uses "some compatible subset" rather than "S itself is compatible". With the second definition, adding a forbidden partner to a winning coalition would make it lose. The game would then not be monotone, and φ could be negative.

**Sats 2 (efficiency).** If v(N) = 1, then Σᵢ φᵢ = 1. If moreover Σⱼ sⱼ > 0, then Σᵢ βᵢ = 1.

*Bevis.* Order the players in a permutation π and add them one at a time. By Sats 1, v rises exactly once along the sequence, from v(∅) = 0 to v(N) = 1. Exactly one player, the pivot, is the one who makes it rise. φᵢ is the share of the n! permutations in which i is pivot: the weight |S|!(n−|S|−1)!/n! counts the permutations in which exactly S precedes i. Every permutation has exactly one pivot, so the shares sum to 1. For β the claim follows directly from the normalisation. ∎

**Sats 3 (dummy player).** If sᵢ = 0, then βᵢ = φᵢ = 0.

*Bevis.* sᵢ = 0 means v(S∪{i}) = v(S) for every S ∌ i. Every term in φᵢ is then zero. ∎

**Sats 4 (without restrictions).** If F = ∅, then v(S) = 1 exactly when w(S) ≥ q, which is the ordinary weighted majority game.

*Bevis.* With F = ∅ every subset is compatible. Since w is monotone in S, the largest subset is S itself. ∎

**Sats 5 (restrictions can make a majority impossible).** If every subset T with w(T) ≥ q contains a pair from F, then v(N) = 0. In that case every sᵢ = 0 and every φᵢ = 0.

*Bevis.* By Definition 2, no subset of N is both compatible and winning, so v ≡ 0. ∎

The reference case "restriction blocks every majority" shows Sats 5. In it the tool reports that no majority can form, instead of reporting indices.

## Verification

- `model.py` is the reference implementation. It uses exact rational arithmetic and only the standard library.
- `reference_results.json` holds six fixed cases. `python -I lab/power-index/model.py --check` fails if the file is out of date.
- `website/tests/test_ppir_tools.py` checks Sats 1–5 on the reference cases. It also checks that the browser port `website/assets/lab-power-index.js` gives the same numbers, within 1e-9.

## Not covered

- Real seat numbers, real parties and real declarations of vetoes. The weights in the cases are chosen for demonstration.
- Policy distance, the order in which coalitions form, and abstention.
- Any claim that a swing equals influence on policy.
