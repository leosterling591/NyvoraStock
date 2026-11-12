"""Endpoints HTTP : notifications."""

from fastapi import FastAPI, HTTPException, Request, Query
import db

from fastapi import APIRouter

from app.core import LOCK

router = APIRouter()


def _localiser_notification(row: dict, langue: str) -> dict:
    """Renvoie la notification avec titre/message dans la langue demandee
    (les notifications sont generees avec du texte variable -- nom de produit,
    de client, montant... -- donc stockees en francais ET en anglais des la
    creation plutot que traduites a la volee, voir creer_notification)."""
    out = {k: v for k, v in row.items() if k not in ("titreEn", "messageEn")}
    if (langue or "fr").lower().startswith("en"):
        out["titre"] = row.get("titreEn") or row["titre"]
        out["message"] = row.get("messageEn") or row["message"]
    return out


@router.get("/api/notifications")
def list_notifications(limit: int = 100, langue: str = "fr"):
    # PERFORMANCE : LIMIT applique cote SQL, pas de chargement de toute la table
    # pour la tronquer ensuite en Python.
    return [_localiser_notification(n, langue) for n in db.charger_notifications_recentes(limit)]


@router.get("/api/notifications/unread-count")
def unread_count_notifications():
    # PERFORMANCE : COUNT(*) cote SQL. Cet endpoint est interroge toutes les 20s
    # par CHAQUE poste connecte (voir frontend.html) : avec l'ancien
    # charger_notifications(), chaque appel rechargeait toute la table en
    # Python juste pour compter les non-lues.
    return {"count": db.compter_notifications_non_lues()}


@router.post("/api/notifications/{notif_id}/lire")
def marquer_lue(notif_id: int):
    with LOCK, db.transaction():
        if not db.marquer_notification_lue(notif_id):  # PERFORMANCE : UPDATE cible
            raise HTTPException(404, "Notification introuvable")
        return {"ok": True}


@router.post("/api/notifications/tout-lire")
def marquer_toutes_lues():
    with LOCK, db.transaction():
        n = db.marquer_toutes_notifications_lues()  # PERFORMANCE : UPDATE ... WHERE lu=0
        return {"ok": True, "count": n}


@router.delete("/api/notifications/{notif_id}")
def supprimer_notification(notif_id: int):
    with LOCK, db.transaction():
        db.supprimer_notification_db(notif_id)  # PERFORMANCE : DELETE cible
        return {"ok": True}


@router.delete("/api/notifications")
def vider_notifications():
    with LOCK, db.transaction():
        db.vider_notifications_db()
        return {"ok": True}
