"""Endpoints HTTP : comptes."""

from fastapi import FastAPI, HTTPException, Request, Query
import db
import secrets

from fastapi import APIRouter

from app.core import (
    LOCK,
    charger_comptes,
    charger_demandes,
    creer_notification,
    hash_password,
    journaliser,
    next_id,
    now_str,
    require_admin,
    sauvegarder_comptes,
    sauvegarder_demandes,
    valider_email,
    valider_mot_de_passe,
)
from app.schemas import CompteIn, CompteUpdateIn, DemandeRejetIn
from app.services.ia import _role_en

router = APIRouter()


@router.get("/api/demandes")
def list_demandes(request: Request):
    require_admin(request)
    return [{"id": d["id"], "type": d["type"], "username": d["username"], "role": d["role"],
             "email": d.get("email", ""), "statut": d["statut"], "dateCreation": d["dateCreation"],
             "dateTraitement": d["dateTraitement"], "traitePar": d["traitePar"]} for d in charger_demandes()]


@router.post("/api/demandes/{demande_id}/approuver")
def approuver_demande(demande_id: int, request: Request):
    admin = require_admin(request)
    with LOCK, db.transaction():
        demandes = charger_demandes()
        d = next((x for x in demandes if x["id"] == demande_id), None)
        if not d:
            raise HTTPException(404, "Demande introuvable.")
        if d["statut"] != "EN_ATTENTE":
            raise HTTPException(400, "Cette demande a déjà été traitée.")
        comptes = charger_comptes()
        if d["type"] == "INSCRIPTION":
            if any(c["username"].lower() == d["username"].lower() for c in comptes):
                raise HTTPException(400, "Ce nom d'utilisateur existe déjà (peut-être créé entre-temps).")
            comptes.append({
                "id": next_id(comptes), "username": d["username"], "salt": d["salt"], "hash": d["hash"],
                "role": d["role"] or "Opérateur", "email": d.get("email", ""), "dateCreation": now_str(),
            })
            sauvegarder_comptes(comptes)
            journaliser("APPROBATION INSCRIPTION", d["username"])
            creer_notification("SYSTEME", "nouvel-utilisateur", "Compte approuvé",
                                f"Le compte « {d['username']} » a été créé après validation par {admin['username']}.",
                                titre_en="Account approved",
                                message_en=f"The account \"{d['username']}\" was created after approval by {admin['username']}.")
        elif d["type"] == "MOT_DE_PASSE":
            row = next((c for c in comptes if c["username"] == d["username"]), None)
            if not row:
                raise HTTPException(404, "Le compte associé à cette demande n'existe plus.")
            row["salt"] = d["salt"]
            row["hash"] = d["hash"]
            sauvegarder_comptes(comptes)
            journaliser("APPROBATION MOT DE PASSE", d["username"])
            creer_notification("SYSTEME", "mot-de-passe", "Mot de passe approuvé",
                                f"Le nouveau mot de passe de {d['username']} a été validé par {admin['username']} et est maintenant actif.",
                                titre_en="Password approved",
                                message_en=f"The new password for {d['username']} was approved by {admin['username']} and is now active.")
        else:
            raise HTTPException(400, "Type de demande inconnu.")
        d["statut"] = "APPROUVEE"
        d["dateTraitement"] = now_str()
        d["traitePar"] = admin["username"]
        sauvegarder_demandes(demandes)
        return {"ok": True}


@router.post("/api/demandes/{demande_id}/rejeter")
def rejeter_demande(demande_id: int, body: DemandeRejetIn, request: Request):
    admin = require_admin(request)
    with LOCK, db.transaction():
        demandes = charger_demandes()
        d = next((x for x in demandes if x["id"] == demande_id), None)
        if not d:
            raise HTTPException(404, "Demande introuvable.")
        if d["statut"] != "EN_ATTENTE":
            raise HTTPException(400, "Cette demande a déjà été traitée.")
        d["statut"] = "REJETEE"
        d["dateTraitement"] = now_str()
        d["traitePar"] = admin["username"]
        sauvegarder_demandes(demandes)
        journaliser("REJET DEMANDE", f"{d['type']} — {d['username']}" + (f" ({body.motif})" if body.motif else ""))
        return {"ok": True}


@router.get("/api/comptes")
def list_comptes(request: Request):
    require_admin(request)
    return [{"id": c["id"], "username": c["username"], "role": c["role"], "email": c.get("email", ""),
             "dateCreation": c["dateCreation"]} for c in charger_comptes()]


@router.post("/api/comptes")
def create_compte(request: Request, body: CompteIn):
    require_admin(request)
    with LOCK, db.transaction():
        comptes = charger_comptes()
        if any(c["username"].lower() == body.username.strip().lower() for c in comptes):
            raise HTTPException(400, "Ce nom d'utilisateur existe déjà.")
        valider_mot_de_passe(body.password)
        email = valider_email(body.email) if body.email.strip() else ""
        salt = secrets.token_hex(16)
        row = {
            "id": next_id(comptes), "username": body.username.strip(), "salt": salt,
            "hash": hash_password(body.password, salt), "role": body.role, "email": email, "dateCreation": now_str(),
        }
        comptes.append(row)
        sauvegarder_comptes(comptes)
        journaliser("AJOUT COMPTE", f"{row['username']} ({row['role']})")
        creer_notification("SYSTEME", "nouvel-utilisateur", "Nouvel utilisateur créé", f"{row['username']} ({row['role']}) a été ajouté au système.",
                            titre_en="New user created",
                            message_en=f"{row['username']} ({_role_en(row['role'])}) was added to the system.")
        return {"id": row["id"], "username": row["username"], "role": row["role"], "email": row["email"], "dateCreation": row["dateCreation"]}


@router.put("/api/comptes/{compte_id}")
def update_compte(compte_id: int, body: CompteUpdateIn, request: Request):
    require_admin(request)
    with LOCK, db.transaction():
        comptes = charger_comptes()
        row = next((c for c in comptes if c["id"] == compte_id), None)
        if not row:
            raise HTTPException(404, "Compte introuvable.")
        if body.role:
            if row["role"] == "Administrateur" and body.role != "Administrateur":
                if sum(1 for c in comptes if c["role"] == "Administrateur") <= 1:
                    raise HTTPException(400, "Impossible : il doit rester au moins un administrateur.")
            row["role"] = body.role
        if body.password:
            valider_mot_de_passe(body.password)
            row["salt"] = secrets.token_hex(16)
            row["hash"] = hash_password(body.password, row["salt"])
        if body.email is not None:
            row["email"] = valider_email(body.email) if body.email.strip() else ""
        sauvegarder_comptes(comptes)
        journaliser("MODIFICATION COMPTE", row["username"])
        return {"id": row["id"], "username": row["username"], "role": row["role"], "email": row.get("email", ""), "dateCreation": row["dateCreation"]}


@router.delete("/api/comptes/{compte_id}")
def delete_compte(compte_id: int, request: Request):
    u = require_admin(request)
    with LOCK, db.transaction():
        comptes = charger_comptes()
        row = next((c for c in comptes if c["id"] == compte_id), None)
        if not row:
            raise HTTPException(404, "Compte introuvable.")
        if row["username"] == u["username"]:
            raise HTTPException(400, "Impossible de supprimer votre propre compte pendant que vous êtes connecté.")
        if row["role"] == "Administrateur" and sum(1 for c in comptes if c["role"] == "Administrateur") <= 1:
            raise HTTPException(400, "Impossible : il doit rester au moins un administrateur.")
        comptes = [c for c in comptes if c["id"] != compte_id]
        sauvegarder_comptes(comptes)
        journaliser("SUPPRESSION COMPTE", row["username"])
        return {"ok": True}
