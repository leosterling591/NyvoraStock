"""Tests de l'interface servie par l'API.

Depuis le decoupage, frontend.html ne contient plus que le balisage : son CSS
et son JavaScript sont des fichiers separes sous assets/. Si l'un d'eux n'est
pas servi, l'application affiche une page blanche -- panne totale et
silencieuse cote serveur. Ces tests verrouillent donc :

  - la page d'accueil est servie ;
  - chaque fichier reference par la page existe et est servi ;
  - l'ordre de chargement des scripts est preserve (portee globale partagee :
    l'ordre est significatif) ;
  - les assets restent accessibles SANS authentification, sinon l'ecran de
    connexion lui-meme ne peut pas s'afficher.
"""

import re

import pytest

from app.config import RESOURCE_DIR

HTML = (RESOURCE_DIR / "frontend.html").read_text(encoding="utf-8")

SCRIPTS = re.findall(r'<script src="(assets/js/[^"]+)"', HTML)
FEUILLES = re.findall(r'<link rel="stylesheet" href="(assets/css/[^"]+)"', HTML)


def test_la_page_est_servie(client):
    reponse = client.get("/")

    assert reponse.status_code == 200
    assert "text/html" in reponse.headers["content-type"]
    assert "<html" in reponse.text.lower()


def test_le_html_ne_contient_plus_de_gros_bloc_inline():
    """Garde-fou anti-regression : si quelqu'un recolle du CSS ou du JS dans
    la page, on repart vers le fichier unique de 8000 lignes."""
    assert len(HTML.splitlines()) < 400, "frontend.html doit rester un simple squelette"


def test_les_scripts_sont_references():
    assert len(SCRIPTS) >= 30, "le JavaScript doit etre decoupe en modules"


def test_les_styles_sont_references():
    assert FEUILLES, "la feuille de style doit etre externalisee"


@pytest.mark.parametrize("chemin", SCRIPTS + FEUILLES)
def test_chaque_asset_existe_sur_disque(chemin):
    fichier = RESOURCE_DIR / chemin

    assert fichier.is_file(), "%s est reference par la page mais absent" % chemin
    assert fichier.stat().st_size > 0


@pytest.mark.parametrize("chemin", SCRIPTS + FEUILLES)
def test_chaque_asset_est_servi_par_l_api(client, chemin):
    reponse = client.get("/" + chemin)

    assert reponse.status_code == 200, "%s n'est pas servi" % chemin
    assert reponse.content


def test_les_assets_sont_accessibles_sans_jeton(client):
    """L'ecran de connexion a besoin du CSS et du JS AVANT toute session."""
    reponse = client.get("/" + SCRIPTS[0], headers={"Authorization": ""})

    assert reponse.status_code == 200


def test_ordre_de_chargement_preserve():
    """Les modules sont des scripts classiques qui partagent la portee
    globale : ils doivent etre charges dans l'ordre de leur numero."""
    numeros = [int(re.search(r"/(\d+)-", s).group(1)) for s in SCRIPTS]

    assert numeros == sorted(numeros), "l'ordre des scripts a ete casse"


def test_pas_de_module_es():
    """type="module" casserait a la fois la portee globale partagee entre les
    fichiers et l'ouverture de la page en double-clic (file://)."""
    balises = re.findall(r"<script\b[^>]*>", HTML)

    modules = [b for b in balises if "type=" in b and "module" in b]
    assert not modules, "balise <script type=\"module\"> interdite : %s" % modules


def test_asset_inexistant_renvoie_404(client):
    reponse = client.get("/assets/js/ce-fichier-nexiste-pas.js")

    assert reponse.status_code == 404


def test_pas_de_traversee_de_repertoire(client):
    """Le montage statique ne doit pas permettre de remonter hors de assets/."""
    reponse = client.get("/assets/../db.py")

    assert reponse.status_code in (404, 400, 403)
    assert "sqlite3" not in reponse.text
