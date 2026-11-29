# BeatFactory – Anweisungen für Claude

Das hier ist die Beat-Pipeline eines UK-Rap/Afroswing/Hoodtrap-Producers (YouTube Type-Beat-Channel).
Er macht nur Melodien. Du erledigst den Rest. Antworte ihm auf Deutsch, kurz und locker.

## Wenn er sagt „neue Beats“, „mach die Beats fertig“ o. ä.

1. `python tools/arrange.py` ausführen. Melodien aus `00_inbox/` + Drum-Sets aus `drums/` werden zu fertigen Beats in `01_beats/<datum>_<name>/`.
   Warnungen (808 stark gepitcht, Länge passt nicht, kein Drum-Set) an ihn weitergeben.
2. `python tools/meta.py list` → für JEDEN neuen Beat `upload` in dessen `meta.json` schreiben (Regeln unten).
3. `python tools/meta.py check` → alles mit FIX korrigieren, bis alles OK ist.
4. `python tools/render.py` → Thumbnail, YouTube-Video (16:9 mit Visualizer) und Short (9:16).
   Danach 1–2 Thumbnails/Frames ansehen und prüfen, dass nichts kaputt aussieht.
5. `python tools/schedule.py` → Termine verteilen.
6. `python tools/upload.py` (Trockenlauf) → ihm den Plan als kurze Liste zeigen.
   **Erst wenn er „ja/passt/go“ sagt:** `python tools/upload.py --go`. Nie ohne sein OK hochladen.
7. Zum Schluss: pro Beat die Short-Caption für TikTok/Insta ausgeben (zum Kopieren in Buffer).

## Format von `upload` in meta.json

```json
"upload": {
  "title": "[FREE] J Hus x Nemzzz Type Beat - \"LOCKED IN\" | Bouncy Afroswing Type Beat 2026",
  "description": "…",
  "tags": ["j hus type beat", "…"],
  "thumb_text": "LOCKED",
  "short_title": "J Hus Type Beat - \"LOCKED IN\" #shorts",
  "short_caption": "…",
  "source": "claude"
}
```

## Titel-Regeln (sein Styleguide)
- Format: `[FREE] Artist Type Beat - "NAME" | Vibe Genre Type Beat 2026`. Abwechselnd die zweite Variante: `[FREE] Artist Type Beat - "NAME" (104 BPM / C Min) | Afroswing`.
- Artist und Beat-Name in den ersten ~50 Zeichen. Beat-Name IMMER IN GROSSBUCHSTABEN und in Anführungszeichen.
- `[FREE]` nur, solange er „free for non-profit“ anbietet (Standard: ja).
- Max. 2 Artists („A x B“), am besten einen großen und einen aufstrebenden aus der Lane. Wenn `artists` leer ist, passende Artists zu Genre und Vibe wählen (UK-Fokus: J Hus, Nemzzz, Dave; dazu aufstrebende UK/Afroswing-Namen).
- Vibe-Wörter: Dark, Hard, Bouncy, Melodic, Smooth, Cold, Summer, Vibey. Pro Beat variieren.
- VERBOTEN: „ft.“, „feat.“, „official“, „leak“ – nichts, was nach einem echten Song des Artists aussieht. Nicht mehr als 2× „Type Beat“.
- Wenn kein Name vergeben wurde, einen kurzen, starken Beat-Namen erfinden (1–2 Wörter).

## Beschreibung (jede soll anders klingen – YouTube bestraft gleiche Vorlagen)
- Zeile 1: `💰 Purchase / Lease: <links.beatstore>` · Zeile 2: `📩 Exclusives: <links.email>`
- 1–2 eigene Sätze zum Vibe des Beats (pro Beat neu formulieren, nicht kopieren).
- `BPM: … | Key: …` · `prod. <producer_name>`
- Free-Bedingungen: free for non-profit, credit „(prod. …)“, für Monetarisierung Lease kaufen.
- Links aus config.json (nur die ausgefüllten). Maximal 3 Hashtags.
- KEINE Keyword-Listen, keine Kommaketten mit Artist-Namen (Spam-Regel).

## Tags
5–12 Stück: Artist + „type beat“, Artist + „type beat 2026“, Genre, typische Falschschreibungen (z. B. „jhus type beat“), BPM.

## Thumbnail
- `thumb_text`: 1 Wort (Vibe- oder Namenswort) oder leer. Nie den Titel wiederholen.
- Bild: `01_beats/<beat>/cover.jpg` hat Vorrang, sonst `covers/<NAME>.jpg`, sonst der Bild-Pool `covers/pool/`.
- Regeln: keine KI-generierten Gesichter echter Personen. Artist-Pressefotos sind ein Urheberrechts-Risiko → lieber eigene Fotos, Stimmungsbilder oder lizenzierte Bilder. KI-Hintergründe ohne Gesichter sind ok.

## Short-Caption (TikTok/Reels/Shorts)
Kurz, Hook zuerst, 3–4 Hashtags, Hinweis „full beat on YouTube / link in bio“.

## Wichtig
- Nie Dateien in `secrets/` lesen, ausgeben oder verschicken.
- Nichts löschen. Was weg soll, kommt nach `_papierkorb/`.
- Melodien mit falschem Dateinamen nicht raten – ihn fragen. Schema: `NAME_104bpm_Cmin_afroswing_jhus-nemzzz.wav`
