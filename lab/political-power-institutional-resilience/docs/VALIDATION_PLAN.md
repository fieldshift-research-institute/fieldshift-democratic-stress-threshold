# Validation plan, parameter-recovery protocol and roadmap

## 1. Gates

`governance/gates.json`, evaluated by `governance/gates.py` (fail-closed: a PASS without existing evidence paths,
an approval PASS without the owner's name and a decision reference, or a result criterion whose committed result
does not say PASS all stop the build).

| Gate | Purpose | State 2026-12-09 |
|---|---|---|
| PPIR-A | Research entrance in place | AWAITING_APPROVAL: everything technical passes; A.2 (owner approval of the research description) waits |
| PPIR-B | Demonstration models | AWAITING_APPROVAL: B.1–B.5 pass; B.6 (owner approval of Democratic Recovery and the Moving Map Explorer) waits |
| PPIR-C | Empirical basis | BLOCKED: C.4 (register) passes; sources, coding protocol, sampling and analysis base are not met; C.6 (research and ethics approval before own data collection in a conflict setting) is blocked |
| PPIR-D | Validation | NOT_MET: D.3 (synthetic parameter recovery) and D.6 (limitations) pass; validity, absorption test, robustness and comparison with competing models need real data |
| PPIR-E | Publication | NOT_MET: needs scientific review, approved data, material and the owner's approval |

## 2. Parameter recovery (gate PPIR-D.3)

A synthetic stress test of whether the two-actor feedback estimator recovers known parameters. It says nothing about
real actors.

- The protocol `parameter-recovery/protocol.json` was committed in its own commit ("parameter-recovery protocol and runner, committed before the first run") before the first run; the runner records
  the protocol's sha256 in the result, and a test fails if the protocol changes afterwards.
- Seed 20261209, 500 replications per condition, process noise sd 0.03, T = 30, OLS per equation, 95 % intervals
  from the normal approximation.
- Ten conditions. Three decide the gate: baseline (|bias| ≤ 0.02, RMSE ≤ 0.065, coverage in [0.90, 0.99]),
  null feedback (false positives ≤ 0.10) and asymmetric feedback (false negatives ≤ 0.20).
- Result (commit "first parameter-recovery run, gate PASS"): PASS. Baseline bias 0.005, RMSE 0.045, coverage 0.942; null feedback false positives 0.05;
  asymmetric feedback false negatives 0.004.
- The diagnostic conditions fail as expected and are reported as they are: measurement error (coverage 0.002),
  a structural shock (coverage 0.0) and clipping (no estimate in any of 500 replications: NOT_IDENTIFIED). The
  estimator is not valid under those conditions, and real data would have them. No limit was changed after the run.

## 3. Absorption test (planned, `mctg.json`)

MCTG (mandate M, coalition capacity C, translation T) is a measurement plan, not a validated construct, and has no
composite index. Before anything new is claimed it is compared with established accounts: principal–agent theory,
democratic accountability, coalition theory, veto player theory, political representation, electoral mandate theory,
political efficacy, information asymmetry and FSRI's existing Formal–Realized Access Gap. The decision rule is fixed
in `mctg.json`: if established measures of coalition dependency, pledge fulfilment and attribution absorb the
explanatory value, MCTG is reduced to a descriptive cross-reference; only if it adds robust value is a separate
measurement module developed within CapacityShift, and only after an owner decision.

## 4. Roadmap

1. Owner review of the preview (gates PPIR-A.2 and PPIR-B.6).
2. Fix the coding protocol and the sampling strategy; verify primary sources for C2026 claims (gate PPIR-C).
3. For the Israel case: research and ethics review first (PPIR-C.6); only public primary sources until then.
4. Validation on real data (PPIR-D.1, D.4, D.5) and the absorption test (D.2).
5. Publication decisions (PPIR-E), each by the owner.

Not now: empirical values in any simulator, a composite democracy or power index, forecasts about real actors,
status changes, new FSRI identifiers.
