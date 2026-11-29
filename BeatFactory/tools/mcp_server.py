"""BeatFactory MCP-Server – damit du in jedem Claude-Chat fragen kannst:
„Wie liefen die letzten Videos?“, „Was soll ich als Nächstes machen?“, „Was ist geplant?“

Läuft lokal (stdio), liest nur state/beatfactory.db und 01_beats/*/meta.json.
Lädt NICHTS hoch und ändert nichts auf YouTube. Liest nie secrets/.

Einrichten: EINRICHTEN_MCP.bat (trägt den Server in Claude Desktop ein) – oder in Claude Code ist er über .mcp.json aktiv.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import insights  # noqa: E402
import store  # noqa: E402

try:
    from mcp.server.mcpserver import MCPServer as _Server  # mcp >= 2
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as _Server

mcp = _Server("beatfactory")


def _fmt(x):
    return json.loads(json.dumps(x, ensure_ascii=False, default=str))


def _slim(v):
    keys = ("title", "published", "lane", "artists", "bpm", "key", "drumset", "vibe", "slot", "views_7d", "views_28d",
            "views_total", "impressions", "ctr", "avg_view_pct", "hook_retention", "subs_per_1000", "top_traffic", "sales", "video_id")
    return {k: v.get(k) for k in keys}


@mcp.tool()
def overview() -> dict:
    """Kompletter Überblick: letzter Sync, Pipeline, Lanes, Top/Flop, Testphase, Verkäufe, Datenlücken.
    Nutze das zuerst, wenn der Producer allgemein fragt, wie es läuft."""
    s = insights.summary()
    s["topflop"]["top"] = [_slim(v) for v in s["topflop"]["top"]]
    s["topflop"]["flop"] = [_slim(v) for v in s["topflop"]["flop"]]
    return _fmt(s)


@mcp.tool()
def recent_videos(n: int = 10, include_shorts: bool = False) -> list:
    """Die letzten n Videos mit Kennzahlen (Views 7/28 Tage, Impressionen, CTR, Ø % angesehen, Hook-Retention,
    Abos pro 1000 Views, Haupt-Traffic-Quelle, Verkäufe) und Beat-Infos (Lane, Artist, BPM, Key, Drum-Set, Vibe, Slot).
    None bedeutet: keine Daten (z. B. Video zu jung) – nicht schätzen."""
    return _fmt([_slim(v) for v in insights.videos(include_shorts)[:n]])


@mcp.tool()
def performance_by(group: str = "lane") -> list:
    """Median-Performance gruppiert nach: lane, artist, drumset, vibe, slot, bpm, key, thumb (mit/ohne Text), cover."""
    return _fmt(insights.groups(group))


@mcp.tool()
def top_and_flop(n: int = 5) -> dict:
    """Beste und schlechteste n Videos (nach Views in den ersten 28 Tagen, sonst 7 Tagen)."""
    r = insights.topflop(n)
    return _fmt({"metric": r["metric"], "top": [_slim(v) for v in r["top"]], "flop": [_slim(v) for v in r["flop"]]})


@mcp.tool()
def pipeline_status() -> dict:
    """Melodien in der Inbox, fertige/gerenderte/geplante/hochgeladene Beats und der Upload-Kalender."""
    return _fmt(insights.pipeline())


@mcp.tool()
def test_phase() -> dict:
    """Stand der 8-Wochen-Testphase (Lanes als Playlists im selben Kanal) mit der vorab festgelegten Entscheidungsregel."""
    return _fmt(insights.test_phase())


@mcp.tool()
def upload_slots() -> dict:
    """Vergleich der eigenen Upload-Slots (Wochentag/Uhrzeit) nach Views in den ersten 2 und 7 Tagen."""
    return _fmt(insights.slots())


@mcp.tool()
def next_beat_briefs() -> dict:
    """Die zuletzt erstellten 3 Briefs für die nächsten Beats (Artist, BPM, Key, Vibe, Drum-Set, Melodie-Idee,
    Begründung mit Zahlen, Upload-Slot). Wenn keine aktuellen da sind: Agent 'stratege' bzw. Skill 'next-beat-brief' nutzen."""
    out = store.latest_output("briefs")
    return _fmt(out or {"hint": "Noch keine Briefs gespeichert. In Claude Code: 'Was soll ich als Nächstes machen?'"})


@mcp.tool()
def trend_scout() -> dict:
    """Letzte Trend-Scout-Ergebnisse: Ausreißer-Videos (kleine Kanäle, viele Views) pro Artist, aufsteigende Artists."""
    out = store.latest_output("trends")
    return _fmt(out or {"hint": "Noch kein Trend-Scan. python tools/trend_scout.py ausführen."})


@mcp.tool()
def weekly_report() -> dict:
    """Letzter Wochenreport des Analytics-Agenten."""
    out = store.latest_output("report")
    return _fmt(out or {"hint": "Noch kein Wochenreport erstellt."})


@mcp.tool()
def sales_and_leads() -> dict:
    """Beat-Verkäufe (BeatStars-Import + manuell), Mailingliste, offene Anfragen."""
    return _fmt(insights.sales_summary())


@mcp.tool()
def drumset_and_cover_usage() -> dict:
    """Wie oft jedes Drum-Set und jedes Cover-Bild benutzt wurde + Warnungen (z. B. Cover-Pool fast leer)."""
    return _fmt(insights.usage())


if __name__ == "__main__":
    mcp.run(transport="stdio")
