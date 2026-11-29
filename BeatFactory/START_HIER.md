# BeatFactory – Start hier

Du machst Melodien. Alles andere läuft: Drums, Arrangement, Master, Titel/Texte, Thumbnail, Video, Short, Termin,
Prüfung, Upload, Analyse, Trend-Scout, nächste Beat-Ideen.

---

## Was du jeden Tag tust (wenn du Zeit hast – 30 Minuten reichen)
1. Melodie in FL bauen (8 oder 16 Takte). Optional: Counter-Melodie, Pad, Vocal-Chop als eigene Spuren.
2. Exportieren nach `00_inbox/`:
   - nur eine Datei: `00_inbox/MIDNIGHT.wav` – fertig, BPM/Key werden erkannt
   - oder mehrere Spuren: `00_inbox/MIDNIGHT/melodie.wav`, `counter.wav`, `pad.wav`, `vox.wav`
   - mit Sample drin? `_sample` an den Namen hängen (z. B. `MIDNIGHT_sample.wav`)
3. Fertig. Abends um 21:30 macht Claude den Rest und schickt dir den Plan aufs Handy. Du antwortest in Claude mit **„go“**.
   (Oder sofort: in Claude „neue Beats“ schreiben.)
   Willst du gar nicht mehr bestätigen? In `config.json` `"auto_upload": true` setzen – dann lädt es nach bestandener Prüfung selbst hoch (privat mit Termin, du kannst in YouTube Studio noch eingreifen).
4. Nach dem Upload (2 Minuten, darf das Tool absichtlich nicht): Video zur Lane-Playlist hinzufügen, ggf. Thumbnail-Test („Testen & vergleichen“) starten, Short-Captions in Buffer kopieren. Die Liste steht im Dashboard unter Beat-Fabrik → To-dos.

## Reden statt tippen (Sprach-Assistent)
Nach „Claude verbinden“ (Einrichtung, Schritt 4) kannst du in Claude Desktop einfach sprechen: Mikrofon-Knopf oder **Win + H**.
- „Was steht heute an?“
- „Erinner mich Freitag um 18 Uhr, die Drum-Sets zu bauen.“ → landet unter **Aufgaben**
- „Trag ein: Samstag 14 Uhr Dreh mit Yung X in Mödling.“ → **Drehs**
- „Plan für Mittwoch einen YouTube-Beat LOCKED.“ → **Content-Plan**
- „Pizzeria Roma hat geantwortet, nächste Woche nachfassen.“ → **Leads**
- „Hab LOCKED als MP3-Lease für 30 Euro verkauft.“ → **Verkäufe**
- „Wie liefen meine letzten Videos?“ / „Was soll ich als Nächstes bauen?“

## Was du jede Woche tust
- Sonntag: Kurznachricht mit Wochenreport + 3 Beat-Ideen lesen (Artist, BPM, Key, Drum-Set, Melodie-Idee, Dateiname). Die nächste Woche einfach danach bauen.
- Einmal im Monat: 20–30 neue Bilder nach `covers/pool/` (oder `python tools/thumbgen.py pool 10 detroit`), neue Drum-Sets wenn Lust.

Jederzeit in Claude fragen: „Was soll ich als Nächstes machen?“, „Wie liefen die letzten Videos?“, „Welche Artists laufen gerade?“

---

## Einmal einrichten (ca. 45 Minuten, alles gratis)
**Am einfachsten:** Dashboard öffnen → **Einrichtung**. Dort sind alle Schritte mit Häkchen und Knöpfen. Die Liste hier unten ist dasselbe zum Nachlesen.

1. **setup.bat** doppelklicken (Python, ffmpeg, Pakete).
2. **config.json** ausfüllen: `producer_name`, `links` (BeatStars, Mail, Instagram, YouTube-Kanal-Link, MailerLite-Formular unter `free_beat_signup`).
3. **Voice-Tag** als `tags/voicetag.wav`, ein paar **Bilder** in `covers/pool/`.
4. **Drum-Sets** für `drums/detroit/` und `drums/emotional/` bauen – Anleitung: `docs/DRUM_SETS_DETROIT_EMOTIONAL.md`.
5. **YouTube verbinden** (Google Cloud, gratis):
   - console.cloud.google.com → Projekt (z. B. „BeatFactory“) → APIs & Dienste → Bibliothek → **aktivieren:**
     „YouTube Data API v3“, „YouTube Analytics API“, „YouTube Reporting API“
   - OAuth-Zustimmungsbildschirm: Extern, App-Name + Mail, dich als Testnutzer → danach **„In Produktion“** (sonst musst du dich jede Woche neu anmelden; die Warnung „nicht verifiziert“ ist ok, nur du nutzt die App)
   - Anmeldedaten → OAuth-Client-ID → **Desktop-App** → JSON herunterladen → als `secrets/client_secret.json` speichern
   - **SYNC.bat** doppelklicken → Browser öffnet sich → mit dem YouTube-Konto anmelden. Berechtigungen: nur Analytics lesen, Kanal lesen, Hochladen – nichts löschen oder ändern.
   - Kanal per Telefon verifizieren (youtube.com/verify), sonst gehen keine eigenen Thumbnails.
   - Impressionen/CTR kommen 1–2 Tage nach dem ersten Sync (30 Tage rückwirkend).
6. **Claude mit deinen Kanal-Daten verbinden:** `EINRICHTEN_CLAUDE_VERBINDUNG.bat` → Claude Desktop neu starten. Danach kannst du in jedem Chat nach deinen Zahlen fragen.
7. **Automatik:** `AUFGABEN_EINRICHTEN.bat` (Sync täglich, Trends Mittwoch, Briefs Sonntag) + die 3–4 Claude-Aufgaben aus `docs/GEPLANTE_AUFGABEN_CLAUDE.md`.
8. **Handy-Nachrichten:** App **ntfy** installieren, ein langes zufälliges Thema abonnieren (z. B. `bf-x7k2p9q4m`), in `config.json` → `notify.ntfy_topic` eintragen.
9. Optional **KI-Hintergründe** für Thumbnails: kostenloses Cloudflare-Konto → Workers AI → API-Token → `secrets/cloudflare.json` mit `{"account_id": "…", "api_token": "…"}`.
10. **Dashboard** (Beat-Fabrik, Leads, Rechnungen …): `beat-dashboard/start.bat`.

## Testphase starten (8 Wochen Detroit vs. Emotional)
In YouTube Studio zwei Playlists anlegen: „Detroit Type Beats“ und „Emotional / Hoodtrap Type Beats“.
In `config.json` → `test_phase.start` das Startdatum eintragen. Die Regel steht fest (höchster Median aus Impressionen × CTR
+ 100 pro Verkauf, mind. 6 Uploads pro Lane) und wird nicht nachträglich geändert. Stand: Dashboard → Beat-Fabrik → Testphase.

## Ehrlich gesagt
Das System macht Titel, Thumbnails, Timing und Artist-Wahl messbar besser und lernt mit jedem Upload (Vorhersage-Log, Backtest).
Garantieren kann es keine Views – die Qualität des Beats ist der größte Faktor, und den kannst nur du liefern.
