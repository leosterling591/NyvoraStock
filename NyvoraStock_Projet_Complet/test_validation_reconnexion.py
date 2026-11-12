"""
Test de non-regression — NyvoraStock
=========================================================
Verifie, contre une VRAIE instance de l'application (le code reel de
server.py/db.py, pas une simulation), le nouveau flux de VALIDATION DE
RECONNEXION : quand un Poste Client redevient joignable avec des
modifications faites hors-ligne, il doit deposer une demande aupres du
Poste Serveur (au lieu de renvoyer sa file d'attente tout seul), et
attendre qu'un administrateur du Poste Serveur Accepte ou Rejette cette
demande. Voir SYNCHRONISATION_HORS_LIGNE.md, section "Validation de
reconnexion".

Ce test exerce directement les endpoints /api/horsligne/demandes-validation*
tels qu'ils seraient appeles par un Poste Client reel (via requests.post/get
vers l'adresse du Serveur) :

  1) une demande deposee cree bien une ligne 'en_attente' + une notification ;
  2) une deuxieme demande du MEME poste avant traitement met a jour la
     ligne existante au lieu d'en creer une deuxieme (pas de spam de
     notifications) ;
  3) un utilisateur non-administrateur ne peut ni lister, ni accepter, ni
     rejeter une demande (403) -- seul deposer une demande lui est permis ;
  4) un administrateur qui Accepte fait passer le statut a 'acceptee' (et un
     deuxieme Accepter/Rejeter sur la meme demande est refuse, 409) ;
  5) un administrateur qui Rejette fait passer le statut a 'rejetee' ;
  6) une demande inconnue renvoie 404.

Usage : python3 test_validation_reconnexion.py
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import server  # noqa: E402
import licence  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

licence.etat_licence = lambda: {"statut": "active"}

TOKEN_ADMIN = "test-token-validation-admin"
server.SESSIONS[TOKEN_ADMIN] = {"username": "admin-test", "role": "Administrateur", "expires": time.time() + 999999}
HEADERS_ADMIN = {"Authorization": f"Bearer {TOKEN_ADMIN}"}

TOKEN_OPERATEUR = "test-token-validation-operateur"
server.SESSIONS[TOKEN_OPERATEUR] = {"username": "vendeur-test", "role": "Opérateur", "expires": time.time() + 999999}
HEADERS_OPERATEUR = {"Authorization": f"Bearer {TOKEN_OPERATEUR}"}

client = TestClient(server.app)

echecs = 0


def verifier(label, condition):
    global echecs
    print(f"  [{'OK' if condition else 'ECHEC'}] {label}")
    if not condition:
        echecs += 1


def deposer(poste, n, resume="1 produit(s) ajouté(s).", headers=HEADERS_OPERATEUR):
    return client.post("/api/horsligne/demandes-validation", json={
        "poste": poste, "utilisateur": "vendeur-test", "nbOperations": n, "resume": resume,
    }, headers=headers)


print("=== Test 1 : depot d'une demande de validation ===")
notifs_avant = len(client.get("/api/notifications", headers=HEADERS_ADMIN).json())
r = deposer("PC-CAISSE-TEST-1", 3)
verifier("le depot renvoie 200", r.status_code == 200)
data = r.json()
demande_id = data.get("id")
verifier("le statut initial est 'en_attente'", data.get("statut") == "en_attente")
notifs_apres = len(client.get("/api/notifications", headers=HEADERS_ADMIN).json())
verifier("une notification a bien ete creee", notifs_apres == notifs_avant + 1)

print()
print("=== Test 2 : redepot du MEME poste avant traitement -> pas de doublon ===")
liste_avant = client.get("/api/horsligne/demandes-validation?statut=en_attente", headers=HEADERS_ADMIN).json()
n_avant = len([d for d in liste_avant if d["poste"] == "PC-CAISSE-TEST-1"])
r2 = deposer("PC-CAISSE-TEST-1", 5, resume="2 produit(s) ajouté(s), 1 mouvement(s) de stock ajouté(s).")
verifier("le redepot renvoie 200", r2.status_code == 200)
verifier("le redepot reutilise le MEME id (pas une nouvelle ligne)", r2.json().get("id") == demande_id)
notifs_apres2 = len(client.get("/api/notifications", headers=HEADERS_ADMIN).json())
verifier("aucune notification supplementaire n'a ete creee", notifs_apres2 == notifs_apres)
liste_apres = client.get("/api/horsligne/demandes-validation?statut=en_attente", headers=HEADERS_ADMIN).json()
n_apres = len([d for d in liste_apres if d["poste"] == "PC-CAISSE-TEST-1"])
verifier("toujours une seule ligne 'en_attente' pour ce poste", n_apres == 1 == n_avant)

print()
print("=== Test 3 : un non-administrateur ne peut pas gerer les demandes ===")
r3 = client.get("/api/horsligne/demandes-validation", headers=HEADERS_OPERATEUR)
verifier("un Operateur ne peut pas LISTER les demandes (403)", r3.status_code == 403)
r4 = client.post(f"/api/horsligne/demandes-validation/{demande_id}/accepter", headers=HEADERS_OPERATEUR)
verifier("un Operateur ne peut pas ACCEPTER une demande (403)", r4.status_code == 403)
r5 = client.post(f"/api/horsligne/demandes-validation/{demande_id}/rejeter", headers=HEADERS_OPERATEUR)
verifier("un Operateur ne peut pas REJETER une demande (403)", r5.status_code == 403)

print()
print("=== Test 4 : un administrateur accepte une demande ===")
r6 = client.post(f"/api/horsligne/demandes-validation/{demande_id}/accepter", headers=HEADERS_ADMIN)
verifier("l'acceptation renvoie 200", r6.status_code == 200)
statut = client.get(f"/api/horsligne/demandes-validation/{demande_id}", headers=HEADERS_ADMIN).json()
verifier("le statut est bien passe a 'acceptee'", statut.get("statut") == "acceptee")
r7 = client.post(f"/api/horsligne/demandes-validation/{demande_id}/accepter", headers=HEADERS_ADMIN)
verifier("accepter une deuxieme fois la meme demande est refuse (409)", r7.status_code == 409)

print()
print("=== Test 5 : un administrateur rejette une demande (poste different) ===")
r8 = deposer("PC-BUREAU-TEST-2", 2, headers=HEADERS_OPERATEUR)
demande_id_2 = r8.json()["id"]
r9 = client.post(f"/api/horsligne/demandes-validation/{demande_id_2}/rejeter", headers=HEADERS_ADMIN)
verifier("le rejet renvoie 200", r9.status_code == 200)
statut2 = client.get(f"/api/horsligne/demandes-validation/{demande_id_2}", headers=HEADERS_ADMIN).json()
verifier("le statut est bien passe a 'rejetee'", statut2.get("statut") == "rejetee")

print()
print("=== Test 6 : demande inconnue -> 404 ===")
r10 = client.get("/api/horsligne/demandes-validation/999999", headers=HEADERS_ADMIN)
verifier("une demande inexistante renvoie 404", r10.status_code == 404)

print()
print("=== Test 7 : /api/horsligne/etat reste inchange sur un Poste Serveur ===")
etat = client.get("/api/horsligne/etat", headers=HEADERS_ADMIN).json()
verifier("etat.actif est False (MODE != 'client_local' en test)", etat.get("actif") is False)

print()
if echecs:
    print(f"RESULTAT GLOBAL : {echecs} verification(s) en echec.")
    sys.exit(1)
else:
    print("RESULTAT GLOBAL : toutes les verifications sont passees.")
    sys.exit(0)
