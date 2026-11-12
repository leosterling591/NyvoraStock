"""Recupere la musique (.m4a) deja generee et genere les objets 3D avec Z Image (fond magenta a detourer)."""
import json
import os
import re
import subprocess
import urllib.request
from pathlib import Path

NODE = r"C:\Program Files\nodejs\node.exe"
JS = os.path.join(os.environ["APPDATA"], "npm", "node_modules", "@higgsfield", "cli", "bin", "higgsfield.js")
DOSSIER = Path(r"C:\Users\LENOVO\Downloads\NyvoraStock Files\NyvoraStock_Video_Marque\assets_ia")
JOURNAL = DOSSIER / "journal_generation.txt"
JOB_MUSIQUE = "39e4049d-45c6-4890-be2e-bfe57b5b81fb"
STYLE = ("cute glossy 3D render, soft rounded clay style, pastel sky blue, teal and white colors, soft studio lighting, "
         "single object centered, floating, isolated on a solid flat pure magenta background (#FF00FF), no shadow on the background, no text")
OBJETS = {
    "obj_carton": "a closed cardboard shipping box with blue tape",
    "obj_scanner": "a handheld barcode scanner, white and teal",
    "obj_graphique": "a small bar chart with three rising teal bars and an upward arrow",
    "obj_cloche": "a sky blue notification bell with a small round red alert badge",
    "obj_pieces": "a neat stack of shiny gold coins",
}


def hf(*a, timeout=900):
    r = subprocess.run([NODE, JS, *a], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    return (r.stdout + r.stderr).strip()


def log(txt):
    with open(JOURNAL, "a", encoding="utf-8") as f:
        f.write(txt + "\n")
    print(txt, flush=True)


if not list(DOSSIER.glob("musique.*")):
    job = json.loads(hf("generate", "get", JOB_MUSIQUE, "--json"))
    job = job[0] if isinstance(job, list) else job
    url = job.get("result_url") or ""
    ext = url.split("?")[0].rsplit(".", 1)[-1]
    urllib.request.urlretrieve(url, DOSSIER / f"musique.{ext}")
    log(f"musique : recuperee ({ext})")

for nom, sujet in OBJETS.items():
    if list(DOSSIER.glob(nom + ".*")):
        continue
    sortie = hf("generate", "create", "z_image", "--prompt", f"{sujet}, {STYLE}", "--aspect_ratio", "1:1", "--wait", "--json")
    urls = re.findall(r"https://[^\s\"'\\]+?\.(?:png|webp|jpg|jpeg)", sortie)
    if not urls:
        log(f"{nom} : ECHEC -> {sortie[:400]}")
        continue
    ext = urls[0].rsplit(".", 1)[-1]
    urllib.request.urlretrieve(urls[0], DOSSIER / f"{nom}_brut.{ext}")
    log(f"{nom} : ok (z_image, {ext})")
log("solde : " + hf("account", "status"))
