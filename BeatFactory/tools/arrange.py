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
    if not m:
        raise RuntimeError("Lautheit nicht messbar (ffmpeg ebur128) – ist die Audiodatei leer/stumm?")
    v = float(m[-1])
    if v <= -69:
        raise RuntimeError("Audio ist (fast) stumm – bitte Export prüfen.")
    return v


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
STEM_ROLES = {"melody": ["melodie", "melody", "mel", "main", "lead", "loop"], "counter": ["counter", "ctr", "gegenmelodie", "countermelody"],
              "pad": ["pad", "texture", "chords", "akkorde", "keys", "atmo"], "vox": ["vox", "vocal", "vocals", "chop", "chops", "stimme"],
              "bass": ["bass", "sub"]}


def stem_role(name):
    n = name.lower()
    for role, words in STEM_ROLES.items():
        if any(w in n for w in words):
            return role
    return "melody"


def resolve(src, cfg):
    """Datei ODER Ordner mit Stems -> fertige Infos. Fehlendes (BPM, Key, Lane, Artists, Name) wird erkannt bzw. gewählt."""
    info = bf.parse_loose(src.stem if src.is_file() else src.name)
    if src.is_dir():
        files = sorted(f for f in src.iterdir() if f.is_file() and f.suffix.lower() in AUDIO_EXT)
        if not files:
            raise ValueError(f"Ordner {src.name} enthält keine Audiodateien")
        stems = {}
        for f in files:
            r = stem_role(f.stem)
            while r in stems:
                r += "2"
            stems[r] = f
        if "melody" not in stems:
            first = next(iter(stems))
            stems["melody"] = stems.pop(first)
        note = src / "info.txt"  # optional: "bpm=100 key=Cmin lane=detroit artists=veeze-babyfaceray"
        if note.exists():
            for k, v in (kv.split("=", 1) for kv in note.read_text(encoding="utf-8").split() if "=" in kv):
                k = k.lower()
                if k == "bpm":
                    info["bpm"] = float(v)
                elif k in ("key", "tonart") and bf.parse_key(v):
                    info["key"] = v
                elif k in ("lane", "genre"):
                    info["genre"] = v.lower()
                elif k == "artists":
                    info["artists"] = [a for a in v.split("-") if a]
                elif k == "sample":
                    info["sample"] = v.lower() in ("ja", "yes", "1", "true")
    else:
        stems = {"melody": src}
    detected = {}
    if info["bpm"] is None or info["key"] is None:
        import detect
        d = detect.analyze(stems["melody"])
        detected = d
        if info["bpm"] is None:
            info["bpm"], lane = detect.fit_to_lane(d["bpm_raw"], cfg)
            info["genre"] = info["genre"] or lane
        if info["key"] is None:
            info["key"] = d["key"]
        print(f"  erkannt: {info['bpm']:g} BPM, {info['key']} (Sicherheit {d['key_confidence']}) -> Lane {info['genre']}")
        if (d.get("key_confidence") or 0) < 0.6:
            d["unsicher"] = True
            print("  ! Key-Erkennung unsicher (< 0.6) – Key bitte prüfen (im Namen angeben, z. B. _Cmin)")
    if not info["genre"]:
        import detect
        info["genre"] = detect.fit_to_lane(info["bpm"], cfg)[1]
    if not info["artists"]:
        info["artists"] = pick_artists(info["genre"], cfg)
        print(f"  Artists gewählt: {', '.join(info['artists'])} (aus Briefs/Trend-Scout/Lane)")
    if not info["name"]:
        info["name"] = "UNTITLED"
    return info, stems, detected


def pick_artists(lane, cfg):
    """Artist für den Titel: letzter Brief dieser Lane > Trend-Scout-Favorit > Lane-Standard."""
    try:
        import store
        b = store.latest_output("briefs")
        for x in ((b or {}).get("data") or {}).get("briefs", []):
            if x.get("lane") == lane and x.get("artists"):
                return [bf.slug(a).replace("-", "") for a in str(x["artists"]).split(" x ")][:2]
    except Exception:
        pass
    return (cfg.get("genres", {}).get(lane or "", {}).get("default_artists") or [])[:2]


def arrange(mel_path, cfg, sets, usage, template_name, forced_set=None):
    info, stem_files, detected = resolve(mel_path, cfg)
    if template_name == cfg["default_template"] and (cfg.get("genre_templates") or {}).get(info["genre"]):
        template_name = cfg["genre_templates"][info["genre"]]  # Lane-eigenes Arrangement (Länge/Teile)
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

    loaded = {role: fit_bars(bf.load_audio(f), bar_len, f.name) for role, f in stem_files.items()}
    mel_bars = loaded["melody"][1]
    layers = (cfg.get("layers") or {}).get(info["genre"] or "", (cfg.get("layers") or {}).get("default", {}))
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
        m = np.zeros((max(len(a) for a, _ in loaded.values()), 2), np.float32)
        for role, (audio, _) in loaded.items():
            base = role.rstrip("0123456789")
            lay = (layers.get(sec) or {})
            if base != "melody" and base in lay and lay[base] is None:
                continue  # diese Spur spielt in diesem Teil nicht
            if base != "melody" and base not in lay and lay:
                continue
            g = gains.get(base, gains.get("melody", 0.0)) + (lay.get(base) or 0.0 if base != "melody" else mel_db + (lay.get("melody") or 0.0))
            seg = np.zeros_like(m)
            seg[:len(audio)] = audio[:len(m)]
            if len(audio) < len(m):  # kürzere Loops wiederholen
                seg = np.tile(audio, (int(np.ceil(len(m) / len(audio))), 1))[:len(m)]
            m += seg * db(g)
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
    for role, f in stem_files.items():
        shutil.copy2(f, out_dir / f"_{role}{f.suffix}")

    first_hook = next((s["start_sec"] for s in sections_out if s["section"] == "hook"), 0)
    meta = {
        "status": "arranged",
        "name": info["name"], "bpm": bpm, "key": key_pretty, "genre": info["genre"],
        "artists": info["artists"], "drumset": ds["name"], "template": template_name,
        "duration_sec": round(len(mastered) / bf.SR, 1), "hook_start_sec": first_hook,
        "sections": sections_out, "melody_bars": mel_bars, "stems": sorted(stem_files), "detected": detected or None,
        "files": {"wav": f"{base}.wav", "mp3": f"{base}.mp3", "tagged_wav": f"{base}_TAGGED.wav",
                  "tagged_mp3": f"{base}_TAGGED.mp3"},
        "notes": {"808_shift_semitones": semis, "tempo_ratio": round(tempo_ratio, 4), "master_gain_db": round(gain, 1),
                  "lufs": round(measure_lufs(mastered), 1)},
        "samples": "ungeklärt" if info.get("sample") else "keine",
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
    melodies = sorted(f for f in inbox.iterdir() if (f.is_file() and f.suffix.lower() in AUDIO_EXT)
                      or (f.is_dir() and not f.name.startswith("_")))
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
        shutil.move(str(mel), str(bf.free_path(done / mel.name)))
        bf.write_json(usage_path, usage)
        print(f"  OK -> {out_dir.name}  (Drums: {meta['drumset']}, {meta['duration_sec']}s, {meta['notes']['lufs']} LUFS)")


if __name__ == "__main__":
    main()
