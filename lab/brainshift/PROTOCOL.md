# BrainShift method lab: draft pilot protocol

Status: **protocol proposal, not approved**. Planned module FSRI-LAB-BRAINSHIFT (FSRI-B33). No participants are recruited, no data is collected, and no person or health data may be uploaded to FSRI's tools or repositories. A real study needs, at minimum:

1. Thomas's decision;
2. an ethical review under the rules that apply where the study is run;
3. informed consent;
4. a data management plan;
5. a preregistration on OSF before the first data point is collected.

> Synthetic demonstration model. Parameters are illustrative and are not estimates of real people's cognition, personality, empathy or intentions.

## 1. Question

Can differences in two-choice decisions be described as different parameters of one shared process model (M1)? Or does a specified alternative (M2, M3) forecast held-out trials better? The models are defined in `MODEL.md`.

## 2. Hypothesis register

| ID | Hypothesis | Model comparison | Status |
|---|---|---|---|
| BS-H1 | Differences in accuracy and response time between two conditions are described by a difference in drift in M1, with a shared boundary and Ter. | M1 vs M0 on held-out trials, rule from MODEL.md Def. 5 | Documented and tested on synthetic data only |
| BS-H2 | A leaky accumulator (M2) forecasts held-out trials better than M1. | M2 vs M1, same rule | Documented; the synthetic model-recovery study says that 900 trials per condition is not enough to identify λ = 8 in this design |
| BS-H3 | A change over time within one person is better described as a switch between two regimes than as stable or gradual. | M3 vs the better of stable and gradual, MODEL.md Def. 6 | Documented; on synthetic data with 30 blocks of 80 trials the switch is detected in only about one seed in three (`m3_power`), so the design has low power |
| BS-H4 | Pilot: the protocol can be run with real participants and gives enough trials per condition. | No model comparison; feasibility | **Protocol proposal only** |

"Documented" means written as Definition → Sats → Bevis with a reference implementation and tests. It says nothing about people.

## 3. Draft design (for review, not for use)

- **Task.** Two-choice discrimination with two difficulty levels, presented in alternation.
- **Trials.** At least 60 per condition for BS-H1. The synthetic results show that BS-H2 would need far more than 900 per condition, or a different design; BS-H2 is therefore not tested in a pilot.
- **Blocks.** At least 12 blocks for BS-H3, so that at least 8 forecast origins are available.
- **Split.** The first two thirds of the rounds are training and the last third is test. The split follows time order, never a random draw.
- **Exclusion.** No trials are excluded after the data have been seen. Omissions are kept as censored observations. Responses faster than Ter are kept; the model handles them through the bins.
- **Stopping rule.** Fixed number of trials. No interim analysis.

## 4. Analysis plan

1. Fit M1 and M2 (profile over λ) on the training part with the pattern search in `model.py`. The fit and evaluation seeds are written down before the analysis.
2. Compute the paired log-score differences on the test part.
3. Apply the decision rule (δ = 0.01, |d̄/SE| > 2, minimum 40 training and 20 test trials per condition). Report "insufficient data" and "cannot be distinguished" as outcomes, not as failures.
4. Run M3 on the block series (δ = 0.05, at least 8 origins).
5. Report all outcomes, including those that do not support a hypothesis.
6. Report the manifest (seeds, model version, data hash) for each run.

## 5. What a result can and cannot show

- If M1 beats M0, that shows that the shared process model forecasts this task better than the bin proportions do. It does not show that the drift is a stable trait.
- If M2 beats M1, that shows that the leaky form forecasts better in this data. It does not show anatomical differences between people, nor that the common-process idea is wrong in general.
- "Cannot be distinguished" does not show equivalence.
- No result says anything about personality, empathy, intentions or neural organisation.
- No FieldShift index, threshold or constant from institutional research is applied to cognition.

## 6. Sources

- Ratcliff, R., & McKoon, G. (2008). The diffusion decision model: Theory and data for two-choice decision tasks. *Neural Computation*, 20(4), 873–922.
- Busemeyer, J. R., & Townsend, J. T. (1993). Decision field theory: A dynamic-cognitive approach to decision making in an uncertain environment. *Psychological Review*, 100(3), 432–459. (Bibliographic data checked; full text not read by FSRI.)
- Usher, M., & McClelland, J. L. (2001). The time course of perceptual choice: The leaky, competing accumulator model. *Psychological Review*, 108(3), 550–592. (Bibliographic data checked; full text not read by FSRI.)

## 7. Open questions for the owner

- Whether BrainShift should get a project at all. That requires a decision that sets aside or fulfils "Depth before breadth".
- Who carries out the ethical review, and where.
- Whether BS-H2 should be dropped or redesigned, given the model-recovery result.

## History

- 0.1.0 (2026-12-08): First draft, FSRI-BRAINSHIFT-LAB-001, decision FSRI-B33.
