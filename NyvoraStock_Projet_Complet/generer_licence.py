#!/usr/bin/env python3
"""
NyvoraStock — Générateur de clés de licence (OUTIL PRIVÉ, éditeur uniquement)
================================================================================
Ce script sert UNIQUEMENT à toi (celui qui vend/déploie NyvoraStock) à
fabriquer des clés de licence à donner à tes clients. Il n'est jamais
utilisé par l'application elle-même (server.py / launcher.py ne l'importent
pas) : il n'a donc pas besoin d'être inclus dans le .exe construit avec
PyInstaller, ni dans le dossier livré au client.

NE DISTRIBUE JAMAIS CE FICHIER (ni licence.py, idéalement) à un client :
quiconque peut l'exécuter peut fabriquer ses propres clés valides, du
moment qu'il connaît le secret utilisé (voir SECRET_PAR_DEFAUT et
NYVORA_LICENCE_SECRET dans licence.py).

Verrouillage à une machine (recommandé pour toute vente réelle) :
--------------------------------------------------------------------
Demande d'abord au client l'"empreinte machine" affichée sur son écran
d'activation NyvoraStock (ou dans Paramètres > Licence), au format
"1A2B-3C4D" — il te l'envoie par WhatsApp, email, etc. Colle ensuite cette
empreinte ici (mode interactif : on te la demande ; ligne de commande :
--empreinte). La clé générée ne pourra alors être activée QUE sur cette
machine précise, et plus jamais sur une autre — ni réutilisée après son
expiration, même sur cette même machine (voir licence.py).
Si tu ne fournis aucune empreinte, la clé reste universelle (déconseillé
pour une vraie vente, pratique uniquement pour tester).

Utilisation interactive (recommandé) :
    python generer_licence.py

Utilisation en ligne de commande (pour scripter, ex. après une vente en ligne) :
    python generer_licence.py --duree 1_mois --client "Boutique Yaoundé Centre" --empreinte 1A2B-3C4D
    python generer_licence.py --jours 45 --client "Essai prolongé" --empreinte 1A2B-3C4D
    python generer_licence.py --illimitee --client "Licence à vie - Client VIP" --empreinte 1A2B-3C4D

Chaque clé générée est aussi ajoutée à `licences_generees.csv` (dans ce même
dossier) pour que tu gardes une trace de ce que tu as vendu à qui — ce
fichier n'est lu par aucune autre partie de l'application, c'est un simple
journal pour toi.
"""

import argparse
import csv
import sys
from datetime import datetime, timezone
from pathlib import Path

import licence

JOURNAL_CSV = Path(__file__).resolve().parent / "licences_generees.csv"


def avertir_si_secret_par_defaut():
    if licence.secret_non_configure():
        print("\n" + "!" * 74)
        print("! ARRET : aucun secret de signature n'est configuré sur ce poste.")
        print("! Aucune clé ne peut être fabriquée tant que ce n'est pas réglé.")
        print("!")
        print("! Installe-en un une bonne fois pour toutes :")
        print("!     python outils_secrets.py init")
        print("!")
        print("! ... ou définis la variable d'environnement NYVORA_LICENCE_SECRET")
        print("! AVANT de lancer ce script ET avant de construire le .exe livré au")
        print("! client (les deux doivent utiliser le même secret pour que les clés")
        print("! générées ici soient acceptées par l'application).")
        print("!" * 74 + "\n")
        raise SystemExit(1)


def enregistrer_dans_journal(cle: str, label: str, jours: int, illimitee: bool, client: str, empreinte: str):
    nouveau = not JOURNAL_CSV.exists()
    with open(JOURNAL_CSV, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if nouveau:
            w.writerow(["date_generation", "cle", "duree", "jours", "illimitee", "client_ou_note", "empreinte_machine"])
        w.writerow([
            datetime.now(timezone.utc).isoformat(timespec="seconds"),
            cle, label, jours if not illimitee else "", "oui" if illimitee else "non", client, empreinte or "",
        ])


def fabriquer_et_afficher(jours: int, illimitee: bool, label: str, client: str, empreinte: str = ""):
    try:
        cle = licence.generer_cle(jours=jours, illimitee=illimitee, empreinte=empreinte or None)
    except ValueError as e:
        print(f"\n[Erreur] {e}\n")
        return None
    enregistrer_dans_journal(cle, label, jours, illimitee, client, empreinte)
    duree_txt = "Illimitée (à vie)" if illimitee else f"{jours} jour(s)"
    print("\n" + "=" * 60)
    print("  Clé de licence générée avec succès")
    print("=" * 60)
    print(f"  Durée        : {duree_txt}")
    if client:
        print(f"  Client/note  : {client}")
    if empreinte:
        print(f"  Verrouillée à la machine : {empreinte}")
    else:
        print("  Verrouillée à la machine : NON (clé universelle — déconseillé pour une vraie vente)")
    print(f"  Clé          : {cle}")
    print("=" * 60)
    print("  -> Copie cette clé et transmets-la au client (email, WhatsApp, facture...).")
    print(f"  -> Elle a été ajoutée à {JOURNAL_CSV.name} pour ton suivi.\n")
    return cle


def menu_interactif():
    print("\nNyvoraStock — Génération d'une clé de licence")
    print("-" * 48)
    for i, p in enumerate(licence.PRESETS, start=1):
        print(f"  {i}. {p['label']}")
    print(f"  {len(licence.PRESETS) + 1}. Durée personnalisée (nombre de jours au choix)")
    print("  0. Quitter")
    choix = input("\nTon choix : ").strip()
    if choix == "0" or choix == "":
        return
    try:
        idx = int(choix)
    except ValueError:
        print("Choix invalide.")
        return menu_interactif()
    if 1 <= idx <= len(licence.PRESETS):
        preset = licence.PRESETS[idx - 1]
        jours, illimitee, label = preset["jours"], preset["illimitee"], preset["label"]
    elif idx == len(licence.PRESETS) + 1:
        try:
            jours = int(input("Nombre de jours de validité (à partir de l'activation par le client) : ").strip())
        except ValueError:
            print("Merci d'indiquer un nombre entier de jours.")
            return menu_interactif()
        illimitee = False
        label = f"{jours} jours (personnalisé)"
    else:
        print("Choix invalide.")
        return menu_interactif()
    client = input("Nom du client ou note pour ton suivi (facultatif) : ").strip()
    print("\nEmpreinte machine du client (demande-la lui : écran d'activation ou")
    print("Paramètres > Licence, format 1A2B-3C4D). Laisse vide pour une clé")
    print("universelle (déconseillé pour une vraie vente).")
    empreinte = input("Empreinte machine (facultatif) : ").strip()
    if empreinte:
        try:
            licence._empreinte_vers_bytes(empreinte)
        except ValueError as e:
            print(f"\n[Erreur] {e}\n")
            return menu_interactif()
    fabriquer_et_afficher(jours, illimitee, label, client, empreinte)
    if input("\nGénérer une autre clé ? (o/N) ").strip().lower() == "o":
        menu_interactif()


def main():
    avertir_si_secret_par_defaut()

    parser = argparse.ArgumentParser(description="Génère une clé de licence NyvoraStock (outil privé, éditeur uniquement).")
    presets_ids = [p["id"] for p in licence.PRESETS]
    parser.add_argument("--duree", choices=presets_ids, help=f"Durée prédéfinie : {', '.join(presets_ids)}")
    parser.add_argument("--jours", type=int, help="Durée personnalisée en nombre de jours (ignoré si --duree ou --illimitee est utilisé).")
    parser.add_argument("--illimitee", action="store_true", help="Génère une licence sans date d'expiration.")
    parser.add_argument("--client", default="", help="Nom du client ou note libre, pour ton propre suivi (facultatif).")
    parser.add_argument("--empreinte", default="", help="Empreinte machine du client (format 1A2B-3C4D), pour verrouiller la clé à cette machine. Omise = clé universelle.")
    args = parser.parse_args()

    if args.empreinte:
        try:
            licence._empreinte_vers_bytes(args.empreinte)
        except ValueError as e:
            print(f"\n[Erreur] {e}\n")
            sys.exit(1)

    if not (args.duree or args.jours or args.illimitee):
        # Aucun argument fourni -> mode interactif, plus confortable au quotidien.
        menu_interactif()
        return

    if args.illimitee:
        fabriquer_et_afficher(0, True, "Illimitée (à vie)", args.client, args.empreinte)
    elif args.duree:
        preset = next(p for p in licence.PRESETS if p["id"] == args.duree)
        fabriquer_et_afficher(preset["jours"], preset["illimitee"], preset["label"], args.client, args.empreinte)
    elif args.jours:
        fabriquer_et_afficher(args.jours, False, f"{args.jours} jours (personnalisé)", args.client, args.empreinte)


if __name__ == "__main__":
    main()
