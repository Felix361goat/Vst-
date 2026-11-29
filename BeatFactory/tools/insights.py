"""Auswertungen auf Basis von state/beatfactory.db + 01_beats/*/meta.json. Keine erfundenen Zahlen:
fehlt ein Wert, ist er None und wird als „keine Daten“ angezeigt.

  python tools/insights.py pipeline       Pipeline-Status + Kalender
  python tools/insights.py videos         Kennzahlen pro Video
  python tools/insights.py groups lane    Median pro Lane (auch: artist, drumset, vibe, slot, bpm, thumb, cover)
  python tools/insights.py topflop        beste/schlechteste 5
  python tools/insights.py test           Testphasen-Stand + Entscheidungsregel
  python tools/insights.py slots          Upload-Zeiten im Vergleich
  python tools/insights.py usage          Drum-Sets + Cover: wie oft benutzt
  python tools/insights.py summary        alles kompakt (für Agenten/Reports)
  … jeweils mit --json für maschinenlesbare Ausgabe
"""
import datetime as dt
import json
import statistics
import sys
from collections import defaultdict
from zoneinfo import ZoneInfo

import bf
import store

AUDIO_EXT = {".wav", ".mp3", ".flac", ".aif", ".aiff"}


def display(name, cfg=None):
    cfg = cfg or bf.load_config()
    names = {k.lower(): v for k, v in cfg.get("display_names", {}).items()}
    return names.get((name or "").lower(), (name or "").replace("-", " ").title())


def med(xs):
    xs = [x for x in xs if x is not None]
    return round(statistics.median(xs), 4) if xs else None


def _days_since(iso):
    if not iso:
        return None
    d = dt.datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return (dt.datetime.now(dt.timezone.utc) - d).total_seconds() / 86400


# ------------------------------------------------------------------ Pipeline
def beats():
    out = []
    for d in sorted((bf.ROOT / "01_beats").glob("*")):
        m = bf.read_json(d / "meta.json") if d.is_dir() else None
        if m:
            out.append((d, m))
    return out


def pipeline():
    cfg = bf.load_config()
    tz = ZoneInfo(cfg["schedule"]["timezone"])
    inbox = [f.name for f in (bf.ROOT / "00_inbox").glob("*") if f.is_file() and f.suffix.lower() in AUDIO_EXT]
    stages = {"inbox": len(inbox), "arranged": 0, "rendered": 0, "scheduled": 0, "uploaded": 0}
    items, calendar = [], []
    for d, m in beats():
        st = m.get("status", "arranged")
        stages[st] = stages.get(st, 0) + 1
        s = (m.get("schedule") or {}).get("main")
        item = {"dir": d.name, "name": m.get("name"), "status": st, "genre": m.get("genre"), "bpm": m.get("bpm"),
                "key": m.get("key"), "artists": m.get("artists"), "drumset": m.get("drumset"),
                "title": (m.get("upload") or {}).get("title"), "has_texts": bool(m.get("upload")),
                "scheduled": dt.datetime.fromisoformat(s).astimezone(tz).isoformat(timespec="minutes") if s else None,
                "youtube": (m.get("youtube") or {}).get("main"), "checked": (m.get("pruefung") or {}).get("ok")}
        items.append(item)
        if s:
            calendar.append({"when": item["scheduled"], "title": item["title"] or m.get("name"), "dir": d.name,
                             "status": "hochgeladen" if item["youtube"] else "geplant", "kind": "main"})
            sh = (m.get("schedule") or {}).get("short")
            if sh:
                calendar.append({"when": dt.datetime.fromisoformat(sh).astimezone(tz).isoformat(timespec="minutes"),
                                 "title": (m.get("upload") or {}).get("short_title") or m.get("name"), "dir": d.name,
                                 "status": "hochgeladen" if (m.get("youtube") or {}).get("short") else "geplant", "kind": "short"})
    calendar.sort(key=lambda x: x["when"])
    return {"stages": stages, "inbox": inbox, "beats": items, "calendar": calendar}


# ------------------------------------------------------------------ Video KPIs
def videos(include_shorts=False):
    with store.tx() as c:
        vids = [dict(r) for r in c.execute("SELECT * FROM videos")]
        daily = defaultdict(list)
        for r in c.execute("SELECT * FROM video_daily ORDER BY day"):
            daily[r["video_id"]].append(dict(r))
        totals = {r["video_id"]: dict(r) for r in c.execute("SELECT * FROM video_totals")}
        reach = defaultdict(list)
        for r in c.execute("SELECT * FROM reach_daily ORDER BY day"):
            reach[r["video_id"]].append(dict(r))
        reach_csv = {}
        for r in c.execute("SELECT * FROM reach_csv ORDER BY imported_at"):
            reach_csv[r["video_id"]] = dict(r)
        traffic = defaultdict(list)
        for r in c.execute("SELECT * FROM traffic ORDER BY views DESC"):
            traffic[r["video_id"]].append(dict(r))
        hook = {}
        for r in c.execute("SELECT video_id, watch_ratio FROM retention WHERE ratio BETWEEN 0.09 AND 0.11"):
            hook[r["video_id"]] = r["watch_ratio"]
        sales = defaultdict(lambda: [0, 0.0])
        for r in c.execute("SELECT beat_dir, video_id, beat, amount FROM sales"):
            k = r["beat_dir"] or r["video_id"] or (r["beat"] or "").upper()
            sales[k][0] += 1
            sales[k][1] += r["amount"] or 0
    cfg = bf.load_config()
    out = []
    for v in vids:
        if v.get("is_short") and not include_shorts:
            continue
        pub = (v.get("published_at") or "")[:10]
        rows = daily.get(v["video_id"], [])
        age = _days_since(v.get("published_at"))

        def window(n):
            if not pub:
                return None
            end = (dt.date.fromisoformat(pub) + dt.timedelta(days=n - 1)).isoformat()
            vals = [r["views"] or 0 for r in rows if r["day"] <= end]
            return sum(vals) if vals and age is not None and age >= n else None

        t = totals.get(v["video_id"], {})
        views_total = t.get("views") if t.get("views") is not None else v.get("lifetime_views")
        net_subs = (t.get("subs_gained") or 0) - (t.get("subs_lost") or 0) if t else None
        rr = reach.get(v["video_id"], [])
        first28 = [r for r in rr if pub and r["day"] <= (dt.date.fromisoformat(pub) + dt.timedelta(days=27)).isoformat()]
        imp = sum(r["impressions"] or 0 for r in first28) if first28 else None
        ctr = (sum((r["impressions"] or 0) * (r["ctr"] or 0) for r in first28) / imp) if imp else None
        reach_src = "api" if first28 else None
        # Daten außerhalb der ersten 28 Tage (API später eingerichtet / CSV mit anderem Zeitraum): nur anzeigen,
        # NICHT als „erste 28 Tage“ werten (reach_first28=False -> Testphase lässt sie weg)
        if imp is None and rr:
            imp = sum(r["impressions"] or 0 for r in rr)
            ctr = (sum((r["impressions"] or 0) * (r["ctr"] or 0) for r in rr) / imp) if imp else None
            reach_src = "api (nicht erste 28 Tage)"
        if imp is None and v["video_id"] in reach_csv:
            rc = reach_csv[v["video_id"]]
            imp, ctr, reach_src = rc["impressions"], rc["ctr"], "csv (Zeitraum lt. Export)"
        bd = v.get("beat_dir") or ""
        bname = (bd.split("_")[1] if bd.count("_") >= 1 else bd).upper()
        s_cnt, s_sum = 0, 0.0
        for k in {bd, v["video_id"], bname} - {""}:
            s_cnt += sales.get(k, [0, 0.0])[0]
            s_sum += sales.get(k, [0, 0.0])[1]
        top_src = traffic.get(v["video_id"], [{}])[0].get("source") if traffic.get(v["video_id"]) else None
        out.append({
            "video_id": v["video_id"], "title": v.get("title"), "published": pub, "age_days": round(age, 1) if age else None,
            "is_short": bool(v.get("is_short")), "lane": v.get("lane"), "artists": [display(a, cfg) for a in json.loads(v["artists"])] if v.get("artists") else [],
            "bpm": v.get("bpm"), "key": v.get("musical_key"), "drumset": v.get("drumset"), "vibe": v.get("vibe"),
            "thumb_text": v.get("thumb_text"), "cover": v.get("cover"), "slot": v.get("upload_slot"),
            "hour": v.get("upload_hour_local"), "weekday": v.get("upload_weekday"), "hook_start_sec": v.get("hook_start_sec"),
            "beat_dir": v.get("beat_dir"),
            "views_2d": window(2), "views_7d": window(7), "views_28d": window(28), "views_total": views_total,
            "avg_view_pct": t.get("avg_view_pct"), "avg_view_sec": t.get("avg_view_sec"),
            "subs_net": net_subs, "subs_per_1000": round(1000 * net_subs / views_total, 2) if net_subs is not None and views_total else None,
            "impressions": imp, "ctr": round(ctr, 4) if ctr is not None else None, "reach_source": reach_src,
            "clicks": round(imp * ctr) if imp and ctr is not None else None,
            "hook_retention": round(hook[v["video_id"]], 3) if v["video_id"] in hook else None,
            "top_traffic": top_src, "reach_first28": reach_src == "api", "sales": s_cnt, "revenue": round(s_sum, 2),
        })
    out.sort(key=lambda x: x["published"] or "", reverse=True)
    return out


GROUP_KEYS = {
    "lane": lambda v: [v["lane"]], "artist": lambda v: v["artists"] or [None], "drumset": lambda v: [v["drumset"]],
    "vibe": lambda v: [v["vibe"]], "slot": lambda v: [v["slot"]], "thumb": lambda v: [bool(v["thumb_text"])],
    "cover": lambda v: [v["cover"]], "bpm": lambda v: [None if v["bpm"] is None else f"{int(v['bpm'] // 5 * 5)}–{int(v['bpm'] // 5 * 5 + 4)}"],
    "key": lambda v: [v["key"]],
}


def groups(by="lane", vids=None):
    vids = vids if vids is not None else videos()
    g = defaultdict(list)
    for v in vids:
        for k in GROUP_KEYS[by](v):
            g[k].append(v)
    rows = []
    for k, vs in g.items():
        rows.append({by: k, "videos": len(vs), "median_views_7d": med([v["views_7d"] for v in vs]),
                     "median_views_28d": med([v["views_28d"] for v in vs]), "median_ctr": med([v["ctr"] for v in vs]),
                     "median_avg_view_pct": med([v["avg_view_pct"] for v in vs]),
                     "median_subs_per_1000": med([v["subs_per_1000"] for v in vs]),
                     "median_clicks": med([v["clicks"] for v in vs]), "sales": sum(v["sales"] for v in vs),
                     "revenue": round(sum(v["revenue"] for v in vs), 2)})
    rows.sort(key=lambda r: -(r["median_views_28d"] or r["median_views_7d"] or 0))
    return rows


def topflop(n=5, metric="views_28d", vids=None):
    vids = [v for v in (vids if vids is not None else videos()) if v.get(metric) is not None]
    if len(vids) < 2:
        metric = "views_7d"
        vids = [v for v in videos() if v.get(metric) is not None]
    vids.sort(key=lambda v: -v[metric])
    return {"metric": metric, "top": vids[:n], "flop": list(reversed(vids[-n:])) if len(vids) > n else []}


# ------------------------------------------------------------------ Testphase
def test_phase():
    cfg = bf.load_config()
    tp = cfg.get("test_phase") or {}
    if not tp.get("start"):
        return {"active": False, "hint": "Testphase noch nicht gestartet: in config.json \"test_phase\": {\"start\": \"JJJJ-MM-TT\"} setzen."}
    start = dt.date.fromisoformat(tp["start"])
    weeks = tp.get("weeks", 8)
    end = start + dt.timedelta(weeks=weeks)
    lanes = tp.get("lanes") or cfg.get("active_genres") or []
    min_n = tp.get("min_uploads_per_lane", 6)
    sale_weight = tp.get("sale_weight_clicks", 100)
    vids = [v for v in videos() if v["published"] and start.isoformat() <= v["published"] < end.isoformat()]
    res = []
    for lane in lanes:
        vs = [v for v in vids if v["lane"] == lane]
        clicks = med([v["clicks"] for v in vs if v.get("reach_first28")])  # nur echte Erste-28-Tage-Werte
        fallback = clicks is None
        base = clicks if not fallback else med([v["views_28d"] or v["views_7d"] for v in vs])
        sales = sum(v["sales"] for v in vs)
        score = None if base is None else round(base + sale_weight * sales, 1)
        res.append({"lane": lane, "uploads": len(vs), "median_clicks": clicks, "median_views_28d": med([v["views_28d"] for v in vs]),
                    "median_ctr": med([v["ctr"] for v in vs]), "sales": sales, "score": score,
                    "score_basis": "Views (noch keine Impressionen/CTR)" if fallback else "Impressionen × CTR", "enough_data": len(vs) >= min_n})
    today = dt.date.today()
    done = today >= end
    ready = [r for r in res if r["enough_data"] and r["score"] is not None]
    winner = max(ready, key=lambda r: r["score"])["lane"] if done and len(ready) == len(res) and ready else None
    return {"active": True, "start": start.isoformat(), "end": end.isoformat(), "week": min(weeks, (today - start).days // 7 + 1),
            "weeks": weeks, "rule": f"Höchster Median aus Impressionen × CTR (erste 28 Tage) + {sale_weight} pro Verkauf; "
                                    f"mind. {min_n} Uploads pro Lane. Festgelegt vor Start, wird nicht nachträglich geändert.",
            "lanes": res, "finished": done, "winner": winner}


# ------------------------------------------------------------------ Slots / Usage
def slots(vids=None):
    vids = [v for v in (vids if vids is not None else videos()) if v["slot"]]
    by = defaultdict(list)
    for v in vids:
        by[v["slot"]].append(v)
    rows = [{"slot": k, "videos": len(vs), "median_views_2d": med([v["views_2d"] for v in vs]),
             "median_views_7d": med([v["views_7d"] for v in vs])} for k, vs in by.items()]
    rows.sort(key=lambda r: -(r["median_views_7d"] or 0))
    return {"slots": rows, "note": "YouTube liefert keine Stunden-Daten deiner Zuschauer per API. Diese Auswertung vergleicht "
                                    "deine eigenen Upload-Slots. Aussagekräftig ab ca. 3 Videos pro Slot."}


def usage():
    drum = bf.read_json(bf.ROOT / "state" / "drumset_usage.json", {}) or {}
    cov = bf.read_json(bf.ROOT / "state" / "cover_usage.json", {}) or {}
    sets = []
    for g in sorted((bf.ROOT / "drums").glob("*")):
        if g.is_dir():
            for d in sorted(g.glob("*")):
                if d.is_dir():
                    name = d.name.split("_")[0]
                    sets.append({"set": name, "genre": g.name, "folder": d.name, "used": drum.get(name, 0)})
    pool = [f.name for f in (bf.ROOT / "covers" / "pool").rglob("*") if f.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}]
    covers = [{"cover": f, "used": cov.get(f, 0)} for f in pool]
    covers.sort(key=lambda x: -x["used"])
    unused = sum(1 for c in covers if c["used"] == 0)
    return {"drumsets": sorted(sets, key=lambda s: -s["used"]), "covers": covers, "covers_unused": unused,
            "warnings": ([f"Nur noch {unused} unbenutzte Cover im Pool – neue Bilder in covers/pool/ legen."] if unused < 5 else [])
            + [f"Keine Drum-Sets für {g}" for g in bf.load_config().get("active_genres", [])
               if not any(s["genre"] == g for s in sets)]}


def sales_summary():
    with store.tx() as c:
        rows = [dict(r) for r in c.execute("SELECT * FROM sales ORDER BY date DESC")]
        subs = c.execute("SELECT COUNT(*) FROM subscribers WHERE COALESCE(status,'aktiv')<>'abgemeldet'").fetchone()[0]
        inq = c.execute("SELECT COUNT(*) FROM inquiries WHERE status='offen'").fetchone()[0]
    month = dt.date.today().isoformat()[:7]
    return {"count": len(rows), "revenue": round(sum(r["amount"] or 0 for r in rows), 2),
            "this_month": round(sum(r["amount"] or 0 for r in rows if (r["date"] or "").startswith(month)), 2),
            "recent": rows[:10], "subscribers": subs, "open_inquiries": inq}


def summary():
    vids = videos()
    return {"last_sync": store.kv_get("last_sync"), "videos": len(vids), "pipeline": pipeline()["stages"],
            "lanes": groups("lane", vids), "artists": groups("artist", vids)[:8], "topflop": topflop(5, vids=vids),
            "slots": slots(vids), "test_phase": test_phase(), "sales": sales_summary(), "usage_warnings": usage()["warnings"],
            "data_gaps": data_gaps(vids)}


def data_gaps(vids=None):
    vids = vids if vids is not None else videos()
    gaps = []
    if not store.kv_get("last_sync"):
        gaps.append("Noch nie synchronisiert – python tools/sync.py ausführen.")
    if vids and all(v["ctr"] is None for v in vids):
        gaps.append("Keine Impressionen/CTR – Reporting API braucht 1–2 Tage nach dem ersten Sync, sonst Studio-CSV importieren.")
    unlinked = [v for v in vids if not v["beat_dir"]]
    if unlinked:
        gaps.append(f"{len(unlinked)} Videos ohne meta.json (ältere Uploads) – nur Grundwerte, keine Lane/BPM-Analyse.")
    return gaps


def main():
    args = [a for a in sys.argv[1:] if a != "--json"]
    as_json = "--json" in sys.argv
    cmd = args[0] if args else "summary"
    fn = {"pipeline": pipeline, "videos": videos, "topflop": topflop, "test": test_phase, "slots": slots,
          "usage": usage, "summary": summary, "sales": sales_summary,
          "groups": lambda: groups(args[1] if len(args) > 1 else "lane")}[cmd]
    res = fn()
    print(json.dumps(res, ensure_ascii=False, indent=None if as_json else 2, default=str))


if __name__ == "__main__":
    main()
