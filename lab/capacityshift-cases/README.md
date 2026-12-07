# CapacityShift case register (FSRI-B31)

This register holds the evidence claims and hypotheses for two cases under `FSRI-LAB-CAPACITYSHIFT`. It is a working register, not a published result. Nothing in it has been verified yet.

| Case | Content |
|---|---|
| `C2026` | Sweden: the existing longitudinal case. The budget process 2026-12 is an event series within it (FSRI-B32). |
| `PROVISIONAL-IL-POWER-2026` | Israel: change of power and conflict feedback. |

- **C2026 is reused, not registered again.** Its earlier history and coding stay where they are, and the frozen sample of 48 pledges is not changed or copied here.
- **Israel's ID is provisional.** It gets a permanent study identifier only after the FSRI register has been checked.
- **Evidence status (FSRI-B32):** UNKNOWN, REPORTED, PRIMARY_VERIFIED, INDEPENDENTLY_CORROBORATED, CONTRADICTED, DISPUTED, NOT_APPLICABLE.
  - A claim starts at UNKNOWN, REPORTED or NOT_APPLICABLE.
  - Every verified or contested status needs a `source_ref`.
  - A primary source verifies that a statement was made, not that its content is true.
- **Hypotheses:** each case has its own H1–H5, because the two working papers number them differently.
- **Append-only:** `register.jsonl` only grows. Every record is chained to the previous one with SHA-256.
- **Enforcement:** `register.py` enforces the status machine, and `website/tests/test_ppir_tools.py` has negative tests for forbidden transitions.
- **Prospective baseline:** C2026's baseline from before the budget decision of 9 December is frozen separately on its own branch (PR #30).
