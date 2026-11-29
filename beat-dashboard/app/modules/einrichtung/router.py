"""/api/einrichtung/* – Status der Einrichtung (nur ob Dateien DA sind – Inhalte aus secrets/ werden nie gelesen)."""
from __future__ import annotations

import json
import os
import secrets as _rnd
import shutil
import subprocess
import sys
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from ...config import ROOT, settings

router = APIRouter()


def bf_root() -> Path:
    p = (settings.get("BEATFACTORY_DIR") or "").strip()
    return Path(p) if p else (ROOT.parent / "BeatFactory")


def _cfg():
    try:
        return json.loads((bf_root() / "config.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _claude_cfg() -> dict:
    if os.name == "nt":
        p = Path(os.environ.get("APPDATA", "")) / "Claude" / "claude_desktop_config.json"
    elif sys.platform == "darwin":
        p = Path.home() / "Library" / "Application Support" / "Claude" / "claude_desktop_config.json"
    else:
        p = Path.home() / ".config" / "Claude" / "claude_desktop_config.json"
    try:
        return (json.loads(p.read_text(encoding="utf-8")) or {}).get("mcpServers", {})
    except (OSError, ValueError):
        return {}


def _last_sync():
    db = bf_root() / "state" / "beatfactory.db"
    if not db.exists():
        return None
    import sqlite3
    try:
        c = sqlite3.connect(db)
        r = c.execute("SELECT value FROM kv WHERE key='last_sync'").fetchone()
        c.close()
        return json.loads(r[0]) if r else None
    except sqlite3.Error:
        return None


def _tasks_registered():
    if os.name != "nt":
        return None
    try:
        r = subprocess.run(["schtasks", "/Query", "/TN", "BeatFactory\\Sync taeglich"], capture_output=True, timeout=10)
        return r.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return None


@router.get("/status")
def status():
    root = bf_root()
    sec = root / "secrets"
    cfg = _cfg()
    links = cfg.get("links") or {}
    mcp = _claude_cfg()
    pool = list((root / "covers" / "pool").rglob("*.jpg")) + list((root / "covers" / "pool").rglob("*.png")) if (root / "covers" / "pool").exists() else []
    drums = [d for g in ("detroit", "emotional") for d in (root / "drums" / g).glob("*") if d.is_dir()] if (root / "drums").exists() else []
    return {
        "bf_found": (root / "tools").exists(),
        "ffmpeg": bool(shutil.which("ffmpeg")),
        "profile": {"producer_name": cfg.get("producer_name", ""), "beatstore": links.get("beatstore", ""), "email": links.get("email", ""),
                    "instagram": links.get("instagram", ""), "free_beat_signup": links.get("free_beat_signup", ""),
                    "ntfy_topic": (cfg.get("notify") or {}).get("ntfy_topic", "")},
        "profile_ok": bool(cfg.get("producer_name")) and not cfg.get("producer_name", "").startswith("DEIN") and "DEINNAME" not in links.get("beatstore", "DEINNAME"),
        "yt_client": (sec / "client_secret.json").exists(),
        "yt_token": (sec / "token.json").exists(),
        "last_sync": _last_sync(),
        "ntfy": bool((cfg.get("notify") or {}).get("ntfy_topic")),
        "voicetag": (root / "tags" / "voicetag.wav").exists(),
        "covers": len(pool), "drumsets": len(drums),
        "claude_beatfactory": "beatfactory" in mcp, "claude_assistent": "assistent" in mcp,
        "bilder_keys": (sec / "bilder.json").exists(), "cloudflare": (sec / "cloudflare.json").exists(),
        "tasks": _tasks_registered(),
        "windows": os.name == "nt",
    }


class Profile(BaseModel):
    producer_name: str = ""
    beatstore: str = ""
    email: str = ""
    instagram: str = ""
    free_beat_signup: str = ""
    ntfy_topic: str = ""


@router.post("/profile")
def save_profile(p: Profile):
    path = bf_root() / "config.json"
    cfg = _cfg()
    if not cfg:
        raise HTTPException(404, "BeatFactory/config.json nicht gefunden")
    shutil.copy2(path, path.with_suffix(".json.bak"))   # Sicherung, nichts geht verloren
    if p.producer_name.strip():
        cfg["producer_name"] = p.producer_name.strip()
    links = cfg.setdefault("links", {})
    for k in ("beatstore", "email", "instagram", "free_beat_signup"):
        if getattr(p, k).strip():
            links[k] = getattr(p, k).strip()
    if p.ntfy_topic.strip():
        cfg.setdefault("notify", {})["ntfy_topic"] = p.ntfy_topic.strip()
    path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    return {"ok": True}


@router.get("/ntfy-topic")
def new_topic():
    return {"topic": "bf-" + _rnd.token_hex(6)}


OPEN = {  # was der Knopf auf DEINEM PC öffnen darf (nur lokal, nur Windows)
    "sync": ("SYNC.bat", "YouTube-Anmeldung + erster Sync"),
    "claude": ("EINRICHTEN_CLAUDE_VERBINDUNG.bat", "Claude verbinden"),
    "aufgaben": ("AUFGABEN_EINRICHTEN.bat", "Automatik einrichten"),
    "secrets": ("secrets", "secrets-Ordner"),
    "inbox": ("00_inbox", "Inbox-Ordner"),
    "covers": ("covers/pool", "Bilder-Ordner"),
    "drums": ("drums", "Drum-Ordner"),
    "tags": ("tags", "Tags-Ordner"),
    "start": ("START_HIER.md", "Anleitung"),
}


@router.post("/open/{what}")
def open_local(what: str, request: Request):
    if what not in OPEN:
        raise HTTPException(400, "unbekannt")
    if request.client is None or request.client.host not in ("127.0.0.1", "::1"):
        raise HTTPException(403, "Nur direkt am PC möglich.")
    target = bf_root() / OPEN[what][0]
    if not target.exists():
        if target.suffix:
            raise HTTPException(404, f"{OPEN[what][0]} nicht gefunden")
        target.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        raise HTTPException(400, f"Nur unter Windows – bitte von Hand öffnen: {target}")
    os.startfile(str(target))  # noqa: S606  (öffnet Explorer/Batch-Fenster lokal)
    return {"ok": True, "message": f"{OPEN[what][1]} geöffnet"}
