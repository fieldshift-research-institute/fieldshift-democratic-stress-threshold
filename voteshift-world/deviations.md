# VS-WORLD: avvikelser från protokollet

Protokollet `config/protocol.json` (SHA-256 i `config/protocol.lock`) ändras inte. En ny regel införs bara som en ny protokollversion i en egen fil (D5). Här redovisas avvikelser i genomförandet och ändringar i verktygen, med datum och skäl. Ingen låst prognos ändras eller tas bort.

## D1 (registrerad 2026-12-13): Gambia låstes utanför protokollets urval

- **Vad hände:** presidentvalet i Gambia hölls 2026-12-05. Prognosen låstes 2026-12-02T01:08:23Z (`locks/2026-12-05_GMB_presidential.json`).
- **Avvikelse:** protokollets urval (`population.include`) omfattar bara val med valdag från och med 2026-12-08. Gambia låg alltså utanför urvalet.
- **Låsningens tidpunkt:** låsdagen var 2026-11-28. Låsningen gjordes fyra dagar senare. Det är tillåtet enligt protokollets regel `lock.late`, eftersom den gjordes mer än en dag före valet.
- **Hantering:** låsningen står kvar orörd och poängsätts, i enlighet med regeln `claim_rule.no_cherry_picking`. Prognosen gjordes med reservmodellen och hör till grupp b. Den påverkar därför inte kravet på 30 val i grupp a. Om valet ska redovisas utanför jämförelsetabellen avgör Thomas.

## D2 (registrerad 2026-12-13): verktygen kontrollerar urvalet, larmar och tidsstämplar

Detta är ingen ändring av protokollet. Ändringarna gör att protokollet följs och kan bevisas.

- **Urvalet:** `vsworld.py lock` vägrar låsa val med valdag före 2026-12-08.
- **Larm:** den dagliga FSRI-monitorn larmar om ett val i urvalet inte är låst när veckokörningen borde ha gjort det. Det gäller från första måndagen på eller efter låsdagen. Monitorn kör redan varje dag, så ingen ny körning tillkommer.
- **Tidsstämpel:** `publish.py` hämtar en RFC 3161-tidsstämpel (`locks/<id>.tsr`) för varje låsning vars val ännu inte har hållits. Bara filens SHA-256 skickas till tidsstämpeltjänsten. Stämpeln kompletterar committiden som bevis på att prognosen fanns före valet. Om ingen tjänst svarar publiceras låsningen ändå.

## D3 (registrerad 2026-12-13): låsningen sker automatiskt i GitHub Actions

Thomas beslut 2026-12-13: "Alla låsningar måste ske automatiskt enligt plan".

- **Vem låser:** låsningen görs inte längre av veckouppgiften i Claude-appen. Den görs av jobbet `vsworld-autolock` i FSRI-monitorns dagliga körning, med `autolock.py`. Ingen ny körning tillkommer. Körningen är schemalagd till 05:43 UTC, men GitHub startar schemalagda körningar med flera timmars fördröjning, i praktiken samma dag: i december 2026 mellan cirka 14 och 22 UTC (rättat 2026-12-13). Körningen kan också startas för hand med `workflow_dispatch`.
- **När:** jobbet låser varje förberett underlag `data/polls/<id>.json` vars val står i kalendern, när protokollets låstid har passerat (valdagen minus 7 dagar, kl. 23:59 UTC). I praktiken sker låsningen vid den första dagliga körningen efter låstiden, normalt dagen efter låsdagen, och senast dagen före valet. Låsningen får en RFC 3161-tidsstämpel och committas till main.
- **Veckouppgiftens roll:** den förbereder och uppdaterar underlagen i förväg, för val vars låsdag infaller inom de närmaste 21 dagarna. Den poängsätter också och publicerar. Före publiceringen hämtar den hem de låsningar som jobbet har gjort.
- **Följd för underlaget:** mätningar som publiceras mellan veckouppgiftens senaste uppdatering och låstiden kommer inte med. Det kan bara missgynna VoteShift, som enligt protokollet får använda mätningar fram till låstiden.
- **Avvikelse för M2 och M3:** marknadspriser och prognosmakarnas siffror hämtas när underlaget förbereds, inte exakt vid låsningen. Hämtningstiden står i `captured_utc`.
- **Larm:** monitorn misslyckas och GitHub meddelar Thomas i två fall:
  - ett val saknar underlag två dagar före låsdagen;
  - ett val saknar låsning dagen efter låsdagen.

  Thomas startar då veckouppgiften för hand. Ett underlag som redan finns låses direkt om monitorkörningen startas för hand.

## D4 (registrerad 2026-12-20): Dominica låstes fem dagar efter låsdagen

- **Vad hände:** parlamentsvalet i Dominica hölls 2026-12-16, så låsdagen var 2026-12-09. Underlaget `data/polls/2026-12-16_DMA_legislative.json` publicerades av veckouppgiften 2026-12-13 (commit 06bcb15). Prognosen låstes 2026-12-14T00:42:16Z (`locks/2026-12-16_DMA_legislative.json`, commit 57f078d), med RFC 3161-tidsstämpel från DigiCert 2026-12-14 00:42:17 UTC (`locks/2026-12-16_DMA_legislative.tsr`).
- **Hur:** låsningen gjordes av jobbet `vsworld-autolock` (D3) i en monitorkörning som startades för hand (`workflow_dispatch`) på Thomas uppdrag. Den automatiska låsningen fanns inte före 2026-12-13.
- **Låsningens tidpunkt:** låsningen gjordes fem dagar efter låsdagen och två dagar före valet. Det är tillåtet enligt protokollets regel `lock.late`, eftersom den gjordes mer än en dag före valet.
- **Hantering:** som för Gambia (D1) står låsningen kvar orörd och poängsätts, i enlighet med regeln `claim_rule.no_cherry_picking`. Prognosen hör till grupp b. Om valet ska redovisas särskilt avgör Thomas.

## D5 (beslutad 2026-12-25): protokoll v1.1, regel för nya kandidater

Thomas beslut 2026-12-25: regeln godkänd. Beslutet togs före Serbiens presidentval 2026-12-27 och bygger inte på något utfall.

- **Skäl:** i v1 får nya kandidater 0 i reservmodellen. I underlaget för Serbien ställde ingen av kandidaterna upp förra gången, så "övriga" fick 100 % trots att inga övriga finns på valsedeln.
- **Ny version:** `config/protocol_v1_1.json`, SHA-256 `b798d01572f9c4fd8729d67e7509049bbb66fbd541b76274e8958d37fc58bf8d` (`config/protocol_v1_1.lock`). Protokoll v1 och dess låsning är oförändrade.
- **Regeln (`model_fallback_new`):** den används när reservmodellen gäller och de återkommande kandidaterna hade mindre än 50 % tillsammans. De återkommande behåller sin andel. Resten fördelas slumpmässigt mellan de nya, där alla fördelningar är lika sannolika. "Övriga" får 0 när hela valsedeln är listad (`ballot_complete`).
- **Gäller från:** prognoser som låses efter att v1.1 har införts på main. Gambia, Dominica och Serbien hör till v1. Deras låsningar ändras inte och poängsätts som de är.
- **Redovisning:** valen får en egen grupp, `b_new`. M0 är oförändrad och får sämsta möjliga Brier när alla kandidater är nya. Resultat i gruppen får därför inte användas som stöd för att VoteShift är bättre än M0.
- **Begränsning:** regeln gör inte prognosen träffsäkrare. Den anger att information saknas. Gränsen 50 % är ett val, inte ett uppmätt värde.
