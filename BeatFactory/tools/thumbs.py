"""Thumbnail-Merkmale messen (für Labor, Backtest und Prüfer).

  python tools/thumbs.py features              -> alle Markt-Thumbnails analysieren (state/market_thumbs)
  python tools/thumbs.py check BILD.jpg        -> ein Thumbnail messen + mit den Gewinnern vergleichen
  python tools/thumbs.py sheet [lane] [hits|normal]  -> Kontaktbogen (Raster) zum Ansehen für den Thumbnail-Analysten

Gemessen (alles auf 1280×720 normiert): Helligkeit, Kontrast, Farbigkeit (Hasler-Süsstrunk), Sättigung, Neon-Anteil,
Hauptfarbton, Kanten-Dichte (Unruhe), Text-Fläche (MSER, ohne OCR), Gesichter (Anzahl, Größe), Motiv-Größe (Saliency),
Vignette (dunkle Ecken), Belegung unten rechts (Zeitstempel), Lesbarkeit klein (168×94).
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

import bf

FEATURES = ["brightness", "contrast", "colorfulness", "saturation", "neon_share", "hue", "edge_density", "text_area",
            "text_blocks", "faces", "face_share", "subject_share", "vignette", "bottom_right_busy", "small_contrast"]


def _cv():
    try:
        import cv2
        return cv2
    except ImportError:
        return None


def subject_share(rgb, cv2):
    """Anteil der Bildfläche, den das Hauptmotiv einnimmt: Pixel, die sich farblich deutlich vom Rand (= Hintergrund) abheben."""
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    h, w = lab.shape[:2]
    b = max(8, h // 20)
    border = np.concatenate([lab[:b].reshape(-1, 3), lab[-b:].reshape(-1, 3), lab[:, :b].reshape(-1, 3), lab[:, -b:].reshape(-1, 3)])
    dist = np.linalg.norm(lab - np.median(border, axis=0), axis=2)
    d8 = np.clip(dist / (dist.max() + 1e-6) * 255, 0, 255).astype(np.uint8)
    d8 = cv2.GaussianBlur(d8, (0, 0), 5)
    _, th = cv2.threshold(d8, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    n, lab_, st, _ = cv2.connectedComponentsWithStats(th)
    return float(max((st[i][4] for i in range(1, n)), default=0) / (h * w))


def measure(path):
    img = Image.open(path).convert("RGB").resize((1280, 720))
    a = np.asarray(img).astype(np.float32)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    rg, yb = r - g, 0.5 * (r + g) - b
    hsv = np.asarray(img.convert("HSV")).astype(np.float32) / 255.0
    s, v = hsv[..., 1], hsv[..., 2]
    f = {
        "brightness": float(lum.mean() / 255),
        "contrast": float(lum.std() / 255),
        "colorfulness": float(np.sqrt(rg.std() ** 2 + yb.std() ** 2) + 0.3 * np.sqrt(rg.mean() ** 2 + yb.mean() ** 2)) / 255,
        "saturation": float(s.mean()),
        "neon_share": float(((s > 0.8) & (v > 0.8)).mean()),
        "hue": float(np.median(hsv[..., 0][s > 0.35]) * 360) if (s > 0.35).any() else None,
    }
    h, w = lum.shape
    corners = np.concatenate([lum[:h // 7, :w // 7].ravel(), lum[:h // 7, -w // 7:].ravel(), lum[-h // 7:, :w // 7].ravel(), lum[-h // 7:, -w // 7:].ravel()])
    center = lum[h // 3:2 * h // 3, w // 3:2 * w // 3]
    f["vignette"] = float(corners.mean() / (center.mean() + 1e-6))
    small = np.asarray(img.resize((168, 94)).convert("L")).astype(np.float32)
    f["small_contrast"] = float(small.std() / 255)
    cv2 = _cv()
    if cv2 is not None:
        gray = lum.astype(np.uint8)
        edges = cv2.Canny(gray, 100, 200)
        f["edge_density"] = float((edges > 0).mean())
        br = edges[int(h * 0.85):, int(w * 0.8):]
        f["bottom_right_busy"] = float((br > 0).mean())
        try:  # Text grob ohne OCR: MSER-Regionen mit buchstabenartiger Form, zu Blöcken gruppiert
            mser = cv2.MSER_create(delta=5, min_area=60, max_area=8000)
            regions, boxes = mser.detectRegions(gray)
            mask = np.zeros_like(gray)
            for (x, y, bw, bh) in boxes:
                if 0.1 < bw / max(bh, 1) < 2.5 and 12 < bh < 220:
                    mask[y:y + bh, x:x + bw] = 255
            mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((9, 25), np.uint8))
            n, lab, st, _ = cv2.connectedComponentsWithStats(mask)
            blocks = [st[i] for i in range(1, n) if st[i][2] > 2.0 * st[i][3] and st[i][4] > 1500]
            f["text_blocks"] = len(blocks)
            f["text_area"] = float(sum(bk[4] for bk in blocks) / (h * w))
        except Exception:
            f["text_blocks"], f["text_area"] = None, None
        if hasattr(cv2, "CascadeClassifier"):
            casc = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
            faces = casc.detectMultiScale(gray, 1.1, 6, minSize=(50, 50))
            f["faces"] = int(len(faces))
            f["face_share"] = float(max((fw * fh for (_, _, fw, fh) in faces), default=0) / (h * w))
        f["subject_share"] = subject_share(np.asarray(img), cv2)
    for k in FEATURES:
        f.setdefault(k, None)
    return f


def compute_market():
    import market
    c = market.db()
    done = {r[0] for r in c.execute("SELECT video_id FROM thumb_features")}
    todo = [p for p in market.THUMB_DIR.glob("*.jpg") if p.stem not in done]
    for i, p in enumerate(todo):
        try:
            f = measure(p)
        except Exception:
            continue
        with c:
            c.execute("INSERT OR REPLACE INTO thumb_features VALUES(?,?,datetime('now','localtime'))", (p.stem, json.dumps(f)))
        if i % 100 == 99:
            print(f"  {i + 1}/{len(todo)}")
    c.close()
    print(f"  {len(todo)} Thumbnails analysiert")


def check(path):
    """Eigenes Thumbnail gegen die Merkmals-Spannen der Gewinner (25.–75. Perzentil) vergleichen."""
    f = measure(path)
    rules = bf.read_json(bf.ROOT / "state" / "learned_rules.json", {}) or {}
    ranges = (rules.get("thumbnail_ranges") or {})
    notes = []
    for k, (lo, hi) in ranges.items():
        v = f.get(k)
        if v is None:
            continue
        if v < lo:
            notes.append(f"{k} niedriger als bei den Gewinnern ({v:.3f} < {lo:.3f})")
        elif v > hi:
            notes.append(f"{k} höher als bei den Gewinnern ({v:.3f} > {hi:.3f})")
    if f.get("bottom_right_busy") and f["bottom_right_busy"] > 0.08:
        notes.append("unten rechts viel los – dort liegt YouTubes Zeitstempel")
    if f.get("small_contrast") is not None and f["small_contrast"] < 0.12:
        notes.append("auf dem Handy (klein) wenig Kontrast – wirkt matschig")
    return {"features": f, "notes": notes, "based_on": rules.get("thumbnail_ranges_n")}


def contact_sheet(lane=None, which="hits", n=24, out=None):
    """Raster aus Thumbnails (6×4) – der Thumbnail-Analyst schaut sich das als ein Bild an."""
    import backtest
    data = backtest.dataset()
    rows = [d for d in data if (lane is None or d["lane"] == lane)]
    rows = [d for d in rows if (d["hit"] if which == "hits" else not d["hit"])]
    rows.sort(key=lambda d: -d["perf"] if which == "hits" else abs(d["perf"]))
    import market
    paths = [market.THUMB_DIR / f"{d['video_id']}.jpg" for d in rows]
    paths = [p for p in paths if p.exists()][:n]
    if not paths:
        print("Keine Thumbnails – erst market.py collect + backtest.")
        return None
    cols, tw, th = 6, 320, 180
    sheet = Image.new("RGB", (cols * tw, ((len(paths) + cols - 1) // cols) * th), "#111")
    for i, p in enumerate(paths):
        sheet.paste(Image.open(p).convert("RGB").resize((tw, th)), ((i % cols) * tw, (i // cols) * th))
    out = out or bf.ROOT / "state" / f"kontaktbogen_{lane or 'alle'}_{which}.jpg"
    sheet.save(out, quality=88)
    print(f"Kontaktbogen -> {out}")
    return out


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "features"
    if cmd == "features":
        compute_market()
    elif cmd == "check":
        print(json.dumps(check(sys.argv[2]), ensure_ascii=False, indent=1))
    elif cmd == "sheet":
        contact_sheet(sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] != "alle" else None, sys.argv[3] if len(sys.argv) > 3 else "hits")


if __name__ == "__main__":
    main()
