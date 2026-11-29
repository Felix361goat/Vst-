"""Täglicher Analytics-Sync: YouTube -> state/beatfactory.db

  python tools/sync.py            -> alles synchronisieren (beim ersten Mal öffnet sich der Browser zum Anmelden)
  python tools/sync.py --days 90  -> Tageswerte der letzten 90 Tage neu laden (Standard: 35, beim ersten Lauf: alles)

Was geladen wird:
  - deine Videos (Titel, Datum, Länge, Short ja/nein) + Verknüpfung zu 01_beats/*/meta.json
  - pro Video und Tag: Views, Wiedergabezeit, Ø-Wiedergabedauer, Ø-% angesehen, Abos +/-, Likes, Kommentare, Shares
  - pro Video: Traffic-Quellen, Länder, Zuschauerbindung (Retention-Kurve)
  - Impressionen + CTR über die YouTube Reporting API (Bericht channel_reach_basic_a1, ab Einrichtung + 30 Tage rückwirkend)
Nicht per API verfügbar: „Wann deine Zuschauer auf YouTube sind“ (nur in YouTube Studio).
Erfundene Werte gibt es nicht – was fehlt, bleibt leer.
"""
import argparse
import csv
import datetime as dt
import io
import json
import re
import sys
import time
from zoneinfo import ZoneInfo

import bf
import store

REACH_REPORT = "channel_reach_basic_a1"
DAILY_METRICS = ("views,engagedViews,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,"
                 "subscribersGained,subscribersLost,likes,comments,shares")
FALLBACK_DAILY = ("views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,"
                  "subscribersGained,subscribersLost,likes,comments,shares")


def iso_duration(s):
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", s or "")
    if not m:
        return None
    d, h, mi, se = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + se


# ------------------------------------------------------------------ meta.json links
def meta_index():
    """video_id -> (beat_dir, role, meta) aus allen meta.json (youtube.main / youtube.short)."""
    idx = {}
    for d in sorted((bf.ROOT / "01_beats").glob("*")):
        m = bf.read_json(d / "meta.json")
        if not m:
            continue
        for role in ("main", "short"):
            vid = (m.get("youtube") or {}).get(role)
            if vid:
                idx[vid] = (d.name, role, m)
    return idx


def vibe_of(meta):
    u = meta.get("upload") or {}
    if u.get("vibe"):
        return u["vibe"]
    m = re.search(r"\|\s*([A-Za-z]+)\s", u.get("title") or "")
    return m.group(1) if m else None


def link_fields(meta, cfg):
    tz = ZoneInfo(cfg["schedule"]["timezone"])
    s = (meta.get("schedule") or {}).get("main")
    local = dt.datetime.fromisoformat(s).astimezone(tz) if s else None
    return {
        "lane": meta.get("genre"), "artists": json.dumps(meta.get("artists") or []), "bpm": meta.get("bpm"),
        "musical_key": meta.get("key"), "drumset": meta.get("drumset"), "vibe": vibe_of(meta),
        "thumb_text": (meta.get("upload") or {}).get("thumb_text"), "cover": (meta.get("video") or {}).get("cover_used"),
        "hook_start_sec": meta.get("hook_start_sec"), "template": meta.get("template"),
        "upload_slot": local.strftime("%a %H:%M") if local else None,
        "upload_hour_local": local.hour if local else None, "upload_weekday": local.weekday() if local else None,
    }


# ------------------------------------------------------------------ Data API: videos
def sync_videos(yt, cfg):
    ch = yt.channels().list(part="contentDetails,snippet", mine=True).execute()
    if not ch.get("items"):
        raise RuntimeError("Kein YouTube-Kanal für dieses Konto gefunden.")
    uploads = ch["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    store.kv_set("channel", {"id": ch["items"][0]["id"], "title": ch["items"][0]["snippet"]["title"]})
    ids, token = [], None
    while True:
        r = yt.playlistItems().list(part="contentDetails", playlistId=uploads, maxResults=50, pageToken=token).execute()
        ids += [i["contentDetails"]["videoId"] for i in r.get("items", [])]
        token = r.get("nextPageToken")
        if not token:
            break
    idx = meta_index()
    now = dt.datetime.now().isoformat(timespec="seconds")
    rows = []
    for k in range(0, len(ids), 50):
        r = yt.videos().list(part="snippet,contentDetails,status,statistics", id=",".join(ids[k:k + 50])).execute()
        for v in r.get("items", []):
            sn, st, cd = v["snippet"], v.get("statistics", {}), v["contentDetails"]
            dur = iso_duration(cd.get("duration"))
            link = idx.get(v["id"])
            row = {"video_id": v["id"], "title": sn.get("title"), "published_at": sn.get("publishedAt"),
                   "duration_sec": dur, "is_short": int(bool(link and link[1] == "short") or (dur is not None and dur <= 180 and "#shorts" in (sn.get("title", "") + sn.get("description", "")).lower())),
                   "privacy": v.get("status", {}).get("privacyStatus"),
                   "thumbnail_url": (sn.get("thumbnails", {}).get("medium") or {}).get("url"),
                   "lifetime_views": int(st.get("viewCount", 0) or 0), "likes": int(st.get("likeCount", 0) or 0),
                   "comments": int(st.get("commentCount", 0) or 0), "beat_dir": link[0] if link else None,
                   "role": link[1] if link else None, "synced_at": now}
            if link:
                row.update(link_fields(link[2], cfg))
            rows.append(row)
    with store.tx() as c:
        for row in rows:
            cols = ",".join(row)
            c.execute(f"INSERT INTO videos({cols}) VALUES({','.join('?' * len(row))}) ON CONFLICT(video_id) DO UPDATE SET "
                      + ",".join(f"{k}=excluded.{k}" for k in row if k != "video_id"), tuple(row.values()))
    return rows


# ------------------------------------------------------------------ Analytics API
def q(ya, **kw):
    for attempt in range(4):
        try:
            return ya.reports().query(ids="channel==MINE", **kw).execute()
        except Exception as e:  # 429/5xx: kurz warten
            msg = str(e)
            if attempt < 3 and any(x in msg for x in ("429", "500", "503", "rateLimit", "backendError")):
                time.sleep(2 ** attempt * 2)
                continue
            raise


def rows_of(resp):
    heads = [h["name"] for h in resp.get("columnHeaders", [])]
    return [dict(zip(heads, r)) for r in resp.get("rows", []) or []]


def sync_daily(ya, videos, days):
    today = dt.date.today()
    end = today.isoformat()
    first_run = store.kv_get("daily_synced_once", False)
    metrics = DAILY_METRICS
    n = 0
    for v in videos:
        pub = (v["published_at"] or end)[:10]
        start = pub if not first_run else max(pub, (today - dt.timedelta(days=days)).isoformat())
        if start > end:
            continue
        try:
            resp = q(ya, startDate=start, endDate=end, metrics=metrics, dimensions="day", filters=f"video=={v['video_id']}", sort="day")
        except Exception as e:
            if "engagedViews" in str(e) and metrics == DAILY_METRICS:
                metrics = FALLBACK_DAILY
                resp = q(ya, startDate=start, endDate=end, metrics=metrics, dimensions="day", filters=f"video=={v['video_id']}", sort="day")
            else:
                raise
        with store.tx() as c:
            for r in rows_of(resp):
                c.execute("INSERT OR REPLACE INTO video_daily VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                          (v["video_id"], r["day"], r.get("views"), r.get("engagedViews"), r.get("estimatedMinutesWatched"),
                           r.get("averageViewDuration"), r.get("averageViewPercentage"), r.get("subscribersGained"),
                           r.get("subscribersLost"), r.get("likes"), r.get("comments"), r.get("shares")))
                n += 1
    store.kv_set("daily_synced_once", True)
    return n


def sync_totals(ya):
    resp = q(ya, startDate="2005-02-14", endDate=dt.date.today().isoformat(), dimensions="video", sort="-views",
             maxResults=200, metrics=FALLBACK_DAILY)
    now = dt.datetime.now().isoformat(timespec="seconds")
    with store.tx() as c:
        for r in rows_of(resp):
            c.execute("INSERT OR REPLACE INTO video_totals(video_id, views, minutes, avg_view_sec, avg_view_pct, subs_gained,"
                      " subs_lost, likes, comments, shares, updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                      (r["video"], r.get("views"), r.get("estimatedMinutesWatched"), r.get("averageViewDuration"),
                       r.get("averageViewPercentage"), r.get("subscribersGained"), r.get("subscribersLost"),
                       r.get("likes"), r.get("comments"), r.get("shares"), now))
    return len(resp.get("rows") or [])


def sync_channel(ya, days):
    start = (dt.date.today() - dt.timedelta(days=days)).isoformat()
    resp = q(ya, startDate=start, endDate=dt.date.today().isoformat(), dimensions="day", sort="day",
             metrics="views,estimatedMinutesWatched,subscribersGained,subscribersLost")
    with store.tx() as c:
        for r in rows_of(resp):
            c.execute("INSERT OR REPLACE INTO channel_daily VALUES(?,?,?,?,?)",
                      (r["day"], r.get("views"), r.get("estimatedMinutesWatched"), r.get("subscribersGained"), r.get("subscribersLost")))


def sync_details(ya, videos, max_age_days=120):
    """Traffic, Länder, Retention – pro Video. Nur Videos der letzten max_age_days (ältere ändern sich kaum)."""
    today = dt.date.today()
    cutoff = (today - dt.timedelta(days=max_age_days)).isoformat()
    now = dt.datetime.now().isoformat(timespec="seconds")
    done = 0
    for v in videos:
        pub = (v["published_at"] or "")[:10]
        if not pub or pub < cutoff:
            continue
        vid, f = v["video_id"], f"video=={v['video_id']}"
        tr = rows_of(q(ya, startDate=pub, endDate=today.isoformat(), dimensions="insightTrafficSourceType",
                       metrics="views,estimatedMinutesWatched", filters=f, sort="-views"))
        co = rows_of(q(ya, startDate=pub, endDate=today.isoformat(), dimensions="country",
                       metrics="views,estimatedMinutesWatched", filters=f, sort="-views", maxResults=25))
        try:
            re_ = rows_of(q(ya, startDate=pub, endDate=today.isoformat(), dimensions="elapsedVideoTimeRatio",
                            metrics="audienceWatchRatio,relativeRetentionPerformance", filters=f))
        except Exception:
            re_ = []  # zu wenige Views -> YouTube liefert keine Kurve
        with store.tx() as c:
            c.execute("DELETE FROM traffic WHERE video_id=?", (vid,))
            c.executemany("INSERT INTO traffic VALUES(?,?,?,?,?)",
                          [(vid, r["insightTrafficSourceType"], r.get("views"), r.get("estimatedMinutesWatched"), now) for r in tr])
            c.execute("DELETE FROM countries WHERE video_id=?", (vid,))
            c.executemany("INSERT INTO countries VALUES(?,?,?,?,?)",
                          [(vid, r["country"], r.get("views"), r.get("estimatedMinutesWatched"), now) for r in co])
            if re_:
                c.execute("DELETE FROM retention WHERE video_id=?", (vid,))
                c.executemany("INSERT INTO retention VALUES(?,?,?,?)",
                              [(vid, r["elapsedVideoTimeRatio"], r.get("audienceWatchRatio"), r.get("relativeRetentionPerformance")) for r in re_])
        done += 1
    return done


# ------------------------------------------------------------------ Reporting API: Impressionen + CTR
def parse_reach_csv(text):
    """CSV aus channel_reach_basic_a1: date,channel_id,video_id,video_thumbnail_impressions,video_thumbnail_impressions_ctr"""
    out = []
    for r in csv.DictReader(io.StringIO(text)):
        try:
            imp = int(float(r.get("video_thumbnail_impressions") or 0))
            ctr = float(r.get("video_thumbnail_impressions_ctr") or 0)
        except ValueError:
            continue
        if ctr > 1:  # manche Exporte liefern Prozent statt Anteil -> immer Anteil (0..1) speichern
            ctr = ctr / 100
        day = r.get("date", "")
        if re.fullmatch(r"\d{8}", day):
            day = f"{day[:4]}-{day[4:6]}-{day[6:]}"
        out.append((r.get("video_id"), day, imp, ctr))
    return out


def sync_reach(yr, http_get):
    jobs = yr.jobs().list().execute().get("jobs", [])
    job = next((j for j in jobs if j.get("reportTypeId") == REACH_REPORT), None)
    if not job:
        types = [t["id"] for t in yr.reportTypes().list().execute().get("reportTypes", [])]
        if REACH_REPORT not in types:
            return "Reporting API bietet den Reichweiten-Bericht für diesen Kanal nicht an – Impressionen/CTR per CSV-Import."
        job = yr.jobs().create(body={"reportTypeId": REACH_REPORT, "name": "beatfactory-reach"}).execute()
        store.kv_set("reach_job_created", dt.date.today().isoformat())
        return "Reichweiten-Bericht eingerichtet – die ersten Daten kommen in 1–2 Tagen (30 Tage rückwirkend)."
    after = store.kv_get("reach_after")
    kw = {"jobId": job["id"]}
    if after:
        kw["createdAfter"] = after
    reports, token = [], None
    while True:
        r = yr.jobs().reports().list(pageToken=token, **kw).execute()
        reports += r.get("reports", [])
        token = r.get("nextPageToken")
        if not token:
            break
    rows = 0
    newest = after
    for rep in sorted(reports, key=lambda x: x.get("createTime", "")):
        text = http_get(rep["downloadUrl"])
        data = parse_reach_csv(text)
        with store.tx() as c:
            c.executemany("INSERT OR REPLACE INTO reach_daily VALUES(?,?,?,?)", data)
        rows += len(data)
        newest = max(newest or "", rep.get("createTime", ""))
    if newest:
        store.kv_set("reach_after", newest)
    return f"{len(reports)} Reichweiten-Berichte, {rows} Zeilen"


def authed_get(creds):
    import google.auth.transport.requests as gtr
    session = gtr.AuthorizedSession(creds)

    def get(url):
        r = session.get(url, timeout=60)
        r.raise_for_status()
        return r.content.decode("utf-8-sig", errors="replace")
    return get


# ------------------------------------------------------------------ main
def run(days=35, yt_data=None, yt_analytics=None, yt_reporting=None, http_get=None, interactive=True):
    """interactive=False (Automatik/Dashboard): nie Browser-Login öffnen, sondern sauber mit Fehler abbrechen."""
    cfg = bf.load_config()
    if yt_data is None:
        import yt
        yt_data, yt_analytics, yt_reporting = yt.data(interactive), yt.analytics(interactive), yt.reporting(interactive)
        http_get = authed_get(yt.credentials(interactive))
    report = {}
    vids = sync_videos(yt_data, cfg)
    report["videos"] = len(vids)
    report["daily_rows"] = sync_daily(yt_analytics, vids, days)
    report["totals"] = sync_totals(yt_analytics)
    sync_channel(yt_analytics, max(days, 90))
    report["details"] = sync_details(yt_analytics, vids)
    try:
        report["reach"] = sync_reach(yt_reporting, http_get)
    except Exception as e:
        report["reach"] = f"Reporting API nicht verfügbar ({str(e)[:120]}) – Impressionen/CTR per CSV-Import (tools/import_studio.py)."
    store.kv_set("last_sync", dt.datetime.now().isoformat(timespec="seconds"))
    store.log("sync", True, json.dumps(report, ensure_ascii=False))
    return report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=35)
    ap.add_argument("--no-browser", action="store_true", help="für Automatik: kein Login-Fenster öffnen")
    args = ap.parse_args()
    try:
        rep = run(args.days, interactive=not args.no_browser)
    except Exception as e:
        store.log("sync", False, str(e))
        print(f"FEHLER beim Sync: {e}")
        sys.exit(1)
    print(f"Sync OK: {rep['videos']} Videos, {rep['daily_rows']} Tageswerte, Details für {rep['details']} Videos")
    print(f"Impressionen/CTR: {rep['reach']}")


if __name__ == "__main__":
    main()
