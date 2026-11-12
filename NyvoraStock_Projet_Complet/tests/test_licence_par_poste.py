"""Une cle de licence par ordinateur : le Poste Serveur verifie la cle de chaque
poste client a chaque requete (registre central, voir licence.verifier_licence_poste)."""

import json
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

import db
import licence
from app import main
from app.main import app


def _empreinte():
    return "%s-%s" % (uuid.uuid4().hex[:4].upper(), uuid.uuid4().hex[:4].upper())


@pytest.fixture
def poste(client):
    def fabriquer(ip, nom, cle=None, empreinte=None):
        entetes = {"X-Nyvora-Poste": quote(nom, safe=""), "X-Nyvora-Type": "client",
                   "Authorization": client.headers["Authorization"]}
        if cle:
            entetes["X-Nyvora-Licence"] = cle
        if empreinte:
            entetes["X-Nyvora-Empreinte"] = empreinte
        return TestClient(app, client=(ip, 50100), headers=entetes)
    return fabriquer


def _refus(reponse):
    assert reponse.status_code == 402, reponse.text
    return reponse.json()["code"]


def test_un_poste_sans_cle_est_bloque(poste):
    sans_cle = poste("10.0.0.11", "PC-SANS-CLE")

    assert _refus(sans_cle.get("/api/produits")) == "LICENCE_POSTE_ABSENTE"
    assert sans_cle.get("/api/health").status_code == 200


def test_chaque_poste_active_sa_cle_avec_sa_propre_duree(client, poste):
    empreinte = _empreinte()
    cle = licence.generer_cle(jours=45, empreinte=empreinte)
    caisse = poste("10.0.0.12", "PC-CAISSE-2", cle, empreinte)

    activation = caisse.post("/api/licence/postes/activer", json={"cle": cle, "empreinte": empreinte})

    assert activation.status_code == 200, activation.text
    assert activation.json()["statut"] == "active" and activation.json()["joursRestants"] == 45
    assert caisse.get("/api/produits").status_code == 200
    ligne = next(l for l in client.get("/api/licence/postes").json() if l["empreinte"] == empreinte)
    assert (ligne["nomPoste"], ligne["dureeJours"], ligne["enLigne"]) == ("PC-CAISSE-2", 45, True)


def test_cle_generee_pour_un_autre_ordinateur_refusee(poste):
    cle = licence.generer_cle(jours=30, empreinte=_empreinte())

    assert _refus(poste("10.0.0.13", "PC-AUTRE", cle, _empreinte()).get("/api/produits")) == "LICENCE_POSTE_INVALIDE"


def test_une_cle_ne_sert_qu_a_un_seul_ordinateur(poste):
    cle = licence.generer_cle(jours=30)
    premier = poste("10.0.0.14", "PC-A", cle, _empreinte())
    second_empreinte = _empreinte()
    second = poste("10.0.0.15", "PC-B", cle, second_empreinte)

    assert premier.get("/api/produits").status_code == 200
    refus = second.get("/api/produits")

    assert _refus(refus) == "LICENCE_POSTE_DEJA_UTILISEE"
    assert "PC-A" in refus.json()["detail"]
    assert second.post("/api/licence/postes/activer", json={"cle": cle, "empreinte": second_empreinte}).status_code == 400


def test_copie_du_dossier_de_donnees_sur_un_autre_ordinateur_detectee(poste):
    empreinte = _empreinte()
    cle = licence.generer_cle(jours=30, empreinte=empreinte)

    assert poste("10.0.0.16", "PC-ORIGINAL", cle, empreinte).get("/api/produits").status_code == 200
    assert _refus(poste("10.0.0.17", "PC-COPIE", cle, empreinte).get("/api/produits")) == "LICENCE_POSTE_DEJA_UTILISEE"


def test_licence_de_poste_expiree(poste):
    empreinte = _empreinte()
    cle = licence.generer_cle(jours=10, empreinte=empreinte)
    expire = poste("10.0.0.18", "PC-EXPIRE", cle, empreinte)
    assert expire.get("/api/produits").status_code == 200
    registre = dict(licence._lire_registre_postes())
    cle_hash = licence._hash_cle(licence._cle_canonique(cle))
    registre[cle_hash] = dict(registre[cle_hash], dateExpiration=(datetime.now(timezone.utc) - timedelta(days=1)).isoformat())
    licence._ecrire_registre_postes(registre)

    refus = expire.get("/api/produits")

    assert _refus(refus) == "LICENCE_POSTE_EXPIREE"
    assert refus.json()["licence"]["statut"] == "expiree"


def test_la_cle_du_poste_serveur_ne_sert_pas_a_un_poste_client(poste):
    cle_serveur = json.loads(db.kv_get_text(licence.CLE_KV_ETAT))["cle"]

    assert _refus(poste("10.0.0.19", "PC-PIRATE", cle_serveur, _empreinte()).get("/api/produits")) == "LICENCE_POSTE_DEJA_UTILISEE"


def test_le_serveur_ne_reprend_pas_une_cle_deja_prise_par_un_poste(client, poste):
    cle = licence.generer_cle(jours=30)
    assert poste("10.0.0.20", "PC-C", cle, _empreinte()).get("/api/produits").status_code == 200

    reponse = client.post("/api/licence/activer", json={"cle": cle})

    assert reponse.status_code == 400 and "PC-C" in reponse.json()["detail"]


def test_la_liste_des_licences_est_reservee_aux_administrateurs(client):
    assert client.get("/api/licence/postes", headers={"Authorization": ""}).status_code == 401


@pytest.fixture
def licence_locale_preservee():
    sauvegarde = db.kv_get_text(licence.CLE_KV_ETAT)
    yield
    db.kv_set_text(licence.CLE_KV_ETAT, sauvegarde)
    licence._CACHE_LICENCE_LOCALE["date"] = float("-inf")


def test_poste_client_n_active_qu_apres_accord_du_serveur(licence_locale_preservee):
    cle = licence.generer_cle(jours=20, empreinte=licence.empreinte_machine())

    refus = licence.activer_cle(cle, enregistrement_central=lambda c: {"erreur": "D\u00e9j\u00e0 utilis\u00e9e par PC-X"})
    assert refus == {"ok": False, "erreur": "D\u00e9j\u00e0 utilis\u00e9e par PC-X"}

    expiration_serveur = (datetime.now(timezone.utc) + timedelta(days=19)).isoformat()
    accord = licence.activer_cle(cle, enregistrement_central=lambda c: {"etat": {"dateExpiration": expiration_serveur}})
    assert accord["ok"] and accord["etat"]["dateExpiration"] == expiration_serveur


def test_poste_client_sans_licence_bloque_localement(monkeypatch):
    monkeypatch.setattr(licence, "licence_locale", lambda: {"cle": None, "empreinte": "AAAA-BBBB",
                                                            "etat": licence.etat_licence_absente()})

    refus = main._refus_licence_poste_locale()

    assert refus.status_code == 402
    assert json.loads(refus.body)["code"] == "LICENCE_POSTE_ABSENTE"
    assert json.loads(refus.body)["licence"]["portee"] == "poste"
