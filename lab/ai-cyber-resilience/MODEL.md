# Model

## 1. Queue
Per week, in comparable synthetic work units: load L ≥ 0, raw capacity H ≥ 0, share done correctly q in [0, 1], queue Q ≥ 0.

    M  = H q                 correct work possible
    D  = min(Q + L, M)       work done
    Q' = Q + L − D = max(0, Q + L − H q)

Q + L = D + Q' always holds. Q' does not fall when L or Q rises, and does not rise when H or q rises. With H = 0, q cannot be
estimated and may be missing; M = 0 and no time to clear the queue exists. Missing, negative, non-finite or wrongly united input
gives ABSTAIN, never zero. This is bookkeeping under assumptions, not an empirically established critical threshold.

Assumptions: cases need equal work (otherwise use weights or separate queues); wrong work stays in the queue; a reopened case is
new load in the week it is reopened; load and capacity are spread evenly within a week.

| Preset | L | H | q | M | Queue after one week |
|---|---|---|---|---|---|
| baseline | 100 | 120 | 0.90 | 108 | 0 |
| influx | 160 | 120 | 0.90 | 108 | 52 |
| ai_uplift | 160 | 200 | 0.90 | 180 | 0 |
| quality_loss | 160 | 200 | 0.65 | 130 | 30 |
| outage | 160 | 80 | 0.85 | 68 | 92 |

Uneven load multiplies L by a gamma variable with mean 1 and coefficient of variation cv (shape rounded to an integer). The
range for the queue uses the 95 % Wilson interval of q given the number of checked cases; no other uncertainty is included.
The reports index is separate and never enters the queue.

## 2. Forecast test
Outcome: queue above half a week of nominal capacity, 1 or 4 weeks ahead. 48 organisations, 120 weeks. Load has a slow trend,
short-term persistence and overdispersion; quality reverts to a mean; two shared suppliers fail at random for 2–5 weeks and
affect all their customers at once; an organisation far behind brings in 35 % extra capacity.

M0: load, staffing, sector, queue, breach now, breach share over 4 weeks. M1: M0 + estimated margin, verified quality (40 checked
cases), share of capacity on the shared supplier. Ridge logistic regression. Weeks 11–60 train, 61–80 choose the threshold (at most
10 % false positives), 81–120 test. No outcome crosses a boundary. Every fourth organisation is excluded from training and
validation. Rows with missing data (5 %) give an abstention.

Design history: the first draft had load at 0.72–0.84 of nominal capacity and backlogs in about half of all weeks. It was lowered once,
to 0.62–0.74, to make backlogs rarer. Both versions gave little or no gain from M1. Nothing was changed after the second run.

## 3. Rule engine
Deterministic. Reads only event ID, time, value, unit, quality mark and elapsed time. Default deny with five allowed dry-run actions.
Review needs three consecutive periods at 0.6 or more; hysteresis, cooldown, rate limit, timeout, idempotent event IDs, kill switch
and last-in-first-out rollback. Any fault gives ABSTAIN. The log is linked with FNV-1a, which shows accidental or careless edits; it is
not cryptographic protection. Every line has `executed: false`; no code path executes anything.
