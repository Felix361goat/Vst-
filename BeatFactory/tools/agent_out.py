"""Agenten speichern ihre Ergebnisse hier (für Dashboard, MCP und die Kurznachricht ans Handy).

  python tools/agent_out.py report  "Wochenreport KW48"  report.md
  python tools/agent_out.py briefs  "3 Briefs"           briefs.json     (JSON: {"briefs":[{lane,artists,bpm,key,vibe,drumset,melody,why,slot}]})
  python tools/agent_out.py trends  "Trend-Kommentar"    notiz.md
  python tools/agent_out.py report  "…" report.md --notify   -> zusätzlich Kurznachricht per ntfy (wenn in config.json notify.ntfy_topic gesetzt)
"""
import json
import sys
from pathlib import Path

import bf
import store


def notify(title, text):
    topic = (bf.load_config().get("notify") or {}).get("ntfy_topic", "").strip()
    if not topic:
        return False
    import urllib.request
    body = json.dumps({"topic": topic, "title": title, "message": text[:3500], "tags": ["musical_note"]}).encode()
    req = urllib.request.Request("https://ntfy.sh/", data=body, headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=10)
        return True
    except Exception:
        return False


def main():
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    kind, title, path = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    text = path.read_text(encoding="utf-8")
    data = None
    if path.suffix.lower() == ".json":
        data = json.loads(text)
        text = "\n".join(f"{b.get('artists')} · {b.get('bpm')} BPM · {b.get('key')} · {b.get('vibe')}" for b in data.get("briefs", [])) or text
    store.save_output(kind, title, text, data)
    print(f"gespeichert: {kind} – {title}")
    if "--notify" in sys.argv:
        print("Nachricht gesendet" if notify(title, text) else "keine Nachricht (notify.ntfy_topic in config.json leer?)")


if __name__ == "__main__":
    main()
