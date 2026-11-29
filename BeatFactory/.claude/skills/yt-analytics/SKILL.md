---
name: yt-analytics
description: Fragen zur Kanal-Performance beantworten („Wie liefen die letzten Videos?“, „Welche Lane/welcher Artist läuft besser?“, „Wann soll ich posten?“, „Wie ist die CTR?“) und den täglichen Sync ausführen.
---
# Kanal-Daten

- Aktualisieren: `python tools/sync.py` (beim allerersten Mal öffnet sich der Browser zur Anmeldung – dem Producer sagen).
- Antworten aus: `python tools/insights.py <summary|videos|groups X|topflop|test|slots|usage|sales> --json`
  (oder in Claude Desktop über den MCP-Server „beatfactory“).
- Impressionen/CTR: kommen aus der YouTube Reporting API (1–2 Tage nach dem ersten Sync, 30 Tage rückwirkend).
  Fehlen sie: Studio-Export importieren (`python tools/import_studio.py reach <datei>`).
- NICHT per API verfügbar: „Wann deine Zuschauer auf YouTube sind“. Upload-Zeiten nur über `insights.py slots` (eigene Slots im Vergleich) beurteilen.
- Regeln: keine Zahlen erfinden; null = „keine Daten“ + Grund. Kleine Stichproben (< 3 Videos) als Tendenz kennzeichnen.
- Für Erklärungen „warum“ den Subagent **analytics** nutzen.
