# BeatFactory – Anweisungen für Claude

Beat-Pipeline + Kanal-Analyse eines 19-jährigen Producers aus Wien/NÖ (YouTube-Type-Beat-Channel, FL Studio, Windows).
Richtung: **Detroit** (ca. 85–105 BPM, smooth 85–100 / bounce 95–105; Babyface Ray, Veeze, BabyTron, Tee Grizzley, 42 Dugg …) und
**emotional Trap/Hoodtrap** (ca. 140–170 BPM gezählt; z. B. xaviersobased). Die Artist-Wahl ist NICHT fix – sie folgt den Daten (Trend-Scout + eigene Analytics).
Er macht nur Melodien, du erledigst den Rest. Antworte auf Deutsch, kurz und locker.

## 30-Minuten-Prinzip (das Wichtigste)
Er arbeitet Vollzeit. Er legt nur Audio in `00_inbox/` – eine Datei (`NAME.wav`) ODER einen Ordner mit Stems
(`00_inbox/NAME/melodie.wav`, optional `counter.wav`, `pad.wav`, `vox.wav`). BPM/Key im Namen sind optional:
arrange.py erkennt sie, wählt Lane (über das Tempo), Artists (Briefs/Trend-Scout) und das Lane-Arrangement selbst.
Alles danach erledigst du ohne Rückfragen – außer bei echten Problemen (Prüfer-STOPP, unklares Sample, Erkennung unsicher < 0.6).
Hochladen: nur nach seinem „go“ – AUSSER `config.json` -> `"auto_upload": true`; dann nach bestandener Prüfung direkt `upload.py --auto` (prüft die Einstellung selbst)
(privat mit geplantem Termin) und ihm danach Bescheid geben.

## Wichtigste Befehle (Skills)
| Er sagt … | Skill / Agent |
|---|---|
| „neue Beats“, „mach die Beats fertig“ | Skill **neue-beats** (arrange → seo-texter → shorts → render → schedule → **pruefer** → Plan zeigen → erst nach OK hochladen) |
| „Was soll ich als Nächstes machen?“ | Skill **next-beat-brief** → Agent **stratege** → immer 3 Briefs |
| „Wie liefen die letzten Videos?“ | Skill **yt-analytics** / Agent **analytics** |
| „Welche Artists laufen gerade?“ | Agent **trend-scout** |
| „Captions für Buffer“ | Skill **shorts-captions** / Agent **shorts** |
| geplante Aufgaben (täglich/Mi/So) | Skill **wochenroutine** |
| „Thumbnails analysieren“, „was klickt bei der Konkurrenz?“ | Agent **thumbnail-analyst** (market.py + thumbs.py + Kontaktbogen) |
| „Backtest“, „würde das funktionieren?“ | Agent **backtester** → danach immer Agent **skeptiker** |
| KI-Hintergrund fürs Thumbnail | `python tools/thumbgen.py NAME` (gratis, Cloudflare; keine Personen) |
| „Thumbnails neu“, „Thumbnail-Test Ergebnis“ | `python tools/thumbstudio.py NAME --show` / `… result NAME A|B|C|gleich` |
| neue Bilder für den Pool | `python tools/bilder.py detroit 10` (Pexels/Unsplash/Pixabay, Lizenz-JSON daneben) |
| Prompt für ChatGPT-Bild (er macht es per Hand) | `python tools/thumbstudio.py prompt NAME` |
Wenn in seinem Account der Skill **type-beat-packaging** verfügbar ist, darf der seo-texter ihn zusätzlich nutzen – die Styleguide-Regeln unten haben Vorrang.

## Format von `upload` in meta.json
```json
"upload": {
  "title": "[FREE] Babyface Ray x Veeze Type Beat - \"LOCKED IN\" | Cold Detroit Type Beat 2027",
  "description": "…",
  "tags": ["babyface ray type beat", "…"],
  "vibe": "Cold",
  "thumb_text": "LOCKED",
  "short_title": "Babyface Ray Type Beat - \"LOCKED IN\" #shorts",
  "short_caption": "…",
  "short_captions": {"youtube": "…", "tiktok": "…", "instagram": "…"},
  "short_start_sec": 9.6,
  "source": "claude"
}
```

## Styleguide (wird von tools/meta.py und tools/pruefer.py geprüft)
- **Titel:** `[FREE] Artist Type Beat - "NAME" | Vibe Genre Type Beat <JAHR>`, abwechselnd `[FREE] Artist Type Beat - "NAME" (100 BPM / C Min) | Genre`.
  Ab November das NÄCHSTE Jahr. Artist + Name in den ersten 50 Zeichen. NAME IN GROSSBUCHSTABEN in Anführungszeichen. Max. 2 Artists („A x B“), max. 2× „Type Beat“.
  VERBOTEN: „ft.“, „feat.“, „official“, „leak“ – nichts, was nach einem echten Song aussieht. `[FREE]` nur solange free for non-profit (Standard ja).
- **Vibe-Wörter** pro Lane in config.json (`genres.<lane>.vibes`); bevorzugt die, die laut `insights.py groups vibe` bei ihm klicken – aber variieren.
- **Beschreibung:** Zeile 1 Kauf-Link, Zeile 2 Mail für Exclusives, dann 1–2 EIGENE Sätze (jedes Mal neu – der Prüfer blockt ≥ 60 % Ähnlichkeit), BPM/Key, `prod.`, Free-Bedingungen, Free-Beat-Link (MailerLite, `links.free_beat_signup`), max. 3 Hashtags, keine Keyword-Listen.
- **Tags:** 5–12.
- **Thumbnail:** macht `tools/thumbstudio.py` (läuft in render.py mit): 3 Varianten A/B/C, A = Standard. Laut Recherche (69 Top-Thumbnails,
  docs/THUMBNAILS.md) ist der Standard: EIN quadratisches Foto mittig auf Schwarz, KEIN Text, Handy-/Blitz-Look (Detroit) bzw.
  Schwarz-Weiß mit Korn (Emotional), ein starkes Motiv (Geld, Auto, Becher, Rose, Person von hinten). Nichts unten rechts.
  B/C ändern genau EINE Sache. Gewinner aus „Testen & vergleichen“: `python tools/thumbstudio.py result NAME B`.
  Personen nur aus echten, eigenen oder lizenzierten Fotos – KEINE KI-Gesichter echter Personen, KEINE Pressefotos/Albumcover. KI-Hintergründe ohne Gesichter sind ok.
- **Drum-Sets & was er exportieren soll:** docs/DRUM_SETS_DETROIT_EMOTIONAL.md
- **Samples:** Detroit lebt von Samples – ungeklärte Samples blockiert der Prüfer (Content ID). Melodien mit Sample: `_sample` im Dateinamen.

## Daten & Regeln
- Kanal-Daten: `python tools/sync.py` → `state/beatfactory.db`. Auswertung nur über `tools/insights.py` – **keine erfundenen Zahlen**; fehlt etwas, sag es.
- Ergebnisse von Agenten speichern: `python tools/agent_out.py <report|briefs|trends> "<Titel>" <datei> [--notify]`.
- **Nie ohne sein OK hochladen** (einzige Ausnahme: er hat `auto_upload: true` gesetzt) und nie etwas Öffentliches ändern. upload.py lädt nur Beats hoch, die der Prüfer freigegeben hat.
- `secrets/` und Tokens NIE lesen, ausgeben oder ins Dashboard holen.
- Nichts löschen – was weg soll, nach `_papierkorb/` verschieben.
- Melodien mit falschem Dateinamen nicht raten – fragen. Schema: `NAME_100bpm_Cmin_detroit_babyfaceray-veeze.wav`
