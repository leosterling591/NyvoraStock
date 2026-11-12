"""
NyvoraStock — Lanceur "Poste Serveur"
======================================
Ce PC heberge les donnees (base data/gestock.db) et les partage en temps
reel avec les autres postes du reseau local (Postes "Client"). Ce PC doit
rester allume pendant que les Postes Client travaillent.

Utilisation directe :
    pip install -r requirements.txt
    python launcher_serveur.py
"""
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
    from tkinter import messagebox
except Exception:
    tk = None

HOST = "0.0.0.0"  # ecoute sur toutes les interfaces reseau de ce PC
PORT = 8000

# ---------------------------------------------------------------
# BUG CORRIGE (double-clic(s) sur l'icone -> plusieurs instances -> plusieurs
# serveurs qui se marchent dessus) : voir l'explication detaillee dans
# launcher_client.py (meme correctif, applique ici cote Poste Serveur). Un
# deuxieme lancement pendant que le premier tourne deja tenterait de refaire
# ecouter uvicorn sur le MEME HOST:PORT -- avec, en plus, un risque de
# reecrire ADRESSE_DU_SERVEUR.txt et de rouvrir une deuxieme fenetre pendant
# que la base gestock.db est deja utilisee par la premiere instance.
# Port de verrouillage DIFFERENT de celui du Poste Client (PORT_VERROU_INSTANCE
# dans launcher_client.py) : ce sont deux applications distinctes, qui
# peuvent tres bien tourner en meme temps sur le meme PC (ex. pour tester),
# chacune ne doit detecter que SES PROPRES doublons.
# ---------------------------------------------------------------
PORT_VERROU_INSTANCE = 47811  # arbitraire, distinct de PORT, jamais utilise pour du reseau reel
_verrou_instance = None  # reference globale : tant qu'elle existe, le socket (et donc le verrou) reste ouvert


def obtenir_verrou_instance_unique() -> bool:
    """Tente de reserver le port de verrouillage. Renvoie True si CE
    processus est bien le premier (et donc autorise a continuer), False si
    une autre instance de NyvoraStock — Poste Serveur tourne deja sur ce PC."""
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
            "NyvoraStock — Poste Serveur",
            "NyvoraStock est déjà en cours d'ouverture ou déjà ouvert sur ce poste.\n\n"
            "Une seule fenêtre à la fois est autorisée, pour éviter de démarrer "
            "plusieurs serveurs en même temps.\n\n"
            "Cherchez une fenêtre NyvoraStock déjà ouverte (elle est peut-être "
            "réduite ou cachée derrière une autre fenêtre) avant de relancer l'application.",
        )
        root.destroy()
    else:
        print("NyvoraStock est déjà en cours d'ouverture ou déjà ouvert sur ce poste.", file=sys.stderr)


class LauncherAPI:
    """Pont JS <-> Python expose a la fenetre pywebview (window.pywebview.api
    cote frontend). Sert uniquement a fermer proprement l'application depuis
    l'ecran de licence (bouton "Fermer l'application") -- ce pont n'est
    accessible que depuis l'interieur de la fenetre elle-meme, jamais depuis
    le reseau."""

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


def adresse_ip_locale():
    """Devine l'adresse IP de ce PC sur le reseau local (celle que les
    Postes Client doivent saisir). Ne se connecte reellement a rien : la
    tentative UDP sert juste a demander au systeme quelle carte reseau
    serait utilisee pour sortir vers l'exterieur."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
    except Exception:
        ip = "127.0.0.1"
    finally:
        s.close()
    return ip


def start_api():
    import uvicorn
    import server as nyvora_stock_server  # plusieurs secondes : se charge pendant l'ecran de demarrage

    # 30 s au lieu de 5 s : les Postes Client (sondage toutes les 4 s) reutilisent leur connexion au lieu d'en rouvrir une.
    uvicorn.run(nyvora_stock_server.app, host=HOST, port=PORT, log_level="warning", timeout_keep_alive=30)


def wait_for_server(serveur, timeout=60):
    url = f"http://127.0.0.1:{PORT}/api/health"
    start = time.time()
    while serveur.is_alive() and time.time() - start < timeout:
        try:
            urllib.request.urlopen(url, timeout=0.5)
            return True
        except Exception:
            time.sleep(0.2)
    return False


def ouvrir_application(window, serveur, debut):
    """Execute par pywebview dans un thread pendant que la fenetre affiche l'ecran de demarrage."""
    if not wait_for_server(serveur):
        window.load_html(page_erreur(
            "Le serveur NyvoraStock n'a pas pu démarrer.<br>Fermez cette fenêtre et relancez l'application. "
            f"Si le problème persiste, vérifiez qu'aucun autre programme n'utilise le port {PORT}."))
        return
    window.events.loaded.wait(15)
    window.load_url(f"http://127.0.0.1:{PORT}/#demarrage={int((time.time() - debut) * 1000)}")


if __name__ == "__main__":
    # Verrou d'instance unique : voir le bloc de commentaires plus haut. Fait
    # EN TOUT PREMIER, avant la moindre autre action (demarrage du serveur,
    # ecriture de ADRESSE_DU_SERVEUR.txt, etc.) pour ne jamais dupliquer quoi
    # que ce soit si une instance tourne deja.
    if not obtenir_verrou_instance_unique():
        signaler_instance_deja_ouverte()
        sys.exit(0)

    # Depuis pywebview 5, les telechargements de fichiers (PDF genere via blob +
    # <a download>, comme les factures/bordereaux de NyvoraStock) sont bloques par
    # defaut dans la fenetre de l'application (contrairement a un navigateur classique).
    # Sans cette ligne, le clic sur "Telecharger le PDF" ne fait rien dans le .exe.
    webview.settings["ALLOW_DOWNLOADS"] = True

    # Le serveur se charge pendant le message d'information puis l'ecran de demarrage.
    serveur = threading.Thread(target=start_api, daemon=True)
    serveur.start()

    ip = adresse_ip_locale()

    # Ecrit l'adresse dans un fichier a cote de l'exe, pour la retrouver
    # facilement meme apres avoir ferme la fenetre (l'appli --windowed n'a
    # pas de console visible sous Windows).
    try:
        (BASE_DIR if not getattr(sys, "frozen", False)
         else Path(sys.executable).resolve().parent).joinpath(
            "ADRESSE_DU_SERVEUR.txt"
        ).write_text(
            "Adresse a saisir sur chaque Poste Client au premier lancement :\n\n"
            f"    {ip}\n\n"
            "(Cette adresse peut changer si ce PC change de reseau Wi-Fi ou\n"
            "reçoit une nouvelle adresse du routeur. Si les Postes Client\n"
            "n'arrivent plus a se connecter, relance ce Poste Serveur et\n"
            "regarde a nouveau ce fichier.)\n",
            encoding="utf-8",
        )
    except Exception:
        pass

    if tk is not None:
        try:
            root = tk.Tk()
            root.withdraw()
            messagebox.showinfo(
                "NyvoraStock — Poste Serveur",
                "Ce PC héberge maintenant les données NyvoraStock.\n\n"
                f"Adresse à saisir sur chaque Poste Client :\n\n{ip}\n\n"
                "(Aussi enregistrée dans ADRESSE_DU_SERVEUR.txt à côté de "
                "l'application.)\n\n"
                "Garde ce PC allumé pendant que les autres postes travaillent.",
            )
            root.destroy()
        except Exception:
            pass

    if sys.platform.startswith("win"):
        icone_dispo = BASE_DIR / "assets" / "icons" / "nyvorastock.ico"
    elif sys.platform == "darwin":
        icone_dispo = BASE_DIR / "assets" / "icons" / "nyvorastock.icns"
    else:
        icone_dispo = BASE_DIR / "assets" / "icons" / "nyvorastock.png"
    if not icone_dispo.exists():
        icone_dispo = None

    window = webview.create_window(
        f"NyvoraStock — Serveur ({ip})",
        html=page_demarrage(),
        width=1440,
        height=920,
        min_size=(1024, 700),
        maximized=True,
        js_api=LauncherAPI(),
        background_color=FOND_DEMARRAGE,
    )
    webview.start(ouvrir_application, (window, serveur, time.time()),
                  icon=str(icone_dispo) if icone_dispo else None)
