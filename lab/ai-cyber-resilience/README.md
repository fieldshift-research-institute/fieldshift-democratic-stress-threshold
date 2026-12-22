# AI Cyber Resilience & Early Warning Lab (working ID FS-ACR-01)

A synthetic research demo under CapacityShift: does defensive work pile up faster than it can be done correctly, and can that
be seen early? Everything is made up. The lab holds no data about real organisations and cannot act on any system.

| File | Purpose |
|---|---|
| `model.py`, `reference_results.json` | Queue model, Monte Carlo checks, dry-run rule engine (`MODEL.md`) |
| `benchmark.py`, `benchmark_results.json` | Forecast test: history only (M0) against history plus capacity signals (M1) |
| `register.py`, `evidence.json` | Evidence register with a hash per record |
| `text/`, `governance/status.json`, `feature_flags.json` | Page texts, status, flags |
| `DATA_DICTIONARY.md`, `MODEL_CARD.md` | Fields and units; purpose and limits |
| `INTEGRATION_PATH.md` | What a later read-only integration would need. Not built |
| `docs/IMPLEMENTATION_REPORT.md` | What was built, how it was tested, what is missing |

```
python -I lab/ai-cyber-resilience/model.py --check
python -I lab/ai-cyber-resilience/benchmark.py --check
python -I lab/ai-cyber-resilience/register.py --check
python -I -m unittest discover -s website/tests -p test_acr.py
```

Pages: `tools/fsri_engine/acr.py`, `website/assets/lab-acr*`. After any change to a page input, `page_content_sha256` in the
registry entry `FSRI-TOOL-AI-CYBER-RESILIENCE` must be updated to `acr.content_sha256()`. That voids an earlier approval, as intended.

Status: SYNTHETIC. The preregistration draft is private and not registered; `governance/status.json` holds only its SHA-256.
