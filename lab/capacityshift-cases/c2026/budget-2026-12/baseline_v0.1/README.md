# C2026 · budget event series · prospective baseline v0.1

This is a frozen snapshot of what Sveriges riksdag's open data showed on **2026-12-07 at 21:58–21:59 UTC**. That is before the planned budget debate and framework decision on 9 December 2026. It is the prospective baseline that the order FSRI-LAB-PMRC-001 asks for.

- **Case:** C2026, the existing longitudinal case identifier. The budget process is an event series within it, not a new case.
- **Frozen pledge sample:** the 48 policy pledges are not included here and are not changed.
- **`raw/`:** byte-exact server responses, with response headers (the server `Date` header is a third-party time stamp) and `retrieval_log.tsv`. Nothing in `raw/` may ever be edited; Git stores it with `-text`.
- **`derive.py`:** turns `raw/` into `baseline.json` and `MANIFEST.json`, which holds the SHA-256 of every raw file and every derived file. `python -I derive.py --check` must pass.
- **Later information:** goes into a new version (`baseline_v0.2`, `outcome_v0.1` and so on), never into this folder.

## What is verified (PRIMARY_VERIFIED, from the Riksdag's own records)

- **Prime minister vote, 30 November 2026** (`HE191130-1`):
  - totals: 127 Yes, 158 No, 63 abstained, 1 absent;
  - by party: C 16 Yes / 7 No / 2 abstained; SD 61 abstained / 1 absent; M 70, KD 22 and L 19 Yes; S 99, V 30 and MP 22 No;
  - the 349 members in the vote record are distributed M 70, C 25, KD 22, L 19, SD 62, S 99, V 30 and MP 22.
- **FiU1 2026/27, "Statens budget 2027 – Rambeslutet"** (`HE01FiU1`): status *planerat* (planned).
  - Preparation took place on 3 and 7 December.
  - Tabling, adjustment and printing permission are planned for 8 December, and treatment for 9 December.
  - The chamber calendar lists, without linking them to FiU1, a debate on proposals at 09:00 and a decision at 09:01 ("Ingen starttid") on 9 December.
  - The report treats 28 budget motions and the budget bill for 2027.

## Counterfactuals (analyst's reading, not Riksdag statements)

Under Regeringsformen 6 kap. 4 §, the proposal is rejected only if more than half of the 349 members, that is at least 175, vote No. All other votes are held fixed in each case.

- **17 of the abstaining SD members vote No:** 175 No, so the proposal is rejected.
- **The 18 C members who voted Yes or abstained vote No:** 176 No, so the proposal is rejected.

These numbers show counterfactual decisive capacity under the stated rule only. They are not evidence of an agreement, budget support or influence on policy.

## Not verified here

See `not_verified_in_this_snapshot` in `baseline.json`. The list covers:
- the Election Authority's mandate figures;
- the Centre Party council decision;
- the change of government;
- the statements of 6 December;
- the pledge identifiers.

The ChatGPT files `C2026_empirisk_baslinje.docx` and `C2026_kodningsunderlag.zip` were not found on Drive (SOURCE_ACCESS_BLOCKED). Their content is not used or recreated.
