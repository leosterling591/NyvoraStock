"""Video de marque v2 : rendu image par image (Edge headless) + mixage voix / musique / bruitages.
Usage : python rendre_v2.py qa [en|fr]      -> planches de controle (9:16 et 16:9)
        python rendre_v2.py video [en|fr]   -> videos 9:16 et 16:9 de la langue choisie"""
import io
import subprocess
import sys
import wave
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from playwright.sync_api import sync_playwright

SRC = Path(__file__).resolve().parent
D = SRC.parent
A = D / "assets_ia"
FPS, DUREE, SR, V0 = 30, 40.0, 44100, 2.0
ff = imageio_ffmpeg.get_ffmpeg_exe()
TAILLES = {"v": (1080, 1920), "h": (1920, 1080)}
LANGUE = sys.argv[2] if len(sys.argv) > 2 else "en"
CONFIG = {
    "en": {"html": "video.html", "voix": "voix_off.wav", "timeline": None,
           "sorties": ("NyvoraStock_brand_video_9x16.mp4", "NyvoraStock_brand_video_16x9.mp4")},
    "fr": {"html": "video_fr.html", "voix": "voix_off_fr.wav", "timeline": "timeline_voix_fr.json",
           "sorties": ("NyvoraStock_video_marque_FR_9x16.mp4", "NyvoraStock_video_marque_FR_16x9.mp4")},
}[LANGUE]


def ouvrir(p, mode):
    global DUREE
    nav = p.chromium.launch(channel="msedge", headless=True)
    w, h = TAILLES[mode]
    page = nav.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
    if CONFIG["timeline"]:   # la page FR construit toute sa chronologie depuis l'analyse de la voix
        page.add_init_script("window.VOIX = " + (SRC / CONFIG["timeline"]).read_text(encoding="utf-8") + ";")
    page.goto((SRC / CONFIG["html"]).as_uri() + f"?mode={mode}")
    page.wait_for_function("window.pret === true", timeout=90000)
    DUREE = float(page.evaluate("window.DUREE_FILM || 40"))
    for t in [DUREE * k / 12 for k in range(1, 12)]:   # premier affichage de chaque scene avant capture
        page.evaluate("t => render(t)", t)
        page.wait_for_timeout(150)
    return nav, page


def qa():
    from PIL import Image, ImageDraw
    with sync_playwright() as p:
        for mode in ("h", "v"):
            nav, page = ouvrir(p, mode)
            instants = [.9, 2.25, 3.6, 5.9, 8.4, 12.3, 15.6, 17.75, 20.3, 23.7, 25.6, 28.2, 29.5, 31.6, 33.7, 37.2] if LANGUE == "en" \
                else [round(DUREE * (i + .5) / 16, 2) for i in range(16)]
            w, h = TAILLES[mode]
            cell = (480, 270) if mode == "h" else (270, 480)
            cols = 4 if mode == "h" else 8
            planche = Image.new("RGB", (cell[0] * cols, cell[1] * ((len(instants) + cols - 1) // cols)), "black")
            for i, t in enumerate(instants):
                page.evaluate("t => render(t)", t)
                page.wait_for_timeout(40)
                im = Image.open(io.BytesIO(page.screenshot(type="png"))).convert("RGB").resize(cell, Image.LANCZOS)
                ImageDraw.Draw(im).text((6, 4), f"{t:.2f}s", fill=(255, 40, 40))
                planche.paste(im, ((i % cols) * cell[0], (i // cols) * cell[1]))
            planche.save(SRC / f"qa_{mode}_{LANGUE}.png")
            nav.close()
    print("qa ok")


def rendu(mode):
    sortie = SRC / f"_muet_{mode}.mp4"
    enc = subprocess.Popen([ff, "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-",
                            "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p", "-profile:v", "high",
                            "-movflags", "+faststart", str(sortie)], stdin=subprocess.PIPE)
    with sync_playwright() as p:
        nav, page = ouvrir(p, mode)
        ev = page.evaluate("sfx()")
        for i in range(int(DUREE * FPS)):
            page.evaluate("t => render(t)", i / FPS)
            enc.stdin.write(page.screenshot(type="jpeg", quality=94))
            if i % 300 == 0:
                print(mode, "image", i, flush=True)
        nav.close()
    enc.stdin.close()
    if enc.wait() != 0:
        sys.exit("echec encodage " + mode)
    return sortie, ev


def lire(chemin):
    tmp = SRC / "_tmp.wav"
    subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(chemin), "-ac", "2", "-ar", str(SR), "-sample_fmt", "s16", str(tmp)], check=True)
    with wave.open(str(tmp)) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32).reshape(-1, 2) / 32768
    tmp.unlink()
    return x


def bruitages(ev, n):
    rng = np.random.default_rng(5)
    out = np.zeros(n, np.float32)

    def ajouter(ts, sig, db):
        sig = sig / (np.abs(sig).max() + 1e-9) * 10 ** (db / 20)
        a = int(ts * SR)
        b = min(n, a + len(sig))
        if 0 <= a < n:
            out[a:b] += sig[:b - a]

    for ts in ev["clics"]:
        m = int(.018 * SR)
        tt = np.arange(m) / SR
        x = np.diff(rng.standard_normal(m), prepend=0) * np.exp(-tt / .0035) + .6 * np.sin(2 * np.pi * rng.uniform(1800, 2600) * tt) * np.exp(-tt / .004)
        ajouter(ts, x, -37 + rng.uniform(-3, 0))
    for ts in ev["whoosh"]:
        m = int(.8 * SR)
        tt = np.arange(m) / SR
        x = rng.standard_normal(m)
        env = np.where(tt < .45, (tt / .45) ** 2, np.exp(-(tt - .45) / .1))
        mel = np.clip(tt / .45, 0, 1)
        lo = np.convolve(x, np.ones(40) / 40, mode="same")
        hi = np.convolve(x, np.ones(7) / 7, mode="same")
        ajouter(ts - .4, (lo * (1 - mel) + hi * mel) * env, -27)
    for ts in ev["pops"]:
        m = int(.09 * SR)
        tt = np.arange(m) / SR
        f = 520 + 900 * tt / .09
        ajouter(ts, np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / .025) * np.minimum(1, tt / .002), -31)
    for ts in ev["cloche"]:
        m = int(1.8 * SR)
        tt = np.arange(m) / SR
        x = sum(a * np.sin(2 * np.pi * f * tt) * np.exp(-tt / d) for f, a, d in ((1318.5, 1, .9), (2637, .5, .5), (3951, .25, .3), (5274, .12, .2)))
        ajouter(ts, x, -22)
        ajouter(ts + .19, x, -25)
    for ts in ev["impact"]:
        m = int(1.6 * SR)
        tt = np.arange(m) / SR
        x = np.sin(2 * np.pi * (58 * tt - 9 * tt * tt)) * np.exp(-tt / .45) * np.minimum(1, tt / .003)
        bruit = rng.standard_normal(m)
        x += (bruit - np.convolve(bruit, np.ones(8) / 8, mode="same")) * np.exp(-tt / .5) * .2
        ajouter(ts, x, -21)
    return out


def rms_db(x):
    return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)


def mixage(ev):
    n = int(DUREE * SR)
    voix, mus = lire(A / CONFIG["voix"]), lire(next(A.glob("musique.*")))
    V = np.zeros((n, 2), np.float32)
    a = int(V0 * SR)
    k = min(len(voix), n - a)
    V[a:a + k] = voix[:k]
    V *= 10 ** ((-17 - rms_db(V[np.abs(V).max(1) > 2e-3])) / 20)

    # la fin naturelle de la musique tombe sur la fin de la video
    env_m = 20 * np.log10(np.sqrt(np.convolve(mus.mean(1) ** 2, np.ones(SR // 10) / (SR // 10), mode="same")) + 1e-9)
    fin_musique = np.flatnonzero(env_m > env_m.max() - 32)[-1] / SR
    decalage = min(max(0.0, fin_musique - (DUREE - .4)), max(0.0, len(mus) / SR - DUREE))
    M = np.zeros((n, 2), np.float32)
    s = int(decalage * SR)
    k = min(len(mus) - s, n)
    M[:k] = mus[s:s + k]
    if decalage > 0:
        M[:int(.6 * SR)] *= np.linspace(0, 1, int(.6 * SR))[:, None] ** 2
    M *= 10 ** ((-21 - rms_db(M[np.abs(M).max(1) > 1e-4])) / 20)

    # musique abaissee sous la voix (attaque rapide, relachement doux)
    hop = SR // 100
    env = np.sqrt(np.convolve(V.mean(1) ** 2, np.ones(hop * 3) / (hop * 3), mode="same"))[::hop]
    lisse, cur = np.zeros_like(env), 0.0
    for i, v in enumerate(env):
        cur += (v - cur) * (.45 if v > cur else .035)
        lisse[i] = cur
    niveau = np.clip(lisse / (np.percentile(lisse[lisse > 1e-4], 85) + 1e-9), 0, 1)
    M *= np.interp(np.arange(n) / hop, np.arange(len(niveau)), 1 - .6 * niveau)[:, None]

    mix = V + M + bruitages(ev, n)[:, None]
    fin = int((DUREE - 1.2) * SR)
    mix[fin:] *= np.cos(np.linspace(0, np.pi / 2, n - fin))[:, None] ** 2
    mix *= .9 / max(.9, np.abs(mix).max())
    mix = np.tanh(mix * 1.15) / np.tanh(1.15)
    chemin = SRC / "_mix.wav"
    with wave.open(str(chemin), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(mix, -1, 1) * 32767).astype("<i2").tobytes())
    print(f"mix : musique decalee de {decalage:.1f} s (fin naturelle a {fin_musique:.1f} s) | voix {rms_db(V):.1f} dB | "
          f"musique {rms_db(M):.1f} dB | crete {20 * np.log10(np.abs(mix).max()):.1f} dBFS")
    return chemin


if __name__ == "__main__":
    if sys.argv[1] == "qa":
        qa()
    else:
        muet_h, ev = rendu("h")
        muet_v, _ = rendu("v")
        audio = mixage(ev)
        for muet, nom in ((muet_v, CONFIG["sorties"][0]), (muet_h, CONFIG["sorties"][1])):
            subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(muet), "-i", str(audio), "-map", "0:v", "-map", "1:a",
                            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(D / nom)], check=True)
            muet.unlink()
            print("ok", D / nom, f"{(D / nom).stat().st_size / 1e6:.1f} Mo")
        audio.unlink()
