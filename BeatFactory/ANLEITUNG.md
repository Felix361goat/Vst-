> **Neu:** Lies zuerst **START_HIER.md** (30-Minuten-Ablauf, YouTube-Analytics, Automatik). Diese Datei beschreibt die Grundlagen der Pipeline.

# BeatFactory – Anleitung

Du machst die Melodie. Der Rest läuft automatisch: Drums dazu, Arrangement, Master, Video, Short, Thumbnail, Titel und Beschreibung, Termin und Upload.

---

## 1. Einmal einrichten (ca. 20 Min.)

1. Leg den Ordner `BeatFactory` hin, wo du willst, z. B. `Musik\BeatFactory`.
2. Doppelklick auf **`setup.bat`**. Das Skript installiert Python, ffmpeg und alles andere, was gebraucht wird.
   Wenn es dich darum bittet: Fenster schließen und `setup.bat` nochmal starten.
3. Öffne **`config.json`** mit Editor oder VS Code und trag ein:
   - deinen Producer-Namen
   - deinen BeatStars-Link
   - deine Mail und deinen Insta-Link
4. Leg deinen **Voice-Tag** als `tags/voicetag.wav` ab. Er kommt nur in die YouTube- und Vorhör-Version, nicht in die WAV zum Verkaufen.
5. Leg ein paar **Bilder** in `covers/pool/` (siehe Punkt 4).

---

## 2. Deine Drum-Sets (einmal aufbauen, dann immer wieder benutzen)

So sieht die Ordnerstruktur aus:
```
drums/
  afroswing/
    BOUNCE1_104bpm_808C/
      hook_kick.wav   hook_snare.wav   hook_hats.wav   hook_perc.wav   hook_808.wav
      verse_kick.wav  verse_hats.wav   verse_808.wav           (optional)
      intro_hats.wav                                           (optional)
      bridge_perc.wav                                          (optional)
  ukrap/
    COLD1_140bpm_808G/
      ...
```
- **Ordnername:** `NAME_BPMbpm_808GRUNDTON`. Am Grundton der 808 erkennt das Skript, wie weit es pitchen muss.
- **Dateiname:** `TEIL_STEM.wav`.
  - Mögliche Teile: `intro`, `hook`, `verse`, `bridge`, `outro`.
  - Mögliche Stems: `kick`, `snare`, `clap`, `hats`, `perc`, `808`, `bass`, `fx`.
- **Pflicht ist nur `hook_…`.** Fehlende Teile baut das Skript daraus selbst:
  - Intro: nur Melodie, gefiltert.
  - Bridge: nur Hats und Perc.
  - Verse: Hook-Drums, Melodie etwas leiser.
- **Export aus FL Studio:**
  - Jeden Loop genau 8 Takte lang (oder 4), ab Takt 1.
  - „Leave remainder“ auf **Cut remainder** stellen, damit kein Hall-Rest dranhängt.
  - Stems mit „Split mixer tracks“ exportieren.
  - Kein Limiter auf den Stems.
- **Tipp gegen matschige 808:** Mach dieselbe 808 in 2–3 Grundtönen, zum Beispiel ein Set mit `808C` und eins mit `808F`. Das Skript nimmt dann automatisch das Set, das am wenigsten gepitcht werden muss.
- Das Skript wechselt die Sets durch, damit nicht jeder Beat gleich klingt. Je mehr Sets du hast, desto besser.

---

## 3. Deine Melodien

Leg die Melodie als WAV in **`00_inbox/`**. Den Dateinamen baust du so:
```
NAME_104bpm_Cmin_afroswing_jhus-nemzzz.wav
 │      │     │      │          └ Artists (optional, mit - getrennt)
 │      │     │      └ Genre = Ordnername in drums/
 │      │     └ Key: Cmin, F#min, Ebmaj …
 │      └ BPM
 └ Beat-Name
```
- Exportiere die Melodie als Loop von 4, 8 oder 16 Takten, ab Takt 1. Das Skript wiederholt sie dann über den ganzen Beat.
- Mach die Melodien im selben Tempo wie deine Drum-Sets, zum Beispiel 104 oder 140. Wenn das Tempo nicht passt, wird gestretcht, und das kostet Qualität.
- Arrangement-Vorlagen stehen in `config.json` unter `templates`:
  - `standard` (ca. 3 Min.)
  - `kurz`
  - `lang`

  Du kannst sie selbst ändern.

---

## 4. Bilder und Thumbnails

Das Skript sucht das Bild für einen Beat in dieser Reihenfolge:
1. `cover.jpg` im Ordner des Beats
2. `covers/BEATNAME.jpg`
3. das nächste noch nicht benutzte Bild aus `covers/pool/`

Füll den Pool am besten einmal im Monat mit 20–30 Bildern.

**Wichtig:** Fotos von Artists gehören meistens dem Fotografen. Agenturen melden das, und bei 3 Copyright-Strikes ist dein Kanal weg. Sicherer sind:
- eigene Fotos (Wien bei Nacht, Studio, Leute aus deinem Umfeld mit deren Erlaubnis)
- Stimmungsbilder von Unsplash
- KI-Hintergründe ohne Gesichter

---

## 5. YouTube-Upload einrichten (einmal, ca. 15 Min.)

1. Geh auf https://console.cloud.google.com und leg ein **neues Projekt** an, z. B. „BeatFactory“.
2. Unter **APIs & Dienste → Bibliothek** aktivieren: „YouTube Data API v3“, „YouTube Analytics API“, „YouTube Reporting API“.
3. Unter **OAuth-Zustimmungsbildschirm**:
   - „Extern“ auswählen.
   - App-Name und deine Mail eintragen.
   - Dich selbst als **Testnutzer** hinzufügen.
   - Danach auf **„Veröffentlichen / In Produktion“** stellen. Sonst musst du dich jede Woche neu anmelden.
   - Die Warnung „App nicht verifiziert“ ist okay, weil die App nur du benutzt.
4. Unter **Anmeldedaten → Anmeldedaten erstellen → OAuth-Client-ID → Desktop-App** die JSON herunterladen. Benenne sie in `client_secret.json` um und leg sie in den Ordner `secrets/`.
5. Beim ersten Upload öffnet sich der Browser. Melde dich dort mit deinem YouTube-Account an.
6. **Verifizier deinen Kanal per Telefon** (youtube.com/verify). Ohne das gehen keine eigenen Thumbnails.

Das Skript bekommt **nur drei Rechte**: Analytics lesen, Kanal lesen, Hochladen. Löschen oder ändern kann es nichts. Videos werden privat hochgeladen und gehen zum geplanten Termin automatisch online.
**Gib den Ordner `secrets/` niemals weiter.**

---

## 6. Deine Routine

### Mit Claude (empfohlen)
Öffne den BeatFactory-Ordner in **Claude Code** oder in der Claude-Desktop-App mit „Ordner hinzufügen“ und schreib:
> „neue Beats“

Claude macht dann alles der Reihe nach:
1. Beats bauen
2. Titel und Beschreibungen schreiben, nach deinem Styleguide und für jeden Beat anders
3. Videos rendern
4. Termine planen
5. Dir den Plan zeigen

Erst wenn du „passt“ sagst, wird hochgeladen. Die Regeln dafür stehen in `CLAUDE.md`.

### Ohne Claude (Notfall)
Doppelklick in dieser Reihenfolge:

| Datei | Was passiert |
|---|---|
| `1_BEATS_BAUEN.bat` | Melodien + Drums → fertige Beats |
| `2_VIDEOS_RENDERN.bat` | Thumbnail, Video, Short |
| `3_PLANEN_UND_HOCHLADEN.bat` | Termine + Upload (fragt vorher nach) |
| `ALLES_AUTOMATISCH_OHNE_CLAUDE.bat` | alles auf einmal. Die Texte kommen dann aus einer Vorlage und sind weniger gut |

### Shorts für TikTok und Insta
Die Shorts für YouTube werden automatisch hochgeladen, 2 Stunden nach dem Hauptvideo.
Für TikTok und Instagram ziehst du die `…_SHORT.mp4` in **Buffer** (gratis für 3 Kanäle) und kopierst die Caption rein, die Claude dir gibt.
Bei TikTok und Insta brauchst du dafür ein Business- oder Creator-Konto.

---

## 7. Wenn was nicht klappt

| Problem | Lösung |
|---|---|
| „ffmpeg nicht gefunden“ | `setup.bat` nochmal ausführen und danach den PC neu starten |
| „Dateiname passt nicht“ | Schema aus Punkt 3 prüfen, z. B. `bpm` klein und ohne Leerzeichen |
| 808 klingt matschig | 808 in mehr Grundtönen exportieren (siehe Punkt 2) |
| Loop „passt nicht auf Takte“ | Export genau ab Takt 1 und mit Cut remainder |
| Thumbnail wird nicht gesetzt | Kanal per Telefon verifizieren |
| „Tageslimit erreicht“ | Morgen nochmal starten. Der Rest bleibt geplant |

Die Ausgabe pro Beat landet in `01_beats/DATUM_NAME/`:
- **WAV/MP3 ohne Tag:** zum Verkaufen
- **_TAGGED:** fürs Vorhören
- **_YOUTUBE.mp4** und **_SHORT.mp4**
- **thumbnail.jpg**
- **meta.json:** alle Infos
