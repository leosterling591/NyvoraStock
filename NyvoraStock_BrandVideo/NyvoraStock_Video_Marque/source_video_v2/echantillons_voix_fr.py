"""Echantillons courts de voix francaises (Qwen TTS, ~0,02 credit chacun) pour choisir la voix off FR a l'oreille."""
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
INSTR = "Voix féminine française chaleureuse et souriante, ton publicitaire moderne, diction claire."
VOIX = {"Elodie": "8b95a259-62fd-545d-b0f0-7b521a972b6b", "Celine": "57ccb351-84d7-54ba-afd4-26b566ca6023",
        "Giselle": "9d3128b8-dd25-5158-9bdb-2e69ac8998b9"}


def hf(*a, timeout=600):
    r = subprocess.run([NODE, JS, *a], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    return (r.stdout + r.stderr).strip()


def params(vid):
    return ["qwen_audio_tts", "--prompt", TEXTE, "--language", "fr", "--voice_id", vid, "--voice_type", "preset",
            "--instruction", INSTR, "--sample_rate", "44100", "--format", "wav"]


journal = []
couts = [hf("generate", "cost", *params(v)) for v in VOIX.values()]
journal.append("couts : " + " | ".join(couts))
total = sum(float(re.findall(r"[\d.]+", c)[0]) for c in couts if re.findall(r"[\d.]+", c))
if total > .2:
    journal.append(f"ARRET : cout total {total} > 0,2 credit")
else:
    for nom, vid in VOIX.items():
        f = D / f"echantillon_{nom}.wav"
        if f.exists():
            journal.append(f"{nom} : deja present")
            continue
        sortie = hf("generate", "create", *params(vid), "--wait", "--wait-timeout", "10m", "--json")
        urls = re.findall(r"https://[^\s\"'\\]+?\.(?:wav|mp3|m4a|ogg)", sortie)
        if urls:
            urllib.request.urlretrieve(urls[0], D / f"echantillon_{nom}.{urls[0].rsplit('.', 1)[-1]}")
            journal.append(f"{nom} : ok")
        else:
            journal.append(f"{nom} : ECHEC {sortie[:300]}")
journal.append("solde : " + hf("account", "status"))
(D / "journal.txt").write_text("\n".join(journal), encoding="utf-8")
