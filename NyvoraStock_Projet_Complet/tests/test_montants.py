"""Tests du formatage des montants (FCFA et montant en toutes lettres).

Ce convertisseur est imprime sur chaque facture ("Arrêtée la présente facture
à la somme de : ..."). Une erreur ici est visible par le client final, et une
exception fait echouer toute la generation du PDF en 500.
"""

import pytest

from app.services.nombres import fcfa, montant_lettres_fcfa, nombre_en_lettres_fr


# ---------------------------------------------------------------------------
# Formatage numerique
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("valeur,attendu", [
    (0, "0 FCFA"),
    (1, "1 FCFA"),
    (1000, "1 000 FCFA"),
    (1234567, "1 234 567 FCFA"),
    (None, "0 FCFA"),
])
def test_fcfa_separe_les_milliers(valeur, attendu):
    assert fcfa(valeur) == attendu


def test_fcfa_arrondit_la_moitie_vers_le_haut():
    """Doit correspondre a Math.round() cote frontend, sinon l'apercu en
    direct et le PDF telecharge affichent deux montants differents."""
    assert fcfa(0.5) == "1 FCFA"
    assert fcfa(1.5) == "2 FCFA"
    assert fcfa(2.5) == "3 FCFA"      # et non 2, comme le ferait round() en Python
    assert fcfa(2.4) == "2 FCFA"


# ---------------------------------------------------------------------------
# Conversion en toutes lettres
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("valeur,attendu", [
    (0, "zéro"),
    (1, "un"),
    (7, "sept"),
    (16, "seize"),
    (20, "vingt"),
    (21, "vingt et un"),
    (70, "soixante-dix"),
    (71, "soixante et onze"),
    (80, "quatre-vingts"),
    (81, "quatre-vingt-un"),
    (90, "quatre-vingt-dix"),
    (91, "quatre-vingt-onze"),
    (100, "cent"),
    (200, "deux cents"),
    (201, "deux cent un"),
    (1000, "mille"),
    (2000, "deux mille"),
    (1_000_000, "un million"),
    (2_000_000, "deux millions"),
])
def test_nombre_en_lettres_cas_de_reference(valeur, attendu):
    assert nombre_en_lettres_fr(valeur) == attendu


def test_nombre_negatif():
    assert nombre_en_lettres_fr(-5) == "moins cinq"


def test_arrondi_coherent_avec_fcfa():
    assert nombre_en_lettres_fr(2.5) == "trois"


# ---------------------------------------------------------------------------
# Regression : les grands montants faisaient planter la facture
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("valeur", [
    1_000_000_000,
    1_500_000_000,
    999_999_999_999,
    1_000_000_000_000,
    999_999_999_999_999,
])
def test_grands_montants_ne_levent_pas_d_exception(valeur):
    """Avant correction, tout montant >= 1 milliard levait IndexError : le
    nombre de millions (> 999) etait passe a _trois_chiffres_en_lettres(), qui
    indexait _UNITES hors bornes. Resultat : HTTP 500 a la generation du PDF.
    """
    texte = nombre_en_lettres_fr(valeur)

    assert texte
    assert "million" in texte or "milliard" in texte or "billion" in texte


def test_un_milliard_est_nomme_correctement():
    assert nombre_en_lettres_fr(1_000_000_000) == "un milliard"
    assert nombre_en_lettres_fr(2_000_000_000) == "deux milliards"


def test_milliard_compose():
    assert nombre_en_lettres_fr(1_000_000_001) == "un milliard un"
    assert nombre_en_lettres_fr(2_500_000_000) == "deux milliards cinq cents millions"


def test_mille_reste_invariable():
    """'mille' ne prend jamais de 's', contrairement a million/milliard."""
    texte = nombre_en_lettres_fr(3000)

    assert texte == "trois mille"
    assert "milles" not in texte


# ---------------------------------------------------------------------------
# Rendu final imprime sur les documents
# ---------------------------------------------------------------------------
def test_montant_lettres_est_capitalise_et_suffixe():
    texte = montant_lettres_fcfa(1500)

    assert texte.startswith("Mille")
    assert texte.endswith(" francs CFA")


def test_montant_lettres_zero():
    assert montant_lettres_fcfa(0) == "Zéro francs CFA"


def test_montant_lettres_sur_grand_montant():
    texte = montant_lettres_fcfa(1_250_000_000)

    assert texte.startswith("Un milliard")
    assert texte.endswith(" francs CFA")
