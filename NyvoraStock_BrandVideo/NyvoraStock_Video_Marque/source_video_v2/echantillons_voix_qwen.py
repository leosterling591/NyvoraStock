"""Trouve les voix compatibles Qwen (un refus ne coute rien) et genere 3 courts echantillons francais (~0,05 credit chacun)."""
import json
import os
import re
import subprocess
import urllib.request
from pathlib import Path

NODE = r"C:\Program Files\nodejs\node.exe"
JS = os.path.join(os.environ["APPDATA"], "npm", "node_modules", "@higgsfield", "cli", "bin", "higgsfield.js")
D = Path(r"C:\Users\LENOVO\Downloads\NyvoraStock Files\NyvoraStock_Video_Marque\assets_ia\echantillons_voix_fr")
D.mkdir(exist_ok=True)
TEXTE = "Découvrez Nyvora Stock. Votre stock, vos ventes et vos alertes, en temps réel. Votre stock, sous contrôle."
CANDIDATES = ["Kiki", "Amanda", "Karen", "Linda", "Lucy", "Liza", "Olena", "Anika", "Isabella", "Chloe", "Elena", "Nora",
              "Sienna", "Luna", "Ines", "Marisol", "Maya", "Zoe", "Gia", "Emily", "Naomi"]


def hf(*a, timeout=600):
    r = subprocess.run([NODE, JS, *a], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    return (r.stdout + r.stderr).strip()


page = json.loads(hf("voices", "list", "--size", "100", "--json"))
voix = {v["name"]: v["id"] for v in page["items"]}
if page.get("cursor"):
    try:
        voix.update({v["name"]: v["id"] for v in json.loads(hf("voices", "list", "--size", "100", "--json", "--cursor", page["cursor"]))["items"]})
    except Exception:
        pass
journal, reussis = [], []
for nom in CANDIDATES:
    if len(reussis) >= 3:
        break
    vid = voix.get(nom)
    if not vid:
        journal.append(f"{nom} : absente de la liste")
        continue
    sortie = hf("generate", "create", "qwen_audio_tts", "--prompt", TEXTE, "--language", "fr", "--voice_id", vid, "--voice_type", "preset",
                "--sample_rate", "44100", "--format", "wav", "--wait", "--wait-timeout", "10m", "--json")
    urls = re.findall(r"https://[^\s\"'\\]+?\.(?:wav|mp3|m4a|ogg)", sortie)
    if urls:
        urllib.request.urlretrieve(urls[0], D / f"echantillon_{nom}.{urls[0].rsplit('.', 1)[-1]}")
        reussis.append(nom)
        journal.append(f"{nom} : OK -> echantillon_{nom}")
    else:
        journal.append(f"{nom} : refusee ({sortie[:90].strip()})")
journal.append("compatibles : " + ", ".join(reussis))
journal.append("solde : " + hf("account", "status"))
(D / "journal2.txt").write_text("\n".join(journal), encoding="utf-8")
