"""Thumbnail-Studio: fester Serien-Look pro Lane + 3 Varianten (A/B/C) für YouTubes „Testen & vergleichen“.

  python tools/thumbstudio.py NAME            -> thumbnail_A/B/C.jpg für den Beat (A = Standard, wird hochgeladen)
  python tools/thumbstudio.py NAME --show     -> zusätzlich Vergleichsbild (A|B|C nebeneinander) zum Ansehen
  python tools/thumbstudio.py prompt NAME     -> fertiger Prompt für ChatGPT / Bing Image Creator (Bild dann als cover.jpg speichern)
  python tools/thumbstudio.py result NAME B   -> Testergebnis eintragen (Gewinner A/B/C oder "gleich") -> lernt den Standard

Was die Recherche gezeigt hat (69 echte Top-Thumbnails, Nov 2026, Detroit + Emotional):
  55/69 sind KEIN designtes Thumbnail, sondern EIN quadratisches Foto mittig auf Schwarz (16:9), fast nie Text
  (Detroit 6/36, Emotional 2/33). Die meistgeklickten: Handy-/Insta-Look mit Blitz, Schwarz-Weiß mit Korn,
  oder EIN starkes Symbol (roter Becher im dunklen Auto, Geld vorm Gesicht, Rose). Große Text-Templates lagen bei 15–42k.
  -> Standard (A) = "square": Foto mittig auf Schwarz, kein Text, kleines Logo unten links.
  -> B/C testen gegen den Standard genau EINE Sache (Look -> Layout -> Text -> Akzent -> Schrift).
Regeln: 1280×720, nichts unten rechts (Zeitstempel), keine Personen/Pressefotos/Screenshots, lesbar bei 168×94.
"""
import datetime as dt
import json
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

import bf
import fx
import store

FONTS = bf.ROOT / "fonts"
W, H = 1280, 720
SAFE_BR = (1080, 630)  # unten rechts frei lassen

LANES = {
    "detroit": {"head_font": "ArchivoBlack-Regular.ttf", "alt_font": "PirataOne-Regular.ttf", "accent": "#ff2a4d",
                "accents": {"rot": "#ff2a4d", "eisblau": "#3d7bff", "lila": "#9d4edd"},
                "looks": ["phone_flash", "bw_grain", "dark_cinematic", "mono_accent_red", "duotone_red"], "layout": "square",
                "layouts": ["square", "corner", "center"], "text_case": "upper", "text": "none"},
    "emotional": {"head_font": "ArchivoBlack-Regular.ttf", "alt_font": "CaveatBrush-Regular.ttf", "accent": "#b388ff",
                  "accents": {"lila": "#b388ff", "rot": "#ff2a4d", "eisblau": "#a0c4ff"},
                  "looks": ["bw_grain", "warm_lowkey", "purple_haze", "lowres_online", "mono_accent_red"], "layout": "square",
                  "layouts": ["square", "corner", "polaroid"], "text_case": "upper", "text": "none"},
}
TEST_ORDER = ["look", "layout", "text", "accent", "font"]


def font(name):
    p = FONTS / name
    return p if p.exists() else (bf.ROOT / "fonts" / "Anton-Regular.ttf")


# ------------------------------------------------------------------ Looks (Rezepte L1–L14)
def apply_look(img, look, seed=0):
    if look == "phone_flash":        # Insta/Handy-Look: Schwarz leicht gecrusht, minimal kühl, etwas weich (JPEG-Gefühl)
        a = np.asarray(img).astype(np.float32) / 255
        a = np.clip((a - 0.04) / 0.96, 0, 1) ** 1.08
        a = a * np.array([0.98, 1.0, 1.03])
        img = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))
        img = fx.grade(img, contrast=1.06, saturation=0.95)
    elif look == "bw_grain":         # Schwarz-Weiß, harter Kontrast, gecrushte Schatten (+ Korn im finish)
        img = ImageOps.grayscale(img).convert("RGB")
        a = np.asarray(img).astype(np.float32) / 255
        a = np.clip((a - 0.06) / 0.9, 0, 1) ** 1.2
        img = fx.grade(Image.fromarray((a * 255).astype(np.uint8)), contrast=1.15)
    elif look == "warm_lowkey":      # fast schwarz, warmes Amber, eine weiche Lichtquelle
        img = fx.grade(img, saturation=0.55, brightness=0.8)
        img = fx.tint(img, shadows=(6, 2, -4), highlights=(40, 18, -18))
        img = fx.vignette(img, 0.8, 0.55)
    elif look == "dark_cinematic":     # L1
        a = np.asarray(img).astype(np.float32) / 255
        a = 0.04 + 0.96 * a
        a = a ** 1.15
        a = a / (1 + 0.3 * a) * 1.3
        img = fx.grade(Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)), saturation=0.8, contrast=1.08)
    elif look == "teal_orange":      # L2
        img = fx.tint(img, shadows=(-8, 5, 15), highlights=(18, 5, -13), strength=1.0)
        img = fx.grade(img, saturation=1.1, contrast=1.06)
    elif look in ("duotone_red", "duotone_blue", "duotone_purple"):  # L4
        pair = {"duotone_red": ("#0a0f2c", "#ff2a4d"), "duotone_blue": ("#05060a", "#3d7bff"), "duotone_purple": ("#12001f", "#c77dff")}[look]
        img = fx.duotone(fx.grade(img, contrast=1.15), *pair, mix=0.85)
    elif look in ("mono_accent_red", "mono_accent_blue"):  # L3
        img = fx.accent_only(img, 0.0 if look.endswith("red") else 0.61, 0.045)
        img = fx.grade(img, contrast=1.12)
    elif look == "purple_haze":      # L5
        base = fx.grade(img, saturation=0.7)
        haze = Image.new("RGB", img.size, "#7b2cbf")
        blur = base.filter(ImageFilter.GaussianBlur(40))
        a, b, h = (np.asarray(x).astype(np.float32) / 255 for x in (base, blur, haze))
        out = 1 - (1 - a) * (1 - 0.35 * (h * b + 0.15))
        fog = np.linspace(0.15, 0, H)[:, None, None] * (np.array([185, 163, 255]) / 255)
        img = Image.fromarray((np.clip(out + fog, 0, 1) * 255).astype(np.uint8))
    elif look == "lowres_online":    # L14
        img = fx.grade(img, saturation=1.15).resize((320, 180), Image.NEAREST).resize((W, H), Image.NEAREST)
    elif look == "bw_accent":        # L13
        img = fx.grade(ImageOps.grayscale(img).convert("RGB"), contrast=1.2)
    return img


def finish(img, lane, look, seed=0, lay=None):
    """Gemeinsamer Serien-Abschluss: Glow/Aberration je Lane, Vignette, Korn."""
    if look in ("phone_flash", "bw_grain", "warm_lowkey"):   # „echte Fotos“: nur Korn, kein Glow/Glitch
        return fx.grain(img, 0.05 if look == "bw_grain" else 0.025, seed=seed)
    if lane == "emotional":
        img = fx.bloom(img, threshold=0.8, blur=25, strength=0.4)
        if look == "lowres_online":
            img = fx.scanlines(img, gap=3, darkness=0.18)
    else:
        img = fx.chromatic(img, 3)
    img = fx.vignette(img, strength=0.6, radius=0.7)
    return fx.grain(img, 0.035, seed=seed)


# ------------------------------------------------------------------ Layouts
def layout(bg, lay, cover2=None):
    if lay == "square":   # wie die meisten Top-Videos: quadratisches Bild mittig auf Schwarz
        out = Image.new("RGB", (W, H), (0, 0, 0))
        out.paste(fx.cover_crop(bg, 720, 720), ((W - 720) // 2, 0))
        return out
    if lay == "split" and cover2 is not None:
        left = fx.cover_crop(bg, 640, 720)
        right = fx.cover_crop(cover2, 640, 720)
        out = Image.new("RGB", (W, H))
        out.paste(left, (0, 0))
        out.paste(right, (640, 0))
        return out
    if lay == "polaroid":
        back = fx.vignette(bg.filter(ImageFilter.GaussianBlur(30)), 0.8)
        card = Image.new("RGB", (480, 580), "#f2efe6")
        card.paste(fx.cover_crop(bg, 420, 420), (30, 30))
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rectangle((410, 80, 890, 660), fill=(0, 0, 0, 128))
        back = Image.alpha_composite(back.convert("RGBA"), sh.filter(ImageFilter.GaussianBlur(18))).convert("RGB")
        card = card.rotate(-3, expand=True, resample=Image.BICUBIC, fillcolor=(0, 0, 0))
        mask = Image.new("L", (480, 580), 255).rotate(-3, expand=True)
        back.paste(card, (400, 60), mask)
        return back
    return bg  # corner / center: Bild füllt alles


def place_text(img, word, lane_cfg, lay, accent, font_name, lane):
    if not word:
        return img
    word = word.lower() if lane_cfg["text_case"] == "lower" else (word.title() if "Pirata" in font_name or "Unifraktur" in font_name else word.upper())
    glow = accent if lane == "emotional" else None
    if lay == "square":   # Beat-Name breit, weiß, weicher Schatten, unteres Drittel
        return fx.text(img, word, font(font_name), 110, (640, 560), anchor="mm", fill="#FFFFFF", stroke=0, shadow=(4, 4),
                       shadow_alpha=170, max_width=680)
    if lay == "polaroid":
        return fx.text(img, word, font(font_name), 70, (640, 600), anchor="mm", fill="#222222", stroke=0, shadow=None, max_width=420)
    if lay in ("center", "split"):
        return fx.text(img, word, font(font_name), 200, (640, 330), anchor="mm", fill="#FFFFFF", stroke=10, glow=glow, max_width=1100)
    return fx.text(img, word, font(font_name), 165, (64, 70), anchor="la", fill="#FFFFFF", stroke=9, glow=glow, max_width=900)


def brand(img, lane_cfg, accent, cfg, lay="square"):
    lg = bf.ROOT / "tags" / "logo.png"
    if lay == "square":   # Top-Kanäle: kein Rahmen, kleines Logo unten links (oder nichts)
        if lg.exists():
            img = fx.logo(img, lg, "bl", 64, 24, 0.8)
        return img
    img = fx.border(img, 10, accent)
    if lg.exists():
        img = fx.logo(img, lg, "tl", 70, 40, 0.85)
    prod = cfg.get("producer_name", "")
    if prod and not prod.startswith("DEIN"):
        img = fx.text(img, f"prod. {prod}", font(lane_cfg["alt_font"]), 40, (48, 660), anchor="ls", fill="#FFFFFF", stroke=3, shadow=(3, 3))
    return img


def legible(img, word_box=None):
    """Lesbarkeit in Handy-Größe: Kontrast des Bildes in 168×94."""
    small = np.asarray(img.resize((168, 94), Image.LANCZOS).convert("L")).astype(np.float32) / 255
    return float(small.std())


def render(cover, lane, spec, cfg, cover2=None, seed=0):
    lc = LANES.get(lane, LANES["detroit"])
    accent = spec.get("accent") or lc["accent"]
    bg = fx.cover_crop(Image.open(cover))
    bg = apply_look(bg, spec["look"], seed)
    if spec["layout"] == "square":   # Effekte nur aufs Foto, Rand bleibt reines Schwarz
        bg = finish(fx.cover_crop(bg, 720, 720), lane, spec["look"], seed)
        bg = layout(bg, "square")
    else:
        bg = layout(bg, spec["layout"], Image.open(cover2) if cover2 else None)
        bg = finish(bg, lane, spec["look"], seed)
    bg = place_text(bg, spec.get("text"), lc, spec["layout"], accent, spec.get("font") or lc["head_font"], lane)
    bg = brand(bg, lc, accent, cfg, spec["layout"])
    return bg


# ------------------------------------------------------------------ Varianten für den Test
def base_spec(lane, word, learned):
    lc = LANES.get(lane, LANES["detroit"])
    d = (learned or {}).get(lane, {})
    mode = d.get("text", lc["text"])
    return {"look": d.get("look", lc["looks"][0]), "layout": d.get("layout", lc["layout"]), "accent": d.get("accent", lc["accent"]),
            "font": d.get("font", lc["head_font"]), "text": None if mode == "none" else word, "text_mode": mode}


def variants(lane, word, artist_word, seed):
    """A = aktueller Standard (gelernt), B/C ändern genau EINE Variable (Rotation pro Lane)."""
    learned = store.kv_get("thumb_defaults", {}) or {}
    rnd = random.Random(seed)
    k = f"thumb_round_{lane}"
    rnd_i = store.kv_get(k, 0) or 0
    lc = LANES.get(lane, LANES["detroit"])
    A = base_spec(lane, word, learned)
    # nur Variablen testen, die im Standard überhaupt sichtbar sind (Square ohne Rahmen -> Akzent egal; ohne Text -> Schrift egal)
    useful = [v for v in TEST_ORDER if not (v == "accent" and A["layout"] == "square")
              and not (v == "font" and not A.get("text"))
              and not (v == "text" and not word and not artist_word and A["text_mode"] == "none")]
    var = useful[rnd_i % len(useful)]
    store.kv_set(k, rnd_i + 1)
    B, C = dict(A), dict(A)
    if var == "text":
        opts = [("none", None), ("word", word), ("artist", artist_word)]
        opts = [o for o in opts if o[0] != A["text_mode"] and (o[0] == "none" or o[1])]
        dup = len(opts) < 2
        if dup:      # nur eine Alternative -> C = dieselbe Textwahl in der 2. Lane-Schrift
            opts = opts + [opts[0]]
        (B["text_mode"], B["text"]), (C["text_mode"], C["text"]) = opts[:2]
        if dup:
            C["font"] = lc["alt_font"]
        lab = lambda x: ("ohne Text" if not x["text"] else f"Text „{x['text']}“") + (f" ({x['font'].split('-')[0]})" if x["text"] else "")
        labels = (lab(A), lab(B), lab(C))
    elif var == "look":
        others = [l for l in lc["looks"] if l != A["look"]]
        B["look"], C["look"] = rnd.sample(others, 2)
        labels = (A["look"], B["look"], C["look"])
    elif var == "layout":
        others = [l for l in lc["layouts"] if l != A["layout"]]
        B["layout"], C["layout"] = (others + others)[:2]
        labels = (A["layout"], B["layout"], C["layout"])
    elif var == "accent":
        others = [c for c in lc["accents"].values() if c != A["accent"]]
        B["accent"], C["accent"] = (others + others)[:2]
        labels = (A["accent"], B["accent"], C["accent"])
    else:
        fonts = [f for f in (lc["head_font"], lc["alt_font"], "Anton-Regular.ttf", "UnifrakturCook-Bold.ttf") if f != A["font"]]
        B["font"], C["font"] = fonts[:2]
        labels = (A["font"].split("-")[0], B["font"].split("-")[0], C["font"].split("-")[0])
    return var, [A, B, C], labels


def pick_cover(beat_dir, meta, lane):
    for f in sorted(beat_dir.iterdir()):
        if f.stem.lower() == "cover" and f.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
            return f
    used = bf.read_json(bf.ROOT / "state" / "cover_usage.json", {}) or {}
    pools = [bf.ROOT / "covers" / "pool" / lane, bf.ROOT / "covers" / "pool"]
    for pool in pools:
        imgs = sorted(f for f in pool.glob("*") if f.is_file() and f.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"))
        if imgs:
            low = min(used.get(f.name, 0) for f in imgs)
            pick = next(f for f in imgs if used.get(f.name, 0) == low)
            used[pick.name] = used.get(pick.name, 0) + 1
            bf.write_json(bf.ROOT / "state" / "cover_usage.json", used)
            return pick
    return None


def make_set(beat_dir, meta, cfg, cover=None, show=False):
    lane = meta.get("genre") or "detroit"
    cover = cover or pick_cover(beat_dir, meta, lane)
    if cover is None:
        return None
    u = meta.get("upload") or {}
    word = (u.get("thumb_text") or "").strip() or None
    names = {k.lower(): v for k, v in cfg.get("display_names", {}).items()}
    art = (meta.get("artists") or [""])[0]
    artist_word = names.get(art.lower(), art).split()[-1] if art else None
    seed = abs(hash(meta["name"])) % 10_000
    var, specs, labels = variants(lane, word, artist_word, seed)
    outs = []
    for letter, spec in zip("ABC", specs):
        img = render(cover, lane, spec, cfg, seed=seed)
        p = beat_dir / f"thumbnail_{letter}.jpg"
        img.save(p, "JPEG", quality=90, optimize=True)
        if p.stat().st_size > 2_000_000:
            img.save(p, "JPEG", quality=78, optimize=True)
        outs.append({"file": p.name, "spec": spec, "label": labels["ABC".index(letter)], "legibility": round(legible(img), 3)})
    import shutil
    shutil.copy2(beat_dir / "thumbnail_A.jpg", beat_dir / "thumbnail.jpg")
    meta.setdefault("video", {})
    meta["video"]["thumb_test"] = {"variable": var, "variants": outs, "cover": cover.name, "created": dt.date.today().isoformat()}
    meta["video"]["cover_used"] = cover.name
    bf.write_json(beat_dir / "meta.json", meta)
    if show:
        sheet = Image.new("RGB", (3 * 640, 360), "#000")
        for i, o in enumerate(outs):
            sheet.paste(Image.open(beat_dir / o["file"]).resize((640, 360)), (i * 640, 0))
        sheet.save(beat_dir / "thumbnail_vergleich.jpg", quality=88)
    return var, outs


def record_result(name, winner):
    """Gewinner aus YouTube „Testen & vergleichen“ eintragen. 2 gleiche Ergebnisse pro Lane+Variable -> neuer Standard."""
    import extras
    d, m = extras.find_beat(name)
    t = (m.get("video") or {}).get("thumb_test")
    if not t:
        sys.exit("Für diesen Beat gibt es keinen Thumbnail-Test.")
    t["result"] = winner.upper()
    bf.write_json(d / "meta.json", m)
    lane, var = m.get("genre"), t["variable"]
    hist = store.kv_get("thumb_results", []) or []
    if winner.upper() in "ABC":
        spec = t["variants"]["ABC".index(winner.upper())]["spec"]
        val = {"text": spec.get("text_mode", "word" if spec.get("text") else "none"),
               "look": spec["look"], "layout": spec["layout"], "accent": spec["accent"], "font": spec["font"]}[var]
        hist.append({"lane": lane, "variable": var, "value": val, "beat": d.name})
        store.kv_set("thumb_results", hist)
        same = [h for h in hist if h["lane"] == lane and h["variable"] == var and h["value"] == val]
        if len(same) >= 2:
            dflt = store.kv_get("thumb_defaults", {}) or {}
            dflt.setdefault(lane, {})[var] = val
            store.kv_set("thumb_defaults", dflt)
            print(f"Neuer Standard für {lane}: {var} = {val} (2× gewonnen)")
    print(f"Ergebnis gespeichert: {d.name} -> {winner.upper()} (Variable: {var})")


SCENES_PROMPT = {   # aus der Recherche: Flex-Props / Symbole ohne Gesichter
    "detroit": ["a stack of cash in a white styrofoam takeout tray on a car seat", "an iced-out watch on a wrist resting on a steering wheel",
                "a dark SUV parked at an empty gas station at night", "a person in a black hoodie seen from behind in front of a closed roll-up shop shutter",
                "fanned out 100 dollar bills on black marble", "a styrofoam cup in a car cupholder, dashboard lights glowing",
                "sneakers on wet asphalt next to a dropped stack of cash, POV from above"],
    "emotional": ["a red cup in a dark car interior, only dashboard light", "a single wilted red rose on a wet window sill at night",
                  "a person sitting on a bed with hands over the face, seen from the side, face hidden", "an empty back seat of a car at night, rain on the window",
                  "a hand holding cash in front of a face so the face is hidden", "a hospital corridor at night, one flickering light"],
}


def chatgpt_prompt(name):
    import extras
    d, m = extras.find_beat(name)
    lane = m.get("genre") or "detroit"
    vibe = ((m.get("upload") or {}).get("vibe") or "dark").lower()
    scene = random.choice(SCENES_PROMPT.get(lane, SCENES_PROMPT["detroit"]))
    look = {"detroit": "candid amateur phone photo taken at night with the on-camera flash, hard shadows, slightly crushed blacks, "
                       "natural slightly cool colors, a little JPEG softness, looks like an Instagram story, not a professional photo",
            "emotional": "black and white film photo, heavy grain, high contrast, crushed shadows, low-key, melancholic"}
    return (f"Square 1:1 photo: {scene}, {vibe} mood. Style: {look.get(lane)}. One single clear subject in the center. "
            "IMPORTANT: no faces (if a person appears: from behind, hands over face, or cropped below the chin), no text, "
            "no letters, no logos or brand emblems, no license plates, no weapons, no real celebrities.")


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    if sys.argv[1] == "prompt":
        print(chatgpt_prompt(sys.argv[2]))
        print("\n-> Bild in ChatGPT/Bing erstellen, als cover.jpg in den Beat-Ordner legen, dann: python tools/thumbstudio.py NAME")
        return
    if sys.argv[1] == "result":
        return record_result(sys.argv[2], sys.argv[3])
    import extras
    d, m = extras.find_beat(sys.argv[1])
    res = make_set(d, m, bf.load_config(), show="--show" in sys.argv)
    if not res:
        sys.exit("Kein Bild gefunden – cover.jpg in den Beat-Ordner oder Bilder in covers/pool/ legen.")
    var, outs = res
    print(f"Test-Variable: {var}")
    for o in outs:
        print(f"  {o['file']}: {o['label']}  (Handy-Kontrast {o['legibility']})")


if __name__ == "__main__":
    main()
