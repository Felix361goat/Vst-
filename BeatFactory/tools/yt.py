"""Gemeinsamer YouTube-Zugang für Upload, Sync und Analysen.

Ein einziger OAuth-Login mit genau drei Berechtigungen:
  - yt-analytics.readonly  -> Analytics lesen (Views, Retention, Traffic, Impressionen/CTR über Reporting API)
  - youtube.readonly       -> eigene Videos/Kanal lesen
  - youtube.upload         -> hochladen (nur über upload.py, nur nach deinem OK)
Kein Scope, mit dem man den Kanal verwalten, Videos ändern oder löschen könnte.

Der Token liegt in secrets/token.json. Dieses Modul liest ihn nur über die Google-Bibliothek
und gibt ihn nirgends aus.
"""
import datetime as dt
import json
import sys

import bf

SCOPES = [
    "https://www.googleapis.com/auth/yt-analytics.readonly",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/youtube.upload",
]
SECRETS = bf.ROOT / "secrets"
_CREDS = None


def credentials(interactive=True):
    """OAuth-Credentials mit allen drei Scopes. Öffnet beim ersten Mal den Browser."""
    global _CREDS
    if _CREDS and _CREDS.valid:
        return _CREDS
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError:
        sys.exit("Google-Bibliotheken fehlen. Führe setup.bat aus (oder: pip install -r requirements.txt).")
    token, client = SECRETS / "token.json", SECRETS / "client_secret.json"
    creds = None
    if token.exists():
        try:
            granted = set(json.loads(token.read_text(encoding="utf-8")).get("scopes") or [])
            creds = Credentials.from_authorized_user_file(str(token), SCOPES)
        except ValueError:
            creds, granted = None, set()
        # alter Token (z. B. nur Upload-Recht) -> neu anmelden, damit Analytics funktioniert
        # (die tatsächlich erteilten Scopes stehen in token.json; creds.scopes wäre nur die Anfrage)
        if creds and granted and not set(SCOPES).issubset(granted):
            creds = None
    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
        except Exception:
            creds = None
    if not creds or not creds.valid:
        if not interactive:
            raise RuntimeError("Nicht bei YouTube angemeldet – einmal 'python tools/sync.py' im Fenster starten.")
        if not client.exists():
            sys.exit("secrets/client_secret.json fehlt – siehe ANLEITUNG.md, „YouTube einrichten“.")
        flow = InstalledAppFlow.from_client_secrets_file(str(client), SCOPES)
        creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
        if token.exists():  # nichts löschen: alten Token aufheben (mit Zeitstempel, nichts überschreiben)
            token.replace(SECRETS / f"token.old.{dt.datetime.now():%Y%m%d-%H%M%S}.json")
        token.write_text(creds.to_json(), encoding="utf-8")
    _CREDS = creds
    return creds


def build(api, version, interactive=True):
    from googleapiclient.discovery import build as _build
    return _build(api, version, credentials=credentials(interactive), cache_discovery=False)


def data(interactive=True):
    return build("youtube", "v3", interactive)


def analytics(interactive=True):
    return build("youtubeAnalytics", "v2", interactive)


def reporting(interactive=True):
    return build("youtubereporting", "v1", interactive)
