# Thumbnails – was funktioniert und wie die Pipeline es nachbaut

## 1. Was die Top-Videos machen (Recherche 29.11.2026, 69 Thumbnails, nach Views sortiert)
| | Detroit (36) | Emotional (33) |
|---|---|---|
| EIN Bild (quadratisch/hochkant) mittig auf Schwarz | 25 | 30 |
| **kein Text** auf dem Bild | 30 | 31 |
| Handy-/Insta-Look, Blitz, kaum Farbkorrektur | ~22 | – |
| Schwarz-Weiß mit Korn | einige (645k) | 8 (darunter 1,5M + 939k) |
| Flex-Props: Ketten ~15, Geld 7, Luxusauto 8 | ✔ | Geld als „trauriges“ Motiv 4 |
| Gesicht versteckt / Person von hinten / Geste | – | 9 |
| zufälliges Meme-/Cartoon-Bild statt Artist | 10 | xaviersobased-Lane: 7/10 |
| große, designte Text-Templates | nur 15–42k Views | 2 |

**Fazit:** Keine aufwändigen Templates. Ein Foto, das wie aus Insta/Handy aussieht, mit EINEM starken Motiv.
Der Titel macht die Keyword-Arbeit, das Bild macht die Stimmung.
Hinweis: Views hängen auch an der Kanalgröße. Das sind Richtungen, keine Gesetze. Deshalb testen wir jeden Beat mit A/B/C.

## 2. Was wir NICHT kopieren (Rechtliches)
Die meisten Top-Kanäle nehmen Insta-/Pressefotos der Artists. Das ist fremdes Urheberrecht + Recht am eigenen Bild (§78 UrhG).
Folgen: Entfernungs-Anträge, Strikes, Abmahnungen (Getty & Co. suchen aktiv). Gleiches gilt für Screenshots aus Musikvideos, Filmen, Anime.
Wir kopieren das **Muster** (Format, Look, Motiv-Art), nie das Bild.

## 3. Woher die Bilder kommen (alles gratis)
1. **Eigene Handyfotos** (rechtlich am saubersten): Nachts mit Blitz. Geld auf dem Autositz, Becher im Getränkehalter, Uhr am Lenkrad,
   SUV an der Tankstelle, Freund im Hoodie von hinten vor einem Rollladen. Wien als Detroit-Ersatz: Gürtel-Unterführungen,
   Simmeringer Gasometer, Industriegebiet Kagran, Westbahnhof-Gleise, Prater im Nebel. Nach Regen = Spiegelungen.
   → nach `covers/pool/detroit/` bzw. `covers/pool/emotional/` (quadratisch ist ideal).
2. **Stock-Fotos automatisch**: `python tools/bilder.py detroit 10`. Holt von Pexels → Unsplash → Pixabay.
   Kommerziell erlaubt, keine Namensnennung nötig. Personen-Tags und Gesichter werden aussortiert. Pro Bild liegt eine .json mit Fotograf und Lizenz daneben.
   Gratis-Keys: pexels.com/api, unsplash.com/developers, pixabay.com/api/docs. Speichern in `secrets/bilder.json`:
   `{"pexels": "…", "unsplash": "…", "pixabay": "…"}` (einer reicht).
3. **KI automatisch**: `python tools/thumbgen.py NAME` (Cloudflare, gratis, keine Personen).
4. **ChatGPT per Hand** (beste Fotoqualität): `python tools/thumbstudio.py prompt NAME`, Prompt in ChatGPT einfügen, Bild als
   `cover.jpg` in den Beat-Ordner. Bing Image Creator NICHT verwenden (nur nicht-kommerziell erlaubt).

## 4. Die Rezepte (tools/thumbstudio.py)
| Look | Lane | Was passiert |
|---|---|---|
| `phone_flash` (Detroit-Standard) | Detroit | Schwarz leicht gecrusht, minimal kühl, etwas weich, feines Korn |
| `bw_grain` (Emotional-Standard) | beide | Schwarz-Weiß, harter Kontrast, gecrushte Schatten, kräftiges Korn |
| `warm_lowkey` | Emotional | fast schwarz, warmes Amber, Vignette |
| `dark_cinematic`, `teal_orange`, `duotone_*`, `mono_accent_red` | Test | Film-Looks, nur Rot bleibt farbig usw. |
| `purple_haze`, `lowres_online` | Emotional/Jerk | Lila Dunst + Glow, absichtlich pixelig + Scanlines |

Layouts: `square` (Standard: 720×720 mittig auf Schwarz), `corner` (Vollbild + 1 Wort oben links + Lane-Rahmen), `center`, `polaroid`, `split`.
Schriften (alle frei, OFL/Apache, in `fonts/`): Archivo Black (Standard, breit/fett), Pirata One (Detroit-Gotik), Caveat Brush (Herzschmerz), Anton, Permanent Marker, VT323 …

## 5. Testen & vergleichen (YouTube Studio)
- Jeder Beat bekommt `thumbnail_A/B/C.jpg`. A wird hochgeladen. Im Studio: Video → „Testen & vergleichen“ → B und C dazu. Das Dashboard erinnert dich.
- B und C ändern genau EINE Sache, der Reihe nach: Look → Layout → Text → Akzentfarbe → Schrift.
- Nach dem Test (ein paar Tage bis 2 Wochen): `python tools/thumbstudio.py result NAME B` (oder A/C/gleich).
- Gewinnt dieselbe Variante 2× in einer Lane, wird sie automatisch der neue Standard. So wird der Look mit DEINEN Daten besser.
