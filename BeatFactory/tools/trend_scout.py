"""Trend-Scout: Wo lohnt sich der nächste Type Beat? (Mittwochs automatisch, oder: python tools/trend_scout.py)

Pro Artist (Watchlist aus config.json -> trend_scout.watchlist):
  - YouTube-Suche „<artist> type beat“, Uploads der letzten N Tage (search.list: 1 Einheit, eigenes Limit ~100/Tag)
  - Views + Kanalgröße (videos.list / channels.list, je 1 Einheit pro 50)
  - AUSREISSER = Views / max(Abos, 100) – kleiner Kanal, viele Views = Nachfrage > Angebot
  - Angebot = Anzahl frischer Uploads (viel Konkurrenz?) · Nachfrage = Median-Views
  - YouTube-Suchvorschläge (kostenlos) und frische Releases des Artists (Deezer, kostenlos)
Ergebnis -> state/beatfactory.db (trend_hits + agent_outputs 'trends') + Thumbnail-URLs fürs Thumbnail-Labor.
"""
import argparse
import datetime as dt
import json
import re
import statistics
import sys
import urllib.parse
import urllib.request

import bf
import store

DEFAULT_WATCH = ["Babyface Ray", "Veeze", "BabyTron", "Tee Grizzley", "42 Dugg", "Icewear Vezzo", "Rio Da Yung OG",
                 "Sada Baby", "xaviersobased", "Nettspend", "OsamaSon", "Rod Wave"]


def http_json(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": "BeatFactory/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", errors="replace"))


def suggestions(q):
    try:
        data = http_json("https://suggestqueries.google.com/complete/search?client=firefox&ds=yt&q=" + urllib.parse.quote(q))
        return [s for s in data[1] if isinstance(s, str)]
    except Exception:
        return []


def deezer_latest(artist):
    try:
        res = http_json("https://api.deezer.com/search/artist?limit=5&q=" + urllib.parse.quote(artist))
        norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
        hit = next((a for a in res.get("data", []) if norm(a["name"]) == norm(artist)), None)
        if not hit:
            return None
        albums = http_json(f"https://api.deezer.com/artist/{hit['id']}/albums?limit=5").get("data", [])
        latest = max(albums, key=lambda a: a.get("release_date") or "", default=None)
        return {"fans": hit.get("nb_fan"), "latest_title": latest and latest.get("title"),
                "latest_date": latest and latest.get("release_date"), "type": latest and latest.get("record_type")}
    except Exception:
        return None


def searches_today():
    k = f"yt_search_{dt.date.today().isoformat()}"
    return store.kv_get(k, 0) or 0, k


def scan(ytd, artists, days=14, per_artist=25, max_searches=20):
    after = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    scanned_at = dt.datetime.now().isoformat(timespec="minutes")
    results = []
    for artist in artists:
        used, key = searches_today()
        if used >= max_searches:
            print(f"  ! Such-Limit für heute erreicht ({used}) – Rest morgen.")
            break
        q = f"{artist.lower()} type beat"
        r = ytd.search().list(part="id", q=q, type="video", order="viewCount", publishedAfter=after,
                              maxResults=per_artist, regionCode="US", relevanceLanguage="en").execute()
        store.kv_set(key, used + 1)
        ids = [i["id"]["videoId"] for i in r.get("items", []) if i.get("id", {}).get("videoId")]
        total = r.get("pageInfo", {}).get("totalResults")
        vids = ytd.videos().list(part="snippet,statistics", id=",".join(ids)).execute().get("items", []) if ids else []
        ch_ids = list({v["snippet"]["channelId"] for v in vids})
        subs = {}
        for k in range(0, len(ch_ids), 50):
            for c in ytd.channels().list(part="statistics", id=",".join(ch_ids[k:k + 50])).execute().get("items", []):
                subs[c["id"]] = int(c["statistics"].get("subscriberCount", 0) or 0)
        hits = []
        for v in vids:
            sn, st = v["snippet"], v.get("statistics", {})
            views = int(st.get("viewCount", 0) or 0)
            s = subs.get(sn["channelId"], 0)
            age = (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(sn["publishedAt"].replace("Z", "+00:00"))).total_seconds() / 86400
            hits.append({"artist": artist, "query": q, "video_id": v["id"], "title": sn["title"], "channel": sn["channelTitle"],
                         "channel_subs": s, "views": views, "published_at": sn["publishedAt"], "age_days": round(age, 1),
                         "outlier_ratio": round(views / max(s, 100), 2),
                         "thumb": (sn.get("thumbnails", {}).get("high") or sn.get("thumbnails", {}).get("medium") or {}).get("url")})
        with store.tx() as c:
            for h in hits:
                c.execute("INSERT OR IGNORE INTO trend_hits(scanned_at, artist, query, video_id, title, channel, channel_subs, views,"
                          " published_at, age_days, outlier_ratio) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                          (scanned_at, h["artist"], h["query"], h["video_id"], h["title"], h["channel"], h["channel_subs"],
                           h["views"], h["published_at"], h["age_days"], h["outlier_ratio"]))
        views = [h["views"] for h in hits]
        outliers = sorted([h for h in hits if h["outlier_ratio"] >= 1 and h["channel_subs"] < 50_000], key=lambda h: -h["outlier_ratio"])
        sugg = suggestions(q)
        results.append({
            "artist": artist, "uploads_found": len(hits), "total_results_estimate": total,
            "median_views": int(statistics.median(views)) if views else None,
            "median_views_per_day": int(statistics.median([h["views"] / max(h["age_days"], 1) for h in hits])) if hits else None,
            "outliers": outliers[:5], "outlier_count": len(outliers),
            "small_channel_share": round(sum(1 for h in hits if h["channel_subs"] < 10_000) / len(hits), 2) if hits else None,
            "suggestions": [s for s in sugg if s != q][:8], "in_autocomplete": q in sugg,
            "release": deezer_latest(artist),
        })
        print(f"  {artist}: {len(hits)} Uploads, Median {results[-1]['median_views']} Views, {len(outliers)} Ausreißer")
    return scanned_at, results


def score(r):
    """Chance = Nachfrage (Median Views/Tag) × Ausreißer-Anteil, gedämpft durch Sättigung. Nur zum Sortieren."""
    if not r["uploads_found"]:
        return 0
    demand = r["median_views_per_day"] or 0
    outl = (r["outlier_count"] + 1) / (r["uploads_found"] + 1)
    fresh = 1.0
    if r["release"] and r["release"].get("latest_date"):
        d = (dt.date.today() - dt.date.fromisoformat(r["release"]["latest_date"])).days
        fresh = 1.3 if 0 <= d <= 21 else 1.0
    return round(demand * (0.5 + outl) * fresh, 1)


def markdown(scanned_at, results):
    lines = [f"Trend-Scout {scanned_at} – Uploads der letzten Tage, sortiert nach Chance", ""]
    for r in sorted(results, key=lambda r: -score(r)):
        rel = r["release"] or {}
        rel_s = f" · neuer Release: {rel.get('latest_title')} ({rel.get('latest_date')})" if rel.get("latest_date") else ""
        lines.append(f"- {r['artist']}: Chance {score(r)} · {r['uploads_found']} Uploads · Median {r['median_views']} Views "
                     f"({r['median_views_per_day']}/Tag) · {r['outlier_count']} Ausreißer · {int((r['small_channel_share'] or 0) * 100)} % kleine Kanäle{rel_s}")
        for o in r["outliers"][:2]:
            lines.append(f"    · {o['views']} Views bei {o['channel_subs']} Abos ({o['outlier_ratio']}×): {o['title'][:80]}")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=None)
    ap.add_argument("--artists", nargs="*")
    a = ap.parse_args()
    cfg = bf.load_config()
    ts = cfg.get("trend_scout") or {}
    artists = a.artists or ts.get("watchlist") or DEFAULT_WATCH
    import yt
    scanned_at, results = scan(yt.data(), artists, a.days or ts.get("days", 14), ts.get("per_artist", 25), ts.get("max_searches_per_day", 20))
    for r in results:
        r["chance"] = score(r)
    body = markdown(scanned_at, results)
    store.save_output("trends", f"Trend-Scout {scanned_at[:10]}", body, {"results": results})
    print("\n" + body)


if __name__ == "__main__":
    main()
