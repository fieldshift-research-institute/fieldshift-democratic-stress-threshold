# Tunga beräkningar

De långsamma kontrollerna räknar om sparade resultat och jämför. **De körs på GitHub**, i arbetsflödet
[`fsri-heavy-checks.yml`](../../.github/workflows/fsri-heavy-checks.yml). Det använder GitHubs vanliga maskiner, som är
gratis för publika repon. En egen server behövs inte.

| Kontroll | Tid |
|---|---|
| BrainShift, `--rates` | drygt en timme |
| BrainShift, `--recovery` | omkring 10 minuter |
| AI Cyber Resilience, prognosbänk | under en minut |

## På GitHub (förstahandsvalet)

- Körs söndagar 01:20 UTC. GitHub startar ofta schemalagda körningar senare än så.
- Starta en körning direkt: **Actions → FSRI Heavy Checks → Run workflow**.
- Körs aldrig på pull requests och kör bara koden på `main`. Arbetsflödet har läsrättighet och inga hemligheter.
- Resultatet står i körningens sammanfattning. Rapporten med commit, tider och utskrifter ligger som artifact i 90 dagar.

## Så läses resultatet

Varje kontroll visar `PASS`, `FAIL` eller `TIMEOUT` (över fyra timmar). `FAIL` betyder att omräkningen inte gav det sparade
resultatet. Ändra inte det sparade resultatet för att få grönt; ta först reda på orsaken.

## Reserv: egen server

Behövs bara om GitHub inte kan användas. Samma skript körs då av en systemd-timer.

**Så hålls servern skild från GitHub**

- Den registreras inte som runner. Pull requests kan därför inte köra kod på den.
- Den hämtar bara `main` från det publika repot och behöver ingen nyckel eller inloggning.
- Den skriver ingenting till repot. Rapporten stannar på servern.
- Koden på `main` körs på servern. Använd en maskin eller virtuell server som bara FSRI använder (FSRI-B09).

### Installera

Kräver Linux med systemd, `git`, Python 3.12 eller senare, minst två processorkärnor och 4 GB minne. Kör som administratör:

```bash
sudo git clone https://github.com/fieldshift-research-institute/fieldshift-democratic-stress-threshold /opt/fsri-src
```

```bash
sudo install -D -m 644 /opt/fsri-src/tools/server/heavy_checks.py /opt/fsri/heavy_checks.py
```

```bash
sudo install -m 644 /opt/fsri-src/tools/server/fsri-heavy-checks.service /opt/fsri-src/tools/server/fsri-heavy-checks.timer /etc/systemd/system/
```

```bash
sudo systemctl daemon-reload
```

```bash
sudo systemctl enable --now fsri-heavy-checks.timer
```

Kontrollerna körs söndagar 01:20 UTC. Starta en körning direkt:

```bash
sudo systemctl start --no-block fsri-heavy-checks.service
```

### Läs resultatet

```bash
sudo journalctl -u fsri-heavy-checks.service -n 20
```

Rapporten med commit och tider ligger i `/var/lib/fsri-heavy/reports/`.

Skriptet i `/opt/fsri` uppdateras inte av sig självt. Granska ändringar och installera om filen när den har ändrats.

### Ta bort

```bash
sudo systemctl disable --now fsri-heavy-checks.timer
```
