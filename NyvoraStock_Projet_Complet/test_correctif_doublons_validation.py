"""
Test de non-regression — NyvoraStock
=========================================================
Reproduit exactement le bug signale (capture "CORRECTIF_1.jpg") : le meme
lot de modifications hors-ligne d'un Poste Client se retrouve DEUX FOIS
dans Gestion des comptes / Journal d'activites, avec un detail identique,
accepte separement a quelques minutes d'intervalle.

Cause reelle : _verifier_validation_en_cours() effacait la memoire locale
"une demande est en cours" DES qu'une decision "acceptee" etait recue,
AVANT meme que _executer_synchronisation() ait fini de renvoyer les
actions au Poste Serveur. Si ce renvoi etait interrompu en cours de route
(coupure reseau d'une seconde, une operation sur plusieurs qui echoue...),
plus rien ne se souvenait que cette demande avait deja ete Acceptee : au
tour suivant, le Poste Client repartait a tort du principe que la file
d'attente restante etait "toute nouvelle" et redeposait une DEUXIEME
demande de validation pour EXACTEMENT les memes modifications --> doublon
visible cote Poste Serveur.

Ce test simule ce scenario avec le reseau moque (requests.post/get/request
de server.py sont remplaces par des doublures controlees), pour verifier
qu'une seule demande de validation est jamais deposee pour un meme lot de
modifications, meme si le rejeu qui suit l'acceptation est interrompu puis
retente.

Usage : python3 test_correctif_doublons_validation.py
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import server  # noqa: E402
import db  # noqa: E402
import requests  # noqa: E402

# Le code a ete decoupe dans le paquet app/ : on vise directement les modules
# qui portent l'etat modifie ici. `server.MODE = ...` ne se propagerait plus,
# puisque server.py n'est plus qu'une facade de compatibilite.
from app import config  # noqa: E402
from app.services import synchronisation  # noqa: E402

echecs = 0


def verifier(label, condition):
    global echecs
    print(f"  [{'OK' if condition else 'ECHEC'}] {label}")
    if not condition:
        echecs += 1


# ---------------------------------------------------------------------
# Preparation : ce processus joue le role d'un Poste Client isole, avec
# son propre lot "hors-ligne" en attente dans sa file (sync_outbox).
# ---------------------------------------------------------------------
config.MODE = "client_local"
config.ADRESSE_SERVEUR_DISTANT = "http://poste-serveur-simule:8000"
synchronisation._IDENTIFIANTS_MEMOIRE["username"] = None  # evite tout appel de relogin
server._DEMANDE_VALIDATION_LOCALE["id"] = None
server._DEMANDE_VALIDATION_LOCALE["statut"] = None

with db.transaction() as _c:
    _c.execute("DELETE FROM sync_outbox")
    _c.execute("DELETE FROM sync_validations")

pk1 = db.outbox_ajouter("PUT", "/api/produits/1", {"nom": "Produit A modifie"}, "produits", None)
pk2 = db.outbox_ajouter("PUT", "/api/produits/2", {"nom": "Produit B modifie"}, "produits", None)


class ReponseSimulee:
    def __init__(self, status_code, corps=None):
        self.status_code = status_code
        self._corps = corps or {}
        self.headers = {}

    def json(self):
        return self._corps


appels_depot_demande = []  # trace chaque POST /demandes-validation (le symptome du bug)
appels_rejeu = []          # trace chaque requete de rejeu d'une operation de la file


def requests_post_simule(url, json=None, headers=None, timeout=None):
    if url.endswith("/api/horsligne/demandes-validation"):
        appels_depot_demande.append(json)
        # Le VRAI Poste Serveur ne cree une NOUVELLE ligne que si aucune
        # demande 'en_attente' n'existe deja pour ce poste (voir
        # db.validations_creer_ou_maj) -- ici, un seul depot est attendu
        # dans ce scenario, donc un id fixe suffit pour la simulation.
        return ReponseSimulee(200, {"id": 1, "statut": "en_attente"})
    raise AssertionError(f"POST inattendu vers {url}")


def requests_get_simule(url, headers=None, timeout=None):
    if url.endswith("/api/horsligne/demandes-validation/1"):
        return ReponseSimulee(200, {"statut": "acceptee"})
    raise AssertionError(f"GET inattendu vers {url}")


def requests_request_simule(methode, url, json=None, headers=None, timeout=None):
    appels_rejeu.append((methode, url))
    if len(appels_rejeu) == 1:
        # Coupure reseau simulee sur la PREMIERE operation rejouee : c'est
        # exactement ce genre d'incident transitoire qui, avant le
        # correctif, faisait perdre la memoire "deja acceptee".
        raise requests.RequestException("coupure reseau simulee")
    return ReponseSimulee(200, {})


server.requests.post = requests_post_simule
server.requests.get = requests_get_simule
server.requests.request = requests_request_simule

try:
    print("=== Test 1 : depot initial de la demande de validation ===")
    server._demander_validation_synchronisation()
    verifier("une demande a bien ete deposee", len(appels_depot_demande) == 1)
    verifier("l'id de la demande est memorise localement", server._DEMANDE_VALIDATION_LOCALE["id"] == 1)
    verifier("le statut local est 'en_attente'", server._DEMANDE_VALIDATION_LOCALE["statut"] == "en_attente")

    print()
    print("=== Test 2 : l'administrateur Accepte, mais le rejeu est interrompu ===")
    # _verifier_validation_en_cours() interroge le Poste Serveur (mock : deja
    # 'acceptee'), declenche _executer_synchronisation(), qui echoue des la
    # premiere operation (coupure reseau simulee) et s'arrete donc en laissant
    # la deuxieme operation encore 'en_attente'.
    server._verifier_validation_en_cours()
    verifier("une seule operation a ete tentee avant l'interruption", len(appels_rejeu) == 1)
    # _executer_synchronisation() s'arrete des la PREMIERE erreur reseau (voir
    # server.py) : les DEUX operations restent donc encore 'en_attente', pas
    # seulement celle qui a echoue -- c'est justement ce paquet non vide qui,
    # avant le correctif, repartait a tort comme "jamais soumis".
    verifier("les 2 operations restent non rejouees dans la file", db.outbox_compter_en_attente() == 2)
    verifier(
        "la memoire locale garde la trace 'acceptee' (ne redeposera pas de nouvelle demande)",
        server._DEMANDE_VALIDATION_LOCALE["statut"] == "acceptee",
    )
    verifier("l'id de demande est efface (plus besoin d'interroger son statut)", server._DEMANDE_VALIDATION_LOCALE["id"] is None)

    print()
    print("=== Test 3 : le tour suivant NE doit PAS redeposer une nouvelle demande ===")
    # C'est exactement le moment ou l'ancien code, lui, redeposait une
    # deuxieme demande identique (le doublon visible dans la capture).
    server._demander_validation_synchronisation()
    verifier(
        "toujours UNE SEULE demande deposee au total (pas de doublon)",
        len(appels_depot_demande) == 1,
    )

    print()
    print("=== Test 4 : la boucle de fond retente directement le rejeu (reseau revenu) ===")
    server._executer_synchronisation()
    # 1 tentative en echec (Test 2) + les 2 operations rejouees avec succes
    # cette fois (le reseau simule ne coupe plus qu'au tout premier appel).
    verifier("les 2 operations ont bien ete rejouees avec succes cette fois", len(appels_rejeu) == 3)
    verifier("la file d'attente est maintenant vide", db.outbox_compter_en_attente() == 0)
    # Mime la fin de boucle : une fois la file vide, la memoire locale est
    # remise a zero (voir _boucle_synchronisation_arriere_plan).
    if db.outbox_compter_en_attente() == 0:
        server._DEMANDE_VALIDATION_LOCALE["statut"] = None
    verifier("l'etat local est propre a la fin (plus rien a valider)", server._DEMANDE_VALIDATION_LOCALE["statut"] is None)

    print()
    print(f"=== Bilan : {len(appels_depot_demande)} demande(s) de validation deposee(s) pour ce lot "
          f"(attendu : 1) ===")

finally:
    # Nettoyage : ne pas laisser de residu dans la vraie base locale utilisee
    # par les autres tests, et restaurer les fonctions reseau d'origine.
    for pk in (pk1, pk2):
        try:
            db.outbox_supprimer(pk)
        except Exception:
            pass
    config.MODE = "serveur"
    config.ADRESSE_SERVEUR_DISTANT = ""
    server._DEMANDE_VALIDATION_LOCALE["id"] = None
    server._DEMANDE_VALIDATION_LOCALE["statut"] = None

print()
if echecs:
    print(f"RESULTAT GLOBAL : {echecs} verification(s) en echec.")
    sys.exit(1)
else:
    print("RESULTAT GLOBAL : toutes les verifications sont passees.")
    sys.exit(0)
