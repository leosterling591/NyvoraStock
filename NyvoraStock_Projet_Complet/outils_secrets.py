"""Gestion du fichier de secrets local (data/secrets.env).

A garder sur le poste de l'editeur uniquement — comme generer_licence.py, ce
script n'est jamais importe par server.py et n'a pas a etre livre au client.

Commandes
---------
    python outils_secrets.py init
        Cree data/secrets.env s'il n'existe pas et y met un
        NYVORA_LICENCE_SECRET fraichement genere. Ne touche a rien si un
        secret est deja present.

    python outils_secrets.py rotate-licence
        Genere un NOUVEAU secret de licence, bascule l'ancien dans
        NYVORA_LICENCE_SECRET_PRECEDENT (les cles deja vendues continuent
        d'etre acceptees) et ecrit le tout.

    python outils_secrets.py set NOM VALEUR
        Ecrit/remplace un secret precis (ex. NYVORA_EMAIL_APP_PASSWORD).

    python outils_secrets.py status
        Dit quels secrets sont configures, SANS jamais afficher leur valeur.
"""

from __future__ import annotations

import os
import secrets
import sys
from pathlib import Path

import secret_store

NOM_LICENCE = "NYVORA_LICENCE_SECRET"
NOM_LICENCE_PRECEDENT = "NYVORA_LICENCE_SECRET_PRECEDENT"
NOM_EMAIL = "NYVORA_EMAIL_APP_PASSWORD"

CONNUS = [NOM_LICENCE, NOM_LICENCE_PRECEDENT, NOM_EMAIL]

ENTETE = """\
# Secrets locaux de NyvoraStock — genere par outils_secrets.py
#
# NE JAMAIS committer ce fichier, ni l'inclure dans le zip livre au client.
# Voir secrets.env.example pour la description de chaque entree.
"""


def _chemin() -> Path:
    return secret_store.chemin_fichier_secrets()


def _lire_brut() -> dict:
    chemin = _chemin()
    valeurs = {}
    if not chemin.exists():
        return valeurs
    for ligne in chemin.read_text(encoding="utf-8").splitlines():
        ligne = ligne.strip()
        if not ligne or ligne.startswith("#") or "=" not in ligne:
            continue
        cle, _, valeur = ligne.partition("=")
        valeurs[cle.strip()] = valeur.strip()
    return valeurs


def _ecrire(valeurs: dict) -> Path:
    chemin = _chemin()
    chemin.parent.mkdir(parents=True, exist_ok=True)

    lignes = [ENTETE]
    for nom in CONNUS:
        lignes.append("%s=%s" % (nom, valeurs.get(nom, "")))
    for nom in sorted(set(valeurs) - set(CONNUS)):
        lignes.append("%s=%s" % (nom, valeurs[nom]))

    chemin.write_text("\n".join(lignes) + "\n", encoding="utf-8")
    try:
        os.chmod(chemin, 0o600)  # sans effet notable sous Windows, utile ailleurs
    except OSError:
        pass
    return chemin


def _nouveau_secret() -> str:
    return secrets.token_hex(32)


def cmd_init() -> int:
    valeurs = _lire_brut()
    if valeurs.get(NOM_LICENCE):
        print("Un secret de licence est deja configure dans %s — rien de change." % _chemin())
        print("Pour en changer volontairement : python outils_secrets.py rotate-licence")
        return 0

    valeurs[NOM_LICENCE] = _nouveau_secret()
    valeurs.setdefault(NOM_LICENCE_PRECEDENT, "")
    valeurs.setdefault(NOM_EMAIL, "")
    chemin = _ecrire(valeurs)

    print("Secret de licence genere et ecrit dans : %s" % chemin)
    print("")
    print("A FAIRE MAINTENANT :")
    print("  1. Sauvegarde ce fichier dans un gestionnaire de mots de passe.")
    print("     Perdu = plus aucune licence deja vendue ne peut etre verifiee.")
    print("  2. Le MEME secret doit etre present au moment de construire le .exe")
    print("     livre au client (voir CONSTRUIRE_EXE_CLIENT.bat).")
    print("  3. Renseigne %s si tu utilises le centre email." % NOM_EMAIL)
    return 0


def cmd_rotate_licence() -> int:
    valeurs = _lire_brut()
    ancien = valeurs.get(NOM_LICENCE, "")

    valeurs[NOM_LICENCE] = _nouveau_secret()
    valeurs[NOM_LICENCE_PRECEDENT] = ancien
    chemin = _ecrire(valeurs)

    print("Nouveau secret de licence ecrit dans : %s" % chemin)
    if ancien:
        print("L'ancien secret est conserve dans %s :" % NOM_LICENCE_PRECEDENT)
        print("  -> les cles deja vendues restent acceptees a la VERIFICATION,")
        print("  -> les nouvelles cles sont signees avec le nouveau secret.")
        print("Retire cette ligne une fois tous les clients passes a une cle recente.")
    else:
        print("(Aucun secret precedent a conserver.)")
    return 0


def cmd_set(argv) -> int:
    if len(argv) < 2:
        print("Usage : python outils_secrets.py set NOM VALEUR")
        return 2
    nom, valeur = argv[0], argv[1]
    valeurs = _lire_brut()
    valeurs[nom] = valeur
    chemin = _ecrire(valeurs)
    print("%s enregistre dans %s" % (nom, chemin))
    return 0


def cmd_status() -> int:
    chemin = _chemin()
    print("Fichier de secrets : %s" % chemin)
    print("Existe             : %s" % ("oui" if chemin.exists() else "non"))
    print("")
    for nom in CONNUS:
        valeur = secret_store.get_secret(nom)
        origine = "variable d'environnement" if os.environ.get(nom, "").strip() else "fichier"
        if valeur:
            # On n'affiche jamais la valeur : longueur + origine suffisent a diagnostiquer.
            print("  %-34s configure (%d caracteres, %s)" % (nom, len(valeur), origine))
        else:
            print("  %-34s ABSENT" % nom)
    return 0


def main(argv) -> int:
    if not argv:
        print(__doc__)
        return 2

    commande, reste = argv[0], argv[1:]
    if commande == "init":
        return cmd_init()
    if commande == "rotate-licence":
        return cmd_rotate_licence()
    if commande == "set":
        return cmd_set(reste)
    if commande == "status":
        return cmd_status()

    print("Commande inconnue : %s" % commande)
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
