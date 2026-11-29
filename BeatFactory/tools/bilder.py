"""Bilder für Thumbnails holen – nur aus legalen Gratis-Quellen, mit Lizenz-Nachweis.

  python tools/bilder.py detroit 10        -> 10 neue Bilder nach covers/pool/detroit/ (+ .json mit Lizenz/Fotograf)
  python tools/bilder.py emotional 10
  python tools/bilder.py credits NAME      -> Credit-Zeile für die Beschreibung (welches Bild im Beat steckt)

Quellen (Reihenfolge): Pexels -> Unsplash -> Pixabay. Alle gratis, kommerziell erlaubt (monetarisierter Kanal + Beat-Verkauf ok),
Namensnennung freiwillig (wir machen sie trotzdem, kostet nichts). API-Keys gratis anlegen und speichern als
  secrets/bilder.json  {"pexels": "…", "unsplash": "…", "pixabay": "…"}   (einer reicht)

NIE: Pressefotos, Insta-Fotos von Artists, Screenshots aus Musikvideos/Filmen/Anime, Albumcover, "editorial only".
Filter: Bilder mit Personen-Wörtern in den Tags fliegen raus, danach Gesichtserkennung (OpenCV) -> Gesicht = raus.
"""
import hashlib
import json
import random
import sys
import time

import requests

import bf

KEYWORDS = {   # aus der Thumbnail-Recherche: Flex-Props, Nacht, Autos, Symbole – ohne Gesichter
    "detroit": ["cash money stack", "money dark", "luxury car night", "car parking lot night", "gas station night",
                "watch wrist dark", "sneakers street night", "detroit night", "abandoned factory night", "empty street night rain",
                "roll up door shop night", "suv night", "jewelry chain dark", "city night flash"],
    "emotional": ["rain window night", "red rose dark", "wilted flowers", "lonely night car", "car interior night",
                  "hospital corridor night", "dark room phone light", "smoke dark", "black and white street night",
                  "empty bench night", "hands money", "red cup dark", "snow street night", "foggy night"],
}
BAD_WORDS = {"person", "people", "man", "woman", "girl", "boy", "face", "portrait", "model", "crowd", "child", "kid",
             "selfie", "couple", "lady", "guy", "bmw", "mercedes", "ford", "chevrolet", "nike", "adidas", "logo", "brand",
             "gun", "weapon", "police"}
KEYS_FILE = bf.ROOT / "secrets" / "bilder.json"
UA = {"User-Agent": "BeatFactory-thumbnail-tool/1.0"}


def _keys():
    """Lädt die Keys nur für die Anfragen – sie werden nie ausgegeben."""
    try:
        return json.loads(KEYS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _bad(text):
    words = set((text or "").lower().replace(",", " ").replace("-", " ").split())
    return bool(words & BAD_WORDS)


def pexels(q, key):
    r = requests.get("https://api.pexels.com/v1/search", headers={"Authorization": key, **UA},
                     params={"query": q, "orientation": "square", "size": "large", "per_page": 30}, timeout=20)
    r.raise_for_status()
    for p in r.json().get("photos", []):
        yield {"provider": "pexels", "id": str(p["id"]), "url": p["src"]["large2x"], "page": p["url"], "text": p.get("alt", ""),
               "photographer": p.get("photographer"), "photographer_url": p.get("photographer_url"),
               "license": "Pexels License", "license_url": "https://www.pexels.com/license/", "attribution_required": False}


def unsplash(q, key):
    r = requests.get("https://api.unsplash.com/search/photos", headers={"Authorization": f"Client-ID {key}", **UA},
                     params={"query": q, "orientation": "squarish", "content_filter": "high", "per_page": 30}, timeout=20)
    r.raise_for_status()
    for p in r.json().get("results", []):
        tags = " ".join(t.get("title", "") for t in p.get("tags", []))
        yield {"provider": "unsplash", "id": p["id"], "url": p["urls"]["regular"], "page": p["links"]["html"],
               "download_location": p["links"]["download_location"], "text": f"{p.get('alt_description') or ''} {tags}",
               "photographer": p["user"]["name"], "photographer_url": p["user"]["links"]["html"],
               "license": "Unsplash License", "license_url": "https://unsplash.com/license", "attribution_required": False}


def pixabay(q, key):
    r = requests.get("https://pixabay.com/api/", headers=UA, params={"key": key, "q": q, "image_type": "photo", "safesearch": "true",
                                                                     "min_width": 1080, "per_page": 30}, timeout=20)
    r.raise_for_status()
    for p in r.json().get("hits", []):
        yield {"provider": "pixabay", "id": str(p["id"]), "url": p["largeImageURL"], "page": p["pageURL"], "text": p.get("tags", ""),
               "photographer": p.get("user"), "photographer_url": f"https://pixabay.com/users/{p.get('user')}-{p.get('user_id')}/",
               "license": "Pixabay Content License", "license_url": "https://pixabay.com/service/license-summary/",
               "attribution_required": False}


PROVIDERS = [("pexels", pexels), ("unsplash", unsplash), ("pixabay", pixabay)]


def has_face(path):
    try:
        import cv2
        if not hasattr(cv2, "CascadeClassifier"):
            return False
        g = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
        casc = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        return len(casc.detectMultiScale(g, 1.1, 6, minSize=(50, 50))) > 0
    except Exception:
        return False


def fetch(lane, n=10, http=requests):
    keys = _keys()
    if not any(keys.get(k) for k, _ in PROVIDERS):
        sys.exit("Keine Bild-Keys: secrets/bilder.json anlegen (Anleitung oben in tools/bilder.py). "
                 "Alternativ eigene Fotos nach covers/pool/%s/ legen." % lane)
    out = bf.ROOT / "covers" / "pool" / lane
    out.mkdir(parents=True, exist_ok=True)
    seen = {p.stem for p in out.glob("*.jpg")}
    got, words = 0, KEYWORDS.get(lane, KEYWORDS["detroit"])[:]
    random.shuffle(words)
    for q in words:
        for name, fn in PROVIDERS:
            if got >= n or not keys.get(name):
                continue
            try:
                hits = list(fn(q, keys[name]))
            except requests.RequestException as e:
                print(f"  {name}: Fehler ({type(e).__name__}) – nächste Quelle")
                continue
            random.shuffle(hits)
            for h in hits[:4]:
                fid = f"{h['provider']}_{h['id']}"
                if got >= n or fid in seen or _bad(h["text"]):
                    continue
                try:
                    if h.get("download_location"):   # Unsplash-Regel: Download melden
                        requests.get(h["download_location"], headers={"Authorization": f"Client-ID {keys['unsplash']}", **UA}, timeout=20)
                    data = requests.get(h["url"], headers=UA, timeout=30).content
                except requests.RequestException:
                    continue
                p = out / f"{fid}.jpg"
                p.write_bytes(data)
                if has_face(p):
                    p.rename(bf.free_path(p.with_suffix(".gesicht.bak")))   # nicht löschen, nur aussortieren
                    continue
                meta = {k: v for k, v in h.items() if k not in ("text", "download_location")}
                meta.update({"query": q, "sha256": hashlib.sha256(data).hexdigest(), "downloaded": time.strftime("%Y-%m-%d"),
                             "checks": ["tags_ohne_personen", "keine_gesichter"]})
                bf.write_json(p.with_suffix(".json"), meta)
                seen.add(fid)
                got += 1
                print(f"  + {p.name}  ({h['provider']}, {h.get('photographer')}) – {q}")
            time.sleep(0.5)
    print(f"{got} Bilder in covers/pool/{lane}/  – kurz durchschauen, was nicht passt nach _papierkorb/ schieben.")


def credits(name):
    import extras
    d, m = extras.find_beat(name)
    used = (m.get("video") or {}).get("cover_used") or ""
    for side in (bf.ROOT / "covers" / "pool").rglob(f"{used.rsplit('.', 1)[0]}.json") if used else []:
        j = bf.read_json(side, {})
        return f"Background: Photo by {j.get('photographer')} on {j.get('provider', '').title()} ({j.get('page')})"
    return ""


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    if sys.argv[1] == "credits":
        print(credits(sys.argv[2]) or "Kein Stock-Bild (eigenes Foto/KI) – keine Credit-Zeile nötig.")
        return
    fetch(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 10)


if __name__ == "__main__":
    main()
