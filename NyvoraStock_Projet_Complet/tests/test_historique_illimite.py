"""Historique illimite des entrees/sorties de stock.

  - plus aucun plafond (l'ancien "Tout afficher" s'arretait a 2000 lignes) : tout
    l'historique se parcourt page par page, par offset ou en lecture continue (`avant`) ;
  - une liste parcourue reste figee sur son `ancre` meme si des mouvements arrivent ;
  - chaque filtre de l'historique, les rapports et l'IA passent par un index (le cout
    ne depend pas de la taille de l'historique) ;
  - le tableau de bord lit des cumuls tenus a jour par la base, jamais tout l'historique.
"""

import uuid
from datetime import datetime, timedelta

import pytest

import db
from app import core


def _nouveau_produit(client, nom=None, prix_vente=1500):
    charge = {
        "nom": nom or "Hist %s" % uuid.uuid4().hex[:8],
        "categorie": "Cat %s" % uuid.uuid4().hex[:8],
        "quantite": 10_000, "quantiteMin": 1, "quantiteMax": 1_000_000,
        "prixAchat": 1000, "prixVente": prix_vente, "fournisseur": "Fournisseur hist",
    }
    reponse = client.post("/api/produits", json=charge)
    assert reponse.status_code == 200, reponse.text
    return reponse.json()


def _inserer(produit, n, type_="SORTIE", jour="15/03/2001", fournisseur="Client Z", motif="Vente"):
    """Insere n mouvements directement en base (bien plus rapide que n appels a l'API)."""
    with db.transaction() as conn:
        base_id = conn.execute("SELECT COALESCE(MAX(id), 0) FROM mouvements").fetchone()[0]
        base_ordre = conn.execute("SELECT COALESCE(MAX(ordre), -1) FROM mouvements").fetchone()[0]
        conn.executemany(
            "INSERT INTO mouvements (id, ordre, dateHeure, type, produitId, produitNom, quantite, "
            "fournisseur, coutTotal, motif, utilisateur) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            [(base_id + i + 1, base_ordre + i + 1,
              f"{jour} {i // 3600 % 24:02d}:{i // 60 % 60:02d}:{i % 60:02d}", type_,
              produit["id"], produit["nom"], 1 + i % 5, fournisseur, 0, motif, "testeur")
             for i in range(n)],
        )
        return [base_id + i + 1 for i in range(n)]


def _page(client, **params):
    reponse = client.get("/api/mouvements", params=params)
    assert reponse.status_code == 200, reponse.text
    return reponse.json()


def _plan(sql, params=()):
    return " | ".join(r[3] for r in db.get_conn().execute("EXPLAIN QUERY PLAN " + sql, params).fetchall())


# ---------------------------------------------------------------------------
# Plus de plafond a 2000 lignes
# ---------------------------------------------------------------------------
def test_historique_entier_parcouru_au_dela_de_2000_lignes(client):
    produit = _nouveau_produit(client)
    ids = _inserer(produit, 2345)
    filtre = {"type": "SORTIE", "categorie": produit["categorie"], "limit": 100}

    premiere = _page(client, offset=0, **filtre)
    assert premiere["total"] == 2345

    # Lecture continue, page apres page, comme le defilement de l'historique.
    vus, avant = [], None
    while True:
        params = dict(filtre, ancre=premiere["ancre"], compter="false", offset=0)
        if avant is not None:
            params["avant"] = avant
        page = _page(client, **params)
        assert page["total"] is None, "compter=false : le total n'est pas recalcule"
        if not page["items"]:
            break
        vus += [m["id"] for m in page["items"]]
        avant = page["items"][-1]["ordre"]

    assert len(vus) == 2345 and len(set(vus)) == 2345
    assert vus == sorted(ids, reverse=True), "du plus recent au plus ancien, sans trou ni doublon"

    # Acces direct a n'importe quelle profondeur (glisser la barre de defilement).
    fin = _page(client, offset=2300, ancre=premiere["ancre"], **filtre)
    assert [m["id"] for m in fin["items"]] == vus[2300:]


def test_ancre_fige_la_liste_pendant_qu_on_la_parcourt(client):
    produit = _nouveau_produit(client)
    _inserer(produit, 250)
    filtre = {"type": "SORTIE", "categorie": produit["categorie"], "limit": 100}
    debut = _page(client, offset=0, **filtre)
    attendu = [m["id"] for m in _page(client, offset=100, ancre=debut["ancre"], **filtre)["items"]]

    _inserer(produit, 7)  # d'autres postes enregistrent des sorties pendant la lecture

    page2 = _page(client, offset=100, ancre=debut["ancre"], **filtre)
    assert [m["id"] for m in page2["items"]] == attendu, "les pages suivantes ne se decalent pas"
    assert page2["total"] == 250
    assert _page(client, offset=0, **filtre)["total"] == 257, "sans ancre, les nouveaux mouvements apparaissent"


def test_page_au_dela_de_la_fin_et_liste_vide(client):
    produit = _nouveau_produit(client)
    _inserer(produit, 3)
    vide = _page(client, type="SORTIE", categorie=produit["categorie"], offset=50, limit=100)
    assert vide["items"] == [] and vide["total"] == 3
    rien = _page(client, type="SORTIE", categorie="Categorie inexistante %s" % uuid.uuid4().hex, limit=100)
    assert rien == {"items": [], "total": 0, "ancre": rien["ancre"]}


# ---------------------------------------------------------------------------
# Filtres
# ---------------------------------------------------------------------------
def test_filtre_par_jour(client):
    produit = _nouveau_produit(client)
    _inserer(produit, 4, jour="02/01/2002")
    _inserer(produit, 6, jour="03/01/2002")
    filtre = {"type": "SORTIE", "categorie": produit["categorie"], "limit": 100}

    jour = _page(client, date="2002-01-03", **filtre)
    assert jour["total"] == 6
    assert all(m["dateHeure"].startswith("03/01/2002") for m in jour["items"])
    assert _page(client, date="pas-une-date", **filtre)["total"] == 10, "date invalide ignoree, pas d'erreur"


def test_recherche_multi_mots_type_categorie_et_caracteres_speciaux(client):
    produit = _nouveau_produit(client, nom="Lait 50%_promo " + uuid.uuid4().hex[:6])
    leurre = _nouveau_produit(client, nom="Lait 50x promo " + uuid.uuid4().hex[:6])
    _inserer(produit, 2, fournisseur="Boutique Alpha")
    _inserer(leurre, 3, fournisseur="Boutique Beta")

    def total(q, cat=None):
        return _page(client, type="SORTIE", q=q, categorie=cat, limit=100)["total"]

    assert total("alpha LAIT", produit["categorie"]) == 2, "plusieurs mots, insensible a la casse"
    assert total("50%_", None) == 2, "% et _ sont cherches tels quels"
    assert total("sortie", leurre["categorie"]) == 3, "le type fait partie du texte cherche"
    assert total(leurre["categorie"].split()[1], None) == 3, "la categorie du produit aussi"


# ---------------------------------------------------------------------------
# Index : le cout ne depend pas de la taille de l'historique
# ---------------------------------------------------------------------------
def test_index_de_l_historique():
    noms = {r[0] for r in db.get_conn().execute(
        "SELECT name FROM sqlite_master WHERE type = 'index' AND tbl_name = 'mouvements'")}
    assert {"idx_mouvements_ordre", "idx_mouvements_type_ordre", "idx_mouvements_produit_type_ordre",
            "idx_mouvements_jour_type_ordre"} <= noms
    assert not noms & {"idx_mouvements_produitId", "idx_mouvements_dateHeure"}, "index remplaces supprimes"


@pytest.mark.parametrize("sql, params, index", [
    # Filtre par jour : l'expression doit rester identique a celle de l'index.
    (f"SELECT m.id FROM mouvements m WHERE m.type = ? AND +m.ordre <= ? AND {db._DATE_EXPR_M} = ? "
     "ORDER BY m.ordre DESC LIMIT 100", ("SORTIE", 10, "20020103"), "idx_mouvements_jour_type_ordre"),
    # Lecture continue : on se place directement apres la derniere ligne recue.
    ("SELECT m.id FROM mouvements m WHERE m.type = ? AND +m.ordre <= ? AND m.ordre < ? "
     "ORDER BY m.ordre DESC LIMIT 100", ("SORTIE", 10, 5), "idx_mouvements_type_ordre (type=? AND ordre<?)"),
    ("SELECT COUNT(*) FROM mouvements m WHERE m.type = ? AND m.produitId IN "
     "(SELECT id FROM produits WHERE categorie = ?)", ("SORTIE", "x"), "idx_mouvements_produit_type_ordre"),
    (f"SELECT m.id FROM mouvements m WHERE {db._DATE_EXPR_M} >= ? ORDER BY +m.ordre DESC",
     ("20020101",), "idx_mouvements_jour_type_ordre"),
    (f"SELECT produitNom, SUM(quantite) FROM mouvements WHERE +type = 'SORTIE' AND {db._JOUR_MVT} >= ? "
     "GROUP BY produitNom", ("20020101",), "idx_mouvements_jour_type_ordre"),
    (f"SELECT m.id FROM mouvements m WHERE {db._DATE_EXPR_M} BETWEEN ? AND ?",
     ("20020101", "20020107"), "idx_mouvements_jour_type_ordre"),
])
def test_requetes_de_l_historique_utilisent_un_index(sql, params, index):
    plan = _plan(sql, params)
    assert index in plan, plan
    assert "SCAN m" not in plan and "SCAN mouvements" not in plan, plan


def test_liste_par_jour_sans_tri_temporaire():
    plan = _plan(f"SELECT m.id FROM mouvements m WHERE m.type = ? AND {db._DATE_EXPR_M} = ? "
                 "ORDER BY m.ordre DESC LIMIT 100", ("SORTIE", "20020103"))
    assert "TEMP B-TREE" not in plan, plan


# ---------------------------------------------------------------------------
# Tableau de bord : cumuls tenus a jour par la base
# ---------------------------------------------------------------------------
def _cumuls_recalcules():
    conn = db.get_conn()
    reels = {(r[0], r[1]): (r[2], r[3]) for r in conn.execute(
        "SELECT COALESCE(produitId, 0), COALESCE(type, ''), COUNT(*), COALESCE(SUM(quantite), 0) "
        "FROM mouvements GROUP BY 1, 2")}
    tenus = {(r[0], r[1]): (r[2], r[3]) for r in conn.execute(
        "SELECT produitId, type, nb, quantite FROM mouvements_cumuls WHERE nb <> 0 OR quantite <> 0")}
    return reels, tenus


def test_tableau_de_bord_suit_les_mouvements(client):
    avant = client.get("/api/dashboard").json()
    produit = _nouveau_produit(client, prix_vente=2500)
    assert client.post("/api/mouvements", json={"type": "ENTREE", "produitId": produit["id"], "quantite": 10}).status_code == 200
    assert client.post("/api/mouvements", json={"type": "SORTIE", "produitId": produit["id"], "quantite": 4,
                                                 "motif": "Vente"}).status_code == 200
    apres = client.get("/api/dashboard").json()

    assert apres["totalMouvements"] == avant["totalMouvements"] + 2
    assert apres["valeurVentesTotal"] == pytest.approx(avant["valeurVentesTotal"] + 4 * 2500)
    assert apres["totalMouvements"] == db.get_conn().execute("SELECT COUNT(*) FROM mouvements").fetchone()[0]


def test_cumuls_coherents_apres_modification_suppression_et_reconstruction(client):
    a, b = _nouveau_produit(client), _nouveau_produit(client)
    ids = _inserer(a, 5)
    conn = db.get_conn()
    with db.transaction():
        conn.execute("UPDATE mouvements SET produitId = ? WHERE id IN (?, ?)", (b["id"], ids[0], ids[1]))
        conn.execute("UPDATE mouvements SET quantite = quantite + 10 WHERE id = ?", (ids[2],))
        conn.execute("DELETE FROM mouvements WHERE id = ?", (ids[3],))
    reels, tenus = _cumuls_recalcules()
    assert tenus == reels

    with db.transaction():
        conn.execute("DELETE FROM mouvements_cumuls")
    db._verifier_cumuls_mouvements()
    reels, tenus = _cumuls_recalcules()
    assert tenus == reels, "reconstruits au demarrage s'ils ne correspondent plus"


def test_insert_or_replace_ne_casse_pas_les_cumuls(client):
    produit = _nouveau_produit(client)
    _inserer(produit, 3)
    with db.transaction() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO mouvements (id, ordre, dateHeure, type, produitId, produitNom, quantite) "
            "SELECT MAX(id) + 1, MAX(ordre) + 1, '15/03/2001 12:00:00', 'SORTIE', ?, ?, 2 FROM mouvements",
            (produit["id"], produit["nom"]))
    reels, tenus = _cumuls_recalcules()
    assert tenus[(produit["id"], "SORTIE")] == reels[(produit["id"], "SORTIE")] == (4, 1 + 2 + 3 + 2)


# ---------------------------------------------------------------------------
# Rapports et IA : plus de lecture de tout l'historique
# ---------------------------------------------------------------------------
@pytest.fixture
def sans_lecture_complete(monkeypatch):
    def interdit():
        raise AssertionError("l'historique complet ne doit plus etre charge")
    monkeypatch.setattr(db, "charger_mouvements", interdit)
    monkeypatch.setattr(core, "charger_mouvements", interdit)


def test_rapport_lit_seulement_sa_periode(client, sans_lecture_complete):
    produit = _nouveau_produit(client)
    assert client.post("/api/mouvements", json={"type": "SORTIE", "produitId": produit["id"], "quantite": 3,
                                                 "motif": "Vente"}).status_code == 200
    _, _, _, compteurs = core.generer_rapport_excel("quotidien", False, False, True)
    assert compteurs["sorties"] >= 1


def test_ia_compte_les_ventes_sur_30_et_90_jours(client, sans_lecture_complete, monkeypatch):
    from app.services import ia

    produit = _nouveau_produit(client)
    monkeypatch.setattr(ia, "charger_produits", lambda: [db.charger_produit(produit["id"])])
    maintenant = datetime.now()
    for jours, quantite in ((10, 3), (60, 5), (200, 7)):
        jour = (maintenant - timedelta(days=jours)).strftime("%d/%m/%Y")
        with db.transaction() as conn:
            conn.execute(
                "INSERT INTO mouvements (id, ordre, dateHeure, type, produitId, produitNom, quantite, fournisseur, "
                "coutTotal, motif, utilisateur) SELECT MAX(id) + 1, MAX(ordre) + 1, ?, 'SORTIE', ?, ?, ?, '', 0, "
                "'Vente', 'testeur' FROM mouvements",
                (f"{jour} 10:00:00", produit["id"], produit["nom"], quantite))

    ventes = db.quantites_sorties_par_produit((maintenant - timedelta(days=90)).strftime("%Y-%m-%d"),
                                              (maintenant - timedelta(days=30)).strftime("%Y-%m-%d"))
    assert ventes[produit["nom"]] == (8, 3), "la vente d'il y a 200 jours n'entre pas dans les 90 jours"

    donnees = ia.collecter_donnees_marche()
    ligne = next(l for l in donnees["topVentes90Jours"] if l["nom"] == produit["nom"])
    assert (ligne["ventes90j"], ligne["ventes30j"]) == (8, 3)


# ---------------------------------------------------------------------------
# Poste Client : copie locale des pages consultees
# ---------------------------------------------------------------------------
def test_miroir_local_insere_une_page_sans_doublon_et_dans_l_ordre_du_serveur(client):
    from app.services import synchronisation

    produit = _nouveau_produit(client)
    base = 800_000_000
    page = [{"id": base + i, "ordre": base + i, "dateHeure": "15/03/2001 10:00:00", "type": "SORTIE",
             "produitId": produit["id"], "produitNom": produit["nom"], "quantite": 1, "fournisseur": "",
             "coutTotal": 0, "motif": "Vente", "utilisateur": "serveur"} for i in (3, 2, 1)]
    try:
        synchronisation._mettre_a_jour_miroir("/api/mouvements", {"items": page + [
            {"produitNom": "sans id"}, dict(page[0], id=core.ID_LOCAL_BASE + 5)]})
        synchronisation._mettre_a_jour_miroir("/api/mouvements", {"items": page})  # page relue : rien en double

        lignes = db.get_conn().execute(
            "SELECT id, ordre FROM mouvements WHERE produitId = ? ORDER BY ordre DESC", (produit["id"],)).fetchall()
        assert [tuple(l) for l in lignes] == [(base + 3, base + 3), (base + 2, base + 2), (base + 1, base + 1)]
    finally:
        with db.transaction() as conn:
            conn.execute("DELETE FROM mouvements WHERE id >= ?", (base,))
