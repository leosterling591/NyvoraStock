"""Endpoints HTTP : horsligne."""

from fastapi import FastAPI, HTTPException, Request, Query
from typing import Dict, List, Optional
import db
import json
import threading

from fastapi import APIRouter

from app import config
from app.core import (
    _DEMANDE_VALIDATION_LOCALE,
    charger_comptes,
    creer_notification,
    current_user,
    journaliser,
    require_admin,
)
from app.schemas import DemandeValidationIn
from app.services.synchronisation import (
    ETAT_CONNEXION,
    _distant_joignable,
    _executer_synchronisation,
    _rafraichir_entite_depuis_serveur,
    _synchroniser_ou_demander_validation,
    noter_echange_reussi,
    noter_serveur_injoignable,
)

router = APIRouter()


@router.get("/api/horsligne/comptes-sync")
def horsligne_comptes_sync(request: Request):
    """A la difference de /api/comptes (liste d'affichage, sans sel ni
    empreinte de mot de passe), cette route renvoie les comptes COMPLETS.
    Elle n'est jamais appelee par le frontend : uniquement par un Poste
    Client (voir _synchroniser_comptes_si_admin), juste apres qu'un
    administrateur s'y est connecte pendant qu'il etait en ligne, pour que ce
    poste puisse ensuite verifier un mot de passe localement s'il perd la
    connexion au demarrage. Consequence a avoir en tete : chaque Poste Client
    ainsi synchronise conserve une copie locale (salee) des mots de passe de
    TOUS les comptes -- documente dans SYNCHRONISATION_HORS_LIGNE.md."""
    require_admin(request)
    return charger_comptes()


# ---- Ecran "Synchronisation" (endpoints locaux, jamais transmis au Serveur) ----
@router.get("/api/horsligne/etat")
def horsligne_etat():
    if config.MODE != "client_local":
        return {"actif": False}
    return {
        "actif": True,
        "enLigne": ETAT_CONNEXION["enLigne"],
        "adresseServeur": config.ADRESSE_SERVEUR_DISTANT,
        "enAttente": db.outbox_compter_en_attente(),
        "conflits": db.conflits_compter_en_attente(),
        "derniereSynchro": ETAT_CONNEXION["derniereSynchro"],
        # Une demande de validation de reconnexion est en attente d'une
        # decision de l'administrateur du Poste Serveur (voir section
        # VALIDATION DE RECONNEXION) : tant que c'est le cas, "enAttente"
        # ci-dessus reste > 0 mais rien ne sera rejoue tout seul. Bascule sur
        # le statut "en_attente" precis (et non plus seulement "id present")
        # pour que le bandeau (bleu ci-dessus / orange "synchronisation en
        # cours") reste correct meme une fois la demande Acceptee mais pas
        # encore totalement rejouee (voir CORRECTIF DOUBLONS plus haut).
        "validationEnAttente": _DEMANDE_VALIDATION_LOCALE.get("statut") == "en_attente",
    }


@router.post("/api/horsligne/forcer")
def horsligne_forcer():
    if config.MODE != "client_local":
        raise HTTPException(400, "Cette action n'existe que sur un Poste Client.")
    if not _distant_joignable():
        raise HTTPException(503, "Le Poste Serveur reste injoignable pour le moment.")
    noter_echange_reussi()
    # Delegue a _synchroniser_ou_demander_validation() : depose/renouvelle une
    # demande de validation si necessaire, MAIS retente aussi directement un
    # rejeu deja Accepte qui n'aurait pas fini de se terminer -- sinon ce
    # bouton ne ferait plus rien du tout, silencieusement, tant que ce rejeu
    # reste bloque (voir le garde-fou anti-doublon de
    # _demander_validation_synchronisation, section 9 de
    # SYNCHRONISATION_HORS_LIGNE.md).
    threading.Thread(target=_synchroniser_ou_demander_validation, daemon=True).start()
    return {"ok": True}


@router.post("/api/horsligne/actualiser")
def horsligne_actualiser():
    """Bouton Actualiser de la barre du haut, quand la synchronisation tarde. Poste Serveur :
    rien a reconnecter, l'interface relit simplement la base. Poste Client : verifie tout de
    suite le lien avec le Poste Serveur (sans attendre la prochaine sonde) ; s'il repond, les
    donnees sont relues chez lui et l'envoi des actions faites hors-ligne est relance ;
    sinon, les donnees de ce poste s'affichent aussitot au lieu d'attendre chaque requete."""
    if config.MODE != "client_local":
        return {"poste": "serveur", "enLigne": True}
    en_ligne = _distant_joignable()
    if en_ligne:
        noter_echange_reussi()
        threading.Thread(target=_synchroniser_ou_demander_validation, daemon=True).start()
    else:
        noter_serveur_injoignable()
    return {
        "poste": "client",
        "enLigne": en_ligne,
        "enAttente": db.outbox_compter_en_attente(),
        "conflits": db.conflits_compter_en_attente(),
        "validationEnAttente": _DEMANDE_VALIDATION_LOCALE.get("statut") == "en_attente",
    }


@router.post("/api/horsligne/demandes-validation")
def horsligne_creer_demande_validation(body: DemandeValidationIn, request: Request):
    """Appelee par un Poste Client des qu'il redevient joignable avec des
    modifications en attente (voir _demander_validation_synchronisation).
    N'importe quel utilisateur connecte peut deposer cette demande (ce n'est
    pas lui qui decide, seulement un administrateur du Poste Serveur -- voir
    les endpoints .../accepter et .../rejeter ci-dessous) : elle fait
    simplement apparaitre une notification "a valider"."""
    current_user(request)  # exige une session valide (voir auth_middleware) ; role indifferent ici
    poste = (body.poste or "Poste inconnu").strip() or "Poste inconnu"
    ligne = db.validations_creer_ou_maj(poste, body.utilisateur, body.nbOperations, body.resume, body.details)
    if ligne.get("nouvelle"):
        qui = f" par {body.utilisateur}" if body.utilisateur else ""
        qui_en = f" by {body.utilisateur}" if body.utilisateur else ""
        creer_notification(
            "SYNCHRONISATION", "sync-validation",
            f"Modifications hors-ligne à valider — {poste}",
            f"Le poste « {poste} » a {body.nbOperations} modification(s) faite(s) hors-ligne{qui}, "
            f"en attente de votre validation depuis sa reconnexion : {body.resume}",
            titre_en=f"Offline changes to validate — {poste}",
            message_en=f"Station \"{poste}\" has {body.nbOperations} change(s) made offline{qui_en}, "
                       f"awaiting your validation since it reconnected: {body.resume}",
        )
    return {"id": ligne["pk"], "statut": ligne["statut"]}


@router.get("/api/horsligne/demandes-validation/{demande_id}")
def horsligne_obtenir_demande_validation(demande_id: int, request: Request):
    """Statut d'une demande precise -- interrogee periodiquement par le Poste
    Client qui l'a deposee (voir _verifier_validation_en_cours). Lecture
    seule, accessible a tout utilisateur connecte (rien de sensible)."""
    current_user(request)
    d = db.validation_obtenir(demande_id)
    if not d:
        raise HTTPException(404, "Demande de validation introuvable.")
    return {"id": d["pk"], "statut": d["statut"], "poste": d["poste"], "nbOperations": d["nbOperations"]}


@router.get("/api/horsligne/demandes-validation")
def horsligne_lister_demandes_validation(request: Request, statut: Optional[str] = "en_attente"):
    """Liste utilisee par l'ecran de validation du Poste Serveur (Accepter /
    Rejeter) -- reservee aux administrateurs."""
    require_admin(request)
    return db.validations_lister(statut if statut else None)


@router.post("/api/horsligne/demandes-validation/{demande_id}/accepter")
def horsligne_accepter_demande_validation(demande_id: int, request: Request):
    """Un administrateur du Poste Serveur accepte les modifications faites
    hors-ligne par le poste concerne : le Poste Client les rejouera au
    prochain cycle de son thread de fond (quelques secondes, voir
    _verifier_validation_en_cours) -- avec exactement les memes verrous
    anti-collision (version produit, doublons...) qu'une synchronisation
    normale : un vrai conflit survenu entre-temps part quand meme dans
    sync_conflits plutot que d'etre applique a l'aveugle."""
    u = require_admin(request)
    d = db.validation_obtenir(demande_id)
    if not d:
        raise HTTPException(404, "Demande de validation introuvable.")
    if d["statut"] != "en_attente":
        raise HTTPException(409, "Cette demande a déjà été traitée.")
    db.validations_resoudre(demande_id, "acceptee", u.get("username", "?"))
    journaliser("SYNCHRONISATION", f"Modifications hors-ligne du poste « {d['poste']} » acceptées (#{demande_id})")
    return {"ok": True}


@router.post("/api/horsligne/demandes-validation/{demande_id}/rejeter")
def horsligne_rejeter_demande_validation(demande_id: int, request: Request):
    """Un administrateur du Poste Serveur rejette les modifications faites
    hors-ligne par le poste concerne : elles ne seront JAMAIS appliquees au
    Serveur -- le Poste Client les bascule dans ses propres conflits locaux
    (voir _rejeter_localement_la_file_dattente) pour verification manuelle
    plutot que de les perdre silencieusement."""
    u = require_admin(request)
    d = db.validation_obtenir(demande_id)
    if not d:
        raise HTTPException(404, "Demande de validation introuvable.")
    if d["statut"] != "en_attente":
        raise HTTPException(409, "Cette demande a déjà été traitée.")
    db.validations_resoudre(demande_id, "rejetee", u.get("username", "?"))
    journaliser("SYNCHRONISATION", f"Modifications hors-ligne du poste « {d['poste']} » rejetées (#{demande_id})")
    return {"ok": True}


@router.get("/api/horsligne/conflits")
def horsligne_lister_conflits(request: Request, statut: Optional[str] = "en_attente"):
    require_admin(request)
    return db.conflits_lister(statut if statut else None)


@router.post("/api/horsligne/conflits/{conflit_id}/ignorer")
def horsligne_ignorer_conflit(conflit_id: int, request: Request):
    u = require_admin(request)
    c = db.conflit_obtenir(conflit_id)
    if not c:
        raise HTTPException(404, "Conflit introuvable.")
    db.conflits_resoudre(conflit_id, "ignore", u.get("username", "?"))
    journaliser("SYNCHRONISATION", f"Conflit hors-ligne #{conflit_id} ignoré (version du Serveur conservée)")
    # La version LOCALE (rejetee) reste, elle, ecrite dans le miroir local
    # depuis qu'elle a ete appliquee hors-ligne : sans ce rafraichissement,
    # ce Poste Client continuerait d'afficher une donnee qui n'a jamais ete
    # acceptee nulle part. On resynchronise donc immediatement cette entite
    # depuis le Serveur (si joignable) pour repartir sur la version reelle.
    _rafraichir_entite_depuis_serveur(c["entite"])
    return {"ok": True}


@router.post("/api/horsligne/conflits/{conflit_id}/reessayer")
def horsligne_reessayer_conflit(conflit_id: int, request: Request):
    """Repousse l'operation en file d'attente pour qu'elle soit retentee au
    prochain cycle de synchronisation -- a utiliser apres avoir corrige le
    probleme a l'origine du conflit (ex: renommer un produit en double
    directement sur le Poste Serveur)."""
    u = require_admin(request)
    c = db.conflit_obtenir(conflit_id)
    if not c:
        raise HTTPException(404, "Conflit introuvable.")
    try:
        corps = json.loads(c["corps"]) if c["corps"] else {}
    except Exception:
        corps = {}
    db.outbox_ajouter(c["methode"], c["chemin"], corps, c["entite"], c["idLocal"])
    db.conflits_resoudre(conflit_id, "renvoye", u.get("username", "?"))
    journaliser("SYNCHRONISATION", f"Conflit hors-ligne #{conflit_id} remis en file d'attente")
    if _distant_joignable():
        threading.Thread(target=_executer_synchronisation, daemon=True).start()
    return {"ok": True}
