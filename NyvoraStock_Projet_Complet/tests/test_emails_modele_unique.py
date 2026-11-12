"""Tous les emails NyvoraStock suivent le meme modele (en-tete NyvoraStock, titre, introduction,
fiche detaillee, pied de page) : notifications, codes de verification, emails rediges a la main."""

import uuid
from html import escape

import pytest

from app.routers import auth as routes_auth
from app.routers import emails as routes_emails
from app.services import emailing

EN_TETE = 'Nyvora<span style="color:#5b93db;">Stock</span>'


@pytest.fixture
def notifications(monkeypatch):
    """Centre email actif, toutes les notifications cochees ; les emails sont captures."""
    reglages = dict(emailing.EMAIL_SETTINGS_DEFAUT, actif=True, smtpHost="smtp.test", notifierStockFaible=True,
                    notifierNouveauClient=True, notifierNouveauFournisseur=True, notifierAchat=True,
                    notifierNouveauProduit=False)
    monkeypatch.setattr(emailing, "charger_parametres_email", lambda: reglages)
    envois = []
    monkeypatch.setattr(emailing, "envoyer_email_evenement",
                        lambda sujet, corps, destinataire=None, corps_html=None: envois.append((sujet, corps, corps_html)))
    return reglages, envois


def _verifier_modele(html, titre, section):
    assert EN_TETE in html
    assert f">{escape(titre)}</h2>" in html
    assert f">{escape(section)}</h3>" in html and "<table" in html
    assert "Message envoyé automatiquement par NyvoraStock." in html


def _produit(client, **valeurs):
    charge = {"nom": "Modele %s" % uuid.uuid4().hex[:8], "categorie": "Divers", "quantite": 20, "quantiteMin": 4,
              "quantiteMax": 100, "prixAchat": 500, "prixVente": 800, "fournisseur": "Fournisseur modele", **valeurs}
    reponse = client.post("/api/produits", json=charge)
    assert reponse.status_code == 200, reponse.text
    return reponse.json()


def test_alerte_rupture_au_modele(client, notifications):
    _, envois = notifications
    produit = _produit(client, quantite=0)

    sujet, texte, html = next(e for e in envois if produit["nom"] in e[0])

    assert sujet == f"[NyvoraStock] Rupture de stock : {produit['nom']}"
    _verifier_modele(html, "Rupture de stock", "Fiche du produit")
    assert "Stock actuel : 0 unité(s)" in texte


def test_alerte_stock_critique_au_modele(client, notifications):
    _, envois = notifications
    produit = _produit(client)

    client.post("/api/mouvements", json={"type": "SORTIE", "produitId": produit["id"], "quantite": 19})

    sujet, _, html = next(e for e in envois if "Stock critique" in e[0] and produit["nom"] in e[0])
    _verifier_modele(html, "Stock critique", "Fiche du produit")


def test_alerte_stock_respecte_le_reglage(client, notifications):
    reglages, envois = notifications
    reglages["notifierStockFaible"] = False

    produit = _produit(client, quantite=0)

    assert not [e for e in envois if produit["nom"] in e[0]]


def test_nouveau_client_au_modele(client, notifications):
    _, envois = notifications
    nom = "Client modele %s" % uuid.uuid4().hex[:6]

    assert client.post("/api/clients", json={"nom": nom, "telephone": "699 00 00 00", "rccm": "RC/YAO/2026"}).status_code == 200

    sujet, texte, html = envois[-1]
    assert sujet == f"[NyvoraStock] Nouveau client : {nom}"
    _verifier_modele(html, "Nouveau client ajouté", "Fiche du client")
    assert "RCCM : RC/YAO/2026" in texte and "Ajouté par : testeur" in texte


def test_nouveau_fournisseur_au_modele(client, notifications):
    _, envois = notifications
    nom = "Fournisseur modele %s" % uuid.uuid4().hex[:6]

    assert client.post("/api/fournisseurs", json={"nom": nom, "ville": "Douala"}).status_code == 200

    sujet, texte, html = envois[-1]
    assert sujet == f"[NyvoraStock] Nouveau fournisseur : {nom}"
    _verifier_modele(html, "Nouveau fournisseur ajouté", "Fiche du fournisseur")
    assert "Ville : Douala" in texte


def test_achat_au_modele(client, notifications):
    _, envois = notifications
    produit = _produit(client)

    client.post("/api/mouvements", json={"type": "ENTREE", "produitId": produit["id"], "quantite": 5,
                                         "fournisseur": "Grossiste", "coutTotal": 2500})

    sujet, texte, html = envois[-1]
    assert sujet == f"[NyvoraStock] Achat effectué : {produit['nom']}"
    _verifier_modele(html, "Achat effectué", "Détail de l'achat")
    for detail in ("Quantité reçue : 5 unité(s)", "Coût total : 2 500 FCFA", "Stock après l'entrée : 25 unité(s)"):
        assert detail in texte, detail


def test_notifications_decochees_aucun_email(client, notifications):
    reglages, envois = notifications
    reglages.update(notifierNouveauClient=False, notifierNouveauFournisseur=False, notifierAchat=False)
    produit = _produit(client)
    avant = len(envois)

    client.post("/api/clients", json={"nom": "Sans email %s" % uuid.uuid4().hex[:6]})
    client.post("/api/fournisseurs", json={"nom": "Sans email %s" % uuid.uuid4().hex[:6]})
    client.post("/api/mouvements", json={"type": "ENTREE", "produitId": produit["id"], "quantite": 1})

    assert len(envois) == avant


def test_un_email_en_echec_n_annule_pas_l_action(client, notifications, monkeypatch):
    def en_panne(*args, **kwargs):
        raise RuntimeError("modele indisponible")

    monkeypatch.setattr(emailing, "email_nouveau_client", en_panne)

    reponse = client.post("/api/clients", json={"nom": "Robuste %s" % uuid.uuid4().hex[:6]})

    assert reponse.status_code == 200 and reponse.json()["id"]


def test_valeurs_echappees_dans_le_modele():
    html = emailing.email_html("Titre", "Intro", [("Fiche", [("Nom", "<script>alert(1)</script>")])])

    assert "<script>" not in html and "&lt;script&gt;" in html


def test_codes_de_verification_au_modele(client, monkeypatch):
    envois = []
    monkeypatch.setattr(routes_auth, "envoyer_email_reel",
                        lambda dest, sujet, corps, s=None, pieces_jointes=None, corps_html=None: envois.append((sujet, corps, corps_html)))
    username = "modele_%s" % uuid.uuid4().hex[:8]

    reponse = client.post("/api/auth/register/envoyer-code", headers={"Authorization": ""}, json={
        "username": username, "email": f"{username}@exemple.com", "password": "MotDePasse-Solide-1"})

    assert reponse.status_code == 200, reponse.text
    sujet, texte, html = envois[-1]
    code = texte.split("NyvoraStock : ")[1][:6]
    assert code.isdigit() and f"{code}</div>" in html
    _verifier_modele(html, "Vérification de ton adresse email", "Ta demande")
    assert "Type de compte : Opérateur" in texte and "10 minutes" in html


def test_email_redige_a_la_main_au_modele(client, monkeypatch):
    envois = []
    monkeypatch.setattr(routes_emails, "envoyer_email_reel",
                        lambda dest, sujet, corps, s=None, pieces_jointes=None, corps_html=None: envois.append((corps, corps_html)))

    reponse = client.post("/api/email/send", json={"destinataire": "client@exemple.com", "sujet": "Votre commande",
                                                    "corps": "Bonjour,\nVotre commande est prête."})

    assert reponse.status_code == 200, reponse.text
    texte, html = envois[-1]
    assert texte == "Bonjour,\nVotre commande est prête."
    assert EN_TETE in html and ">Votre commande</h2>" in html
    assert "Bonjour,<br>Votre commande est prête." in html and "Message envoyé depuis NyvoraStock." in html
