"""VS-WORLD automatisk låsning (deviations.md D3). Bara standardbiblioteket.

Körs varje dag i GitHub Actions, som ett jobb i FSRI-monitorns dagliga körning, före monitorn. Körningen är schemalagd
till 05:43 UTC men startas ofta flera timmar senare av GitHub; låsningen sker vid första körningen efter låstiden.
Låser varje underlag data/polls/<id>.json som
  - hör till ett val i kalendern med fastställt datum (id = <datum>_<ISO3>_<office>), inom protokollets urval,
  - saknar låsning, och
  - har passerat protokollets låstid (valdagen minus 7 dagar, kl. 23:59 UTC) men inte valdagen minus 1.
Varje ny låsning får en RFC 3161-tidsstämpel (locks/<id>.tsr) om en tidsstämpeltjänst svarar.

  python autolock.py            visa vad som skulle låsas (ändrar inget)
  python autolock.py --lock     lås och tidsstämpla; skriver de nya filerna till stdout
"""
import datetime
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import vsworld as vs  # noqa: E402


def calendar_ids(base=HERE):
    ids = set()
    for p in sorted((base / "data").glob("calendar_*.json")):
        for e in json.loads(p.read_text(encoding="utf-8")).get("elections", []):
            if e.get("date") and e.get("date_status", "scheduled") == "scheduled":
                ids.add(f"{e['date'][:10]}_{e.get('iso3')}_{e.get('office')}")
            if e.get("runoff_date") and e.get("runoff_needed") is True:
                ids.add(f"{e['runoff_date'][:10]}_{e.get('iso3')}_presidential-r2")
    return ids


def due(base=HERE, today=None):
    """Underlag som ska låsas i dag: efter låsdagen (låstiden 23:59 UTC har passerat), senast valdagen minus 1."""
    today = today or datetime.datetime.now(datetime.timezone.utc).date()
    cal = calendar_ids(base)
    out = []
    for p in sorted((base / "data" / "polls").glob("*.json")):
        e = json.loads(p.read_text(encoding="utf-8"))
        eid = e.get("id")
        if eid != p.stem or eid not in cal or (base / "locks" / f"{eid}.json").exists():
            continue
        election = vs.d(e["date"])
        if election < vs.POPULATION_FROM:
            continue
        if vs.lock_date(e) < today <= election - datetime.timedelta(days=1):
            out.append(p)
    return out


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    todo = due()
    if "--lock" not in argv:
        for p in todo:
            print(f"skulle låsas: {p.stem}")
        print(f"{len(todo)} att låsa")
        return 0
    made = []
    for p in todo:
        out = vs.lock(p)
        made.append(out)
        tsr = vs.stamp(out)
        if tsr:
            made.append(tsr)
        else:
            print(f"tidsstämpel saknas för {out.name}; låsningen publiceras ändå", file=sys.stderr)
    for f in made:
        print(f.relative_to(HERE.parent).as_posix())
    return 0


if __name__ == "__main__":
    sys.exit(main())
