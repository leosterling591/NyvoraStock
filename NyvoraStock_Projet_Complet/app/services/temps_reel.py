"""Service : changements en temps reel entre les postes.

Chaque ecran ouvert garde une requete GET /api/sync/attendre en attente : le serveur y
repond des que la base change (ajout, modification, suppression faits sur n'importe quel
poste), au lieu que chaque poste vienne verifier toutes les 4 secondes. Les autres postes
rechargent donc leurs donnees aussitot.
"""

import asyncio

from starlette.concurrency import run_in_threadpool

import db

# Filet de securite pour les ecritures faites hors requete HTTP (taches de fond) : la version
# est relue au moins a cet intervalle meme sans signal.
INTERVALLE_VERIFICATION = 1.0

_SIGNAL = {"boucle": None, "evenement": None}


def _evenement() -> asyncio.Event:
    boucle = asyncio.get_running_loop()
    if _SIGNAL["boucle"] is not boucle:
        _SIGNAL.update(boucle=boucle, evenement=asyncio.Event())
    return _SIGNAL["evenement"]


def signaler_changement():
    """Depuis la boucle asyncio, juste apres une ecriture : reveille toutes les attentes."""
    evenement = _evenement()
    _SIGNAL["evenement"] = asyncio.Event()
    evenement.set()


async def attendre_changement(version_connue, delai: float) -> dict:
    """Etat de synchronisation des que la version differe de `version_connue`, ou au bout de
    `delai` secondes. Rend la main aussitot si une restauration de sauvegarde attend que les
    requetes en cours se terminent (voir db.exclusivite_totale)."""
    boucle = asyncio.get_running_loop()
    fin = boucle.time() + delai
    while True:
        evenement = _evenement()  # pris avant la lecture : une ecriture juste apres ne peut pas etre manquee
        etat = await run_in_threadpool(db.obtenir_sync_version)
        reste = fin - boucle.time()
        if etat["version"] != version_connue or reste <= 0 or db.restauration_en_attente():
            return etat
        try:
            await asyncio.wait_for(evenement.wait(), timeout=min(reste, INTERVALLE_VERIFICATION))
        except asyncio.TimeoutError:
            pass
