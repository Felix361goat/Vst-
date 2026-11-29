"""Thumbnail-Hintergründe per KI – kostenlos über Cloudflare Workers AI (10.000 „Neurons“/Tag gratis ≈ 100+ Bilder).

  python tools/thumbgen.py BEATNAME            -> 3 Varianten für den Beat (cover_A/B/C.jpg im Beat-Ordner), du wählst eine
  python tools/thumbgen.py BEATNAME --prompt "rainy detroit street at night, neon red, no people"
  python tools/thumbgen.py pool 10 detroit     -> 10 Bilder auf Vorrat in covers/pool/detroit/

Einrichten (einmal, gratis): cloudflare.com -> Konto -> „Workers AI“ -> API-Token mit Recht „Workers AI“ erstellen.
Dann secrets/cloudflare.json anlegen:  {"account_id": "…", "api_token": "…"}   (wird nie ausgegeben)

Regeln (Styleguide + YouTube): KEINE Menschen/Gesichter, keine echten Artists, keine Logos/Marken, keine Waffen/Gewalt.
Ein Hauptmotiv (Geld, Auto, Becher, Rose, Person von hinten), Handy-/Blitz-Look bzw. Schwarz-Weiß mit Korn. Volle KI-Hintergründe brauchen laut YouTube kein „KI“-Label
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
SAFE = ("no visible faces, no identifiable people, no celebrities, no text, no letters, no logos, no brand names, "
        "no license plates, no weapons, single clear subject in the center, square composition")
# Motive aus der Thumbnail-Recherche (docs/THUMBNAILS.md): Flex-Props / Symbole, Handy-Look bzw. S/W mit Korn, keine Gesichter
SCENES = {
    "detroit": ["a stack of cash in a white styrofoam takeout tray on a car seat, candid phone photo with on-camera flash at night",
                "an iced-out watch on a wrist resting on a steering wheel, dashboard {accent} glow, phone flash photo",
                "a dark SUV parked at an empty gas station at night, harsh flash, slightly crushed blacks",
                "a person in a black hoodie seen from behind in front of a closed roll-up shop shutter at night, flash photo",
                "fanned out cash on black marble, flash photo, amateur Instagram look",
                "a styrofoam cup in a car cupholder at night, {accent} dashboard lights, grainy phone photo"],
    "emotional": ["a red cup in a dark car interior, only dashboard light, black and white film photo with heavy grain except the red cup",
                  "a single wilted red rose on a wet window sill at night, rain, low-key, grainy",
                  "a person sitting on a bed with hands covering the face, face hidden, black and white, heavy film grain",
                  "an empty back seat of a car at night, rain on the window, {accent} city lights blurred, melancholic",
                  "a hand holding cash in front of a face so the face is completely hidden, black and white, grain",
                  "a hospital corridor at night with one flickering light, low-key, grainy film"],
}
ACCENTS = ["neon red", "icy blue", "acid green", "deep purple", "hot pink", "amber orange"]


def creds():
    p = bf.ROOT / "secrets" / "cloudflare.json"
    if not p.exists():
        sys.exit("secrets/cloudflare.json fehlt – siehe Anleitung oben (kostenloses Cloudflare-Konto, Workers AI Token).")
    c = json.loads(p.read_text(encoding="utf-8"))
    return c["account_id"], c["api_token"]


def generate(prompt, out, w=1024, h=1024):   # quadratisch: Thumbnail-Studio setzt es mittig auf Schwarz
    acc, tok = creds()
    full = f"{prompt}. {SAFE}"
    try:  # flux-2-klein: multipart, beliebige Größe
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
        pool = bf.ROOT / "covers" / "pool" / lane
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
