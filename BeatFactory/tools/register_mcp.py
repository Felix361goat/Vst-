"""Trägt den BeatFactory-MCP-Server in Claude Desktop ein (%APPDATA%\\Claude\\claude_desktop_config.json).
Bestehende Einträge bleiben erhalten; vorher wird eine Sicherungskopie angelegt (.bak)."""
import json
import os
import shutil
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
if os.name == "nt":
    cfg_dir = Path(os.environ["APPDATA"]) / "Claude"
elif sys.platform == "darwin":
    cfg_dir = Path.home() / "Library" / "Application Support" / "Claude"
else:
    cfg_dir = Path.home() / ".config" / "Claude"
cfg_dir.mkdir(parents=True, exist_ok=True)
path = cfg_dir / "claude_desktop_config.json"
data = {}
if path.exists():
    shutil.copy2(path, path.with_suffix(".json.bak"))
    try:
        data = json.loads(path.read_text(encoding="utf-8") or "{}")
    except json.JSONDecodeError:
        sys.exit(f"{path} ist kein gültiges JSON – bitte von Hand prüfen. Nichts geändert.")
data.setdefault("mcpServers", {})["beatfactory"] = {
    "command": sys.executable,
    "args": [str(root / "tools" / "mcp_server.py")],
    "env": {"PYTHONIOENCODING": "utf-8"},
}
assistant = root.parent / "beat-dashboard" / "assistant_mcp.py"
if assistant.exists():   # Sprach-Assistent: Aufgaben, Content-Plan, Drehs, Leads, Verkäufe
    data["mcpServers"]["assistent"] = {
        "command": sys.executable,
        "args": [str(assistant)],
        "env": {"PYTHONIOENCODING": "utf-8", "BEATFACTORY_DIR": str(root)},
    }
path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"OK – eingetragen in {path}")
print("Claude Desktop komplett beenden (auch im Infobereich) und neu starten. Dann fragen: „Wie liefen meine letzten Videos?“")
if assistant.exists():
    print("Sprach-Assistent ist auch drin: „Was steht heute an?“, „Erinner mich Freitag an die Drum-Sets“ (Mikrofon oder Win+H).")
