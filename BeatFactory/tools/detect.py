"""BPM + Tonart aus der Melodie erkennen (wenn sie nicht im Dateinamen stehen). Nur numpy/scipy, kein Internet.

  python tools/detect.py 00_inbox/meine_melodie.wav
Trap/Detroit wird oft halb/doppelt gezählt – darum wird das Tempo in den Bereich der passenden Lane gelegt.
"""
import sys

import numpy as np
from scipy.signal import resample_poly

import bf

SR = 22050
MAJOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MINOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def _mono(path):
    a = bf.load_audio(path).mean(axis=1)
    return resample_poly(a, SR, bf.SR).astype(np.float32)


def _stft(y, n_fft, hop):
    win = np.hanning(n_fft).astype(np.float32)
    frames = 1 + max(0, (len(y) - n_fft) // hop)
    idx = np.arange(n_fft)[None, :] + hop * np.arange(frames)[:, None]
    return np.abs(np.fft.rfft(y[idx] * win, axis=1)).T


def bpm(y):
    hop = 512
    mag = _stft(y, 2048, hop)
    flux = np.maximum(0, np.diff(np.log1p(100 * mag), axis=1)).sum(axis=0)
    env = np.maximum(flux - np.convolve(flux, np.ones(16) / 16, mode="same"), 0)
    env -= env.mean()
    ac = np.correlate(env, env, mode="full")[len(env) - 1:]
    ac /= ac[0] + 1e-9
    fps, x = SR / hop, np.arange(len(ac))
    bpms = np.arange(60.0, 200.0, 0.25)
    lags = fps * 60 / bpms
    at = lambda l: np.interp(l, x, ac, right=0.0)
    score = (at(lags) + 0.5 * at(2 * lags) + 0.25 * at(4 * lags)) * np.exp(-0.5 * (np.log2(bpms / 125) / 1.0) ** 2)
    return float(bpms[int(np.argmax(score))])


def key(y):
    mag = _stft(y, 8192, 2048)
    freqs = np.fft.rfftfreq(8192, 1 / SR)
    sel = (freqs > 55) & (freqs < 2000)
    pc = np.mod(np.round(69 + 12 * np.log2(freqs[sel] / 440.0)), 12).astype(int)
    chroma = np.zeros(12)
    np.add.at(chroma, pc, np.log1p(mag[sel] ** 2).mean(axis=1))
    c = (chroma - chroma.mean()) / (chroma.std() + 1e-9)
    best = max(((float(np.nan_to_num(np.corrcoef(c, (np.roll(p, t) - p.mean()) / p.std())[0, 1], nan=-1.0)), t, m)
                for t in range(12) for m, p in (("maj", MAJOR), ("min", MINOR))))
    conf = best[0] if np.isfinite(best[0]) else 0.0   # stilles Audio -> NaN -> unsicher
    return f"{NAMES[best[1]]}{best[2]}", round(conf, 2)


def fit_to_lane(b, cfg):
    """Rohes Tempo in den Bereich einer aktiven Lane legen (×2/÷2). Gibt (bpm, lane) zurück."""
    best = None
    for lane in cfg.get("active_genres") or list((cfg.get("genres") or {}).keys()):
        lo, hi = (cfg["genres"][lane].get("bpm") or [0, 999])
        for f in (1, 2, 0.5):
            v = b * f
            dist = 0 if lo <= v <= hi else min(abs(v - lo), abs(v - hi))
            if best is None or dist < best[0]:
                best = (dist, round(v), lane)
    return (best[1], best[2]) if best else (round(b), None)


def analyze(path):
    y = _mono(path)
    if len(y) < SR * 3:
        raise ValueError("Audio zu kurz für die Erkennung")
    k, conf = key(y)
    return {"bpm_raw": round(bpm(y), 1), "key": k, "key_confidence": conf}


if __name__ == "__main__":
    r = analyze(sys.argv[1])
    print(r, fit_to_lane(r["bpm_raw"], bf.load_config()))
