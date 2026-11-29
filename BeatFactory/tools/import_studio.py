"""Importe, die es nicht per API gibt.

  python tools/import_studio.py reach <datei.zip|Table data.csv> [--period "28 Tage bis 2026-11-29"]
      YouTube Studio -> Analytics -> Erweiterter Modus -> Export (Inhalt, Impressionen, CTR).
      Nur nötig, solange die Reporting API noch keine Daten liefert.
  python tools/import_studio.py sales <beatstars_export.csv>
      BeatStars hat keine öffentliche API -> CSV aus BeatStars Studio (Sales / Orders).

Header werden auf Englisch UND Deutsch erkannt, Komma- und Punkt-Dezimalzahlen gehen beide.
"""
import argparse
import csv
import datetime as dt
import io
import re
import sys
import zipfile
from pathlib import Path

import store

VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
H = {  # Spalten-Synonyme (klein geschrieben, ohne Sonderzeichen)
    "content": ["content", "inhalt", "video", "video id", "videoid"],
    "title": ["video title", "videotitel", "titel", "title"],
    "impressions": ["impressions", "impressionen"],
    "ctr": ["impressions clickthrough rate", "impressions click-through rate", "click-through rate", "klickrate der impressionen",
            "ctr", "klickrate"],
    "views": ["views", "aufrufe"],
}
SALES = {
    "date": ["date", "order date", "datum", "created at", "purchase date"],
    "beat": ["beat", "track", "title", "item", "product", "track title", "titel"],
    "license": ["license", "licence", "lizenz", "contract", "license type"],
    "amount": ["amount", "total", "price", "net", "earnings", "revenue", "betrag", "summe", "your earnings"],
    "currency": ["currency", "währung"],
    "buyer": ["buyer", "customer", "client", "kunde", "käufer", "email", "buyer email"],
    "order": ["order id", "order", "id", "transaction id", "bestellnummer"],
}


def norm(h):
    return re.sub(r"[^a-zäöüß ]", "", (h or "").lower().replace("-", " ")).strip()


def find_col(headers, names):
    hs = [norm(h) for h in headers]
    for n in names:
        for i, h in enumerate(hs):
            if h == n:
                return i
    for n in names:
        for i, h in enumerate(hs):
            if n in h:
                return i
    return None


def number(s, integer=False):
    s = (s or "").strip().replace("%", "").replace(" ", "").replace("€", "").replace("$", "").replace(" ", "")
    if not s or s in ("–", "-"):
        return None
    if integer:  # Zählwerte (Impressionen, Aufrufe): . und , sind Tausendertrennzeichen
        s = s.replace(".", "").replace(",", "")
        return float(s) if s.isdigit() else None
    if "," in s and "." in s:  # 1.234,5 oder 1,234.5
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".") if len(s.split(",")[-1]) != 3 else s.replace(",", "")
    try:
        return float(s)
    except ValueError:
        return None


def read_table(path):
    p = Path(path)
    if p.suffix.lower() == ".zip":
        with zipfile.ZipFile(p) as z:
            name = next((n for n in z.namelist() if "table" in n.lower() or "tabelle" in n.lower()), None) \
                or next(n for n in z.namelist() if n.lower().endswith(".csv"))
            raw = z.read(name).decode("utf-8-sig", errors="replace")
    else:
        raw = p.read_text(encoding="utf-8-sig", errors="replace")
    try:
        dialect = csv.Sniffer().sniff(raw[:3000], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    rows = list(csv.reader(io.StringIO(raw), dialect))
    return rows[0], rows[1:]


def import_reach(path, period):
    headers, rows = read_table(path)
    ci, ii, ri = find_col(headers, H["content"]), find_col(headers, H["impressions"]), find_col(headers, H["ctr"])
    if ii is None or ri is None:
        sys.exit(f"Keine Spalten für Impressionen/CTR gefunden. Gefundene Spalten: {headers}\n"
                 "-> Im erweiterten Modus die Messwerte 'Impressionen' und 'Klickrate der Impressionen' hinzufügen.")
    n = 0
    now = dt.datetime.now().isoformat(timespec="seconds")
    with store.tx() as c:
        for r in rows:
            vid = r[ci].strip() if ci is not None and ci < len(r) else ""
            if not VIDEO_ID.match(vid):  # Zeile "Gesamt"/"Total" überspringen
                continue
            imp, ctr = number(r[ii], integer=True), number(r[ri])
            if imp is None:
                continue
            c.execute("INSERT OR REPLACE INTO reach_csv VALUES(?,?,?,?,?)",
                      (vid, period, int(imp), (ctr / 100) if ctr is not None else None, now))
            n += 1
    store.log("import_reach", True, f"{n} Videos aus {Path(path).name}")
    print(f"{n} Videos mit Impressionen/CTR importiert (Zeitraum: {period}).")


def import_sales(path):
    headers, rows = read_table(path)
    col = {k: find_col(headers, v) for k, v in SALES.items()}
    if col["amount"] is None or col["beat"] is None:
        sys.exit(f"Spalten für Betrag/Beat nicht gefunden. Gefundene Spalten: {headers}")
    n = 0
    with store.tx() as c:
        for r in rows:
            get = lambda k: (r[col[k]].strip() if col[k] is not None and col[k] < len(r) else "")
            amt = number(get("amount"))
            if amt is None:
                continue
            ext = get("order") or f"{get('date')}|{get('beat')}|{amt}"
            cur = c.execute("INSERT OR IGNORE INTO sales(date, beat, license, amount, currency, buyer, source, external_id) "
                            "VALUES(?,?,?,?,?,?,?,?)", (get("date")[:10], get("beat"), get("license"), amt,
                                                        get("currency") or "USD", get("buyer"), "beatstars", ext))
            n += cur.rowcount
    store.log("import_sales", True, f"{n} neue Verkäufe aus {Path(path).name}")
    print(f"{n} neue Verkäufe importiert (Duplikate übersprungen).")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=["reach", "sales"])
    ap.add_argument("file")
    ap.add_argument("--period", default=f"Export {dt.date.today().isoformat()}")
    a = ap.parse_args()
    import_reach(a.file, a.period) if a.kind == "reach" else import_sales(a.file)


if __name__ == "__main__":
    main()
