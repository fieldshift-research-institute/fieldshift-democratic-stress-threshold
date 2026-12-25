# Implementation report, FS-NVC-01

Date: 2026-12-25. Baseline: `dc108a3f6363e5202bf14fda927d748888ca15c7`. The release decision belongs to the owner.

## Change set

New files under `lab/normative-congruence-protection-capacity/`, `tools/fsri_engine/nvc.py`, three `website/assets/lab-nvc*` files and two test
files. Two shared files are changed by addition only: nine lines in `tools/fsri_engine/build.py` and one entry in
`website/registry/tools.json`. No other module's logic, data, thresholds, history, versions or pages are changed.

## Safeguards

- Production shows nothing from the lab until the owner approves the entry and the page inputs match the approved hash.
- Flags for empirical data, live signals and data collection stop the build when switched on.
- `REGISTERED` needs a well-formed receipt, a named person's check of the public record and four approvals. The code checks form, not truth. Passing tests never raises the research status.
- The pages make no network request, store nothing and use no inline script or style. Imported files pass the strict record check. Text
  that could run as a formula in a spreadsheet is neutralised in CSV.

## Two older tests need the owner's decision

`website/tests/test_ppir_hub.py` allows only named new entries in `tools.json`, and `website/tests/test_practical_value.py` lists the page
families that are checked elsewhere. Both fail by design when a new lab is added. They are left unchanged here. A separate proposed patch
adds this lab to both lists, as was done for FS-ACR-01, and adds a browser step to the CI workflow.

## Kinds of test

| Kind | What it shows | What it does not show |
|---|---|---|
| Program test | The code follows its specification | That a hypothesis is true |
| Method test on generated data | How often the method errs when the answer is known | Anything about a real country |
| Empirical validation | Not done | |
