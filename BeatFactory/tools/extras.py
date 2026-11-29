"""Extras für den Verkauf.

  python tools/extras.py beatstars            -> state/beatstars_export.csv (Titel, BPM, Key, Genre, Mood, 3 Tags, Beschreibung)
  python tools/extras.py lease NAME TYP KÄUFER [--email x] [--preis 29.99]
        TYP: mp3 | wav | trackout | unlimited
        -> 01_beats/<beat>/Lease_<TYP>_<KÄUFER>.pdf  (Vorlage nach österreichischem Recht, mit Content-ID-Whitelisting)

Hinweis: Der Lease-Vertrag ist eine Vorlage, keine Rechtsberatung. Einmal von einer Stelle wie der AKM/austro mechana
oder einem Anwalt drüberschauen lassen, bevor du ihn breit verwendest.
"""
import argparse
import csv
import datetime as dt
import re
import sys

import bf

LICENSES = {
    "mp3": {"name": "MP3 Lease", "files": "MP3 (320 kbps, mit Voice-Tag-freier Version)", "streams": 100_000, "copies": 2_000,
            "videos": 1, "monetized_video": True, "radio": False, "price": 29.99},
    "wav": {"name": "WAV Lease", "files": "WAV (24 bit) + MP3", "streams": 250_000, "copies": 5_000, "videos": 1,
            "monetized_video": True, "radio": False, "price": 49.99},
    "trackout": {"name": "Trackout Lease", "files": "WAV + MP3 + einzelne Spuren (Stems)", "streams": 500_000, "copies": 10_000,
                 "videos": 2, "monetized_video": True, "radio": True, "price": 99.99},
    "unlimited": {"name": "Unlimited Lease", "files": "WAV + MP3 + Stems", "streams": None, "copies": None, "videos": None,
                  "monetized_video": True, "radio": True, "price": 199.99},
}


def find_beat(name):
    exact = bf.ROOT / "01_beats" / name
    if exact.is_dir() and (exact / "meta.json").exists():
        return exact, bf.read_json(exact / "meta.json")
    hits = [d for d in sorted((bf.ROOT / "01_beats").glob("*")) if d.is_dir() and name.lower().replace(" ", "") in d.name.lower()]
    if not hits:
        sys.exit(f"Kein Beat gefunden, der „{name}“ enthält.")
    return hits[-1], bf.read_json(hits[-1] / "meta.json")


def beatstars():
    cfg = bf.load_config()
    names = {k.lower(): v for k, v in cfg.get("display_names", {}).items()}
    out = bf.ROOT / "state" / "beatstars_export.csv"
    rows = 0
    with open(out, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Ordner", "Titel", "BPM", "Key", "Genre", "Mood", "Tag 1", "Tag 2", "Tag 3", "Beschreibung", "WAV", "MP3", "YouTube"])
        for d in sorted((bf.ROOT / "01_beats").glob("*")):
            m = bf.read_json(d / "meta.json") if d.is_dir() else None
            if not m:
                continue
            u = m.get("upload") or {}
            g = (cfg.get("genres") or {}).get(m.get("genre") or "", {})
            tags = [t for t in (u.get("tags") or []) if "type beat" in t][:3] or [f"{names.get(a, a)} type beat" for a in m.get("artists", [])][:3]
            vibe = u.get("vibe") or (re.search(r"\|\s*([A-Za-z]+)\s", u.get("title") or "") or [None, ""])[1]
            desc = f"{vibe} {g.get('label', m.get('genre') or '')} beat – {m['bpm']:g} BPM, {m['key']}. prod. {cfg.get('producer_name', '')}".strip()
            yt = (m.get("youtube") or {}).get("main")
            w.writerow([d.name, m["name"], f"{m['bpm']:g}", m["key"], g.get("label", m.get("genre")), vibe, *(tags + ["", "", ""])[:3],
                        desc, m["files"]["wav"], m["files"]["mp3"], f"https://youtu.be/{yt}" if yt else ""])
            rows += 1
    print(f"{rows} Beats -> {out}")


def lease(name, typ, buyer, email="", price=None):
    from fpdf import FPDF
    cfg = bf.load_config()
    d, m = find_beat(name)
    lic = dict(LICENSES[typ])
    lic.update((cfg.get("licenses") or {}).get(typ, {}))
    producer = cfg.get("producer_name", "")
    today = dt.date.today()
    price = price if price is not None else lic["price"]
    lim = lambda v, unit: "unbegrenzt" if v is None else f"bis zu {v:,} {unit}".replace(",", ".")
    samples = m.get("samples") or "keine"
    yt_channel = (cfg.get("links") or {}).get("youtube_channel", "") or "den YouTube-Kanal des Lizenzgebers"

    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(True, 18)
    fam = "Helvetica"
    for reg, bold in (("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
                      ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")):
        try:
            pdf.add_font("Body", "", reg)
            pdf.add_font("Body", "B", bold)
            pdf.add_font("Body", "I", reg)
            fam = "Body"
            break
        except Exception:
            continue
    if fam == "Helvetica":  # Notfall: Zeichen, die die PDF-Grundschrift nicht kann, ersetzen
        _mc, _cell = pdf.multi_cell, pdf.cell
        tr = str.maketrans({"„": '"', "“": '"', "”": '"', "–": "-", "·": "-", "’": "'"})
        pdf.multi_cell = lambda w, h, t="", *a, **k: _mc(w, h, t.translate(tr), *a, **k)
        pdf.cell = lambda w=0, h=0, t="", *a, **k: _cell(w, h, t.translate(tr), *a, **k)
    pdf.add_page()
    pdf.set_font(fam, "B", 18)
    pdf.cell(0, 10, "Lizenzvertrag (Lease) - nicht exklusiv", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(fam, "", 10)
    pdf.set_text_color(110)
    pdf.cell(0, 6, f"{lic['name']} · Vertragsdatum {today:%d.%m.%Y}", new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0)
    pdf.ln(4)

    def h(t):
        pdf.ln(2)
        pdf.set_font(fam, "B", 11)
        pdf.cell(0, 7, t, new_x="LMARGIN", new_y="NEXT")
        pdf.set_font(fam, "", 10)

    def p(t):
        pdf.multi_cell(0, 5.2, t)
        pdf.ln(1)

    h("1. Vertragsparteien")
    p(f"Lizenzgeber (Produzent): {producer}, {cfg.get('links', {}).get('email', '')}\n"
      f"Lizenznehmer: {buyer}{', ' + email if email else ''}")
    h("2. Vertragsgegenstand")
    p(f"Instrumental „{m['name']}“ ({m['bpm']:g} BPM, {m['key']}), produziert von {producer} („der Beat“). "
      f"Geliefert werden: {lic['files']}. Lizenzgebühr: {price:.2f} (einmalig, bereits bezahlt).")
    h("3. Eingeräumte Rechte (Werknutzungsbewilligung, nicht exklusiv)")
    p("Der Lizenzgeber erteilt dem Lizenznehmer das nicht exklusive, nicht übertragbare Recht, den Beat für die Aufnahme "
      "EINES neuen Songs zu nutzen und diesen Song zu veröffentlichen:\n"
      f"- Streams auf allen Plattformen: {lim(lic['streams'], 'Streams')}\n"
      f"- Verkäufe/Downloads: {lim(lic['copies'], 'Einheiten')}\n"
      f"- Musikvideos: {'unbegrenzt' if lic['videos'] is None else lic['videos']} (monetarisiert: {'ja' if lic['monetized_video'] else 'nein'})\n"
      f"- Radio/TV-Ausstrahlung: {'ja' if lic['radio'] else 'nein'}\n"
      "Die Lizenz gilt weltweit und zeitlich unbegrenzt, solange die Grenzen eingehalten werden. Werden sie überschritten, "
      "ist eine höhere Lizenz zu erwerben.")
    h("4. Urheberrecht und Credits")
    p(f"Alle Rechte am Beat bleiben beim Lizenzgeber (§ 24 UrhG: Werknutzungsbewilligung, keine Übertragung des Urheberrechts). "
      f"Der Lizenzgeber darf den Beat weiterhin an Dritte lizenzieren und selbst nutzen. Der Song ist mit „prod. {producer}“ "
      "zu kennzeichnen (Titel oder Credits auf allen Plattformen). Urheberanteile (Komposition) werden bei einer Anmeldung bei "
      "einer Verwertungsgesellschaft (z. B. AKM) 50/50 zwischen Lizenzgeber und Lizenznehmer geteilt, sofern nicht schriftlich anders vereinbart.")
    h("5. YouTube Content ID - wichtig")
    p("Der Lizenznehmer darf den Beat bzw. den Song NICHT in YouTube Content ID oder vergleichbaren Systemen (z. B. über "
      "Vertriebe wie DistroKid, TuneCore, Amuse) registrieren lassen, soweit dies den Beat selbst betrifft. Wird der Song über "
      f"einen Vertrieb in Content ID eingetragen, ist der Lizenznehmer verpflichtet, {yt_channel} sowie das Originalvideo des Beats "
      "beim Vertrieb freizugeben (Whitelisting) bzw. Claims gegen den Lizenzgeber umgehend zurückzuziehen. Claims gegen das "
      "Originalvideo des Lizenzgebers gelten als Vertragsverletzung.")
    h("6. Samples")
    p(f"Angabe des Lizenzgebers zu Samples im Beat: {samples}. Der Lizenzgeber sichert zu, dass der Beat keine ungeklärten "
      "Fremdaufnahmen enthält, soweit oben nichts anderes angegeben ist.")
    h("7. Verbote")
    p("Nicht erlaubt: den Beat ohne neue Gesangsaufnahme (als Instrumental) zu veröffentlichen oder zu verkaufen; den Beat "
      "weiterzulizenzieren; ihn als eigene Produktion auszugeben.")
    h("8. Exklusivrechte")
    p("Erwirbt eine dritte Person später die Exklusivrechte, bleibt diese Lizenz für den bereits veröffentlichten Song "
      "im vereinbarten Umfang gültig.")
    h("9. Schlussbestimmungen")
    p("Es gilt österreichisches Recht unter Ausschluss der Verweisungsnormen und des UN-Kaufrechts. Gerichtsstand ist Wien, "
      "soweit gesetzlich zulässig; zwingende Verbraucherschutzbestimmungen bleiben unberührt. Änderungen bedürfen der Schriftform. "
      "Sollte eine Bestimmung unwirksam sein, bleibt der Rest gültig.")
    pdf.ln(8)
    y = pdf.get_y()
    pdf.line(15, y + 12, 90, y + 12)
    pdf.line(115, y + 12, 195, y + 12)
    pdf.set_xy(15, y + 13)
    pdf.cell(75, 5, f"Lizenzgeber ({producer})")
    pdf.set_xy(115, y + 13)
    pdf.cell(80, 5, f"Lizenznehmer ({buyer})")
    pdf.ln(12)
    pdf.set_font(fam, "I", 8)
    pdf.set_text_color(130)
    pdf.multi_cell(0, 4, "Vorlage, keine Rechtsberatung. Kleinunternehmer gemäß § 6 Abs. 1 Z 27 UStG - keine Umsatzsteuer ausgewiesen.")
    safe = re.sub(r"[^A-Za-z0-9]+", "_", buyer)[:30]
    out = d / f"Lease_{typ}_{safe}.pdf"
    pdf.output(str(out))
    print(f"PDF -> {out}")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["beatstars", "lease"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--email", default="")
    ap.add_argument("--preis", type=float, default=None)
    a = ap.parse_args()
    if a.cmd == "beatstars":
        beatstars()
    else:
        if len(a.args) < 3 or a.args[1] not in LICENSES:
            sys.exit("Aufruf: python tools/extras.py lease NAME mp3|wav|trackout|unlimited KÄUFER")
        lease(a.args[0], a.args[1], " ".join(a.args[2:]), a.email, a.preis)


if __name__ == "__main__":
    main()
