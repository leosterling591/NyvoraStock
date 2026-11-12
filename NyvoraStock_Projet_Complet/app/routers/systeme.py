"""Endpoints HTTP : systeme."""

from datetime import datetime, timedelta
from fastapi import FastAPI, HTTPException, Request, Query
from typing import Optional
import db

from fastapi import APIRouter

from app import config
from app.config import DATA_DIR
from app.core import LOCK, creer_notification, journaliser, require_admin
from app.schemas import ParametresSauvegardeIn, RestaurationIn
from app.services.sauvegarde import (
    _dossier_sauvegardes,
    _executer_sauvegarde,
    charger_parametres_sauvegarde,
    sauvegarder_parametres_sauvegarde,
)
from app.services.temps_reel import attendre_changement

router = APIRouter()

# Attente d'un changement : 15 s sur le Poste Serveur (sous le delai de reponse du relais des
# Postes Client) ; 3 s sur un Poste Client coupe du Serveur, pour le retrouver vite a son retour.
DELAI_ATTENTE_CHANGEMENT = 15.0
DELAI_ATTENTE_CHANGEMENT_LOCAL = 3.0


@router.get("/api/health")
def health():
    return {
        "status": "ok",
        "dataDir": str(DATA_DIR),
        # Vrai si l'app tourne depuis un dossier temporaire (ex: exe ouvert
        # directement depuis un ZIP sans extraction) et a bascule vers un
        # emplacement de secours stable pour ne pas perdre les donnees.
        "stockageDeSecoursUtilise": db.STOCKAGE_DE_SECOURS_UTILISE,
    }


@router.get("/api/sync/etat")
def sync_etat():
    """Interrogee regulierement par le frontend (voir verifierSyncTempsReel()
    dans frontend.html) pour savoir si des donnees ont change en base depuis
    la derniere verification -- permet de garder plusieurs postes ouverts en
    meme temps synchronises en temps reel avec la base SQLite."""
    return db.obtenir_sync_version()


@router.get("/api/sync/attendre")
async def sync_attendre(version: Optional[int] = Query(None)):
    """Repond des que la base change (ajout, modification, suppression sur n'importe quel
    poste) : les ecrans ouverts se mettent a jour aussitot, voir services/temps_reel.py."""
    delai = DELAI_ATTENTE_CHANGEMENT_LOCAL if config.MODE == "client_local" else DELAI_ATTENTE_CHANGEMENT
    return await attendre_changement(version, delai)


@router.post("/api/system/backup")
def creer_sauvegarde(request: Request):
    require_admin(request)
    try:
        return _executer_sauvegarde("manuelle")
    except Exception as e:
        raise HTTPException(500, f"La sauvegarde a échoué : {e}")


@router.get("/api/system/backups")
def lister_sauvegardes(request: Request):
    require_admin(request)
    backups_dir = _dossier_sauvegardes()
    out = []
    for f in sorted(backups_dir.glob("*.zip"), reverse=True):
        out.append({"nom": f.name, "tailleKo": round(f.stat().st_size / 1024, 1),
                     "dateHeure": datetime.fromtimestamp(f.stat().st_mtime).strftime("%d/%m/%Y %H:%M:%S")})
    return out


@router.get("/api/system/backup-parametres")
def obtenir_parametres_sauvegarde(request: Request):
    require_admin(request)
    return charger_parametres_sauvegarde()


@router.post("/api/system/backup-parametres")
def definir_parametres_sauvegarde(request: Request, body: ParametresSauvegardeIn):
    require_admin(request)
    data = body.model_dump()
    data["frequenceHeures"] = max(1, int(data.get("frequenceHeures") or 24))
    data["dossierExterne"] = (data.get("dossierExterne") or "").strip()
    sauvegarder_parametres_sauvegarde(data)
    journaliser(
        "PARAMETRES",
        f"Sauvegarde automatique {'activée' if data['auto'] else 'désactivée'} "
        f"({data['frequenceHeures']}h) — dossier externe : {data['dossierExterne'] or '(aucun)'}",
    )
    return {"ok": True}


@router.post("/api/system/restore")
def restaurer_sauvegarde(request: Request, body: RestaurationIn):
    """Restaure une sauvegarde .zip precedemment creee : remplace entierement le
    contenu de data/ (base + parametres) par celui du zip. Operation destructive
    et irreversible sur les donnees actuelles — reservee aux administrateurs."""
    require_admin(request)
    import zipfile

    backups_dir = _dossier_sauvegardes().resolve()
    chemin = (backups_dir / body.fichier).resolve()
    if chemin.parent != backups_dir or not chemin.is_file() or chemin.suffix != ".zip":
        raise HTTPException(404, "Sauvegarde introuvable.")

    # ORDRE IMPORTANT (evite un deadlock) : db.exclusivite_totale() DOIT etre
    # pris en premier. Il attend que toutes les requetes deja en cours se
    # terminent -- or plusieurs d'entre elles (ex. create_produit) prennent
    # elles-memes LOCK/db.verrou_ecriture() a un moment de leur traitement.
    # Si on prenait LOCK/db.verrou_ecriture() AVANT d'attendre, on risquerait
    # de les garder pendant qu'on attend qu'une de ces requetes se termine --
    # sauf qu'elle ne peut pas se terminer puisqu'elle attend justement ce
    # meme verrou : interblocage. En attendant D'ABORD que tout le monde ait
    # fini (donc que plus personne ne detient/ne demande ces verrous), on est
    # ensuite certain de les obtenir immediatement, sans contention.
    with db.exclusivite_totale(), LOCK, db.verrou_ecriture():
        try:
            with zipfile.ZipFile(chemin) as z:
                data_dir_resolue = DATA_DIR.resolve()
                for member in z.namelist():
                    cible = (DATA_DIR / member).resolve()
                    if data_dir_resolue != cible and data_dir_resolue not in cible.parents:
                        raise HTTPException(400, "Sauvegarde invalide (contenu suspect).")
                db.close_conn()
                # Nettoie d'eventuels fichiers -wal/-shm laisses par le mode WAL (SQLite) :
                # sinon, apres extraction du .zip, une trace de l'ancienne base pourrait
                # subsister a cote de la base restauree.
                for suffixe in ("-wal", "-shm"):
                    f_ancien = DATA_DIR / f"gestock.db{suffixe}"
                    if f_ancien.exists():
                        f_ancien.unlink()
                z.extractall(DATA_DIR)
                # Rouvre la base restauree ET la met a niveau : une sauvegarde plus ancienne n'a pas
                # forcement les colonnes, index et cumuls ajoutes depuis.
                db.init_db()
            journaliser("RESTAURATION", chemin.name)
            creer_notification(
                "SYSTEME", "restauration-ok", "Restauration effectuée",
                f"Données restaurées depuis {chemin.name}. Reconnectez-vous pour repartir sur des données à jour.",
                titre_en="Restore completed",
                message_en=f"Data restored from {chemin.name}. Please log back in to get the up-to-date data.",
            )
            return {"ok": True}
        except HTTPException:
            raise
        except Exception as e:
            journaliser("RESTAURATION ECHEC", str(e))
            creer_notification("SYSTEME", "restauration-echec", "Échec de la restauration", str(e), titre_en="Restore failed")
            raise HTTPException(500, f"La restauration a échoué : {e}")
