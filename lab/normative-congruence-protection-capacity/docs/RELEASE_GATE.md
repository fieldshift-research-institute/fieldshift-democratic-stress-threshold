# Release gate for FS-NVC-01

Nothing is released until every row holds **for the same commit**. A row without evidence counts as not passed.
The label stays synthetic, draft and not registered throughout. A release is not a registration and not a validation.

| # | Requirement | Evidence |
|---|---|---|
| 1 | CI passes on the final commit: `gate` and `build` | Run links and commit SHA |
| 2 | This lab's tests and all older test groups pass in that same run | Unit suite and the five browser check steps |
| 3 | The separation check passes with the CI secret | Gate report in the run |
| 4 | Every skipped or failing check is listed and compared with the baseline | See below |
| 5 | The owner's approval names the final `page_content_sha256` and says that the lab is synthetic, a draft and not registered | A record in `website/registry/approvals.json` |
| 6 | Approval and registry status are changed in a commit of their own, with its own review | The commit |
| 7 | The production build differs from the previous one only in this lab's pages and assets, the pages that list the lab, the sitemap, version stamps and the build manifest | File comparison |
| 8 | The rollback is tried: reverting gives the same tree as before | Tree hashes |
| 9 | After deployment: public address, deployed SHA and digest, and a smoke test of the older modules | Deployment run and test log |

A changed page input changes the hash. Rows 1–8 then start again.

`test_ppir_hub.py` stops an approval of this lab on purpose. The commit in row 6 has to widen that list by this one entry, openly.

## Checks that are not green on the baseline either
- `test_recovery_results_are_current` and `test_verdict_rates_are_current` (BrainShift) are slow and skipped unless `FSRI_SLOW=1`.
- `test_44_main_unchanged` is skipped unless `FSRI_LOCAL_EVIDENCE=1`. Switched on, it fails: it compares with an older `main`.
- Without the CI secret the separation check is BLOCKED, and the local quality gate therefore fails.
- `deployable` is BLOCKED in every preview build by design.
