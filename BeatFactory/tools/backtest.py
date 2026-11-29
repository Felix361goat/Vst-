"""Backtest: Hätte unser System die erfolgreichen Type-Beat-Videos VORHER erkannt?

  python tools/backtest.py            -> Backtest auf den gesammelten Marktdaten, Ergebnis + gelernte Regeln speichern
  python tools/backtest.py --json     -> maschinenlesbar (für Agent 'skeptiker')

Methode (ehrlich, gegen Selbstbetrug):
 1. Ziel „perf“ = log10(Views) bereinigt um Kanalgröße (Abos), Alter des Videos und Artist (lineare Regression, NUR auf
    den Trainingsdaten geschätzt). perf > 0 = besser als für diesen Kanal/Artist/dieses Alter zu erwarten.
    „Hit“ = obere 20 % von perf.
 2. Zeitlich getrennt: Training = ältere 65 % (nach Upload-Datum), Test = neuere 35 %. Nichts aus dem Test fließt ins Training.
 3. Merkmale nur aus dem, was VOR dem Upload feststeht: Titel, Tags, Beschreibung, Thumbnail, Upload-Zeit, Länge.
    Niemals Views/Likes/Kommentare als Merkmal (Leakage).
 4. Regel = stabil, wenn Effekt in Training UND Test dieselbe Richtung hat und im Training nach Bonferroni-Korrektur
    signifikant ist. Alles andere ist „nicht belegt“.
 5. Modell (Ridge-Regression auf stabilen Merkmalen) -> Test-AUC (Hit ja/nein) mit Bootstrap-Konfidenzintervall.
    AUC 0,5 = Zufall. Erst ab Untergrenze > 0,55 taugt es für Vorhersagen.
Grenzen: Keine CTR/Wiedergabedauer fremder Videos, keine Beat-Qualität messbar -> das Modell erklärt nur einen Teil.
"""
import datetime as dt
import json
import math
import re
import sys

import numpy as np

import bf
import market
import store
import thumbs

VIBES = ["dark", "hard", "cold", "sad", "pain", "emotional", "melodic", "smooth", "hood", "evil", "crazy", "love", "chill", "aggressive"]
EMOJI = re.compile(r"[\U0001F300-\U0001FAFF☀-➿]")


def lane_of(artist, cfg):
    names = {k.lower(): v.lower() for k, v in cfg.get("display_names", {}).items()}
    for lane, g in (cfg.get("genres") or {}).items():
        if any(names.get(a, a).lower() == (artist or "").lower() for a in g.get("default_artists", [])):
            return lane
    emo = (cfg.get("backtest") or {}).get("emotional_artists", ["xaviersobased", "nettspend", "osamason", "rod wave"])
    return "emotional" if (artist or "").lower() in emo else "detroit"


def title_features(t, artist):
    tl = (t or "").lower()
    a = (artist or "").lower()
    pos = tl.find(a) if a else -1
    q = re.search(r'"([^"]+)"', t or "")
    return {
        "t_free": int("[free]" in tl or "(free)" in tl),
        "t_artist_pos": pos if pos >= 0 else 100,
        "t_two_artists": int(" x " in tl),
        "t_year": int(bool(re.search(r"20\d\d", tl))),
        "t_bpm": int("bpm" in tl),
        "t_vibe": int(any(re.search(rf"\b{v}\b", tl) for v in VIBES)),
        "t_name_quoted": int(bool(q)),
        "t_name_caps": int(bool(q) and q.group(1).isupper()),
        "t_len": len(t or ""),
        "t_typebeat_count": tl.count("type beat"),
        "t_pipe": int("|" in tl),
        "t_emoji": int(bool(EMOJI.search(t or ""))),
    }


def dataset():
    cfg = bf.load_config()
    c = market.db()
    snap = {}
    for vid, at, views in c.execute("SELECT video_id, collected_at, views FROM market_snapshots ORDER BY collected_at"):
        snap[vid] = (at, views)  # neuester Stand
    subs = dict(c.execute("SELECT channel_id, subs FROM market_channels").fetchall())
    tf = {vid: json.loads(d) for vid, d in c.execute("SELECT video_id, data FROM thumb_features")}
    rows = []
    for vid, artist, title, desc, tags, ch, pub, dur in c.execute(
            "SELECT video_id, artist, title, description, tags, channel_id, published_at, duration_sec FROM market_videos"):
        if vid not in snap or not pub:
            continue
        at, views = snap[vid]
        p = dt.datetime.fromisoformat(pub.replace("Z", "+00:00"))
        age = max(0.5, (dt.datetime.fromisoformat(at).replace(tzinfo=dt.timezone.utc) - p).total_seconds() / 86400)
        if age < 3 or (dur and dur < 61):  # zu jung / Shorts raus
            continue
        vienna = p.astimezone(dt.timezone(dt.timedelta(hours=1)))
        d = {"video_id": vid, "artist": artist, "lane": lane_of(artist, cfg), "published": pub[:10], "views": views,
             "log_views": math.log10(views + 1), "log_subs": math.log10((subs.get(ch) or 0) + 10), "log_age": math.log10(age),
             "hour": vienna.hour, "weekday": vienna.weekday()}
        d.update(title_features(title, artist))
        tl = json.loads(tags or "[]")
        d.update({"tags_n": len(tl), "desc_len": len(desc or ""), "desc_hashtags": len(re.findall(r"#\w+", desc or "")),
                  "desc_link": int("beatstars" in (desc or "").lower() or "airbit" in (desc or "").lower()),
                  "dur_min": (dur or 0) / 60, "us_evening": int(vienna.hour >= 22 or vienna.hour <= 2)})
        for k in thumbs.FEATURES:
            if k != "hue":
                d["th_" + k] = (tf.get(vid) or {}).get(k)
        rows.append(d)
    c.close()
    rows.sort(key=lambda r: r["published"])
    return rows


def _ols(X, y, lam=0.0):
    Xb = np.column_stack([np.ones(len(X)), X])
    A = Xb.T @ Xb + lam * np.eye(Xb.shape[1])
    A[0, 0] -= lam
    return np.linalg.solve(A, Xb.T @ y)


def _pred(beta, X):
    return np.column_stack([np.ones(len(X)), X]) @ beta


def _auc(score, label):
    pos, neg = score[label == 1], score[label == 0]
    if not len(pos) or not len(neg):
        return None
    ranks = np.argsort(np.argsort(np.concatenate([pos, neg]))) + 1
    return float((ranks[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def _spearman(x, y):
    rx, ry = np.argsort(np.argsort(x)), np.argsort(np.argsort(y))
    return float(np.corrcoef(rx, ry)[0, 1]) if len(x) > 2 and rx.std() and ry.std() else 0.0


def run(rows=None, seed=7):
    rows = rows if rows is not None else dataset()
    n = len(rows)
    if n < 120:
        return {"ok": False, "message": f"Erst {n} brauchbare Videos – für einen ehrlichen Backtest mind. 120 sammeln "
                                        "(python tools/market.py collect, an mehreren Tagen)."}
    cut = int(n * 0.65)
    train, test = rows[:cut], rows[cut:]
    artists = sorted({r["artist"] for r in rows})

    def base_X(rs):
        return np.array([[r["log_subs"], r["log_age"]] + [int(r["artist"] == a) for a in artists[1:]] for r in rs], float)

    beta0 = _ols(base_X(train), np.array([r["log_views"] for r in train]), lam=1e-3)
    for r, p in zip(rows, _pred(beta0, base_X(rows))):
        r["perf"] = r["log_views"] - p
    thr = np.quantile([r["perf"] for r in train], 0.8)
    for r in rows:
        r["hit"] = int(r["perf"] >= thr)

    feats = [k for k in rows[0] if k.startswith(("t_", "th_", "tags_", "desc_", "dur_", "us_"))]
    feats = [k for k in feats if sum(r.get(k) is not None for r in rows) > 0.8 * n]
    bonf = 0.05 / max(1, len(feats))
    stable, report = [], []
    for k in feats:
        tr = [(r[k], r["perf"]) for r in train if r.get(k) is not None]
        te = [(r[k], r["perf"]) for r in test if r.get(k) is not None]
        if len(tr) < 30 or len(te) < 20 or len({x for x, _ in tr}) < 2:
            continue
        rho_tr, rho_te = _spearman(*map(np.array, zip(*tr))), _spearman(*map(np.array, zip(*te)))
        z = abs(rho_tr) * math.sqrt(len(tr) - 1)  # Näherung: Spearman ~ N(0, 1/(n-1))
        p_tr = math.erfc(z / math.sqrt(2))
        ok = p_tr < bonf and np.sign(rho_tr) == np.sign(rho_te) and abs(rho_te) >= 0.05
        hits = [r[k] for r in train if r["hit"] and r.get(k) is not None]
        rest = [r[k] for r in train if not r["hit"] and r.get(k) is not None]
        report.append({"feature": k, "rho_train": round(rho_tr, 3), "rho_test": round(rho_te, 3), "p_train": round(p_tr, 5),
                       "stable": bool(ok), "median_hits": round(float(np.median(hits)), 4) if hits else None,
                       "median_rest": round(float(np.median(rest)), 4) if rest else None})
        if ok:
            stable.append(k)
    report.sort(key=lambda x: -abs(x["rho_train"]))

    res = {"ok": True, "n": n, "n_train": len(train), "n_test": len(test), "train_until": train[-1]["published"],
           "features_tested": len(feats), "bonferroni_p": round(bonf, 5), "stable_features": stable, "features": report}
    if stable:
        def X(rs):
            return np.array([[r[k] if r.get(k) is not None else np.nan for k in stable] for r in rs], float)
        Xtr, Xte = X(train), X(test)
        mu, sd = np.nanmean(Xtr, 0), np.nanstd(Xtr, 0) + 1e-9
        Xtr, Xte = np.nan_to_num((Xtr - mu) / sd), np.nan_to_num((Xte - mu) / sd)
        beta = _ols(Xtr, np.array([r["perf"] for r in train]), lam=5.0)
        score = _pred(beta, Xte)
        lab = np.array([r["hit"] for r in test])
        auc = _auc(score, lab)
        rng = np.random.default_rng(seed)
        boots = []
        for _ in range(300):
            i = rng.integers(0, len(test), len(test))
            a = _auc(score[i], lab[i])
            if a is not None:
                boots.append(a)
        top = np.argsort(-score)[: max(1, len(test) // 5)]
        res.update({"test_auc": round(auc, 3) if auc else None, "auc_ci": [round(float(np.quantile(boots, 0.05)), 3), round(float(np.quantile(boots, 0.95)), 3)],
                    "base_hit_rate": round(float(lab.mean()), 3), "hit_rate_top20_pred": round(float(lab[top].mean()), 3),
                    "model": {"features": stable, "mean": mu.tolist(), "std": sd.tolist(), "beta": beta.tolist()}})
        res["usable"] = bool(res["auc_ci"][0] > 0.55)
    else:
        res.update({"test_auc": None, "usable": False})
    hits_all = [r for r in rows if r["hit"]]
    ranges = {}
    for k in thumbs.FEATURES:
        vals = [r.get("th_" + k) for r in hits_all if r.get("th_" + k) is not None]
        if len(vals) >= 15 and k not in ("hue",):
            ranges[k] = [round(float(np.quantile(vals, 0.25)), 4), round(float(np.quantile(vals, 0.75)), 4)]
    res["thumbnail_ranges"], res["thumbnail_ranges_n"] = ranges, len(hits_all)
    hours = {}
    for r in rows:
        hours.setdefault(r["hour"], []).append(r["perf"])
    res["hour_perf"] = {h: round(float(np.median(v)), 3) for h, v in sorted(hours.items()) if len(v) >= 10}
    return res


def summary_text(res):
    if not res.get("ok"):
        return res["message"]
    lines = [f"Backtest auf {res['n']} Videos (Training bis {res['train_until']}, Test = {res['n_test']} neuere Videos).",
             f"{len(res['stable_features'])} von {res['features_tested']} Merkmalen sind stabil (beide Zeiträume, Bonferroni)."]
    if res.get("test_auc") is not None:
        lines.append(f"Test-AUC {res['test_auc']} (90 %-KI {res['auc_ci'][0]}–{res['auc_ci'][1]}); Top-20 %-Vorhersage trifft "
                     f"{int(res['hit_rate_top20_pred'] * 100)} % Hits statt {int(res['base_hit_rate'] * 100)} % Zufall.")
        lines.append("=> brauchbar für Vorhersagen." if res["usable"] else "=> NOCH NICHT zuverlässig – mehr Daten sammeln, nicht danach entscheiden.")
    for f in [x for x in res["features"] if x["stable"]][:8]:
        lines.append(f"  ✓ {f['feature']}: {'mehr' if f['rho_train'] > 0 else 'weniger'} = besser (Hits Median {f['median_hits']} vs. Rest {f['median_rest']})")
    return "\n".join(lines)


def main():
    res = run()
    if res.get("ok"):
        rules = {k: res.get(k) for k in ("stable_features", "thumbnail_ranges", "thumbnail_ranges_n", "model", "usable", "test_auc", "auc_ci", "hour_perf")}
        rules["created"] = dt.date.today().isoformat()
        bf.write_json(bf.ROOT / "state" / "learned_rules.json", rules)
        store.save_output("backtest", f"Backtest {dt.date.today().isoformat()}", summary_text(res),
                          {k: v for k, v in res.items() if k != "model"})
    print(json.dumps(res, ensure_ascii=False, indent=1, default=str) if "--json" in sys.argv else summary_text(res))


if __name__ == "__main__":
    main()
