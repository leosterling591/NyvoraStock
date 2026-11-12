"""
Test de non-regression — NyvoraStock
=========================================================
Verifie la protection par CLE D'IDEMPOTENCE (voir idempotence_rejeu_horsligne
dans server.py, et sync_outbox.cleIdempotence / sync_idempotence dans db.py),
qui complete le correctif de la section 9 de SYNCHRONISATION_HORS_LIGNE.md.

Scenario reproduit : un Poste Client rejoue une ecriture de sa file d'attente
hors-ligne (POST /api/mouvements) ; le Serveur la recoit et l'execute AVEC
SUCCES, mais la REPONSE se perd en route (coupure reseau juste apres).
Le Poste Client, ne sachant pas si ca a marche, retente EXACTEMENT la meme
requete. Sans protection, ceci cree un DEUXIEME mouvement de stock identique
(double comptage du stock) : /api/mouvements n'a, a la difference de
/api/produits (doublon detecte par nom), AUCUNE protection metier contre une
resoumission exacte.

Ce test verifie :
  1. SANS cle d'idempotence (Idempotency-Key absente) : le comportement
     historique est bien reproduit -- deux requetes identiques creent bien
     DEUX mouvements (confirme que le risque est reel, pas theorique).
  2. AVEC cle d'idempotence (meme cle sur les deux requetes, simulant un rejeu
     apres perte de reponse) : un SEUL mouvement est cree ; la deuxieme
     requete recoit une reponse strictement identique a la premiere (memes
     champs), sans jamais re-executer l'ecriture.

Usage : python3 test_correctif_doublons_donnees_idempotence.py
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import server  # noqa: E402
import db  # noqa: E402
import licence  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

licence.etat_licence = lambda: {"statut": "active"}
TOKEN = "test-token-idempotence"
server.SESSIONS[TOKEN] = {"username": "testeur", "role": "Administrateur", "expires": time.time() + 999999}
HEADERS = {"Authorization": f"Bearer {TOKEN}"}
client = TestClient(server.app)

echecs = 0


def verifier(label, condition):
    global echecs
    print(f"  [{'OK' if condition else 'ECHEC'}] {label}")
    if not condition:
        echecs += 1


def creer_produit_test(nom, quantite=100):
    r = client.post("/api/produits", headers=HEADERS, json={
        "nom": nom, "categorie": "Test", "quantite": quantite,
        "prixAchat": 100, "prixVente": 150, "quantiteMin": 0, "quantiteMax": 1000,
    })
    assert r.status_code == 200, r.text
    return r.json()["id"]


def nb_mouvements(produit_id):
    items = client.get("/api/mouvements", headers=HEADERS, params={"limit": 2000}).json()["items"]
    return sum(1 for m in items if m["produitId"] == produit_id)


produit_a_id = None
produit_b_id = None

try:
    print("=== Test 1 : SANS cle d'idempotence, un rejeu cree bien un doublon (risque confirme) ===")
    produit_a_id = creer_produit_test("Produit test idempotence A")
    avant = nb_mouvements(produit_a_id)
    corps = {"type": "ENTREE", "produitId": produit_a_id, "quantite": 5, "fournisseur": "Fournisseur X"}
    r1 = client.post("/api/mouvements", headers=HEADERS, json=corps)
    r2 = client.post("/api/mouvements", headers=HEADERS, json=corps)  # meme requete, rejouee "a l'ancienne"
    verifier("les deux requetes reussissent (200)", r1.status_code == 200 and r2.status_code == 200)
    verifier(
        "SANS protection, 2 mouvements distincts sont bien crees (le risque est reel)",
        nb_mouvements(produit_a_id) - avant == 2,
    )
    verifier(
        "les deux mouvements ont des id DIFFERENTS (deux ecritures distinctes, pas un cache)",
        r1.json()["mouvement"]["id"] != r2.json()["mouvement"]["id"],
    )

    print()
    print("=== Test 2 : AVEC cle d'idempotence, le rejeu ne cree qu'UN SEUL mouvement ===")
    produit_b_id = creer_produit_test("Produit test idempotence B")
    avant = nb_mouvements(produit_b_id)
    corps_b = {"type": "ENTREE", "produitId": produit_b_id, "quantite": 7, "fournisseur": "Fournisseur Y"}
    entetes_idem = dict(HEADERS, **{"Idempotency-Key": "test-cle-rejeu-abc123"})
    r1 = client.post("/api/mouvements", headers=entetes_idem, json=corps_b)
    r2 = client.post("/api/mouvements", headers=entetes_idem, json=corps_b)  # simule le rejeu apres reponse perdue
    verifier("les deux requetes reussissent (200)", r1.status_code == 200 and r2.status_code == 200)
    verifier(
        "AVEC protection, un SEUL mouvement est cree (pas de doublon de donnee)",
        nb_mouvements(produit_b_id) - avant == 1,
    )
    verifier(
        "la deuxieme reponse est la reponse MEMORISEE de la premiere (meme id, jamais re-execute)",
        r1.json() == r2.json(),
    )

    # Une TROISIEME requete avec une cle DIFFERENTE doit, elle, creer un
    # NOUVEAU mouvement normalement (la protection ne bloque que la MEME
    # cle, jamais les ecritures suivantes -- comportement normal intact).
    entetes_autre_cle = dict(HEADERS, **{"Idempotency-Key": "test-cle-rejeu-DIFFERENTE"})
    r3 = client.post("/api/mouvements", headers=entetes_autre_cle, json=corps_b)
    verifier(
        "une cle DIFFERENTE cree normalement un nouveau mouvement (pas de sur-blocage)",
        nb_mouvements(produit_b_id) - avant == 2 and r3.json()["mouvement"]["id"] != r1.json()["mouvement"]["id"],
    )

finally:
    # Nettoyage best-effort des donnees de test.
    for pid in (produit_a_id, produit_b_id):
        if pid is not None:
            try:
                client.delete(f"/api/produits/{pid}", headers=HEADERS)
            except Exception:
                pass
    try:
        with db.transaction() as c:
            c.execute("DELETE FROM sync_idempotence WHERE cle LIKE 'test-cle-rejeu-%'")
    except Exception:
        pass
    server.SESSIONS.pop(TOKEN, None)

print()
if echecs:
    print(f"RESULTAT GLOBAL : {echecs} verification(s) en echec.")
    sys.exit(1)
else:
    print("RESULTAT GLOBAL : toutes les verifications sont passees.")
    sys.exit(0)
