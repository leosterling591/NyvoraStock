"""Service : sauvegarde."""

from datetime import datetime, timedelta
from pathlib import Path
import db
import json
import threading
import time

from app.config import BASE_DIR, DATA_DIR
from app.core import creer_notification, journaliser


# ---------------------------------------------------------------
# SAUVEGARDE / RESTAURATION
# ---------------------------------------------------------------
def _dossier_sauvegardes() -> Path:
    d = BASE_DIR / "backups"
    d.mkdir(exist_ok=True)
    return d


PARAMS_SAUVEGARDE_DEFAUT = {"auto": False, "frequenceHeures": 24, "dossierExterne": ""}


def charger_parametres_sauvegarde() -> dict:
    raw = db.kv_get_text("parametres_sauvegarde")
    data = dict(PARAMS_SAUVEGARDE_DEFAUT)
    if raw:
        try:
            data.update(json.loads(raw))
        except Exception:
            pass
    return data


def sauvegarder_parametres_sauvegarde(data: dict):
    db.kv_set_text("parametres_sauvegarde", json.dumps(data, ensure_ascii=False, indent=2))


def _executer_sauvegarde(declencheur: str = "manuelle") -> dict:
    """Cree une sauvegarde .zip coherente de data/ sur disque (dossier backups/).
    La base SQLite est capturee via l'API de sauvegarde native de SQLite (et non
    par une simple copie du fichier), ce qui garantit un instantane coherent
    meme si une ecriture est en cours ailleurs au meme instant. Tous les
    fichiers de data/ sont inclus, y compris les fichiers caches comme la cle
    de chiffrement des emails (.email_key), sans laquelle un mot de passe
    email restaure deviendrait illisible. Si un dossier externe est configure
    (cle USB, dossier synchronise cloud...), une copie y est deposee en plus."""
    import zipfile
    import shutil
    import tempfile

    backups_dir = _dossier_sauvegardes()
    horodatage = datetime.now().strftime("%Y%m%d_%H%M%S")
    chemin = backups_dir / f"nyvorastock_backup_{horodatage}.zip"
    try:
        with tempfile.TemporaryDirectory() as tmp:
            snapshot_db = Path(tmp) / "gestock.db"
            db.snapshot_vers(snapshot_db)
            with zipfile.ZipFile(chemin, "w", zipfile.ZIP_DEFLATED) as z:
                z.write(snapshot_db, arcname="gestock.db")
                for f in DATA_DIR.glob("*"):
                    if f.is_file() and f.name != "gestock.db":
                        z.write(f, arcname=f.name)
        taille_ko = round(chemin.stat().st_size / 1024, 1)

        copie_externe = None
        dossier_externe = (charger_parametres_sauvegarde().get("dossierExterne") or "").strip()
        if dossier_externe:
            try:
                dest_dir = Path(dossier_externe)
                if dest_dir.is_dir():
                    shutil.copy2(chemin, dest_dir / chemin.name)
                    copie_externe = str(dest_dir / chemin.name)
                else:
                    journaliser("SAUVEGARDE", f"Dossier externe introuvable : {dossier_externe}")
            except Exception as e:
                journaliser("SAUVEGARDE", f"Copie externe échouée : {e}")

        detail = f"{chemin.name} ({taille_ko} Ko)" + (" + copie externe" if copie_externe else "")
        detail_en = f"{chemin.name} ({taille_ko} KB)" + (" + external copy" if copie_externe else "")
        journaliser("SAUVEGARDE", f"[{declencheur}] {detail}")
        creer_notification("SYSTEME", "sauvegarde-ok", "Sauvegarde effectuée", detail,
                            titre_en="Backup completed", message_en=detail_en)
        return {"ok": True, "fichier": chemin.name, "tailleKo": taille_ko, "copieExterne": copie_externe}
    except Exception as e:
        journaliser("SAUVEGARDE ECHEC", f"[{declencheur}] {e}")
        creer_notification("SYSTEME", "sauvegarde-echec", "Échec de la sauvegarde", str(e), titre_en="Backup failed")
        raise


def _boucle_sauvegarde_automatique():
    """Verifie chaque heure si une sauvegarde automatique est due, d'apres les
    parametres definis dans l'interface (Sauvegardes). Tourne dans un thread
    d'arriere-plan independant des requetes HTTP : ne necessite donc aucune
    authentification, contrairement a un appel programme sur l'API elle-meme."""
    while True:
        time.sleep(3600)
        try:
            params = charger_parametres_sauvegarde()
            if not params.get("auto"):
                continue
            freq_h = max(1, int(params.get("frequenceHeures", 24)))
            derniere = db.kv_get_text("derniere_sauvegarde_auto")
            if derniere:
                ecoulé = (datetime.now() - datetime.fromisoformat(derniere)).total_seconds()
                if ecoulé < freq_h * 3600:
                    continue
            _executer_sauvegarde("auto")
            db.kv_set_text("derniere_sauvegarde_auto", datetime.now().isoformat())
        except Exception as e:
            try:
                journaliser("SAUVEGARDE ECHEC", f"[auto] {e}")
            except Exception:
                pass


def _demarrer_sauvegarde_automatique():
    threading.Thread(target=_boucle_sauvegarde_automatique, daemon=True).start()
