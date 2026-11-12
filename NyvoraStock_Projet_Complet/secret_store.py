"""Resolution centralisee des secrets de l'application.

REGLE : aucun secret ne doit etre ecrit en clair dans le code source.
Ce module est le seul endroit qui sait OU aller chercher un secret.

Ordre de resolution, pour chaque nom de secret :

  1. La variable d'environnement du meme nom (prioritaire).
     -> c'est la methode recommandee en production et sur le poste qui
        fabrique les licences.

  2. Le fichier de secrets local, au format `CLE=valeur` (une par ligne),
     cherche dans l'ordre :
       - chemin force par la variable d'environnement NYVORA_SECRETS_FILE,
       - `<dossier de l'application>/data/secrets.env`  (modifiable sur le
         poste : permet a un client de corriger sans rebuild),
       - `<ressources embarquees>/secrets.env` quand l'application tourne
         empaquetee (PyInstaller), c'est-a-dire le secret fige au moment du
         build via --add-data.
     -> ces fichiers sont ignores par git (voir .gitignore) et ne doivent
        JAMAIS etre ajoutes au depot.

  3. Rien. `get_secret()` renvoie la valeur par defaut, `require_secret()`
     leve une erreur explicite qui dit quoi faire.

Secrets utilises par NyvoraStock (voir secrets.env.example) :

  NYVORA_LICENCE_SECRET             cle HMAC de signature des licences
  NYVORA_LICENCE_SECRET_PRECEDENT   ancienne cle, acceptee en VERIFICATION
                                    seulement, pour ne pas invalider les
                                    licences deja vendues pendant une rotation
  NYVORA_EMAIL_APP_PASSWORD         mot de passe d'application Gmail du
                                    compte email integre
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Dict, Optional

__all__ = [
    "chemin_fichier_secrets",
    "chemins_candidats",
    "get_secret",
    "require_secret",
    "secret_absent",
    "SecretManquant",
]


class SecretManquant(RuntimeError):
    """Un secret obligatoire n'est configure nulle part."""


def _dossier_base() -> Path:
    """Meme logique que server.BASE_DIR, dupliquee ici pour rester importable
    sans dependre de server.py (qui, lui, importe ce module)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def _dossier_ressources() -> Optional[Path]:
    """Dossier temporaire ou PyInstaller re-extrait les fichiers embarques,
    ou None hors execution empaquetee."""
    meipass = getattr(sys, "_MEIPASS", None)
    return Path(meipass) if meipass else None


def chemin_fichier_secrets() -> Path:
    """Emplacement PRINCIPAL, celui dans lequel on ecrit (outils_secrets.py)."""
    force = os.environ.get("NYVORA_SECRETS_FILE", "").strip()
    if force:
        return Path(force).expanduser()
    return _dossier_base() / "data" / "secrets.env"


def chemins_candidats() -> list:
    """Tous les emplacements consultes en LECTURE, par ordre de priorite."""
    chemins = [chemin_fichier_secrets()]
    ressources = _dossier_ressources()
    if ressources is not None:
        chemins.append(ressources / "secrets.env")
    return chemins


_cache_fichier: Optional[Dict[str, str]] = None
_cache_signature: Optional[tuple] = None


def _lire_fichier_secrets() -> Dict[str, str]:
    """Charge (et met en cache) les fichiers de secrets. Le cache est invalide
    des qu'un fichier change, pour ne pas avoir a redemarrer en dev.

    Le premier fichier qui definit une cle gagne : `data/secrets.env` (poste)
    a donc la priorite sur la valeur figee dans le .exe.
    """
    global _cache_fichier, _cache_signature

    chemins = chemins_candidats()
    signature = []
    for chemin in chemins:
        try:
            signature.append((str(chemin), chemin.stat().st_mtime))
        except OSError:
            signature.append((str(chemin), None))
    signature = tuple(signature)

    if _cache_fichier is not None and _cache_signature == signature:
        return _cache_fichier

    valeurs: Dict[str, str] = {}
    for chemin in chemins:
        try:
            contenu = chemin.read_text(encoding="utf-8")
        except OSError:
            continue

        for ligne in contenu.splitlines():
            ligne = ligne.strip()
            if not ligne or ligne.startswith("#") or "=" not in ligne:
                continue
            cle, _, valeur = ligne.partition("=")
            cle = cle.strip()
            valeur = valeur.strip()
            # tolere KEY="valeur" et KEY='valeur'
            if len(valeur) >= 2 and valeur[0] == valeur[-1] and valeur[0] in "\"'":
                valeur = valeur[1:-1]
            if valeur and not valeurs.get(cle):
                valeurs[cle] = valeur

    _cache_fichier, _cache_signature = valeurs, signature
    return valeurs


def get_secret(nom: str, defaut: str = "") -> str:
    """Valeur du secret `nom`, ou `defaut` s'il n'est configure nulle part."""
    depuis_env = os.environ.get(nom, "").strip()
    if depuis_env:
        return depuis_env

    depuis_fichier = _lire_fichier_secrets().get(nom, "").strip()
    if depuis_fichier:
        return depuis_fichier

    return defaut


def secret_absent(nom: str) -> bool:
    return not get_secret(nom)


def require_secret(nom: str, pourquoi: str = "") -> str:
    """Comme get_secret(), mais echoue avec un message actionnable plutot que
    de laisser l'application demarrer dans un etat silencieusement casse."""
    valeur = get_secret(nom)
    if valeur:
        return valeur

    raise SecretManquant(
        "Secret '{nom}' non configure.{contexte}\n"
        "  Corrige de l'une de ces deux facons :\n"
        "    1. definis la variable d'environnement {nom}, ou\n"
        "    2. ajoute la ligne  {nom}=...  dans {fichier}\n"
        "  Genere une valeur avec :\n"
        '    python -c "import secrets; print(secrets.token_hex(32))"\n'
        "  Voir secrets.env.example et SECURITE.md.".format(
            nom=nom,
            contexte=(" " + pourquoi) if pourquoi else "",
            fichier=chemin_fichier_secrets(),
        )
    )
