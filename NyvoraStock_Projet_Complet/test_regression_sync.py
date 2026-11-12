"""
Test de non-regression — NyvoraStock (Part A/B, item 9)
=========================================================
Verifie, contre une VRAIE instance de l'application (le code reel de
server.py/db.py, pas une simulation), que :

  1) creer un produit via l'API fait immediatement grimper de 1 le total
     vu a la fois par le "dashboard" (state.produits.length cote frontend,
     ici verifie via GET /api/produits) et par la Gestion des produits
     (meme source : la longueur du tableau renvoye par /api/produits) ;
  2) le supprimer fait redescendre ce total du meme nombre aux deux
     endroits ;
  3) ce comportement reste vrai MEME SOUS LA CONDITION DE COURSE de la
     Part A : deux creations concurrentes (comme secretaire+admin en
     meme temps) ne se perdent pas, et le total refonctionne au comptage
     exact apres coup.

Comme le frontend calcule tableau de bord ET gestion des produits a partir
du MEME tableau renvoye par /api/produits (voir audit Part B, item 7 :
state.produits.length pour les deux, /api/dashboard n'est pas utilise),
verifier ce tableau suffit a couvrir les deux ecrans a la fois.

Usage : python3 test_regression_sync.py
"""
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import server  # noqa: E402
import licence  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

licence.etat_licence = lambda: {"statut": "active"}
TOKEN = "test-token-regression"
server.SESSIONS[TOKEN] = {"username": "testeur", "role": "Administrateur", "expires": time.time() + 999999}
HEADERS = {"Authorization": f"Bearer {TOKEN}"}
client = TestClient(server.app)

echecs = 0


def verifier(label, condition):
    global echecs
    print(f"  [{'OK' if condition else 'ECHEC'}] {label}")
    if not condition:
        echecs += 1


def total_produits():
    # Meme source que le frontend pour le dashboard ET la Gestion des
    # produits (state.produits.length dans les deux cas) : la longueur
    # du tableau /api/produits.
    return len(client.get("/api/produits", headers=HEADERS).json())


print("=== Test 1 : creation puis suppression simple ===")
avant = total_produits()
r = client.post("/api/produits", json={
    "nom": "Produit Regression 1", "categorie": "Test", "quantite": 1,
    "prixAchat": 1, "prixVente": 2, "quantiteMin": 0, "quantiteMax": 100,
    "fournisseur": "", "forcer": False,
}, headers=HEADERS)
produit_id = r.json()["id"]
apres_ajout = total_produits()
verifier(f"total apres ajout = avant+1 ({avant} -> {apres_ajout})", apres_ajout == avant + 1)

client.delete(f"/api/produits/{produit_id}", headers=HEADERS)
apres_suppr = total_produits()
verifier(f"total apres suppression = valeur initiale ({apres_suppr} == {avant})", apres_suppr == avant)

print()
print("=== Test 2 : deux creations concurrentes (scenario secretaire+admin) ===")
avant2 = total_produits()
resultats = {}


def creer(nom, cle):
    r = client.post("/api/produits", json={
        "nom": nom, "categorie": "Test", "quantite": 1,
        "prixAchat": 1, "prixVente": 2, "quantiteMin": 0, "quantiteMax": 100,
        "fournisseur": "", "forcer": False,
    }, headers=HEADERS)
    resultats[cle] = r.json()


t1 = threading.Thread(target=creer, args=("Produit Regression Concurrent A", "A"))
t2 = threading.Thread(target=creer, args=("Produit Regression Concurrent B", "B"))
t1.start()
t2.start()
t1.join()
t2.join()

apres_concurrent = total_produits()
verifier(
    f"total apres 2 creations concurrentes = avant+2 ({avant2} -> {apres_concurrent})",
    apres_concurrent == avant2 + 2,
)
verifier(
    "les deux produits ont bien des id distincts (pas de collision d'id)",
    resultats["A"]["id"] != resultats["B"]["id"],
)
noms_actuels = {p["nom"] for p in client.get("/api/produits", headers=HEADERS).json()}
verifier(
    "les deux produits concurrents sont bien tous les deux presents (pas de perte de mise a jour)",
    "Produit Regression Concurrent A" in noms_actuels and "Produit Regression Concurrent B" in noms_actuels,
)

client.delete(f"/api/produits/{resultats['A']['id']}", headers=HEADERS)
client.delete(f"/api/produits/{resultats['B']['id']}", headers=HEADERS)
apres_nettoyage = total_produits()
verifier(f"total revenu a la valeur initiale apres nettoyage ({apres_nettoyage} == {avant2})", apres_nettoyage == avant2)

print()
if echecs:
    print(f"RESULTAT GLOBAL : {echecs} verification(s) en echec.")
    sys.exit(1)
else:
    print("RESULTAT GLOBAL : toutes les verifications sont passees.")
    sys.exit(0)
