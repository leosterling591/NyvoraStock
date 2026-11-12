"""Lien Poste Client <-> Poste Serveur sur un reseau instable (Wi-Fi faible, partage de connexion).

  - un ralentissement ou une perte de paquets ne fait plus passer le poste "hors-ligne" :
    il faut un echec confirme (requete deja retentee, ou deux sondes de suite) ;
  - une requete n'est retentee que si c'est sans risque : connexion jamais etablie, lecture,
    ou ecriture munie d'une cle d'idempotence -- jamais une ecriture qui a pu etre executee ;
  - une ecriture partie vers le Serveur puis basculee en local garde la meme cle d'idempotence :
    son rejeu ne peut pas l'appliquer deux fois ;
  - deux envois simultanes de la meme ecriture ne s'executent qu'une fois sur le Serveur ;
  - l'ouverture de session ne telecharge plus le logo et l'en-tete (plusieurs centaines de Ko).
"""

import asyncio
import threading
import uuid

import httpx
import pytest
import requests
from urllib3.exceptions import NewConnectionError

import db
from app import config
from app import main as app_main
from app.services import synchronisation as sync
from conftest import JETON_ADMIN


def _reponse(statut=200, corps=b'{"ok": true}'):
    r = requests.Response()
    r.status_code = statut
    r._content = corps
    r.headers["Content-Type"] = "application/json"
    return r


def _connexion_impossible():
    return requests.exceptions.ConnectionError(
        requests.packages.urllib3.exceptions.MaxRetryError(None, "/", NewConnectionError(None, "refus")))


@pytest.fixture
def lien_neuf(monkeypatch):
    monkeypatch.setitem(sync.ETAT_CONNEXION, "enLigne", True)
    monkeypatch.setattr(sync, "_LIEN", {"dernierSucces": float("-inf"), "sondesEchouees": 0, "derniereSonde": float("-inf")})
    monkeypatch.setattr(sync, "_synchroniser_ou_demander_validation", lambda: None)
    yield sync


class FausseSession:
    def __init__(self, *resultats):
        self.resultats, self.appels = list(resultats), []

    def request(self, methode, url, **options):
        self.appels.append((methode, url, options))
        resultat = self.resultats.pop(0)
        if isinstance(resultat, Exception):
            raise resultat
        return resultat


# ---------------------------------------------------------------------------
# Nouvelles tentatives : seulement quand c'est sans risque
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("erreur, rejouable, retentee", [
    (requests.exceptions.ConnectTimeout(), False, True),        # connexion jamais etablie
    (_connexion_impossible(), False, True),
    (requests.exceptions.ConnectionError("coupee en route"), True, True),   # lecture / cle d'idempotence
    (requests.exceptions.ConnectionError("coupee en route"), False, False),  # ecriture peut-etre executee
    (requests.exceptions.ReadTimeout(), True, False),            # jamais apres un delai de reponse depasse
])
def test_nouvelle_tentative_seulement_sans_risque(monkeypatch, erreur, rejouable, retentee):
    monkeypatch.setattr(sync, "PAUSES_TENTATIVES", (0.0,) * 5)
    session = FausseSession(erreur, _reponse())
    monkeypatch.setattr(sync, "SESSION_PROXY", session)
    if retentee:
        assert sync.envoyer_au_serveur("POST", "http://srv/api/x", rejouable).status_code == 200
        assert len(session.appels) == 2
    else:
        with pytest.raises(requests.RequestException):
            sync.envoyer_au_serveur("POST", "http://srv/api/x", rejouable)
        assert len(session.appels) == 1


def test_une_seule_tentative_si_demande(monkeypatch):
    session = FausseSession(requests.exceptions.ConnectTimeout(), _reponse())
    monkeypatch.setattr(sync, "SESSION_PROXY", session)
    with pytest.raises(requests.RequestException):
        sync.envoyer_au_serveur("GET", "http://srv/api/x", True, sync.DELAI_RETOUR, 1)
    assert len(session.appels) == 1


# ---------------------------------------------------------------------------
# Etat du lien : pas de bascule sur un echec isole
# ---------------------------------------------------------------------------
def test_un_echec_isole_ne_coupe_pas_le_lien(lien_neuf):
    lien_neuf.noter_echec_reseau()
    lien_neuf.noter_echec_reseau()
    assert lien_neuf.ETAT_CONNEXION["enLigne"] is True
    lien_neuf.noter_echange_reussi()
    lien_neuf.noter_echec_reseau()
    lien_neuf.noter_echec_reseau()
    assert lien_neuf.ETAT_CONNEXION["enLigne"] is True, "un succes entre deux echecs remet le compteur a zero"


def test_echecs_repetes_puis_retour(lien_neuf):
    for _ in range(lien_neuf.SONDES_ECHOUEES_AVANT_HORS_LIGNE - 1):
        lien_neuf.noter_echec_reseau()
    assert not lien_neuf.lien_coupe()
    lien_neuf.noter_echec_reseau()
    assert lien_neuf.lien_coupe()
    lien_neuf.noter_echange_reussi()
    assert not lien_neuf.lien_coupe()


def test_micro_coupure_absorbee_par_les_nouvelles_tentatives(monkeypatch):
    monkeypatch.setattr(sync, "PAUSES_TENTATIVES", (0.0,) * 5)
    session = FausseSession(_connexion_impossible(), _connexion_impossible(), _connexion_impossible(), _reponse())
    monkeypatch.setattr(sync, "SESSION_PROXY", session)
    assert sync.envoyer_au_serveur("POST", "http://srv/api/x", False).status_code == 200
    assert len(session.appels) == 4


def test_budget_de_tentatives_borne(monkeypatch):
    monkeypatch.setattr(sync, "PAUSES_TENTATIVES", (0.2,) * 5)
    monkeypatch.setattr(sync, "BUDGET_TENTATIVES", 0.3)
    session = FausseSession(*[requests.exceptions.ConnectTimeout()] * 6)
    monkeypatch.setattr(sync, "SESSION_PROXY", session)
    with pytest.raises(requests.exceptions.ConnectTimeout):
        sync.envoyer_au_serveur("GET", "http://srv/api/x", True)
    assert len(session.appels) == 2, "on s'arrete quand la pause suivante depasserait le budget"


def test_requete_echouee_malgre_sa_seconde_tentative_coupe_le_lien(lien_neuf):
    lien_neuf.noter_serveur_injoignable()
    assert lien_neuf.lien_coupe()


def test_sonde_par_connexion_persistante(lien_neuf, monkeypatch):
    monkeypatch.setattr(sync, "PAUSES_TENTATIVES", (0.0,) * 5)
    session = FausseSession(requests.exceptions.ConnectTimeout(), _reponse())
    monkeypatch.setattr(sync, "SESSION_PROXY", session)
    monkeypatch.setattr(config, "ADRESSE_SERVEUR_DISTANT", "10.0.0.1:8000")
    assert lien_neuf._sonder_serveur() is True, "un paquet perdu a l'etablissement n'est pas une coupure"
    assert session.appels[0][2]["timeout"] == sync.DELAI_SONDE


# ---------------------------------------------------------------------------
# Proxy du Poste Client
# ---------------------------------------------------------------------------
@pytest.fixture
def poste_client(lien_neuf, monkeypatch):
    monkeypatch.setattr(config, "MODE", "client_local")
    monkeypatch.setattr(config, "ADRESSE_SERVEUR_DISTANT", "10.0.0.1:8000")
    monkeypatch.setattr(app_main, "_refus_licence_poste_locale", lambda: None)
    appels = []

    def installer(*resultats):
        restants = list(resultats)

        def faux_envoi(methode, url, rejouable, delai=None, tentatives=2, **options):
            appels.append({"methode": methode, "url": url, "rejouable": rejouable, "tentatives": tentatives,
                           "delai": delai, "entetes": dict(options.get("headers") or {})})
            resultat = restants.pop(0)
            if isinstance(resultat, Exception):
                raise resultat
            return resultat
        monkeypatch.setattr(app_main, "envoyer_au_serveur", faux_envoi)
        return appels
    return installer


def test_ecriture_basculee_en_local_garde_sa_cle_d_idempotence(client, produit, poste_client):
    appels = poste_client(requests.exceptions.ConnectTimeout())
    avant = {o["pk"] for o in db.outbox_lister_en_attente()}

    r = client.post("/api/mouvements", json={"type": "ENTREE", "produitId": produit["id"], "quantite": 1})

    assert r.status_code == 200 and r.headers["X-Nyvora-Source"] == "local"
    cle_envoyee = appels[0]["entetes"]["Idempotency-Key"]
    nouvelles = [o for o in db.outbox_lister_en_attente() if o["pk"] not in avant]
    assert len(nouvelles) == 1 and nouvelles[0]["cleIdempotence"] == cle_envoyee
    assert sync.lien_coupe()
    for o in nouvelles:
        db.outbox_supprimer(o["pk"])


def test_ecriture_transmise_ne_part_pas_en_local(client, produit, poste_client):
    appels = poste_client(_reponse(200, b'{"mouvement": {}, "produit": {}}'))
    avant = db.outbox_compter_en_attente()

    r = client.post("/api/mouvements", json={"type": "ENTREE", "produitId": produit["id"], "quantite": 1})

    assert r.status_code == 200 and r.headers["X-Nyvora-Source"] == "serveur"
    assert appels[0]["rejouable"] is True and appels[0]["tentatives"] is None
    assert db.outbox_compter_en_attente() == avant
    assert not sync.lien_coupe()


def test_lecture_pendant_une_coupure_confirmee_sans_attente_reseau(client, poste_client, monkeypatch):
    appels = poste_client()
    sync.noter_serveur_injoignable()
    sync._REVEIL_SONDE.clear()

    r = client.get("/api/produits")

    assert r.status_code == 200 and r.headers["X-Nyvora-Source"] == "local"
    assert appels == [], "aucune attente reseau pendant une coupure confirmee"
    assert sync._REVEIL_SONDE.is_set(), "la sonde verifie aussitot si le Serveur est revenu"


def test_ecriture_pendant_une_coupure_tente_une_fois_le_serveur(client, produit, poste_client):
    appels = poste_client(_reponse(200, b'{"mouvement": {}, "produit": {}}'))
    sync.noter_serveur_injoignable()

    r = client.post("/api/mouvements", json={"type": "ENTREE", "produitId": produit["id"], "quantite": 1})

    assert r.headers["X-Nyvora-Source"] == "serveur"
    assert appels[0]["tentatives"] == 1
    assert not sync.lien_coupe(), "le Serveur a repondu : le poste repasse en ligne"


def test_envoi_du_code_lent_n_est_pas_une_coupure_du_serveur(client, poste_client):
    """Creation de compte depuis un Poste Client : le Serveur attend le serveur email. Avant, une
    reponse lente (> 20 s) faisait basculer tout le poste hors-ligne ("Serveur injoignable")."""
    appels = poste_client(requests.exceptions.ReadTimeout())

    r = client.post("/api/auth/register/envoyer-code", headers={"Authorization": ""}, json={
        "username": "lent_" + uuid.uuid4().hex[:6], "email": "lent@exemple.com", "password": "MotDePasse-Solide-1"})

    assert r.status_code == 503
    assert r.json()["code"] == "INTERNET_INDISPONIBLE" and not r.json().get("horsLigne")
    assert appels[0]["delai"][1] == sync.DELAI_REPONSE_EMAIL
    assert not sync.lien_coupe(), "le Serveur a bien recu la requete : le poste reste en ligne"


def test_reponse_lente_d_une_route_ordinaire_inchangee(client, poste_client):
    appels = poste_client(requests.exceptions.ReadTimeout())

    r = client.get("/api/categories")

    assert appels[0]["delai"] == sync.DELAI_RESEAU
    assert r.status_code == 200 and r.headers["X-Nyvora-Source"] == "local"
    assert sync.lien_coupe()


def test_attente_des_changements_relayee_sans_couper_le_lien(client, poste_client):
    """L'ecran d'un Poste Client attend les changements du Serveur : cette attente n'est pas une coupure."""
    appels = poste_client(requests.exceptions.ReadTimeout())

    r = client.get("/api/sync/attendre?version=1")

    assert appels[0]["delai"][1] == sync.DELAI_REPONSE_ATTENTE_CHANGEMENT
    assert r.status_code == 504 and r.json()["attente"] is True
    assert not sync.lien_coupe()


# ---------------------------------------------------------------------------
# Cote Serveur : une meme ecriture envoyee deux fois en meme temps
# ---------------------------------------------------------------------------
def test_deux_envois_simultanes_de_la_meme_ecriture_ne_s_executent_qu_une_fois(client, produit):
    cle = uuid.uuid4().hex
    corps = {"type": "ENTREE", "produitId": produit["id"], "quantite": 3}

    async def envoyer_deux_fois():
        transport = httpx.ASGITransport(app=app_main.app, client=("127.0.0.1", 50001))
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
            entetes = {"Authorization": f"Bearer {JETON_ADMIN}", "Idempotency-Key": cle}
            return await asyncio.gather(*[c.post("/api/mouvements", json=corps, headers=entetes) for _ in range(2)])

    def quantite():
        return next(p for p in client.get("/api/produits").json() if p["id"] == produit["id"])["quantite"]

    avant = quantite()
    reponses = asyncio.run(envoyer_deux_fois())
    apres = quantite()

    assert [r.status_code for r in reponses] == [200, 200]
    assert reponses[0].json() == reponses[1].json()
    assert apres == avant + 3, "le stock n'est augmente qu'une fois"


# ---------------------------------------------------------------------------
# Ouverture de session plus legere
# ---------------------------------------------------------------------------
def test_configuration_entreprise_sans_images(client):
    complete = client.get("/api/config/entreprise").json()
    legere = client.get("/api/config/entreprise", params={"images": 0}).json()
    assert "logoDataUrl" in complete and "enteteImageDataUrl" in complete
    assert "logoDataUrl" not in legere and "enteteImageDataUrl" not in legere
    assert {k: v for k, v in complete.items() if k not in ("logoDataUrl", "enteteImageDataUrl")} == legere


def test_file_d_attente_reprend_la_cle_fournie():
    pk = db.outbox_ajouter("POST", "/api/mouvements", {"quantite": 1}, "mouvements", None, "cle-deja-envoyee")
    try:
        assert db.outbox_obtenir(pk)["cleIdempotence"] == "cle-deja-envoyee"
    finally:
        db.outbox_supprimer(pk)


# ---------------------------------------------------------------------------
# Bouton Actualiser de la barre du haut
# ---------------------------------------------------------------------------
def test_actualiser_sur_le_poste_serveur(client):
    reponse = client.post("/api/horsligne/actualiser")

    assert reponse.status_code == 200 and reponse.json() == {"poste": "serveur", "enLigne": True}


@pytest.fixture
def actualisation_poste_client(lien_neuf, monkeypatch):
    from app.routers import horsligne as routes_horsligne
    monkeypatch.setattr(config, "MODE", "client_local")
    monkeypatch.setattr(app_main, "_refus_licence_poste_locale", lambda: None)
    relance = threading.Event()
    monkeypatch.setattr(routes_horsligne, "_synchroniser_ou_demander_validation", relance.set)

    def joignable(valeur):
        monkeypatch.setattr(routes_horsligne, "_distant_joignable", lambda: valeur)
    return joignable, relance


def test_actualiser_reconnecte_le_poste_client_et_relance_l_envoi(client, actualisation_poste_client):
    joignable, relance = actualisation_poste_client
    joignable(True)
    sync.noter_serveur_injoignable()

    reponse = client.post("/api/horsligne/actualiser")

    assert reponse.status_code == 200
    assert reponse.json()["poste"] == "client" and reponse.json()["enLigne"] is True
    assert not sync.lien_coupe(), "reconnecte sans attendre la prochaine sonde"
    assert relance.wait(2), "l'envoi des actions faites hors-ligne est relance"


def test_actualiser_serveur_injoignable_affiche_aussitot_les_donnees_locales(client, actualisation_poste_client):
    joignable, relance = actualisation_poste_client
    joignable(False)

    reponse = client.post("/api/horsligne/actualiser")

    assert reponse.json()["enLigne"] is False
    assert sync.lien_coupe(), "les lectures suivantes sont servies localement, sans attente reseau"
    assert not relance.is_set()
