"""Chemins, environnement et journalisation.

Socle commun du paquet : ne depend d'aucun autre module de `app`.
"""

from pathlib import Path
import db
import logging
import os
import sys


logger = logging.getLogger("nyvora_stock")


logging.basicConfig(level=logging.WARNING, format="%(asctime)s [%(levelname)s] %(message)s")


try:
    import pymupdf as fitz  # PyMuPDF : rendu des PDF d'en-tete importes en image
except Exception:
    try:
        import fitz  # ancien nom du module, pour compatibilite avec de vieilles versions
    except Exception:
        fitz = None


# ---------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------
# Deux dossiers de base distincts, car ils n'ont pas du tout le meme role
# une fois l'application empaquetee en .exe avec PyInstaller (--onefile) :
#
# - RESOURCE_DIR : fichiers EMBARQUES en lecture seule (frontend.html...),
#   ajoutes au build via --add-data. Une fois empaquetes, PyInstaller les
#   re-extrait a chaque lancement dans un dossier temporaire (sys._MEIPASS)
#   qui n'existe que le temps de l'execution : c'est normal et attendu pour
#   ce type de fichier, il faut donc bien lire frontend.html depuis la ou
#   PyInstaller vient de l'extraire.
#
# - BASE_DIR (donnees) : dossier ou vivent les donnees ECRITES par l'appli
#   (data/gestock.db, data/backups...). Celui-ci doit au contraire rester
#   STABLE d'un lancement a l'autre : si on utilisait sys._MEIPASS ici aussi,
#   chaque redemarrage de l'appli empaquetee repartirait avec une base de
#   donnees neuve et vide (produits/fournisseurs/clients "disparus"), le
#   dossier temporaire etant recree puis supprime a chaque lancement. On
#   utilise donc le dossier du vrai .exe (sys.executable) une fois "frozen",
#   pour que data/ reste toujours au meme endroit, a cote de l'executable.
if getattr(sys, "frozen", False):
    RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    BASE_DIR = Path(sys.executable).resolve().parent
else:
    # ATTENTION : ce fichier vit dans app/, pas a la racine du projet (c'etait
    # le cas quand tout tenait dans server.py). Il faut donc remonter d'un
    # cran, sinon frontend.html et assets/ sont cherches dans app/ et
    # l'interface ne se charge plus du tout.
    RACINE_PROJET = Path(__file__).resolve().parent.parent
    RESOURCE_DIR = RACINE_PROJET
    BASE_DIR = RACINE_PROJET


# Dossier de donnees effectif. `db` l'a deja calcule et honore la variable
# d'environnement NYVORA_DATA_DIR, qui sert notamment a isoler la suite de
# tests ; on s'aligne dessus pour que tout le paquet ecrive au meme endroit.
DATA_DIR = db.DATA_DIR


DATA_DIR.mkdir(parents=True, exist_ok=True)


# Toutes les donnees (produits, categories, fournisseurs, mouvements, alertes,
# clients, journal, comptes, demandes, parametres...) vivent desormais dans
# une seule base SQLite : data/gestock.db. Au tout premier lancement apres
# cette mise a jour, les anciens fichiers data/*.txt et *.json (s'ils
# existent) sont importes automatiquement dans la base puis renommes en
# *.migre.bak.
db.init_db()


db.migrer_depuis_fichiers()


                          # depuis un handler qui detient deja LOCK (ex: create_client)

# ---------------------------------------------------------------
# MODE D'EXECUTION : "serveur" (Poste Serveur, comportement inchange) ou
# "client_local" (Poste Client -- voir SYNCHRONISATION HORS-LIGNE plus bas).
# Positionne par launcher_client.py via une variable d'environnement AVANT
# d'importer/lancer ce module ; un lancement normal (python server.py, ou le
# Poste Serveur empaquete) reste toujours en mode "serveur".
# ---------------------------------------------------------------
MODE = os.environ.get("NYVORA_MODE", "serveur").strip().lower()


ADRESSE_SERVEUR_DISTANT = os.environ.get("NYVORA_SERVEUR_DISTANT", "").strip()
