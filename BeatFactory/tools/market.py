"""Marktdaten-Sammler: echte Type-Beat-Uploads der Konkurrenz – Basis für Thumbnail-Labor und Backtest.

  python tools/market.py collect                -> Watchlist-Artists, Uploads der letzten 90 Tage (2 Suchen pro Artist)
  python tools/market.py collect --days 60 --artists "Veeze" "BabyTron"
  python tools/market.py thumbs                 -> fehlende Thumbnails laden (öffentliche Bilder von i.ytimg.com)
  python tools/market.py stats                  -> was ist schon gesammelt

Quota: search.list = eigenes Limit (~100/Tag) -> 2 Suchen pro Artist (nach Datum + nach Views).
videos.list / channels.list = 1 Einheit pro 50 Videos/Kanäle. Mehrmals sammeln (z. B. jede Woche) liefert
Snapshots -> man sieht, wie schnell Videos wachsen.
"""
import argparse
import datetime as dt
import json
import re
import sys
import urllib.request

import bf
import store

SCHEMA = """
CREATE TABLE IF NOT EXISTS market_videos(video_id TEXT PRIMARY KEY, artist TEXT, query TEXT, title TEXT, description TEXT,
    tags TEXT, channel_id TEXT, channel_title TEXT, published_at TEXT, duration_sec INTEGER, thumb_url TEXT, first_seen TEXT);
CREATE TABLE IF NOT EXISTS market_snapshots(video_id TEXT, collected_at TEXT, views INTEGER, likes INTEGER, comments INTEGER,
    PRIMARY KEY(video_id, collected_at));
CREATE TABLE IF NOT EXISTS market_channels(channel_id TEXT PRIMARY KEY, subs INTEGER, video_count INTEGER, total_views INTEGER, updated_at TEXT);
CREATE TABLE IF NOT EXISTS thumb_features(video_id TEXT PRIMARY KEY, data TEXT, computed_at TEXT);
"""
THUMB_DIR = bf.ROOT / "state" / "market_thumbs"


def db():
    c = store.connect()
    c.executescript(SCHEMA)
    return c


def iso_dur(s):
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", s or "")
    return sum(int(x or 0) * k for x, k in zip(m.groups(), (86400, 3600, 60, 1))) if m else None


def budget_ok(cfg):
    used, key = store.kv_get(f"yt_search_{dt.date.today().isoformat()}", 0) or 0, f"yt_search_{dt.date.today().isoformat()}"
    return used < (cfg.get("market") or {}).get("max_searches_per_day", 60), used, key


def collect(ytd, artists, days=90):
    cfg = bf.load_config()
    after = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    now = dt.datetime.now().isoformat(timespec="minutes")
    ids_by_artist = {}
    for artist in artists:
        q = f"{artist.lower()} type beat"
        for order in ("date", "viewCount"):
            ok, used, key = budget_ok(cfg)
            if not ok:
                print(f"  ! Such-Budget für heute aufgebraucht ({used}). Morgen weiter.")
                break
            r = ytd.search().list(part="id", q=q, type="video", order=order, publishedAfter=after, maxResults=50,
                                  regionCode="US", relevanceLanguage="en").execute()
            store.kv_set(key, used + 1)
            ids_by_artist.setdefault(artist, set()).update(i["id"]["videoId"] for i in r.get("items", []) if i.get("id", {}).get("videoId"))
    all_ids = sorted({v for s in ids_by_artist.values() for v in s})
    artist_of = {v: a for a, s in ids_by_artist.items() for v in s}
    vids = []
    for k in range(0, len(all_ids), 50):
        vids += ytd.videos().list(part="snippet,statistics,contentDetails", id=",".join(all_ids[k:k + 50])).execute().get("items", [])
    ch_ids = sorted({v["snippet"]["channelId"] for v in vids})
    chans = []
    for k in range(0, len(ch_ids), 50):
        chans += ytd.channels().list(part="statistics", id=",".join(ch_ids[k:k + 50])).execute().get("items", [])
    c = db()
    with c:
        for v in vids:
            sn, st, cd = v["snippet"], v.get("statistics", {}), v.get("contentDetails", {})
            th = sn.get("thumbnails", {})
            url = (th.get("maxres") or th.get("standard") or th.get("high") or th.get("medium") or {}).get("url")
            c.execute("INSERT OR IGNORE INTO market_videos VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                      (v["id"], artist_of.get(v["id"]), f"{(artist_of.get(v['id']) or '').lower()} type beat", sn.get("title"),
                       sn.get("description", "")[:2000], json.dumps(sn.get("tags", [])), sn["channelId"], sn.get("channelTitle"),
                       sn.get("publishedAt"), iso_dur(cd.get("duration")), url, now))
            c.execute("INSERT OR REPLACE INTO market_snapshots VALUES(?,?,?,?,?)",
                      (v["id"], now, int(st.get("viewCount", 0) or 0), int(st.get("likeCount", 0) or 0), int(st.get("commentCount", 0) or 0)))
        for ch in chans:
            s = ch.get("statistics", {})
            c.execute("INSERT OR REPLACE INTO market_channels VALUES(?,?,?,?,?)",
                      (ch["id"], int(s.get("subscriberCount", 0) or 0), int(s.get("videoCount", 0) or 0), int(s.get("viewCount", 0) or 0), now))
    c.close()
    print(f"  {len(vids)} Videos von {len(chans)} Kanälen gespeichert ({len(artists)} Artists).")
    return len(vids)


def download_thumbs(limit=2000):
    THUMB_DIR.mkdir(parents=True, exist_ok=True)
    c = db()
    rows = c.execute("SELECT video_id, thumb_url FROM market_videos WHERE thumb_url IS NOT NULL").fetchall()
    c.close()
    n = 0
    for vid, url in rows:
        p = THUMB_DIR / f"{vid}.jpg"
        if p.exists() or n >= limit:
            continue
        if not re.match(r"^https://i\d?\.ytimg\.com/", url or ""):
            continue  # nur YouTube-Thumbnail-Server
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "BeatFactory/1.0"})
            with urllib.request.urlopen(req, timeout=15) as r:
                p.write_bytes(r.read())
            n += 1
        except Exception:
            continue
    print(f"  {n} Thumbnails geladen -> {THUMB_DIR}")
    return n


def stats():
    c = db()
    out = {"videos": c.execute("SELECT COUNT(*) FROM market_videos").fetchone()[0],
           "channels": c.execute("SELECT COUNT(*) FROM market_channels").fetchone()[0],
           "snapshots": c.execute("SELECT COUNT(DISTINCT collected_at) FROM market_snapshots").fetchone()[0],
           "per_artist": dict(c.execute("SELECT artist, COUNT(*) FROM market_videos GROUP BY artist").fetchall()),
           "thumbs": len(list(THUMB_DIR.glob("*.jpg"))) if THUMB_DIR.exists() else 0}
    c.close()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["collect", "thumbs", "stats"])
    ap.add_argument("--days", type=int, default=90)
    ap.add_argument("--artists", nargs="*")
    a = ap.parse_args()
    cfg = bf.load_config()
    if a.cmd == "collect":
        import yt
        artists = a.artists or (cfg.get("trend_scout") or {}).get("watchlist") or []
        collect(yt.data(), artists, a.days)
        download_thumbs()
    elif a.cmd == "thumbs":
        download_thumbs()
    print(json.dumps(stats(), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
