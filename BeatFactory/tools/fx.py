"""Bild-Effekte für Thumbnails (numpy + Pillow, keine Extra-Programme). Alle Funktionen: PIL.Image RGB -> PIL.Image RGB.

Die Rezepte (welche Effekte in welcher Reihenfolge mit welchen Stärken) stehen in tools/thumbstudio.py bzw. config.json.
"""
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont


def _arr(img):
    return np.asarray(img).astype(np.float32) / 255.0


def _img(a):
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))


def cover_crop(img, w=1280, h=720, focus=(0.5, 0.5)):
    """Auf 16:9 füllen und zuschneiden; focus = wo das Motiv sitzt (0..1)."""
    img = img.convert("RGB")
    s = max(w / img.width, h / img.height)
    img = img.resize((int(img.width * s + .5), int(img.height * s + .5)), Image.LANCZOS)
    l = int((img.width - w) * focus[0])
    t = int((img.height - h) * focus[1])
    return img.crop((l, t, l + w, t + h))


def grade(img, contrast=1.0, saturation=1.0, brightness=1.0, gamma=1.0):
    img = ImageEnhance.Contrast(img).enhance(contrast)
    img = ImageEnhance.Color(img).enhance(saturation)
    img = ImageEnhance.Brightness(img).enhance(brightness)
    if gamma != 1.0:
        img = _img(_arr(img) ** gamma)
    return img


def tint(img, shadows=(0, 0, 0), highlights=(0, 0, 0), strength=1.0):
    """Split-Toning: Schatten und Lichter getrennt einfärben (z. B. teal Schatten / orange Lichter)."""
    a = _arr(img)
    lum = (0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2])[..., None]
    sh = np.array(shadows, np.float32) / 255.0
    hi = np.array(highlights, np.float32) / 255.0
    a = a + strength * ((1 - lum) * sh + lum * hi)
    return _img(a)


def duotone(img, dark="#0a0f2c", light="#ff2a4d", mix=1.0):
    """Helligkeit auf zwei Farben abbilden (z. B. Navy -> Rot)."""
    a = _arr(img)
    lum = (0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2])[..., None]
    c1 = np.array(Image.new("RGB", (1, 1), dark).getpixel((0, 0)), np.float32) / 255
    c2 = np.array(Image.new("RGB", (1, 1), light).getpixel((0, 0)), np.float32) / 255
    d = c1 + (c2 - c1) * lum
    return _img(a * (1 - mix) + d * mix)


def accent_only(img, hue_center=0.0, hue_width=0.08, keep_sat=1.0):
    """Alles entsättigen außer einem Farbton (z. B. nur Rot behalten) – „Sin City“-Look."""
    hsv = np.asarray(img.convert("HSV")).astype(np.float32) / 255.0
    d = np.minimum(np.abs(hsv[..., 0] - hue_center), 1 - np.abs(hsv[..., 0] - hue_center))
    mask = np.clip(1 - (d - hue_width) / hue_width, 0, 1)
    hsv[..., 1] = hsv[..., 1] * mask * keep_sat
    return Image.fromarray((hsv * 255).astype(np.uint8), "HSV").convert("RGB")


def grain(img, amount=0.06, seed=None):
    a = _arr(img)
    rng = np.random.default_rng(seed)
    n = rng.normal(0, amount, a.shape[:2])[..., None]
    return _img(a + n)


def vignette(img, strength=0.55, radius=0.75):
    w, h = img.size
    y, x = np.ogrid[-1:1:complex(0, h), -1:1:complex(0, w)]
    r = np.sqrt((x * w / h) ** 2 + y ** 2) / (w / h)
    m = 1 - strength * np.clip((r - radius * 0.6) / (1 - radius * 0.6 + 1e-6), 0, 1) ** 1.6
    return _img(_arr(img) * m[..., None])


def chromatic(img, shift=4):
    r, g, b = img.split()
    r = ImageChops.offset(r, shift, 0)
    b = ImageChops.offset(b, -shift, 0)
    return Image.merge("RGB", (r, g, b))


def bloom(img, threshold=0.75, blur=25, strength=0.45):
    a = _arr(img)
    bright = np.clip((a - threshold) / (1 - threshold + 1e-6), 0, 1)
    glow = _arr(_img(bright).filter(ImageFilter.GaussianBlur(blur)))
    return _img(1 - (1 - a) * (1 - strength * glow))  # Screen-Blend


def scanlines(img, gap=4, darkness=0.18):
    a = _arr(img)
    a[::gap] *= (1 - darkness)
    return _img(a)


def blur_bg(img, radius=6):
    return img.filter(ImageFilter.GaussianBlur(radius))


def sharpen(img, amount=1.4):
    return ImageEnhance.Sharpness(img).enhance(amount)


def lowres(img, factor=3):
    """Absichtlich pixelig/„online“ (Hoodtrap/Jerk-Ästhetik)."""
    w, h = img.size
    return img.resize((w // factor, h // factor), Image.BILINEAR).resize((w, h), Image.NEAREST)


def border(img, width=10, color="#39FF14"):
    d = ImageDraw.Draw(img)
    w, h = img.size
    for i in range(width):
        d.rectangle([i, i, w - 1 - i, h - 1 - i], outline=color)
    return img


def letterbox(img, bar=0.1):
    """Kino-Balken oben/unten."""
    a = _arr(img)
    h = a.shape[0]
    b = int(h * bar)
    a[:b] = 0
    a[h - b:] = 0
    return _img(a)


def text(img, words, font_path, size=150, pos=(60, 120), anchor="la", fill="#FFFFFF", stroke=8, stroke_fill="#000000",
         glow=None, glow_blur=18, shadow=(6, 6), shadow_alpha=150, max_width=None, rotate=0):
    """Text mit Kontur, optional Glow (Farbe) und Schlagschatten. Schrumpft automatisch, wenn er zu breit ist."""
    if not words:
        return img
    w, h = img.size
    size_ = size
    while True:
        try:
            f = ImageFont.truetype(str(font_path), size_)
        except OSError:
            f = ImageFont.load_default(size=size_)
        box = ImageDraw.Draw(img).textbbox(pos, words, font=f, anchor=anchor, stroke_width=stroke)
        if not max_width or box[2] - box[0] <= max_width or size_ <= 40:
            break
        size_ = int(size_ * 0.9)
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    if shadow:
        d.text((pos[0] + shadow[0], pos[1] + shadow[1]), words, font=f, anchor=anchor, fill=(0, 0, 0, shadow_alpha),
               stroke_width=stroke, stroke_fill=(0, 0, 0, shadow_alpha))
    if glow:
        g = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(g).text(pos, words, font=f, anchor=anchor, fill=glow, stroke_width=stroke + 6, stroke_fill=glow)
        layer = Image.alpha_composite(layer, g.filter(ImageFilter.GaussianBlur(glow_blur)))
        d = ImageDraw.Draw(layer)
    d.text(pos, words, font=f, anchor=anchor, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)
    if rotate:
        layer = layer.rotate(rotate, resample=Image.BICUBIC, center=pos)
    out = Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")
    return out


def logo(img, path, corner="tl", size=110, margin=28, opacity=0.9):
    """Producer-Logo in eine feste Ecke (Serien-Wiedererkennung). Nie unten rechts (Zeitstempel)."""
    try:
        lg = Image.open(path).convert("RGBA")
    except OSError:
        return img
    lg.thumbnail((size, size))
    if opacity < 1:
        lg.putalpha(lg.getchannel("A").point(lambda v: int(v * opacity)))
    w, h = img.size
    x = margin if corner in ("tl", "bl") else w - lg.width - margin
    y = margin if corner in ("tl", "tr") else h - lg.height - margin
    base = img.convert("RGBA")
    base.alpha_composite(lg, (x, y))
    return base.convert("RGB")
