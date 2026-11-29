# Geplante Aufgaben in Claude (Desktop-App, läuft lokal auf deinem PC)

Einrichten: Claude Desktop → Tab **Code** → **Scheduled** → **New task** → „Only on this computer“ einschalten →
Ordner **BeatFactory** wählen → Zeitplan → Prompt unten reinkopieren. Danach einmal **Run now** klicken und bei der
Rückfrage „always allow“ wählen (sonst hängt die Aufgabe beim nächsten Mal an einer Bestätigung).
Läuft nur, wenn die App offen und der PC wach ist (verpasste Läufe werden einmal nachgeholt).
Die reinen Skripte (Sync, Trend-Daten) laufen zusätzlich über `AUFGABEN_EINRICHTEN.bat` – auch ohne Claude.

## 1. Inbox-Check – täglich 21:30 (das 30-Minuten-Prinzip)
```
Schau in 00_inbox. Wenn dort neue Audiodateien oder Stem-Ordner liegen: führe den Skill neue-beats komplett aus
(arrange, Texte, Shorts, Render, Termine, Prüfer, Prognose). Wenn config.json auto_upload=true ist und der Prüfer alles
freigibt, lade hoch; sonst zeig mir den Plan und warte auf mein „go“. Schick mir am Ende eine Kurznachricht mit
python tools/agent_out.py (Titel, Termine, TikTok/Insta-Captions). Wenn die Inbox leer ist: nichts tun.
```

## 2. Trend-Scout – Mittwoch 18:30
```
Führe den Agent trend-scout aus (Daten sind vom Skript um 18:10 schon aktuell, sonst python tools/trend_scout.py).
Speichere das Fazit und schick mir die Kurznachricht (--notify).
```

## 3. Wochenreport + 3 Briefs – Sonntag 10:30
```
Führe den Skill wochenroutine für Sonntag aus: Agent analytics (Wochenreport) und danach Agent stratege (3 Briefs für
die Woche). Beides speichern und mir als Kurznachricht schicken.
```

## 4. Backtest – 1. Sonntag im Monat, 11:00 (optional)
```
Führe den Agent backtester aus (market.py collect, thumbs.py features, backtest.py, forecast.py evaluate) und lass
danach den Agent skeptiker prüfen. Nur freigegebene Regeln übernehmen, Styleguide-Änderungen nur als Vorschlag an mich.
```
