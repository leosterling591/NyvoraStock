"""Rend video.html image par image (Edge headless) et encode le MP4 1080p avec la bande-son.
Usage : python rendre_video.py          (depuis n'importe quel dossier)
Prerequis : pip install playwright numpy imageio-ffmpeg"""
import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg
from playwright.sync_api import sync_playwright

SRC = Path(__file__).resolve().parent
DOSSIER = SRC.parent
FPS = 30
DUREE = 40.0
ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
musique = SRC / "musique.wav"
muet = SRC / "video_muette.mp4"
sortie = DOSSIER / "NyvoraStock_video_marque_1080p.mp4"

subprocess.run([sys.executable, str(SRC / "musique.py"), str(musique)], check=True)

enc = subprocess.Popen([ffmpeg, "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-",
                        "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p", "-profile:v", "high",
                        "-movflags", "+faststart", str(muet)], stdin=subprocess.PIPE)
with sync_playwright() as p:
    nav = p.chromium.launch(channel="msedge", headless=True)
    page = nav.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)
    page.goto((SRC / "video.html").as_uri())
    page.wait_for_function("window.pret === true", timeout=60000)
    for t in (2, 6, 10, 15, 20, 24, 28.5, 32.5, 37):   # premier affichage de chaque scene : images decodees avant la capture
        page.evaluate("t => render(t)", t)
        page.wait_for_timeout(250)
    total = int(DUREE * FPS)
    for i in range(total):
        page.evaluate("t => render(t)", i / FPS)
        enc.stdin.write(page.screenshot(type="jpeg", quality=94))
        if i % 150 == 0:
            print(f"image {i}/{total}", flush=True)
    nav.close()
enc.stdin.close()
if enc.wait() != 0:
    sys.exit("echec encodage video")

subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", str(muet), "-i", str(musique), "-map", "0:v", "-map", "1:a",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(sortie)], check=True)
print("video ok", sortie, f"{sortie.stat().st_size / 1e6:.1f} Mo")
