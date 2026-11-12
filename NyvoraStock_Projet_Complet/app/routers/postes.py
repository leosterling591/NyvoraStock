"""Endpoints HTTP : postes connectes au serveur (Gestion des comptes)."""

from fastapi import APIRouter, Request

from app import config
from app.core import require_admin
from app.services import postes

router = APIRouter()


@router.get("/api/postes")
def lister_postes_connectes(request: Request):
    require_admin(request)
    if config.MODE == "client_local":
        # Reponse locale d'un Poste Client = il ne joint pas le Poste Serveur :
        # il ne connait pas les autres machines du reseau.
        return {"disponible": False, "postes": []}
    return postes.lister_postes(request)
