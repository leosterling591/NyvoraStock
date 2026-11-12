"""Tests de generation des documents PDF.

Zone la plus complexe du code (mise en page configurable, totaux HT/TVA/IR,
montant en toutes lettres, numerotation sequentielle) et, jusqu'ici, sans
aucune couverture.

Ce qui est verifie :
  - les quatre documents produisent un PDF structurellement valide ;
  - la numerotation est sequentielle et par type ;
  - les regles metier des totaux (detail vs unique, documents sans totaux) ;
  - les entrees invalides sont rejetees proprement (400/404, pas de 500) ;
  - les cas limites qui cassent en silence : texte tres long, caracteres
    XML interdits, quantites decimales, montants enormes.
"""

import pytest

from app.services import pdf as service_pdf
from conftest import entetes_pdf

DOCUMENTS = [
    ("/api/documents/proforma", "facture_proforma.pdf"),
    ("/api/documents/bordereau", "bordereau_livraison.pdf"),
    ("/api/documents/facture-achat", "facture_achat.pdf"),
    ("/api/documents/garantie", "certificat_garantie.pdf"),
]


def charge_minimale(**extra):
    corps = {
        "clientNom": "Entreprise Cliente SARL",
        "clientAdresse": "123 rue du Commerce, Douala",
        "lignes": [
            {"designation": "Ordinateur portable", "quantite": 2, "prixUnitaire": 450000},
            {"designation": "Souris sans fil", "quantite": 5, "prixUnitaire": 7500},
        ],
    }
    corps.update(extra)
    return corps


# ---------------------------------------------------------------------------
# Generation nominale
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("chemin,nom_fichier", DOCUMENTS)
def test_document_genere_un_pdf_valide(client, chemin, nom_fichier):
    reponse = client.post(chemin, json=charge_minimale())

    entetes_pdf(reponse)
    assert nom_fichier in reponse.headers["content-disposition"]


@pytest.mark.parametrize("chemin,_nom", DOCUMENTS)
def test_document_accepte_un_article_hors_catalogue(client, chemin, _nom):
    """Une designation libre doit suffire : pas besoin que l'article existe
    dans le catalogue produits."""
    reponse = client.post(chemin, json=charge_minimale(
        lignes=[{"designation": "Prestation sur mesure", "quantite": 1, "prixUnitaire": 125000}]
    ))

    entetes_pdf(reponse)


def test_document_depuis_un_produit_du_catalogue(client, produit):
    """Ancien format (produitId + quantite) : toujours supporte."""
    reponse = client.post("/api/documents/proforma", json={
        "produitId": produit["id"],
        "quantite": 3,
        "clientNom": "Client catalogue",
    })

    entetes_pdf(reponse)


# ---------------------------------------------------------------------------
# Numerotation  (format NNN/MM/AAAA)
# ---------------------------------------------------------------------------
def compteur(numero):
    """Extrait NNN de 'NNN/MM/AAAA'."""
    return int(numero.split("/")[0])


def test_numerotation_sequentielle_par_type():
    premier = service_pdf.prochain_numero_document("proforma")
    second = service_pdf.prochain_numero_document("proforma")

    assert premier != second, "deux documents ne doivent jamais porter le meme numero"
    assert compteur(second) == compteur(premier) + 1


def test_numerotation_au_format_registre():
    numero = service_pdf.prochain_numero_document("proforma")

    parties = numero.split("/")
    assert len(parties) == 3, "format attendu NNN/MM/AAAA"
    assert len(parties[0]) >= 3, "le compteur est zero-pade sur 3 chiffres"
    assert 1 <= int(parties[1]) <= 12
    assert len(parties[2]) == 4


def test_numerotation_independante_entre_types():
    """Un bordereau ne doit pas consommer la numerotation des proformas."""
    avant = service_pdf.prochain_numero_document("proforma")
    service_pdf.prochain_numero_document("bordereau")
    service_pdf.prochain_numero_document("bordereau")
    apres = service_pdf.prochain_numero_document("proforma")

    assert compteur(apres) == compteur(avant) + 1


# ---------------------------------------------------------------------------
# Totaux
# ---------------------------------------------------------------------------
def test_proforma_detail_et_unique_different(client):
    """detailTvaIr change la composition du pied de page : les deux rendus ne
    peuvent pas etre identiques."""
    detail = client.post("/api/documents/proforma", json=charge_minimale(detailTvaIr=True))
    unique = client.post("/api/documents/proforma", json=charge_minimale(detailTvaIr=False))

    entetes_pdf(detail)
    entetes_pdf(unique)
    assert detail.content != unique.content


def test_build_document_pdf_sans_totaux():
    """afficher_totaux=False (bordereau, garantie) doit rester valide meme
    avec un montant HT a zero."""
    contenu = service_pdf.build_document_pdf(
        "BORDEREAU DE LIVRAISON", "BL-0001", "2026-01-01",
        "Client", "Adresse",
        ["Designation", "Qte"], [["Article", "1"]],
        0, 19.25, 5.5, "",
        afficher_totaux=False,
        type_document="bordereau",
    )

    assert contenu.startswith(b"%PDF-")
    assert contenu.rstrip().endswith(b"%%EOF")


# ---------------------------------------------------------------------------
# Entrees invalides : doivent produire une erreur claire, jamais un 500
# ---------------------------------------------------------------------------
def test_document_sans_ligne_ni_produit_est_refuse(client):
    reponse = client.post("/api/documents/proforma", json={"clientNom": "X"})

    assert reponse.status_code == 400
    assert "ligne" in reponse.text.lower() or "produit" in reponse.text.lower()


def test_document_sur_produit_inexistant_renvoie_404(client):
    reponse = client.post("/api/documents/proforma", json={
        "produitId": 99_999_999, "quantite": 1, "clientNom": "X",
    })

    assert reponse.status_code == 404


def test_designation_vide_est_refusee(client):
    """400 et non 422 : l'application convertit les erreurs de validation en
    message simple (voir erreur_validation_simplifiee dans app/main.py)."""
    reponse = client.post("/api/documents/proforma", json=charge_minimale(
        lignes=[{"designation": "   ", "quantite": 1, "prixUnitaire": 1000}]
    ))

    assert reponse.status_code == 400


def test_quantite_negative_est_refusee(client):
    reponse = client.post("/api/documents/proforma", json=charge_minimale(
        lignes=[{"designation": "Article", "quantite": -3, "prixUnitaire": 1000}]
    ))

    assert reponse.status_code == 400


# ---------------------------------------------------------------------------
# Cas limites : c'est ici que la generation PDF casse en silence
# ---------------------------------------------------------------------------
def test_caracteres_xml_speciaux_ne_cassent_pas_le_rendu(client):
    """reportlab interprete un sous-jeu de HTML dans les Paragraph : un '&'
    ou un '<' non echappe fait exploser la generation."""
    reponse = client.post("/api/documents/proforma", json=charge_minimale(
        clientNom="Durand & Fils <SARL>",
        lignes=[{"designation": 'Cable "HDMI" <2m> & adaptateur',
                 "quantite": 1, "prixUnitaire": 5000}],
    ))

    entetes_pdf(reponse)


def test_designation_tres_longue_ne_casse_pas_la_mise_en_page(client):
    reponse = client.post("/api/documents/proforma", json=charge_minimale(
        lignes=[{"designation": "Article " + "tres long " * 60,
                 "quantite": 1, "prixUnitaire": 1000}]
    ))

    entetes_pdf(reponse)


def test_nombreuses_lignes_declenchent_la_pagination(client):
    """40 lignes forcent un document multi-pages : le pied de page et les
    totaux doivent survivre au saut de page."""
    lignes = [
        {"designation": "Article numero %d" % i, "quantite": i + 1, "prixUnitaire": 1000 * (i + 1)}
        for i in range(40)
    ]
    reponse = client.post("/api/documents/proforma", json=charge_minimale(lignes=lignes))

    entetes_pdf(reponse)
    assert len(reponse.content) > 5000


def test_quantites_decimales_acceptees(client):
    reponse = client.post("/api/documents/proforma", json=charge_minimale(
        lignes=[{"designation": "Cable au metre", "quantite": 2.5, "prixUnitaire": 1200}]
    ))

    entetes_pdf(reponse)


def test_montant_tres_grand_ne_deborde_pas(client):
    """Regression : tout montant >= 1 milliard faisait tomber la generation en
    500 (IndexError dans le convertisseur en toutes lettres, qui ne connaissait
    que les millions). Un marche public a 12 chiffres est parfaitement
    atteignable en FCFA."""
    reponse = client.post("/api/documents/proforma", json=charge_minimale(
        lignes=[{"designation": "Marche public", "quantite": 1, "prixUnitaire": 999_999_999_999}]
    ))

    entetes_pdf(reponse)


def test_garantie_avec_duree_personnalisee(client):
    defaut = client.post("/api/documents/garantie", json=charge_minimale())
    personnalisee = client.post("/api/documents/garantie",
                                json=charge_minimale(dureeGarantie="36 mois"))

    entetes_pdf(defaut)
    entetes_pdf(personnalisee)
    assert defaut.content != personnalisee.content


# ---------------------------------------------------------------------------
# Rapport PDF generique (build_pdf)
# ---------------------------------------------------------------------------
def test_build_pdf_tableau_simple():
    contenu = service_pdf.build_pdf(
        "Etat du stock",
        ["Periode : janvier 2026", "Genere par : testeur"],
        ["Produit", "Quantite", "Valeur"],
        [["Clavier", "12", "60 000"], ["Ecran", "4", "320 000"]],
        total_label="Total", total_value="380 000 FCFA",
        footer="Document genere automatiquement",
    )

    assert contenu.startswith(b"%PDF-")
    assert contenu.rstrip().endswith(b"%%EOF")


def test_build_pdf_sans_aucune_ligne():
    """Un rapport sur une periode vide ne doit pas lever d'exception."""
    contenu = service_pdf.build_pdf("Rapport vide", ["Aucun mouvement"], [], [])

    assert contenu.startswith(b"%PDF-")


def test_esc_html_neutralise_le_balisage():
    assert service_pdf.esc_html("a & b") == "a &amp; b"
    assert service_pdf.esc_html("<b>x</b>") == "&lt;b&gt;x&lt;/b&gt;"
    assert service_pdf.esc_html(None) == ""
