"""Tests des exports de donnees et des endpoints de reporting.

L'export est la porte de sortie des donnees du client : s'il renvoie une
liste tronquee ou un total faux, l'erreur se propage dans sa comptabilite
sans que rien ne signale le probleme.

Points sensibles couverts ici :
  - /api/mouvements est PAGINE, /api/mouvements/export ne l'est PAS
    (regression facile a reintroduire, cf. CORRECTIFS_PERFORMANCE_1M.md) ;
  - les filtres (type, periode) s'appliquent aussi a l'export ;
  - les bornes de pagination sont validees ;
  - le journal et le tableau de bord repondent une structure stable.
"""

import pytest


def creer_mouvement(client, produit, type_mouvement="ENTREE", quantite=2):
    reponse = client.post("/api/mouvements", json={
        "produitId": produit["id"],
        "type": type_mouvement,
        "quantite": quantite,
        "motif": "Test export",
    })
    assert reponse.status_code == 200, reponse.text
    return reponse.json()


# ---------------------------------------------------------------------------
# Pagination vs export complet
# ---------------------------------------------------------------------------
def test_liste_mouvements_est_paginee(client, produit):
    for _ in range(3):
        creer_mouvement(client, produit)

    reponse = client.get("/api/mouvements", params={"limit": 2})

    assert reponse.status_code == 200
    corps = reponse.json()
    assert set(corps) >= {"items", "total"}
    assert len(corps["items"]) <= 2
    assert corps["total"] >= 3, "le total doit compter au-dela de la page"


def test_export_ignore_la_pagination(client, produit):
    """Regression : l'export doit renvoyer TOUTES les lignes, sinon un client
    qui exporte sa comptabilite en perd silencieusement une partie."""
    for _ in range(3):
        creer_mouvement(client, produit)

    page = client.get("/api/mouvements", params={"limit": 1}).json()
    export = client.get("/api/mouvements/export").json()

    assert len(page["items"]) == 1
    assert len(export["items"]) == export["total"]
    assert export["total"] >= page["total"]


def test_export_respecte_le_filtre_de_type(client, produit):
    creer_mouvement(client, produit, "ENTREE", 5)
    creer_mouvement(client, produit, "SORTIE", 1)

    export = client.get("/api/mouvements/export", params={"type": "SORTIE"}).json()

    assert export["items"], "aucune sortie exportee"
    for item in export["items"]:
        assert item["type"] == "SORTIE"


def test_export_respecte_le_filtre_de_periode(client, produit):
    creer_mouvement(client, produit)

    futur = client.get("/api/mouvements/export", params={"depuis": "2999-01-01"}).json()

    assert futur["total"] == 0
    assert futur["items"] == []


def test_export_sur_base_vide_renvoie_une_structure_valide(client):
    """Zero resultat n'est pas une erreur : la structure doit rester la meme."""
    export = client.get("/api/mouvements/export", params={"depuis": "2999-12-31"}).json()

    assert export["items"] == []
    assert export["total"] == 0


# ---------------------------------------------------------------------------
# Validation des parametres de pagination
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("params", [
    {"limit": 0},
    {"limit": -1},
    {"limit": 99999},
    {"offset": -5},
])
def test_pagination_hors_bornes_est_refusee(client, params):
    reponse = client.get("/api/mouvements", params=params)

    assert reponse.status_code == 400, "doit etre rejete, pas silencieusement corrige"


def test_offset_deplace_la_fenetre(client, produit):
    for _ in range(3):
        creer_mouvement(client, produit)

    premiere = client.get("/api/mouvements", params={"limit": 1, "offset": 0}).json()
    seconde = client.get("/api/mouvements", params={"limit": 1, "offset": 1}).json()

    assert premiere["items"] != seconde["items"]


# ---------------------------------------------------------------------------
# Rapport de periode
# ---------------------------------------------------------------------------
def test_rapport_periode_renvoie_un_agregat(client, produit):
    creer_mouvement(client, produit)

    reponse = client.get("/api/rapports/periode", params={"depuis": "2000-01-01"})

    assert reponse.status_code == 200
    assert isinstance(reponse.json(), dict)


def test_rapport_periode_date_invalide_est_refusee(client):
    reponse = client.get("/api/rapports/periode", params={"depuis": "pas-une-date"})

    assert reponse.status_code == 400
    assert "date" in reponse.text.lower()


def test_rapport_periode_sans_parametre_est_refuse(client):
    reponse = client.get("/api/rapports/periode")

    assert reponse.status_code == 400


# ---------------------------------------------------------------------------
# Journal et tableau de bord
# ---------------------------------------------------------------------------
def test_journal_trace_les_actions(client, produit):
    """Chaque ecriture doit laisser une trace : c'est la piste d'audit."""
    reponse = client.get("/api/journal")

    assert reponse.status_code == 200
    corps = reponse.json()
    entrees = corps if isinstance(corps, list) else corps.get("items", [])
    assert entrees, "le journal ne doit pas etre vide apres des ecritures"


def test_generation_document_est_journalisee(client):
    client.post("/api/documents/proforma", json={
        "clientNom": "Client journalise",
        "lignes": [{"designation": "Article", "quantite": 1, "prixUnitaire": 1000}],
    })

    corps = client.get("/api/journal").json()
    entrees = corps if isinstance(corps, list) else corps.get("items", [])
    texte = " ".join(str(e) for e in entrees)

    assert "DOCUMENT" in texte or "proforma" in texte.lower()


def test_dashboard_renvoie_des_statistiques(client, produit):
    reponse = client.get("/api/dashboard")

    assert reponse.status_code == 200
    assert isinstance(reponse.json(), dict)


# ---------------------------------------------------------------------------
# Controle d'acces sur les exports
# ---------------------------------------------------------------------------
def test_export_refuse_sans_jeton(client):
    reponse = client.get("/api/mouvements/export", headers={"Authorization": ""})

    assert reponse.status_code in (401, 403), "un export ne doit jamais etre anonyme"


def test_journal_refuse_sans_jeton(client):
    reponse = client.get("/api/journal", headers={"Authorization": ""})

    assert reponse.status_code in (401, 403)
