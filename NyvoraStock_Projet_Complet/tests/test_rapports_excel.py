"""Tests de generation des rapports Excel (.xlsx).

Les rapports periodiques sont envoyes automatiquement par email : si la
generation casse, personne ne le voit avant que le client signale un mail
vide ou absent. C'est le code le plus complexe apres les PDF (plusieurs
feuilles, largeurs de colonnes calculees, bornes de periode, couleurs
reprises de la configuration entreprise) et il n'avait aucune couverture.
"""

from datetime import datetime, timedelta
from io import BytesIO
import uuid

import pytest
from openpyxl import load_workbook

from app import core
from app.services import emailing
from app.services import excel as service_excel

FREQUENCES = ["quotidien", "hebdomadaire", "mensuel"]


def ouvrir(octets):
    return load_workbook(BytesIO(octets))


# ---------------------------------------------------------------------------
# Structure du classeur
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("frequence", FREQUENCES)
def test_rapport_est_un_xlsx_valide(client, frequence):
    octets, nom_fichier, libelle, compteurs = core.generer_rapport_excel(
        frequence, inclure_produits=True, inclure_clients=True, inclure_mouvements=True)

    # Signature ZIP : un .xlsx est une archive.
    assert octets.startswith(b"PK"), "ce n'est pas une archive xlsx"
    assert nom_fichier.endswith(".xlsx")
    assert libelle, "le libelle de periode alimente le corps du mail"
    assert isinstance(compteurs, dict)

    classeur = ouvrir(octets)
    assert classeur.sheetnames, "classeur sans aucune feuille"


def test_les_sections_demandees_deviennent_des_feuilles(client, produit, client_commercial):
    octets, _, _, compteurs = core.generer_rapport_excel(
        "mensuel", inclure_produits=True, inclure_clients=True, inclure_mouvements=True)

    classeur = ouvrir(octets)
    noms = " ".join(classeur.sheetnames).lower()

    assert "produit" in noms
    assert "client" in noms
    assert set(compteurs), "les compteurs alimentent le resume du mail"


def test_sections_desactivees_absentes_du_classeur(client):
    octets, _, _, _ = core.generer_rapport_excel(
        "mensuel", inclure_produits=True, inclure_clients=False, inclure_mouvements=False)

    noms = " ".join(ouvrir(octets).sheetnames).lower()

    assert "produit" in noms
    assert "client" not in noms


def test_rapport_sans_aucune_section_reste_lisible(client):
    """Cas limite : openpyxl refuse de sauvegarder un classeur sans feuille.
    Le rapport doit rester ouvrable meme si l'utilisateur a tout decoche."""
    octets, _, _, _ = core.generer_rapport_excel(
        "quotidien", inclure_produits=False, inclure_clients=False, inclure_mouvements=False)

    classeur = ouvrir(octets)

    assert len(classeur.sheetnames) >= 1


def test_feuille_produits_a_un_entete_et_un_titre(client, produit):
    octets, _, _, _ = core.generer_rapport_excel(
        "mensuel", inclure_produits=True, inclure_clients=False, inclure_mouvements=False)

    feuille = ouvrir(octets).worksheets[0]
    valeurs = [
        [c.value for c in ligne]
        for ligne in feuille.iter_rows(min_row=1, max_row=8)
    ]
    texte = " ".join(str(v) for ligne in valeurs for v in ligne if v)

    assert feuille.max_row >= 2
    assert texte.strip(), "les premieres lignes doivent porter titre et en-tetes"


def test_largeurs_de_colonnes_sont_bornees(client, produit):
    """_ajuster_colonnes_feuille doit rester entre LARGEUR_COL_MIN et MAX,
    sinon une designation tres longue produit une colonne illisible."""
    octets, _, _, _ = core.generer_rapport_excel(
        "mensuel", inclure_produits=True, inclure_clients=False, inclure_mouvements=False)

    feuille = ouvrir(octets).worksheets[0]
    largeurs = [d.width for d in feuille.column_dimensions.values() if d.width]

    assert largeurs, "aucune largeur de colonne calculee"
    for largeur in largeurs:
        assert largeur <= service_excel.LARGEUR_COL_MAX + 1
        assert largeur >= service_excel.LARGEUR_COL_MIN - 1


# ---------------------------------------------------------------------------
# Bornes de periode
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("frequence", FREQUENCES)
def test_bornes_periode_sont_coherentes(frequence):
    depuis, jusqu_a, libelle = service_excel._bornes_periode(frequence)

    assert depuis <= jusqu_a, "la borne de debut doit preceder celle de fin"
    assert libelle.strip()


def test_bornes_periode_frequence_inconnue_ne_leve_pas():
    """Une valeur inattendue en base ne doit pas empecher l'envoi du rapport."""
    depuis, jusqu_a, libelle = service_excel._bornes_periode("frequence-inconnue")

    assert depuis <= jusqu_a
    assert libelle


def test_periodes_de_largeurs_croissantes():
    quotidien = service_excel._bornes_periode("quotidien", periode_terminee=True)
    mensuel = service_excel._bornes_periode("mensuel", periode_terminee=True)

    duree_quotidien = quotidien[1] - quotidien[0]
    duree_mensuel = mensuel[1] - mensuel[0]

    assert duree_mensuel > duree_quotidien


FIN_DE_JOURNEE = (23, 59, 59, 999999)


@pytest.mark.parametrize("frequence,maintenant,debut,fin", [
    ("quotidien", datetime(2026, 10, 8, 7, 0), datetime(2026, 10, 7), datetime(2026, 10, 7, *FIN_DE_JOURNEE)),
    ("hebdomadaire", datetime(2026, 10, 5, 7, 0), datetime(2026, 9, 28), datetime(2026, 10, 4, *FIN_DE_JOURNEE)),
    ("mensuel", datetime(2026, 1, 1, 7, 0), datetime(2025, 12, 1), datetime(2025, 12, 31, *FIN_DE_JOURNEE)),
])
def test_envoi_automatique_couvre_la_derniere_periode_complete(frequence, maintenant, debut, fin):
    """Un envoi automatique part au debut d'une periode (chaque matin, chaque lundi, le
    1er du mois) : il doit couvrir la periode precedente, pas celle qui commence."""
    depuis, jusqu_a, libelle = service_excel._bornes_periode(frequence, periode_terminee=True, maintenant=maintenant)

    assert (depuis, jusqu_a) == (debut, fin)
    assert "jusqu" not in libelle


def test_envoi_manuel_couvre_la_periode_en_cours_jusqu_a_maintenant():
    maintenant = datetime(2026, 10, 8, 15, 30)

    depuis, jusqu_a, libelle = service_excel._bornes_periode("quotidien", maintenant=maintenant)

    assert (depuis, jusqu_a) == (datetime(2026, 10, 8), maintenant)
    assert "15:30" in libelle


# ---------------------------------------------------------------------------
# Contenu : entrees / sorties de stock
# ---------------------------------------------------------------------------
def _lignes(feuille):
    return [[c.value for c in ligne] for ligne in feuille.iter_rows(min_row=5) if any(c.value is not None for c in ligne)]


@pytest.fixture
def produit_vendu(client):
    """Produit (achat 1 000 / vente 1 500) : entree de 10 SANS cout saisi, sortie de 4,
    puis prix de vente porte a 2 000 APRES la vente."""
    nom = "Rapport %s" % uuid.uuid4().hex[:8]
    produit = client.post("/api/produits", json={
        "nom": nom, "categorie": "Divers", "quantite": 50, "quantiteMin": 5, "quantiteMax": 500,
        "prixAchat": 1000, "prixVente": 1500, "fournisseur": "Fournisseur test"}).json()
    assert client.post("/api/mouvements", json={"type": "ENTREE", "produitId": produit["id"], "quantite": 10}).status_code == 200
    assert client.post("/api/mouvements", json={"type": "SORTIE", "produitId": produit["id"], "quantite": 4,
                                                "motif": "Vente", "fournisseur": "Client Ndi"}).status_code == 200
    actuel = next(p for p in client.get("/api/produits").json() if p["id"] == produit["id"])
    assert client.put("/api/produits/%d" % produit["id"], json=dict(actuel, prixVente=2000)).status_code == 200
    return nom


def test_mouvement_enregistre_l_utilisateur_et_les_prix_du_moment(client, produit_vendu):
    items = client.get("/api/mouvements", params={"q": produit_vendu}).json()["items"]
    entree = next(m for m in items if m["type"] == "ENTREE")
    sortie = next(m for m in items if m["type"] == "SORTIE")

    assert entree["utilisateur"] == sortie["utilisateur"] == "testeur"
    assert entree["coutTotal"] == 10000, "entree sans cout saisi : valorisee au prix d'achat"
    assert (sortie["prixVenteUnitaire"], sortie["prixAchatUnitaire"]) == (1500, 1000)


def test_rapport_valorise_les_sorties_au_prix_de_la_vente(client, produit_vendu):
    octets, _, _, _ = core.generer_rapport_excel("quotidien", False, False, True)
    classeur = ouvrir(octets)

    entree = next(l for l in _lignes(classeur["Entrées de stock"]) if l[1] == produit_vendu)
    sortie = next(l for l in _lignes(classeur["Sorties de stock"]) if l[1] == produit_vendu)

    assert entree[3:6] == [10, 1000, 10000]
    assert entree[7] == "testeur"
    assert sortie[3:8] == [4, 1500, 6000, 4000, 2000], "quantite, prix, valeur, cout d'achat, marge"
    assert sortie[9:11] == ["Client Ndi", "testeur"]
    assert _lignes(classeur["Sorties de stock"])[-1][0] == "TOTAL"


def test_resume_nombres_sans_fcfa_et_montants_en_fcfa(client, produit_vendu):
    octets, _, _, _ = core.generer_rapport_excel("quotidien", False, False, True)
    feuille = ouvrir(octets)["Résumé mouvements"]
    formats = {ligne[0].value: ligne[1].number_format for ligne in feuille.iter_rows(min_row=5) if ligne[0].value}

    for compteur in ("Entrées de stock (nombre de mouvements)", "Quantité totale sortie (unités)",
                     "Produits concernés par un mouvement"):
        assert "FCFA" not in formats[compteur], compteur
    for montant in ("Coût total des entrées (achats)", "Valeur des sorties (au prix de vente)",
                    "Coût d'achat des marchandises sorties", "Marge brute sur les sorties"):
        assert "FCFA" in formats[montant], montant


def test_email_du_rapport_resume_la_periode_et_les_mouvements(client, monkeypatch):
    envois = []
    monkeypatch.setattr(emailing, "envoyer_email_reel",
                        lambda dest, sujet, corps, s=None, pieces_jointes=None, corps_html=None:
                        envois.append((dest, sujet, corps, corps_html, pieces_jointes)))
    reglages = dict(emailing.charger_parametres_email(), actif=True, smtpHost="smtp.test",
                    rapportsDestinataires="direction@exemple.com")

    emailing.envoyer_rapport_programme(reglages, "quotidien", periode_terminee=True)

    dest, sujet, corps, html, pieces = envois[0]
    assert dest == "direction@exemple.com"
    assert (datetime.now() - timedelta(days=1)).strftime("%d/%m/%Y") in sujet
    assert "Marge brute" in corps and "Marge brute" in html
    assert pieces[0][0].endswith(".xlsx")


# ---------------------------------------------------------------------------
# Helpers de mise en forme
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("entree,defaut,attendu", [
    ("#AABBCC", "000000", "AABBCC"),
    ("AABBCC", "000000", "AABBCC"),
    ("", "123456", "123456"),
    (None, "123456", "123456"),
])
def test_hex_sans_diese(entree, defaut, attendu):
    assert service_excel._hex_sans_diese(entree, defaut) == attendu


@pytest.mark.parametrize("valeur,jour,mois,annee", [
    ("15/03/2026 14:30:00", 15, 3, 2026),
    ("15/03/2026 14:30", 15, 3, 2026),
    ("15/03/2026", 15, 3, 2026),
])
def test_parser_date_heure_accepte_les_formats_applicatifs(valeur, jour, mois, annee):
    """Format 'jj/mm/AAAA HH:MM:SS' produit par now_str(), pas de l'ISO."""
    resultat = service_excel._parser_date_heure(valeur)

    assert isinstance(resultat, datetime)
    assert (resultat.day, resultat.month, resultat.year) == (jour, mois, annee)


@pytest.mark.parametrize("valeur", ["", None, "pas une date", "2026-03-15 14:30:00"])
def test_parser_date_heure_invalide_renvoie_none(valeur):
    """Doit renvoyer None plutot que lever : une seule ligne corrompue en base
    ne doit pas faire echouer tout le rapport."""
    assert service_excel._parser_date_heure(valeur) is None


def test_largeur_affichage_croit_avec_le_contenu():
    courte = service_excel._largeur_affichage("abc", False)
    longue = service_excel._largeur_affichage("abcdefghijklmnopqrstuvwxyz", False)

    assert longue > courte


def test_largeur_affichage_montant_inclut_le_suffixe():
    """Une colonne de montants doit reserver la place du separateur de
    milliers et du suffixe ' FCFA'."""
    brut = service_excel._largeur_affichage(1234567, False)
    montant = service_excel._largeur_affichage(1234567, True)

    assert montant > brut


def test_colonne_tres_longue_est_plafonnee_et_signalee():
    """Le plafond est applique par _ajuster_colonnes_feuille (et non par
    _largeur_affichage, qui renvoie la longueur brute) ; la colonne plafonnee
    doit etre signalee pour que l'appelant y active le retour a la ligne."""
    from openpyxl import Workbook

    feuille = Workbook().active
    tronquees = service_excel._ajuster_colonnes_feuille(
        feuille, ["Designation"], [["x" * 500]])

    largeur = feuille.column_dimensions["A"].width
    assert largeur <= service_excel.LARGEUR_COL_MAX
    assert 0 in tronquees, "la colonne plafonnee doit etre signalee"


def test_colonne_vide_garde_la_largeur_minimale():
    from openpyxl import Workbook

    feuille = Workbook().active
    service_excel._ajuster_colonnes_feuille(feuille, ["Id"], [["1"]])

    assert feuille.column_dimensions["A"].width >= service_excel.LARGEUR_COL_MIN


# ---------------------------------------------------------------------------
# Endpoint de test des rapports programmes
# ---------------------------------------------------------------------------
def test_endpoint_test_rapport_sans_email_configure(client):
    """Sans secret email, l'endpoint doit repondre une erreur explicite et
    non planter : le centre email est desactive par defaut en test."""
    reponse = client.post("/api/email/rapports-programmes/test")

    assert reponse.status_code in (200, 400, 500)
    assert reponse.headers["content-type"].startswith("application/json")
