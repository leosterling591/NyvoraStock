"""Endpoints HTTP : clients."""

from fastapi import FastAPI, HTTPException, Request, Query
import db

from fastapi import APIRouter

from app.core import (
    LOCK,
    charger_clients,
    creer_notification,
    current_user,
    journaliser,
    next_id,
    now_str,
    sauvegarder_clients,
)
from app.schemas import ClientIn, PaiementIn, ProduitClientIn
from app.services.emailing import notifier_nouveau_client
from app.services.nombres import fcfa

router = APIRouter()


# ---- Clients ----
@router.get("/api/clients")
def list_clients():
    return charger_clients()


@router.post("/api/clients")
def create_client(c: ClientIn, request: Request):
    with LOCK, db.transaction():
        rows = charger_clients()
        rows.append({
            "id": next_id(rows), "nom": c.nom, "type": c.type, "produits": [],
            "siege": c.siege, "boitePostale": c.boitePostale, "rccm": c.rccm, "niu": c.niu,
            "contribuable": c.contribuable, "telephone": c.telephone, "email": c.email, "web": c.web,
        })
        sauvegarder_clients(rows)
        journaliser("AJOUT CLIENT", c.nom)
        creer_notification("CLIENT", "nouveau", "Nouveau client ajouté", f"{c.nom} ({c.type}) a été ajouté.", lien=f"clients:{rows[-1]['id']}",
                            titre_en="New client added",
                            message_en=f"{c.nom} ({'Company' if c.type=='Entreprise' else c.type}) was added.")
        notifier_nouveau_client(rows[-1], current_user(request).get("username") or "système")
        return rows[-1]


@router.put("/api/clients/{client_id}")
def update_client(client_id: int, c: ClientIn):
    with LOCK, db.transaction():
        rows = charger_clients()
        row = next((r for r in rows if r["id"] == client_id), None)
        if not row:
            raise HTTPException(404, "Client introuvable")
        row.update({
            "nom": c.nom, "type": c.type, "siege": c.siege, "boitePostale": c.boitePostale,
            "rccm": c.rccm, "niu": c.niu, "contribuable": c.contribuable,
            "telephone": c.telephone, "email": c.email, "web": c.web,
        })
        sauvegarder_clients(rows)
        journaliser("MODIFICATION CLIENT", c.nom)
        return row


@router.delete("/api/clients/{client_id}")
def delete_client(client_id: int):
    with LOCK, db.transaction():
        rows = charger_clients()
        row = next((r for r in rows if r["id"] == client_id), None)
        if not row:
            raise HTTPException(404, "Client introuvable")
        rows = [r for r in rows if r["id"] != client_id]
        sauvegarder_clients(rows)
        journaliser("SUPPRESSION CLIENT", row["nom"])
        creer_notification("CLIENT", "supprime", "Client supprimé", f"{row['nom']} a été supprimé de la liste des clients.",
                            titre_en="Client deleted", message_en=f"{row['nom']} was removed from the client list.")
        return {"ok": True}


@router.post("/api/clients/{client_id}/produits")
def add_produit_client(client_id: int, p: ProduitClientIn):
    """Enregistre un produit pris par le client (ajoute une ligne au 'panier'/ledger du client)."""
    with LOCK, db.transaction():
        rows = charger_clients()
        row = next((r for r in rows if r["id"] == client_id), None)
        if not row:
            raise HTTPException(404, "Client introuvable")
        if p.montantPaye > p.montant:
            raise HTTPException(400, f"Le montant payé ({fcfa(p.montantPaye)}) ne peut pas dépasser "
                                       f"le montant dû ({fcfa(p.montant)}) pour cette ligne.")
        row["produits"].append({
            "nom": p.nom, "quantite": p.quantite, "montant": p.montant,
            "montantPaye": p.montantPaye, "dateHeure": now_str(),
        })
        sauvegarder_clients(rows)
        journaliser("PRODUIT CLIENT", f"{row['nom']} : {p.nom} x{p.quantite} ({fcfa(p.montant)})")
        titre = "Grosse vente réalisée" if p.montant >= 100000 else "Nouvelle vente"
        titre_en = "Large sale completed" if p.montant >= 100000 else "New sale"
        creer_notification("VENTE", "grosse-vente" if p.montant >= 100000 else "vente", titre,
                            f"{row['nom']} — {p.quantite} × {p.nom} — {fcfa(p.montant)}", lien=f"clients:{client_id}",
                            titre_en=titre_en, message_en=f"{row['nom']} — {p.quantite} × {p.nom} — {fcfa(p.montant)}")
        return row


@router.put("/api/clients/{client_id}/produits/{index}")
def update_produit_client(client_id: int, index: int, p: ProduitClientIn):
    """Modifie une ligne precise du panier d'un client (nom, quantite, montant, montant paye)."""
    with LOCK, db.transaction():
        rows = charger_clients()
        row = next((r for r in rows if r["id"] == client_id), None)
        if not row:
            raise HTTPException(404, "Client introuvable")
        if index < 0 or index >= len(row["produits"]):
            raise HTTPException(404, "Ligne produit introuvable")
        if p.montantPaye > p.montant:
            raise HTTPException(400, f"Le montant payé ({fcfa(p.montantPaye)}) ne peut pas dépasser "
                                       f"le montant dû ({fcfa(p.montant)}) pour cette ligne.")
        ancien_date = row["produits"][index].get("dateHeure", "")
        row["produits"][index] = {
            "nom": p.nom, "quantite": p.quantite, "montant": p.montant,
            "montantPaye": p.montantPaye, "dateHeure": ancien_date or now_str(),
        }
        sauvegarder_clients(rows)
        journaliser("MODIFICATION PRODUIT CLIENT", f"{row['nom']} : {p.nom}")
        return row


@router.delete("/api/clients/{client_id}/produits/{index}")
def delete_produit_client(client_id: int, index: int):
    """Supprime une ligne precise du panier d'un client."""
    with LOCK, db.transaction():
        rows = charger_clients()
        row = next((r for r in rows if r["id"] == client_id), None)
        if not row:
            raise HTTPException(404, "Client introuvable")
        if index < 0 or index >= len(row["produits"]):
            raise HTTPException(404, "Ligne produit introuvable")
        supprime = row["produits"].pop(index)
        sauvegarder_clients(rows)
        journaliser("SUPPRESSION PRODUIT CLIENT", f"{row['nom']} : {supprime['nom']}")
        return row


@router.post("/api/clients/{client_id}/paiement")
def enregistrer_paiement(client_id: int, p: PaiementIn):
    """Enregistre un paiement du client sur une ligne de produit precise (partiel ou total).

    BUG CORRIGE : la ligne etait auparavant identifiee uniquement par son nom de produit
    (`l["nom"] == p.produitNom`). Quand un client a plusieurs lignes portant le meme nom
    (ex. "Souris optique USB" achetee a deux dates differentes, toutes deux non soldees),
    le paiement tombait toujours sur la PREMIERE ligne correspondante de la liste, meme si
    l'utilisateur avait choisi une autre ligne dans le menu deroulant "Ligne a regler" — ce
    qui pouvait soit crediter la mauvaise ligne, soit renvoyer une erreur "deja soldee" a tort.
    On identifie desormais la ligne par son INDEX exact dans le panier (envoye par le
    frontend), qui est sans ambiguite meme en cas de doublon de nom. Le nom reste accepte en
    repli pour compatibilite ascendante si aucun index n'est fourni."""
    with LOCK, db.transaction():
        rows = charger_clients()
        row = next((r for r in rows if r["id"] == client_id), None)
        if not row:
            raise HTTPException(404, "Client introuvable")
        ligne = None
        if p.index is not None:
            if 0 <= p.index < len(row["produits"]):
                candidate = row["produits"][p.index]
                if candidate["montantPaye"] < candidate["montant"]:
                    ligne = candidate
        else:
            ligne = next((l for l in row["produits"] if l["nom"] == p.produitNom and l["montantPaye"] < l["montant"]), None)
        if not ligne:
            raise HTTPException(404, "Ligne produit introuvable ou deja soldee")
        ligne["montantPaye"] = min(ligne["montant"], ligne["montantPaye"] + p.montant)
        sauvegarder_clients(rows)
        journaliser("PAIEMENT CLIENT", f"{row['nom']} : {fcfa(p.montant)} sur {ligne['nom']}")
        return row
