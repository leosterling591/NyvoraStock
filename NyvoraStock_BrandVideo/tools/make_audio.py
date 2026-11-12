"""Musique originale (synthèse), effets sonores et mixage final, par langue.

Usage : .venv\\Scripts\\python tools\\make_audio.py [fr] [en]
Lit src/data/timeline-<lang>.json et public/voice/<lang>/*.wav,
écrit public/audio/mix-<lang>.wav (stéréo 44,1 kHz).
"""
import json
import math
import sys
import wave
from pathlib import Path

import numpy as np
from scipy.signal import butter, fftconvolve, istft, sosfilt, stft

ROOT = Path(__file__).resolve().parent.parent
SR = 44100
BEAT = 0.5  # 120 BPM
BAR = 4 * BEAT
rng = np.random.default_rng(2026)

# I - V - vi - IV en do majeur : (nappe, basse, notes d'arpège)
PROG = [
    ([48, 55, 60, 64, 67], 36, [60, 64, 67, 72, 74]),
    ([43, 50, 59, 62, 67], 31, [59, 62, 67, 71, 74]),
    ([45, 52, 60, 64, 69], 33, [57, 60, 64, 69, 71]),
    ([41, 48, 57, 60, 65], 29, [57, 60, 65, 69, 72]),
]
ARP = [0, 2, 1, 3, 2, 4, 3, 1]


# ---------------------------------------------------------------- outils
def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def tt(n):
    return np.arange(n) / SR


def noise(n):
    return rng.standard_normal(n)


def filt(x, kind, f, order=2):
    return sosfilt(butter(order, f, kind, fs=SR, output="sos"), x, axis=-1)


def saw(freq, n, phase=0.0):
    dt = freq / SR
    ph = (phase + dt * np.arange(n)) % 1.0
    y = 2 * ph - 1
    m = ph < dt
    t = ph[m] / dt
    y[m] -= t + t - t * t - 1
    m = ph > 1 - dt
    t = (ph[m] - 1) / dt
    y[m] -= t * t + t + t + 1
    return y


def pan2(x, pan):
    th = (pan + 1) * math.pi / 4
    return np.vstack([x * math.cos(th), x * math.sin(th)]) * math.sqrt(2)


def place(buf, x, t0, gain=1.0, pan=0.0):
    if x.ndim == 1:
        x = pan2(x, pan)
    i0 = int(round(t0 * SR))
    a, b = max(0, i0), min(buf.shape[1], i0 + x.shape[1])
    if b > a:
        buf[:, a:b] += gain * x[:, a - i0:b - i0]


def fades(n, attack, release):
    e = np.ones(n)
    na, nr = min(n, int(attack * SR)), min(n, int(release * SR))
    if na:
        e[:na] = np.sin(np.linspace(0, math.pi / 2, na)) ** 2
    if nr:
        e[n - nr:] *= np.cos(np.linspace(0, math.pi / 2, nr)) ** 2
    return e


def sweep_noise(dur, f0, f1, width=0.55):
    n = int(dur * SR)
    f, frames, z = stft(noise(n + 2048), fs=SR, nperseg=1024)
    frac = np.clip(frames / dur, 0, 1)
    fc = f0 * (f1 / f0) ** frac
    lf = np.log2(np.maximum(f, 20))[:, None]
    mask = np.exp(-0.5 * ((lf - np.log2(fc)[None, :]) / width) ** 2)
    _, y = istft(z * mask, fs=SR, nperseg=1024)
    y = y[:n]
    return y / (np.max(np.abs(y)) + 1e-9)


def reverb_ir(rt=2.0):
    n = int(rt * SR)
    t = tt(n)
    dec = np.exp(-6.9 * t / rt)
    ir = np.vstack([noise(n) * dec, noise(n) * dec])
    ir = filt(ir, "lowpass", 5500)
    ir[:, : int(0.018 * SR)] = 0
    return ir / np.sqrt(np.sum(ir ** 2) / 2)


def reverb(x, ir, wet):
    return np.vstack([fftconvolve(x[c], ir[c])[: x.shape[1]] for c in range(2)]) * wet


def pingpong(x, delay=0.375, fb=0.38, taps=5):
    out = np.zeros((2, len(x)))
    d = int(delay * SR)
    for k in range(1, taps + 1):
        if k * d >= len(x):
            break
        out[k % 2, k * d:] += x[: len(x) - k * d] * fb ** k
    return out


# ---------------------------------------------------------------- instruments
def pad(notes, dur, cutoff=1700, attack=0.35, release=1.0, detune=9):
    n = int((dur + release) * SR)
    out = np.zeros((2, n))
    for m in notes:
        for cents, p in ((-detune, -0.7), (0, 0.0), (detune, 0.7)):
            out += pan2(saw(hz(m) * 2 ** (cents / 1200), n, rng.random()), p)
    out = filt(out, "lowpass", cutoff)
    env = np.ones(n)
    na = int(attack * SR)
    env[:na] = np.sin(np.linspace(0, math.pi / 2, na)) ** 2
    nd = int(dur * SR)
    env[nd:] = np.cos(np.linspace(0, math.pi / 2, n - nd)) ** 2
    return out * env / (len(notes) * 3)


def pluck(m, dur=0.5, bright=1.0):
    n = int(dur * SR)
    t = tt(n)
    f = hz(m)
    y = np.zeros(n)
    for k in range(1, 8):
        if k * f > 16000:
            break
        y += np.sin(2 * math.pi * k * f * t + rng.random()) * np.exp(-t * (5 + 4.0 * k / bright)) / k ** 1.3
    return y * fades(n, 0.003, 0.05) * 0.6


def bell(m, dur=1.6):
    n = int(dur * SR)
    t = tt(n)
    f = hz(m)
    y = np.zeros(n)
    for ratio, amp, tau in ((1, 1.0, 0.9), (2.76, 0.45, 0.35), (5.4, 0.25, 0.18), (8.93, 0.12, 0.09)):
        if ratio * f < 18000:
            y += amp * np.sin(2 * math.pi * ratio * f * t) * np.exp(-t / tau)
    return y * fades(n, 0.002, 0.1) * 0.5


def bass_note(m, dur):
    n = int(dur * SR)
    t = tt(n)
    f = hz(m)
    y = np.sin(2 * math.pi * f * t) + 0.35 * np.sin(4 * math.pi * f * t) + 0.12 * np.sin(6 * math.pi * f * t)
    env = fades(n, 0.004, 0.03) * (0.75 + 0.25 * np.exp(-t / 0.08))
    return np.tanh(1.6 * y * env) * 0.55


def kick():
    n = int(0.45 * SR)
    t = tt(n)
    f = 44 + 120 * np.exp(-t / 0.032)
    y = np.sin(2 * math.pi * np.cumsum(f) / SR) * np.exp(-t / 0.30)
    y += filt(noise(n) * np.exp(-t / 0.004), "highpass", 2500) * 0.25
    return np.tanh(1.8 * y) * 0.9


def clap():
    n = int(0.4 * SR)
    t = tt(n)
    e = np.zeros(n)
    for d in (0.0, 0.009, 0.018, 0.027):
        e += np.where(t >= d, np.exp(-np.maximum(t - d, 0) / 0.006), 0)
    e += np.where(t >= 0.027, 0.55 * np.exp(-np.maximum(t - 0.027, 0) / 0.1), 0)
    return filt(noise(n) * e, "bandpass", [900, 4200]) * 0.9


def hat(length=0.025):
    n = int((length * 6) * SR)
    return filt(noise(n) * np.exp(-tt(n) / length), "highpass", 7500, 4) * 0.5


def snare():
    n = int(0.25 * SR)
    t = tt(n)
    y = filt(noise(n) * np.exp(-t / 0.08), "bandpass", [1200, 7000]) * 0.8
    y += np.sin(2 * math.pi * 190 * t) * np.exp(-t / 0.04) * 0.5
    return y


def impact(big=1.0):
    n = int(3.0 * SR)
    t = tt(n)
    f = 30 + 55 * np.exp(-t / 0.12)
    boom = np.tanh(2.2 * np.sin(2 * math.pi * np.cumsum(f) / SR) * np.exp(-t / (0.9 * big)))
    crack = filt(noise(n) * np.exp(-t / 0.22), "lowpass", 3500) * 0.55
    air = filt(noise(n) * np.exp(-t / 0.9), "highpass", 6000) * 0.08
    return boom * 0.9 + crack + air


def whoosh(dur=0.9):
    y = sweep_noise(dur, 250, 4500, 0.5)
    n = len(y)
    x = np.linspace(0, 1, n)
    env = np.exp(-((x - 0.62) / 0.22) ** 2)
    y = y * env
    pan = np.linspace(-0.85, 0.85, n)
    th = (pan + 1) * math.pi / 4
    return np.vstack([y * np.cos(th), y * np.sin(th)]) * math.sqrt(2)


def riser(dur):
    y = sweep_noise(dur, 200, 9000, 0.6)
    n = len(y)
    x = np.linspace(0, 1, n)
    t = tt(n)
    tone = np.sin(2 * math.pi * np.cumsum(220 * 4 ** x) / SR) * 0.25
    return (y * 0.8 + tone) * x ** 2.2


def sfx(kind):
    if kind == "hit":
        n = int(0.6 * SR)
        t = tt(n)
        f = 40 + 90 * np.exp(-t / 0.04)
        y = np.tanh(2 * np.sin(2 * math.pi * np.cumsum(f) / SR) * np.exp(-t / 0.18))
        y += filt(noise(n) * np.exp(-t / 0.05), "highpass", 1200) * 0.5
        return y * 0.9, 0.0
    if kind == "pop":
        n = int(0.12 * SR)
        t = tt(n)
        f = 520 + 520 * (1 - np.exp(-t / 0.02))
        return np.sin(2 * math.pi * np.cumsum(f) / SR) * np.exp(-t / 0.03) * fades(n, 0.002, 0.02), 0.0
    if kind == "swish":
        y = sweep_noise(0.45, 600, 6000, 0.45)
        return y * np.sin(np.linspace(0, math.pi, len(y))) ** 2, 0.0
    if kind == "ding":
        y = bell(88, 1.4)
        y[int(0.09 * SR):] += bell(95, 1.4)[: len(y) - int(0.09 * SR)] * 0.8
        return y, 0.0
    if kind == "shimmer":
        n = int(1.4 * SR)
        y = np.zeros(n)
        for i, m in enumerate((84, 88, 91, 96, 93, 100, 98, 103)):
            b = bell(m, 0.8) * (0.9 - i * 0.07)
            i0 = int(i * 0.07 * SR)
            y[i0:i0 + len(b)] += b[: n - i0]
        return y * 0.6, 0.0
    if kind == "click":
        n = int(0.08 * SR)
        t = tt(n)
        y = filt(noise(n) * np.exp(-t / 0.0015), "highpass", 1500) * 1.2
        y += np.sin(2 * math.pi * 2100 * t) * np.exp(-t / 0.006) * 0.5
        return y, 0.0
    if kind == "down":
        n = int(0.4 * SR)
        t = tt(n)
        f = 760 * np.exp(-t / 0.18) + 180
        return np.sin(2 * math.pi * np.cumsum(f) / SR) * fades(n, 0.005, 0.15) * 0.7, 0.0
    if kind == "up":
        n = int(0.7 * SR)
        y = np.zeros(n)
        for i, m in enumerate((84, 88, 91, 96)):
            b = pluck(m, 0.4, 1.4)
            i0 = int(i * 0.06 * SR)
            y[i0:i0 + len(b)] += b[: n - i0]
        return y * 1.2, 0.0
    if kind == "lock":
        n = int(0.35 * SR)
        t = tt(n)
        y = filt(noise(n) * np.exp(-t / 0.003), "bandpass", [1500, 8000]) * 1.2
        i0 = int(0.07 * SR)
        y[i0:] += filt(noise(n - i0) * np.exp(-t[: n - i0] / 0.004), "bandpass", [1000, 6000]) * 1.4
        y += np.sin(2 * math.pi * 95 * t) * np.exp(-t / 0.07) * 0.6
        return y, 0.0
    return None, 0.0


SFX_GAIN = {"hit": 0.42, "pop": 0.16, "swish": 0.2, "ding": 0.22, "shimmer": 0.2,
            "click": 0.3, "down": 0.2, "up": 0.22, "lock": 0.32}


# ---------------------------------------------------------------- composition
def build_music(tl, total):
    n = int(total * SR)
    dry = np.zeros((2, n))      # nappes, basse (pompées par le kick)
    drums = np.zeros((2, n))
    send = np.zeros((2, n))     # vers la réverbération
    fps = tl["fps"]
    sc = {s["id"]: (s["from"] / fps, (s["from"] + s["duration"]) / fps) for s in tl["scenes"]}
    c_logo, groove, c_final = sc["logo"][0], sc["temps-reel"][0], sc["final"][0]
    ai0, ai1 = sc["assistant-ia"]

    # --- intro : bourdon en la mineur qui s'ouvre, pulsations, tic-tac
    intro = c_logo + 0.25
    dark = pad([45, 52, 57, 60, 64], intro, cutoff=380, attack=1.5, release=0.25)
    bright = pad([45, 52, 57, 60, 64], intro, cutoff=1500, attack=1.5, release=0.25)
    m = min(dark.shape[1], bright.shape[1])
    x = np.linspace(0, 1, m) ** 1.5
    drone = dark[:, :m] * (1 - x) + bright[:, :m] * x
    place(dry, drone, 0, 0.9)
    place(send, drone, 0, 0.35)
    t = 1.0
    while t < c_logo - 0.01:
        k = (t - 1.0) / max(c_logo - 1.0, 1)
        nn = int(0.3 * SR)
        pulse = np.sin(2 * math.pi * 52 * tt(nn)) * np.exp(-tt(nn) / 0.12)
        place(drums, pulse, t, 0.35 + 0.35 * k)
        tick = np.sin(2 * math.pi * 2800 * tt(int(0.03 * SR))) * np.exp(-tt(int(0.03 * SR)) / 0.006)
        place(drums, tick, t, 0.10 + 0.08 * k, pan=-0.3)
        place(drums, tick, t + BEAT / 2, 0.05 + 0.05 * k, pan=0.3)
        t += BEAT

    # --- grille d'accords à partir de la révélation du logo
    def chord_at(time):
        return PROG[int(math.floor((time - c_logo) / BAR + 1e-6)) % 4]

    bar_t = c_logo
    while bar_t < c_final - 1e-6:
        dur = min(BAR, c_final - bar_t)
        notes, root, _ = chord_at(bar_t)
        p = pad(notes, dur, cutoff=2200, attack=0.25 if bar_t > c_logo else 0.6, release=0.9)
        place(dry, p, bar_t, 0.85)
        place(send, p, bar_t, 0.4)
        if bar_t < groove - 1e-6:   # révélation : basse tenue
            place(dry, bass_note(root + 12, min(dur, groove - bar_t)), bar_t, 0.55)
        bar_t += BAR

    # arpèges en doubles croches
    plk = np.zeros(n)
    t, i = c_logo, 0
    while t < c_final - 1e-6:
        _, _, pool = chord_at(t)
        fade_in = min(1.0, (t - c_logo) / BAR)
        vel = (1.0 if i % 4 == 0 else 0.7) * (0.35 + 0.65 * fade_in)
        bright = 1.6 if ai0 <= t < ai1 else 1.0
        note = pluck(pool[ARP[i % 8]] + (12 if ai0 <= t < ai1 else 0), 0.45, bright)
        i0 = int(round(t * SR))
        seg = note[: max(0, n - i0)]
        plk[i0:i0 + len(seg)] += seg * vel
        t += BEAT / 4
        i += 1

    # --- groove
    kicks = []
    beat_t = groove
    while beat_t < c_final - BEAT + 1e-6:
        b = int(round((beat_t - c_logo) / BEAT))
        in_ai = ai0 <= beat_t < ai1
        last_bar = beat_t >= c_final - BAR
        if not in_ai and not (last_bar and beat_t >= c_final - BEAT):
            place(drums, kick(), beat_t, 0.8)
            kicks.append(beat_t)
            if b % 2 == 1:
                c = clap()
                place(drums, c, beat_t, 0.32)
                place(send, c, beat_t, 0.25)
        place(drums, hat(), beat_t + BEAT / 2, 0.22, pan=0.25)
        place(drums, hat(0.012), beat_t + BEAT / 4, 0.07, pan=-0.3)
        place(drums, hat(0.012), beat_t + 3 * BEAT / 4, 0.07, pan=-0.3)
        notes, root, _ = chord_at(beat_t)
        for k, off in enumerate((0, BEAT / 2)):
            m_ = root + (12 if k == 1 else 0) + 12
            place(dry, bass_note(m_, BEAT / 2 - 0.02), beat_t + off, 0.5 if not in_ai else 0.3)
        beat_t += BEAT

    # roulement de caisse claire avant le final
    t = c_final - 2 * BAR / 2
    while t < c_final - 1e-6:
        k = 1 - (c_final - t) / BAR
        step = BEAT / 4 if k < 0.5 else BEAT / 8
        s = snare()
        place(drums, s, t, 0.08 + 0.3 * k ** 2)
        place(send, s, t, 0.1 * k)
        t += step

    # --- final : accord tenu, arpège lent, cloche
    fin_dur = total - c_final
    p = pad([48, 55, 60, 62, 64, 67], fin_dur, cutoff=2400, attack=0.05, release=0.01)
    p *= fades(p.shape[1], 0.02, min(2.5, fin_dur * 0.5))
    place(dry, p, c_final, 0.9)
    place(send, p, c_final, 0.5)
    place(dry, bass_note(36, min(3.0, fin_dur)) * fades(int(min(3.0, fin_dur) * SR), 0.01, 1.5), c_final, 0.6)
    pool = [60, 64, 67, 72, 74, 76]
    for j in range(12):
        tj = c_final + j * BEAT / 2
        place(dry, pluck(pool[ARP[j % 8] % len(pool)] + 12, 0.6) * (1 - j / 14), tj, 0.5, pan=0.2 * (-1) ** j)
    for m_, dly in ((72, 0.0), (76, 0.04), (79, 0.08), (84, 0.12)):
        b = bell(m_, 3.0)
        place(dry, b, c_final + dly, 0.18)
        place(send, b, c_final + dly, 0.35)

    # pompage (sidechain) sur nappes/basse/arpèges pendant le groove
    duck = np.ones(n)
    for kt in kicks:
        i0 = int(kt * SR)
        seg = 1 - 0.45 * np.exp(-tt(int(0.4 * SR)) / 0.11)
        j = min(n, i0 + len(seg))
        duck[i0:j] = np.minimum(duck[i0:j], seg[: j - i0])
    plk_st = pan2(plk, 0) * 0.55 + pingpong(plk) * 0.5
    music = dry * duck + plk_st * duck + drums
    send += plk_st * 0.5
    return music, send


def build_fx(tl, total):
    n = int(total * SR)
    fx = np.zeros((2, n))
    send = np.zeros((2, n))
    fps = tl["fps"]
    scenes = tl["scenes"]
    for idx, s in enumerate(scenes):
        start = s["from"] / fps
        end = (s["from"] + s["duration"]) / fps
        if idx > 0:
            if s["id"] in ("logo", "final"):
                imp = impact(1.0 if s["id"] == "logo" else 0.8)
                place(fx, imp, start, 0.75)
                place(send, imp, start, 0.3)
            else:
                w = whoosh(0.9)
                place(fx, w, start - 0.9 * 0.62, 0.32)
                place(send, w, start - 0.9 * 0.62, 0.15)
        for cue in s["cues"].values():
            kind = cue["sfx"]
            at = start + cue["frame"] / fps
            if kind == "rise":
                r = riser(max(0.5, end - at))
                place(fx, r, at, 0.3)
                place(send, r, at, 0.2)
                continue
            y, _ = sfx(kind)
            if y is not None:
                place(fx, y, at, SFX_GAIN[kind], pan=float(rng.uniform(-0.25, 0.25)))
                place(send, y, at, SFX_GAIN[kind] * 0.4)
    return fx, send


def read_wav(path):
    with wave.open(str(path), "rb") as w:
        assert w.getframerate() == SR and w.getsampwidth() == 2
        data = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float64) / 32768
        return data.reshape(-1, w.getnchannels()).mean(axis=1)


def rms_db(x):
    return 10 * np.log10(np.mean(x ** 2) + 1e-12)


def mix(lang):
    tl = json.loads((ROOT / "src" / "data" / f"timeline-{lang}.json").read_text(encoding="utf-8"))
    fps = tl["fps"]
    total = tl["durationInFrames"] / fps
    n = int(total * SR)

    voice = np.zeros(n)
    for s in tl["scenes"]:
        v = read_wav(ROOT / "public" / s["voice"]["src"])
        i0 = int(round((s["from"] + s["voice"]["from"]) / fps * SR))
        j = min(n, i0 + len(v))
        voice[i0:j] += v[: j - i0]

    music, msend = build_music(tl, total)
    fx, fsend = build_fx(tl, total)
    ir = reverb_ir(2.2)
    music = music + reverb(msend, ir, 0.32)
    fx = fx + reverb(fsend, ir, 0.3)

    # musique calée à -22 dB RMS, puis atténuée sous la voix (ducking)
    music *= 10 ** ((-22 - rms_db(music)) / 20)
    env = np.sqrt(np.convolve(voice ** 2, np.ones(2205) / 2205, mode="same"))
    active = np.clip(env / 0.03, 0, 1)
    a_att, a_rel = math.exp(-1 / (0.03 * SR)), math.exp(-1 / (0.35 * SR))
    acc = 0.0
    # lissage attaque/relâchement (boucle sur une version sous-échantillonnée pour la vitesse)
    step = 64
    coarse = active[::step]
    out = np.empty(len(coarse))
    a_att_c, a_rel_c = a_att ** step, a_rel ** step
    for i, v in enumerate(coarse):
        a = a_att_c if v > acc else a_rel_c
        acc = a * acc + (1 - a) * v
        out[i] = acc
    sm = np.interp(np.arange(n), np.arange(len(coarse)) * step, out)
    music *= 1 - 0.58 * sm

    master = music + fx + np.vstack([voice, voice]) * 0.92
    master *= fades(n, 0.01, 1.2)
    master *= 10 ** ((-17 - rms_db(master)) / 20)
    # limiteur doux : seules les crêtes au-dessus de -3 dBFS sont arrondies
    thr, ceil = 10 ** (-3 / 20), 10 ** (-1 / 20)
    mag = np.abs(master)
    over = mag > thr
    master[over] = np.sign(master[over]) * (thr + (ceil - thr) * np.tanh((mag[over] - thr) / (ceil - thr)))
    out_path = ROOT / "public" / "audio" / f"mix-{lang}.wav"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    data = (np.clip(master.T, -1, 1) * 32767).astype("<i2")
    with wave.open(str(out_path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())
    print(f"[{lang}] {total:.2f} s, RMS {rms_db(master):.1f} dBFS -> {out_path.relative_to(ROOT)}")


if __name__ == "__main__":
    for lang in sys.argv[1:] or ["fr", "en"]:
        mix(lang)
