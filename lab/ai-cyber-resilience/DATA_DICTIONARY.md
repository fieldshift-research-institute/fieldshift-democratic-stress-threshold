# Data dictionary (synthetic)

| Field | Meaning | Unit |
|---|---|---|
| `week` | Week number, from 1 | week |
| `L`, `H`, `M`, `D` | Load, raw capacity, correct work possible, work done | synthetic work units per week |
| `q`, `q_lo`, `q_hi` | Share done correctly, 95 % Wilson interval | share |
| `Q_start`, `Q`, `Q_lo`, `Q_hi` | Queue at start and end of the week, range from `q_lo`/`q_hi` | synthetic work units |
| `margin` | M − L | synthetic work units per week |
| `clear_time` | Q / M, assuming no new work; null when M = 0 | weeks |
| `reports_index` | Reports filed; 100 = normal reporting of the average load | index |
| `gain` | Brier(M0) − Brier(M1); positive favours M1 | – |
| `event_id`, `t`, `value`, `unit`, `quality`, `elapsed_ms` | Event read by the rule engine | value: probability |
| `source_text`, `requested_action` | Untrusted text; shown, never used | – |
| `decision`, `level`, `reasons`, `actions`, `executed`, `prev`, `check` | Log line; `executed` is always false | – |

Distinct quantities that must never be merged: reports, distinct incidents, defensive workload, verified AI attribution
(confirmed, probable, unknown, not supported).
