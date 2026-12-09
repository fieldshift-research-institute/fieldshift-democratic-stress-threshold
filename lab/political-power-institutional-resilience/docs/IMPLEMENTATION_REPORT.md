# Implementation report (2026-12-09)

Scope: path A+ under FSRI-B39. A shared preview entrance under CapacityShift with eleven pages in Swedish and English,
four synthetic simulators, registers, status machine, gates, parameter recovery, tests and documentation. Nothing
reaches the public site. Architecture and reasons: `docs/architecture/ADR-0002-ppir-entrance.md`.

## 1. What was built

| Part | Files |
|---|---|
| Page generator (preview only) | `tools/fsri_engine/ppir.py`, three hooks in `tools/fsri_engine/build.py` |
| Texts | `text/en.json`, `text/sv.json` (same keys) |
| Mandate vs. Power | `website/assets/lab-ppir-mandate.js`, reusing the unchanged FSRI-B31 power-index model |
| Democratic Recovery (experimental) | `recovery/` (MODEL.md, model.py, reference results), `website/assets/lab-ppir-recovery.js` |
| Conflict Feedback scenarios | `conflict-scenarios/`, `website/assets/lab-ppir-conflict.js`, reusing the unchanged FSRI-B31 spectrum |
| Moving Map Explorer (experimental) | `moving-map/`, `website/assets/lab-ppir-moving-map.js` |
| Contribution, limits and further research | One page per language (`contribution` in the texts): per model what is established, what is only shown with synthetic data, what needs real data and what the method cannot establish; how to build on it with real data; comparison with established models, with reasons; the research path through gates A–E. Every simulator page links to its own section. The texts explain the models in plain words. |
| How the models improve | One page per language (`development`): the models as ongoing work towards Expanding Humanity's Atlas; how CapacityShift, DemShift and Moving Map fit together, with questions to be tested; for each model concrete improvements with the reason and how each is tested; FSRI's working methods; how others can contribute. |
| Plain-language simulator pages | The four simulator pages are rewritten in plain words in both languages (labels, result texts, assumptions, limits), and each has a section "How to use the simulator" with steps and three things to try. Every try-it example was checked against the running model. |
| Riksdag 2026 module (owner request 2026-12-09) | The mandate page has a section with the official final seats of the Swedish Riksdag 2026 (Valmyndigheten, confirmed 2026-09-19; `riksdag-2026/seats.json`, source URLs inside). Only seats and vote shares are recorded; nothing else about the parties is coded. The same simulator code runs on these seats (prefix `rd`), the default quota of 50 % gives the real majority of 175 of 349, and exports carry `data_category: OFFICIAL_SEAT_DISTRIBUTION` and the source instead of the synthetic label. `PPIR_EMPIRICAL_DATA` stays off: the module adds official seat counts, not coded research data, and computes arithmetic, not measured influence. Negative parliamentarism is named as not modelled. |
| Riksdag 2022 module (owner request 2026-12-09) | The same section for the 2022 election (prefix `rd22`, `riksdag-2022/seats.json`): the seats of Valmyndigheten's decision of 2022-09-17 (VAL-537, corrections of 2022-09-23 that do not change the seats). Only seats and vote shares; exports labelled as official seats with the source. |
| Government formation (owner request 2026-12-09) | A section on the mandate page (`lab-ppir-government.js`, prefix `gv`) for 2026 and 2022: every government of one to four parties with a minimal set of support parties reaching 175 of 349 seats, ranked by a score (salience-weighted agreement per policy area times deductions for surplus seats, number of parties and a small government carried by larger support parties), a softmax model weight, and an analysis of a chosen constellation (policy areas in descending order of agreement, the largest disagreements, the prime-minister vote under negative parliamentarism, the budget). Party positions: Chapel Hill Expert Survey 2024, means file version 2, country 16, copied unchanged into `party-positions/ches-2024-sweden.json` with citation, DOI, data and codebook URLs; FieldShift codes nothing. The owner chose the published expert survey over user-set positions in this chat. `PPIR_EMPIRICAL_DATA` stays off: no FieldShift codings, the ranking and weights are labelled as model arithmetic, not a forecast, and exports carry `data_category: OFFICIAL_SEATS_AND_PUBLISHED_EXPERT_SURVEY` with both sources. Tolerated minority governments (owner request 2026-12-09, after the current government was missing from the list): one or two abstaining parties, each needed, so that fewer than 175 vote against the prime minister; such governments get a small deduction for having no budget majority, and the analysis names the parties decisive for the budget. The governments actually formed are always shown with their real place and marked: 2026 M, C, KD, L tolerated by SD (riksdagen.se, 2026-11-30: 127 yes, 158 no, 63 abstained, 1 absent; Speaker's statement on the four-party government), 2022 M, KD, L supported by SD (riksdagen.se, 2022-10-17). The 2026 government ranks 645th of 3,943 with the default assumptions; the parameters were not tuned to move it, and the texts explain why it ranks low (the spread between C and M/KD within the government, and between C and SD). The positions were judged in 2024, so the 2022 check is not a test of prediction. Parties' statements (owner request 2026-12-10): riksdag-2026/statements.json (PUBLISHED_STATEMENTS) holds ten public statements on forming a government, each with an https source checked on 2026-12-10 (SVT, Sveriges Radio, TV4, Kvartal, Börsvärlden, party websites), FieldShift's translation into one of four rule types, and later changes; eight were made before the election, two after it (SD's toleration on 2026-11-06, which replaces SD's earlier line, and Kristersson's no to an S and M government on 2026-11-17). An optional filter keeps only governments that agree with the statements; a second option also applies the post-election statements. A comparison table shows the current government and four sourced alternatives (S, C and MP with V as support party; the Speaker's centre government; S alone; M, KD, L and SD) with votes, budget, score and place with and without the filter, and the reason when a government is missing. Figures with the default assumptions: all 3,943; with the pre-election statements 383, the current government missing (it goes against SD's line; it would come 23rd); with the post-election statements as well 796, the current government 55th. A section explains what the place means and that the model has not been tested against how long governments last. Tests check the seats, spot values of the survey and every figure quoted in the texts. |
| Glossary and term boxes | `glossary` in the texts: 86 terms with plain explanations. The glossary page lists all of them; every other page ends with a box that explains the terms found in its own visible text (`Hub.terms_on`). The tests check that every term is used on some page. |
| Shared browser code and styles | `website/assets/lab-ppir-common.js`, `website/assets/lab-ppir.css` |
| Status and gates | `governance/` |
| Hypotheses PPIR-H1–H6, section 17 fields | `lab/capacityshift-cases/register.py`, `register.jsonl` (append only) |
| Parameter recovery | `parameter-recovery/` |
| Measurement plan | `mctg.json` |
| Tests | `website/tests/test_ppir_hub.py`, `website/tests/browser/ppir_check.mjs`, one CI step |

## 2. Test report

- `python -I -m unittest discover -s website/tests -p test_ppir_hub.py`: 34 tests, all pass. They cover the reference
  models (`--check`), the theorems in MODEL.md, invalid and extreme parameters, the three browser ports against the
  Python references (tolerance 1e-9; largest observed difference 5e-13), feature flags (empirical data on, unknown
  flags, wrong types, simulators without the entrance), the production build (no file and no mention of the entrance),
  the production guard, simulators off (no simulator page, so a direct address gives 404), the status machine
  (nine forbidden transitions), the gates (five kinds of false PASS), the register (confirmatory without
  preregistration, unregistered case, six kinds of bad section 17 field, edited history), the parameter-recovery
  result and protocol hash, page structure, language parity, internal links, and that the registries, approved texts,
  C2026 folder, existing tools and `fsri.css` are unchanged against main and the register only grows.
- Full suite `python -I -m unittest discover -s website/tests`: see the pull request for the run on this branch.
  One existing test was narrowed: `test_practical_value.py` maps every `laboratory/*.html` page to a registered tool,
  and the entrance pages belong to none. It now skips them; `test_ppir_hub.py` checks their practical-value section
  (second section, every point, the entrance's own presumptive sentence). The lab-page count of the sentence
  "Planned module: …" is unchanged, because the entrance uses its own sentence.
- Website gate (preview): the same result as on main. Only `separation` (the pattern is a CI secret) and `deployable`
  (a preview build is never deployable) are blocked; 63 pages instead of 41 (11 new pages × 2 languages).
- Browser check `ppir_check.mjs` in headless Chrome: 88 page loads (11 pages × 2 languages × 320, 375, 768,
  1440 px) and the four simulators in both languages, with no failures and no console errors.
- Production comparison: production built from main and from this branch give the same files with the same bytes,
  except the version stamp in the footer (the git commit) and the manifest hashes that follow from it.

## 3. Accessibility report

- Every slider, select and checkbox has a visible `<label>` (checked in the browser for all four simulators).
- Results are in `aria-live="polite"` regions; plots are `role="img"` SVGs named by a `<title>`, and every plot has
  the same numbers in a table with `scope` headers.
- Series differ by line pattern as well as colour (solid, dashed, dotted, dash-dot), so colour is never the only cue.
  MISSING and UNKNOWN are written out (× and ? in plots) and break lines instead of being drawn as zero.
- Keyboard: sliders move with the arrow keys and show a 3 px focus outline; buttons are native `<button>`s with a
  minimum height of 40 px; the sub-navigation marks the current page with `aria-current="page"`.
- No horizontal overflow at 320 px outside scrollable tables. Dark theme: the same drawing, dark palette.
- One `h1` per page; the practical-value section is second on every page (FSRI-B35).
- Not done: a test with assistive technology by a person. That needs a human tester.

## 4. Security report

- Content Security Policy unchanged: no inline script or style (checked by the gate and the tests).
- All dynamic text is set with `textContent`; no `innerHTML` with data. Server-side text passes through `esc()`.
- Nothing is sent or stored: exports are built in the browser as a Blob download. CSV cells that start with
  `= + - @` and are not numbers get a leading apostrophe (formula injection).
- Every model rejects non-finite and out-of-range input; the browser shows "–" instead of NaN or Infinity.
- The register rejects non-https source addresses and links to internal document stores. The tests scan the built
  pages and the module folder for internal links and local paths.
- No secrets, tokens or personal data in the code. Production stops (BuildBlocked) if a file of the entrance appears.

## 5. Source access

The two governing documents of the order were readable and were read read-only. Nothing from them was copied into
the repository: no text, no links, no file names. The pages use only committed, versioned files.

## 6. Deployment and rollback

- Preview: CI builds the preview and keeps it as the artifact `fsri-website-preview-<sha>`, with the browser reports.
- Production: nothing changes. Publishing the entrance would need the owner's approval of texts and models and a
  deliberate code change; none is part of this work.
- Rollback: set `PPIR_HUB_PREVIEW` to false, or revert the merge commit. Production is not affected.

## 7. Known limits

- Empirical data are off. C2026 and the Israel case are shown as case templates and schedules only.
- The two experimental models are not approved (gate PPIR-B.6). The Moving Map Explorer is a presentation model;
  FSRI's Moving Map has no published mathematical definition.
- The parameter-recovery test shows that the estimator fails under measurement error, unmodelled shocks and
  clipping. Real data would contain all three.
- The status label "Upcoming Research – Under Development" maps to OWNER_REVIEW + CONCEPT; no new status exists.
