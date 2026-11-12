"""Gestion des comptes > Postes connectes au serveur : chaque machine qui
contacte le Poste Serveur apparait avec son adresse IP (voir app/services/postes.py)."""

import uuid
from urllib.parse import quote

from fastapi.testclient import TestClient

import licence
from app import core
from app.main import app
from app.services import postes

NAVIGATEUR = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0 Safari/537.36 Edg/129.0"


def _poste(liste, ip, type_):
    return next(p for p in liste["postes"] if p["ip"] == ip and p["type"] == type_)


def _cartes(liste, nom):
    return [p for p in liste["postes"] if p["nom"] == nom]


def _empreinte():
    return "%s-%s" % (uuid.uuid4().hex[:4].upper(), uuid.uuid4().hex[:4].upper())


def poste_licencie(ip, nom, empreinte=None, **entetes):
    """Poste client avec SA propre cle de licence (une cle par ordinateur)."""
    empreinte = empreinte or _empreinte()
    return TestClient(app, client=(ip, 51000), headers={
        "X-Nyvora-Poste": quote(nom, safe=""), "X-Nyvora-Type": "client",
        "X-Nyvora-Licence": licence.generer_cle(jours=30, empreinte=empreinte), "X-Nyvora-Empreinte": empreinte, **entetes})


def test_le_poste_serveur_est_toujours_liste_en_premier(client):
    liste = client.get("/api/postes").json()

    assert liste["disponible"] is True
    serveur = liste["postes"][0]
    assert serveur["type"] == "serveur" and serveur["enLigne"] is True
    assert serveur["ip"] == liste["serveur"]["ip"]
    assert liste["serveur"]["adresse"].startswith(serveur["ip"] + ":")


def test_un_poste_client_apparait_avec_son_nom_son_ip_et_son_utilisateur(client):
    nom = "PC-CAISSE-Été-%s" % uuid.uuid4().hex[:4]
    jeton = "jeton-caisse-%s" % uuid.uuid4().hex[:6]
    core.SESSIONS[jeton] = {"username": "caissier", "role": "Opérateur", "expires": 4_102_444_800}
    poste_client = poste_licencie("192.168.1.31", nom)
    try:
        assert poste_client.get("/api/health").status_code == 200
        assert poste_client.get("/api/sync/etat", headers={"Authorization": "Bearer " + jeton}).status_code == 200

        poste = _poste(client.get("/api/postes").json(), "192.168.1.31", "client")
        assert poste["nom"] == nom
        assert poste["enLigne"] is True
        assert poste["estVous"] is False
        assert poste["utilisateurs"] == [{"username": "caissier", "role": "Opérateur"}]
        assert poste["licence"]["statut"] == "active" and poste["licence"]["joursRestants"] == 30

        # Deconnexion : la machine reste en ligne, mais plus personne n'y a de session.
        assert poste_client.post("/api/auth/logout", headers={"Authorization": "Bearer " + jeton}).status_code == 200
        poste = _poste(client.get("/api/postes").json(), "192.168.1.31", "client")
        assert poste["utilisateurs"] == []
        assert poste["dernierUtilisateur"]["username"] == "caissier"
    finally:
        core.SESSIONS.pop(jeton, None)


def test_un_navigateur_est_liste_mais_refuse_et_l_administrateur_se_reconnait(client):
    navigateur = TestClient(app, client=("192.168.1.32", 52000),
                            headers={"User-Agent": NAVIGATEUR, "Authorization": client.headers["Authorization"]})
    assert navigateur.get("/api/licence/etat").status_code == 200
    refus = navigateur.get("/api/postes")
    assert refus.status_code == 402 and refus.json()["code"] == "LICENCE_POSTE_NAVIGATEUR"

    admin_sur_un_poste = poste_licencie("192.168.1.35", "PC-DIRECTION", Authorization=client.headers["Authorization"])
    liste = admin_sur_un_poste.get("/api/postes").json()

    poste = _poste(liste, "192.168.1.32", "navigateur")
    assert poste["navigateur"] == "Edge · Windows"
    assert _poste(liste, "192.168.1.35", "client")["estVous"] is True


def test_un_poste_inactif_passe_hors_ligne(client):
    TestClient(app, client=("192.168.1.33", 53000)).get("/api/health")
    fiche = next(f for f in postes._POSTES.values() if f["ip"] == "192.168.1.33")
    fiche["derniereActivite"] -= postes.DELAI_EN_LIGNE_SECONDES + 5

    poste = _poste(client.get("/api/postes").json(), "192.168.1.33", "client")

    assert poste["enLigne"] is False
    assert poste["inactifDepuisSecondes"] > postes.DELAI_EN_LIGNE_SECONDES


def test_nom_annonce_nettoye_et_borne(client):
    TestClient(app, client=("192.168.1.34", 54000),
               headers={"X-Nyvora-Poste": quote("PC\n<b>" + "x" * 200, safe="")}).get("/api/health")

    poste = _poste(client.get("/api/postes").json(), "192.168.1.34", "client")

    assert "\n" not in poste["nom"] and len(poste["nom"]) == 64


def test_liste_reservee_aux_administrateurs(client):
    jeton = "jeton-operateur-%s" % uuid.uuid4().hex[:6]
    core.SESSIONS[jeton] = {"username": "operateur", "role": "Opérateur", "expires": 4_102_444_800}
    try:
        assert client.get("/api/postes", headers={"Authorization": "Bearer " + jeton}).status_code == 403
        assert client.get("/api/postes", headers={"Authorization": ""}).status_code == 401
    finally:
        core.SESSIONS.pop(jeton, None)


def test_un_ordinateur_vu_depuis_deux_adresses_n_a_qu_une_carte(client):
    """Bug signale : 2 ordinateurs branches, mais le client apparaissait deux fois
    (11.11.11.56 et 11.11.11.1) dans Gestion des comptes."""
    nom, empreinte = "PC-BOUTIQUE-%s" % uuid.uuid4().hex[:4], _empreinte()
    assert poste_licencie("11.11.11.56", nom, empreinte).get("/api/health").status_code == 200
    assert poste_licencie("11.11.11.1", nom, empreinte).get("/api/health").status_code == 200

    cartes = _cartes(client.get("/api/postes").json(), nom)

    assert len(cartes) == 1
    assert cartes[0]["ip"] == "11.11.11.1", "la derniere adresse utilisee est affichee"
    assert cartes[0]["requetes"] == 2 and cartes[0]["enLigne"] is True


def test_appels_anonymes_et_sans_licence_rattaches_au_meme_ordinateur(client):
    """Le lanceur du Poste Client teste le serveur sans se presenter, puis le poste
    s'annonce par son nom, puis avec l'empreinte de sa licence : une seule carte."""
    nom, ip = "PC-STOCK-%s" % uuid.uuid4().hex[:4], "10.20.30.41"
    TestClient(app, client=(ip, 50100), headers={"User-Agent": "Python-urllib/3.14"}).get("/api/health")
    TestClient(app, client=(ip, 50101), headers={"X-Nyvora-Poste": quote(nom, safe=""), "X-Nyvora-Type": "client"}).get("/api/health")
    poste_licencie(ip, nom).get("/api/auth/connexion-internet")  # route soumise a licence : la cle est enregistree
    TestClient(app, client=(ip, 50102), headers={"User-Agent": "Python-urllib/3.14"}).get("/api/health")

    liste = client.get("/api/postes").json()

    assert [p["nom"] for p in liste["postes"] if p["ip"] == ip] == [nom]
    carte = _cartes(liste, nom)[0]
    assert carte["requetes"] == 4 and carte["licence"]["statut"] == "active"


def test_deux_ordinateurs_gardent_chacun_leur_carte(client):
    """Meme adresse reattribuee a un autre PC, ou deux PC portant le meme nom : jamais fusionnes."""
    suffixe = uuid.uuid4().hex[:4]
    poste_licencie("10.20.30.50", "PC-A-" + suffixe).get("/api/health")
    poste_licencie("10.20.30.50", "PC-B-" + suffixe).get("/api/health")
    homonyme = "PC-HOMONYME-" + suffixe
    poste_licencie("10.20.30.51", homonyme).get("/api/health")
    poste_licencie("10.20.30.52", homonyme).get("/api/health")

    liste = client.get("/api/postes").json()

    assert len(_cartes(liste, "PC-A-" + suffixe)) == len(_cartes(liste, "PC-B-" + suffixe)) == 1
    assert sorted(p["ip"] for p in _cartes(liste, homonyme)) == ["10.20.30.51", "10.20.30.52"]
    assert len({p["id"] for p in liste["postes"]}) == len(liste["postes"])


def test_reinstallation_remplace_l_ancienne_carte_inactive(client):
    nom = "PC-REINSTALLE-%s" % uuid.uuid4().hex[:4]
    ancienne = _empreinte()
    poste_licencie("10.20.30.60", nom, ancienne).get("/api/health")
    postes._POSTES[("client", "empreinte", ancienne)]["derniereActivite"] -= postes.DELAI_EN_LIGNE_SECONDES + 5

    poste_licencie("10.20.30.61", nom).get("/api/health")

    cartes = _cartes(client.get("/api/postes").json(), nom)
    assert len(cartes) == 1 and cartes[0]["ip"] == "10.20.30.61" and cartes[0]["enLigne"] is True


def test_vous_reconnu_meme_apres_changement_d_adresse(client):
    nom, empreinte = "PC-ADMIN-%s" % uuid.uuid4().hex[:4], _empreinte()
    poste_licencie("10.20.30.70", nom, empreinte).get("/api/health")

    liste = poste_licencie("10.20.30.71", nom, empreinte, Authorization=client.headers["Authorization"]).get("/api/postes").json()

    vous = [p for p in liste["postes"] if p["estVous"]]
    assert [(p["nom"], p["ip"]) for p in vous] == [(nom, "10.20.30.71")]
