"""Genere la voix off FRANCAISE (Qwen Audio, voix Elena choisie a l'ecoute) et la telecharge dans assets_ia/.
Usage : python generer_voix_fr.py cout | generer"""
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

NODE = r"C:\Program Files\nodejs\node.exe"
JS = os.path.join(os.environ["APPDATA"], "npm", "node_modules", "@higgsfield", "cli", "bin", "higgsfield.js")
A = Path(__file__).resolve().parent.parent / "assets_ia"
VOIX = "Elena"
VOIX_ID = "ca83ca7f-c186-493d-bd69-0d765fa861b2"
PARAMS_VOIX = ["--language", "fr", "--voice_id", VOIX_ID, "--voice_type", "preset", "--sample_rate", "44100", "--format", "wav"]
# "Nyvora Stock" une seule fois a la fin : repete a deux phrases d'intervalle, la synthese sautait "vous previent. Nyvora Stock."
TEXTE = ("Chaque jour, votre commerce bouge. Des produits entrent, d'autres sortent. "
         "Mais une rupture de stock, un inventaire interminable, des chiffres éparpillés dans des cahiers... "
         "et c'est tout votre commerce qui ralentit. Vous voulez juste une solution simple. "
         "Découvrez Nyvora Stock. Votre stock, vos ventes, vos clients et vos alertes, réunis dans un seul tableau de bord, en temps réel. "
         "Enregistrez une entrée ou une vente, et tous vos écrans se mettent à jour instantanément, même hors ligne. "
         "Et avant la rupture, vous êtes alerté. Nyvora Stock. Votre stock, sous contrôle.")


def hf(*a, timeout=900):
    r = subprocess.run([NODE, JS, *a], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    return (r.stdout + r.stderr).strip()


if sys.argv[1] == "cout":
    print("cout voix FR :", hf("generate", "cost", "qwen_audio_tts", "--prompt", TEXTE, *PARAMS_VOIX))
    print("solde        :", hf("account", "status"))
else:
    if list(A.glob("voix_off_fr.*")):
        sys.exit("voix_off_fr deja presente : generation ignoree (aucun credit depense)")
    (A / "texte_voix_off_fr.txt").write_text(TEXTE, encoding="utf-8")
    sortie = hf("generate", "create", "qwen_audio_tts", "--prompt", TEXTE, *PARAMS_VOIX, "--wait", "--wait-timeout", "15m", "--json")
    urls = re.findall(r"https://[^\s\"'\\]+?\.(?:wav|mp3|m4a|ogg)", sortie)
    if not urls:
        sys.exit("ECHEC : " + sortie[:800])
    ext = urls[0].rsplit(".", 1)[-1]
    urllib.request.urlretrieve(urls[0], A / f"voix_off_fr.{ext}")
    with open(A / "journal_generation.txt", "a", encoding="utf-8") as f:
        f.write(f"voix_off_fr : ok ({ext}) voix={VOIX}\n")
    print("voix FR ok :", A / f"voix_off_fr.{ext}")
    print("solde :", hf("account", "status"))
