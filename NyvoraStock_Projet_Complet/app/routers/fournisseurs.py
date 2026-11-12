"""Endpoints HTTP : fournisseurs."""

from fastapi import FastAPI, HTTPException, Request, Query
import db

from fastapi import APIRouter

from app.core import (
    LOCK,
    _grouper_produits_par_fournisseur,
    avec_produits_lies,
    charger_fournisseurs,
    charger_produits,
    creer_notification,
    current_user,
    journaliser,
    next_id,
    produits_livres_par,
    sauvegarder_fournisseurs,
    verifier_doublon_fournisseur,
)
from app.schemas import FournisseurIn, ProduitFournisseurIn
from app.services.emailing import notifier_nouveau_fournisseur
from app.services.nombres import fcfa

router = APIRouter()


@router.get("/api/fournisseurs")
def list_fournisseurs():
    fournisseurs = charger_fournisseurs()
    groupes = _grouper_produits_par_fournisseur(charger_produits())
    return [
        {**f, "produitsLies": groupes.get((f["nom"] or "").strip().lower(), [])}
        for f in fournisseurs
    ]


@router.get("/api/fournisseurs/{four_id}/produits-lies")
def get_produits_lies(four_id: int):
    """Liste, en direct, les produits de la gestion de produit livres par ce fournisseur."""
    rows = charger_fournisseurs()
    row = next((r for r in rows if r["id"] == four_id), None)
    if not row:
        raise HTTPException(404, "Fournisseur introuvable")
    return produits_livres_par(row["nom"])


@router.post("/api/fournisseurs")
def create_fournisseur(fo: FournisseurIn, request: Request):
    with LOCK, db.transaction():
        rows = charger_fournisseurs()
        doublon = verifier_doublon_fournisseur(rows, fo.nom)
        if doublon:
            raise HTTPException(400, doublon)
        row = {"id": next_id(rows), **fo.model_dump(), "produits": []}
        rows.append(row)
        sauvegarder_fournisseurs(rows)
        creer_notification("FOURNISSEUR", "nouveau", "Nouveau fournisseur ajouté", f"{row['nom']} a été ajouté à la liste des fournisseurs.", lien=f"fournisseurs:{row['id']}",
                            titre_en="New supplier added", message_en=f"{row['nom']} was added to the supplier list.")
        notifier_nouveau_fournisseur(row, current_user(request).get("username") or "système")
        return avec_produits_lies(row)


@router.put("/api/fournisseurs/{four_id}")
def update_fournisseur(four_id: int, fo: FournisseurIn):
    with LOCK, db.transaction():
        rows = charger_fournisseurs()
        row = next((r for r in rows if r["id"] == four_id), None)
        if not row:
            raise HTTPException(404, "Fournisseur introuvable")
        doublon = verifier_doublon_fournisseur(rows, fo.nom, exclure_id=four_id)
        if doublon:
            raise HTTPException(400, doublon)
        row.update(fo.model_dump())
        sauvegarder_fournisseurs(rows)
        creer_notification("FOURNISSEUR", "modifie", "Fournisseur modifié", f"La fiche de {row['nom']} a été mise à jour.", lien=f"fournisseurs:{row['id']}",
                            titre_en="Supplier updated", message_en=f"{row['nom']}'s record was updated.")
        return avec_produits_lies(row)


@router.delete("/api/fournisseurs/{four_id}")
def delete_fournisseur(four_id: int):
    with LOCK, db.transaction():
        rows = charger_fournisseurs()
        row = next((r for r in rows if r["id"] == four_id), None)
        if not row:
            raise HTTPException(404, "Fournisseur introuvable")
        rows = [r for r in rows if r["id"] != four_id]
        sauvegarder_fournisseurs(rows)
        creer_notification("FOURNISSEUR", "supprime", "Fournisseur supprimé", f"{row['nom']} a été supprimé de la liste des fournisseurs.",
                            titre_en="Supplier deleted", message_en=f"{row['nom']} was removed from the supplier list.")
        return {"ok": True}


@router.post("/api/fournisseurs/{four_id}/produits")
def add_produit_fournisseur(four_id: int, p: ProduitFournisseurIn):
    """Ajoute un produit au catalogue fourni par ce fournisseur (quantite + prix unitaire)."""
    with LOCK, db.transaction():
        rows = charger_fournisseurs()
        row = next((r for r in rows if r["id"] == four_id), None)
        if not row:
            raise HTTPException(404, "Fournisseur introuvable")
        row.setdefault("produits", []).append({"nom": p.nom, "quantite": p.quantite, "prixUnitaire": p.prixUnitaire})
        sauvegarder_fournisseurs(rows)
        journaliser("PRODUIT FOURNISSEUR", f"{row['nom']} : {p.nom} x{p.quantite} ({fcfa(p.prixUnitaire)}/u)")
        return row


@router.put("/api/fournisseurs/{four_id}/produits/{index}")
def update_produit_fournisseur(four_id: int, index: int, p: ProduitFournisseurIn):
    """Modifie une ligne precise du catalogue d'un fournisseur."""
    with LOCK, db.transaction():
        rows = charger_fournisseurs()
        row = next((r for r in rows if r["id"] == four_id), None)
        if not row:
            raise HTTPException(404, "Fournisseur introuvable")
        produits = row.setdefault("produits", [])
        if index < 0 or index >= len(produits):
            raise HTTPException(404, "Ligne produit introuvable")
        produits[index] = {"nom": p.nom, "quantite": p.quantite, "prixUnitaire": p.prixUnitaire}
        sauvegarder_fournisseurs(rows)
        journaliser("MODIFICATION PRODUIT FOURNISSEUR", f"{row['nom']} : {p.nom}")
        return row


@router.delete("/api/fournisseurs/{four_id}/produits/{index}")
def delete_produit_fournisseur(four_id: int, index: int):
    """Supprime une ligne precise du catalogue d'un fournisseur."""
    with LOCK, db.transaction():
        rows = charger_fournisseurs()
        row = next((r for r in rows if r["id"] == four_id), None)
        if not row:
            raise HTTPException(404, "Fournisseur introuvable")
        produits = row.setdefault("produits", [])
        if index < 0 or index >= len(produits):
            raise HTTPException(404, "Ligne produit introuvable")
        supprime = produits.pop(index)
        sauvegarder_fournisseurs(rows)
        journaliser("SUPPRESSION PRODUIT FOURNISSEUR", f"{row['nom']} : {supprime['nom']}")
        return row
