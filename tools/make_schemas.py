"""Write the registry JSON Schemas (website/schemas/*.schema.json) from one shared definition.

    python -I tools/make_schemas.py          # rewrite
    python -I tools/make_schemas.py --check  # exit 1 if a committed schema differs

The schemas are versioned files; this script only keeps the nine of them consistent.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fsri_engine.util import SCHEMAS, dump_json  # noqa: E402
from fsri_engine.policy import STATES, CATEGORIES  # noqa: E402

BI = {"type": "object", "required": ["en", "sv"], "additionalProperties": False,
      "properties": {"en": {"type": "string", "minLength": 1}, "sv": {"type": "string", "minLength": 1}}}
DEFS = {
    "bilingual": BI,
    "date": {"type": "string", "format": "date"},
    "relurl": {"type": "string", "minLength": 1, "pattern": r"^(https://|[A-Za-z0-9_./#?=-]+$)"},
    "link": {"type": "object", "required": ["label_key", "url"], "additionalProperties": False,
             "properties": {"label_key": {"type": "string", "pattern": r"^[a-z0-9_]+$"},
                            "url": {"$ref": "#/$defs/relurl"}, "url_sv": {"$ref": "#/$defs/relurl"}}},
}
COMMON = {
    "id": {"type": "string", "pattern": r"^(FSRI-[A-Z]+-[A-Z0-9-]+|FS-[0-9]{3}|FS-ADS-[0-9]{3})$"},
    "type": {"type": "string"},
    "order": {"type": "integer", "minimum": 0},
    "name": {"$ref": "#/$defs/bilingual"},
    "summary": {"$ref": "#/$defs/bilingual"},
    "caveat": {"$ref": "#/$defs/bilingual"},
    "note": {"$ref": "#/$defs/bilingual"},
    "status_label": {"$ref": "#/$defs/bilingual"},
    "maturity_label": {"$ref": "#/$defs/bilingual"},
    "verbatim": {"type": "array", "items": {"type": "string", "pattern": r"^[a-z_]+\.(en|sv)$"}, "uniqueItems": True},
    "source_refs": {"type": "array", "items": {"type": "string"}, "uniqueItems": True},
    "publication_status": {"type": "string", "enum": list(STATES)},
    "change_category": {"type": "string", "enum": sorted(CATEGORIES)},
    "programme": {"type": "string", "pattern": r"^FSRI-PRG-[0-9]{3}$"},
    "project": {"type": "string", "pattern": r"^FSRI-PRJ-[A-Z0-9-]+$"},
    "links": {"type": "array", "items": {"$ref": "#/$defs/link"}},
    "canonical_url": {"$ref": "#/$defs/relurl"},
    "historical_urls": {"type": "array", "items": {"type": "string", "format": "uri-https"}, "uniqueItems": True},
    "last_verified": {"$ref": "#/$defs/date"},
    "sync": {"type": "object"},
    "url": {"$ref": "#/$defs/relurl"},
    "url_sv": {"$ref": "#/$defs/relurl"},
}
MATURITY = ["ACTIVE", "IN_PREPARATION", "ESTABLISHED", "RESULT", "RESULT_MIXED", "WORKING_HYPOTHESIS", "HYPOTHESIS",
            "PARTLY_WITHDRAWN", "NEGATIVE", "OPEN_QUESTION", "UNLABELLED"]
STAGES = ["DRAFT", "PILOT", "FROZEN", "PREREGISTERED", "EXECUTED", "RESULTS_REPORTED", "REPLICATED", "PEER_REVIEWED",
          "UNSTAGED"]
# Lab register (FSRI-INFRA-001 section 26; levels approved in FSRI-B21).
LAB_LEVELS = ["UNASSESSED", "CONCEPT", "EXPERIMENTAL", "PROTOTYPE", "RESEARCH_VALIDATED", "REPRODUCIBLE", "PEER_REVIEWED"]
LAB_EVIDENCE = ["DOCUMENTED", "PARTIAL", "PENDING", "NOT_DOCUMENTED", "NOT_APPLICABLE"]
LAB_GRADES = ["NONE", "DOCUMENT_ONLY", "STATIC_PAGE", "INTERACTIVE_PAGE", "SOFTWARE", "TESTED_SOFTWARE"]
# "Potential practical value" (FSRI-B35): 3-5 conditional points per language, same count in both.
LAB_PV_LIST = {"type": "array", "minItems": 3,  # at most 5: registry.check (the validator has no maxItems)
               "items": {"type": "string", "minLength": 20}}
LAB_PV = {"type": "object", "required": ["en", "sv"], "additionalProperties": False,
          "properties": {"en": LAB_PV_LIST, "sv": LAB_PV_LIST}}
# Planned modules have no project, tool or level: a level needs an owner decision (FSRI-B21).
LAB_PLANNED = {"type": "array", "items": {
    "type": "object", "required": ["module_id", "name", "practical_value", "kind", "summary", "basis"], "additionalProperties": False,
    "properties": {"module_id": {"type": "string", "pattern": r"^FSRI-LAB-[A-Z0-9-]+$"}, "name": {"$ref": "#/$defs/bilingual"},
                   "practical_value": LAB_PV,
                   "kind": {"enum": ["research_module", "infrastructure"]},
                   "summary": {"$ref": "#/$defs/bilingual"}, "basis": {"$ref": "#/$defs/bilingual"},
                   # FSRI-B33: a planned module may name a demonstration tool (no level, no project)
                   "tools": {"type": "array", "items": {"type": "string", "pattern": r"^FSRI-TOOL-[A-Z0-9-]+$"}, "uniqueItems": True}}}}
# Deepening pages of planned modules (owner request 2026-12-30): the same five sections on every page.
LAB_PAGE_SECTIONS = ["about", "questions", "shift", "testing", "status"]
LAB_TEXTS = {"type": "object", "required": ["en", "sv"], "additionalProperties": False,
             "properties": {k: {"type": "array", "items": {"type": "string", "minLength": 1}} for k in ("en", "sv")}}
LAB_SECTION = {"type": "object", "required": ["text"], "additionalProperties": False,
               "properties": {"text": LAB_TEXTS, "items": LAB_TEXTS, "ordered": {"type": "boolean"}}}
LAB_MODULE_ID = {"type": "string", "pattern": r"^FSRI-LAB-[A-Z0-9-]+$"}
TYPES = {
    "programmes": ("programme", ["slug", "summary", "status_label", "maturity_code"],
                   {"slug": {"type": "string", "pattern": r"^[a-z0-9-]+$"}, "maturity_code": {"enum": MATURITY}}),
    "projects": ("project", ["programme", "kind", "summary", "maturity_code"],
                 {"kind": {"enum": ["mathematical-model", "early-warning-index", "forecasting-system", "prospective-study",
                                    "research-prototype", "framework", "hypothesis", "model", "theory",
                                    "domain-transfer-test", "index"]},
                  "maturity_code": {"enum": MATURITY}}),
    "studies": ("study", ["programme", "project", "study_stage", "summary"], {"study_stage": {"enum": STAGES}}),
    # FSRI-B39 (owner request 2026-12-10): a generated page bound to the SHA-256 of its inputs (tools/fsri_engine/ppir.py)
    "tools": ("tool", ["url"], {"page_content_sha256": {"type": "string", "pattern": r"^[0-9a-f]{64}$"}}),
    "works": ("publication", ["kind", "summary"],
              {"kind": {"enum": ["manuscript", "book", "report", "dataset", "working-paper"]},
               "subtitle": {"$ref": "#/$defs/bilingual"}, "citation": {"$ref": "#/$defs/bilingual"},
               "version_label": {"$ref": "#/$defs/bilingual"}}),
    "publications": ("publication", ["series_id", "concept_doi", "versions", "creators", "license"],
                     {"series_id": {"type": "string"}, "concept_doi": {"type": "string", "pattern": r"^10\.5281/zenodo\.[0-9]+$"},
                      "concept_recid": {"type": "string", "pattern": r"^[0-9]+$"},
                      "creators": {"type": "array", "items": {"type": "string"}, "minItems": 1},
                      "license": {"type": "string"}, "kind": {"type": "string"},
                      "versions": {"type": "array", "minItems": 1, "items": {
                          "type": "object", "required": ["recid", "doi", "version", "publication_date", "title", "files"],
                          "properties": {"recid": {"type": "string"}, "doi": {"type": "string", "pattern": r"^10\.5281/zenodo\.[0-9]+$"},
                                         "version": {"type": "string"}, "publication_date": {"$ref": "#/$defs/date"},
                                         "title": {"type": "string"}, "latest": {"type": "boolean"},
                                         "files": {"type": "array", "items": {"type": "object"}}}}}}),
    "forecasts": ("forecast", ["election_id", "forecast_class", "country", "election_date", "lock_date", "locked_utc",
                               "lock_sha256", "protocol_sha256", "commit"],
                  {"election_id": {"type": "string"},
                   "forecast_class": {"enum": ["FORECAST", "OBSERVED_OUTCOME", "BACKTEST", "RETROSPECTIVE", "SIMULATION",
                                               "EXPERIMENTAL"]},
                   "country": {"type": "string"}, "office": {"type": "string"},
                   "election_date": {"$ref": "#/$defs/date"}, "lock_date": {"$ref": "#/$defs/date"},
                   "locked_utc": {"type": "string"}, "lock_sha256": {"type": "string", "pattern": r"^[0-9a-f]{64}$"},
                   "protocol_sha256": {"type": "string", "pattern": r"^[0-9a-f]{64}$"},
                   "commit": {"type": "string", "pattern": r"^[0-9a-f]{40}$"},
                   "voteshift": {"type": "object"}, "baselines": {"type": "object"},
                   "score": {"type": ["object", "null"]}}),
    "datasets": ("dataset", ["url"], {"format": {"type": "string"}, "checksum_from": {"type": "string"},
                                      "sha256": {"type": "string"}}),
    "protocols": ("protocol", ["url"], {"lock_path": {"type": "string"}, "locked_file": {"type": "string"}}),
    "statements": ("statement", ["summary"], {"items": {"type": "object", "required": ["en", "sv"], "additionalProperties": False,
                                                       "properties": {"en": {"type": "array", "items": {"type": "string"}},
                                                                      "sv": {"type": "array", "items": {"type": "string"}}}}}),
    "lab": ("lab_register", ["modules"], {"modules": {"type": "array", "minItems": 1, "items": {
        "type": "object", "required": ["module_id", "name", "practical_value", "projects", "tools", "technical_grade"], "additionalProperties": False,
        "properties": {"module_id": {"type": "string", "pattern": r"^FSRI-LAB-[A-Z0-9-]+$"}, "name": {"$ref": "#/$defs/bilingual"},
                       "practical_value": LAB_PV,
                       "tools": {"type": "array", "items": {"type": "string", "pattern": r"^FSRI-TOOL-[A-Z0-9-]+$"}, "uniqueItems": True},
                       "technical_grade": {"enum": LAB_GRADES},
                       "projects": {"type": "array", "minItems": 1, "items": {
                           "type": "object", "required": ["project", "level", "validation", "reproducibility", "peer_review"],
                           "additionalProperties": False,
                           "properties": {"project": {"type": "string", "pattern": r"^FSRI-PRJ-[A-Z0-9-]+$"},
                                          "level": {"enum": LAB_LEVELS}, "validation": {"enum": LAB_EVIDENCE},
                                          "reproducibility": {"enum": LAB_EVIDENCE}, "peer_review": {"enum": LAB_EVIDENCE}}}}}}}, "planned": LAB_PLANNED}),
    "lab_pages": ("lab_pages", ["headings", "pages"], {
        "headings": {"type": "object", "required": LAB_PAGE_SECTIONS + ["related"], "additionalProperties": False,
                     "properties": {k: {"$ref": "#/$defs/bilingual"} for k in LAB_PAGE_SECTIONS + ["related"]}},
        "pages": {"type": "array", "minItems": 1, "items": {
            "type": "object", "required": ["module_id", "slug", "lead", "related"] + LAB_PAGE_SECTIONS, "additionalProperties": False,
            "properties": {"module_id": LAB_MODULE_ID, "slug": {"type": "string", "pattern": r"^[a-z0-9-]+$"},
                           "lead": {"$ref": "#/$defs/bilingual"},
                           "related": {"type": "array", "minItems": 1, "items": LAB_MODULE_ID, "uniqueItems": True},
                           **{k: LAB_SECTION for k in LAB_PAGE_SECTIONS}}}}}),
    "updates": ("update", ["date", "change_type", "summary", "evidence_url"],
                {"date": {"$ref": "#/$defs/date"}, "change_type": {"type": "string"},
                 "version_ref": {"type": "string"}, "evidence_url": {"$ref": "#/$defs/relurl"}}),
}


def build():
    out = {}
    for fname, (etype, req, extra) in TYPES.items():
        props = dict(COMMON)
        props.update(extra)
        props["type"] = {"const": etype}
        entry = {"type": "object", "additionalProperties": False, "properties": props,
                 "required": ["id", "type", "name", "publication_status", "change_category", "source_refs",
                              "last_verified"] + req}
        out[fname] = {"$schema": "https://json-schema.org/draft/2020-12/schema",
                      "$id": f"https://fieldshift.org/schemas/{fname}.schema.json",
                      "title": f"FSRI registry: {fname}", "$defs": dict(DEFS, entry=entry),
                      "type": "object", "required": ["schema", "entries"],
                      "properties": {"schema": {"type": "string", "pattern": f"^fsri-registry/{fname}/[0-9]+$"},
                                     "note": {"type": "string"}, "generated_by": {"type": "string"},
                                     "source_tree": {"type": ["string", "null"]}, "board": {"type": ["object", "null"]},
                                     "entries": {"type": "array", "items": {"$ref": "#/$defs/entry"}}},
                      "additionalProperties": False}
    return out


def main(check):
    bad = 0
    for name, schema in build().items():
        path = SCHEMAS / f"{name}.schema.json"
        text = dump_json(schema)
        if check:
            if not path.exists() or path.read_text(encoding="utf-8") != text:
                print(f"schema out of date: {path.name}")
                bad += 1
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main("--check" in sys.argv))
