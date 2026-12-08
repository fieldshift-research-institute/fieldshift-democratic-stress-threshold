"""Quality gate for a built site (layer 8). Fail-closed: a check that cannot run is BLOCKED, never PASS.

Checks: registry, artifact digest, generated HTML (structure, accessibility basics, CSP, internal links), language
parity, public content (blocked hosts, affiliations, secrets, private paths, separation pattern), verbatim
sources, URL compatibility, research integrity (VS-WORLD locks and protected files unchanged).
The separation pattern is read from the environment variable FSRI_SEPARATION_PATTERN, the same convention as
tools/quality_gate.py, so this public repository never lists the forbidden identifiers.
"""
import json
import os
import re
import subprocess
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

from . import quotes
from . import registry as regmod
from . import voteshift
from .build import HOME_ANCHORS, verify_artifact
from .util import ROOT, WEBSITE, read_json, sha256_file

STATUSES = ("PASS", "FAIL", "BLOCKED", "WARN")
AFFILIATIONS = re.compile(r"k[a]rlst[a]d|v[äa]rmd[öo]", re.I)  # FSRI-B05; written as classes so no name appears literally
SECRETS = re.compile(r"(AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}|"
                     r"-----BEGIN [A-Z ]*PRIVATE KEY-----|sk_(live|test)_[A-Za-z0-9]{10,}|xox[baprs]-[A-Za-z0-9-]{10,}|"
                     r"eyJhbGciOi[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,})")
PRIVATE_PATHS = re.compile(r"(C:\\Users\\|C:/Users/|OneDrive[\\/]|00_Styrning|side-session-notes|\.claude[\\/])", re.I)
TEXT_EXT = {".html", ".css", ".js", ".json", ".md", ".txt", ".csv", ".svg", ".xml", ".cff", ".py"}
PROTECTED = ("voteshift-world/locks", "voteshift-world/config", "voteshift-world/results", "voteshift-world/scores")
LEGACY_ANCHORS = sorted({a for aliases in HOME_ANCHORS.values() for a in aliases} | set(HOME_ANCHORS))


def result(status, detail, items=None):
    assert status in STATUSES
    return {"status": status, "detail": detail, "items": items or []}


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lang = None
        self.h1 = 0
        self.ids, self.dup = set(), set()
        self.refs = []
        self.inline_style = self.inline_script = self.img_no_alt = 0
        self.main = self.skip = False
        self.stack = []
        self.text = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.lang = a.get("lang")
        if tag == "h1":
            self.h1 += 1
        if tag == "main" and a.get("id") == "main":
            self.main = True
        if tag == "a" and "skip-link" in (a.get("class") or ""):
            self.skip = True
        if a.get("id"):
            (self.dup if a["id"] in self.ids else self.ids).add(a["id"])
        for k in ("href", "src"):
            if a.get(k):
                self.refs.append(a[k])
        if "style" in a or tag == "style":
            self.inline_style += 1
        if tag == "script" and not a.get("src"):
            self.inline_script += 1
        if any(k.startswith("on") for k in a):
            self.inline_script += 1
        if tag == "img" and "alt" not in a:
            self.img_no_alt += 1

    def handle_data(self, data):
        self.text.append(data)


def parse(path):
    p = Page()
    p.feed(path.read_text(encoding="utf-8"))
    return p


def check_registry():
    reg = regmod.load()
    errors = regmod.check(reg)
    return result("FAIL" if errors else "PASS", f"{len(errors)} registry errors", errors), reg


def check_html(site, pages):
    problems, ids_by_page = [], {}
    files = {p.relative_to(site).as_posix() for p in site.rglob("*") if p.is_file()}
    for rel in pages:
        path = site / rel
        pg = parse(path)
        ids_by_page[rel] = pg.ids
        if pg.lang not in ("en", "sv"):
            problems.append(f"{rel}: html lang {pg.lang!r}")
        if pg.h1 != 1:
            problems.append(f"{rel}: {pg.h1} h1")
        if not (pg.main and pg.skip):
            problems.append(f"{rel}: missing skip link or main landmark")
        if pg.dup:
            problems.append(f"{rel}: duplicate ids {sorted(pg.dup)[:5]}")
        if pg.inline_style or pg.inline_script:
            problems.append(f"{rel}: inline style/script would break the CSP")
        if pg.img_no_alt:
            problems.append(f"{rel}: {pg.img_no_alt} images without alt")
        base = rel.rsplit("/", 1)[0] + "/" if "/" in rel else ""
        for ref in pg.refs:
            u = urlsplit(ref)
            if u.scheme in ("https", "mailto") or ref.startswith("#"):
                continue
            if u.scheme or ref.startswith("//"):
                problems.append(f"{rel}: non-https or protocol-relative reference {ref}")
                continue
            target = os.path.normpath(base + unquote(u.path)).replace("\\", "/")
            if target.startswith(".."):
                problems.append(f"{rel}: reference leaves the site {ref}")
            elif target not in files:
                problems.append(f"{rel}: broken link {ref}")
    return result("FAIL" if problems else "PASS", f"{len(pages)} generated pages checked", problems), ids_by_page


def check_parity(pages, ids_by_page):
    problems = []
    en = [p for p in pages if not p.endswith("_sv.html") and p != "404.html"]
    for p in en:
        sv = p[:-5] + "_sv.html"
        if sv not in ids_by_page:
            problems.append(f"{p}: no Swedish page")
            continue
        diff = ids_by_page[p] ^ ids_by_page[sv]
        if diff:
            problems.append(f"{p} vs {sv}: different anchors {sorted(diff)[:6]}")
    for p in pages:
        if p.endswith("_sv.html") and p.replace("_sv.html", ".html") not in ids_by_page:
            problems.append(f"{p}: no English page")
    return result("FAIL" if problems else "PASS", f"{len(en)} language pairs", problems)


def scan_text(site, rel_paths, pattern):
    hits = []
    for rel in rel_paths:
        path = site / rel
        if path.suffix.lower() not in TEXT_EXT:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for m in pattern.finditer(text):
            hits.append(f"{rel}: {m.group(0)[:40]}")
    return hits


def check_content(site, generated, legacy, cfg):
    out = {}
    blocked = re.compile("|".join(re.escape(h) for h in cfg["blocked_hosts"]), re.I)
    gen_hits = scan_text(site, generated, blocked)
    legacy_hits = scan_text(site, legacy, blocked)
    if gen_hits:
        out["blocked_hosts"] = result("FAIL", "generated pages link a blocked host", gen_hits)
    elif legacy_hits:
        out["blocked_hosts"] = result("WARN", "generated pages are clean; unchanged legacy files still link a blocked "
                                      "host (K-1) and need an owner decision", legacy_hits)
    else:
        out["blocked_hosts"] = result("PASS", "no blocked host anywhere")
    allfiles = generated + legacy
    aff = scan_text(site, allfiles, AFFILIATIONS)
    out["affiliations"] = result("FAIL" if aff else "PASS", "FSRI-B05: no university names", aff)
    sec = scan_text(site, allfiles, SECRETS)
    out["secrets"] = result("FAIL" if sec else "PASS", "secret patterns", sec)
    priv = scan_text(site, generated, PRIVATE_PATHS)
    priv_legacy = scan_text(site, legacy, PRIVATE_PATHS)
    if priv:
        out["private_paths"] = result("FAIL", "generated output names a private path", priv)
    elif priv_legacy:
        out["private_paths"] = result("WARN", "legacy files mention local paths; unchanged from the live site", priv_legacy)
    else:
        out["private_paths"] = result("PASS", "no private paths")
    pattern = os.environ.get("FSRI_SEPARATION_PATTERN", "")
    if not pattern:
        out["separation"] = result("BLOCKED", "FSRI_SEPARATION_PATTERN is not set; the check could not run")
    else:
        try:
            rx = re.compile(pattern, re.I)
        except re.error as exc:
            out["separation"] = result("BLOCKED", f"separation pattern invalid: {exc}")
        else:
            hits = scan_text(site, allfiles, rx)
            exc_path = WEBSITE / "separation_exceptions.json"
            exceptions = read_json(exc_path)["files"] if exc_path.exists() else {}
            counts = {}
            for h in hits:
                counts[h.split(":")[0]] = counts.get(h.split(":")[0], 0) + 1
            hard, reviewed = [], []
            for rel, n in sorted(counts.items()):
                ex = exceptions.get(rel)
                if ex and ex["matches"] == n and ex["sha256"] == sha256_file(site / rel):
                    reviewed.append(f"{rel}: {n} reviewed false positives ({ex['status']})")
                else:
                    hard.append(f"{rel}: {n} matches")
            status = "FAIL" if hard else ("WARN" if reviewed else "PASS")
            out["separation"] = result(status, f"{len(allfiles)} files scanned (FSRI-B09)", hard + reviewed)
    return out


TWO_WORD_NAME = re.compile(r"Field[\s\-]+[Ss]hift")
INSTITUTE_NAME, TAGLINE = "FieldShift Research Institute", "Expanding Humanity's Atlas"


# Owner request 2026-12-08: no trademark sign anywhere on fieldshift.org, in any spelling a browser renders as one.
TRADEMARK = re.compile(r"\u2122|\\u2122|&trade;|&#0*8482;|&#x0*2122;", re.I)  # the sign, its JSON/JS escape and its HTML entities


def check_no_trademark(site, files, allow):
    """No trademark sign in any text file of the built site.

    Locked files are exempt and only counted: the protected VS-WORLD paths (hashed byte for byte) and the
    frozen archived start pages. They are never changed to satisfy this check.
    """
    locked = set(allow["archived_copies"].values())
    exempt = [f for f in files if f in locked or any(f == p or f.startswith(p + "/") for p in PROTECTED)]
    live = [f for f in files if f not in set(exempt)]
    hits = scan_text(site, live, TRADEMARK)
    frozen = scan_text(site, exempt, TRADEMARK)
    return result("FAIL" if hits else "PASS",
                  f"no trademark sign on the site (owner request 2026-12-08); {len(frozen)} in locked files, left as they are",
                  hits)


LAB_PAGE = re.compile(r"^laboratory/[a-z0-9-]+(?:_sv)?\.html$")
SECTION_ID = re.compile(r'<section class="section" id="([^"]+)"')
LAB_CARD = re.compile(r'<article class="card[^"]*" id="fsri-lab-[^"]+">.*?</article>', re.S)
CARD_ID = re.compile(r'<article[^>]* id="([^"]+)"')
CARD_HEAD = re.compile(r'^<article[^>]*><h3>.*?</h3><p class="meta">.*?</p><div class="practical-value"><h4>', re.S)


def check_practical_value(site, files):
    """FSRI-B35: "Potential practical value" sits at the same place in every lab module.

    Lab start page: every module card has the block directly after its heading and meta line.
    Lab tool pages: the section id="practical-value" is the second section of the page.
    """
    bad = []
    for f in sorted(x for x in files if LAB_PAGE.match(x)):
        text = (site / f).read_text(encoding="utf-8")
        if f.split("/")[1].startswith("index"):
            cards = LAB_CARD.findall(text)
            if not cards:
                bad.append(f"{f}: no module cards")
            for c in cards:
                if not CARD_HEAD.match(c):
                    bad.append(f"{f}: {CARD_ID.match(c).group(1)} lacks the block or has it in the wrong place")
        else:
            ids = SECTION_ID.findall(text)
            if ids[1:2] != ["practical-value"]:
                bad.append(f"{f}: second section is {ids[1:2] or 'missing'}, not practical-value")
    return result("FAIL" if bad else "PASS", "every lab module shows its potential practical value at the same place", bad)


def check_name_form(site, generated, legacy, allow):
    """FSRI-B16: FieldShift is one word everywhere, and both start pages carry the institute name and tagline.

    The archived start pages from 2026-12-02 are frozen and are only counted, never changed.
    """
    archived = set(allow["archived_copies"].values())
    live = [p for p in generated + legacy if p not in archived]
    hits = scan_text(site, live, TWO_WORD_NAME)
    frozen = scan_text(site, sorted(archived), TWO_WORD_NAME)
    missing = []
    for name in ("index.html", "index_sv.html"):
        text = (site / name).read_text(encoding="utf-8") if (site / name).exists() else ""
        plain = re.sub(r"<[^>]+>", "", text).replace("™", "").replace("&#x27;", "'").replace("&#39;", "'")
        for needle in (INSTITUTE_NAME, TAGLINE):
            if needle not in plain:
                missing.append(f"{name}: '{needle}' missing")
    status = "FAIL" if hits or missing else "PASS"
    return result(status, f"FieldShift written as one word (FSRI-B16); {len(frozen)} two-word forms in frozen archives",
                  missing + hits)


def check_verbatim(reg, approvals=None, policy_doc=None):
    from . import policy as pol
    approvals = pol.load_approvals() if approvals is None else approvals
    policy_doc = pol.load_policy() if policy_doc is None else policy_doc
    items, failed, covered, checked = [], [], [], 0
    for e in reg.all():
        if not e.get("verbatim"):
            continue
        checked += 1
        ok, why = quotes.verify_entry(e)
        if ok:
            continue
        if e.get("publication_status") not in ("PUBLISHED", "APPROVED_FOR_PUBLICATION"):
            items.append(f"{e['id']}: {why}")
        elif pol.owner_decision_covers(e, approvals, policy_doc):
            # Text approved as a whole by the owner (hash-bound); the partial verbatim claim
            # is not the publication basis. Quoted fields that fail word-for-word still FAIL.
            wrong = quotes.mismatched_fields(e)
            if wrong:
                failed.append(f"{e['id']}: quoted fields differ from the source: {wrong}")
            else:
                covered.append(f"{e['id']}: {why}")
        else:
            failed.append(f"{e['id']}: {why}")
    status = "FAIL" if failed else "PASS"
    return result(status, f"{checked} entries quote published sources; {len(failed)} published entries fail; "
                          f"{len(covered)} covered by owner decision",
                  failed + [f"(covered by owner decision) {c}" for c in covered]
                  + [f"(owner review, expected) {i}" for i in items])


def url_matrix(site, allow, ids_index, ids_index_sv):
    rows = []
    for f in allow["files"]:
        rows.append({"old": f"https://fieldshift.org/{f}", "new": f, "kind": "file kept byte for byte",
                     "ok": (site / f).is_file()})
    for f, arch in sorted(allow["archived_copies"].items()):
        rows.append({"old": f"https://fieldshift.org/{f} (2026-12-02 version)", "new": arch,
                     "kind": "archived copy", "ok": (site / arch).is_file()})
        kind = "kept live start page (FSRI-B20)" if f in allow.get("kept_start_pages", {}).get("files", []) else "regenerated"
        rows.append({"old": f"https://fieldshift.org/{f}", "new": f, "kind": kind, "ok": (site / f).is_file()})
    for a in LEGACY_ANCHORS:
        rows.append({"old": f"https://fieldshift.org/#{a}", "new": f"index.html#{a}", "kind": "anchor",
                     "ok": a in ids_index})
        rows.append({"old": f"https://fieldshift.org/?lang=sv#{a}", "new": f"index_sv.html#{a}",
                     "kind": "language parameter + anchor (fsri.js)", "ok": a in ids_index_sv})
    reg = regmod.load()
    for e in reg.all():
        for h in e.get("historical_urls", []):
            u = urlsplit(h)
            path = u.path
            for prefix in ("/fieldshift-democratic-stress-threshold/", "/"):
                if path.startswith(prefix):
                    path = path[len(prefix):]
                    break
            path = path or "index.html"
            ok = (site / path).is_file() and (not u.fragment or path != "index.html" or u.fragment in ids_index)
            rows.append({"old": h, "new": path + (f"#{u.fragment}" if u.fragment else ""), "kind": f"registry {e['id']}", "ok": ok})
    bad = [r["old"] for r in rows if not r["ok"]]
    return result("FAIL" if bad else "PASS", f"{len(rows)} historical URLs and anchors", bad), rows


def protected_hashes():
    out = {}
    for sub in PROTECTED:
        base = ROOT / sub
        if base.exists():
            for p in sorted(base.rglob("*")):
                if p.is_file():
                    out[p.relative_to(ROOT).as_posix()] = sha256_file(p)
    return out


def check_integrity(before, site):
    problems = []
    after = protected_hashes()
    if before != after:
        problems.append("protected VS-WORLD files changed during the build")
    st = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--", "voteshift-world"],
                        capture_output=True, text=True)
    if st.returncode or st.stdout.strip():
        problems.append(f"voteshift-world has uncommitted changes: {st.stdout.strip()[:200]}")
    try:
        _sha, entries, _board, vs_problems = voteshift.read_forecasts("HEAD")
    except Exception as exc:  # noqa: BLE001 - reported as BLOCKED, never PASS
        return result("BLOCKED", f"could not read VS-WORLD from git: {exc}")
    problems += vs_problems
    reg_fc = read_json(WEBSITE / "registry" / "forecasts.json") if (WEBSITE / "registry" / "forecasts.json").exists() else {"entries": []}
    by_id = {e["id"]: e for e in reg_fc["entries"]}
    for e in entries:
        r = by_id.get(e["id"])
        if not r:
            problems.append(f"{e['id']}: committed lock missing from the registry (run the sync)")
        elif r["lock_sha256"] != e["lock_sha256"] or r["voteshift"] != e["voteshift"]:
            problems.append(f"{e['id']}: registry differs from the committed lock")
        page = site / "forecasts.html"
        if r and page.exists() and e["lock_sha256"] not in page.read_text(encoding="utf-8"):
            problems.append(f"{e['id']}: lock checksum not shown on forecasts.html")
    text = " ".join((site / p).read_text(encoding="utf-8").lower() for p in ("index.html", "index_sv.html", "forecasts.html",
                                                                            "forecasts_sv.html") if (site / p).exists())
    for allowed in B04_REVIEWED_NEGATIONS:
        text = text.replace(allowed, " ")
    for phrase in ("best in the world", "bäst i världen", "world's best", "världens bästa"):
        if phrase in text:
            problems.append(f"FSRI-B04: forbidden claim '{phrase}'")
    return result("FAIL" if problems else "PASS",
                  f"{len(entries)} committed locks verified; {len(before)} protected files unchanged", problems)


# FSRI-B04 forbids claiming to be the best in the world. These exact sentences, on the start pages kept under
# FSRI-B20, deny that claim; they are reviewed and stripped before the scan. Any other wording still fails.
B04_REVIEWED_NEGATIONS = (
    'påstår inte att det finns universella kollapslagar, en "punkt utan återvändo" eller att det är världens bästa prognosmakare.',
)


def run(site_dir, protected_before=None):
    site = Path(site_dir)
    checks = {}
    reg_res, reg = check_registry()
    checks["registry"] = reg_res
    man_path = site / "build-manifest.json"
    if not man_path.exists():
        checks["artifact"] = result("BLOCKED", "no build-manifest.json: not a build of this engine")
        return finish(checks, None, [])
    man = read_json(man_path)
    probs = verify_artifact(site)
    checks["artifact"] = result("FAIL" if probs else "PASS", f"digest {man['artifact_digest'][:16]}", probs)
    pages = [p for p in man["generated_pages"]] + ["404.html"]
    html_res, ids = check_html(site, pages)
    checks["html"] = html_res
    checks["parity"] = check_parity(pages, ids)
    allow = read_json(WEBSITE / "publish_allowlist.json")
    kept_pages = set(allow.get("kept_start_pages", {}).get("files", []))
    legacy = [f for f in allow["files"] if f not in kept_pages] + sorted(allow["archived_copies"].values())
    generated = [p for p in man["files"] if p not in set(legacy)]
    from .sanitize import site_config
    checks.update(check_content(site, generated, legacy, site_config()))
    checks["verbatim"] = check_verbatim(reg)
    checks["name_form"] = check_name_form(site, generated, legacy, allow)
    checks["no_trademark"] = check_no_trademark(site, list(man["files"]), allow)
    checks["practical_value"] = check_practical_value(site, list(man["files"]))
    for kept in allow.get("kept_start_pages", {}).get("files", []):
        # FSRI-B20: kept start pages are not generated, so their anchors are read here for the URL matrix.
        if kept not in ids and (site / kept).is_file():
            ids[kept] = parse(site / kept).ids
    url_res, rows = url_matrix(site, allow, ids.get("index.html", set()), ids.get("index_sv.html", set()))
    checks["url_compatibility"] = url_res
    checks["research_integrity"] = check_integrity(protected_before if protected_before is not None else protected_hashes(), site)
    if man["mode"] == "preview":
        checks["deployable"] = result("BLOCKED", "preview build: never deployable (owner review pending)")
    else:
        checks["deployable"] = result("PASS", "production build with approvals only")
    return finish(checks, man, rows)


def finish(checks, man, rows):
    order = {"FAIL": 3, "BLOCKED": 2, "WARN": 1, "PASS": 0}
    worst = max((c["status"] for k, c in checks.items() if k != "deployable"), key=lambda s: order[s], default="PASS")
    return {"schema": "fsri-gate-report/1", "overall": worst,
            "artifact_digest": man["artifact_digest"] if man else None, "mode": man["mode"] if man else None,
            "checks": checks, "url_matrix": rows}
