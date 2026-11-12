"""Fixtures communes a la suite de tests.

Point crucial : l'application lit son dossier de donnees AU MOMENT DE
L'IMPORT (db.py -> DATA_DIR -> gestock.db). Les variables d'environnement
doivent donc etre posees AVANT le premier `import app...`, c'est pourquoi
tout se passe ici, au chargement de conftest, et pas dans une fixture.

Consequence : la suite ne touche jamais la base reelle du poste.
"""

import os
import sys
import tempfile
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
if str(RACINE) not in sys.path:
    sys.path.insert(0, str(RACINE))

# --- Isolation, AVANT tout import applicatif --------------------------------
_DOSSIER_TESTS = Path(tempfile.mkdtemp(prefix="nyvora_tests_"))
os.environ["NYVORA_DATA_DIR"] = str(_DOSSIER_TESTS)
os.environ["NYVORA_MODE"] = "serveur"
os.environ["NYVORA_SERVEUR_DISTANT"] = ""
# Secret de licence dedie aux tests : jamais celui de production.
os.environ["NYVORA_LICENCE_SECRET"] = "0" * 64
os.environ.pop("NYVORA_LICENCE_SECRET_PRECEDENT", None)
# Pas d'identifiants email en test : le centre email doit se desactiver seul.
os.environ.pop("NYVORA_EMAIL_APP_PASSWORD", None)
os.environ["NYVORA_SECRETS_FILE"] = str(_DOSSIER_TESTS / "secrets.env")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import db  # noqa: E402
import licence  # noqa: E402
from app import core  # noqa: E402
from app.main import app  # noqa: E402

JETON_ADMIN = "jeton-tests-administrateur"


@pytest.fixture(scope="session", autouse=True)
def session_administrateur():
    """Ouvre une session admin valide pour toute la suite.

    On ecrit directement dans core.SESSIONS plutot que de passer par
    /api/auth/login : les tests portent sur les PDF/rapports/exports, pas
    sur l'authentification, et cela evite de dependre du mot de passe seed.
    """
    core.SESSIONS[JETON_ADMIN] = {
        "username": "testeur",
        "role": "Administrateur",
        "expires": 4_102_444_800,  # an 2100
    }
    yield
    core.SESSIONS.pop(JETON_ADMIN, None)


@pytest.fixture(autouse=True)
def internet_disponible_par_defaut(monkeypatch):
    """Aucun test ne depend du vrai reseau : Internet est repute disponible."""
    from app.routers import auth as routes_auth

    monkeypatch.setattr(routes_auth, "internet_disponible", lambda: True)


@pytest.fixture(scope="session")
def client():
    # Fenetre du Poste Serveur lui-meme (boucle locale) : couverte par la licence du serveur.
    with TestClient(app, client=("127.0.0.1", 50000)) as c:
        # La plupart des routes sont derriere le controle de licence : on en
        # active une, illimitee, signee avec le secret de test. Sans cela
        # toutes les requetes repondraient 402.
        cle = licence.generer_cle(illimitee=True)
        activation = c.post("/api/licence/activer", json={"cle": cle})
        assert activation.status_code == 200, activation.text

        c.headers.update({"Authorization": "Bearer %s" % JETON_ADMIN})
        yield c


@pytest.fixture
def dossier_donnees():
    return _DOSSIER_TESTS


@pytest.fixture
def produit(client):
    """Cree un produit et le retourne. Nom unique a chaque appel pour ne pas
    declencher la detection de doublons."""
    import uuid

    charge = {
        "nom": "Produit test %s" % uuid.uuid4().hex[:8],
        "categorie": "Divers",
        "quantite": 40,
        "quantiteMin": 5,
        "quantiteMax": 100,
        "prixAchat": 1000,
        "prixVente": 1500,
        "fournisseur": "Fournisseur test",
    }
    reponse = client.post("/api/produits", json=charge)
    assert reponse.status_code == 200, reponse.text
    return reponse.json()


@pytest.fixture
def client_commercial(client):
    import uuid

    charge = {
        "nom": "Client test %s" % uuid.uuid4().hex[:8],
        "type": "Particulier",
        "telephone": "+237600000000",
        "ville": "Douala",
    }
    reponse = client.post("/api/clients", json=charge)
    assert reponse.status_code == 200, reponse.text
    return reponse.json()


def entetes_pdf(reponse):
    """Assertions communes a toute reponse qui doit etre un PDF."""
    assert reponse.status_code == 200, reponse.text
    assert reponse.headers["content-type"] == "application/pdf"
    assert reponse.content.startswith(b"%PDF-"), "en-tete PDF absent"
    assert reponse.content.rstrip().endswith(b"%%EOF"), "PDF tronque"
    assert len(reponse.content) > 1000, "PDF suspicieusement petit"


def db_module():
    return db
