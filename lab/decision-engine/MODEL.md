# Parliamentary decision engine

Version 0.1.0. Module FSRI-LAB-CAPACITYSHIFT. Order FSRI-LAB-PMRC-001, section 10. Decision FSRI-B32 (shared infrastructure with PPIR).

The engine evaluates a parliamentary decision under the rule that applies to that decision. From recorded votes it computes which groups had **counterfactual decisive capacity**.

The engine does not measure actual decisive capacity in a later decision, and it does not measure policy influence (see the section "What the engine does not measure").

## Assumptions

- **A1 (bound rule).** Every decision names a rule in `rules.json`. Each rule is bound to an institution, a jurisdiction and one or more decision types, and the engine refuses a decision that does not match its rule. There is no universal majority rule.
- **A2 (recorded votes).** Every member is in exactly one category: Ja, Nej, Avstår or Frånvarande. A group's counts may come from member-level votes, so party splits are kept.
- **A3 (ceteris paribus).** A counterfactual changes only the named group's members. It moves them between categories, and it never adds or removes members. Every other recorded vote stays fixed.
- **A4 (feasibility).** That a reallocation is arithmetically possible says nothing about whether it was politically feasible. The engine never treats an arithmetically possible coalition as a feasible one.
- **A5 (legal readings).** The rule statements in `rules.json` are the analyst's readings, and each is marked with its status. The legal texts are not archived in this repository.

## Definitions

**Definition 1 (decision).** A decision d has:
- an institution, a jurisdiction, a decision type and a rule r(d);
- a number of members M;
- groups g with counts (J_g, N_g, A_g, F_g), where Σ_g (J_g + N_g + A_g + F_g) = M.

The totals are J = Σ J_g, N = Σ N_g, A = Σ A_g and F = Σ F_g.

**Definition 2 (yes/no rules).**
- *Negative parliamentarism:* the proposal is rejected if and only if 2N > M.
- *Positive parliamentarism:* the proposal is approved if and only if 2J > M.
- *Simple majority of votes cast:* the proposal is approved if J > N and rejected if N > J. If J = N, the result is TIE_UNRESOLVED, because the rule's tie-break (for example drawing lots) is outside the model.

**Definition 3 (reallocation).** A reallocation of group g replaces (J_g, N_g, A_g, F_g) with non-negative integers that have the same sum. Its *cost* is the number of members who change category:

Σ_k max(0, old_k − new_k).

**Definition 4 (counterfactual decisive capacity).** Group g has counterfactual decisive capacity in d if some reallocation of g reverses the outcome under r(d) (a tie does not count as a reversal). Its *minimum number of switches* is the smallest cost among such reallocations.

**Definition 5 (sequential pairwise decision).** For alternatives in a stated order (a₁, …, a_m):
- The current alternative c starts as a₁.
- At stage i, c meets a_{i+1}. A group votes for the alternative it ranks higher. If both alternatives are not in its stated ranking, it abstains.
- The alternative with more votes becomes the new c. A tie gives TIE_UNRESOLVED.
- The outcome is c after the last stage.
- If no order is stated, the result is BLOCKED.

**Definition 6 (plurality).** The alternative with the most first-preference votes wins. A tie at the top gives TIE_UNRESOLVED.

## Results

**Sats 1 (threshold under negative parliamentarism).** Under negative parliamentarism with M members, the proposal is rejected if and only if N ≥ ⌊M/2⌋ + 1. For M = 349 the threshold is 175.

*Bevis.* N is an integer, so 2N > M is equivalent to N > M/2, which is equivalent to N ≥ ⌊M/2⌋ + 1. For M = 349, ⌊349/2⌋ + 1 = 174 + 1 = 175. ∎

**Sats 2 (minimum switches when a proposal was approved under negative parliamentarism).** Suppose d was approved, so N < ⌊M/2⌋ + 1. Let t = ⌊M/2⌋ + 1 − N. For a group g:
- g has counterfactual decisive capacity if and only if J_g + A_g + F_g ≥ t;
- its minimum number of switches is then t.

*Bevis.* Only members who move into Nej increase N, and each such move increases N by exactly 1 (Definition 3). Moves between Ja, Avstår and Frånvarande leave N unchanged. Reversal requires the new N to reach N + t (Sats 1). So at least t members of g must move into Nej, and that is possible if and only if g has at least t members outside Nej. Moving exactly t of them achieves N + t, so the minimum is t. ∎

*Corollary (C2026, 30 November 2026).* The frozen baseline v0.1 gives N = 158 and M = 349, so t = 17. The table shows the votes outside Nej per group:

| Group | Ja + Avstår + Frånvarande | Capacity |
|---|---|---|
| SD | 0 + 61 + 1 = 62 | yes |
| C | 16 + 2 + 0 = 18 | yes |
| M | 70 | yes |
| KD | 22 | yes |
| L | 19 | yes |
| S, V, MP | 0 (all voted Nej) | no |

Every group with capacity needs exactly 17 switches. If all of C votes Nej, N becomes 158 + 18 = 176.

This shows how weak the concept is on its own. Every party that did not vote Nej, including the parties that proposed the prime minister, had counterfactual decisive capacity. A4 and the separate concepts in the next section are therefore necessary.

**Sats 3 (the order of votes can decide the outcome).** Under sequential pairwise decisions (Definition 5), the outcome can depend on the order when the majority preferences form a cycle.

*Bevis.* Take three groups of 40, 35 and 26 members (101 in total) with these rankings:

| Group | Members | Ranking |
|---|---|---|
| A | 40 | X > Y > Z |
| B | 35 | Y > Z > X |
| C | 26 | Z > X > Y |

The pairwise votes are:

| Pair | Votes | Winner |
|---|---|---|
| X against Y | 66 against 35 | X |
| Y against Z | 75 against 26 | Y |
| Z against X | 61 against 40 | Z |

So every alternative loses to another.

| Order | Stages | Outcome |
|---|---|---|
| (X, Y, Z) | X beats Y, then Z beats X | Z |
| (Y, Z, X) | Y beats Z, then X beats Y | X |
| (Z, X, Y) | Z beats X, then Y beats Z | Y |

Three orders give three different outcomes. ∎

The engine therefore never guesses the order of votes (propositionsordning). For the framework decision 2026/27:FiU1 the rule has status BLOCKED, until the order is archived in a snapshot taken after the decision.

**Sats 4 (bound rules).** `evaluate` gives a result only for a decision whose institution, jurisdiction and decision type match its rule.

*Bevis.* `rule_for` compares all three fields and raises EngineError on the first mismatch, before any count is made. The test `test_rule_must_match_decision` exercises each field. ∎

## What the engine does not measure

| Concept | Where it is handled |
|---|---|
| Counterfactual decisive capacity | **Here**, from recorded votes, with A3 and A4 |
| Actual decisive capacity in the budget decision | The outcome snapshot after 9 December 2026, with the archived order of votes and member votes |
| Observed policy influence | The evidence register and process tracing. It is never derived from votes alone, and agreement between a party's preference and an outcome is not evidence that the party caused it |
| Power indices (Banzhaf, Shapley–Shubik) | `lab/power-index` (FSRI-B31), as established comparison models |

## Reproduction

```
python -I lab/decision-engine/engine.py --check
python -I -m unittest discover -s website/tests -p "test_decision_engine.py"
```
