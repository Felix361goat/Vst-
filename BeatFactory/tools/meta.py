"""Schritt 2: Titel, Beschreibung, Tags pro Beat.

Normal schreibt Claude die Texte (Skill „beat-release“) direkt in meta.json -> "upload".
Dieses Skript hilft dabei:
  python tools/meta.py list     -> welche Beats noch Texte brauchen (inkl. Infos für Claude)
  python tools/meta.py check    -> prüft alle Texte gegen YouTube-Regeln (Länge, Tag-Spam, …)
  python tools/meta.py auto     -> Notlösung ohne Claude: Texte aus Vorlage erzeugen
"""
import random, re, sys

import bf

BANNED = [r"\bft\.?\b", r"\bfeat\.?\b", r"\bofficial\b", r"\(official", r"\bleak(ed)?\b"]
VIBES = ["Cold", "Hard", "Smooth", "Dark", "Melodic", "Emotional", "Sad", "Pain", "Hood"]


def beats():
    for d in sorted((bf.ROOT / "01_beats").glob("*")):
        m = bf.read_json(d / "meta.json")
        if m:
            yield d, m


def problems(u, meta, cfg=None):
    """Styleguide + YouTube-Spam-Regeln. Jeder Eintrag = muss vor dem Upload behoben werden."""
    sg = (cfg or {}).get("styleguide", {}) or {}
    tmin, tmax = sg.get("tags_min", 5), sg.get("tags_max", 12)
    hmax, tbmax, first = sg.get("hashtags_max", 3), sg.get("title_type_beat_max", 2), sg.get("first_chars_artist_name", 50)
    p = []
    if not u:
        return ["keine Texte"]
    t = u.get("title", "")
    if not t:
        p.append("Titel fehlt")
    if len(t) > 100:
        p.append(f"Titel zu lang ({len(t)}/100)")
    for b in BANNED:
        if re.search(b, t, re.I):
            p.append(f"Titel enthält verbotenes Wort ({b}) – wirkt wie offizieller Song")
    if t.lower().count("type beat") > tbmax:
        p.append(f"'Type Beat' zu oft im Titel (max {tbmax}×)")
    name = meta["name"]
    if f'"{name.upper()}"' not in t:
        p.append(f'Beat-Name muss in GROSSBUCHSTABEN und in Anführungszeichen stehen: "{name.upper()}"')
    elif t.find(f'"{name.upper()}"') + len(name) + 2 > first:
        p.append(f"Beat-Name steht nicht in den ersten {first} Zeichen")
    if t.lower().count(" x ") > 1:
        p.append("max. 2 Artists (A x B)")
    desc = u.get("description", "")
    if len(desc) > 4900:
        p.append("Beschreibung zu lang")
    if desc.lower().count("type beat") > 6:
        p.append("Beschreibung: zu oft 'type beat' (Spam-Gefahr)")
    n_hash = len(re.findall(r"(?<![\w/])#\w+", desc))
    if n_hash > hmax:
        p.append(f"Beschreibung: {n_hash} Hashtags (max {hmax})")
    if [l for l in desc.splitlines() if l.count(",") >= 6]:
        p.append("Beschreibung enthält Keyword-Liste mit vielen Kommas (Spam-Gefahr)")
    tags = u.get("tags", [])
    if not tmin <= len(tags) <= tmax:
        p.append(f"{len(tags)} Tags – erlaubt {tmin}–{tmax}")
    if sum(len(x) + 3 for x in tags) > 480:
        p.append("Tags zusammen zu lang (max ~480 Zeichen)")
    if any(re.search(r"[<>]", x) for x in tags):
        p.append("Tags dürfen kein < oder > enthalten")
    if len((u.get("thumb_text") or "").split()) > 1:
        p.append("Thumbnail-Text: max 1 Wort")
    return p


OPENERS = ["{name} came together late at night – {vibe} keys over hard-hitting drums.",
           "Cooked up {name} with a {vibe} melody and drums that knock.",
           "{name} is all about that {vibe} {genre} bounce.",
           "This one's called {name}: {vibe} chords, heavy 808s, plenty of space for your verse.",
           "Made {name} for artists who want something {vibe} but still hard.",
           "{name} – a {vibe} {genre} cut built around one simple loop.",
           "Started {name} with a {vibe} sample-free melody and let the drums carry it.",
           "{name} sits right in the {vibe} {genre} pocket.",
           "Late-night session result: {name}, {vibe} and stripped back.",
           "{name} brings that {vibe} energy – easy to write to, hard to skip."]
CLOSERS = ["Drop a comment if you write to it.", "Tag me if you use it – I check every upload.",
           "Hook comes in fast, so you can get straight to it.", "Plenty of room for melodies and adlibs.",
           "Perfect for storytelling verses.", "Let me know which artist should hop on this.",
           "More {genre} beats every week.", "Built for a 3-minute song – intro, hook, verse, bridge.",
           "Use it for your next freestyle or a real song.", "Turn it up – the 808 hits different."]


SECTION_NAMES = {"intro": "Intro", "hook": "Hook", "verse": "Verse", "bridge": "Bridge", "outro": "Outro", "switch": "Beat Switch"}


def chapters(meta):
    """YouTube-Kapitel aus dem Arrangement: erstes bei 0:00, mind. 3 Kapitel à ≥ 10 s – sonst leer (YouTube ignoriert sie dann)."""
    out, seen = [], {}
    for s in meta.get("sections") or []:
        name = SECTION_NAMES.get(s["section"], s["section"].title())
        seen[name] = seen.get(name, 0) + 1
        label = f"{name} {seen[name]}" if name in ("Hook", "Verse") and seen[name] > 1 else name
        t = int(round(s["start_sec"]))
        if out and t - out[-1][0] < 10:
            continue
        out.append((t, label))
    if not out or out[0][0] != 0 or len(out) < 3:
        return ""
    return "\n".join(f"{t // 60}:{t % 60:02d} {label}" for t, label in out)


def pinned_comment(meta, cfg):
    L = cfg.get("links", {})
    lines = [f"🔥 Lease / buy \"{meta['name']}\": {L.get('beatstore', '')}"]
    if L.get("free_beat_signup"):
        lines.append(f"🎁 Free beat pack: {L['free_beat_signup']}")
    lines.append("Rate it 1-10 👇 and tell me which artist should hop on this")
    return "\n".join(lines)


def title_year():
    """Type-Beat-Titel tragen ab November schon das nächste Jahr (Suchende tippen „… type beat 2027“)."""
    import datetime
    t = datetime.date.today()
    return t.year + 1 if t.month >= 11 else t.year


def auto(meta, cfg):
    names = {k.lower(): v for k, v in cfg.get("display_names", {}).items()}
    nice = lambda x: names.get(x.lower(), x.replace("-", " ").title())
    g = cfg.get("genres", {}).get(meta.get("genre") or "", {})
    artists = [nice(a) for a in meta.get("artists", [])] or [nice(a) for a in g.get("default_artists", [])] or ["Detroit"]
    a_title = " x ".join(artists[:2])
    genre = g.get("label") or nice(meta.get("genre") or "")
    vibe = random.choice(g.get("vibes") or VIBES)
    title = f'[FREE] {a_title} Type Beat - "{meta["name"]}" | {vibe} {genre} Type Beat {title_year()}'.replace("  ", " ")
    if len(title) > 100:
        title = f'[FREE] {a_title} Type Beat - "{meta["name"]}"'
    L = cfg["links"]
    desc = "\n".join([
        f"💰 Purchase / Lease: {L['beatstore']}",
        f"📩 Exclusives & Custom Beats: {L['email']}",
        "",
        random.choice(OPENERS).format(name=f'"{meta["name"]}"', vibe=vibe.lower(), genre=genre) + " "
        + random.choice(CLOSERS).format(genre=genre),
        f"🎹 BPM: {meta['bpm']:g} | Key: {meta['key']}",
        "",
        chapters(meta),
        f"prod. {cfg['producer_name']}",
        "",
        "FREE for non-profit use only – credit required: (prod. " + cfg["producer_name"] + ")",
        "For monetized releases (Spotify, Apple Music, YouTube etc.) purchase a lease.",
        "",
        f"📸 {L['instagram']}" if L.get("instagram") else "",
        f"🎁 Free beats: {L['free_beat_signup']}" if L.get("free_beat_signup") else "",
        "",
        f"#{re.sub(r'[^a-z0-9]', '', artists[0].lower())}typebeat #{re.sub(r'[^a-z0-9]', '', genre.lower()) or 'trap'}typebeat #typebeat",
    ])
    desc = re.sub(r"\n{3,}", "\n\n", desc).strip()
    tags = []
    for a in artists[:2]:
        tags += [f"{a.lower()} type beat", f"{a.lower()} type beat {title_year()}"]
    if genre:
        tags += [f"{genre.lower()} type beat", genre.lower()]
    tags += [f"{meta['bpm']:g} bpm type beat", "free type beat"]
    # Titel-Test („Testen & vergleichen“): je Variante genau EINE Änderung
    variants = []
    alt_vibe = [v for v in (g.get("vibes") or VIBES) if v != vibe]
    if alt_vibe:
        variants.append(title.replace(f"| {vibe} ", f"| {random.choice(alt_vibe)} ", 1))
    key_short = str(meta.get("key", "")).replace("min", " Min").replace("maj", " Maj").strip()
    variants.append(f'[FREE] {a_title} Type Beat - "{meta["name"]}" ({meta["bpm"]:g} BPM / {key_short}) | {genre}'.replace("  ", " "))
    full = {"title": title, "description": desc, "tags": list(dict.fromkeys(tags))[:12]}
    base_p = set(problems(full, meta, cfg))
    variants = [v for v in dict.fromkeys(variants)
                if v != title and not (set(problems({**full, "title": v}, meta, cfg)) - base_p)][:2]
    return {"title": title, "title_variants": variants, "description": desc, "tags": list(dict.fromkeys(tags))[:12], "thumb_text": "",
            "short_title": f'{a_title} Type Beat - "{meta["name"]}" #shorts', "pinned_comment": pinned_comment(meta, cfg),
            "vibe": vibe, "source": "auto"}


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    cfg = bf.load_config()
    bad = 0
    for d, m in beats():
        u = m.get("upload")
        if cmd == "list" and not u:
            print(f"{d.name}: name={m['name']} bpm={m['bpm']:g} key={m['key']} genre={m['genre']} "
                  f"artists={m['artists']} drums={m['drumset']} dauer={m['duration_sec']}s")
        elif cmd == "check" and u:
            p = problems(u, m, cfg)
            print(f"{'OK ' if not p else 'FIX'} {d.name}" + ("" if not p else "  -> " + "; ".join(p)))
            bad += bool(p)
        elif cmd == "auto" and not u:
            m["upload"] = auto(m, cfg)
            bf.write_json(d / "meta.json", m)
            print(f"auto -> {d.name}: {m['upload']['title']}")
    if cmd == "check" and bad:
        sys.exit(1)


if __name__ == "__main__":
    main()
