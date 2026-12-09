# Evidence and hypothesis registry, data dictionary and coding protocol (draft)

## 1. One register

The entrance has no register of its own. Claims, cases and hypotheses live in the shared CapacityShift register
`lab/capacityshift-cases/register.jsonl` (FSRI-B32), validated by `register.py`:

- append-only and hash-chained: every record has `seq`, `prev` (the previous record's sha256) and `sha256`;
  editing or removing an earlier record breaks validation;
- a claim's evidence status follows the FSRI-B32 machine: it starts at UNKNOWN, REPORTED or NOT_APPLICABLE and may
  move to PRIMARY_VERIFIED, INDEPENDENTLY_CORROBORATED, CONTRADICTED or DISPUTED only with a `source_ref`;
- a change is a new record for the same claim, never an edit.

## 2. Record kinds

| Kind | Required fields | Added by |
|---|---|---|
| `case` | case_id, name, status_note | FSRI-B32 |
| `claim` | case_id, claim_id, topic, evidence_status, primary_source_to_obtain, … | FSRI-B32 |
| `hypothesis` | case-level hypotheses | FSRI-B32 |
| `module_hypothesis` | hypothesis_id, title, statement, rationale, operationalisation, independent_variables, dependent_variables, rival_explanations, falsification, evidence_requirements, analysis_plan, limitations, design, status, cases, case_hypotheses, source, recorded_at | FSRI-B39 (this work) |

`module_hypothesis` rules: every listed case must be registered; `design` is EXPLORATORY or CONFIRMATORY; a
CONFIRMATORY hypothesis needs a `preregistration` and cannot be PROPOSED; status follows the hypothesis machine
(PROPOSED → PREREGISTERED → SUPPORTED / NOT_SUPPORTED, or ABSORBED). Text fields are bilingual `{en, sv}`.

PPIR-H1 to PPIR-H6 are recorded as EXPLORATORY and PROPOSED for the cases C2026 and PROVISIONAL-IL-POWER-2026, each
linked to the case-level hypotheses it builds on (`case_hypotheses`). None has been tested.

## 3. Evidence fields of the order (section 17)

Checked on claim records when present (older records have none of them and stay valid):

| Field | Rule |
|---|---|
| publication_date, event_date, observation_date, retrieval_date, verification_date | UTC: `YYYY-MM-DD` or `YYYY-MM-DDThh:mm[:ss]Z` |
| source_url | a public `https://` address; links to internal document stores (cloud drives and shared office documents) are rejected |
| document_sha256 | 64 lowercase hexadecimal digits: the hash of the archived source document |
| public_visibility | PUBLIC or INTERNAL |
| supersedes | the sha256 of an earlier record of the same claim |

## 4. Data dictionary of the simulators (all synthetic)

| Simulator | Unit | Variables | Missing values |
|---|---|---|---|
| Mandate vs. Power | synthetic actor A–F | seats (0–60), quota (34–90 % of seats), forbidden pairs; out: seat share, swings, Banzhaf, Shapley–Shubik, Banzhaf without restrictions, membership in possible majorities; bargaining power NOT_MODELLED | none |
| Democratic Recovery | dimension × step | F formal rules, P practice, Q perception, each in [0, 1]; parameters implementation capacity, r_P, r_Q (all [0, 1]), steps 12–240 | NOT_APPLICABLE for F and P of public trust |
| Conflict Feedback scenarios | step | A, B in [0, U]; a, b, c, d in [−1.5, 1.5]; u_A, u_B in [−1, 1]; U in [0.05, 1]; one shock {t, actor, size} | none |
| Moving Map Explorer | layer × actor × occasion | value in [0, 1] with half-width in [0, 0.5], or MISSING, or UNKNOWN | MISSING (no observation) and UNKNOWN (observation not codable) are never turned into 0 |

Every export carries `model_version`, `data_category: SYNTHETIC_DEMONSTRATION`, the exact label and
`empirical_data: false`. CSV cells that start with `= + - @` and are not numbers get a leading apostrophe.

## 5. Coding protocol (draft, not fixed: gate PPIR-C.2 is NOT_MET)

For each statement or event in a case, code six levels separately and never infer one from another:

1. claim (someone says something is so), 2. intention, 3. proposal, 4. decision, 5. implementation, 6. outcome.
A causal effect is a seventh, separate statement that needs its own design and evidence.

- Every coded unit names its actor at the level of the person or body that acted, not a nation or a people.
  Actors are not treated as homogeneous, and responsibility is not equated between actors.
- Every unit gets an evidence status from the shared register and at least one source with the section 17 fields.
- Dates are the event date, not the publication date, unless only the latter is known; then the event date is UNKNOWN.
- Two coders code independently; agreement is reported before any analysis. Disagreements are kept, not averaged.
- The protocol is frozen and committed before the first real coding, as for the parameter-recovery protocol.

For C2026 the frozen sample of 48 pledges, its coding and its identifiers are not touched by this work.
