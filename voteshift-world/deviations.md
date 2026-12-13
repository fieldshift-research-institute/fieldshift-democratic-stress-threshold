# VS-WORLD: avvikelser från protokollet

Protokollet `config/protocol.json` (SHA-256 i `config/protocol.lock`) ändras inte. Här redovisas avvikelser i genomförandet och ändringar i verktygen, med datum och skäl. Ingen låst prognos ändras eller tas bort.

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
