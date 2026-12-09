# Political Power, Institutional Resilience & Conflict Dynamics

Shared entrance under CapacityShift (FSRI-LAB-CAPACITYSHIFT), decided in FSRI-B39. Technical key
`lab.political_power_institutional_resilience`. It is **not** an FSRI identifier, not a lab module and not a registry
entry: FSRI-B31 (1) and (4) and FSRI-B32 stand unchanged. Status: preview only, owner review.

Synthetic demonstration model. Parameters are illustrative and do not represent empirical estimates of real-world
political actors.

## What is here

| Path | Content |
|---|---|
| `feature_flags.json` | `PPIR_HUB_PREVIEW`, `PPIR_SIMULATORS_PREVIEW`, `PPIR_EMPIRICAL_DATA` (must stay `false`). The production build ignores the flags and renders nothing from this folder. |
| `text/en.json`, `text/sv.json` | Page texts, kept outside `site.json` and `lab.json`, so the approved interface texts (FSRI-UI-EN, FSRI-UI-SV, FSRI-REG-LAB) are untouched. |
| `recovery/` | Democratic Recovery: ten dimensions, three separate series each (formal rules, practice, perception), no composite index. `MODEL.md`, `model.py`, `reference_results.json`. Experimental. |
| `moving-map/` | Moving Map Explorer: eight separate layers, case-specific occasions, MISSING and UNKNOWN never turned into 0. Experimental presentation model. |
| `conflict-scenarios/` | Extends the FSRI-B31 conflict feedback model with time-varying shocks and an institutional upper bound. With no shocks and U = 1 it equals the B31 map. |
| `parameter-recovery/` | Synthetic stress test of the conflict feedback estimator. The protocol was committed before the first run (`protocol.json`, then `run.py`, then `results.json`). |
| `governance/` | Status machine (four axes), status history, gates PPIR-A to PPIR-E. |
| `mctg.json` | Measurement plan for mandate (M), coalition capacity (C) and translation (T); gaps; no composite index; plan for comparing with nine established theories. |

The hypotheses PPIR-H1 to PPIR-H6 are records of kind `module_hypothesis` in the shared CapacityShift register
(`lab/capacityshift-cases/register.jsonl`). They are exploratory and proposed; none has been tested.

## Documentation

`docs/`: implementation report (tests, accessibility, security, source access, deployment and rollback),
research status policy, registry and data dictionary with the draft coding protocol, validation plan with the
parameter-recovery protocol and roadmap. The decision record is `docs/architecture/ADR-0002-ppir-entrance.md`. The
model specifications are the `MODEL.md` files.

## Commands

```
python -I lab/political-power-institutional-resilience/recovery/model.py --check
python -I lab/political-power-institutional-resilience/moving-map/model.py --check
python -I lab/political-power-institutional-resilience/conflict-scenarios/model.py --check
python -I lab/political-power-institutional-resilience/parameter-recovery/run.py --check
python -I lab/capacityshift-cases/register.py
python -I -m unittest discover -s website/tests -p test_ppir_hub.py
node website/tests/browser/ppir_check.mjs <chrome> _site ppir-check
```

The browser simulators are in `website/assets/lab-ppir-*.js`. The tests check each port against the reference
results of its Python model.

## Limits

- No empirical data. The cases C2026 and PROVISIONAL-IL-POWER-2026 are shown only as case templates and schedules.
- No status is raised, and no FSRI identifier is assigned, without the owner's own decision.
- Nothing here may appear on the public site until the owner decides so (gate PPIR-E).
