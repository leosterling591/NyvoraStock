"""Creation de compte depuis l'ecran de connexion : le type de compte choisi
(Operateur ou Administrateur) n'est accorde qu'apres validation par un admin."""

import re
import uuid

import pytest

from app.routers import auth as routes_auth

MOT_DE_PASSE = "MotDePasse-Solide-1"


@pytest.fixture
def codes_envoyes(monkeypatch):
    codes = {}

    def faux_envoi(destinataire, sujet, corps, *args, **kwargs):
        codes[destinataire] = re.search(r"NyvoraStock : (\d{6})", corps).group(1)
        return {"ok": True}

    monkeypatch.setattr(routes_auth, "envoyer_email_reel", faux_envoi)
    return codes


def demander_compte(client, codes, **extra):
    username = "inscrit_%s" % uuid.uuid4().hex[:8]
    email = "%s@exemple.com" % username
    reponse = client.post("/api/auth/register/envoyer-code",
                          json={"username": username, "email": email, "password": MOT_DE_PASSE, **extra})
    assert reponse.status_code == 200, reponse.text
    reponse = client.post("/api/auth/register/confirmer", json={"username": username, "code": codes[email]})
    assert reponse.status_code == 200, reponse.text
    return username


def demande_de(client, username):
    return next(d for d in client.get("/api/demandes").json() if d["username"] == username)


def test_compte_administrateur_accorde_seulement_apres_validation(client, codes_envoyes):
    username = demander_compte(client, codes_envoyes, role="Administrateur")
    demande = demande_de(client, username)
    assert demande["role"] == "Administrateur"
    assert demande["statut"] == "EN_ATTENTE"

    connexion = client.post("/api/auth/login", json={"username": username, "password": MOT_DE_PASSE})
    assert connexion.status_code == 401

    assert client.post("/api/demandes/%d/approuver" % demande["id"]).status_code == 200
    connexion = client.post("/api/auth/login", json={"username": username, "password": MOT_DE_PASSE})
    assert connexion.status_code == 200, connexion.text
    assert connexion.json()["role"] == "Administrateur"


def test_type_de_compte_operateur_par_defaut(client, codes_envoyes):
    username = demander_compte(client, codes_envoyes)

    assert demande_de(client, username)["role"] == "Opérateur"


def test_type_de_compte_inconnu_refuse(client, codes_envoyes):
    reponse = client.post("/api/auth/register/envoyer-code", json={
        "username": "inscrit_%s" % uuid.uuid4().hex[:8], "email": "pirate@exemple.com",
        "password": MOT_DE_PASSE, "role": "SuperAdmin",
    })

    assert reponse.status_code == 400
    assert codes_envoyes == {}
