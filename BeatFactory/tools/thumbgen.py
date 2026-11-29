"""Thumbnail-Hintergründe per KI – kostenlos über Cloudflare Workers AI (10.000 „Neurons“/Tag gratis ≈ 100+ Bilder).

  python tools/thumbgen.py BEATNAME            -> 3 Varianten für den Beat (cover_A/B/C.jpg im Beat-Ordner), du wählst eine
  python tools/thumbgen.py BEATNAME --prompt "rainy detroit street at night, neon red, no people"
  python tools/thumbgen.py pool 10 detroit     -> 10 Bilder auf Vorrat in covers/pool/ (für eine Lane)

Einrichten (einmal, gratis): cloudflare.com -> Konto -> „Workers AI“ -> API-Token mit Recht „Workers AI“ erstellen.
Dann secrets/cloudflare.json anlegen:  {"account_id": "…", "api_token": "…"}   (wird nie ausgegeben)

Regeln (Styleguide + YouTube): KEINE Menschen/Gesichter, keine echten Artists, keine Logos/Marken, keine Waffen/Gewalt.
Ein Hauptmotiv, Neon-Akzent, dunkel-kontrastreich. Volle KI-Hintergründe brauchen laut YouTube kein „KI“-Label
(Label nur für realistische Darstellungen echter Personen/Ereignisse).
Variante wählen: cover_A.jpg -> in cover.jpg umbenennen (oder: python tools/thumbgen.py pick BEATNAME A), dann render.py --force.
"""
import base64
import json
import random
import shutil
import sys
import urllib.request

import bf

MODEL_KLEIN = "@cf/black-forest-labs/flux-2-klein-4b"   # kann 1280×720 direkt
MODEL_SCHNELL = "@cf/black-forest-labs/flux-1-schnell"  # Fallback (quadratisch -> wird zugeschnitten)
SAFE = ("no people, no faces, no person, no text, no letters, no logos, no brand names, no weapons, cinematic, "
        "high contrast, single clear focal subject, 16:9 composition, empty lower right corner")
SCENES = {
    "detroit": ["rainy Detroit street at night with wet asphalt reflecting {accent} neon signs",
                "old muscle car under a single streetlight in an empty parking lot, {accent} glow, light fog",
                "abandoned Detroit building at dusk, {accent} sky, cinematic wide shot",
                "winter night in an industrial city, snow falling, {accent} neon reflection on a window",
                "close-up of a chrome car rim in the rain with {accent} reflections",
                "city skyline at night seen from a highway overpass, {accent} light trails"],
    "emotional": ["lonely bedroom at night lit only by a {accent} phone screen glow, grainy film look",
                  "rain on a car window at night, blurred {accent} city lights, melancholic",
                  "empty swing on a playground at night under a {accent} streetlight, fog",
                  "broken heart-shaped {accent} neon sign flickering on a dark brick wall",
                  "endless dark hallway with a single {accent} light at the end, lo-fi grain",
                  "moon over a quiet suburb, {accent} haze, dreamy, slightly blurred"],
}
ACCENTS = ["neon red", "icy blue", "acid green", "deep purple", "hot pink", "amber orange"]


def creds():
    p = bf.ROOT / "secrets" / "cloudflare.json"
    if not p.exists():
        sys.exit("secrets/cloudflare.json fehlt – siehe Anleitung oben (kostenloses Cloudflare-Konto, Workers AI Token).")
    c = json.loads(p.read_text(encoding="utf-8"))
    return c["account_id"], c["api_token"]


def generate(prompt, out, w=1280, h=720):
    acc, tok = creds()
    full = f"{prompt}. {SAFE}"
    try:  # flux-2-klein: multipart, 1280x720 nativ
        boundary = "----bf" + str(random.randint(10 ** 8, 10 ** 9))
        body = "".join(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'
                       for k, v in (("prompt", full), ("width", w), ("height", h))) + f"--{boundary}--\r\n"
        req = urllib.request.Request(f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/{MODEL_KLEIN}", data=body.encode(),
                                     headers={"Authorization": f"Bearer {tok}", "Content-Type": f"multipart/form-data; boundary={boundary}"})
        data = json.loads(urllib.request.urlopen(req, timeout=120).read())
    except Exception:
        req = urllib.request.Request(f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/{MODEL_SCHNELL}",
                                     data=json.dumps({"prompt": full, "steps": 8}).encode(),
                                     headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})
        data = json.loads(urllib.request.urlopen(req, timeout=120).read())
    img = (data.get("result") or {}).get("image")
    if not img:
        raise RuntimeError(f"Kein Bild erhalten: {str(data)[:200]}")
    out.write_bytes(base64.b64decode(img))
    from PIL import Image  # auf 16:9 1280x720 bringen (schnell-Modell liefert quadratisch)
    im = Image.open(out).convert("RGB")
    s = max(w / im.width, h / im.height)
    im = im.resize((int(im.width * s + .5), int(im.height * s + .5)), Image.LANCZOS)
    l, t = (im.width - w) // 2, (im.height - h) // 2
    im.crop((l, t, l + w, t + h)).save(out, quality=92)
    return out


def prompts(lane, vibe="", n=3, seed=None):
    rnd = random.Random(seed)
    scenes = rnd.sample(SCENES.get(lane, SCENES["detroit"]), n)
    return [f"{s.format(accent=rnd.choice(ACCENTS))}, {vibe.lower()} mood".strip(", ") for s in scenes]


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    if sys.argv[1] == "pool":
        n, lane = int(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else "detroit"
        pool = bf.ROOT / "covers" / "pool"
        pool.mkdir(parents=True, exist_ok=True)
        for i, p in enumerate(prompts(lane, n=min(n, 6)) * (n // 6 + 1)):
            if i >= n:
                break
            out = generate(p, pool / f"ki_{lane}_{random.randint(10000, 99999)}.jpg")
            print(f"  {out.name}: {p}")
        return
    if sys.argv[1] == "pick":
        import extras
        d, m = extras.find_beat(sys.argv[2])
        src = d / f"cover_{sys.argv[3].upper()}.jpg"
        if (d / "cover.jpg").exists():
            (d / "_papierkorb").mkdir(exist_ok=True)
            shutil.move(str(d / "cover.jpg"), str(bf.free_path(d / "_papierkorb" / "cover.jpg")))
        shutil.copy2(src, d / "cover.jpg")
        print(f"cover.jpg = Variante {sys.argv[3].upper()} – jetzt: python tools/render.py --force")
        return
    import extras
    d, m = extras.find_beat(sys.argv[1])
    custom = sys.argv[sys.argv.index("--prompt") + 1] if "--prompt" in sys.argv else None
    ps = [custom] * 3 if custom else prompts(m.get("genre"), (m.get("upload") or {}).get("vibe", ""), 3, seed=m["name"])
    for letter, p in zip("ABC", ps):
        out = generate(p, d / f"cover_{letter}.jpg")
        print(f"  {out.name}: {p}")
    print("Ansehen, eine wählen: python tools/thumbgen.py pick NAME A|B|C")


if __name__ == "__main__":
    main()
