"""Lance la video de marque NyvoraStock (Higgsfield Marketing Studio, mode TV spot 16:9, 15 s, son).

Usage : py -3 generer_video.py 720p     (75 credits)
        py -3 generer_video.py 1080p    (150 credits)
        py -3 generer_video.py cout     (estimation, ne consomme rien)
"""
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

NODE = r"C:\Program Files\nodejs\node.exe"
JS = os.path.join(os.environ["APPDATA"], "npm", "node_modules", "@higgsfield", "cli", "bin", "higgsfield.js")
DOSSIER = Path(__file__).resolve().parent
PRODUIT = "f7c9702a-38bd-4a5d-944b-e40989f0ab8f"  # produit "NyvoraStock" cree dans Marketing Studio


def hf(*args, timeout=120):
    # Appel direct de node (sans cmd.exe) : les guillemets du prompt restent intacts.
    r = subprocess.run([NODE, JS, *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    return (r.stdout + r.stderr).strip()


def params(resolution):
    (DOSSIER / "product_ids.json").write_text(json.dumps([PRODUIT]), encoding="ascii")
    return ["marketing_studio_video", "--prompt", (DOSSIER / "prompt_video_marque.txt").read_text(encoding="utf-8").strip(),
            "--mode", "tv_spot", "--product_ids", "@" + str(DOSSIER / "product_ids.json"),
            "--end-image", str(DOSSIER / "visuels" / "10-carte-fin.png"),
            "--duration", "15", "--resolution", resolution, "--aspect_ratio", "16:9", "--generate_audio", "true"]


if __name__ == "__main__":
    choix = sys.argv[1] if len(sys.argv) > 1 else "cout"
    if choix == "cout":
        for res in ("720p", "1080p"):
            print(f"{res} :", hf("generate", "cost", *params(res)))
        print("Solde :", hf("account", "status"))
    else:
        resultat = hf("generate", "create", *params(choix), "--wait", "--wait-timeout", "30m", "--json", timeout=2100)
        (DOSSIER / "resultat_generation.txt").write_text(resultat, encoding="utf-8")
        urls = re.findall(r"https://[^\s\"']+?\.mp4", resultat)
        if not urls:
            sys.exit("Aucune video dans la reponse (voir resultat_generation.txt) :\n" + resultat[:1500])
        fichier = DOSSIER / f"NyvoraStock_video_marque_{choix}.mp4"
        urllib.request.urlretrieve(urls[0], fichier)
        print(f"Video enregistree : {fichier} ({fichier.stat().st_size / 1e6:.1f} Mo)")
