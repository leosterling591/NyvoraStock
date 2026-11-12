"""
NyvoraStock — Lanceur "Poste Client"
=====================================
Depuis l'ajout de la SYNCHRONISATION HORS-LIGNE, ce PC fait tourner sa PROPRE
copie locale de l'application (sa propre base data/gestock.db, distincte de
celle du Poste Serveur). Tant que le Poste Serveur est joignable sur le
reseau, tout est transmis en direct et affiche/modifie les memes donnees en
temps reel que les autres postes -- rien ne change par rapport a avant. Si la
connexion au Poste Serveur venait a manquer (Wi-Fi coupe, portable sorti du
reseau...), ce PC continue de fonctionner sur sa copie locale (produits,
stock, clients, fournisseurs, documents), et renvoie automatiquement au
Serveur tout ce qui a ete fait des que la connexion revient. Voir
SYNCHRONISATION_HORS_LIGNE.md pour le detail du fonctionnement, ses limites
volontaires (comptes, licence et parametres systeme restent des actions
"en ligne uniquement"), et la marche a suivre en cas de conflit.

Utilisation directe :
    pip install -r requirements.txt
    python launcher_client.py
"""
import json
import os
import socket
import sys
import threading
import time
import urllib.request
from pathlib import Path

import webview

try:
    import tkinter as tk
    from tkinter import simpledialog, messagebox
except Exception:
    tk = None

PORT = 8000  # port sur lequel CE Poste Client sert sa propre copie locale (127.0.0.1 uniquement)

# ---------------------------------------------------------------
# BUG CORRIGE (double-clic(s) sur l'icone -> plusieurs instances -> plusieurs
# serveurs locaux qui se marchent dessus) :
# -------------------------------------------------------------------
# Rien n'empechait auparavant de lancer ce launcher plusieurs fois de suite
# (icone double-cliquee plusieurs fois faute de fenetre visible tout de suite,
# l'ouverture prenant quelques secondes). Chaque nouveau processus refaisait
# TOUT depuis zero : redemander/relire l'adresse, puis
# demarrer_serveur_local() qui tente de faire ecouter uvicorn sur le MEME
# 127.0.0.1:PORT que l'instance deja lancee. Selon le moment exact, ca finit
# soit par une erreur "address already in use" invisible (le thread daemon
# uvicorn meurt silencieusement, la fenetre pywebview s'ouvre quand meme mais
# pointe vers un serveur qui vient de planter), soit par un comportement
# instable si les deux processus arrivent a se disputer le port en meme
# temps -- dans tous les cas, une experience cassee pour l'utilisateur qui a
# juste clique deux fois par impatience.
#
# Correctif : un verrou "instance unique" pris EN TOUT PREMIER, avant la
# moindre autre action (avant meme de lire l'adresse enregistree). On
# reserve un port loopback dedie UNIQUEMENT a cette detection (jamais utilise
# pour du vrai reseau, distinct de PORT ci-dessus) en le bindant avec un
# socket TCP classique et en gardant ce socket ouvert (variable globale
# `_verrou_instance`, jamais fermee explicitement) pendant toute la duree de
# vie du processus. Un socket bind+listen ne peut avoir qu'UN SEUL
# proprietaire a la fois sur un meme PC : si un deuxieme processus tente le
# meme bind, ca leve OSError immediatement -> on sait alors qu'une instance
# tourne deja et on l'affiche a l'utilisateur au lieu de continuer.
#
# Pourquoi un socket plutot qu'un fichier ".lock" : un fichier de verrou peut
# rester "bloque" si l'application plante ou est tuee de force (Gestionnaire
# des taches), obligeant l'utilisateur a le supprimer a la main pour pouvoir
# relancer l'appli. Un socket, lui, est automatiquement rendu au systeme
# d'exploitation des que le processus se termine -- normalement OU en
# plantant -- donc aucun etat residuel a nettoyer.
# ---------------------------------------------------------------
PORT_VERROU_INSTANCE = 47810  # arbitraire, distinct de PORT, jamais utilise pour du reseau reel
_verrou_instance = None  # reference globale : tant qu'elle existe, le socket (et donc le verrou) reste ouvert


def obtenir_verrou_instance_unique() -> bool:
    """Tente de reserver le port de verrouillage. Renvoie True si CE
    processus est bien le premier (et donc autorise a continuer), False si
    une autre instance de NyvoraStock — Poste Client tourne deja sur ce PC."""
    global _verrou_instance
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        # Volontairement SANS SO_REUSEADDR : on a justement besoin que le
        # systeme refuse un deuxieme bind tant que le premier socket est
        # ouvert, c'est ce qui fait fonctionner la detection.
        s.bind(("127.0.0.1", PORT_VERROU_INSTANCE))
        s.listen(1)
    except OSError:
        s.close()
        return False
    _verrou_instance = s
    return True


def signaler_instance_deja_ouverte():
    """Affiche un message clair au lieu de laisser l'utilisateur croire que
    rien ne s'est passe (et donc re-double-cliquer encore)."""
    if tk is not None:
        root = tk.Tk()
        root.withdraw()
        messagebox.showwarning(
            "NyvoraStock — Poste Client",
            "NyvoraStock est déjà en cours d'ouverture ou déjà ouvert sur ce poste.\n\n"
            "Une seule fenêtre à la fois est autorisée, pour éviter de démarrer "
            "plusieurs serveurs locaux en même temps.\n\n"
            "Cherchez une fenêtre NyvoraStock déjà ouverte (elle est peut-être "
            "réduite ou cachée derrière une autre fenêtre) avant de relancer l'application.",
        )
        root.destroy()
    else:
        print("NyvoraStock est déjà en cours d'ouverture ou déjà ouvert sur ce poste.", file=sys.stderr)


class LauncherAPI:
    """Pont JS <-> Python expose a la fenetre pywebview (window.pywebview.api
    cote frontend). Sert uniquement a fermer proprement l'application depuis
    l'ecran de licence (bouton "Fermer l'application")."""

    def fermer(self):
        try:
            webview.windows[0].destroy()
        except Exception:
            os._exit(0)


BASE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))

FOND_DEMARRAGE = "#0B1B31"  # fond de l'ecran de demarrage : la fenetre ne s'affiche jamais en blanc


def page_demarrage():
    try:
        return (BASE_DIR / "assets" / "demarrage.html").read_text(encoding="utf-8")
    except OSError:
        return f"<body style='margin:0;background:{FOND_DEMARRAGE}'></body>"


def page_erreur(message):
    return (f"<body style='margin:0;height:100vh;display:flex;align-items:center;justify-content:center;"
            f"background:{FOND_DEMARRAGE};color:#fff;font-family:Segoe UI,sans-serif;text-align:center;padding:0 40px;"
            f"box-sizing:border-box;font-size:16px;line-height:1.6'><div>{message}</div></body>")

# Le fichier de config doit survivre a une mise a jour de l'exe -> on
# l'ecrit a cote de l'executable lui-meme (pas dans le dossier temporaire
# _MEIPASS utilise par PyInstaller, qui est recree a chaque lancement).
if getattr(sys, "frozen", False):
    CONFIG_DIR = Path(sys.executable).resolve().parent
else:
    CONFIG_DIR = Path(__file__).resolve().parent
CONFIG_FILE = CONFIG_DIR / "serveur_nyvorastock.json"


def lire_adresse_enregistree():
    if CONFIG_FILE.exists():
        try:
            return (json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
                     .get("adresse", "").strip() or None)
        except Exception:
            return None
    return None


def enregistrer_adresse(adresse):
    try:
        CONFIG_FILE.write_text(json.dumps({"adresse": adresse}), encoding="utf-8")
    except Exception:
        pass


def serveur_distant_joignable(adresse, timeout=2.5):
    try:
        urllib.request.urlopen(f"http://{adresse}/api/health", timeout=timeout)
        return True
    except Exception:
        return False


def normaliser_adresse(saisie: str) -> str:
    """Accepte que l'utilisateur saisisse juste une IP ("192.168.1.10") ou
    une adresse complete avec port ("192.168.1.10:8000") ; complete avec le
    port par defaut si absent."""
    saisie = (saisie or "").strip()
    if not saisie:
        return saisie
    return saisie if ":" in saisie else f"{saisie}:8000"


def demander_adresse(defaut=""):
    if tk is None:
        return defaut
    root = tk.Tk()
    root.withdraw()
    adresse = simpledialog.askstring(
        "NyvoraStock — Connexion au serveur",
        "Adresse IP du Poste Serveur NyvoraStock\n"
        "(affichée sur l'écran du Poste Serveur au démarrage,\n"
        "ou dans son fichier ADRESSE_DU_SERVEUR.txt) :",
        initialvalue=defaut,
    )
    root.destroy()
    return normaliser_adresse(adresse or "")


def demarrer_serveur_local(adresse_distante: str):
    """Lance, DANS CE MEME PROCESSUS, une copie locale du serveur NyvoraStock
    (voir server.py) configuree en MODE "client_local" : elle sert la copie
    locale des donnees, et bascule automatiquement en secours local des que
    l'adresse distante devient injoignable (voir la section SYNCHRONISATION
    HORS-LIGNE de server.py). Les variables d'environnement DOIVENT etre
    positionnees AVANT d'importer server.py, qui les lit une seule fois au
    chargement du module."""
    os.environ["NYVORA_MODE"] = "client_local"
    os.environ["NYVORA_SERVEUR_DISTANT"] = adresse_distante
    os.environ.setdefault("PORT", str(PORT))

    import uvicorn
    import server as nyvora_stock_client  # import APRES avoir positionne les variables d'environnement ci-dessus

    def _run():
        uvicorn.run(nyvora_stock_client.app, host="127.0.0.1", port=PORT, log_level="warning")

    threading.Thread(target=_run, daemon=True).start()


def attendre_serveur_local(timeout=10):
    url = f"http://127.0.0.1:{PORT}/api/health"
    debut = time.time()
    while time.time() - debut < timeout:
        try:
            urllib.request.urlopen(url, timeout=0.5)
            return True
        except Exception:
            time.sleep(0.2)
    return False


def ouvrir_application(window, adresse, debut):
    """Execute par pywebview dans un thread pendant que la fenetre affiche l'ecran de demarrage."""
    try:
        demarrer_serveur_local(adresse)
        pret = attendre_serveur_local()
    except Exception:
        pret = False
    if not pret:
        window.load_html(page_erreur(
            "Le Poste Client n'a pas réussi à démarrer sa copie locale de l'application.<br>"
            "Réessayez, ou contactez la personne qui gère l'installation."))
        return
    window.events.loaded.wait(15)
    window.load_url(f"http://127.0.0.1:{PORT}/#demarrage={int((time.time() - debut) * 1000)}")


if __name__ == "__main__":
    # Verrou d'instance unique : voir le bloc de commentaires plus haut.
    # Fait EN TOUT PREMIER, avant la moindre autre action (lecture d'adresse,
    # demarrage du serveur local, etc.) pour ne jamais dupliquer quoi que ce
    # soit si une instance tourne deja.
    if not obtenir_verrou_instance_unique():
        signaler_instance_deja_ouverte()
        sys.exit(0)

    adresse = lire_adresse_enregistree()

    # Contrairement a l'ancien fonctionnement, on ne bloque PLUS le demarrage
    # si le Poste Serveur ne repond pas a l'instant T : ce Poste Client peut
    # tres bien demarrer hors-ligne (portable deja hors du reseau au demarrage,
    # par exemple) et continuer a travailler sur sa copie locale -- voir
    # SYNCHRONISATION_HORS_LIGNE.md. On a seulement besoin de savoir QUELLE
    # adresse utiliser une fois la connexion possible ; elle est demandee une
    # seule fois (au tout premier lancement, ou si elle n'a jamais ete
    # enregistree) et peut ensuite etre changee depuis l'ecran "Synchronisation".
    if not adresse:
        adresse = demander_adresse("")
        if not adresse:
            sys.exit(0)
        enregistrer_adresse(adresse)
    elif not serveur_distant_joignable(adresse):
        if tk is not None:
            root = tk.Tk()
            root.withdraw()
            continuer = messagebox.askyesno(
                "NyvoraStock — Poste Client",
                f"Impossible de joindre le Poste Serveur à l'adresse {adresse} pour le moment.\n\n"
                "Vous pouvez quand même continuer : ce poste va s'ouvrir sur sa copie locale des "
                "données et se synchronisera automatiquement avec le Serveur dès que la connexion "
                "sera rétablie.\n\n"
                "Continuer en mode hors-ligne ?\n\n"
                "(Cliquez sur \"Non\" pour saisir une autre adresse.)",
            )
            root.destroy()
            if not continuer:
                nouvelle = demander_adresse(adresse)
                if nouvelle:
                    adresse = nouvelle
                    enregistrer_adresse(adresse)

    # Depuis pywebview 5, les telechargements de fichiers (PDF genere via blob +
    # <a download>, comme les factures/bordereaux de NyvoraStock) sont bloques par
    # defaut dans la fenetre de l'application (contrairement a un navigateur classique).
    # Sans cette ligne, le clic sur "Telecharger le PDF" ne fait rien dans le .exe.
    webview.settings["ALLOW_DOWNLOADS"] = True

    if sys.platform.startswith("win"):
        icone_dispo = BASE_DIR / "assets" / "icons" / "nyvorastock.ico"
    elif sys.platform == "darwin":
        icone_dispo = BASE_DIR / "assets" / "icons" / "nyvorastock.icns"
    else:
        icone_dispo = BASE_DIR / "assets" / "icons" / "nyvorastock.png"
    if not icone_dispo.exists():
        icone_dispo = None

    # La copie locale du serveur se charge pendant l'ecran de demarrage (voir ouvrir_application).
    window = webview.create_window(
        f"NyvoraStock — Client (relié à {adresse})",
        html=page_demarrage(),
        width=1440,
        height=920,
        min_size=(1024, 700),
        maximized=True,
        js_api=LauncherAPI(),
        background_color=FOND_DEMARRAGE,
    )
    webview.start(ouvrir_application, (window, adresse, time.time()),
                  icon=str(icone_dispo) if icone_dispo else None)
