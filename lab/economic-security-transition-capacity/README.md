# Economic Security & Transition Capacity (preview, FSRI-B45)

A deepening under CapacityShift (`FSRI-LAB-CAPACITYSHIFT`). The technical key is `lab.economic_security_transition_capacity`. It has no FSRI identifier. Status: OWNER_REVIEW and CONCEPT. Shown only in the preview build, behind `feature_flags.json`.

The question it asks: can a policy that strengthens the economic incentive to act also weaken a person's realizable capacity to act? It also asks how such a pattern can be told apart from established explanations. The 2025 reform of Swedish unemployment insurance is the case study.

| File | Content |
|---|---|
| `MODEL.md` | The three models as Definition → Proposition → Proof, the falsification tests, parameter recovery and the deviations recorded during development |
| `model.py` | Reference implementation; `python -I model.py` writes `reference_results.json`, and `--check` verifies it |
| `policy/*.json` | Rule sets as versioned data: `SE-UI-2025-10` (verified against SFS 2024:506 and 2024:1350 on 2026-12-12) and a hypothetical rule set without step-downs |
| `evidence.jsonl` | Append-only evidence register for the case: claims with the seven evidence statuses, and hypotheses H1 to H8. It is validated by `lab/capacityshift-cases/register.py` |
| `PREREGISTRATION_DRAFT.md` | Draft analysis plan. It is not registered anywhere and has no identifier |
| `text/{en,sv}.json` | Page texts (preview only, not approved interface text) |
| `governance/status.json` | Status axes; every change is an owner decision |

What it is not:
- It is not an official benefit calculator. M1 simplifies the rules and assumes a net share instead of calculating tax.
- It is not an estimate for Sweden or for any person. All behaviour parameters are synthetic.
- It does not collect data. `ICD_EMPIRICAL_DATA` and `ICD_DATA_COLLECTION` must stay false, or the build stops.

The browser version of the models is `website/assets/lab-icd-model.js`. Its tests (`website/tests/test_icd.py`) require it to reproduce `reference_results.json`.
