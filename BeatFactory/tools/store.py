"""Lokale Datenbank state/beatfactory.db – Analytics, Reichweite, Verkäufe, Mailingliste, Agenten-Ergebnisse.

Alles in einer SQLite-Datei: das Dashboard, der MCP-Server und die Agenten lesen von hier.
"""
import json
import sqlite3
from contextlib import contextmanager

import bf

DB_PATH = bf.ROOT / "state" / "beatfactory.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS videos(
    video_id TEXT PRIMARY KEY, title TEXT, published_at TEXT, duration_sec INTEGER, is_short INTEGER,
    privacy TEXT, thumbnail_url TEXT, lifetime_views INTEGER, likes INTEGER, comments INTEGER,
    -- Verknüpfung mit meta.json (01_beats/<ordner>/meta.json)
    beat_dir TEXT, role TEXT,            -- role: main | short
    lane TEXT, artists TEXT, bpm REAL, musical_key TEXT, drumset TEXT, vibe TEXT, thumb_text TEXT, cover TEXT,
    hook_start_sec REAL, template TEXT, upload_slot TEXT, upload_hour_local INTEGER, upload_weekday INTEGER,
    synced_at TEXT
);
CREATE TABLE IF NOT EXISTS video_daily(
    video_id TEXT, day TEXT, views INTEGER, engaged_views INTEGER, minutes REAL, avg_view_sec REAL, avg_view_pct REAL,
    subs_gained INTEGER, subs_lost INTEGER, likes INTEGER, comments INTEGER, shares INTEGER,
    PRIMARY KEY(video_id, day)
);
CREATE TABLE IF NOT EXISTS video_totals(
    video_id TEXT PRIMARY KEY, views INTEGER, engaged_views INTEGER, minutes REAL, avg_view_sec REAL, avg_view_pct REAL,
    subs_gained INTEGER, subs_lost INTEGER, likes INTEGER, comments INTEGER, shares INTEGER, updated_at TEXT
);
CREATE TABLE IF NOT EXISTS traffic(video_id TEXT, source TEXT, views INTEGER, minutes REAL, updated_at TEXT,
    PRIMARY KEY(video_id, source));
CREATE TABLE IF NOT EXISTS countries(video_id TEXT, country TEXT, views INTEGER, minutes REAL, updated_at TEXT,
    PRIMARY KEY(video_id, country));
CREATE TABLE IF NOT EXISTS retention(video_id TEXT, ratio REAL, watch_ratio REAL, relative_perf REAL,
    PRIMARY KEY(video_id, ratio));
-- Impressionen & CTR: täglich aus der Reporting API (channel_reach_basic_a1) ...
CREATE TABLE IF NOT EXISTS reach_daily(video_id TEXT, day TEXT, impressions INTEGER, ctr REAL,
    PRIMARY KEY(video_id, day));
-- ... oder als Summe aus dem YouTube-Studio-CSV-Export
CREATE TABLE IF NOT EXISTS reach_csv(video_id TEXT, period TEXT, impressions INTEGER, ctr REAL, imported_at TEXT,
    PRIMARY KEY(video_id, period));
CREATE TABLE IF NOT EXISTS channel_daily(day TEXT PRIMARY KEY, views INTEGER, minutes REAL, subs_gained INTEGER, subs_lost INTEGER);
CREATE TABLE IF NOT EXISTS sync_log(id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT DEFAULT (datetime('now','localtime')),
    kind TEXT, ok INTEGER, message TEXT);
CREATE TABLE IF NOT EXISTS kv(key TEXT PRIMARY KEY, value TEXT);
-- Geschäft
CREATE TABLE IF NOT EXISTS sales(id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, beat TEXT, license TEXT,
    amount REAL, currency TEXT DEFAULT 'EUR', buyer TEXT, source TEXT DEFAULT 'manuell', video_id TEXT, beat_dir TEXT,
    external_id TEXT, notes TEXT, UNIQUE(source, external_id));
CREATE TABLE IF NOT EXISTS subscribers(email TEXT PRIMARY KEY, name TEXT, source TEXT, signed_up TEXT, status TEXT);
CREATE TABLE IF NOT EXISTS inquiries(id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, contact TEXT, channel TEXT,
    topic TEXT, status TEXT DEFAULT 'offen', notes TEXT);
-- Ergebnisse der Agenten (Trend-Scout, Wochenreport, Briefs) für Dashboard + MCP
CREATE TABLE IF NOT EXISTS agent_outputs(id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT DEFAULT (datetime('now','localtime')),
    kind TEXT, title TEXT, body TEXT, data TEXT);
CREATE TABLE IF NOT EXISTS trend_hits(id INTEGER PRIMARY KEY AUTOINCREMENT, scanned_at TEXT, artist TEXT, query TEXT,
    video_id TEXT, title TEXT, channel TEXT, channel_subs INTEGER, views INTEGER, published_at TEXT, age_days REAL,
    outlier_ratio REAL, UNIQUE(scanned_at, video_id));
"""


def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB_PATH, timeout=20)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    c.executescript(SCHEMA)
    return c


@contextmanager
def tx():
    c = connect()
    try:
        yield c
        c.commit()
    finally:
        c.close()


def log(kind, ok, message=""):
    with tx() as c:
        c.execute("INSERT INTO sync_log(kind, ok, message) VALUES(?,?,?)", (kind, int(ok), str(message)[:2000]))


def kv_get(key, default=None):
    with tx() as c:
        r = c.execute("SELECT value FROM kv WHERE key=?", (key,)).fetchone()
    return json.loads(r[0]) if r else default


def kv_set(key, value):
    with tx() as c:
        c.execute("INSERT OR REPLACE INTO kv(key, value) VALUES(?,?)", (key, json.dumps(value, ensure_ascii=False)))


def save_output(kind, title, body, data=None):
    with tx() as c:
        c.execute("INSERT INTO agent_outputs(kind, title, body, data) VALUES(?,?,?,?)",
                  (kind, title, body, json.dumps(data, ensure_ascii=False) if data is not None else None))


def latest_output(kind):
    with tx() as c:
        r = c.execute("SELECT * FROM agent_outputs WHERE kind=? ORDER BY id DESC LIMIT 1", (kind,)).fetchone()
    if not r:
        return None
    d = dict(r)
    d["data"] = json.loads(d["data"]) if d.get("data") else None
    return d
