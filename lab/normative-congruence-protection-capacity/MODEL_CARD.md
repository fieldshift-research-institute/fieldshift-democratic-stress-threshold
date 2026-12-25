# Model card

| | |
|---|---|
| Purpose | Teaching, and testing planned methods on data with a known answer |
| Not for | Assessing people, parties, authorities or countries; warnings; legal decisions; political advice |
| Data | Generated from fixed seeds. No real observations, no personal data |
| Strongest claim | ENGINE VERIFIED ON SYNTHETIC DATA |
| Status | Case candidate. Not empirically validated. Not registered |

## What the bench found (1000 replications per scenario, seed 20261225)

| Question | Result |
|---|---|
| False positives without an effect (H1) | 5.1 % clustered; 28 % if respondents are treated as independent |
| Power for a small effect, 6 contexts | 18 %; with four times as many respondents 19 %; with 48 contexts 87 % |
| Common cause, no effect | Reports an effect in 99.7 % of runs, and prediction improves. Better prediction does not expose it |
| Measurement error in A | Effect of 0.40 underestimated by 0.20; the interval covers the truth in 5 % of runs |
| Case mix left out (H3) | 83 % false positives; 5.2 % when it is adjusted for |
| Unknown outcomes that depend on the outcome | The share among known cases is 8.9 percentage points too high; the bounds always held |

## Known weaknesses

- The generated worlds were built by the same people who test the methods. Good results show working code, not a true theory.
- With six contexts the interval is slightly too narrow (6.7 % false positives). A real study needs a small-sample method.
- The latent scale of the bench has no floor or ceiling. A real 0 to 10 item has both.
- Counting independent sources is a minimum rule. It does not judge their quality.
- All literature was checked at search-result or catalogue level, not in full text.
