"""Centre email > Nouveaux produits : un email a chaque produit ajoute."""

import uuid

import pytest

from app.routers import emails as routes_emails
from app.routers import produits as routes_produits
from app.services import emailing


def _ajouter_produit(client, **valeurs):
    charge = {"nom": "Notif %s" % uuid.uuid4().hex[:8], "categorie": "Divers", "quantite": 12, "quantiteMin": 2,
              "quantiteMax": 100, "prixAchat": 800, "prixVente": 1000, "fournisseur": "Fournisseur test", **valeurs}
    reponse = client.post("/api/produits", json=charge)
    assert reponse.status_code == 200, reponse.text
    return reponse.json()


@pytest.fixture
def envois(monkeypatch):
    capture = []
    monkeypatch.setattr(emailing, "envoyer_email_evenement",
                        lambda sujet, corps, destinataire=None, corps_html=None: capture.append((sujet, corps, destinataire, corps_html)))
    return capture


def test_email_a_chaque_nouveau_produit(client, envois, monkeypatch):
    monkeypatch.setattr(emailing, "charger_parametres_email",
                        lambda: {"notifierNouveauProduit": True, "notifProduitsDestinataires": "stock@exemple.com"})

    produit = _ajouter_produit(client)

    sujet, corps, destinataire, html = envois[-1]
    assert produit["nom"] in sujet
    assert destinataire == "stock@exemple.com"
    for detail in ("Cat\u00e9gorie : Divers", "Quantit\u00e9 initiale : 12 unit\u00e9(s)", "Prix de vente : 1 000 FCFA",
                   "Marge unitaire : 200 FCFA (20,0 %)", "Valeur du stock (achat) : 9 600 FCFA", "Ajout\u00e9 par : testeur"):
        assert detail in corps, detail
    assert "Fiche du produit" in html and "<table" in html


def test_pas_d_email_quand_la_notification_est_desactivee(client, envois, monkeypatch):
    monkeypatch.setattr(emailing, "charger_parametres_email", lambda: {"notifierNouveauProduit": False})

    _ajouter_produit(client)

    assert envois == []


def test_nom_de_produit_echappe_dans_l_email_html(client, envois, monkeypatch):
    monkeypatch.setattr(emailing, "charger_parametres_email", lambda: {"notifierNouveauProduit": True})

    _ajouter_produit(client, nom="<script>alert(1)</script> %s" % uuid.uuid4().hex[:6])

    assert "<script>" not in envois[-1][3]


def test_un_email_en_echec_n_empeche_pas_l_ajout_du_produit(client, monkeypatch):
    def echec(*args, **kwargs):
        raise RuntimeError("SMTP indisponible")

    monkeypatch.setattr(routes_produits, "notifier_nouveau_produit", echec)

    assert _ajouter_produit(client)["id"]


def test_reglages_enregistres(client):
    reglages = client.get("/api/email/settings").json()
    reglages.update(notifierNouveauProduit=False, notifProduitsDestinataires="achats@exemple.com")

    enregistres = client.put("/api/email/settings", json=reglages).json()

    assert enregistres["notifierNouveauProduit"] is False
    assert enregistres["notifProduitsDestinataires"] == "achats@exemple.com"
    client.put("/api/email/settings", json=dict(enregistres, notifierNouveauProduit=True, notifProduitsDestinataires=""))


def test_envoyer_un_exemple(client, monkeypatch):
    envoyes = []
    monkeypatch.setattr(routes_emails, "envoyer_email_reel",
                        lambda dest, sujet, corps, s=None, pieces_jointes=None, corps_html=None: envoyes.append((dest, sujet)))
    monkeypatch.setattr(routes_emails, "charger_parametres_email",
                        lambda: {"notifProduitsDestinataires": "", "emailEntreprise": "contact@exemple.com"})
    _ajouter_produit(client)

    reponse = client.post("/api/email/notification-produit/test")

    assert reponse.status_code == 200 and reponse.json()["destinataire"] == "contact@exemple.com"
    assert envoyes[-1][1].startswith("[Exemple] [NyvoraStock] Nouveau produit")
