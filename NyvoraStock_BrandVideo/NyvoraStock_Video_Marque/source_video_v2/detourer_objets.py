"""Detoure les objets 3D (fond rose -> transparent) et genere le ciel de la carte de fin."""
import os
import re
import subprocess
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

A = Path(r"C:\Users\LENOVO\Downloads\NyvoraStock Files\NyvoraStock_Video_Marque\assets_ia")

for f in sorted(A.glob("obj_*_brut.webp")):
    im = Image.open(f).convert("RGB").resize((1024, 1024), Image.LANCZOS)
    rgb = np.asarray(im).astype(np.int16)
    hsv = np.asarray(im.convert("HSV")).astype(np.int16)
    rose = ((hsv[..., 0] >= 200) | (hsv[..., 0] <= 6)) & (hsv[..., 1] >= 35)
    masque = Image.fromarray((rose * 255).astype(np.uint8)).copy()   # copie : floodfill est sans effet sur un tampon numpy
    for k in range(0, 1024, 16):   # remplissage depuis les bords : seul le fond relie au bord devient transparent
        for xy in ((k, 0), (k, 1023), (0, k), (1023, k)):
            if masque.getpixel(xy) == 255:
                ImageDraw.floodfill(masque, xy, 128)
    alpha = Image.fromarray(np.where(np.asarray(masque) == 128, 0, 255).astype(np.uint8))
    alpha = alpha.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.3))
    al = np.asarray(alpha)
    bord = (al > 0) & (al < 250)
    exces = np.maximum(0, np.minimum(rgb[..., 0], rgb[..., 2]) - rgb[..., 1])   # reflet magenta sur les contours
    for c in (0, 2):
        rgb[..., c] = np.where(bord, rgb[..., c] - exces * .8, rgb[..., c])
    out = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8))
    out.putalpha(alpha)
    x0, y0, x1, y1 = alpha.getbbox()
    out = out.crop((max(0, x0 - 14), max(0, y0 - 14), min(1024, x1 + 14), min(1024, y1 + 14)))
    out.save(A / (f.stem.replace("_brut", "") + ".png"))
    print(f.stem, "->", out.size, f"opaque {np.mean(al > 128) * 100:.0f}%")

if not (A / "ciel_fin.webp").exists() and not (A / "ciel_fin.png").exists():
    NODE = r"C:\Program Files\nodejs\node.exe"
    JS = os.path.join(os.environ["APPDATA"], "npm", "node_modules", "@higgsfield", "cli", "bin", "higgsfield.js")
    r = subprocess.run([NODE, JS, "generate", "create", "z_image", "--prompt",
                        "Dreamy pastel sky full of soft fluffy white clouds, light sky blue and pale teal tones, gentle sunlight, "
                        "airy and minimal, calm, wide cinematic background, no text, no objects",
                        "--aspect_ratio", "16:9", "--wait", "--json"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
    urls = re.findall(r"https://[^\s\"'\\]+?\.(?:png|webp|jpg|jpeg)", r.stdout + r.stderr)
    if urls:
        ext = urls[0].rsplit(".", 1)[-1]
        urllib.request.urlretrieve(urls[0], A / f"ciel_fin.{ext}")
        print("ciel_fin ok", ext)
    else:
        print("ciel ECHEC", (r.stdout + r.stderr)[:400])
