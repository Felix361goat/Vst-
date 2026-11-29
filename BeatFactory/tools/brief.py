"""Datenbasis für den Strategen: „Was soll ich als Nächstes machen?“

  python tools/brief.py             -> 3 Brief-Vorschläge als Text (mit Zahlen + Begründung)
  python tools/brief.py --json      -> dasselbe maschinenlesbar (für den Agenten 'stratege')
  python tools/brief.py --save      -> zusätzlich speichern (Dashboard-Karte „Nächster Beat“ + MCP)

Kombiniert: eigene Performance pro Lane/Artist/BPM/Key/Vibe (insights) + Trend-Scout (Ausreißer, frische Releases)
+ verfügbare Drum-Sets (wenig benutzte zuerst, passendes Tempo) + nächster freier Upload-Slot.
Der Agent 'stratege' formuliert daraus die finalen Briefs (Melodie-Idee etc.) – erfindet aber keine Zahlen.
"""
import datetime as dt
import json
import random
import sys

import bf
import insights
import store

KEYS_MINOR = ["C Min", "C# Min", "D Min", "D# Min", "E Min", "F Min", "F# Min", "G Min", "G# Min", "A Min", "A# Min", "B Min"]
MELODY_IDEAS = {
    "detroit": ["Sample-freies Rhodes/E-Piano mit Soul-Akkorden, leicht verstimmt (Tape-Wobble), dazu eine hohe Pluck-Line",
                "Dunkles Klavier-Motiv (Moll, 4 Takte) + gepitchte Vocal-Chops aus eigener Aufnahme",
                "Smoothe Gitarren-Akkorde (Jazz-Voicings) mit Low-Pass, darüber eine einfache Bell-Melodie",
                "Orgel-Pad + kurzes Synth-Lead, viel Platz für die Detroit-Flows (offbeat Hi-Hats lassen Luft)"],
    "emotional": ["Traurige Gitarren-Arpeggios (Akustik, viel Reverb) + leises Piano darunter",
                  "Verträumte Synth-Pads mit Glocken-Melodie, leicht übersteuert (Lo-Fi-Charakter)",
                  "Hoher, gepitchter Vocal-Loop (eigene Stimme) über Moll-Akkorden – hoodtrap-typisch roh",
                  "Klavier-Motiv mit Vinyl-Rauschen, Melodie bricht vor der Hook kurz weg"],
}


def drumset_for(lane, bpm_range):
    sets = [s for s in insights.usage()["drumsets"] if s["genre"] == lane]
    if not sets:
        return None, None
    s = sorted(sets, key=lambda s: s["used"])[0]
    try:
        bpm = float(s["folder"].split("_")[1].lower().replace("bpm", ""))
    except (IndexError, ValueError):
        bpm = sum(bpm_range) / 2
    return s["set"], bpm


def next_slots(n=3):
    """Freie Upload-Slots nach den bereits geplanten (gleiche Logik wie schedule.py)."""
    import schedule as sch
    cfg = bf.load_config()
    taken = {(m.get("schedule") or {}).get("main") for _, m in insights.beats()}
    now = dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=2)
    free = [t for t in sch.slot_times(cfg, now, n + len(taken) + 3) if t.isoformat() not in taken]
    return [t.strftime("%a %d.%m. %H:%M") for t in free[:n]]


def candidates():
    cfg = bf.load_config()
    vids = insights.videos()
    lanes = {r["lane"]: r for r in insights.groups("lane", vids) if r["lane"]}
    artists = {r["artist"]: r for r in insights.groups("artist", vids) if r["artist"]}
    keys = insights.groups("key", vids)
    trends = (store.latest_output("trends") or {}).get("data") or {}
    tr = sorted(trends.get("results", []), key=lambda r: -(r.get("chance") or 0))
    used_keys = {v["key"] for v in vids[:6] if v.get("key")}
    slots = next_slots(3)
    out = []
    genres = cfg.get("genres", {})
    # 1) Trend-Chancen zuerst (wenn vorhanden), sonst Lanes nach eigener Performance
    picks = []
    for r in tr:
        lane = next((g for g, gc in genres.items() if any(insights.display(a, cfg).lower() == r["artist"].lower()
                                                           for a in gc.get("default_artists", []))), None)
        if lane is None:
            lane = "emotional" if r["artist"].lower() in ("xaviersobased", "nettspend", "osamason", "rod wave") else "detroit"
        picks.append((lane, r["artist"], r))
    if not picks:
        for g, gc in genres.items():
            for a in gc.get("default_artists", []):
                picks.append((g, insights.display(a, cfg), None))
    seen_lane_artist = set()
    for lane, artist, tr_row in picks:
        if (lane, artist) in seen_lane_artist or len(out) >= 3:
            continue
        seen_lane_artist.add((lane, artist))
        g = genres.get(lane, {})
        bpm_range = g.get("bpm", [100, 150])
        ds, ds_bpm = drumset_for(lane, bpm_range)
        bpm = ds_bpm or round(sum(bpm_range) / 2)
        free_keys = [k for k in KEYS_MINOR if k not in used_keys]
        key = random.Random(f"{artist}{dt.date.today()}").choice(free_keys or KEYS_MINOR)
        vibe = random.Random(artist).choice(g.get("vibes") or ["Dark"])
        why = []
        if tr_row:
            why.append(f"Trend-Scout: {tr_row['uploads_found']} frische Uploads, Median {tr_row['median_views']} Views "
                       f"({tr_row['median_views_per_day']}/Tag), {tr_row['outlier_count']} Ausreißer kleiner Kanäle")
            rel = tr_row.get("release") or {}
            if rel.get("latest_date"):
                why.append(f"neuer Release „{rel.get('latest_title')}“ ({rel.get('latest_date')})")
        own = artists.get(artist)
        if own and own.get("median_views_28d") is not None:
            why.append(f"bei dir: {own['videos']} Videos, Median {own['median_views_28d']} Views/28 T., CTR {own['median_ctr']}")
        ln = lanes.get(lane)
        if ln and ln.get("median_views_7d") is not None:
            why.append(f"Lane {lane}: Median {ln['median_views_7d']} Views/7 T. über {ln['videos']} Videos")
        if not why:
            why.append("Noch keine eigenen Daten/Trend-Scan – Startpunkt aus deiner Watchlist")
        out.append({"lane": lane, "artists": artist, "bpm": bpm, "key": key, "vibe": vibe, "drumset": ds or f"(noch kein Set in drums/{lane})",
                    "melody": random.Random(artist + lane).choice(MELODY_IDEAS.get(lane, ["freie Melodie"])),
                    "why": " · ".join(why), "slot": slots[len(out)] if len(out) < len(slots) else None,
                    "filename": f"NAME_{int(bpm)}bpm_{key.replace(' ', '').replace('Min', 'min')}_{lane}_{artist.lower().replace(' ', '')}.wav"})
    return out


def main():
    briefs = candidates()
    if "--json" in sys.argv:
        print(json.dumps({"briefs": briefs}, ensure_ascii=False, indent=1))
    else:
        for i, b in enumerate(briefs, 1):
            print(f"{i}. {b['artists']} ({b['lane']}) – {b['bpm']:g} BPM, {b['key']}, {b['vibe']}, Drums {b['drumset']}, Slot {b['slot']}")
            print(f"   Melodie: {b['melody']}\n   Warum: {b['why']}\n   Dateiname: {b['filename']}")
    if "--save" in sys.argv:
        store.save_output("briefs", f"3 Briefs {dt.date.today().isoformat()}",
                          "\n".join(f"{b['artists']} · {b['bpm']:g} BPM · {b['key']}" for b in briefs), {"briefs": briefs})


if __name__ == "__main__":
    main()
