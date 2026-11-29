---
name: neue-beats
description: Komplette Routine, wenn der Producer „neue Beats“, „mach die Beats fertig“ oder Ähnliches sagt – von den Melodien in 00_inbox bis zum Upload-Plan, den er bestätigt.
---
# Neue Beats – Ablauf

1. `python tools/arrange.py` – Warnungen (808 stark gepitcht, Länge passt nicht, kein Drum-Set, Sample) weitergeben.
   Melodien mit falschem Dateinamen NICHT raten – nachfragen. Schema: `NAME_100bpm_Cmin_detroit_babyfaceray-veeze.wav` (`_sample` anhängen, wenn ein Sample drin ist).
2. Subagent **seo-texter**: Titel, Beschreibung, Tags, thumb_text, vibe für jeden neuen Beat → `python tools/meta.py check` bis alles OK.
3. Subagent **shorts**: short_title, short_captions (youtube/tiktok/instagram), short_start_sec.
4. `python tools/render.py` – danach 1–2 Thumbnails mit Read ansehen (nichts kaputt? Text lesbar?).
5. `python tools/schedule.py` – Termine (US-Abend-Slots aus config.json).
6. Subagent **pruefer** (unabhängig – hat nichts geschrieben): `python tools/pruefer.py` + Sichtprüfung. Alles mit STOPP zurück an Schritt 2/4.
7. `python tools/upload.py` (Trockenlauf) → dem Producer den Plan als kurze Liste zeigen:
   Titel · Termin (Wiener Zeit) · Short-Termin · Prüfer OK.
8. **Erst wenn er „ja/passt/go“ sagt:** `python tools/upload.py --go`. NIE ohne sein OK.
9. Danach: TikTok- und Insta-Caption pro Beat zum Kopieren in Buffer ausgeben + Erinnerung:
   Video zur Lane-Playlist hinzufügen (Detroit / Emotional) und Thumbnail-A/B-Test („Testen & vergleichen“) starten – das darf das Tool absichtlich nicht selbst.
