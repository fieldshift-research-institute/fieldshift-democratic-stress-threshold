# Data dictionary

Missing values are `null` in JSON and an empty cell in CSV. They are never zero.

## Record file, `fsri-nvc-records/1`

Top level: `schema`, `data_category` (must be `SYNTHETIC_ONLY`), `commitments`, `actions`, `pairs`. At most 200 rows per list and 300
characters per text. Unknown fields are refused.

| Field | In | Meaning |
|---|---|---|
| `commitment_id`, `action_id` | commitments, actions, pairs | Unique ID |
| `event_id` | commitments, actions | Event the record describes. Several reports may share one event |
| `actor`, `policy`, `target`, `condition`, `mandate` | commitments, actions | Fields that must agree for a match |
| `from`, `to` | commitments | Period of validity, YYYY-MM-DD |
| `date` | actions | Date of the action, YYYY-MM-DD |
| `source_status` | commitments, actions | synthetic, alleged, primary_document, unknown |
| `text` | commitments, actions | Short neutral description |
| `verdict` | pairs | fulfilled, partly, contradicted, undecidable, not_applicable |
| `reason` | pairs | Reason for the verdict |

## Export files, `fsri-nvc-export/1`

JSON has `meta` and `data`. CSV has the same metadata as lines that begin with `#`. `meta` holds the view, model version, data category,
label and settings. A bench export also has `run_schema`, `dgp_version`, `scenario`, `parameters`, `replications`, `seed` and `command`.

## Generated data, `fsri-nvc-data/1`

| File | Columns |
|---|---|
| H1 | context, period, respondent, R_demo_observed, B_demo, O, shared_event, dA_observed, R_demo_next_observed, B_demo_next |
| H3 | office, period, burden, staffing, E, X, N, M |
| H4 | case, history, policy_direction, shared_event, procedure_weakened, explicit_denial, outcome_later, outcome_time |

## Evidence register, `evidence.json`

`sources`, `claims` and `events`. Each source has a reading level (none, metadata, search_snippet, abstract, official_decision, fulltext),
a strength that cannot exceed "low" before the source has been opened, and `version_hash` over its content.
