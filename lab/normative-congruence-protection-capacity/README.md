# Normative Congruence & Protection Capacity Lab (FS-NVC-01)

A synthetic deepening under CapacityShift. It keeps three layers apart: political movement (Moving Map), actual access
(CapacityShift) and institutional procedure (DemShift). There is no combined score, no alarm and no real data.

Status, each on its own axis: software TESTED, research CASE_CANDIDATE, data SYNTHETIC_ONLY, preregistration DRAFT and NOT
REGISTERED. The pages show in preview builds only, until the owner has approved the entry `FSRI-TOOL-NORMATIVE-CONGRUENCE`.

## Run

```
python -I lab/normative-congruence-protection-capacity/model.py --check
python -I lab/normative-congruence-protection-capacity/bench.py --check
python -I lab/normative-congruence-protection-capacity/bench.py --run h1_null --reps 1000 --seed 20261225
python -I lab/normative-congruence-protection-capacity/bench.py --data h1_small > data.csv
python -I lab/normative-congruence-protection-capacity/register.py --check
python -I -m unittest discover -s website/tests -p test_nvc.py
node website/tests/browser/nvc_check.mjs <chrome> <site_dir> <out_dir> [pages|en|sv|nav]
```

`bench.py --write` recomputes all 23 scenarios with 1000 replications (about three minutes on four cores).

## Files

| File | Role |
|---|---|
| `model.py`, `reference_results.json` | Deterministic model of the simulators, and its worked examples |
| `bench.py`, `bench_results.json` | Data-generating processes, estimators, Monte Carlo summaries |
| `register.py`, `evidence.json` | Source, claim and event register with reading level and hash |
| `feature_flags.json`, `governance/status.json` | Fail-closed flags and the status of each axis |
| `docs/RELEASE_GATE.md` | What must hold, for one and the same commit, before a release |
| `text/en.json`, `text/sv.json` | All page text |
| `MODEL.md`, `MODEL_CARD.md`, `DATA_DICTIONARY.md` | Definitions, limits and fields |
| `tools/fsri_engine/nvc.py` | Page generator |
| `website/assets/lab-nvc-model.js`, `lab-nvc-ui.js`, `lab-nvc.css` | Browser port, controls and styles |

After a change to any page input, set `page_content_sha256` in the registry entry to `nvc.content_sha256()`.

## Remove

Revert the commit. The lab adds its own files, nine lines in `tools/fsri_engine/build.py` and one entry in
`website/registry/tools.json`. No other module reads anything from it. Setting `NVC_PREVIEW` to false hides it without a revert.
