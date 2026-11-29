# Drum-Sets für Detroit & Emotional – so baust du sie in FL Studio (einmalig, dann wiederverwenden)

Jeder Ordner = ein Set: `drums/<lane>/<NAME>_<BPM>bpm_808<Grundton>/` mit 8-Takt-Loops `hook_kick.wav`, `hook_snare.wav` (oder `clap`), `hook_hats.wav`, `hook_perc.wav`, `hook_808.wav`, optional `verse_…`. Export: ab Takt 1, „Cut remainder“, kein Limiter. Je Set dieselbe 808 in 2–3 Grundtönen (z. B. `_808C` und `_808F`) – dann muss weniger gepitcht werden.
(Quellen: Output, Soundtrap, Splice-Guides, Looperman-Tags – Details in der Recherche. Mit 2–3 Referenz-Tracks gegenchecken.)

## Detroit (Ordner `drums/detroit/`, 85–105 BPM, z. B. `BOUNCE1_95bpm_808C`)
**hook („Detroit bounce“)**
- Kick: 1, das „a“ von 2 (16tel #8), „und“ von 3 – in jedem 2. Takt leicht variieren (versetzte, off-grid Kicks sind typisch)
- Clap/Snare: 2 und 4, dazu ein Ghost-Clap 1/16 vor Schlag 4 in Takt 4 und 8
- Hats: 1/8 mit 1/16-Doppelschlägen, Triolen-Roll auf dem letzten Schlag jedes 2. Takts, 10–20 % Swing
- Perc: Rim/Shaker auf Offbeat-16teln
- 808: folgt dem Grundton, 2–3 Töne, ein paar Slides, landet mit/neben der Kick; Sidechain zur Kick
**verse** (optional eigener Loop): gleiche Kick, Hats gerade 1/8 ohne Rolls (nur Takt 8), Perc aus, 808 längere Töne, 1 Slide pro 4 Takte
**Variante „Scam“ (BabyTron/Sada, eigener Set-Ordner):** dichtere Kicks mit 16tel-Pickups vor 1 und 3, durchgehend 1/16-Hats mit 1/32- und Triolen-Rolls, Clap auf Snare gestackt, 808 kurze 1/8-Noten mit Oktavsprüngen + Slide jeden Takt.

## Emotional / Hoodtrap (Ordner `drums/emotional/`, 140–170 BPM gezählt, z. B. `PAIN1_150bpm_808F`)
**hook**
- Kick: 1 und „und“ von 2, Pickup in Takt 4
- Snare/Clap: auf 3 (Half-Time-Gefühl)
- Hats: 1/8 mit 1/16- und Triolen-Rolls am Taktende, Pitch-Automation
- 808: lang, mit Glides, die der Melodie folgen
**verse (sparsam):** Kick nur auf 1 + 1/16-Pickup, Rim auf 3, Hats 1/8 mit Ghost-Notes (oder die ersten 4 Takte ganz weg), Shaker leise, 808 hält den Grundton, 1 Glide in Takt 8
**Variante Hoodtrap (xaviersobased):** verzerrte 808 + saubere Sub darunter, Clap auf 3 mit Snare-Varianten auf halben Schlägen, schnelle 1/16-Hats mit 1/24-Rolls, Open-Hat auf „und“ von 4.

## Mix-Ziele (macht der Arranger zum Teil automatisch)
- 808-Sub 0–2 dB unter dem Kick-Transienten, 808 auf die Kick sidechainen, Drums trocken
- Master: −9 LUFS, −1 dBTP (YouTube regelt eh auf −14, aber so hält der Beat beim Import in DAWs mit)
- Intro-Melodie low-pass ~1,1 kHz (automatisch), vor jeder Hook 1 Schlag Drums raus (automatisch)

## Was du pro Beat exportierst (30-Minuten-Workflow)
Pflicht: **melodie.wav** (8 oder 16 Takte, ab Takt 1). Optional: **counter.wav** (Antwort-Melodie: Bell/Flöte/Pluck/Gitarre, viele Pausen), **pad.wav** (Fläche – geht schnell: Melodie resamplen, Reverb/Reverse), **vox.wav** (1–2-Takt-Chops/Shouts). Alle gleich lang, peak ca. −6 dB.
In einen Ordner `00_inbox/BEATNAME/` legen – oder nur eine Datei `00_inbox/BEATNAME.wav`. BPM/Key im Namen sind optional (werden sonst erkannt).
**Samples:** keine Stücke aus fremden Songs. Sicher: eigene „Fake-Samples“ (eigene Soul-Akkorde spielen, −2 bis −4 Halbtöne pitchen, Tape/Vinyl-FX, choppen) oder lizenzierte Loops (Splice). Wenn doch ein Sample drin ist: `_sample` an den Namen hängen – dann prüft der Prüfer.
