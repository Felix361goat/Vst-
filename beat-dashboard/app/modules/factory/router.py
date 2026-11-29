"""/api/factory/* – Brücke zur BeatFactory (liest state/beatfactory.db + 01_beats/*/meta.json über tools/insights.py)."""
from __future__ import annotations

import asyncio
import datetime as dt
import importlib
import json
import sys
import tempfile
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel

from ... import jobs
from ...config import ROOT, settings

router = APIRouter()
_LOADED = None


def bf_root() -> Path:
    p = (settings.get("BEATFACTORY_DIR") or "").strip()
    return Path(p) if p else (ROOT.parent / "BeatFactory")


def tools():
    """BeatFactory/tools importieren (einmal pro Ordner)."""
    global _LOADED
    root = bf_root()
    if not (root / "tools" / "insights.py").exists():
        raise HTTPException(404, f"BeatFactory nicht gefunden unter {root} – Pfad unter Einstellungen eintragen.")
    if _LOADED != root:
        sys.path.insert(0, str(root / "tools"))
        for m in ("bf", "store", "insights", "import_studio"):
            if m in sys.modules:
                importlib.reload(sys.modules[m])
        _LOADED = root
    import insights, store, import_studio  # noqa: E401
    return insights, store, import_studio


@router.get("/overview")
def overview():
    insights, store, _ = tools()
    s = insights.summary()
    s["briefs"] = store.latest_output("briefs")
    s["trends"] = store.latest_output("trends")
    s["report"] = store.latest_output("report")
    s["reminders"] = reminders()
    s["root"] = str(bf_root())
    return json.loads(json.dumps(s, default=str))


@router.get("/pipeline")
def pipeline():
    return tools()[0].pipeline()


@router.get("/videos")
def videos(shorts: bool = False):
    return tools()[0].videos(shorts)


@router.get("/groups")
def groups(by: str = "lane"):
    insights = tools()[0]
    if by not in insights.GROUP_KEYS:
        raise HTTPException(400, "unbekannte Gruppe")
    return insights.groups(by)


@router.get("/topflop")
def topflop(n: int = 5):
    return tools()[0].topflop(n)


@router.get("/test")
def test_phase():
    return tools()[0].test_phase()


@router.get("/slots")
def slots():
    return tools()[0].slots()


@router.get("/usage")
def usage():
    return tools()[0].usage()


@router.get("/output/{kind}")
def output(kind: str, history: int = 0):
    _, store, _ = tools()
    if history:
        with store.tx() as c:
            rows = [dict(r) for r in c.execute("SELECT id, ts, kind, title FROM agent_outputs WHERE kind=? ORDER BY id DESC LIMIT ?", (kind, history))]
        return rows
    return store.latest_output(kind) or {}


def reminders():
    """Manuelle Aufgaben, die keine API erledigen darf: Playlist zuordnen, Thumbnail-A/B-Test, Studio-Checks."""
    insights, store, _ = tools()
    cfg = json.loads((bf_root() / "config.json").read_text(encoding="utf-8"))
    done = store.kv_get("reminders_done", {}) or {}
    out = []
    for v in insights.videos():
        age = v.get("age_days") or 0
        lane = (cfg.get("genres") or {}).get(v.get("lane") or "", {})
        if v.get("lane") and lane.get("lane_playlist") and f"pl:{v['video_id']}" not in done and age < 14:
            out.append({"id": f"pl:{v['video_id']}", "text": f"„{v['title']}“ zur Playlist „{lane['lane_playlist']}“ hinzufügen (Testphase)",
                        "link": f"https://studio.youtube.com/video/{v['video_id']}/edit"})
        if 0 <= age <= 3 and f"ab:{v['video_id']}" not in done:
            out.append({"id": f"ab:{v['video_id']}", "text": f"Thumbnail-A/B-Test („Testen & vergleichen“, bis zu 3 Varianten) für „{v['title']}“ starten",
                        "link": f"https://studio.youtube.com/video/{v['video_id']}/edit"})
        bd = v.get("beat_dir")
        meta = json.loads((bf_root() / "01_beats" / bd / "meta.json").read_text(encoding="utf-8")) if bd and (bf_root() / "01_beats" / bd / "meta.json").exists() else {}
        up = meta.get("upload") or {}
        if 0 <= age <= 7 and up.get("pinned_comment") and f"pin:{v['video_id']}" not in done:
            out.append({"id": f"pin:{v['video_id']}", "text": f"Kommentar anpinnen bei „{v['title']}“: {up['pinned_comment'][:140]}",
                        "link": f"https://www.youtube.com/watch?v={v['video_id']}", "copy": up["pinned_comment"]})
        if 0 <= age <= 7 and f"end:{v['video_id']}" not in done:
            out.append({"id": f"end:{v['video_id']}", "text": f"Endbildschirm (letzte 20 s) bei „{v['title']}“: bestes Video + Lane-Playlist + Abonnieren",
                        "link": f"https://studio.youtube.com/video/{v['video_id']}/editor"})
        sh = (meta.get("youtube") or {}).get("short")
        if sh and 0 <= age <= 7 and f"rel:{sh}" not in done:
            out.append({"id": f"rel:{sh}", "text": f"Short von „{v['title']}“: „Ähnliches Video“ auf das Hauptvideo setzen (Short → Haupt-Video-Klicks)",
                        "link": f"https://studio.youtube.com/video/{sh}/edit"})
        tt = (meta.get("video") or {}).get("thumb_test")
        if tt and not tt.get("result") and 10 <= age <= 30 and f"abres:{v['video_id']}" not in done:
            out.append({"id": f"abres:{v['video_id']}", "text": f"Thumbnail-Test bei „{v['title']}“ (Variable: {tt['variable']}) – Gewinner im Tab „Thumbnails“ eintragen",
                        "link": f"https://studio.youtube.com/video/{v['video_id']}/analytics/tab-overview/period-default"})
        if 7 <= age <= 10 and v.get("ctr") is not None and v["ctr"] < 0.03 and f"ctr:{v['video_id']}" not in done:
            out.append({"id": f"ctr:{v['video_id']}", "text": f"CTR nur {v['ctr'] * 100:.1f} % bei „{v['title']}“ – Thumbnail/Titel tauschen?",
                        "link": f"https://studio.youtube.com/video/{v['video_id']}/edit"})
    return out


class Done(BaseModel):
    id: str


@router.post("/reminders/done")
def reminder_done(body: Done):
    _, store, _ = tools()
    d = store.kv_get("reminders_done", {}) or {}
    d[body.id] = dt.date.today().isoformat()
    store.kv_set("reminders_done", d)
    return {"ok": True}


# ---------------------------------------------------------------- Sync (läuft mit gespeichertem Login, ohne Browser)
async def _sync(job):
    root = bf_root()
    job.update(message="Synchronisiere mit YouTube …")
    proc = await asyncio.create_subprocess_exec(sys.executable, str(root / "tools" / "sync.py"), "--no-browser", cwd=str(root),
                                                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
    out, _ = await proc.communicate()
    text = out.decode("utf-8", errors="replace")
    if proc.returncode != 0:
        raise RuntimeError(text[-600:] or "Sync fehlgeschlagen")
    return {"output": text[-1500:]}


@router.post("/sync")
async def sync():
    tools()
    return {"job": jobs.start("YouTube-Sync", _sync)}


# ---------------------------------------------------------------- Verkäufe, Mailingliste, Anfragen
class SaleIn(BaseModel):
    date: str
    beat: str
    license: str = ""
    amount: float
    currency: str = "EUR"
    buyer: str = ""
    notes: str = ""


@router.get("/sales")
def sales():
    return tools()[0].sales_summary()


@router.post("/sales")
def add_sale(s: SaleIn):
    _, store, _ = tools()
    try:
        dt.date.fromisoformat(s.date)
    except ValueError:
        raise HTTPException(400, "Datum im Format JJJJ-MM-TT")
    with store.tx() as c:
        c.execute("INSERT INTO sales(date, beat, license, amount, currency, buyer, source, notes) VALUES(?,?,?,?,?,?,?,?)",
                  (s.date, s.beat.upper(), s.license, s.amount, s.currency, s.buyer, "manuell", s.notes))
    return {"ok": True}


@router.delete("/sales/{sid}")
def del_sale(sid: int):
    _, store, _ = tools()
    with store.tx() as c:
        # nichts endgültig löschen: Zeile in den Papierkorb-Tabelle verschieben
        c.execute("CREATE TABLE IF NOT EXISTS sales_papierkorb AS SELECT *, '' AS removed_at FROM sales WHERE 0")
        c.execute("INSERT INTO sales_papierkorb SELECT *, datetime('now') FROM sales WHERE id=?", (sid,))
        c.execute("DELETE FROM sales WHERE id=?", (sid,))
    return {"ok": True}


@router.post("/import/{kind}")
async def import_file(kind: str, file: UploadFile = File(...)):
    if kind not in ("reach", "sales"):
        raise HTTPException(400, "kind = reach | sales")
    _, _, imp = tools()
    suffix = Path(file.filename or "x.csv").suffix.lower()
    if suffix not in (".csv", ".zip"):
        raise HTTPException(400, "Nur .csv oder .zip")
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(await file.read())
    import contextlib, io
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            imp.import_reach(tmp.name, f"Studio-Export {dt.date.today().isoformat()}") if kind == "reach" else imp.import_sales(tmp.name)
    except SystemExit as e:
        raise HTTPException(400, str(e))
    finally:
        Path(tmp.name).unlink(missing_ok=True)
    return {"message": buf.getvalue().strip()}


class SubIn(BaseModel):
    email: str
    name: str = ""
    source: str = "manuell"


@router.post("/subscribers")
def add_sub(s: SubIn):
    _, store, _ = tools()
    if "@" not in s.email:
        raise HTTPException(400, "Ungültige E-Mail")
    with store.tx() as c:
        c.execute("INSERT OR IGNORE INTO subscribers(email, name, source, signed_up, status) VALUES(?,?,?,?,?)",
                  (s.email.strip().lower(), s.name, s.source, dt.date.today().isoformat(), "aktiv"))
    return {"ok": True}


class InqIn(BaseModel):
    contact: str
    channel: str = "instagram"
    topic: str = ""
    notes: str = ""


@router.get("/inquiries")
def inquiries():
    _, store, _ = tools()
    with store.tx() as c:
        return [dict(r) for r in c.execute("SELECT * FROM inquiries ORDER BY status='offen' DESC, id DESC LIMIT 100")]


@router.post("/inquiries")
def add_inquiry(i: InqIn):
    _, store, _ = tools()
    with store.tx() as c:
        c.execute("INSERT INTO inquiries(date, contact, channel, topic, notes) VALUES(?,?,?,?,?)",
                  (dt.date.today().isoformat(), i.contact, i.channel, i.topic, i.notes))
    return {"ok": True}


@router.post("/inquiries/{iid}/close")
def close_inquiry(iid: int):
    _, store, _ = tools()
    with store.tx() as c:
        c.execute("UPDATE inquiries SET status='erledigt' WHERE id=?", (iid,))
    return {"ok": True}


@router.get("/links")
def links():
    cfg = json.loads((bf_root() / "config.json").read_text(encoding="utf-8"))
    return {"links": cfg.get("links", {}), "producer": cfg.get("producer_name")}


# ------------------------------------------------------------------ Thumbnail-Studio
THUMB_FILES = {"thumbnail_A.jpg", "thumbnail_B.jpg", "thumbnail_C.jpg", "thumbnail_vergleich.jpg", "thumbnail.jpg"}


def _beat_dir(name: str) -> Path:
    """Nur echte Ordner aus 01_beats (kein Pfad von außen)."""
    base = bf_root() / "01_beats"
    for d in base.iterdir() if base.exists() else []:
        if d.is_dir() and d.name == name:
            return d
    raise HTTPException(404, "Beat nicht gefunden")


@router.get("/thumbs")
def thumbs():
    _, store, _ = tools()
    base = bf_root() / "01_beats"
    beats = []
    for d in sorted(base.glob("*"), reverse=True) if base.exists() else []:
        mp = d / "meta.json"
        if not (d.is_dir() and mp.exists()):
            continue
        m = json.loads(mp.read_text(encoding="utf-8"))
        tt = (m.get("video") or {}).get("thumb_test")
        beats.append({"dir": d.name, "name": m.get("name"), "lane": m.get("genre"), "status": m.get("status"),
                      "video_id": (m.get("youtube") or {}).get("main"), "cover": (m.get("video") or {}).get("cover_used"),
                      "test": tt, "has_thumbs": (d / "thumbnail_A.jpg").exists(),
                      "titles": [t for t in [(m.get("upload") or {}).get("title")] + ((m.get("upload") or {}).get("title_variants") or []) if t]})
    return {"beats": beats[:40], "defaults": store.kv_get("thumb_defaults", {}) or {},
            "history": (store.kv_get("thumb_results", []) or [])[-30:]}


@router.get("/thumbs/img/{name}/{fname}")
def thumb_img(name: str, fname: str):
    from fastapi.responses import FileResponse
    if fname not in THUMB_FILES:
        raise HTTPException(400, "Datei nicht erlaubt")
    p = _beat_dir(name) / fname
    if not p.exists():
        raise HTTPException(404, "Bild fehlt")
    return FileResponse(p, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


class ThumbResult(BaseModel):
    dir: str
    winner: str


def _run_studio(*args):
    import subprocess
    root = bf_root()
    r = subprocess.run([sys.executable, str(root / "tools" / "thumbstudio.py"), *args], cwd=str(root),
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    out = (r.stdout + r.stderr).strip()
    if r.returncode:
        raise HTTPException(400, out[-400:] or "Thumbnail-Studio Fehler")
    return out


@router.post("/thumbs/result")
def thumb_result(b: ThumbResult):
    w = b.winner.upper()
    if w not in ("A", "B", "C", "GLEICH"):
        raise HTTPException(400, "Gewinner = A, B, C oder gleich")
    d = _beat_dir(b.dir)
    return {"ok": True, "message": _run_studio("result", d.name, w)}


class ThumbRegen(BaseModel):
    dir: str


@router.post("/thumbs/regen")
def thumb_regen(b: ThumbRegen):
    d = _beat_dir(b.dir)
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    if (meta.get("youtube") or {}).get("main"):
        raise HTTPException(400, "Schon hochgeladen – Thumbnails nicht mehr neu erzeugen (Test läuft ggf. schon).")
    return {"ok": True, "message": _run_studio(d.name, "--show")}


@router.get("/thumbs/prompt/{name}")
def thumb_prompt(name: str):
    d = _beat_dir(name)
    return {"prompt": _run_studio("prompt", d.name).split("\n\n")[0]}
