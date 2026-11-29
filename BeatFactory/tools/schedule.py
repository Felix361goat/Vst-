"""Schritt 4: Veröffentlichungstermine verteilen (feste Slots aus config.json, z. B. So 11:00, Di/Do 19:00).

  python tools/schedule.py          -> plant alle fertigen Beats ein und zeigt den Plan
  python tools/schedule.py show     -> nur Plan anzeigen
  python tools/schedule.py reset    -> Termine aller NICHT hochgeladenen Beats löschen
"""
import datetime as dt, sys
from zoneinfo import ZoneInfo

import bf
from meta import problems

DAYS = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6,
        "mo": 0, "di": 1, "mi": 2, "do": 3, "fr": 4, "sa": 5, "so": 6}


def slot_times(cfg, after, count):
    tz = ZoneInfo(cfg["schedule"]["timezone"])
    slots = []
    for s in cfg["schedule"]["slots"]:
        day, hm = s.split()
        h, m = map(int, hm.split(":"))
        slots.append((DAYS[day.lower()[:3]] if day.lower()[:3] in DAYS else DAYS[day.lower()[:2]], h, m))
    out, d = [], after.astimezone(tz).date()
    while len(out) < count:
        for wd, h, m in sorted(slots):
            if d.weekday() == wd:
                t = dt.datetime(d.year, d.month, d.day, h, m, tzinfo=tz)
                if t > after:
                    out.append(t)
        d += dt.timedelta(days=1)
    return out[:count]


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "plan"
    cfg = bf.load_config()
    items = []
    for d in sorted((bf.ROOT / "01_beats").glob("*")):
        m = bf.read_json(d / "meta.json")
        if m:
            items.append((d, m))
    if cmd == "reset":
        for d, m in items:
            if m.get("schedule") and not m.get("youtube"):
                m.pop("schedule")
                if m.get("status") == "scheduled":
                    m["status"] = "rendered"
                bf.write_json(d / "meta.json", m)
        print("Termine zurückgesetzt.")
        return
    if cmd == "plan":
        taken = {m["schedule"]["main"] for _, m in items if m.get("schedule")}
        todo = [(d, m) for d, m in items if not m.get("schedule") and m.get("video") and m.get("upload")
                and not problems(m["upload"], m, cfg)]
        skipped = [d.name for d, m in items if not m.get("schedule") and (d, m) not in todo]
        now = dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=2)
        free = [t for t in slot_times(cfg, now, len(todo) + len(taken) + 5) if t.isoformat() not in taken]
        off = dt.timedelta(hours=cfg["schedule"].get("short_offset_hours", -2))
        for (d, m), t in zip(todo, free):
            m["schedule"] = {"main": t.isoformat(), "short": (t + off).isoformat()}
            m["status"] = "scheduled"
            bf.write_json(d / "meta.json", m)
        for s in skipped:
            print(f"  (noch nicht bereit: {s} – braucht Video + geprüfte Texte)")
    print("\nVeröffentlichungsplan:")
    for d, m in sorted(((d, bf.read_json(d / "meta.json")) for d, _ in items),
                       key=lambda x: (x[1].get("schedule") or {}).get("main", "9")):
        s = m.get("schedule")
        if s:
            t = dt.datetime.fromisoformat(s["main"])
            flag = "HOCHGELADEN" if m.get("youtube") else "geplant"
            print(f"  {t:%a %d.%m. %H:%M}  {flag:11}  {(m.get('upload') or {}).get('title', m['name'])}")


if __name__ == "__main__":
    main()
