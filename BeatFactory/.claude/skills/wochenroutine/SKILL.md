---
name: wochenroutine
description: Die geplanten Aufgaben – täglich Analytics-Sync, Mittwoch Trend-Scout, Sonntag Wochenreport + 3 Briefs. Nutzen, wenn eine geplante Aufgabe startet oder der Producer „mach den Wochenreport“ sagt.
---
- **Täglich (Sync):** `python tools/sync.py`. Bei Fehler: Kurznachricht `python tools/agent_out.py report "Sync-Fehler" <datei> --notify` mit dem Fehlertext.
- **Mittwoch (Trend-Scout):** Subagent **trend-scout** → speichert + Nachricht.
- **Sonntag:** `python tools/sync.py` → Subagent **analytics** (Wochenreport, speichert + Nachricht) → Subagent **stratege** (3 Briefs für die Woche, speichert + Nachricht).
Ergebnisse landen im Dashboard (Beat-Fabrik → Übersicht) und im MCP-Server. Nichts hochladen, nichts auf YouTube ändern.
