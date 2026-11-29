"""Vorhersage-Log: VOR jedem Upload eine Prognose festhalten, NACH 7/28 Tagen mit dem echten Ergebnis vergleichen.
So wird mit jedem eigenen Video messbar, wie gut das System wirklich ist (der ehrlichste Test).

  python tools/forecast.py predict     -> Prognose für alle geplanten, noch nicht prognostizierten Beats
  python tools/forecast.py evaluate    -> Prognosen mit echten Views vergleichen (nach dem Sync)
  python tools/forecast.py show        -> Trefferquote + Liste

Prognose = deine eigene Historie (Median + Spanne der Views nach 28 Tagen, Lane-Faktor),
verschoben um das Backtest-Modell (Titel/Thumbnail-Merkmale) – aber NUR, wenn der Backtest „brauchbar“ ist.
Ohne genug eigene Videos (< 5) gibt es keine Zahl, sondern „zu wenig Daten“.
"""
import datetime as dt
import json
import math
import statistics
import sys

import numpy as np

import bf
import insights
import store

SCHEMA = """CREATE TABLE IF NOT EXISTS predictions(beat_dir TEXT PRIMARY KEY, made_at TEXT, lane TEXT, low REAL, mid REAL, high REAL,
    basis TEXT, model_shift REAL, video_id TEXT, actual_7d INTEGER, actual_28d INTEGER, evaluated_at TEXT);"""


def db():
    c = store.connect()
    c.executescript(SCHEMA)
    return c


def model_shift(beat_dir, meta):
    """log10-Verschiebung aus dem Backtest-Modell (Titel/Thumbnail), begrenzt auf ±0.3 (= Faktor 0.5–2)."""
    rules = bf.read_json(bf.ROOT / "state" / "learned_rules.json", {}) or {}
    m = rules.get("model")
    if not m or not rules.get("usable"):
        return 0.0, "Backtest noch nicht brauchbar – nur eigene Historie"
    import backtest
    import thumbs
    f = backtest.title_features((meta.get("upload") or {}).get("title"), insights.display((meta.get("artists") or [""])[0]))
    th = beat_dir / ((meta.get("video") or {}).get("thumbnail") or "thumbnail.jpg")
    if th.exists():
        f.update({"th_" + k: v for k, v in thumbs.measure(th).items()})
    tags = (meta.get("upload") or {}).get("tags") or []
    f.update({"tags_n": len(tags)})
    x = np.array([((f.get(k) if f.get(k) is not None else mu) - mu) / sd for k, mu, sd in zip(m["features"], m["mean"], m["std"])])
    shift = float(m["beta"][0] + x @ np.array(m["beta"][1:]))
    return max(-0.3, min(0.3, shift)), f"Backtest-Modell (AUC {rules.get('test_auc')}) verschiebt um Faktor {10 ** max(-0.3, min(0.3, shift)):.2f}"


def predict():
    vids = insights.videos()
    c = db()
    done = {r[0] for r in c.execute("SELECT beat_dir FROM predictions")}
    n = 0
    for d, m in insights.beats():
        if d.name in done or not m.get("upload") or (m.get("youtube") or {}).get("main"):
            continue
        lane = m.get("genre")
        own = [v["views_28d"] for v in vids if v.get("views_28d") is not None]
        lane_v = [v["views_28d"] for v in vids if v.get("views_28d") is not None and v.get("lane") == lane]
        if len(own) < 5:
            c.execute("INSERT INTO predictions(beat_dir, made_at, lane, basis) VALUES(?,?,?,?)",
                      (d.name, dt.datetime.now().isoformat(timespec="minutes"), lane, f"zu wenig Daten ({len(own)} eigene Videos mit 28-Tage-Werten, mind. 5)"))
            n += 1
            continue
        base = lane_v if len(lane_v) >= 3 else own
        q1, med, q3 = np.quantile(base, [0.25, 0.5, 0.75])
        shift, why = model_shift(d, m)
        f = 10 ** shift
        basis = f"{len(base)} eigene Videos ({'Lane ' + lane if base is lane_v else 'alle Lanes'}) · {why}"
        c.execute("INSERT INTO predictions(beat_dir, made_at, lane, low, mid, high, basis, model_shift) VALUES(?,?,?,?,?,?,?,?)",
                  (d.name, dt.datetime.now().isoformat(timespec="minutes"), lane, q1 * f, med * f, q3 * f, basis, shift))
        n += 1
    c.commit()
    c.close()
    print(f"{n} Prognosen gespeichert.")


def evaluate():
    vids = {v["beat_dir"]: v for v in insights.videos() if v.get("beat_dir")}
    c = db()
    rows = c.execute("SELECT beat_dir FROM predictions WHERE actual_28d IS NULL").fetchall()
    for (bd,) in rows:
        v = vids.get(bd)
        if v:
            c.execute("UPDATE predictions SET video_id=?, actual_7d=?, actual_28d=?, evaluated_at=? WHERE beat_dir=?",
                      (v["video_id"], v.get("views_7d"), v.get("views_28d"), dt.date.today().isoformat() if v.get("views_28d") is not None else None, bd))
    c.commit()
    c.close()


def show():
    c = db()
    rows = [dict(r) for r in c.execute("SELECT * FROM predictions ORDER BY made_at DESC")]
    c.close()
    done = [r for r in rows if r["actual_28d"] is not None and r["mid"] is not None]
    inside = sum(1 for r in done if r["low"] <= r["actual_28d"] <= r["high"])
    err = [abs(math.log10((r["actual_28d"] + 1) / (r["mid"] + 1))) for r in done]
    return {"predictions": len(rows), "evaluated": len(done),
            "inside_range": f"{inside}/{len(done)}" if done else None,
            "median_error_factor": round(10 ** statistics.median(err), 2) if err else None,
            "note": "Bei einer ehrlichen 25–75 %-Spanne sollten ~50 % der Ergebnisse drin liegen. Viel weniger = System überschätzt sich.",
            "rows": rows[:20]}


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "show"
    if cmd == "predict":
        predict()
    elif cmd == "evaluate":
        evaluate()
        print(json.dumps(show(), ensure_ascii=False, indent=1, default=str))
    else:
        print(json.dumps(show(), ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
