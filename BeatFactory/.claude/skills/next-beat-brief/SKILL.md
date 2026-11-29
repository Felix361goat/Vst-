---
name: next-beat-brief
description: Antwort auf „Was soll ich als Nächstes machen?“ / „Welchen Beat soll ich bauen?“ – immer 3 konkrete, datenbasierte Briefs (Artist, BPM, Key, Vibe, Drum-Set, Melodie-Idee, Begründung mit Zahlen, Upload-Slot).
---
Delegiere an den Subagent **stratege** (er nutzt `python tools/brief.py --json`, insights und den Trend-Scout).
Wenn der letzte Trend-Scan älter als 7 Tage ist, vorher Subagent **trend-scout** laufen lassen (kostet ~12 API-Suchen von ~100/Tag).
Ausgabe an den Producer: 3 Briefs, je 4–6 Zeilen, plus den fertigen Dateinamen für 00_inbox. Keine erfundenen Zahlen.
