# VS-WORLD: VoteShift för nationella val i hela världen

**Status:** prospektiv studie från 2026-11-28. Varje prognos låses och publiceras före valdagen och poängsätts mot det officiella resultatet. Protokoll v1.1 (`config/protocol_v1_1.json`, låst i `config/protocol_v1_1.lock`) gäller prognoser som låses från och med 2026-12-25. Protokoll v1 (`config/protocol.json`, låst i `config/protocol.lock`) är oförändrat och gäller tidigare låsningar. Skillnaden beskrivs i `deviations.md`, D5.

## Hur det fungerar
1. **Kalender:** `data/calendar_*.json` innehåller alla nationella parlaments- och presidentval med källor. Den uppdateras varje vecka.
2. **Underlag:** för varje val som ska låsas samlas mätningar, föregående resultat, prediktionsmarknader och publicerade prognoser i `data/polls/<id>.json`. Bara mätningar med fältperiodens slut senast låsdagen (valdagen minus 7 dagar) används.
3. **Låsning (automatisk, D3):** jobbet `vsworld-autolock` i FSRI-monitorns dagliga körning i GitHub Actions kör `python autolock.py --lock`. Det låser varje förberett underlag när protokollets låstid (valdagen minus 7 dagar, 23:59 UTC) har passerat, och senast dagen före valet. Låsningen skrivs till `locks/<id>.json` med SHA-256 och en RFC 3161-tidsstämpel, och en låst prognos kan aldrig skrivas över. `python vsworld.py lock data/polls/<id>.json` gör samma sak för hand.
4. **Publicering:** `python publish.py --push` lägger låsfilerna i GitHub-arkivet (`voteshift-world/locks/`). Committidpunkten är det offentliga beviset på att prognosen fanns före valet. För varje låsning vars val ännu inte har hållits hämtar `publish.py` också en RFC 3161-tidsstämpel (`locks/<id>.tsr`). Bara låsfilens SHA-256 skickas till tidsstämpeltjänsten. Så här kontrolleras en stämpel: `openssl ts -verify -data locks/<id>.json -in locks/<id>.tsr -CAfile <ca-bundle>`.
5. **Poängsättning:** när det officiella resultatet finns skrivs det till `data/outcomes/<id>.json`, och `python vsworld.py score locks/<id>.json data/outcomes/<id>.json` skriver `scores/<id>.json`.
6. **Jämförelse:** `python vsworld.py board` räknar fram tabellen och tillämpar protokollets regel för när VoteShift får kallas bättre.

## Modeller
| Modell | Innehåll |
|---|---|
| VoteShift | PollEngine B2 (tidsvikt, urvalsvikt, max 3 mätningar per institut, huseffekter) och 20 000 simuleringar |
| VoteShift reserv | Används när mätningar saknas: föregående resultat med dubbel osäkerhet, märkt och poängsatt separat |
| VoteShift reserv, nya kandidater (v1.1) | Används när mätningar saknas och de återkommande kandidaterna hade under 50 % tillsammans: resten av rösterna fördelas slumpmässigt mellan de nya. Alla på den officiella valsedeln listas i underlaget och `"ballot_complete": true` sätts när listan är fullständig. Redovisas som grupp `b_new` |
| M0 | Föregående valresultat |
| M1 | Enkelt snitt av mätningar de sista 14 dagarna |
| M2 | Prediktionsmarknadens pris vid låsningen (bara vinnaren) |
| M3 | Publicerade prognoser vid låsningen |

## När får VoteShift kallas bäst?
Mot en jämförelsemodell gäller följande krav:
- Minst 30 poängsatta val med mätningar.
- Lägre medel-Brier för vinnaren och lägre medelfel för röstandelarna.
- Ett 95 %-intervall som utesluter noll i en parad bootstrap.
- Mot marknader och prognosmakare jämförs bara gemensamma val, och det krävs minst 15 sådana.

Innan dess visar sidan "för tidigt att avgöra".

## Automatisk körning
Två delar samverkar (D3 i `deviations.md`):

- **Låsning, varje dag i GitHub Actions:** jobbet `vsworld-autolock` i FSRI-monitorns dagliga körning låser alla förberedda underlag vars låstid har passerat. Det sker utan att någon dator behöver vara igång, och ingen ny körning tillkommer.
  - Körningen är schemalagd till 05:43 UTC, men GitHub startar schemalagda körningar med flera timmars fördröjning, i praktiken samma dag. I december 2026 startade den mellan cirka 14 och 22 UTC.
  - Körningen kan också startas för hand (`workflow_dispatch`, "Run workflow" för FSRI Monitor i GitHub Actions). Den låser då direkt allt som är förfallet.
  - Låsningen sker alltså vid den första dagliga körningen efter låstiden, normalt dagen efter låsdagen, och senast dagen före valet.
- **Underlag och poäng, varje måndag i Claude-appen:** den schemalagda uppgiften `fieldshift-voteshift-world-weekly`
  - hämtar först hem jobbets låsningar (`python publish.py --sync`);
  - uppdaterar kalendern;
  - förbereder och uppdaterar underlagen för val vars låsdag infaller inom 21 dagar;
  - poängsätter val där det officiella resultatet finns;
  - publicerar.

  Om appen är stängd körs uppgiften när den startas nästa gång.

**Larm:** monitorn misslyckas och GitHub meddelar ägaren i två fall:
- ett val i urvalet saknar underlag två dagar före låsdagen;
- ett val saknar låsning dagen efter låsdagen.

Ägaren startar då veckouppgiften för hand. Monitorn kontrollerar också att låsfilerna stämmer med sina hashar.

**Rättvisa:** VoteShift får bara använda mätningar till och med låsdagen, och underlaget kan vara några dagar äldre än låstiden. Marknader och prognosmakare hämtas när underlaget förbereds. Båda förhållandena kan bara missgynna VoteShift.

## Filer
| Fil | Innehåll |
|---|---|
| `autolock.py` | Automatisk låsning i GitHub Actions (D3) |
| `vsworld.py` | Motor: prognos, låsning, poängsättning, jämförelse, webbdata (bara standardbiblioteket) |
| `publish.py` | Bygger sidan och publicerar till GitHub |
| `config/` | Låst protokoll |
| `data/` | Kalender, underlag per val, utfall |
| `locks/`, `scores/`, `results/` | Låsta prognoser, poäng, jämförelsetabell |
