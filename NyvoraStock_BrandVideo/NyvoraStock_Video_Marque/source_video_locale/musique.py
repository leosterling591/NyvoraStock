"""Bande-son originale (synthese numpy) calee sur les scenes de video.html. Usage : python musique.py sortie.wav"""
import sys
import wave

import numpy as np

SR = 44100
DUREE = 40.0
N = int(SR * DUREE)
BEAT = 0.6            # 100 BPM
MESURE = 4 * BEAT
COUPES = [4.2, 8.6, 13.55, 18.1, 22.5, 26.7, 30.7]   # transitions visuelles
rng = np.random.default_rng(7)


def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def ajouter(buf, debut_s, sig, gain=1.0):
    a = int(debut_s * SR)
    b = min(N, a + len(sig))
    if b > a >= 0:
        buf[a:b] += sig[:b - a] * gain


def decaler(x, secondes):
    k = int(secondes * SR)
    y = np.zeros_like(x)
    y[k:] = x[:len(x) - k]
    return y


def moyenne(x, w):
    return np.convolve(x, np.ones(w) / w, mode="same")


def nappe(notes, duree, attaque, liberation):
    t = np.arange(int(duree * SR)) / SR
    s = np.zeros_like(t)
    for m in notes:
        f = mtof(m)
        for detune in (-0.0025, 0.0025):
            for k in range(1, 6):
                s += np.sin(2 * np.pi * f * (1 + detune) * k * t + rng.uniform(0, 6.28)) / k ** 1.5
    fin = duree - liberation
    env = np.minimum(1, t / attaque) * np.where(t < fin, 1.0, np.clip(1 - (t - fin) / liberation, 0, 1))
    return s * env


ACCORDS = [[57, 60, 64, 67, 71], [53, 57, 60, 64, 69], [55, 60, 64, 67, 72], [55, 59, 62, 67, 71]]  # Am9 Fmaj9 C G
BASSES = [45, 41, 48, 43]

pad = np.zeros(N)
for i in range(int(np.ceil(34.6 / MESURE))):
    ajouter(pad, i * MESURE, nappe(ACCORDS[i % 4], MESURE + 1.2, 1.6 if i == 0 else .5, 1.2))
ajouter(pad, 34.6, nappe([48, 55, 60, 64, 67, 74], 5.4, .08, 5.0), 1.15)   # accord final Cadd9

arp = np.zeros(N)
motif = [0, 2, 4, 1, 3, 2, 4, 3]
for k in range(int(np.ceil(4.2 / .3)), int(34.4 / .3)):
    ts = k * .3
    m = ACCORDS[int(ts // MESURE) % 4][motif[k % 8]] + 12
    t = np.arange(int(.9 * SR)) / SR
    f = mtof(m)
    sig = (np.sin(2 * np.pi * f * t) + .3 * np.sin(4 * np.pi * f * t) + .08 * np.sin(6 * np.pi * f * t))
    ajouter(arp, ts, sig * np.minimum(1, t / .004) * np.exp(-t / .22), .5 if ts < 8.6 else .8)

basse = np.zeros(N)
grosse = np.zeros(N)
charley = np.zeros(N)
claque = np.zeros(N)
t_k = np.arange(int(.4 * SR)) / SR
kick = np.sin(2 * np.pi * (46 * t_k + 110 * .035 * (1 - np.exp(-t_k / .035)))) * np.exp(-t_k / .17) * np.minimum(1, t_k / .002)
for k in range(int(np.ceil(8.4 / BEAT)), int(34.2 / BEAT) + 1):
    ts = k * BEAT
    ajouter(grosse, ts, kick)
    f = mtof(BASSES[int(ts // MESURE) % 4])
    t = np.arange(int(BEAT * SR)) / SR
    ajouter(basse, ts, (np.sin(2 * np.pi * f * t) + .25 * np.sin(4 * np.pi * f * t)) * np.minimum(1, t / .012) * np.exp(-t / .35))
    if ts >= 13.2 and ts < 34.2:
        h = rng.standard_normal(int(.06 * SR))
        h = np.diff(np.diff(h, prepend=0), prepend=0)
        ajouter(charley, ts + .3, h * np.exp(-np.arange(len(h)) / SR / .012) * .5)
    if ts >= 18.0 and k % 4 in (1, 3):
        c = rng.standard_normal(int(.25 * SR))
        tc = np.arange(len(c)) / SR
        c = (moyenne(c, 3) - moyenne(c, 30)) * np.exp(-tc / .09) + .3 * np.sin(2 * np.pi * 190 * tc) * np.exp(-tc / .04)
        ajouter(claque, ts, c)

fx = np.zeros(N)
for tc in COUPES:
    m = int(.9 * SR)
    x = rng.standard_normal(m)
    t = np.arange(m) / SR
    env = np.where(t < .55, (t / .55) ** 2, np.exp(-(t - .55) / .12))
    melange = np.clip(t / .55, 0, 1)
    ajouter(fx, tc - .55, (moyenne(x, 40) * (1 - melange) + moyenne(x, 6) * melange) * env, .9)
m = int(2.0 * SR)                      # montee avant la carte de fin
t = np.arange(m) / SR
balayage = np.sin(2 * np.pi * np.cumsum(200 * np.exp(np.log(6) * t / 2.0)) / SR)
ajouter(fx, 32.6, (.6 * moyenne(rng.standard_normal(m), 5) + .25 * balayage) * (t / 2.0) ** 2.2)
for ti, g in ((0.95, .75), (34.95, 1.0)):   # impacts sur l'apparition du logo
    m = int(2.2 * SR)
    t = np.arange(m) / SR
    x = rng.standard_normal(m)
    boom = np.sin(2 * np.pi * (52 * t - 8 * t * t)) * np.exp(-t / .7) * np.minimum(1, t / .003)
    ajouter(fx, ti, boom + (x - moyenne(x, 8)) * np.exp(-t / .9) * .25, g)

# pompage des nappes sur la grosse caisse (8.4 s -> 34.2 s)
tt = np.arange(N) / SR
pompe = np.where((tt >= 8.4) & (tt < 34.2), 1 - .35 * np.exp(-((tt - 8.4) % BEAT) / .12), 1.0)
musique = (pad * .055 + arp * .05) * pompe
taps_g = [23, 41, 67, 97, 131, 173, 229, 293, 367, 449]
taps_d = [29, 47, 71, 103, 139, 181, 241, 307, 379, 461]
rev_g = sum(decaler(musique, d / 1000) * .55 * .78 ** i for i, d in enumerate(taps_g))
rev_d = sum(decaler(musique, d / 1000) * .55 * .78 ** i for i, d in enumerate(taps_d))
echo = decaler(arp * .05, .45) * .35 + decaler(arp * .05, .9) * .15
batterie = grosse * .55 + basse * .16 + charley * .05 + claque * .08
G = musique + .35 * rev_g + echo * .9 + batterie + fx * .12
D = musique + .35 * rev_d + decaler(echo, .02) + batterie + fx * .12

st = np.stack([G, D], axis=1)
st /= np.max(np.abs(st)) / .92
st = np.tanh(1.4 * st) / np.tanh(1.4)
fondu = np.ones(N)
fondu[:int(.02 * SR)] = np.linspace(0, 1, int(.02 * SR))
a = int(38.4 * SR)
fondu[a:] = np.cos(np.linspace(0, np.pi / 2, N - a)) ** 2
st *= fondu[:, None]
with wave.open(sys.argv[1], "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((np.clip(st, -1, 1) * 32767).astype("<i2").tobytes())
print("musique ok", sys.argv[1])
