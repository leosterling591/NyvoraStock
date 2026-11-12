"""Endpoints HTTP : mouvements."""

from fastapi import FastAPI, HTTPException, Request, Query
import db

from fastapi import APIRouter

from app.core import (
    LOCK,
    ajouter_mouvement,
    charger_alertes,
    creer_alerte_si_necessaire,
    creer_notification,
    current_user,
    journaliser,
    now_str,
    verifier_surstockage,
)
from app.schemas import MouvementIn
from app.services.emailing import notifier_achat
from app.services.nombres import fcfa

router = APIRouter()


# ---- Mouvements (entrees / sorties de stock) ----
# Historique sans limite de taille, lu page par page (voir CORRECTIFS_PERFORMANCE_1M.md).
# `limit` borne une PAGE, pas l'historique : on parcourt tout avec offset/avant.
#   ancre   : renvoyee par la premiere page et a repasser ensuite -- fige la liste parcourue
#             (les mouvements enregistres entre-temps ne decalent pas les pages suivantes) ;
#   avant   : `ordre` du dernier mouvement recu -- page suivante lue directement par l'index ;
#   compter : false pour ne pas recompter le total a chaque page.
@router.get("/api/mouvements")
def list_mouvements(
    type: str = Query(None), categorie: str = Query(None), date: str = Query(None),
    q: str = Query(None), depuis: str = Query(None),
    limit: int = Query(50, ge=1, le=2000), offset: int = Query(0, ge=0),
    ancre: int = Query(None, ge=0), avant: int = Query(None), compter: bool = Query(True),
):
    if ancre is None:
        ancre = db.ancre_mouvements()
    items, total = db.rechercher_mouvements(
        type_=type, categorie=categorie, date_iso=date, q=q, depuis_iso=depuis,
        limit=limit, offset=offset, ancre=ancre, avant=avant, compter=compter,
    )
    return {"items": items, "total": total, "ancre": ancre}


# Export complet (sans pagination) : reserve aux actions explicites et ponctuelles
# (bouton Export, generation d'un rapport Excel) -- jamais appele automatiquement
# au chargement de l'application. Filtrable par periode pour borner la taille.
@router.get("/api/mouvements/export")
def export_mouvements(type: str = Query(None), depuis: str = Query(None)):
    items, total = db.rechercher_mouvements(type_=type, depuis_iso=depuis, limit=-1, offset=0)
    return {"items": items, "total": total}


@router.get("/api/rapports/periode")
def rapport_periode(depuis: str = Query(...)):
    try:
        return db.rapport_periode_mouvements(depuis)
    except ValueError:
        raise HTTPException(400, "Date de début invalide (format attendu : AAAA-MM-JJ).") from None


@router.post("/api/mouvements")
def create_mouvement(m: MouvementIn, request: Request):
    with LOCK, db.transaction():
        # PERFORMANCE : lit et n'ecrit QUE le produit concerne (le mouvement de
        # stock est l'operation la plus frequente de l'appli) -- plus de
        # chargement/reecriture de tout le catalogue pour une seule ligne.
        produit = db.charger_produit(m.produitId)
        if not produit:
            raise HTTPException(404, "Produit introuvable")
        if m.type not in ("ENTREE", "SORTIE"):
            raise HTTPException(400, "Type de mouvement invalide")
        if m.type == "SORTIE" and m.quantite > produit["quantite"]:
            raise HTTPException(400, "Quantite en sortie superieure au stock disponible")
        if m.type == "ENTREE":
            erreur = verifier_surstockage(produit["quantite"], produit["quantiteMax"], produit["quantite"] + m.quantite)
            if erreur and not m.forcer:
                raise HTTPException(400, erreur)

        produit["quantite"] += m.quantite if m.type == "ENTREE" else -m.quantite
        produit["dateMaj"] = now_str()
        db.modifier_produit(produit)

        # Entree saisie sans cout : valorisee au prix d'achat du produit plutot qu'a 0.
        cout_entree = (m.coutTotal or produit["prixAchat"] * m.quantite) if m.type == "ENTREE" else 0
        row = {
            "id": db.prochain_id_mouvement(), "dateHeure": now_str(), "type": m.type, "produitId": produit["id"],
            "produitNom": produit["nom"], "quantite": m.quantite,
            "fournisseur": m.fournisseur or (produit["fournisseur"] if m.type == "ENTREE" else ""),
            "coutTotal": cout_entree,
            "motif": m.motif if m.type == "SORTIE" else "",
            "utilisateur": current_user(request).get("username") or "système",
            "prixAchatUnitaire": cout_entree / m.quantite if m.type == "ENTREE" else produit["prixAchat"],
            "prixVenteUnitaire": produit["prixVente"],
        }
        ajouter_mouvement(row)
        creer_alerte_si_necessaire(produit)
        journaliser("ENTREE STOCK" if m.type == "ENTREE" else "SORTIE STOCK",
                    f"{produit['nom']} : {'+' if m.type=='ENTREE' else '-'}{m.quantite}"
                    + (f" — {row['fournisseur']}" if row["fournisseur"] else ""))
        if m.type == "ENTREE":
            creer_notification("ACHAT", "achat", "Achat effectué",
                                f"{row['quantite']} × {produit['nom']} reçu de {row['fournisseur'] or 'fournisseur inconnu'} ({fcfa(row['coutTotal'])}).",
                                lien=f"produits:{produit['id']}",
                                titre_en="Purchase completed",
                                message_en=f"{row['quantite']} × {produit['nom']} received from {row['fournisseur'] or 'unknown supplier'} ({fcfa(row['coutTotal'])}).")
            notifier_achat(row, produit)
        else:
            valeur_vente = produit["prixVente"] * row["quantite"]
            titre = "Grosse vente réalisée" if valeur_vente >= 100000 else "Nouvelle vente"
            titre_en = "Large sale completed" if valeur_vente >= 100000 else "New sale"
            creer_notification("VENTE", "grosse-vente" if valeur_vente >= 100000 else "vente", titre,
                                f"{row['quantite']} × {produit['nom']} — {fcfa(valeur_vente)}"
                                + (f" ({row['motif']})" if row['motif'] else "")
                                + (f" — {row['fournisseur']}" if row['fournisseur'] else ""),
                                lien=f"produits:{produit['id']}",
                                titre_en=titre_en,
                                message_en=f"{row['quantite']} × {produit['nom']} — {fcfa(valeur_vente)}"
                                + (f" ({row['motif']})" if row['motif'] else "")
                                + (f" — {row['fournisseur']}" if row['fournisseur'] else ""))
        return {"mouvement": row, "produit": produit}


# ---- Alertes ----
def _localiser_alerte(row: dict, langue: str) -> dict:
    """Meme principe que _localiser_notification() mais pour les alertes de
    stock (message genere avec quantite/seuils variables selon le produit)."""
    out = {k: v for k, v in row.items() if k != "messageEn"}
    if (langue or "fr").lower().startswith("en"):
        out["message"] = row.get("messageEn") or row["message"]
    return out


@router.get("/api/alertes")
def list_alertes(langue: str = "fr"):
    return [_localiser_alerte(a, langue) for a in charger_alertes()]


@router.post("/api/alertes/{alerte_id}/resolve")
def resolve_alerte(alerte_id: int):
    with LOCK, db.transaction():
        row = db.resoudre_alerte_db(alerte_id)  # PERFORMANCE : UPDATE cible, pas de reecriture de toute la table
        if not row:
            raise HTTPException(404, "Alerte introuvable")
        journaliser("RESOLUTION ALERTE", row["produitNom"])
        return row
