# ADR-0002: Political Power, Institutional Resilience & Conflict Dynamics as a preview entrance under CapacityShift

Status: accepted by the owner as path A+ (FSRI-B39, 2026-12-09). Merge, content approval and production deploy are
still the owner's own decisions.

## Context

The implementation order "FSRI Lab: Political Power, Institutional Resilience & Conflict Dynamics" v1.0 asks for a new
lab module with its own pages, four simulators, an evidence and hypothesis register and research status
UPCOMING_RESEARCH. Three earlier decisions stand against parts of that:

- FSRI-B31 (1): the political-power track is a deepening of CapacityShift, not a new module or identifier.
- FSRI-B31 (4) and FSRI-B32: no new status values; "coming research" is publication status OWNER_REVIEW with
  level CONCEPT; claims use the shared CapacityShift case register and its evidence statuses.
- FSRI-B31 (3), before FSRI-B39: no new simulators beyond the two demonstration tools.

The owner chose A+. FSRI-B39 changes only B31 (3): two further synthetic simulators (Democratic Recovery and the
Moving Map Explorer) may exist, in preview only, behind a feature flag, labelled synthetic and experimental.

## Decision

1. One shared entrance, technical key `lab.political_power_institutional_resilience`, rendered as eleven pages in
   Swedish and English under `laboratory/political-power-institutional-resilience*`. It is reached from a card inside
   the CapacityShift module card on the laboratory page. No registry entry, no FSRI identifier, no new status value.
2. The generator is `tools/fsri_engine/ppir.py`, called from `build.py` only in preview builds. Production renders
   nothing from it, whatever the flags say, and the production build stops (BuildBlocked) if a file of the entrance
   appears in its output.
3. Feature flags in `lab/political-power-institutional-resilience/feature_flags.json`: `PPIR_HUB_PREVIEW`,
   `PPIR_SIMULATORS_PREVIEW`, `PPIR_EMPIRICAL_DATA`. Unknown flags, non-boolean values, simulators without the entrance
   and empirical data switched on all stop the build. Pages that are switched off are never generated, so a direct
   address gives 404.
4. Texts live in `text/en.json` and `text/sv.json` of that folder, not in `site.json` or `lab.json`. The approval
   locks FSRI-UI-EN, FSRI-UI-SV and FSRI-REG-LAB are therefore untouched; the texts are not owner-approved interface
   text, which is one more reason production never shows them.
5. Styles go in `website/assets/lab-ppir.css`, scripts in `website/assets/lab-ppir-*.js`. `fsri.css`,
   `lab-power-index.js` and `lab-conflict-feedback.js` are unchanged: the new pages load the existing tool script
   after a small shim in `lab-ppir-common.js` that receives the tool's model object, so the existing tools stay
   byte-identical.
6. Status is kept on four axes (software, scientific, evidence, publication) by a status machine with owner-only
   transitions for the scientific and publication axes. Gates PPIR-A to PPIR-E are named so they do not clash with
   other gate series.
7. Hypotheses PPIR-H1 to H6 are appended to the shared case register as a new record kind, `module_hypothesis`.
   The register stays append-only and hash-chained; older records are unchanged.

## Consequences

- The production site is byte-identical to main apart from the build's version stamp (checked by building both).
- The order's UPCOMING_RESEARCH is shown as the label "Upcoming Research – Under Development", mapped to
  OWNER_REVIEW + CONCEPT (see the research status policy).
- Publishing anything from the entrance needs: the owner's approval of the texts (they would have to move into the
  approved text files or get their own lock), the owner's approval of the two experimental models (gate PPIR-B.6),
  and a code change that lets production render the entrance. None of these is done here.

## Rollback

Set `PPIR_HUB_PREVIEW` to false (the preview then renders nothing from the entrance), or revert the merge commit.
Production is not affected either way.
