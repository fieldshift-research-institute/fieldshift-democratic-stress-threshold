"""Record AUTOMATED_FLOW approvals for the two flows the owner has mandated (FSRI-B22).

  python -I tools/record_flow_approvals.py [--base REV] [--dry-run]

vsworld-locked-forecasts (category B)
    A forecast entry is approved only when it is exactly the entry that the read-only VS-WORLD adapter generates
    from a committed lock file whose SHA-256 verifies (voteshift.read_forecasts). Hand edits, changed hashes or
    entries without a verified lock are never approved.

metadata-reconciliation (category A)
    A category A entry is approved only when the same entry at the base revision (default HEAD) carried a valid
    approval and the only differences are metadata fields (links, source references, order, verification
    dates). Changed names, summaries or any other text, new entries and other categories are never approved.

Each flow runs only while policy.json gives it an active owner mandate. The tool never changes a registry entry,
never touches categories C-F, never deploys and prints every decision. Approvals it records are bound to the
entry's content hash, so any later change invalidates them automatically.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from approve_content import record  # noqa: E402
from fsri_engine import policy as pol  # noqa: E402
from fsri_engine import quotes  # noqa: E402
from fsri_engine import registry as regmod  # noqa: E402
from fsri_engine import voteshift  # noqa: E402
from fsri_engine.util import REGISTRY, ROOT, read_json  # noqa: E402

FORECAST_FLOW = "vsworld-locked-forecasts"
METADATA_FLOW = "metadata-reconciliation"
# Fields a metadata reconciliation may change on a category A entry. Everything else must be identical.
METADATA_FIELDS = {"url", "url_sv", "historical_urls", "source_refs", "order", "last_verified", "sync",
                   "publication_status"}


def mandate(policy, flow):
    f = policy.get("automated_flows", {}).get(flow, {})
    return f.get("mandate") if f.get("active") and f.get("mandate") else None


def approved_by(flow, ref):
    return f"automated flow {flow} under owner mandate {ref}"


def forecast_candidates(reg, generated):
    """Yield (entry, verdict, reason) for every forecast entry in the registry."""
    by_id = {g["id"]: g for g in generated}
    for e in reg.by_type.get("forecasts", []):
        g = by_id.get(e.get("id"))
        if e.get("change_category") != "B":
            yield e, False, f"category {e.get('change_category')} is not B"
        elif g is None:
            yield e, False, "no verified, committed lock file generates this entry"
        elif e.get("lock_sha256") != g.get("lock_sha256"):
            yield e, False, "lock SHA-256 differs from the verified lock file"
        elif pol.public_content(e) != pol.public_content(g):
            yield e, False, "entry differs from what the verified lock file generates (hand edit?)"
        else:
            yield e, True, f"generated from verified lock {e['lock_sha256'][:12]}"


def base_entries(base, root=ROOT):
    """Registry entries at a git revision, by ID (empty when the revision or a file is missing)."""
    out = {}
    for fname in regmod.REGISTRY_FILES:
        rel = (REGISTRY / f"{fname}.json").relative_to(root).as_posix()
        r = subprocess.run(["git", "-C", str(root), "show", f"{base}:{rel}"], capture_output=True)
        if r.returncode:
            continue
        for e in json.loads(r.stdout.decode("utf-8")).get("entries", []):
            out[e["id"]] = e
    return out


def metadata_candidates(reg, before, approvals, policy):
    """Yield (entry, verdict, reason) for every category A entry whose content hash has no approval yet."""
    for fname in regmod.REGISTRY_FILES:
        for e in reg.by_type.get(fname, []):
            if e.get("change_category") != "A":
                continue
            h = pol.content_hash(e)
            if any(r.get("content_sha256") == h for r in approvals.get(e["id"], [])):
                continue  # already approved in its current form
            old = before.get(e["id"])
            if old is None:
                yield e, False, "new entry: needs the owner"
                continue
            if old.get("change_category") != "A":
                yield e, False, "category changed: needs the owner"
                continue
            ok, why = pol._valid_approval(e["id"], pol.content_hash(old), "A", approvals, policy,
                                          quotes.verify_entry, old)
            if not ok:
                yield e, False, f"base version had no valid approval ({why})"
                continue
            changed = {k for k in set(e) | set(old) if e.get(k) != old.get(k)}
            text = sorted(changed - METADATA_FIELDS)
            if text:
                yield e, False, f"non-metadata fields changed: {', '.join(text)}"
            else:
                yield e, True, f"metadata only: {', '.join(sorted(changed)) or 'none'}"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", default="HEAD", help="revision holding the last approved registry (metadata flow)")
    ap.add_argument("--commit", default="HEAD", help="revision whose committed VS-WORLD locks are read")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    policy = pol.load_policy()
    reg = regmod.load()
    errors = regmod.check(reg)
    if errors:
        print("REFUSED: registry invalid:", errors[:5])
        return 2
    approvals = pol.load_approvals()
    recorded = 0
    for flow in (FORECAST_FLOW, METADATA_FLOW):
        ref = mandate(policy, flow)
        if not ref:
            print(f"SKIP flow {flow}: no active owner mandate in policy.json")
            continue
        if flow == FORECAST_FLOW:
            _sha, generated, _board, problems = voteshift.read_forecasts(a.commit)
            for p in problems:
                print(f"  PROBLEM {p}")
            cands = forecast_candidates(reg, generated)
        else:
            cands = metadata_candidates(reg, base_entries(a.base), approvals, policy)
        for e, ok, why in cands:
            print(f"{'OK  ' if ok else 'SKIP'} {flow:26} {e['id']}: {why}")
            if ok and not a.dry_run and record(e, ref, kind="AUTOMATED_FLOW", approved_by=approved_by(flow, ref),
                                               flow=flow):
                recorded += 1
    print(f"{recorded} approvals recorded")
    return 0


if __name__ == "__main__":
    sys.exit(main())
