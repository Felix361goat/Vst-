"""Prüfer – unabhängige Kontrolle vor jedem Upload. Schreibt nichts an Texten, nur das Ergebnis nach meta.json -> "pruefung".

  python tools/pruefer.py          -> alle Beats prüfen, die noch nicht hochgeladen sind
  python tools/pruefer.py NAME     -> nur Beats, deren Ordner NAME enthält
  python tools/pruefer.py --block NAME Grund   -> Upload nach Sichtprüfung sperren (z. B. Pressefoto im Thumbnail)

BLOCK (Upload gesperrt, bis behoben):
  - Styleguide/Spam (meta.problems): verbotene Wörter (ft./feat./official/leak), >2× „Type Beat“, >2 Artists,
    Name nicht GROSS in Anführungszeichen in den ersten 50 Zeichen, 5–12 Tags, max. 3 Hashtags, Keyword-Listen
  - Beschreibung ≥ 60 % gleich wie eine andere (Wort-3-Gramme) -> „inauthentic/repetitive content“
  - Titel fast gleich wie ein bereits hochgeladener (gleicher Beat nochmal?) -> Re-Upload-Gefahr
  - Samples nicht geklärt (meta.samples = "ungeklärt" / Datei-Token _sample) -> Content-ID-Gefahr
  - Thumbnail fehlt, nicht 16:9, < 1280×720 oder > 2 MB
WARN (Hinweis, kein Stopp):
  - Gesicht im Thumbnail erkannt -> nur eigene/lizenzierte Fotos, keine Pressefotos, keine KI-Gesichter echter Personen
  - Cover-Bild schon bei einem anderen Beat benutzt
  - Thumbnail-Text unten rechts (Zeitstempel verdeckt ihn) / mehr als 1 Wort
"""
import datetime as dt
import json
import re
import sys

import bf
from meta import problems

SIM_BLOCK = 0.60
TITLE_SIM_BLOCK = 0.85


def grams(text, n=3):
    words = re.findall(r"[a-zäöüß0-9]+", (text or "").lower())
    return {" ".join(words[i:i + n]) for i in range(max(0, len(words) - n + 1))}


def jaccard(a, b):
    return len(a & b) / len(a | b) if a and b else 0.0


def boilerplate(cfg):
    """Zeilen, die in JEDER Beschreibung stehen dürfen (Links, Lizenz) – zählen nicht zur Ähnlichkeit."""
    L = cfg.get("links", {})
    keep = [v for v in L.values() if v] + [cfg.get("producer_name", "")]
    return keep


def strip_boiler(desc, cfg):
    out = []
    for line in (desc or "").splitlines():
        l = line.lower()
        if any(k and k.lower() in l for k in boilerplate(cfg)):
            continue
        if re.search(r"free for non-?profit|purchase a lease|credit|exclusives|bpm:|key:|^#|prod\.", l):
            continue
        out.append(line)
    return "\n".join(out)


def check_thumbnail(beat_dir, meta):
    block, warn = [], []
    th = beat_dir / ((meta.get("video") or {}).get("thumbnail") or "thumbnail.jpg")
    if not th.exists():
        return ["Thumbnail fehlt (render.py)"], warn
    try:
        from PIL import Image
        img = Image.open(th)
        w, h = img.size
        if w < 1280 or h < 720:
            block.append(f"Thumbnail zu klein ({w}×{h}, mind. 1280×720)")
        if abs(w / h - 16 / 9) > 0.02:
            block.append(f"Thumbnail nicht 16:9 ({w}×{h})")
        if th.stat().st_size > 2_000_000:
            block.append("Thumbnail > 2 MB")
    except Exception as e:
        block.append(f"Thumbnail nicht lesbar: {e}")
        return block, warn
    try:
        import cv2
        import numpy as np
        g = cv2.cvtColor(np.array(img.convert("RGB")), cv2.COLOR_RGB2GRAY)
        if not hasattr(cv2, "CascadeClassifier"):
            raise ImportError("opencv ohne Haar-Kaskaden (Version 5?)")
        casc = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        faces = casc.detectMultiScale(g, 1.1, 6, minSize=(60, 60))
        if len(faces):
            warn.append(f"{len(faces)} Gesicht(er) im Thumbnail – nur eigene oder lizenzierte Fotos. Keine Pressefotos/Paparazzi, "
                        "keine KI-Gesichter echter Artists (Urheberrecht/Likeness).")
    except ImportError:
        warn.append("Gesichtserkennung nicht verfügbar (opencv fehlt) – Thumbnail selbst kurz ansehen.")
    return block, warn


def check(beat_dir, meta, all_beats, cfg):
    block, warn = [], []
    u = meta.get("upload")
    block += problems(u, meta, cfg)
    if u:
        mine = grams(strip_boiler(u.get("description"), cfg))
        for d, m in all_beats:
            if d == beat_dir or not m.get("upload"):
                continue
            sim = jaccard(mine, grams(strip_boiler(m["upload"].get("description"), cfg)))
            if sim >= SIM_BLOCK:
                block.append(f"Beschreibung zu {int(sim * 100)} % gleich wie „{m['name']}“ – eigene Sätze schreiben (repetitive content)")
            if (m.get("youtube") or {}).get("main"):
                ts = jaccard(grams(u.get("title"), 2), grams(m["upload"].get("title"), 2))
                if ts >= TITLE_SIM_BLOCK and m["name"] != meta["name"]:
                    block.append(f"Titel fast gleich wie bereits hochgeladenes „{m['name']}“ (Re-Upload-Gefahr)")
                if m["name"] == meta["name"]:
                    block.append(f"Ein Beat namens „{meta['name']}“ ist schon online – anderer Name oder bewusst?")
            cu = (meta.get("video") or {}).get("cover_used")
            if cu and cu == (m.get("video") or {}).get("cover_used") and not cu.startswith("cover"):
                warn.append(f"Cover „{cu}“ wurde auch bei „{m['name']}“ benutzt")
        tt = (u.get("thumb_text") or "").strip()
        if len(tt.split()) > 1:
            warn.append("Thumbnail-Text: Styleguide = max. 1 Wort")
    s = (meta.get("samples") or "").lower()
    if s.startswith("ungekl") or s == "ja":
        block.append("Sample nicht geklärt – Content-ID-Claims/Strikes möglich. Erst klären (Lizenz/Quelle in meta.json "
                     "\"samples\": \"lizenziert: <Quelle>\") oder Melodie ohne Sample.")
    elif not s:
        warn.append("Samples nicht angegeben – Standard: „keine“. Wenn du ein Sample benutzt hast: _sample in den Dateinamen.")
    tb, tw = check_thumbnail(beat_dir, meta)
    return block + tb, warn + tw


def fingerprint(beat_dir, meta):
    """Hash über Texte + Thumbnail + Video: ändert sich etwas, gilt die alte Freigabe nicht mehr."""
    import hashlib
    h = hashlib.sha256(json.dumps(meta.get("upload") or {}, sort_keys=True, ensure_ascii=False).encode())
    v = meta.get("video") or {}
    for f in (v.get("thumbnail") or "thumbnail.jpg", v.get("main") or ""):
        p = beat_dir / f
        if f and p.is_file():
            h.update(p.read_bytes() if p.stat().st_size < 5_000_000 else f"{p.stat().st_size}:{p.stat().st_mtime_ns}".encode())
    return h.hexdigest()[:16]


def manual_block(name, reason):
    """Vom Prüfer-Agenten nach Sichtprüfung (z. B. Pressefoto im Thumbnail): Upload sperren."""
    for d in sorted((bf.ROOT / "01_beats").glob("*")):
        if d.is_dir() and name.lower().replace(" ", "") in d.name.lower():
            m = bf.read_json(d / "meta.json")
            p = m.get("pruefung") or {"block": [], "warn": []}
            p["block"] = p.get("block", []) + [f"Sichtprüfung: {reason}"]
            p["ok"] = False
            m["pruefung"] = p
            bf.write_json(d / "meta.json", m)
            print(f"STOPP gesetzt: {d.name} – {reason}")
            return
    sys.exit(f"Kein Beat mit „{name}“ gefunden.")


def unblock(name):
    for d in sorted((bf.ROOT / "01_beats").glob("*")):
        if d.is_dir() and name.lower().replace(" ", "") in d.name.lower():
            m = bf.read_json(d / "meta.json")
            p = m.get("pruefung") or {}
            p["block"] = [b for b in p.get("block", []) if not b.startswith("Sichtprüfung:")]
            p["ok"] = False   # neu prüfen lassen
            m["pruefung"] = p
            bf.write_json(d / "meta.json", m)
            print(f"Sichtprüfungs-STOPP entfernt: {d.name} – jetzt python tools/pruefer.py laufen lassen.")
            return
    sys.exit(f"Kein Beat mit „{name}“ gefunden.")


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "--unblock":
        return unblock(sys.argv[2])
    if len(sys.argv) >= 4 and sys.argv[1] == "--block":
        return manual_block(sys.argv[2], " ".join(sys.argv[3:]))
    flt = sys.argv[1].lower() if len(sys.argv) > 1 else ""
    cfg = bf.load_config()
    all_beats = [(d, bf.read_json(d / "meta.json")) for d in sorted((bf.ROOT / "01_beats").glob("*")) if d.is_dir() and (d / "meta.json").exists()]
    bad = 0
    for d, m in all_beats:
        if (m.get("youtube") or {}).get("main") or (flt and flt not in d.name.lower()):
            continue
        block, warn = check(d, m, all_beats, cfg)
        manual = [b for b in (m.get("pruefung") or {}).get("block", []) if b.startswith("Sichtprüfung:")]  # bleibt bis von Hand entfernt
        block = block + manual
        m["pruefung"] = {"ok": not block, "block": block, "warn": warn, "ts": dt.datetime.now().isoformat(timespec="minutes"),
                         "fingerprint": fingerprint(d, m)}
        bf.write_json(d / "meta.json", m)
        print(f"{'OK   ' if not block else 'STOPP'} {d.name}")
        for b in block:
            print(f"   ✗ {b}")
        for w in warn:
            print(f"   ! {w}")
        bad += bool(block)
    if bad:
        sys.exit(1)


if __name__ == "__main__":
    main()
