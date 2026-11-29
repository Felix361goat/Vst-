"""Schritt 5: Geplante Beats zu YouTube hochladen (privat + automatische Veröffentlichung zum Termin).

  python tools/upload.py          -> TROCKENLAUF: zeigt nur, was hochgeladen würde
  python tools/upload.py --go     -> lädt wirklich hoch

Einmalige Einrichtung: siehe ANLEITUNG.md, Abschnitt „YouTube-Upload einrichten“.
Berechtigungen: youtube.upload (+ nur lesend: youtube.readonly, yt-analytics.readonly) – nichts löschen oder ändern.
"""
import argparse, datetime as dt, sys, time

import bf

import yt  # gemeinsamer Login (Analytics + Lesen + Upload), Token in secrets/


def service():
    return yt.data()


def to_utc(iso):
    return dt.datetime.fromisoformat(iso).astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def upload_one(yt, path, title, desc, tags, publish_at, thumb=None):
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload
    body = {
        "snippet": {"title": title, "description": desc, "tags": tags, "categoryId": "10",
                    "defaultLanguage": "en"},
        "status": {"privacyStatus": "private", "publishAt": to_utc(publish_at),
                   "selfDeclaredMadeForKids": False, "containsSyntheticMedia": False},
    }
    req = yt.videos().insert(part="snippet,status", body=body,
                             media_body=MediaFileUpload(str(path), chunksize=8 * 1024 * 1024, resumable=True))
    resp, tries = None, 0
    while resp is None:
        try:
            status, resp = req.next_chunk()
            if status:
                print(f"    {int(status.progress() * 100)} %", end="\r")
        except HttpError as e:
            if e.resp.status in (500, 502, 503, 504) and tries < 5:
                tries += 1
                time.sleep(2 ** tries)
                continue
            raise
    vid = resp["id"]
    if thumb:
        try:
            yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(thumb), mimetype="image/jpeg")).execute()
        except HttpError as e:
            print(f"    ! Thumbnail nicht gesetzt ({e.resp.status}) – ist dein Kanal per Telefon verifiziert?")
    return vid


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", action="store_true", help="wirklich hochladen")
    ap.add_argument("--no-shorts", action="store_true")
    ap.add_argument("--auto", action="store_true", help="nur wenn config auto_upload=true (für Claude/Automatik)")
    args = ap.parse_args()
    cfg = bf.load_config()
    if args.auto:
        if not cfg.get("auto_upload"):
            sys.exit("auto_upload ist in config.json aus – nichts hochgeladen. Hochladen nur mit seinem OK (--go).")
        args.go = True
    want_shorts = cfg["schedule"].get("upload_shorts_to_youtube", True) and not args.no_shorts
    import pruefer
    now = dt.datetime.now(dt.timezone.utc)
    todo = []
    for d in sorted((bf.ROOT / "01_beats").glob("*")):
        m = bf.read_json(d / "meta.json")
        if not (m and m.get("schedule")):
            continue
        ys = m.get("youtube") or {}
        if ys.get("main") and (ys.get("short") or not want_shorts):
            continue
        pr = m.get("pruefung") or {}
        if not ys.get("main"):
            if not pr.get("ok"):
                print(f"  übersprungen (Prüfer nicht OK – python tools/pruefer.py): {d.name}")
                continue
            if pr.get("fingerprint") != pruefer.fingerprint(d, m):
                print(f"  übersprungen (seit der Prüfung geändert – python tools/pruefer.py nochmal): {d.name}")
                continue
            if dt.datetime.fromisoformat(m["schedule"]["main"]).astimezone(dt.timezone.utc) <= now:
                print(f"  übersprungen (Termin liegt in der Vergangenheit – python tools/schedule.py reset, dann plan): {d.name}")
                continue
        todo.append((d, m))
    if not todo:
        print("Nichts zum Hochladen (erst schedule.py ausführen).")
        return
    print(("HOCHLADEN" if args.go else "TROCKENLAUF – nichts wird hochgeladen. Mit --go wirklich hochladen.") + "\n")
    for d, m in todo:
        u, s = m["upload"], m["schedule"]
        print(f"• {u['title']}\n    Termin: {s['main']}  | Video: {m['video']['main']}")
        if want_shorts:
            print(f"    Short:  {s['short']}  | {u.get('short_title') or u['title']}")
    if not args.go:
        return
    yt = service()
    for d, m in todo:
        u, s = m["upload"], m["schedule"]
        yt_state = m.get("youtube") or {}
        try:
            print(f"> {u['title']}")
            if not yt_state.get("main"):
                yt_state["main"] = upload_one(yt, d / m["video"]["main"], u["title"], u["description"], u["tags"],
                                              s["main"], d / m["video"]["thumbnail"])
                m["youtube"] = yt_state
                bf.write_json(d / "meta.json", m)
            else:
                print("  Hauptvideo ist schon oben – nur der Short fehlt noch.")
            if want_shorts and not yt_state.get("short"):
                short_at = s["short"]
                if dt.datetime.fromisoformat(short_at).astimezone(dt.timezone.utc) <= now:
                    short_at = (now + dt.timedelta(hours=1)).isoformat()
                link = f"\n\nFull beat: https://youtu.be/{yt_state['main']}"
                stitle = (u.get("short_title") or u["title"])[:100]
                yt_state["short"] = upload_one(yt, d / m["video"]["short"], stitle,
                                               (u.get("short_caption") or u["description"]) + link,
                                               u["tags"], short_at)
            m["status"] = "uploaded"
            m["youtube"] = yt_state
            bf.write_json(d / "meta.json", m)
            print(f"  OK  https://youtu.be/{yt_state['main']}")
        except Exception as e:
            msg = str(e)
            print(f"  FEHLER: {msg[:300]}")
            if "quota" in msg.lower() or "uploadLimitExceeded" in msg:
                print("  Tageslimit erreicht – morgen nochmal starten, der Rest bleibt geplant.")
                break


if __name__ == "__main__":
    main()
