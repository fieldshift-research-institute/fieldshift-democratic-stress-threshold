"""Moving Map Explorer: eight separate map layers over case-specific measurement occasions (FSRI-B39, preview only).

Experimental presentation model. FSRI's Moving Map module (FSRI-LAB-MOVING-MAP, level CONCEPT) has no published
mathematical definition, so nothing here is a validated Moving Map model. The values are a synthetic demonstration
scenario. Specification: MODEL.md in this folder. Standard library only, deterministic.

Rules (Definition 1-3 in MODEL.md):
  * a cell is a finite number in [0, 1] with an uncertainty half-width, or the token MISSING (no observation was
    made or kept) or UNKNOWN (an observation exists but cannot be coded); a token is never turned into 0;
  * layers are never combined: there is no function that aggregates over layers;
  * a difference between two occasions is defined only when both cells are numbers, otherwise it is UNKNOWN;
  * real-world occasions carry a schedule status; an occasion after the reference date is PLANNED, never observed.

    python -I moving-map/model.py           # rewrite reference_results.json
    python -I moving-map/model.py --check   # exit 1 if the committed file differs
"""
import datetime as dt
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERSION = (HERE / "VERSION").read_text(encoding="utf-8").strip()
DIGITS = 12
LABEL = ("Synthetic demonstration model. Parameters are illustrative and do not represent empirical estimates "
         "of real-world political actors.")
DATA_CATEGORY = "SYNTHETIC_DEMONSTRATION"
TOKENS = ("MISSING", "UNKNOWN")

LAYERS = ("formal_institutional_power", "electoral_mandate", "communicated_political_position",
          "coalition_negotiation_capacity", "realized_policy_influence", "perceived_political_power",
          "institutional_resilience", "evidence_confidence")
OCCASIONS = ("pre_election", "certified_result", "government_formation", "government_vote", "day_30", "day_90",
             "day_180")
ACTORS = ("actor_1", "actor_2", "actor_3", "actor_4")
REFERENCE_DATE = "2026-12-09"  # the date of this model version; occasions after it are PLANNED

# Real-world schedules per case. Only dates verified in the repository are given (C2026 government vote:
# lab/capacityshift-cases/c2026/budget-2026-12/baseline_v0.1, Riksdag open data). Later occasions are counted from
# that anchor and are PLANNED. Every other date is UNKNOWN. No values are attached: empirical data are off.
CASES = {
    "C2026": {"anchor": ("government_vote", "2026-11-30"), "verified": {"government_vote": "2026-11-30"}},
    "PROVISIONAL-IL-POWER-2026": {"anchor": None, "verified": {}},
}
OFFSETS = {"day_30": 30, "day_90": 90, "day_180": 180}


def schedule(case_id, reference_date=REFERENCE_DATE):
    """Occasion list for one case: date (ISO or None) and status (VERIFIED_DATE, PLANNED or DATE_UNKNOWN)."""
    if case_id not in CASES:
        raise ValueError(f"unknown case {case_id!r}")
    c, ref = CASES[case_id], dt.date.fromisoformat(reference_date)
    out = []
    for occ in OCCASIONS:
        date, status = None, "DATE_UNKNOWN"
        if occ in c["verified"]:
            date, status = c["verified"][occ], "VERIFIED_DATE"
        elif c["anchor"] and occ in OFFSETS:
            d = dt.date.fromisoformat(c["anchor"][1]) + dt.timedelta(days=OFFSETS[occ])
            date = d.isoformat()
            status = "PLANNED" if d > ref else "DUE_NOT_CODED"
        out.append({"occasion": occ, "date": date, "status": status, "observed_values": None})
    return out


def is_number(cell):
    return isinstance(cell, dict) and isinstance(cell.get("value"), (int, float)) and not isinstance(cell.get("value"), bool)


def check_cell(cell):
    """Raise ValueError unless the cell is a token or a finite value in [0, 1] with half-width in [0, 0.5]."""
    if cell in TOKENS:
        return cell
    if not is_number(cell):
        raise ValueError(f"cell must be MISSING, UNKNOWN or {{value, half_width}}, got {cell!r}")
    v, h = cell["value"], cell.get("half_width")
    if not math.isfinite(v) or not 0 <= v <= 1:
        raise ValueError(f"value {v!r} outside [0, 1]")
    if not isinstance(h, (int, float)) or isinstance(h, bool) or not math.isfinite(h) or not 0 <= h <= 0.5:
        raise ValueError(f"half_width {h!r} outside [0, 0.5]")
    return cell


def r(x):
    return round(x, DIGITS) + 0.0


def _value(layer_i, actor_i, occ_i):
    """Hand-authored synthetic surface (Definition 3). No empirical meaning."""
    base = 0.25 + 0.12 * actor_i + 0.03 * layer_i
    wave = 0.12 * math.sin(0.9 * occ_i + 0.7 * actor_i + 0.4 * layer_i)
    return min(1.0, max(0.0, base + wave))


def scenario():
    """The synthetic demonstration scenario: layer -> actor -> list of cells over the seven occasions.

    Missing and unknown cells are placed deliberately so the explorer must show them (Definition 1)."""
    out = {}
    for li, layer in enumerate(LAYERS):
        out[layer] = {}
        for ai, actor in enumerate(ACTORS):
            cells = []
            for oi, _ in enumerate(OCCASIONS):
                if (li + ai + oi) % 11 == 5:
                    cells.append("MISSING")
                elif (li * 3 + ai + oi) % 13 == 7:
                    cells.append("UNKNOWN")
                else:
                    cells.append({"value": r(_value(li, ai, oi)), "half_width": r(0.04 + 0.02 * ((li + oi) % 3))})
            out[layer][actor] = cells
    return out


def validate(sc):
    if set(sc) != set(LAYERS):
        raise ValueError("a scenario must have exactly the eight layers")
    for layer, actors in sc.items():
        for actor, cells in actors.items():
            if len(cells) != len(OCCASIONS):
                raise ValueError(f"{layer}/{actor}: one cell per occasion")
            for c in cells:
                check_cell(c)
    return True


def difference(sc, layer, actor, occ_a, occ_b):
    """Change from occasion a to b in one layer for one actor, or UNKNOWN if either cell is not a number."""
    if layer not in LAYERS:
        raise ValueError(f"unknown layer {layer!r}")
    ia, ib = OCCASIONS.index(occ_a), OCCASIONS.index(occ_b)
    a, b = sc[layer][actor][ia], sc[layer][actor][ib]
    if not (is_number(a) and is_number(b)):
        return "UNKNOWN"
    return {"value": r(b["value"] - a["value"]), "half_width": r(a["half_width"] + b["half_width"])}


def coverage(sc, layer):
    counts = {"number": 0, "MISSING": 0, "UNKNOWN": 0}
    for cells in sc[layer].values():
        for c in cells:
            counts["number" if is_number(c) else c] += 1
    return counts


def export(sc, case_id):
    validate(sc)
    return {"schema": "fsri-ppir-moving-map-export/1", "model_version": VERSION, "label": LABEL,
            "data_category": DATA_CATEGORY, "presentation_model": "EXPERIMENTAL", "case_template": case_id,
            "layers": list(LAYERS), "occasions": list(OCCASIONS), "actors": list(ACTORS),
            "schedule": schedule(case_id), "cells": sc}


def reference():
    sc = scenario()
    validate(sc)
    return {"schema": "fsri-lab-reference/1", "module_key": "lab.political_power_institutional_resilience",
            "simulator": "moving_map_explorer", "model_version": VERSION, "label": LABEL,
            "data_category": DATA_CATEGORY, "presentation_model": "EXPERIMENTAL", "rounding_digits": DIGITS,
            "reference_date": REFERENCE_DATE, "layers": list(LAYERS), "occasions": list(OCCASIONS),
            "actors": list(ACTORS), "schedules": {c: schedule(c) for c in CASES}, "scenario": sc,
            "coverage": {layer: coverage(sc, layer) for layer in LAYERS},
            "differences": {layer: {a: difference(sc, layer, a, "pre_election", "day_180") for a in ACTORS}
                            for layer in LAYERS}}


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


if __name__ == "__main__":
    target = HERE / "reference_results.json"
    text = dump(reference())
    if "--check" in sys.argv:
        ok = target.exists() and target.read_text(encoding="utf-8") == text
        print("reference_results.json is current" if ok else "reference_results.json differs from model.py")
        sys.exit(0 if ok else 1)
    target.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {target.name} (model {VERSION})")
