"""Tägliche Routine ohne Claude (Windows-Aufgabenplanung): Sync -> Prognosen abgleichen -> Kurznachricht.

  python tools/daily.py           -> täglich
  python tools/daily.py mittwoch  -> + Trend-Scout-Daten
  python tools/daily.py sonntag   -> + 3 Brief-Vorschläge (Daten) speichern
Die Kurznachricht kommt per ntfy (config.json -> notify.ntfy_topic). Die ausführliche Auswertung macht Claude (geplante Aufgaben).
"""
import datetime as dt
import sys
import traceback

import agent_out
import forecast
import insights
import store
import sync


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "taeglich"
    lines = []
    try:
        r = sync.run(interactive=False)
        lines.append(f"Sync OK: {r['videos']} Videos")
        forecast.evaluate()
    except Exception as e:
        store.log("daily", False, traceback.format_exc()[-1500:])
        agent_out.notify("BeatFactory: Sync-Fehler", f"{e}\nEinmal SYNC.bat starten (Anmeldung?).")
        sys.exit(1)
    vids = insights.videos()
    recent = [v for v in vids if v.get("age_days") is not None and v["age_days"] <= 7]
    if recent:
        best = max(recent, key=lambda v: v.get("views_total") or 0)
        lines.append(f"Letzte 7 Tage: {len(recent)} Uploads, bestes: „{best['title'][:50]}“ ({best.get('views_total')} Views)")
    p = insights.pipeline()
    if p["inbox"]:
        lines.append(f"{len(p['inbox'])} Melodien warten in der Inbox")
    nxt = next((c for c in p["calendar"] if c["status"] == "geplant"), None)
    if nxt:
        lines.append(f"Nächster Upload: {nxt['when'][:16].replace('T', ' ')}")
    if mode == "mittwoch":
        try:
            import trend_scout
            trend_scout.main()
            lines.append("Trend-Scout aktualisiert")
        except SystemExit:
            pass
        except Exception as e:
            lines.append(f"Trend-Scout fehlgeschlagen: {str(e)[:80]}")
    if mode == "sonntag":
        import brief
        sys.argv = ["brief.py", "--save"]
        brief.main()
        lines.append("3 Brief-Vorschläge gespeichert (Claude verfeinert sie)")
    agent_out.notify(f"BeatFactory {dt.date.today():%d.%m.}", "\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
