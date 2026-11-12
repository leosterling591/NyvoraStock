"""Endpoints HTTP : licence."""

from fastapi import FastAPI, HTTPException, Request, Query
import licence

from fastapi import APIRouter

from app import config
from app.core import _current_actor, journaliser, require_admin
from app.schemas import LicenceActivationIn, LicencePosteActivationIn
from app.services import postes
from app.services.synchronisation import enregistrer_licence_poste

router = APIRouter()


def _portee() -> str:
    return "poste" if config.MODE == "client_local" else "serveur"


# ---------------------------------------------------------------
# LICENCE (activation par cle, voir licence.py)
# ---------------------------------------------------------------
@router.get("/api/licence/etat")
def licence_obtenir_etat():
    """Accessible sans etre connecte : c'est cette route que le frontend
    interroge avant meme d'afficher l'ecran de connexion, pour savoir s'il
    doit montrer l'ecran d'activation a la place."""
    return dict(licence.etat_licence(), portee=_portee())


@router.get("/api/licence/empreinte")
def licence_obtenir_empreinte():
    """Empreinte de CETTE machine (accessible sans etre connecte, meme sans
    licence active) : le client doit pouvoir la lire et la transmettre a son
    fournisseur pour obtenir une cle verrouillee a son installation."""
    return {"empreinte": licence.empreinte_machine()}


@router.post("/api/licence/activer")
def licence_activer(body: LicenceActivationIn):
    # Note : pas de limitation anti-force-brute ici (contrairement a login/
    # register/forgot-password) -- une cle mal recopiee ou une empreinte
    # invalide sont des erreurs de frappe courantes cote client, et
    # licence.activer_cle() refuse de toute facon deja toute cle invalide,
    # deja utilisee, ou liee a une autre machine, quel que soit le nombre
    # d'essais.
    resultat = licence.activer_cle(body.cle, utilisateur=_current_actor.get("name", "système"),
                                   enregistrement_central=enregistrer_licence_poste if config.MODE == "client_local" else None)
    if not resultat["ok"]:
        raise HTTPException(400, resultat["erreur"])
    etat = resultat["etat"]
    detail = "licence illimitée" if etat["illimitee"] else f"expire le {etat['dateExpiration']}"
    journaliser("LICENCE", f"Nouvelle licence activée ({detail}).")
    return dict(etat, portee=_portee())


@router.post("/api/licence/postes/activer")
def licence_poste_activer(body: LicencePosteActivationIn, request: Request):
    """Un poste client fait inscrire SA cle au registre : une cle = un ordinateur."""
    if config.MODE == "client_local":
        raise HTTPException(400, "Réservé au Poste Serveur.")
    nom = postes.nom_annonce(request.headers.get("x-nyvora-poste")) or ""
    resultat = licence.verifier_licence_poste(body.cle, body.empreinte, nom, request.client.host if request.client else "inconnue")
    if not resultat["ok"]:
        raise HTTPException(400, resultat["message"])
    etat = resultat["etat"]
    detail = "illimitée" if etat["illimitee"] else f"expire le {etat['dateExpiration']}"
    journaliser("LICENCE POSTE", f"Clé {etat['cleMasquee']} enregistrée pour le poste « {nom or body.empreinte} » ({detail}).")
    return etat


@router.get("/api/licence/postes")
def licence_lister_postes(request: Request):
    require_admin(request)
    return [] if config.MODE == "client_local" else licence.lister_licences_postes()


@router.get("/api/licence/historique")
def licence_obtenir_historique(request: Request):
    require_admin(request)
    return licence.historique_licence()
