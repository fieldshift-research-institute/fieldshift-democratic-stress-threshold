"""Load and validate the public registry (layer 2). Every problem is reported; nothing is silently skipped."""
from .schema import validate
from .util import REGISTRY, ROOT, SCHEMAS, read_json

REGISTRY_FILES = ("programmes", "projects", "studies", "tools", "works", "publications", "forecasts", "datasets",
                  "protocols", "updates", "statements", "lab", "lab_pages")
# Kept under lab/ because test_ppir_hub.py freezes website/registry against new files. Same schema, checks and
# owner approval as the other registers.
LAB_PAGES_FILE = ROOT / "lab" / "module-pages" / "lab_pages.json"
TEXT_FIELDS = ("name", "summary", "caveat", "note", "status_label", "maturity_label", "subtitle", "citation",
               "version_label", "items")


class Registry:
    def __init__(self, files):
        self.files = files
        self.entries = {}
        self.by_type = {}
        for fname, data in files.items():
            for e in data.get("entries", []):
                self.by_type.setdefault(fname, []).append(e)

    def all(self):
        for fname in REGISTRY_FILES:
            yield from self.by_type.get(fname, [])

    def get(self, eid):
        return self.entries.get(eid)


def load(root=REGISTRY):
    files = {}
    for fname in REGISTRY_FILES:
        path = LAB_PAGES_FILE if fname == "lab_pages" else root / f"{fname}.json"
        files[fname] = read_json(path) if path.exists() else {"schema": f"fsri-registry/{fname}/1", "entries": []}
    return Registry(files)


def check(reg, schemas_root=SCHEMAS):
    """Schema validation, unique IDs, references and language completeness. Returns a list of errors."""
    errors = []
    for fname, data in reg.files.items():
        schema = read_json(schemas_root / f"{fname}.schema.json")
        errors += [f"{fname}: {e}" for e in validate(data, schema)]
    seen = {}
    for fname in REGISTRY_FILES:
        for e in reg.by_type.get(fname, []):
            eid = e.get("id")
            if eid in seen:
                errors.append(f"duplicate id {eid} in {fname} and {seen[eid]}")
            seen[eid] = fname
            reg.entries[eid] = e
            for field in TEXT_FIELDS:
                val = e.get(field)
                if isinstance(val, dict):
                    for lang in ("en", "sv"):
                        if not str(val.get(lang, "")).strip():
                            errors.append(f"{eid}: missing language field {field}.{lang}")
    programmes = {e["id"] for e in reg.by_type.get("programmes", [])}
    projects = {e["id"] for e in reg.by_type.get("projects", [])}
    for e in reg.all():
        if "programme" in e and e["programme"] not in programmes:
            errors.append(f"{e['id']}: unknown programme {e['programme']}")
        if "project" in e and e["project"] not in projects:
            errors.append(f"{e['id']}: unknown project {e['project']}")
    # Lab register (FSRI-B21, FSRI-B24): every project and tool exists, and each project is in exactly one module.
    tools = {e["id"] for e in reg.by_type.get("tools", [])}
    for e in reg.by_type.get("lab", []):
        seen_projects = {}
        for m in e.get("modules", []):
            for p in m.get("projects", []):
                if p.get("project") not in projects:
                    errors.append(f"{e['id']}: {m.get('module_id')} names unknown project {p.get('project')}")
                if p.get("project") in seen_projects:
                    errors.append(f"{e['id']}: project {p.get('project')} is in {seen_projects[p['project']]} and {m.get('module_id')}")
                seen_projects[p.get("project")] = m.get("module_id")
                if p.get("level") == "PEER_REVIEWED" and p.get("peer_review") != "DOCUMENTED":
                    errors.append(f"{e['id']}: {p.get('project')} is PEER_REVIEWED without documented peer review")
                if p.get("level") in ("REPRODUCIBLE", "PEER_REVIEWED") and p.get("reproducibility") != "DOCUMENTED":
                    errors.append(f"{e['id']}: {p.get('project')} is {p.get('level')} without documented reproducibility")
            for t in m.get("tools", []):
                if t not in tools:
                    errors.append(f"{e['id']}: {m.get('module_id')} names unknown tool {t}")
        for m in e.get("planned", []):  # FSRI-B33: a planned module may name a demonstration tool
            for t in m.get("tools", []):
                if t not in tools:
                    errors.append(f"{e['id']}: {m.get('module_id')} names unknown tool {t}")
        for m in e.get("modules", []) + e.get("planned", []):  # FSRI-B35: "Potential practical value" on every module
            pv = m.get("practical_value")
            if not isinstance(pv, dict) or not all(isinstance(pv.get(k), list) for k in ("en", "sv")):
                errors.append(f"{e['id']}: {m.get('module_id')} has no practical_value in both languages")
            elif not 3 <= len(pv["en"]) <= 5 or len(pv["en"]) != len(pv["sv"]):
                errors.append(f"{e['id']}: {m.get('module_id')} practical_value needs 3-5 points, the same number in en and sv")
        ids = [m.get("module_id") for m in e.get("modules", []) + e.get("planned", [])]
        for mid in sorted({i for i in ids if ids.count(i) > 1}):
            errors.append(f"{e['id']}: module id {mid} is used more than once")
    # Deepening pages: only for planned modules, with links to known modules and the same content in both languages.
    lab = reg.by_type.get("lab", [])
    planned_ids = {m.get("module_id") for e in lab for m in e.get("planned", [])}
    module_ids = planned_ids | {m.get("module_id") for e in lab for m in e.get("modules", [])}
    for e in reg.by_type.get("lab_pages", []):
        for p in e.get("pages", []):
            mid = p.get("module_id")
            if mid not in planned_ids:
                errors.append(f"{e['id']}: page for {mid}, which is not a planned module")
            for r in p.get("related", []):
                if r not in module_ids:
                    errors.append(f"{e['id']}: {p.get('slug')} is related to unknown module {r}")
            for key, sec in p.items():
                for field in ("text", "items") if isinstance(sec, dict) and "text" in sec else ():
                    if len(sec.get(field, {}).get("en", [])) != len(sec.get(field, {}).get("sv", [])):
                        errors.append(f"{e['id']}: {p.get('slug')} {key}.{field} differs in length between en and sv")
        for key in ("module_id", "slug"):
            vals = [p.get(key) for p in e.get("pages", [])]
            for v in sorted({v for v in vals if vals.count(v) > 1}):
                errors.append(f"{e['id']}: {key} {v} is used more than once")
    xw = read_json(REGISTRY / "crosswalk.json") if (REGISTRY / "crosswalk.json").exists() else {"entries": []}
    fsri_ids = [c["fsri_id"] for c in xw["entries"]]
    legacy = [c["legacy_id"] for c in xw["entries"]]
    if len(set(fsri_ids)) != len(fsri_ids):
        errors.append("crosswalk: an FSRI identifier is assigned twice")
    if len(set(legacy)) != len(legacy):
        errors.append("crosswalk: a legacy identifier appears twice")
    return errors


def verbatim_coverage(entry):
    """Text fields that are not covered by the entry's verbatim list (these need an owner approval)."""
    listed = set(entry.get("verbatim") or [])
    missing = []
    for field in TEXT_FIELDS:
        val = entry.get(field)
        if isinstance(val, dict):
            for lang in ("en", "sv"):
                if val.get(lang) and f"{field}.{lang}" not in listed:
                    # A Swedish field identical to the verified English one (a proper name) is covered by it.
                    if lang == "sv" and val.get("sv") == val.get("en") and f"{field}.en" in listed:
                        continue
                    missing.append(f"{field}.{lang}")
    return missing
