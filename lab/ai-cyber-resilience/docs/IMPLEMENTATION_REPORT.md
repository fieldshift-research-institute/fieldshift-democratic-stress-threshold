# Implementation report (2026-12-22)

Working ID FS-ACR-01. Synthetic deepening under CapacityShift, seven pages in Swedish and English. Base commit
`11556d7e52241569dd8ca014053a04434febda29`. Not in production: that needs the owner's approval of the registry entry.

## 1. Status per gate

| Gate | Status | Evidence |
|---|---|---|
| P0 identity, baseline | VERIFIED | Repository is the source of fieldshift.org (site.json, deploy workflow); baseline tests run before any change |
| P1 model and evidence status | VERIFIED | `test_acr.py` Queue, EvidenceAndStatus |
| P2 research design | IMPLEMENTED, not registered | Private draft, SHA-256 in `governance/status.json`; blockers listed on the method page |
| P3 interface | VERIFIED in preview | `acr_check.mjs`: 56 page loads, 703 checks |
| P4 dry-run rule engine | VERIFIED | `test_acr.py` Policy; no network, storage or evaluation API in the code |
| P5 tests | VERIFIED locally, except `separation` | That gate needs a CI secret; see the pull request |
| P6 merge, deploy, live address | INCOMPLETE | Owner approval, status change and the protected `production` environment are required |

## 2. Tests, local, before and after

| Check | Before | After |
|---|---|---|
| Unit tests | 333 run, 3 skipped, 0 failed | 382 run, 3 skipped, 0 failed |
| Browser: lab tools, PPIR | pass | pass |
| Browser: this lab | – | pass |
| Registry schemas, offline sync | pass | pass |
| Website gate, preview and production | BLOCKED on `separation` (and `deployable` for preview) | the same |

The three skipped tests are older ones that need `FSRI_SLOW` or `FSRI_LOCAL_EVIDENCE`; they are not counted as passed.

Production build before and after: the same 306 files. The only difference in 61 pages is the version stamp that follows from the
registry; the build manifest differs accordingly. Preview build: 17 added files, none removed; other changes are the version stamp,
the new card in CapacityShift and the new entry in the tool list.

## 3. Changes outside the lab's own files

- `tools/fsri_engine/build.py`: 9 added lines (import, construction, card, build, stray-file guard).
- `website/registry/tools.json`: one added entry, `OWNER_REVIEW`.
- `website/tests/test_ppir_hub.py`: the "tools.json is unchanged" guard allows this one entry, as it did for the proof-first tool.
- `website/tests/test_practical_value.py`: these pages belong to no module entry and are skipped there, as for the two earlier
  deepenings; `test_acr.py` checks their practical-value section.
- `.github/workflows/fsri-website-build.yml`: one added browser check and its report folder.

Unchanged: approved texts, `lab.json`, approvals, `fsri.css`, frozen data, other models, other repositories.

## 4. Findings

- Capacity signals (M1) did not reliably improve on history (M0) in the synthetic test. See `MODEL_CARD.md`.
- Uneven load leaves a queue in 66.5 % of the simulated half-years although average capacity is sufficient.
- A shared supplier makes two teams fail together in 9.8 % of the weeks, against 1.0 % with separate suppliers.
- The government assignment is dated 9 July 2026 on the government's page, not 20 July as in the working material.

## 5. Known limits

- External sources were checked through searches limited to the publishers' sites, not by reading the full text. Three news sources
  were not reached and are marked as unverified.
- No test with screen-reader software and no test with users.
- The page fingerprint of the draft shows only that such a file existed. It is not a registration.

## 6. Rollback

Before approval nothing is public, so reverting the merge commit is enough. After publication: revert, build, and deploy through the
protected workflow; or set the registry entry back to `OWNER_REVIEW`, which removes all pages and the card from the next build.

## 7. Ledger entry

| Field | Value |
|---|---|
| Date | 2026-12-22 |
| ID | FS-ACR-01 (working ID; no permanent FSRI identifier) |
| Type | Synthetic method study, preview |
| Model version | 0.1.0 |
| Result | H2 on synthetic data: no reliable gain. H1, H3, H4: not started |
| Preregistration | DRAFT_READY_FOR_REVIEW, not registered, no receipt |
| Next decisions (owner) | Approval for publication; smallest useful effect; ethical review; AI tool and version |
