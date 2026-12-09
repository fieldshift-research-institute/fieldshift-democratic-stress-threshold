# Research status policy for the entrance

The order v1.0 uses its own status words. FSRI-B31 (4) and FSRI-B32 forbid new status values, so each one is mapped
to existing values. The order's words appear on the pages only as labels, never as stored states.

## Four separate axes

| Axis | Values | Who may change it | Where it is kept |
|---|---|---|---|
| Software | NOT_STARTED → IN_DEVELOPMENT → IMPLEMENTED → VERIFIED_IN_PREVIEW | the implementer, with evidence paths that exist | `governance/status.json` |
| Scientific | FSRI-B21 levels (UNASSESSED … PEER_REVIEWED), plus SUSPENDED and ARCHIVED; one step at a time | the owner only, with a decision reference FSRI-Bnn | `governance/status.json` |
| Publication | the policy states of the website engine (PRIVATE … OWNER_REVIEW, APPROVED_FOR_PUBLICATION, …) | the owner only, with a decision reference | `governance/status.json` |
| Evidence | NO_VERIFIED_EVIDENCE, SOME_VERIFIED, SOME_CONTESTED | derived, never set by hand | computed from the claims in the shared case register |

Rules enforced by `governance/status_machine.py` (tested in `website/tests/test_ppir_hub.py`):

- R1: every transition names evidence paths that exist in the repository.
- R2: scientific and publication transitions need `approved_by: "Thomas Hedlund Leijon"` and a reference FSRI-Bnn;
  an approval recorded by an AI or automated actor is rejected.
- R3: the scientific level moves one step at a time.
- R4: a transition changes exactly one axis.
- R5: the history is append-only (`seq` 1, 2, 3 …).

Finished software never raises the scientific status.

## Mapping of the order's words

| The order says | Stored as | Shown as |
|---|---|---|
| UPCOMING_RESEARCH | publication OWNER_REVIEW, scientific CONCEPT | "Upcoming Research – Under Development" / "Kommande forskning – under utveckling" |
| IN_DEVELOPMENT | software IN_DEVELOPMENT | "In development" |
| PROTOTYPE_READY | software IMPLEMENTED (scientific level unchanged) | "Implemented (not validated)" |
| PREVIEW_VERIFIED | software VERIFIED_IN_PREVIEW | "Verified in the preview build" |
| EMPIRICALLY_VALIDATED | not reachable without the owner: scientific RESEARCH_VALIDATED via EXPERIMENTAL and PROTOTYPE | – |
| PUBLISHED | publication APPROVED_FOR_PUBLICATION, by the owner | – |

## Current state (2026-12-09)

Software IMPLEMENTED; scientific CONCEPT; evidence NO_VERIFIED_EVIDENCE; publication OWNER_REVIEW. The step to
VERIFIED_IN_PREVIEW is left for after the owner has looked at the preview.
