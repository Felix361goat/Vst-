"""Schritt 1: Melodien aus 00_inbox + deine Drum-Sets -> fertig arrangierter, gemasterter Beat.

Aufruf:  python tools/arrange.py            (alle Melodien im Inbox-Ordner)
         python tools/arrange.py --template kurz --set BOUNCE1
"""
import argparse, datetime, random, re, shutil, subprocess
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

import bf

AUDIO_EXT = {".wav", ".mp3", ".flac", ".aif", ".aiff"}
STEM_ALIASES = {"kick": "kick", "kicks": "kick", "bd": "kick", "snare": "snare", "snr": "snare", "clap": "clap",
                "clp": "clap", "hats": "hats", "hat": "hats", "hihat": "hats", "hh": "hats", "openhat": "hats",
                "perc": "perc", "percs": "perc", "shaker": "perc", "808": "808", "bass": "bass", "sub": "808",
                "fx": "fx", "riser": "fx"}
PITCHED = {"808", "bass"}


# ---------------------------------------------------------------- Drum-Sets
def scan_drumsets():
    sets = []
    for genre_dir in sorted((bf.ROOT / "drums").glob("*")):
        if not genre_dir.is_dir():
            continue
        for d in sorted(genre_dir.glob("*")):
            if not d.is_dir():
                continue
            m_bpm = re.search(r"(\d{2,3}(?:\.\d+)?)bpm", d.name.lower())
            m_808 = re.search(r"808([A-Ga-g][#b]?)", d.name)
            override = bf.read_json(d / "set.json", {})
            bpm = override.get("bpm") or (float(m_bpm.group(1)) if m_bpm else None)
            root = override.get("808_root") or (m_808.group(1) if m_808 else None)
            if bpm is None:
                print(f"  ! Drum-Set {d.name} übersprungen: kein BPM im Ordnernamen (z. B. BOUNCE1_104bpm_808C)")
                continue
            files = {}
            for f in d.iterdir():
                if f.suffix.lower() not in AUDIO_EXT:
                    continue
                parts = f.stem.lower().split("_", 1)
                if len(parts) != 2:
                    continue
                section, stem = parts
                stem = STEM_ALIASES.get(re.sub(r"\d+$", "", stem), "other")
                files.setdefault(section, []).append((stem, f))
            if not files:
                continue
            sets.append({"name": d.name.split("_")[0], "folder": d, "genre": genre_dir.name.lower(), "bpm": float(bpm),
                         "root": bf.parse_key(root)[0] if root and bf.parse_key(root) else None, "files": files})
    return sets


def choose_set(sets, genre, bpm, usage, forced=None):
    if forced:
        c = [s for s in sets if s["name"].lower() == forced.lower()]
        if not c:
            raise SystemExit(f"Drum-Set '{forced}' nicht gefunden.")
        return c[0]
    pool = [s for s in sets if genre and s["genre"] == genre] or sets
    if not pool:
        raise SystemExit("Keine Drum-Sets gefunden. Leg sie in drums/<genre>/<NAME>_<bpm>bpm_808<Note>/ ab (siehe ANLEITUNG).")
    exact = [s for s in pool if abs(s["bpm"] - bpm) < 0.01]
    close = [s for s in pool if abs(s["bpm"] / bpm - 1) <= 0.08]
    pool = exact or close or sorted(pool, key=lambda s: abs(s["bpm"] - bpm))[:1]
    low = min(usage.get(s["name"], 0) for s in pool)
    return random.choice([s for s in pool if usage.get(s["name"], 0) == low])


# ---------------------------------------------------------------- Audio-Helfer
def semitone_shift(melody_root, set_root):
    if melody_root is None or set_root is None:
        return 0
    d = (melody_root - set_root) % 12
    return d - 12 if d > 5 else d


def load_stem(path, tempo_ratio, semis, cache):
    key = (str(path), round(tempo_ratio, 5), semis)
    if key in cache:
        return cache[key]
    af = []
    if abs(tempo_ratio - 1) > 1e-4:
        af.append(f"atempo={tempo_ratio:.6f}")
    if semis:
        r = 2 ** (semis / 12)
        if bf.has_filter("rubberband"):
            af.append(f"rubberband=pitch={r:.6f}")
        else:
            af.append(f"asetrate={bf.SR * r:.3f},aresample={bf.SR},atempo={1 / r:.6f}")
    a = bf.load_audio(path, ",".join(af) if af else None)
    cache[key] = a
    return a


def fit_bars(a, bar_len, name):
    bars = max(1, int(round(len(a) / bar_len)))
    target = int(round(bars * bar_len))
    if abs(len(a) - target) > 0.03 * bar_len:
        print(f"  ! {name}: Länge passt nicht genau auf {bars} Takte – wird angepasst (prüf BPM/Export ab Takt 1)")
    out = np.zeros((target, 2), np.float32)
    n = min(target, len(a))
    out[:n] = a[:n]
    return out, bars


def place(bus, loop, start, length):
    """Loop ab start wiederholen, bis length Samples gefüllt."""
    if len(loop) == 0:
        return
    reps = int(np.ceil(length / len(loop)))
    seg = np.tile(loop, (reps, 1))[:length]
    end = min(len(bus), start + length)
    bus[start:end] += seg[: end - start]


def db(x):
    return 10 ** (x / 20)


def measure_lufs(arr):
    r = subprocess.run([bf.ffmpeg_bin(), "-hide_banner", "-f", "f32le", "-ac", "2", "-ar", str(bf.SR), "-i", "-",
                        "-af", "ebur128=framelog=quiet", "-f", "null", "-"],
                       input=np.ascontiguousarray(arr, np.float32).tobytes(), capture_output=True)
    m = re.findall(r"I:\s+(-?\d+(?:\.\d+)?) LUFS", r.stderr.decode(errors="replace"))
    return float(m[-1]) if m else -70.0


def master(mix, cfg):
    """Gain auf Ziel-LUFS + Limiter (2 Durchgänge, damit es nach dem Limiter passt)."""
    target, tp = cfg["mix"]["target_lufs"], cfg["mix"]["true_peak_db"]
    lim = f"alimiter=limit={db(tp):.4f}:attack=5:release=60:level=false"
    gain = target - measure_lufs(mix)
    for _ in range(2):
        tmp = Path(bf.ROOT / "_tmp_master.wav")
        bf.save_audio(mix * db(gain), tmp, af=lim, codec_args=["-c:a", "pcm_f32le"])
        out = bf.load_audio(tmp)
        tmp.unlink(missing_ok=True)
        diff = target - measure_lufs(out)
        if abs(diff) < 0.3:
            break
        gain += diff
    return out, lim, gain


# ---------------------------------------------------------------- Arrangement
def arrange(mel_path, cfg, sets, usage, template_name, forced_set=None):
    info = bf.parse_melody_name(mel_path.stem)
    root, mode, key_pretty = bf.parse_key(info["key"])
    bpm = info["bpm"]
    ds = choose_set(sets, info["genre"], bpm, usage, forced_set)
    tempo_ratio = bpm / ds["bpm"]
    semis = semitone_shift(root, ds["root"])
    if abs(tempo_ratio - 1) > 1e-4:
        print(f"  ! Drum-Set {ds['name']} hat {ds['bpm']:g} BPM, Melodie {bpm:g} – Drums werden gestretcht")
    if ds["root"] is None:
        print(f"  ! Drum-Set {ds['name']} hat keinen 808-Grundton im Namen – 808 wird NICHT gepitcht")
    elif abs(semis) > 3:
        print(f"  ! 808 wird um {semis:+d} Halbtöne gepitcht – kann matschig klingen. Tipp: 808 in mehr Tonarten exportieren")

    bar_len = 4 * 60 / bpm * bf.SR
    gains = cfg["mix"]["stem_gains_db"]
    template = cfg["templates"][template_name]
    total_bars = sum(e["bars"] for e in template)
    total = int(round(total_bars * bar_len))
    drums = np.zeros((total, 2), np.float32)
    mel_bus = np.zeros((total, 2), np.float32)
    cache = {}

    mel, mel_bars = fit_bars(bf.load_audio(mel_path), bar_len, mel_path.name)
    sections_out, bar = [], 0
    for entry in template:
        sec, n = entry["section"], entry["bars"]
        start, length = int(round(bar * bar_len)), int(round((bar + n) * bar_len)) - int(round(bar * bar_len))
        if sec in ds["files"]:
            stems, mel_db = ds["files"][sec], entry.get("melody_db", 0.0)
        else:
            fb = cfg["section_fallbacks"].get(sec, {"from": "hook", "stems": None})
            src = ds["files"].get(fb.get("from", "hook"), [])
            allowed = fb.get("stems")
            stems = [s for s in src if allowed is None or s[0] in allowed]
            mel_db = entry.get("melody_db", fb.get("melody_db", 0.0))
        for stem, f in stems:
            loop = load_stem(f, tempo_ratio, semis if stem in PITCHED else 0, cache)
            loop, _ = fit_bars(loop, bar_len, f"{ds['name']}/{f.name}")
            place(drums, loop * db(gains.get(stem, gains["other"])), start, length)
        m = mel * db(gains["melody"] + mel_db)
        if sec == "intro" and cfg["mix"].get("intro_lowpass_hz"):
            sos = butter(4, cfg["mix"]["intro_lowpass_hz"], "low", fs=bf.SR, output="sos")
            m = sosfilt(sos, m, axis=0).astype(np.float32)
        place(mel_bus, m, start, length)
        sections_out.append({"section": sec, "start_bar": bar, "bars": n, "start_sec": round(start / bf.SR, 2)})
        bar += n

    # Drop vor jeder Hook: Drums kurz raus
    beats = cfg["mix"].get("pre_hook_dropout_beats", 0)
    if beats:
        for s in sections_out:
            if s["section"] == "hook" and s["start_bar"] > 0:
                a = int(round((s["start_bar"] - beats / 4) * bar_len))
                drums[a:int(round(s["start_bar"] * bar_len))] = 0

    mix = drums + mel_bus
    fade_bars = cfg["mix"].get("outro_fade_bars", 0)
    if fade_bars and template[-1]["section"] == "outro":
        fl = int(round(fade_bars * bar_len))
        mix[-fl:] *= np.linspace(1, 0, fl, dtype=np.float32)[:, None]
    mix = mix.astype(np.float32)

    mastered, lim, gain = master(mix, cfg)

    # Voice-Tag-Version (für YouTube / Vorhör-MP3)
    tagged = mastered.copy()
    tag_file = bf.ROOT / cfg["voice_tag"]["file"]
    if tag_file.exists():
        tag = bf.load_audio(tag_file) * db(cfg["voice_tag"]["gain_db"])
        for b in cfg["voice_tag"]["at_bars"]:
            p = int(round(b * bar_len))
            if p < len(tagged):
                n = min(len(tag), len(tagged) - p)
                tagged[p:p + n] += tag[:n]
        tagged = np.clip(tagged, -db(cfg["mix"]["true_peak_db"]), db(cfg["mix"]["true_peak_db"]))
    else:
        print("  ! Kein Voice-Tag gefunden (tags/voicetag.wav) – Version ohne Tag wird verwendet")

    date = datetime.date.today().isoformat()
    base = f"{info['name'].replace(' ', '')}_{bpm:g}bpm_{key_pretty.replace(' ', '')}"
    out_dir = bf.ROOT / "01_beats" / f"{date}_{base}"
    i = 2
    while out_dir.exists():
        out_dir = bf.ROOT / "01_beats" / f"{date}_{base}_{i}"
        i += 1
    out_dir.mkdir(parents=True)
    bf.save_audio(mastered, out_dir / f"{base}.wav")                       # zum Verkaufen (ohne Tag)
    bf.save_audio(mastered, out_dir / f"{base}.mp3")
    bf.save_audio(tagged, out_dir / f"{base}_TAGGED.wav")                  # für YouTube
    bf.save_audio(tagged, out_dir / f"{base}_TAGGED.mp3")
    shutil.copy2(mel_path, out_dir / f"_melodie{mel_path.suffix}")

    first_hook = next((s["start_sec"] for s in sections_out if s["section"] == "hook"), 0)
    meta = {
        "status": "arranged",
        "name": info["name"], "bpm": bpm, "key": key_pretty, "genre": info["genre"],
        "artists": info["artists"], "drumset": ds["name"], "template": template_name,
        "duration_sec": round(len(mastered) / bf.SR, 1), "hook_start_sec": first_hook,
        "sections": sections_out, "melody_bars": mel_bars,
        "files": {"wav": f"{base}.wav", "mp3": f"{base}.mp3", "tagged_wav": f"{base}_TAGGED.wav",
                  "tagged_mp3": f"{base}_TAGGED.mp3"},
        "notes": {"808_shift_semitones": semis, "tempo_ratio": round(tempo_ratio, 4), "master_gain_db": round(gain, 1),
                  "lufs": round(measure_lufs(mastered), 1)},
        "samples": "ungeklärt" if re.search(r"(^|_)(sample|smp)(_|$)", mel_path.stem.lower()) else "keine",
        "upload": None
    }
    bf.write_json(out_dir / "meta.json", meta)
    usage[ds["name"]] = usage.get(ds["name"], 0) + 1
    return out_dir, meta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--template", default=None)
    ap.add_argument("--set", default=None, help="bestimmtes Drum-Set erzwingen")
    args = ap.parse_args()
    cfg = bf.load_config()
    tpl = args.template or cfg["default_template"]
    inbox = bf.ROOT / "00_inbox"
    done = inbox / "_erledigt"
    melodies = sorted(f for f in inbox.iterdir() if f.is_file() and f.suffix.lower() in AUDIO_EXT)
    if not melodies:
        print("Keine Melodien in 00_inbox gefunden.")
        return
    sets = scan_drumsets()
    print(f"{len(sets)} Drum-Sets gefunden, {len(melodies)} Melodien.")
    usage_path = bf.ROOT / "state" / "drumset_usage.json"
    usage = bf.read_json(usage_path, {})
    for mel in melodies:
        print(f"> {mel.name}")
        try:
            out_dir, meta = arrange(mel, cfg, sets, usage, tpl, args.set)
        except (ValueError, RuntimeError) as e:
            print(f"  FEHLER: {e}")
            continue
        done.mkdir(exist_ok=True)
        shutil.move(str(mel), done / mel.name)
        bf.write_json(usage_path, usage)
        print(f"  OK -> {out_dir.name}  (Drums: {meta['drumset']}, {meta['duration_sec']}s, {meta['notes']['lufs']} LUFS)")


if __name__ == "__main__":
    main()
