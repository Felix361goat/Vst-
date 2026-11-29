"""Schritt 3: Thumbnail + YouTube-Video (16:9 mit Visualizer) + Short (9:16) für jeden Beat.

Bild-Reihenfolge pro Beat:
  1. 01_beats/<beat>/cover.jpg|png  (wenn du eins reinlegst)
  2. covers/<BEATNAME>.jpg|png
  3. nächstes unbenutztes Bild aus covers/pool/
Aufruf:  python tools/render.py           (alle Beats ohne Video)
         python tools/render.py --force   (alles neu rendern)
"""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFont

import bf

IMG_EXT = {".jpg", ".jpeg", ".png", ".webp"}


def find_cover(beat_dir, meta, used):
    for f in sorted(beat_dir.iterdir()):
        if f.stem.lower() == "cover" and f.suffix.lower() in IMG_EXT:
            return f
    covers = bf.ROOT / "covers"
    for f in sorted(covers.glob("*")):
        if f.is_file() and f.suffix.lower() in IMG_EXT and bf.slug(f.stem) == bf.slug(meta["name"]):
            return f
    lane = meta.get("genre") or ""
    pool = sorted(f for f in (covers / "pool" / lane).glob("*") if lane and f.suffix.lower() in IMG_EXT) \
        or sorted(f for f in (covers / "pool").glob("*") if f.is_file() and f.suffix.lower() in IMG_EXT)
    if pool:
        low = min(used.get(f.name, 0) for f in pool)
        pick = next(f for f in pool if used.get(f.name, 0) == low)
        used[pick.name] = used.get(pick.name, 0) + 1
        return pick
    return None


def placeholder(path, meta):
    img = Image.new("RGB", (1920, 1080), "#0b0b12")
    d = ImageDraw.Draw(img)
    for y in range(1080):
        d.line([(0, y), (1920, y)], fill=(20 + y // 30, 10, 40 + y // 20))
    img.save(path, quality=92)
    print("  ! Kein Bild gefunden – Platzhalter verwendet. Leg Bilder in covers/pool/ oder cover.jpg in den Beat-Ordner.")
    return path


def font(cfg, size):
    for p in [cfg["thumbnail"].get("font"), "C:/Windows/Fonts/arialbd.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]:
        try:
            return ImageFont.truetype(p, size)
        except (OSError, TypeError):
            continue
    return ImageFont.load_default(size=size)


def make_thumb(cover, out, text, cfg):
    img = Image.open(cover).convert("RGB")
    W, H = 1280, 720
    s = max(W / img.width, H / img.height)
    img = img.resize((int(img.width * s + 0.5), int(img.height * s + 0.5)), Image.LANCZOS)
    l, t = (img.width - W) // 2, (img.height - H) // 2
    img = img.crop((l, t, l + W, t + H))
    img = ImageEnhance.Contrast(img).enhance(1.12)
    img = ImageEnhance.Color(img).enhance(1.15)
    if text:
        d = ImageDraw.Draw(img)
        f = font(cfg, 150 if len(text) <= 6 else 110)
        # unten links – unten rechts liegt YouTubes Zeitstempel
        d.text((60, H - 70), text.upper(), font=f, anchor="ls", fill=cfg["thumbnail"]["text_color"],
               stroke_width=8, stroke_fill="#000000")
    img.save(out, "JPEG", quality=90, optimize=True)
    if out.stat().st_size > 2_000_000:
        img.save(out, "JPEG", quality=75, optimize=True)


def render_main(cover, audio, out, cfg):
    v = cfg["video"]
    fc = "[0:v]scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,setsar=1[bg];"
    if v.get("visualizer", "waves") == "waves":
        fc += (f"[1:a]showwaves=s=1920x170:mode=cline:rate={v['fps']}:colors=white,format=rgba,"
               "colorchannelmixer=aa=0.8[w];[bg][w]overlay=0:H-230:shortest=1,format=yuv420p[v]")
    else:
        fc += "[bg]format=yuv420p[v]"
    bf.run([bf.ffmpeg_bin(), "-v", "error", "-y", "-loop", "1", "-framerate", str(v["fps"]), "-i", str(cover),
            "-i", str(audio), "-filter_complex", fc, "-map", "[v]", "-map", "1:a", "-shortest",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", str(v["crf"]), "-r", str(v["fps"]),
            "-c:a", "aac", "-b:a", "320k", "-movflags", "+faststart", str(out)])


def render_short(cover, audio, out, start, cfg):
    v, dur = cfg["video"], cfg["video"]["short_seconds"]
    fc = ("[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=30:2,"
          "eq=brightness=-0.12,setsar=1[bg];[0:v]scale=1080:-2,setsar=1[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2-120[b];"
          f"[1:a]showwaves=s=1080x220:mode=cline:rate={v['fps']}:colors=white,format=rgba,colorchannelmixer=aa=0.85[w];"
          "[b][w]overlay=0:H-560:shortest=1,format=yuv420p[v];"
          f"[1:a]afade=t=in:d=0.3,afade=t=out:st={dur - 0.8}:d=0.8[a]")
    bf.run([bf.ffmpeg_bin(), "-v", "error", "-y", "-loop", "1", "-framerate", str(v["fps"]), "-i", str(cover),
            "-ss", f"{start:.2f}", "-t", str(dur), "-i", str(audio), "-filter_complex", fc,
            "-map", "[v]", "-map", "[a]", "-shortest", "-c:v", "libx264", "-preset", "veryfast", "-crf", str(v["crf"]),
            "-r", str(v["fps"]), "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", str(out)])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    cfg = bf.load_config()
    used_path = bf.ROOT / "state" / "cover_usage.json"
    used = bf.read_json(used_path, {})
    for beat_dir in sorted((bf.ROOT / "01_beats").glob("*")):
        meta_p = beat_dir / "meta.json"
        meta = bf.read_json(meta_p)
        if not meta or (meta.get("video") and not args.force):
            continue
        print(f"> {beat_dir.name}")
        cover = find_cover(beat_dir, meta, used) or placeholder(beat_dir / "cover.jpg", meta)
        thumb_text = (meta.get("upload") or {}).get("thumb_text") or ""
        audio = beat_dir / meta["files"]["tagged_wav"]
        base = Path(meta["files"]["wav"]).stem
        try:
            make_thumb(cover, beat_dir / "thumbnail.jpg", thumb_text, cfg)
            studio = None
            try:   # Thumbnail-Studio: 3 Varianten A/B/C (A = Standard + Videobild)
                import thumbstudio
                studio = thumbstudio.make_set(beat_dir, dict(meta), cfg, cover=cover)
            except Exception as e:
                print(f"  Thumbnail-Studio übersprungen: {e}")
            frame = beat_dir / "thumbnail_A.jpg" if studio else cover
            render_main(frame, audio, beat_dir / f"{base}_YOUTUBE.mp4", cfg)
            wish = (meta.get("upload") or {}).get("short_start_sec", meta.get("hook_start_sec", 0))  # Shorts-Agent darf den Ausschnitt wählen
            start = max(0.0, min(float(wish or 0), meta["duration_sec"] - cfg["video"]["short_seconds"]))
            render_short(cover, audio, beat_dir / f"{base}_SHORT.mp4", start, cfg)
        except RuntimeError as e:
            print(f"  FEHLER: {e}")
            continue
        thumb_test = (bf.read_json(meta_p, {}).get("video") or {}).get("thumb_test") if studio else None
        meta["video"] = {"main": f"{base}_YOUTUBE.mp4", "short": f"{base}_SHORT.mp4", "thumbnail": "thumbnail.jpg",
                         "cover_used": cover.name}
        if thumb_test:
            meta["video"]["thumb_test"] = thumb_test
        if meta["status"] == "arranged":
            meta["status"] = "rendered"
        bf.write_json(meta_p, meta)
        bf.write_json(used_path, used)
        print("  OK -> Video, Short, Thumbnail")


if __name__ == "__main__":
    main()
