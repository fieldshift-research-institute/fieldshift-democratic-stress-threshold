# CapacityShift case register (FSRI-B31)

This register holds the evidence claims and hypotheses for two cases under `FSRI-LAB-CAPACITYSHIFT`. It is a working register, not a published result. Nothing in it has been verified yet.

| Case (provisional ID) | Content |
|---|---|
| `PROVISIONAL-SE-BUDGET-2026` | Sweden, budget process 2026: mandate, capacity and transparency |
| `PROVISIONAL-IL-POWER-2026` | Israel: change of power and conflict feedback |

- Each case ID is provisional. A permanent study identifier is assigned only after the FSRI register has been checked (both working papers v0.1).
- The Swedish case is a new event in the existing longitudinal case C2026. The frozen pledge sample of C2026 is not changed or copied here.
- Every claim starts at E0 (reported in the provided article only) or NA. Moving a claim to E1, E2 or X requires a new record with a `source_ref`.
- Each case has its own hypotheses, H1–H5, because the two working papers number them differently.
- `register.jsonl` is append-only. Every record is chained to the previous one by SHA-256, so changing or deleting a line breaks the chain.
- `register.py` enforces the status machine. `website/tests/test_ppir_tools.py` contains negative tests for forbidden transitions.
- `python -I lab/capacityshift-cases/register.py --check` validates the register.
