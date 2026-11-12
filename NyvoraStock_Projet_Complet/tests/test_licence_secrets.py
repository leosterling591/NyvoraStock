"""Tests du systeme de licence et de la resolution des secrets.

Le secret de signature a ete SORTI du code source (il etait ecrit en clair
dans licence.py) et remplace par une resolution via secret_store, avec un
mecanisme de rotation. Ces tests verrouillent les trois proprietes qui
comptent :

  1. aucun secret en dur ne subsiste dans les sources ;
  2. une cle signee avec le secret courant est acceptee ;
  3. une cle signee avec un secret inconnu est refusee -- sinon n'importe
     qui pourrait fabriquer ses propres licences.
"""

import hashlib
import importlib
import os
import re

import pytest

import licence
import secret_store
from app.config import RESOURCE_DIR


# ---------------------------------------------------------------------------
# Aucun secret ne doit rester dans le code source
# ---------------------------------------------------------------------------
# Code livre au client : c'est lui qui ne doit contenir aucune constante
# ressemblant a une cle.
FICHIERS_APPLICATION = (
    list(RESOURCE_DIR.glob("*.py"))
    + list((RESOURCE_DIR / "app").rglob("*.py"))
)

# Pour la recherche par empreinte, on inclut aussi les tests : un secret
# recolle dans un test serait tout aussi expose.
FICHIERS_SOURCE = FICHIERS_APPLICATION + list((RESOURCE_DIR / "tests").glob("*.py"))

# Empreintes SHA-256 des secrets qui etaient ecrits en clair avant la rotation
# (cle de signature des licences, mot de passe d'application Gmail).
#
# On stocke les EMPREINTES et non les valeurs : ecrire les secrets ici, meme
# pour les chercher, reviendrait a les remettre dans le depot -- exactement
# le probleme que ce test est cense empecher.
EMPREINTES_SECRETS_HISTORIQUES = {
    "590485f828dc31381575fe14ec677e3423264e884f951b3fca3b4e5deec7a380": "cle de signature des licences",
    "1244ec6e78dd709bd9e4ec1299a2042463ea1e35bff25b7409637e0c31195c6d": "mot de passe d'application Gmail",
}

# Jetons susceptibles d'etre un secret : hexa long, ou suite alphanumerique
# compacte du genre mot de passe d'application.
MOTIF_JETON = re.compile(r"""["']([A-Za-z0-9+/=_-]{12,128})["']""")


def jetons_du_fichier(fichier):
    texte = fichier.read_text(encoding="utf-8", errors="replace")
    for ligne in texte.splitlines():
        if ligne.lstrip().startswith("#"):
            continue
        for jeton in MOTIF_JETON.findall(ligne):
            yield jeton


def test_aucun_secret_historique_dans_les_sources():
    """Les valeurs exposees ne doivent reapparaitre nulle part, y compris
    dans les tests eux-memes ou dans un commentaire recolle par megarde."""
    coupables = []
    for fichier in FICHIERS_SOURCE:
        for jeton in jetons_du_fichier(fichier):
            empreinte = hashlib.sha256(jeton.encode()).hexdigest()
            if empreinte in EMPREINTES_SECRETS_HISTORIQUES:
                coupables.append(
                    "%s : %s" % (fichier.name, EMPREINTES_SECRETS_HISTORIQUES[empreinte])
                )

    assert not coupables, "secret en clair retrouve -> %s" % coupables


def test_pas_de_cle_hexadecimale_longue_en_dur():
    """Garde-fou generique sur le code livre : une constante de 64 caracteres
    hex y est presque toujours un secret recolle par erreur.

    Les tests sont exclus : ils manipulent legitimement des empreintes
    SHA-256 et des cles factices.
    """
    motif = re.compile(r"""["'][0-9a-f]{64}["']""")
    coupables = []
    for fichier in FICHIERS_APPLICATION:
        texte = fichier.read_text(encoding="utf-8", errors="replace")
        for ligne in texte.splitlines():
            if ligne.lstrip().startswith("#"):
                continue
            if motif.search(ligne):
                coupables.append("%s: %s" % (fichier.name, ligne.strip()[:80]))

    assert not coupables, "cle potentiellement en dur : %s" % coupables


# ---------------------------------------------------------------------------
# Resolution des secrets
# ---------------------------------------------------------------------------
def test_variable_d_environnement_prioritaire(monkeypatch):
    monkeypatch.setenv("NYVORA_TEST_SECRET", "valeur-environnement")

    assert secret_store.get_secret("NYVORA_TEST_SECRET") == "valeur-environnement"


def test_secret_absent_renvoie_le_defaut():
    assert secret_store.get_secret("NYVORA_SECRET_QUI_NEXISTE_PAS") == ""
    assert secret_store.get_secret("NYVORA_SECRET_QUI_NEXISTE_PAS", "repli") == "repli"


def test_secret_absent_est_signale():
    assert secret_store.secret_absent("NYVORA_SECRET_QUI_NEXISTE_PAS")


def test_require_secret_donne_un_message_actionnable():
    with pytest.raises(secret_store.SecretManquant) as erreur:
        secret_store.require_secret("NYVORA_SECRET_QUI_NEXISTE_PAS")

    message = str(erreur.value)
    assert "NYVORA_SECRET_QUI_NEXISTE_PAS" in message
    assert "secrets.env" in message, "le message doit dire ou mettre le secret"


# ---------------------------------------------------------------------------
# Signature et verification des cles
# ---------------------------------------------------------------------------
def test_secret_de_licence_est_configure_en_test():
    assert not licence.secret_non_configure()


def test_cle_generee_est_acceptee():
    cle = licence.generer_cle(jours=30)
    resultat = licence.analyser_cle(cle)

    assert resultat["valide"], resultat.get("erreur")


def test_cle_illimitee():
    resultat = licence.analyser_cle(licence.generer_cle(illimitee=True))

    assert resultat["valide"]
    assert resultat["illimitee"]


def test_deux_cles_identiques_dans_leurs_parametres_restent_distinctes():
    """Un nonce garantit l'unicite : deux cles de meme duree ne doivent pas
    se ressembler, sinon elles seraient interchangeables."""
    assert licence.generer_cle(jours=30) != licence.generer_cle(jours=30)


def test_cle_signee_avec_un_autre_secret_est_refusee(monkeypatch):
    """Le coeur de la protection : sans le bon secret, impossible de
    fabriquer une licence valide."""
    monkeypatch.setenv("NYVORA_LICENCE_SECRET", "f" * 64)
    importlib.reload(licence)
    cle_pirate = licence.generer_cle(jours=30)

    monkeypatch.undo()
    importlib.reload(licence)
    resultat = licence.analyser_cle(cle_pirate)

    assert not resultat["valide"]


@pytest.mark.parametrize("cle", ["", "   ", "NYVR-XXXX", "n'importe quoi", "NYVR-" + "A" * 40])
def test_cle_malformee_est_refusee_proprement(cle):
    resultat = licence.analyser_cle(cle)

    assert not resultat["valide"]
    assert resultat["erreur"], "un message d'erreur lisible est attendu"


def test_cle_tolere_les_fautes_de_frappe_courantes():
    """L'alphabet base32 ne contient ni 0 ni 1 : un '0' tape a la place d'un
    'O' doit etre corrige, pas rejete."""
    cle = licence.generer_cle(jours=30)
    saisie = cle.replace("O", "0").replace("I", "1")

    assert licence.analyser_cle(saisie)["valide"]


def test_cle_insensible_au_formatage():
    cle = licence.generer_cle(jours=30)

    sans_tirets = cle.replace("-", "")
    avec_espaces = cle.replace("-", " ")

    assert licence.analyser_cle(sans_tirets)["valide"]
    assert licence.analyser_cle(avec_espaces)["valide"]


# ---------------------------------------------------------------------------
# Rotation
# ---------------------------------------------------------------------------
def test_ancien_secret_reste_accepte_pendant_la_rotation(monkeypatch):
    """Une rotation ne doit pas invalider d'un coup toutes les licences deja
    vendues : l'ancien secret reste accepte EN VERIFICATION."""
    ancien = "a" * 64
    nouveau = "b" * 64

    monkeypatch.setenv("NYVORA_LICENCE_SECRET", ancien)
    importlib.reload(licence)
    cle_ancienne = licence.generer_cle(jours=30)

    monkeypatch.setenv("NYVORA_LICENCE_SECRET", nouveau)
    monkeypatch.setenv("NYVORA_LICENCE_SECRET_PRECEDENT", ancien)
    importlib.reload(licence)

    assert licence.analyser_cle(cle_ancienne)["valide"], "licence deja vendue invalidee"
    assert licence.analyser_cle(licence.generer_cle(jours=30))["valide"]

    monkeypatch.undo()
    importlib.reload(licence)


def test_secret_precedent_ne_sert_pas_a_fabriquer(monkeypatch):
    """Apres rotation, les NOUVELLES cles doivent porter le nouveau secret :
    si on retire l'ancien, elles restent valides."""
    ancien, nouveau = "c" * 64, "d" * 64

    monkeypatch.setenv("NYVORA_LICENCE_SECRET", nouveau)
    monkeypatch.setenv("NYVORA_LICENCE_SECRET_PRECEDENT", ancien)
    importlib.reload(licence)
    cle_neuve = licence.generer_cle(jours=30)

    monkeypatch.delenv("NYVORA_LICENCE_SECRET_PRECEDENT")
    importlib.reload(licence)

    assert licence.analyser_cle(cle_neuve)["valide"]

    monkeypatch.undo()
    importlib.reload(licence)


def test_sans_secret_la_verification_echoue_avec_un_message_clair(monkeypatch):
    """Installation mal configuree : il faut le dire, et surtout ne pas
    laisser croire au client que sa cle est fausse."""
    cle = licence.generer_cle(jours=30)

    monkeypatch.setenv("NYVORA_LICENCE_SECRET", "")
    monkeypatch.setenv("NYVORA_SECRETS_FILE", str(RESOURCE_DIR / "fichier-absent.env"))
    importlib.reload(licence)

    resultat = licence.analyser_cle(cle)

    assert not resultat["valide"]
    assert "secret" in resultat["erreur"].lower()

    monkeypatch.undo()
    importlib.reload(licence)


# ---------------------------------------------------------------------------
# Centre email sans identifiants
# ---------------------------------------------------------------------------
def test_email_se_desactive_sans_secret():
    """Sans NYVORA_EMAIL_APP_PASSWORD, le centre email doit s'annoncer
    inactif plutot que de tenter des connexions vouees a echouer."""
    from app.services import emailing

    assert not emailing.email_configure()
    assert emailing.charger_parametres_email()["actif"] is False


def test_envoi_email_sans_secret_donne_une_erreur_explicite():
    from app.services import emailing

    with pytest.raises(RuntimeError) as erreur:
        emailing._mot_de_passe_email({"motDePasseChiffre": ""})

    assert "NYVORA_EMAIL_APP_PASSWORD" in str(erreur.value)
