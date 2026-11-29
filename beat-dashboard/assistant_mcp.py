"""Sprach-Assistent für Claude Desktop: Aufgaben, Content-Plan, Drehs, Leads und Verkäufe per Sprache eintragen.

Du sagst in Claude (Mikrofon oder Win+H): „Erinner mich Freitag 18 Uhr, die Drum-Sets zu bauen“,
„Trag ein: Samstag Dreh mit Yung X in Mödling um 14 Uhr“, „Lead Pizzeria Roma hat geantwortet“,
„Ich hab LOCKED als MP3-Lease für 30 Euro verkauft“, „Was steht heute an?“.

Läuft lokal (stdio), schreibt nur in beat-dashboard/data/dashboard.db und BeatFactory/state/beatfactory.db (Verkäufe).
Kein Internet, kein YouTube, liest nie secrets/. Löscht nichts.
Einrichten: BeatFactory/EINRICHTEN_CLAUDE_VERBINDUNG.bat (trägt beide Server in Claude Desktop ein).
"""
import datetime as dt
import json
import os
import sqlite3
from pathlib import Path

try:
    from mcp.server.mcpserver import MCPServer as _Server  # mcp >= 2
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as _Server

ROOT = Path(__file__).resolve().parent
DB = ROOT / "data" / "dashboard.db"
BF = Path(os.environ.get("BEATFACTORY_DIR") or ROOT.parent / "BeatFactory")
PLATFORMS = {"yt_beat": "YouTube Beat", "yt_short": "YouTube Short", "ig_reel": "Instagram Reel", "ig_post": "Instagram Post", "tiktok": "TikTok"}
LEAD_STATUS = ["neu", "recherchiert", "angeschrieben", "kontaktiert", "geantwortet", "gespraech", "angebot", "gebucht", "geliefert",
               "retainer", "kein_interesse"]
WEEKDAYS = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]

mcp = _Server("assistent")


def _db():
    DB.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB, timeout=10)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    for schema in ("aufgaben", "content", "shoots", "leads"):   # Tabellen anlegen, falls das Dashboard noch nie lief
        p = ROOT / "app" / "modules" / schema / "schema.sql"
        if p.exists():
            c.executescript(p.read_text(encoding="utf-8"))
    return c


def _date(s):
    """JJJJ-MM-TT, TT.MM.(JJJJ) oder Wörter: heute, morgen, übermorgen, Montag … Sonntag, „nächsten Freitag“."""
    if not s:
        return None
    s = s.strip().lower()
    t = dt.date.today()
    words = {"heute": 0, "today": 0, "morgen": 1, "tomorrow": 1, "übermorgen": 2, "uebermorgen": 2}
    if s in words:
        return (t + dt.timedelta(days=words[s])).isoformat()
    w = s.split()[-1]   # „nächsten Freitag“ = der kommende Freitag
    for i, name in enumerate(WEEKDAYS):
        if w in (name.lower(), name.lower()[:2]):
            ahead = (i - t.weekday()) % 7 or 7
            return (t + dt.timedelta(days=ahead)).isoformat()
    try:
        return dt.date.fromisoformat(s).isoformat()
    except ValueError:
        pass
    parts = [x for x in s.replace("/", ".").split(".") if x]
    if len(parts) in (2, 3) and all(x.isdigit() for x in parts):
        y = int(parts[2]) if len(parts) == 3 else t.year
        y = y + 2000 if y < 100 else y
        d = dt.date(y, int(parts[1]), int(parts[0]))
        if len(parts) == 2 and d < t:
            d = d.replace(year=t.year + 1)
        return d.isoformat()
    raise ValueError(f"Datum „{s}“ nicht verstanden – bitte JJJJ-MM-TT (heute ist {t.isoformat()}, {WEEKDAYS[t.weekday()]}).")


def _safe(fn):
    """Eingabefehler als verständliche Antwort zurückgeben statt als Absturz."""
    import functools

    @functools.wraps(fn)
    def wrap(*a, **k):
        try:
            return fn(*a, **k)
        except ValueError as e:
            return {"ok": False, "hinweis": str(e)}
    return wrap


def _time(s):
    s = (s or "").strip()
    if not s:
        return ""
    try:
        h, m = (s.replace(".", ":").split(":") + ["0"])[:2]
        return f"{int(h):02d}:{int(m):02d}"
    except ValueError:
        raise ValueError(f"Uhrzeit „{s}“ bitte als HH:MM.")


def _human(d):
    if not d:
        return "ohne Datum"
    x = dt.date.fromisoformat(d)
    return f"{WEEKDAYS[x.weekday()]} {x.strftime('%d.%m.')}"


@mcp.tool()
@_safe
def heute() -> dict:
    """Was steht an? Heute + überfällig + die nächsten 7 Tage: Aufgaben, Drehs, geplante Posts, fällige Lead-Nachfassungen.
    Liefert auch das heutige Datum + Wochentag – nutze das, um „morgen“, „Freitag“ usw. in JJJJ-MM-TT umzurechnen."""
    t = dt.date.today()
    end = (t + dt.timedelta(days=7)).isoformat()
    with _db() as c:
        tasks = [dict(r) for r in c.execute("SELECT id, title, due_date, due_time, notes FROM tasks WHERE done=0 AND archived=0 "
                                            "AND (due_date IS NULL OR due_date<=?) ORDER BY COALESCE(due_date,'9999'), due_time", (end,))]
        shoots = [dict(r) for r in c.execute("SELECT id, title, date, call_time, location, status FROM shoots WHERE date BETWEEN ? AND ? "
                                             "AND status<>'abgesagt' ORDER BY date", (t.isoformat(), end))]
        posts = [dict(r) for r in c.execute("SELECT id, date, time, platform, title, status FROM posts WHERE date BETWEEN ? AND ? ORDER BY date, time",
                                            (t.isoformat(), end))]
        follow = [dict(r) for r in c.execute("SELECT id, name, kind, status, next_action_date FROM leads WHERE archived=0 AND next_action_date<=? "
                                             "AND status NOT IN ('gebucht','geliefert','retainer','kein_interesse') ORDER BY next_action_date LIMIT 15",
                                             (t.isoformat(),))]
    for x in tasks:
        x["wann"] = _human(x["due_date"]) + (f" {x['due_time']}" if x["due_time"] else "") + (" (ÜBERFÄLLIG)" if x["due_date"] and x["due_date"] < t.isoformat() else "")
    return {"heute": t.isoformat(), "wochentag": WEEKDAYS[t.weekday()], "aufgaben": tasks, "drehs": shoots,
            "posts": [{**p, "plattform": PLATFORMS.get(p["platform"], p["platform"])} for p in posts], "leads_nachfassen": follow}


@mcp.tool()
@_safe
def aufgabe_eintragen(titel: str, datum: str = "", uhrzeit: str = "", notiz: str = "") -> dict:
    """Neue Aufgabe / Erinnerung eintragen. datum als JJJJ-MM-TT (leer = ohne Datum), uhrzeit als HH:MM.
    Erst heute() aufrufen, wenn du relative Angaben („morgen“, „Freitag“) umrechnen musst."""
    with _db() as c:
        cur = c.execute("INSERT INTO tasks(title, due_date, due_time, notes, source) VALUES(?,?,?,?, 'sprache')",
                        (titel.strip()[:300], _date(datum), _time(uhrzeit), notiz))
    return {"ok": True, "id": cur.lastrowid, "eingetragen": f"{titel} – {_human(_date(datum))} {_time(uhrzeit)}".strip()}


@mcp.tool()
@_safe
def aufgabe_erledigt(suchtext: str) -> dict:
    """Aufgabe abhaken – per ID oder Teil des Titels („Drum-Sets“). Bei mehreren Treffern: Liste zurück, nachfragen."""
    with _db() as c:
        if suchtext.strip().isdigit():
            rows = c.execute("SELECT id, title FROM tasks WHERE id=? AND done=0", (int(suchtext),)).fetchall()
        else:
            rows = c.execute("SELECT id, title FROM tasks WHERE done=0 AND archived=0 AND title LIKE ?", (f"%{suchtext.strip()}%",)).fetchall()
        if len(rows) != 1:
            return {"ok": False, "treffer": [dict(r) for r in rows], "hinweis": "Kein eindeutiger Treffer – welche ist gemeint?"}
        c.execute("UPDATE tasks SET done=1, done_at=? WHERE id=?", (dt.date.today().isoformat(), rows[0]["id"]))
    return {"ok": True, "erledigt": rows[0]["title"]}


@mcp.tool()
@_safe
def aufgabe_verschieben(suchtext: str, neues_datum: str, uhrzeit: str = "") -> dict:
    """Aufgabe auf ein anderes Datum (JJJJ-MM-TT) verschieben."""
    with _db() as c:
        rows = c.execute("SELECT id, title FROM tasks WHERE done=0 AND archived=0 AND (CAST(id AS TEXT)=? OR title LIKE ?)",
                         (suchtext.strip(), f"%{suchtext.strip()}%")).fetchall()
        if len(rows) != 1:
            return {"ok": False, "treffer": [dict(r) for r in rows], "hinweis": "Kein eindeutiger Treffer."}
        c.execute("UPDATE tasks SET due_date=?, due_time=COALESCE(NULLIF(?, ''), due_time) WHERE id=?", (_date(neues_datum), _time(uhrzeit), rows[0]["id"]))
    return {"ok": True, "verschoben": rows[0]["title"], "auf": _human(_date(neues_datum))}


@mcp.tool()
@_safe
def content_planen(datum: str, plattform: str, titel: str, uhrzeit: str = "", status: str = "idee") -> dict:
    """Post im Content-Plan eintragen. plattform: yt_beat | yt_short | ig_reel | ig_post | tiktok.
    status: idee | produziert | geplant | gepostet."""
    if plattform not in PLATFORMS:
        return {"ok": False, "hinweis": f"plattform muss eins sein von: {', '.join(PLATFORMS)}"}
    if status not in ("idee", "produziert", "geplant", "gepostet"):
        status = "idee"
    with _db() as c:
        cur = c.execute("INSERT INTO posts(date, time, platform, title, status) VALUES(?,?,?,?,?)",
                        (_date(datum), _time(uhrzeit), plattform, titel, status))
    return {"ok": True, "id": cur.lastrowid, "eingetragen": f"{PLATFORMS[plattform]}: {titel} – {_human(_date(datum))}"}


@mcp.tool()
@_safe
def dreh_eintragen(titel: str, datum: str, uhrzeit: str = "", ort: str = "", kontakt: str = "", typ: str = "musikvideo", notiz: str = "") -> dict:
    """Videodreh / Shooting eintragen (Musikvideo, Reel, Restaurant-Shoot …). datum JJJJ-MM-TT, uhrzeit = Treffpunkt HH:MM."""
    with _db() as c:
        cur = c.execute("INSERT INTO shoots(title, type, date, call_time, location, contact, notes) VALUES(?,?,?,?,?,?,?)",
                        (titel, typ, _date(datum), _time(uhrzeit), ort, kontakt, notiz))
    return {"ok": True, "id": cur.lastrowid, "eingetragen": f"Dreh „{titel}“ – {_human(_date(datum))} {_time(uhrzeit)} {ort}".strip()}


@mcp.tool()
@_safe
def lead_suchen(name: str) -> list:
    """Lead (Rapper, Restaurant …) im CRM suchen – Name oder Instagram-Handle, auch nur ein Teil."""
    q = f"%{name.strip().lstrip('@')}%"
    with _db() as c:
        return [dict(r) for r in c.execute(
            "SELECT id, kind, name, instagram, status, next_action_date, notes FROM leads WHERE archived=0 AND (name LIKE ? OR instagram LIKE ?) "
            "ORDER BY starred DESC, updated_at DESC LIMIT 10", (q, q))]


@mcp.tool()
@_safe
def lead_aktualisieren(lead_id: int, status: str = "", notiz: str = "", nachfassen_am: str = "") -> dict:
    """Lead-Status/Notiz ändern (vorher lead_suchen für die ID). status z. B.: angeschrieben, geantwortet, gespraech, angebot,
    gebucht, geliefert, kein_interesse. nachfassen_am = JJJJ-MM-TT für die nächste Erinnerung."""
    if status and status not in LEAD_STATUS:
        return {"ok": False, "hinweis": f"status muss eins sein von: {', '.join(LEAD_STATUS)}"}
    today = dt.date.today().isoformat()
    with _db() as c:
        lead = c.execute("SELECT * FROM leads WHERE id=?", (lead_id,)).fetchone()
        if not lead:
            return {"ok": False, "hinweis": "Lead nicht gefunden."}
        if status:
            c.execute("UPDATE leads SET status=?, updated_at=datetime('now','localtime') WHERE id=?", (status, lead_id))
            if status == "geantwortet":
                c.execute("UPDATE leads SET replied_at=COALESCE(replied_at, ?) WHERE id=?", (today, lead_id))
            if status in ("angeschrieben", "kontaktiert"):
                c.execute("UPDATE leads SET first_contact_at=COALESCE(first_contact_at, ?), last_contact_at=?, contact_count=contact_count+1 WHERE id=?",
                          (today, today, lead_id))
            c.execute("INSERT INTO lead_activities(lead_id, type, text) VALUES(?, 'status', ?)", (lead_id, f"Status → {status} (per Sprache)"))
        if notiz:
            c.execute("UPDATE leads SET notes=TRIM(COALESCE(notes,'') || char(10) || ?) WHERE id=?", (f"{today}: {notiz}", lead_id))
            c.execute("INSERT INTO lead_activities(lead_id, type, text) VALUES(?, 'note', ?)", (lead_id, notiz))
        if nachfassen_am:
            c.execute("UPDATE leads SET next_action_date=? WHERE id=?", (_date(nachfassen_am), lead_id))
    return {"ok": True, "lead": lead["name"], "status": status or lead["status"]}


@mcp.tool()
@_safe
def verkauf_eintragen(beat: str, betrag: float, lizenz: str = "", datum: str = "", kaeufer: str = "", waehrung: str = "EUR") -> dict:
    """Beat-Verkauf eintragen (zählt in der Beat-Fabrik + Testphase). beat = Beat-Name (z. B. LOCKED), datum leer = heute."""
    db = BF / "state" / "beatfactory.db"
    if not (BF / "tools").exists():
        return {"ok": False, "hinweis": f"BeatFactory nicht gefunden unter {BF}"}
    db.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(db, timeout=10)
    try:
        c.execute("CREATE TABLE IF NOT EXISTS sales(id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, beat TEXT, license TEXT, amount REAL, "
                  "currency TEXT DEFAULT 'EUR', buyer TEXT, source TEXT DEFAULT 'manuell', video_id TEXT, beat_dir TEXT, external_id TEXT, notes TEXT, "
                  "UNIQUE(source, external_id))")
        c.execute("INSERT INTO sales(date, beat, license, amount, currency, buyer, source) VALUES(?,?,?,?,?,?, 'sprache')",
                  (_date(datum) or dt.date.today().isoformat(), beat.strip().upper(), lizenz, float(betrag), waehrung, kaeufer))
        c.commit()
    finally:
        c.close()
    return {"ok": True, "eingetragen": f"{beat.upper()} – {betrag:g} {waehrung} {lizenz}".strip()}


if __name__ == "__main__":
    mcp.run()
