"""Decoupe la voix off en phrases puis en propositions (pauses) -> timeline JSON pour synchroniser le texte anime.
Usage : python analyser_voix.py [en|fr]"""
import json
import re
import subprocess
import sys
import wave
from pathlib import Path

import imageio_ffmpeg
import numpy as np

A = Path(r"C:\Users\LENOVO\Downloads\NyvoraStock Files\NyvoraStock_Video_Marque\assets_ia")
SRC = Path(__file__).resolve().parent
LANGUES = {
    "en": ("voix_off.wav", "timeline_voix.json", [
        "Every day, your business moves.", "Products come in, products go out.",
        "But one stockout, one endless inventory, numbers scattered across notebooks... and your whole business slows down.",
        "You just want a simple solution.", "Meet Nyvora Stock.",
        "Your stock, your sales, your clients and your alerts, together in one live dashboard.",
        "Record an entry or a sale, and every screen updates instantly, even offline.",
        "And before you run out, Nyvora Stock warns you.", "Nyvora Stock.", "Your stock, under control."]),
    "fr": ("voix_off_fr.wav", "timeline_voix_fr.json", [
        "Chaque jour, votre commerce bouge.", "Des produits entrent, d'autres sortent.",
        "Mais une rupture de stock, un inventaire interminable, des chiffres éparpillés dans des cahiers... et c'est tout votre commerce qui ralentit.",
        "Vous voulez juste une solution simple.", "Découvrez Nyvora Stock.",
        "Votre stock, vos ventes, vos clients et vos alertes, réunis dans un seul tableau de bord, en temps réel.",
        "Enregistrez une entrée ou une vente, et tous vos écrans se mettent à jour instantanément, même hors ligne.",
        "Et avant la rupture, vous êtes alerté.", "Nyvora Stock.", "Votre stock, sous contrôle."]),
}
FICHIER_VOIX, FICHIER_SORTIE, PHRASES = LANGUES[sys.argv[1] if len(sys.argv) > 1 else "en"]

ff = imageio_ffmpeg.get_ffmpeg_exe()
tmp = SRC / "voix_44k.wav"
subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(A / FICHIER_VOIX), "-ac", "1", "-ar", "44100", str(tmp)], check=True)
with wave.open(str(tmp)) as w:
    sr = w.getframerate()
    x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(float) / 32768
duree = len(x) / sr
hop = int(.01 * sr)
env = np.sqrt(np.convolve(x ** 2, np.ones(hop * 2) / (hop * 2), mode="same")[::hop])
db = 20 * np.log10(env + 1e-9)
seuil = np.percentile(db[db > -80], 95) - 30
actif = db > seuil


def pauses(min_s=.12):
    res, debut = [], None
    for i, a in enumerate(actif):
        if not a and debut is None:
            debut = i
        elif a and debut is not None:
            if (i - debut) * .01 >= min_s:
                res.append((debut * .01, i * .01))
            debut = None
    return res


gaps = [g for g in pauses() if g[0] > .05]
parle = np.flatnonzero(actif)
t0, t1 = parle[0] * .01, (parle[-1] + 1) * .01
poids = np.array([len(p) for p in PHRASES], float)
attendus = t0 + np.cumsum(poids)[:-1] / poids.sum() * (t1 - t0)
print(f"duree voix {duree:.2f} s | parole {t0:.2f}-{t1:.2f} s | {len(gaps)} pauses >= 0.12 s")
print("pauses :", ", ".join(f"{a:.2f}({b - a:.2f})" for a, b in gaps))

# chaque frontiere de phrase = pause la plus probable (proche de la position attendue, longue), dans l'ordre
choix, dernier = [], -1
for k, e in enumerate(attendus):
    restants = len(attendus) - k - 1
    candidats = [(i, g) for i, g in enumerate(gaps) if i > dernier and i < len(gaps) - restants]
    i, g = min(candidats, key=lambda c: abs((c[1][0] + c[1][1]) / 2 - e) - 2.5 * (c[1][1] - c[1][0]))
    choix.append(g)
    dernier = i
bornes = [t0] + [x for g in choix for x in g] + [t1]
segs = [(bornes[2 * i], bornes[2 * i + 1]) for i in range(len(PHRASES))]


def decouper(a, b, morceaux):
    """Meme principe a l'interieur d'une phrase : chaque virgule / points de suspension = pause la plus probable."""
    if len(morceaux) == 1:
        return [(a, b)]
    internes = [g for g in gaps if g[0] > a + .05 and g[1] < b - .05]
    poids_m = np.array([len(m) for m in morceaux], float)
    prevus = a + np.cumsum(poids_m)[:-1] / poids_m.sum() * (b - a)
    retenus, precedent = [], -1
    for k, e in enumerate(prevus):
        reste = len(prevus) - k - 1
        cands = [(i, g) for i, g in enumerate(internes) if i > precedent and i < len(internes) - reste]
        if cands:
            i, g = min(cands, key=lambda c: abs((c[1][0] + c[1][1]) / 2 - e) - 2.5 * (c[1][1] - c[1][0]))
            if abs((g[0] + g[1]) / 2 - e) < .35 * (b - a):
                retenus.append(g)
                precedent = i
                continue
        retenus.append((e, e))
    bb = [a] + [x for g in retenus for x in g] + [b]
    return [(bb[2 * i], bb[2 * i + 1]) for i in range(len(morceaux))]


sortie = []
for (a, b), p in zip(segs, PHRASES):
    morceaux = [m for m in re.split(r"(?<=[,…])\s+|(?<=\.\.\.)\s+", p) if m]
    props = decouper(a, b, morceaux)
    print(f"  {a:6.2f} -> {b:6.2f}  ({b - a:4.2f} s)  {p}")
    if len(props) > 1:
        for (pa, pb), m in zip(props, morceaux):
            print(f"        {pa:6.2f} -> {pb:6.2f}  {m}")
    sortie.append({"debut": round(a, 3), "fin": round(b, 3), "texte": p,
                   "propositions": [{"debut": round(pa, 3), "fin": round(pb, 3), "texte": m} for (pa, pb), m in zip(props, morceaux)]})
json.dump({"duree_voix": duree, "phrases": sortie}, open(SRC / FICHIER_SORTIE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
tmp.unlink()
