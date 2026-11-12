"""Banc d'essai reseau NyvoraStock : simule un Poste Serveur + un Poste Client
sur la meme machine (deux dossiers data/ distincts, deux ports distincts) et
verifie l'interconnexion, le mode hors-ligne et la resynchronisation.

Usage : python test_reseau_2_postes.py
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

SRC = Path(__file__).resolve().parent
BANC = Path(os.environ.get("TEMP", "/tmp")) / "nyvora_banc_reseau"
DOSSIER_SERVEUR = BANC / "poste_serveur"
DOSSIER_CLIENT = BANC / "poste_client"
DOSSIER_CLIENT2 = BANC / "poste_client_2"
PORT_SERVEUR = 8100
PORT_CLIENT = 8101
PORT_CLIENT2 = 8102
# Fichiers a la racine. Depuis le decoupage, l'essentiel du serveur vit dans le
# paquet app/ et l'interface dans assets/ : voir DOSSIERS ci-dessous.
FICHIERS = ["server.py", "db.py", "licence.py", "secret_store.py",
            "frontend.html", "reconciliation_produits.py"]
# Arborescences a recopier telles quelles sur chaque poste du banc d'essai.
DOSSIERS = ["app", "assets"]

ok_total, ko_total = 0, 0


def verif(condition, message):
    global ok_total, ko_total
    if condition:
        ok_total += 1
        print(f"  [OK] {message}")
    else:
        ko_total += 1
        print(f"  [ECHEC] {message}")
    return bool(condition)


def http(methode, base, chemin, corps=None, jeton=None, timeout=12):
    url = f"http://127.0.0.1:{base}{chemin}"
    data = json.dumps(corps).encode() if corps is not None else None
    req = urllib.request.Request(url, data=data, method=methode)
    req.add_header("Content-Type", "application/json")
    if jeton:
        req.add_header("Authorization", f"Bearer {jeton}")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            brut = r.read()
            try:
                return r.status, json.loads(brut)
            except Exception:
                return r.status, brut
    except urllib.error.HTTPError as e:
        brut = e.read()
        try:
            return e.code, json.loads(brut)
        except Exception:
            return e.code, brut
    except Exception as e:
        return 0, {"erreur": str(e)}


def attendre(port, timeout=45):
    debut = time.time()
    while time.time() - debut < timeout:
        code, _ = http("GET", port, "/api/health", timeout=2)
        if code == 200:
            return True
        time.sleep(0.4)
    return False


def preparer():
    if BANC.exists():
        shutil.rmtree(BANC, ignore_errors=True)
    for d in (DOSSIER_SERVEUR, DOSSIER_CLIENT, DOSSIER_CLIENT2):
        d.mkdir(parents=True, exist_ok=True)
        for f in FICHIERS:
            shutil.copy2(SRC / f, d / f)
        for nom in DOSSIERS:
            shutil.copytree(
                SRC / nom, d / nom,
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
            )
        # Le secret de licence n'est pas dans le code source : sans lui, les
        # postes du banc d'essai refuseraient toute licence.
        secrets_src = SRC / "data" / "secrets.env"
        if secrets_src.exists():
            (d / "data").mkdir(exist_ok=True)
            shutil.copy2(secrets_src, d / "data" / "secrets.env")


def lancer(dossier, port, mode=None, distant=None):
    env = dict(os.environ)
    env["PORT"] = str(port)
    env["NYVORA_STOCK_HOST"] = "127.0.0.1"
    env["PYTHONIOENCODING"] = "utf-8"
    env.pop("NYVORA_MODE", None)
    env.pop("NYVORA_SERVEUR_DISTANT", None)
    if mode:
        env["NYVORA_MODE"] = mode
    if distant:
        env["NYVORA_SERVEUR_DISTANT"] = distant
    return subprocess.Popen(
        [sys.executable, "server.py"], cwd=str(dossier), env=env,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def arreter(p):
    if p and p.poll() is None:
        p.terminate()
        try:
            p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            p.kill()


def generer_cle():
    sys.path.insert(0, str(SRC))
    import licence
    res = licence.generer_cle(jours=30, illimitee=False)
    return res if isinstance(res, str) else res.get("cle")


def main():
    srv = cli = cli2 = None
    try:
        print("\n=== Preparation : deux installations independantes ===")
        preparer()
        verif((DOSSIER_SERVEUR / "server.py").exists(), "poste Serveur installe")
        verif((DOSSIER_CLIENT / "server.py").exists(), "poste Client installe")

        print("\n=== Demarrage du Poste Serveur ===")
        srv = lancer(DOSSIER_SERVEUR, PORT_SERVEUR)
        if not verif(attendre(PORT_SERVEUR), f"Poste Serveur repond sur :{PORT_SERVEUR}"):
            return

        cle = generer_cle()
        code, rep = http("POST", PORT_SERVEUR, "/api/licence/activer", {"cle": cle})
        verif(code == 200, f"licence activee sur le Poste Serveur ({code} {str(rep)[:80]})")

        print("\n=== Demarrage du Poste Client (pointe vers le Serveur) ===")
        cli = lancer(DOSSIER_CLIENT, PORT_CLIENT, mode="client_local",
                     distant=f"127.0.0.1:{PORT_SERVEUR}")
        if not verif(attendre(PORT_CLIENT), f"Poste Client repond sur :{PORT_CLIENT}"):
            return

        code, etat = http("GET", PORT_CLIENT, "/api/horsligne/etat")
        verif(code == 401, "l'etat hors-ligne exige bien une session (securite)")

        print("\n=== 1. Connexion depuis le Poste Client (doit etre relayee au Serveur) ===")
        code, rep = http("POST", PORT_CLIENT, "/api/auth/login",
                         {"username": "admin", "password": "admin123"})
        verif(code == 200 and "token" in rep, f"connexion via le Poste Client ({code})")
        jeton_c = rep.get("token")

        code, etat = http("GET", PORT_CLIENT, "/api/horsligne/etat", jeton=jeton_c)
        verif(code == 200 and etat.get("actif") is True, f"Poste Client en mode client_local ({etat})")
        verif(etat.get("enLigne") is True, "Poste Client se declare EN LIGNE")

        code, rep = http("POST", PORT_SERVEUR, "/api/auth/login",
                         {"username": "admin", "password": "admin123"})
        verif(code == 200, f"connexion directe sur le Poste Serveur ({code})")
        jeton_s = rep.get("token")

        print("\n=== 2. Ecriture sur le Poste Client -> visible sur le Poste Serveur ===")
        produit = {"nom": "PRODUIT-DEPUIS-CLIENT", "categorie": "", "quantite": 7,
                   "prixAchat": 1000, "prixVente": 1500, "quantiteMin": 2, "quantiteMax": 50}
        code, rep = http("POST", PORT_CLIENT, "/api/produits", produit, jeton_c)
        verif(code == 200, f"creation d'un produit depuis le Poste Client ({code} {str(rep)[:80]})")

        code, liste_s = http("GET", PORT_SERVEUR, "/api/produits", jeton=jeton_s)
        noms_s = [p["nom"] for p in liste_s] if isinstance(liste_s, list) else []
        verif("PRODUIT-DEPUIS-CLIENT" in noms_s, "le produit cree sur le Client est bien dans la base du Serveur")

        print("\n=== 3. Ecriture sur le Poste Serveur -> visible sur le Poste Client ===")
        produit2 = {"nom": "PRODUIT-DEPUIS-SERVEUR", "categorie": "", "quantite": 3,
                    "prixAchat": 500, "prixVente": 900, "quantiteMin": 1, "quantiteMax": 20}
        code, rep = http("POST", PORT_SERVEUR, "/api/produits", produit2, jeton_s)
        verif(code == 200, f"creation d'un produit depuis le Poste Serveur ({code})")

        code, liste_c = http("GET", PORT_CLIENT, "/api/produits", jeton=jeton_c)
        noms_c = [p["nom"] for p in liste_c] if isinstance(liste_c, list) else []
        verif("PRODUIT-DEPUIS-SERVEUR" in noms_c, "le Poste Client voit le produit cree sur le Serveur")
        verif(len(noms_c) == len(noms_s) + 1, "les deux postes affichent le meme catalogue (temps reel)")

        print("\n=== 4. Mouvement de stock depuis le Poste Client ===")
        pid = next((p["id"] for p in liste_c if p["nom"] == "PRODUIT-DEPUIS-SERVEUR"), None)
        code, rep = http("POST", PORT_CLIENT, "/api/mouvements",
                         {"type": "ENTREE", "produitId": pid, "quantite": 5,
                          "fournisseur": "Test", "coutTotal": 2500, "motif": ""}, jeton_c)
        verif(code == 200, f"entree de stock enregistree via le Client ({code} {str(rep)[:80]})")
        code, liste_s = http("GET", PORT_SERVEUR, "/api/produits", jeton=jeton_s)
        q = next((p["quantite"] for p in liste_s if p["nom"] == "PRODUIT-DEPUIS-SERVEUR"), None)
        verif(q == 8, f"le stock du Serveur reflete l'entree faite sur le Client (attendu 8, obtenu {q})")

        print("\n=== 5. Miroir local : l'historique est-il recopie sur le Client ? ===")
        code, hist = http("GET", PORT_CLIENT, "/api/mouvements?limit=50", jeton=jeton_c)
        verif(code == 200 and hist.get("total", 0) >= 1, f"historique lisible en ligne ({str(hist)[:60]})")

        print("\n=== 6. Coupure du Poste Serveur : le Client continue-t-il ? ===")
        arreter(srv)
        srv = None
        time.sleep(2.0)

        code, liste_c = http("GET", PORT_CLIENT, "/api/produits", jeton=jeton_c)
        noms_hl = [p["nom"] for p in liste_c] if isinstance(liste_c, list) else []
        verif(code == 200, f"lecture des produits toujours possible hors-ligne ({code})")
        verif("PRODUIT-DEPUIS-SERVEUR" in noms_hl and "PRODUIT-DEPUIS-CLIENT" in noms_hl,
              f"le catalogue local contient bien les 2 produits hors-ligne ({noms_hl})")

        code, hist_hl = http("GET", PORT_CLIENT, "/api/mouvements?limit=50", jeton=jeton_c)
        total_hl = hist_hl.get("total", 0) if isinstance(hist_hl, dict) else 0
        verif(total_hl >= 1, f"historique des mouvements toujours consultable hors-ligne (total={total_hl})")

        code, etat = http("GET", PORT_CLIENT, "/api/horsligne/etat", jeton=jeton_c)
        verif(etat.get("enLigne") is False, f"le Client se declare HORS-LIGNE ({etat.get('enLigne')})")

        print("\n=== 7. Ecriture hors-ligne : mise en file d'attente ===")
        code, rep = http("POST", PORT_CLIENT, "/api/produits",
                         {"nom": "PRODUIT-HORS-LIGNE", "categorie": "", "quantite": 4,
                          "prixAchat": 200, "prixVente": 400, "quantiteMin": 1, "quantiteMax": 10},
                         jeton_c)
        verif(code == 200, f"creation acceptee hors-ligne ({code} {str(rep)[:80]})")
        code, etat = http("GET", PORT_CLIENT, "/api/horsligne/etat", jeton=jeton_c)
        verif(etat.get("enAttente", 0) >= 1, f"l'operation est en file d'attente (enAttente={etat.get('enAttente')})")

        print("\n=== 8. Action reservee au Serveur : correctement refusee hors-ligne ===")
        code, rep = http("POST", PORT_CLIENT, "/api/comptes",
                         {"username": "test2", "password": "motdepasse123", "role": "Operateur"}, jeton_c)
        verif(code == 503, f"creation de compte refusee hors-ligne avec un message clair ({code} {str(rep)[:90]})")

        print("\n=== 9. Retour du Poste Serveur : resynchronisation ===")
        srv = lancer(DOSSIER_SERVEUR, PORT_SERVEUR)
        verif(attendre(PORT_SERVEUR), "Poste Serveur redemarre")

        demande = None
        for _ in range(40):
            time.sleep(1.0)
            code, etat = http("GET", PORT_CLIENT, "/api/horsligne/etat", jeton=jeton_c)
            if isinstance(etat, dict) and etat.get("enLigne"):
                break
        verif(etat.get("enLigne") is True, f"le Client detecte le retour du Serveur ({etat.get('enLigne')})")

        code, rep = http("POST", PORT_SERVEUR, "/api/auth/login",
                         {"username": "admin", "password": "admin123"})
        jeton_s = rep.get("token")
        for _ in range(30):
            code, demandes = http("GET", PORT_SERVEUR, "/api/horsligne/demandes-validation?statut=en_attente",
                                  jeton=jeton_s)
            if isinstance(demandes, list) and demandes:
                demande = demandes[0]
                break
            time.sleep(1.0)
        verif(demande is not None, f"une demande de validation attend l'administrateur sur le Serveur ({str(demandes)[:90]})")

        if demande:
            code, rep = http("POST", PORT_SERVEUR,
                             f"/api/horsligne/demandes-validation/{demande['pk']}/accepter", {}, jeton_s)
            verif(code == 200, f"l'administrateur accepte la synchronisation ({code} {str(rep)[:80]})")

            rejoue = False
            for _ in range(40):
                time.sleep(1.0)
                code, liste_s = http("GET", PORT_SERVEUR, "/api/produits", jeton=jeton_s)
                if isinstance(liste_s, list) and any(p["nom"] == "PRODUIT-HORS-LIGNE" for p in liste_s):
                    rejoue = True
                    break
            verif(rejoue, "le produit cree hors-ligne est bien remonte dans la base du Serveur")

            code, etat = http("GET", PORT_CLIENT, "/api/horsligne/etat", jeton=jeton_c)
            verif(etat.get("enAttente", 99) == 0, f"la file d'attente est videe (enAttente={etat.get('enAttente')})")
            verif(etat.get("conflits", 99) == 0, f"aucun conflit residuel (conflits={etat.get('conflits')})")

        print("\n=== 10. Pas de doublon apres resynchronisation ===")
        code, liste_s = http("GET", PORT_SERVEUR, "/api/produits", jeton=jeton_s)
        noms = [p["nom"] for p in liste_s] if isinstance(liste_s, list) else []
        for n in ("PRODUIT-DEPUIS-CLIENT", "PRODUIT-DEPUIS-SERVEUR", "PRODUIT-HORS-LIGNE"):
            verif(noms.count(n) == 1, f"'{n}' present exactement une fois ({noms.count(n)})")

        print("\n=== 11. Troisieme poste : 2 Clients + 1 Serveur en meme temps ===")
        cli2 = lancer(DOSSIER_CLIENT2, PORT_CLIENT2, mode="client_local",
                      distant=f"127.0.0.1:{PORT_SERVEUR}")
        if verif(attendre(PORT_CLIENT2), f"Poste Client 2 repond sur :{PORT_CLIENT2}"):
            code, rep = http("POST", PORT_CLIENT2, "/api/auth/login",
                             {"username": "admin", "password": "admin123"})
            verif(code == 200, f"connexion sur le Poste Client 2 ({code})")
            jeton_c2 = rep.get("token")

            code, liste_c2 = http("GET", PORT_CLIENT2, "/api/produits", jeton=jeton_c2)
            noms_c2 = [p["nom"] for p in liste_c2] if isinstance(liste_c2, list) else []
            verif(sorted(noms_c2) == sorted(noms),
                  f"le Poste Client 2 voit exactement le meme catalogue que le Serveur ({len(noms_c2)}/{len(noms)})")

            code, rep = http("POST", PORT_CLIENT2, "/api/produits",
                             {"nom": "PRODUIT-DEPUIS-CLIENT-2", "categorie": "", "quantite": 2,
                              "prixAchat": 100, "prixVente": 250, "quantiteMin": 1, "quantiteMax": 10},
                             jeton_c2)
            verif(code == 200, f"creation d'un produit depuis le Poste Client 2 ({code})")

            code, liste_c1 = http("GET", PORT_CLIENT, "/api/produits", jeton=jeton_c)
            noms_c1 = [p["nom"] for p in liste_c1] if isinstance(liste_c1, list) else []
            verif("PRODUIT-DEPUIS-CLIENT-2" in noms_c1,
                  "le Poste Client 1 voit immediatement le produit cree sur le Poste Client 2")

            print("\n=== 12. Ecritures simultanees depuis les 2 Postes Client ===")
            for i in range(4):
                http("POST", PORT_CLIENT, "/api/produits",
                     {"nom": f"CONCURRENT-C1-{i}", "categorie": "", "quantite": 1,
                      "prixAchat": 10, "prixVente": 20, "quantiteMin": 1, "quantiteMax": 5}, jeton_c)
                http("POST", PORT_CLIENT2, "/api/produits",
                     {"nom": f"CONCURRENT-C2-{i}", "categorie": "", "quantite": 1,
                      "prixAchat": 10, "prixVente": 20, "quantiteMin": 1, "quantiteMax": 5}, jeton_c2)

            code, liste_s = http("GET", PORT_SERVEUR, "/api/produits", jeton=jeton_s)
            noms_f = [p["nom"] for p in liste_s] if isinstance(liste_s, list) else []
            ids_f = [p["id"] for p in liste_s] if isinstance(liste_s, list) else []
            attendus = [f"CONCURRENT-C1-{i}" for i in range(4)] + [f"CONCURRENT-C2-{i}" for i in range(4)]
            manquants = [n for n in attendus if n not in noms_f]
            verif(not manquants, f"les 8 ecritures concurrentes sont toutes arrivees (manquants: {manquants})")
            verif(len(ids_f) == len(set(ids_f)), "aucun identifiant de produit en double sur le Serveur")
            verif(len(noms_f) == len(set(noms_f)), "aucun produit duplique sur le Serveur")

    finally:
        arreter(srv)
        arreter(cli)
        arreter(cli2)
        print("\n" + "=" * 60)
        print(f"  RESULTAT : {ok_total} verification(s) OK, {ko_total} echec(s)")
        print("=" * 60)


if __name__ == "__main__":
    main()
