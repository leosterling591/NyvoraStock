"""Contrôle objectif du mixage : niveaux par scène, crêtes, saturation."""
import json
import sys
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent

for lang in sys.argv[1:] or ["fr", "en"]:
    with wave.open(str(ROOT / "public" / "audio" / f"mix-{lang}.wav"), "rb") as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float64).reshape(-1, 2) / 32768
    tl = json.loads((ROOT / "src" / "data" / f"timeline-{lang}.json").read_text(encoding="utf-8"))
    db = lambda v: 20 * np.log10(np.sqrt(np.mean(v ** 2)) + 1e-12)
    print(f"[{lang}] {len(x) / sr:.2f} s  RMS {db(x):.1f} dBFS  crête {20 * np.log10(np.abs(x).max()):.2f} dBFS  "
          f"> -1.1 dBFS : {np.mean(np.abs(x) > 10 ** (-1.1 / 20)) * 100:.3f} %")
    for s in tl["scenes"]:
        a = s["from"] / 30
        v0 = a + s["voice"]["from"] / 30
        v1 = v0 + s["voice"]["duration"] / 30
        seg = lambda t0, t1: x[int(t0 * sr):int(t1 * sr)]
        pre = seg(max(0, v0 - 0.45), v0 - 0.05)
        print(f"   {s['id']:<13} voix+musique {db(seg(v0, v1)):6.1f} dB | musique seule {db(pre):6.1f} dB")
