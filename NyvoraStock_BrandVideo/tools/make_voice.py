"""Voix off (edge-tts, voix neuronale féminine) + timeline calée sur le tempo.

Usage : .venv\\Scripts\\python tools\\make_voice.py [fr] [en]
Produit public/voice/<lang>/<scene>.wav et src/data/timeline-<lang>.json.
"""
import asyncio
import json
import math
import subprocess
import sys
import unicodedata
import wave
from pathlib import Path

import edge_tts
import imageio_ffmpeg
import numpy as np
from scipy.signal import butter, lfilter, sosfilt

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = json.loads((ROOT / "tools" / "script.json").read_text(encoding="utf-8"))
SR = 44100
CACHE = ROOT / "tools" / "build"


def norm(word):
    word = unicodedata.normalize("NFD", word.lower())
    return "".join(c for c in word if unicodedata.category(c) != "Mn" and c.isalnum())


def parts(word):
    return [norm(p) for p in word.replace("’", "'").split("'") if norm(p)]


async def synthesize(text, voice, mp3_path):
    com = edge_tts.Communicate(text, voice["name"], rate=voice["rate"], pitch=voice["pitch"],
                               boundary="WordBoundary")
    words = []
    with open(mp3_path, "wb") as f:
        async for chunk in com.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                words.append({"w": chunk["text"], "t": chunk["offset"] / 1e7, "d": chunk["duration"] / 1e7})
    return words


def decode(path):
    out = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-i", str(path),
                          "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(out, dtype=np.float32).astype(np.float64)


def envelope(x, win):
    return np.sqrt(np.convolve(x * x, np.ones(win) / win, mode="same") + 1e-12)


def polish(x):
    """Coupe les silences, filtre les graves, compresse doucement, normalise."""
    env = envelope(x, int(0.01 * SR))
    loud = np.where(env > 10 ** (-48 / 20))[0]
    start = max(0, loud[0] - int(0.03 * SR))
    end = min(len(x), loud[-1] + int(0.12 * SR))
    x = x[start:end]
    x = sosfilt(butter(2, 75, "highpass", fs=SR, output="sos"), x)
    # légère présence
    x = x + 0.25 * sosfilt(butter(2, [2500, 6000], "bandpass", fs=SR, output="sos"), x)
    env_db = 20 * np.log10(envelope(x, int(0.015 * SR)))
    thr, ratio = -24.0, 2.6
    gain_db = np.where(env_db > thr, (thr + (env_db - thr) / ratio) - env_db, 0.0)
    a = math.exp(-1 / (0.05 * SR))
    gain_db = lfilter([1 - a], [1, -a], gain_db)
    x = x * 10 ** (gain_db / 20)
    x = x / np.max(np.abs(x)) * 10 ** (-1.5 / 20)
    return x, start / SR


def write_wav(path, x):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())


def find_cue(words, cue_word, from_index):
    target = norm(cue_word)
    for i in range(from_index, len(words)):
        if target in parts(words[i]["w"]):
            return i
    raise SystemExit(f"Mot repère introuvable : {cue_word!r} dans {[w['w'] for w in words]}")


def build(lang):
    fps, bpm = SCRIPT["fps"], SCRIPT["bpm"]
    beat = round(fps * 60 / bpm)
    quantum = beat * SCRIPT.get("quantizeBeats", 1)
    voice = SCRIPT["voices"][lang]
    CACHE.mkdir(parents=True, exist_ok=True)
    scenes, cut = [], 0
    for idx, sc in enumerate(SCRIPT["scenes"], start=1):
        text = sc[lang]["text"]
        mp3 = CACHE / f"{lang}-{sc['id']}.mp3"
        meta = CACHE / f"{lang}-{sc['id']}.json"
        cached = json.loads(meta.read_text(encoding="utf-8")) if meta.exists() else None
        if cached and cached["text"] == text and cached["voice"] == voice and mp3.exists():
            words = cached["words"]
        else:
            words = asyncio.run(synthesize(text, voice, mp3))
            meta.write_text(json.dumps({"text": text, "voice": voice, "words": words}, ensure_ascii=False),
                            encoding="utf-8")
        audio, trimmed = polish(decode(mp3))
        rel = f"voice/{lang}/{idx:02d}-{sc['id']}.wav"
        write_wav(ROOT / "public" / rel, audio)
        vdur = len(audio) / SR
        need = max(sc["min"], sc["lead"] + vdur + sc["tail"])
        length = math.ceil(need * fps / quantum) * quantum
        lead_f = round(sc["lead"] * fps)
        cues, pos = {}, 0
        for cue in sc[lang]["cues"]:
            i = find_cue(words, cue["word"], pos)
            pos = i + 1
            cues[cue["id"]] = {"frame": lead_f + round((words[i]["t"] - trimmed) * fps), "sfx": cue["sfx"]}
        scenes.append({
            "id": sc["id"], "from": cut, "duration": length,
            "voice": {"src": rel, "from": lead_f, "duration": round(vdur * fps)},
            "cues": cues,
            "words": [{"w": w["w"], "f": lead_f + round((w["t"] - trimmed) * fps)} for w in words],
        })
        print(f"[{lang}] {sc['id']:<13} voix {vdur:5.2f} s -> scène {length / fps:5.2f} s")
        cut += length
    timeline = {"lang": lang, "fps": fps, "bpm": bpm, "beatFrames": beat,
                "transitionFrames": SCRIPT["transitionFrames"], "durationInFrames": cut, "scenes": scenes}
    out = ROOT / "src" / "data" / f"timeline-{lang}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(timeline, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[{lang}] total {cut / fps:.2f} s -> {out.relative_to(ROOT)}")


if __name__ == "__main__":
    for lang in sys.argv[1:] or ["fr", "en"]:
        build(lang)
