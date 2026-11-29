"""BeatFactory – gemeinsame Hilfsfunktionen (Audio laden/speichern, Config, Namen parsen)."""
import json, os, re, shutil, subprocess, sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent

# Windows-Aufgabenplanung startet Python ohne UTF-8-Konsole -> Sonderzeichen (✗, „…“) dürfen nie einen Lauf abbrechen
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
SR = 44100

NOTES = {"C": 0, "C#": 1, "DB": 1, "D": 2, "D#": 3, "EB": 3, "E": 4, "F": 5, "F#": 6,
         "GB": 6, "G": 7, "G#": 8, "AB": 8, "A": 9, "A#": 10, "BB": 10, "B": 11}


def load_config():
    with open(ROOT / "config.json", encoding="utf-8") as f:
        return json.load(f)


def ffmpeg_bin():
    exe = shutil.which("ffmpeg")
    if not exe:
        sys.exit("FEHLER: ffmpeg nicht gefunden. Installiere es mit:  winget install Gyan.FFmpeg  (dann Terminal neu starten)")
    return exe


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError("ffmpeg-Fehler:\n" + r.stderr[-2000:])
    return r


_FILTERS = None


def has_filter(name):
    global _FILTERS
    if _FILTERS is None:
        _FILTERS = subprocess.run([ffmpeg_bin(), "-hide_banner", "-filters"], capture_output=True,
                                  text=True, errors="replace").stdout
    return re.search(r"\s" + re.escape(name) + r"\s", _FILTERS) is not None


def load_audio(path, af=None):
    """Lädt beliebige Audiodatei als float32 Stereo-Array (n, 2) mit 44.1 kHz."""
    cmd = [ffmpeg_bin(), "-v", "error", "-i", str(path)]
    if af:
        cmd += ["-af", af]
    cmd += ["-f", "f32le", "-ac", "2", "-ar", str(SR), "-"]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"Konnte {path} nicht laden: {r.stderr.decode(errors='replace')[-500:]}")
    return np.frombuffer(r.stdout, dtype=np.float32).reshape(-1, 2).copy()


def save_audio(arr, path, af=None, codec_args=None):
    """Speichert float32-Array über ffmpeg (optional mit Filterkette, z. B. Limiter)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [ffmpeg_bin(), "-v", "error", "-y", "-f", "f32le", "-ac", "2", "-ar", str(SR), "-i", "-"]
    if af:
        cmd += ["-af", af]
    if codec_args:
        cmd += codec_args
    elif path.suffix.lower() == ".wav":
        cmd += ["-c:a", "pcm_s24le", "-ar", str(SR)]
    elif path.suffix.lower() == ".mp3":
        cmd += ["-c:a", "libmp3lame", "-b:a", "320k", "-ar", str(SR)]
    cmd.append(str(path))
    r = subprocess.run(cmd, input=np.ascontiguousarray(arr, dtype=np.float32).tobytes(), capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"Konnte {path} nicht speichern: {r.stderr.decode(errors='replace')[-800:]}")


def parse_key(s):
    """'Cmin', 'F#m', 'Ebmaj', 'A' -> (root_semitone, 'min'|'maj', schöner Name)."""
    m = re.fullmatch(r"([A-Ga-g])([#b]?)(min|m|moll|maj|dur)?", s.strip())
    if not m:
        return None
    root =m.group(1).upper() + ("#" if m.group(2) == "#" else ("B" if m.group(2) == "b" else ""))
    mode = "min" if (m.group(3) or "maj") in ("min", "m", "moll") else "maj"
    pretty = m.group(1).upper() + m.group(2) + (" Min" if mode == "min" else " Maj")
    return NOTES[root], mode, pretty


def parse_melody_name(stem):
    """NAME_104bpm_Cmin_afroswing[_jhus-nemzzz][_B]  ->  dict"""
    parts = stem.split("_")
    info = {"name": None, "bpm": None, "key": None, "genre": None, "artists": [], "variant": "A"}
    rest = []
    parts = [p for p in parts if p.lower() not in ("sample", "smp")]  # Sample-Kennzeichen, kein Teil des Namens
    for p in parts:
        pl = p.lower()
        if re.fullmatch(r"\d{2,3}(\.\d+)?bpm", pl):
            info["bpm"] = float(pl[:-3])
        elif info["key"] is None and info["bpm"] is not None and parse_key(p):
            info["key"] = p
        else:
            rest.append(p)
    if not rest or info["bpm"] is None or info["key"] is None:
        raise ValueError(f"Dateiname '{stem}' passt nicht. Beispiel: LOCKEDIN_104bpm_Cmin_afroswing.wav")
    info["name"] = rest[0].replace("-", " ").upper()
    if len(rest) > 1:
        info["genre"] = rest[1].lower()
    if len(rest) > 2:
        info["artists"] = [a for a in rest[2].split("-") if a]
    return info


def parse_loose(stem):
    """Toleranter Parser: nimmt, was im Namen steht – fehlende Werte bleiben None (werden dann erkannt/gewählt).
    Erlaubt z. B.  LOCKED.wav  |  LOCKED_Cmin.wav  |  LOCKED 100bpm.wav  |  NAME_100bpm_Cmin_detroit_veeze.wav"""
    import re as _re
    parts = [p for p in _re.split(r"[_\s]+", stem) if p]
    info = {"name": None, "bpm": None, "key": None, "genre": None, "artists": [], "variant": "A", "sample": False}
    rest = []
    for p in parts:
        pl = p.lower()
        m = _re.fullmatch(r"(\d{2,3}(?:\.\d+)?)bpm|bpm(\d{2,3})", pl)
        if m:
            info["bpm"] = float(m.group(1) or m.group(2))
        elif pl in ("sample", "smp"):
            info["sample"] = True
        elif info["key"] is None and rest and parse_key(p) and len(p) >= 2:
            info["key"] = p
        else:
            rest.append(p)
    if rest:
        info["name"] = rest[0].replace("-", " ").upper()
    genres = {d.name.lower() for d in (ROOT / "drums").glob("*") if d.is_dir()}
    for p in rest[1:]:
        if p.lower() in genres and not info["genre"]:
            info["genre"] = p.lower()
        elif info["genre"] and not info["artists"]:
            info["artists"] = [a for a in p.split("-") if a]
    return info


def slug(s):
    return re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-").lower()


def read_json(p, default=None):
    p = Path(p)
    if not p.exists():
        return default
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def write_json(p, data):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def free_path(target):
    """Zielpfad, der nichts überschreibt: datei.wav -> datei_2.wav -> datei_3.wav …"""
    target = Path(target)
    if not target.exists():
        return target
    i = 2
    while True:
        cand = target.with_name(f"{target.stem}_{i}{target.suffix}")
        if not cand.exists():
            return cand
        i += 1
