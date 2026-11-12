"""Genere les elements IA de la video (Higgsfield) et les telecharge dans assets_ia/."""
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

NODE = r"C:\Program Files\nodejs\node.exe"
JS = os.path.join(os.environ["APPDATA"], "npm", "node_modules", "@higgsfield", "cli", "bin", "higgsfield.js")
DOSSIER = Path(r"C:\Users\LENOVO\Downloads\NyvoraStock Files\NyvoraStock_Video_Marque\assets_ia")
DOSSIER.mkdir(parents=True, exist_ok=True)
JOURNAL = DOSSIER / "journal_generation.txt"

VOIX = ("Every day, your business moves. Products come in, products go out. "
        "But one stockout, one endless inventory, numbers scattered across notebooks... and your whole business slows down. "
        "You just want a simple solution. "
        "Meet Nyvora Stock. Your stock, your sales, your clients and your alerts, together in one live dashboard. "
        "Record an entry or a sale, and every screen updates instantly, even offline. "
        "And before you run out, Nyvora Stock warns you. "
        "Nyvora Stock. Your stock, under control.")
STYLE_3D = ("Glossy 3D render in a soft rounded clay style, pastel sky blue, teal and white palette, soft studio lighting, "
            "gentle shadow, single object centered, isolated on a transparent background, no text, no logo")
OBJETS = {
    "obj_carton": "a closed cardboard shipping box with tape",
    "obj_scanner": "a handheld barcode scanner",
    "obj_graphique": "a small bar chart with three rising bars and an upward arrow",
    "obj_cloche": "a notification bell with a small round alert badge",
    "obj_pieces": "a neat stack of gold coins",
}
PHOTOS = {
    "photo_probleme": "Documentary photo, a stressed African shop owner in a small crowded grocery store flipping through a messy paper notebook of handwritten stock counts, warm natural light, shallow depth of field, realistic",
    "photo_solution": "Bright lifestyle photo, a smiling young African woman shop owner using a laptop at the counter of a clean modern grocery store, soft daylight, shallow depth of field, realistic",
    "photo_entrepot": "Realistic photo, a warehouse worker scanning a cardboard box with a handheld barcode scanner in a bright modern warehouse with shelves, natural light, shallow depth of field",
    "photo_equipe": "Realistic photo, a happy small team of African retail employees smiling together in a bright modern store, soft daylight, shallow depth of field",
}


def hf(*a, timeout=900):
    r = subprocess.run([NODE, JS, *a], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    return (r.stdout + r.stderr).strip()


def log(txt):
    with open(JOURNAL, "a", encoding="utf-8") as f:
        f.write(txt + "\n")
    print(txt, flush=True)


def generer(nom, extension, *args):
    if list(DOSSIER.glob(nom + ".*")):
        log(f"{nom} : deja present, ignore")
        return
    sortie = hf("generate", "create", *args, "--wait", "--wait-timeout", "15m", "--json")
    urls = re.findall(r"https://[^\s\"'\\]+?\.(?:mp3|wav|png|webp|jpg|jpeg|ogg)", sortie)
    if not urls:
        log(f"{nom} : ECHEC -> {sortie[:600]}")
        return
    ext = urls[0].rsplit(".", 1)[-1]
    urllib.request.urlretrieve(urls[0], DOSSIER / f"{nom}.{ext}")
    ids = re.findall(r'"id":\s*"([0-9a-f-]{36})"', sortie)
    log(f"{nom} : ok ({ext}) job={ids[0] if ids else '?'}")


etapes = sys.argv[1:] or ["voix", "musique", "objets", "photos"]
if "voix" in etapes:
    (DOSSIER / "texte_voix_off.txt").write_text(VOIX, encoding="utf-8")
    generer("voix_off", "mp3", "inworld_text_to_speech", "--prompt", VOIX, "--voice", "Ashley (en)")
if "musique" in etapes:
    generer("musique", "mp3", "sonilo_music", "--duration", "50", "--prompt",
            "Modern upbeat tech brand commercial music, light electronic pop, soft plucks and warm pads, gentle driving beat, "
            "optimistic and clean, no vocals, builds up and resolves with a clear ending")
if "objets" in etapes:
    for nom, sujet in OBJETS.items():
        generer(nom, "png", "gpt_image_2_5", "--prompt", f"{sujet}. {STYLE_3D}", "--aspect_ratio", "1:1",
                "--background", "transparent", "--quality", "medium")
if "photos" in etapes:
    for nom, p in PHOTOS.items():
        generer(nom, "png", "z_image", "--prompt", p, "--aspect_ratio", "16:9")
log("solde : " + hf("account", "status"))
