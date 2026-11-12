"""Endpoints HTTP : produits."""

from fastapi import FastAPI, HTTPException, Request, Query
import db

from fastapi import APIRouter

from app.core import (
    LOCK,
    charger_categories,
    charger_produits,
    creer_alerte_si_necessaire,
    current_user,
    journaliser,
    next_id,
    now_str,
    resoudre_alertes_produit,
    sauvegarder_categories,
    verifier_doublon_categorie,
    verifier_doublon_produit,
    verifier_prix_incoherent,
    verifier_seuils_incoherents,
    verifier_surstockage,
)
from app.schemas import CategorieIn, ProduitIn
from app.services.emailing import notifier_nouveau_produit

router = APIRouter()


# ---- Produits ----
@router.get("/api/produits")
def list_produits():
    return charger_produits()


@router.post("/api/produits")
def create_produit(p: ProduitIn, request: Request):
    with LOCK, db.transaction():
        rows = charger_produits()
        data = p.model_dump()
        forcer = data.pop("forcer", False)
        data.pop("version", None)  # non pertinent a la creation (pas encore de verrou existant)
        doublon = verifier_doublon_produit(rows, data["nom"])
        if doublon:
            raise HTTPException(400, doublon)
        erreur = verifier_surstockage(0, data["quantiteMax"], data["quantite"])
        if erreur and not forcer:
            raise HTTPException(400, erreur)
        erreur_prix = verifier_prix_incoherent(data["prixAchat"], data["prixVente"])
        if erreur_prix and not forcer:
            raise HTTPException(400, erreur_prix)
        erreur_seuils = verifier_seuils_incoherents(data["quantiteMin"], data["quantiteMax"])
        if erreur_seuils:
            raise HTTPException(400, erreur_seuils)
        now = now_str()
        row = {"id": next_id(rows), **data, "dateAjout": now, "dateMaj": now, "version": 1}
        db.inserer_produit(row)  # PERFORMANCE : INSERT cible, pas de reecriture de toute la table
        creer_alerte_si_necessaire(row)
        journaliser("AJOUT PRODUIT", f"{row['nom']} (#{row['id']})")
    try:
        notifier_nouveau_produit(row, current_user(request).get("username") or "système")
    except Exception as e:  # un email en echec ne doit jamais annuler l'ajout du produit
        journaliser("ENVOI EMAIL AUTOMATIQUE ECHEC", f"Nouveau produit : {e}")
    return row


@router.put("/api/produits/{produit_id}")
def update_produit(produit_id: int, p: ProduitIn):
    with LOCK, db.transaction():
        rows = charger_produits()
        row = next((r for r in rows if r["id"] == produit_id), None)
        if not row:
            raise HTTPException(404, "Produit introuvable")
        data = p.model_dump()
        forcer = data.pop("forcer", False)
        version_attendue = data.pop("version", None)
        doublon = verifier_doublon_produit(rows, data["nom"], exclure_id=produit_id)
        if doublon:
            raise HTTPException(400, doublon)
        erreur = verifier_surstockage(row["quantite"], data["quantiteMax"], data["quantite"])
        if erreur and not forcer:
            raise HTTPException(400, erreur)
        erreur_prix = verifier_prix_incoherent(data["prixAchat"], data["prixVente"])
        if erreur_prix and not forcer:
            raise HTTPException(400, erreur_prix)
        erreur_seuils = verifier_seuils_incoherents(data["quantiteMin"], data["quantiteMax"])
        if erreur_seuils:
            raise HTTPException(400, erreur_seuils)
        row.update(data)
        row["dateMaj"] = now_str()
        # Verrou optimiste : n'appliquer que si aucun autre poste n'a modifie ce
        # produit depuis que celui-ci a ete lu (pertinent surtout pour la
        # synchronisation hors-ligne d'un Poste Client -- voir SYNCHRONISATION
        # HORS-LIGNE plus bas). Un client qui n'envoie pas de "version" (ancien
        # frontend, ou poste connecte normalement) garde le comportement
        # d'origine : l'ecriture s'applique toujours.
        if version_attendue is not None:
            applique = db.modifier_produit(row, version_attendue=version_attendue)
            if not applique:
                actuel = db.charger_produit(produit_id)
                raise HTTPException(
                    409,
                    f"Ce produit a été modifié ailleurs entre-temps (version actuelle : "
                    f"{actuel['version'] if actuel else '?'}). Rechargez la fiche produit avant de réessayer.",
                )
            row["version"] = version_attendue + 1
        else:
            db.modifier_produit(row)  # PERFORMANCE : UPDATE cible, pas de reecriture de toute la table
            row["version"] = row.get("version", 1) + 1
        creer_alerte_si_necessaire(row)
        journaliser("MODIFICATION PRODUIT", f"{row['nom']} (#{row['id']})")
        return row


@router.delete("/api/produits/{produit_id}")
def delete_produit(produit_id: int):
    with LOCK, db.transaction():
        rows = charger_produits()
        row = next((r for r in rows if r["id"] == produit_id), None)
        if not row:
            raise HTTPException(404, "Produit introuvable")
        db.supprimer_produit(produit_id)  # PERFORMANCE : DELETE cible, pas de reecriture de toute la table
        resoudre_alertes_produit(produit_id)
        journaliser("SUPPRESSION PRODUIT", f"{row['nom']} (#{row['id']})")
        return {"ok": True}


# ---- Categories ----
@router.get("/api/categories")
def list_categories():
    return charger_categories()


@router.post("/api/categories")
def create_categorie(c: CategorieIn):
    with LOCK, db.transaction():
        rows = charger_categories()
        doublon = verifier_doublon_categorie(rows, c.nom)
        if doublon:
            raise HTTPException(400, doublon)
        row = {"id": next_id(rows), **c.model_dump()}
        rows.append(row)
        sauvegarder_categories(rows)
        return row


@router.put("/api/categories/{cat_id}")
def update_categorie(cat_id: int, c: CategorieIn):
    with LOCK, db.transaction():
        rows = charger_categories()
        row = next((r for r in rows if r["id"] == cat_id), None)
        if not row:
            raise HTTPException(404, "Categorie introuvable")
        doublon = verifier_doublon_categorie(rows, c.nom, exclure_id=cat_id)
        if doublon:
            raise HTTPException(400, doublon)
        row.update(c.model_dump())
        sauvegarder_categories(rows)
        return row


@router.delete("/api/categories/{cat_id}")
def delete_categorie(cat_id: int, force: bool = Query(False)):
    with LOCK, db.transaction():
        rows = charger_categories()
        row = next((r for r in rows if r["id"] == cat_id), None)
        if not row:
            raise HTTPException(404, "Categorie introuvable")
        produits = charger_produits()
        produits_lies = [p for p in produits if p["categorie"] == row["nom"]]
        if produits_lies and not force:
            noms = ", ".join(p["nom"] for p in produits_lies[:5])
            suffixe = f" et {len(produits_lies) - 5} autre(s)" if len(produits_lies) > 5 else ""
            raise HTTPException(
                400,
                f"{len(produits_lies)} produit(s) utilisent encore cette categorie ({noms}{suffixe}). "
                f"Confirmez pour supprimer la categorie et ces produits en meme temps."
            )
        if produits_lies:
            ids_supprimes = [p["id"] for p in produits_lies]
            db.supprimer_produits(ids_supprimes)  # PERFORMANCE : DELETE ... IN (...) cible
            for p in produits_lies:
                resoudre_alertes_produit(p["id"])
                journaliser("SUPPRESSION PRODUIT", f"{p['nom']} (#{p['id']}) — suppression en cascade avec la catégorie « {row['nom']} »")
        rows = [r for r in rows if r["id"] != cat_id]
        sauvegarder_categories(rows)
        detail = row["nom"]
        if produits_lies:
            detail += f" (avec {len(produits_lies)} produit(s) associé(s))"
        journaliser("SUPPRESSION CATEGORIE", detail)
        return {"ok": True, "produitsSupprimes": len(produits_lies)}
