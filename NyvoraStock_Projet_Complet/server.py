"""Point d'entree historique de l'API NyvoraStock.

Le code a ete decoupe : il vit desormais dans le paquet `app/`.

    app/config.py              chemins, environnement, journalisation
    app/core.py                etat partage, acces donnees, regles communes
    app/schemas.py             modeles Pydantic
    app/services/...           PDF, Excel, email, IA, sauvegarde, synchro
    app/routers/...            un module par famille d'endpoints
    app/main.py                assemblage (middlewares + branchement routers)

Ce fichier reste pour deux raisons :

1. `python server.py` doit continuer a demarrer le serveur, comme avant
   (README, scripts de lancement, test_reseau_2_postes.py).
2. `import server` puis `server.<quelque chose>` doit continuer a marcher :
   les launchers et les anciens tests s'appuient dessus. Le `__getattr__`
   ci-dessous resout n'importe quel ancien nom vers le module du paquet qui
   le definit desormais.

ATTENTION — une limite a connaitre : `server.X = valeur` ne se propage PAS
au paquet. Pour modifier une configuration a l'execution (dans un test, par
exemple), il faut viser le module qui la porte :

    import app.config
    app.config.MODE = "client_local"     # et non server.MODE = ...
"""

import os
import sys

from app import config, core, schemas
from app.main import app
from app.services import (
    emailing,
    excel,
    ia,
    mise_en_page,
    nombres,
    pdf,
    sauvegarde,
    synchronisation,
)

__all__ = ["app", "config", "core", "schemas"]

# Ordre de resolution pour __getattr__ : du plus specifique au plus general.
_MODULES_COMPAT = (
    core,
    config,
    schemas,
    synchronisation,
    emailing,
    excel,
    pdf,
    ia,
    sauvegarde,
    mise_en_page,
    nombres,
)


def __getattr__(nom):
    """Resout `server.<ancien_nom>` vers le module du paquet qui le definit.

    Appele par Python uniquement quand `nom` est introuvable dans ce module
    (PEP 562), donc sans cout sur les acces normaux.
    """
    for module in _MODULES_COMPAT:
        try:
            return getattr(module, nom)
        except AttributeError:
            continue
    raise AttributeError(
        "'server' n'expose pas '%s'. Le code a ete decoupe dans le paquet "
        "app/ : cherchez le symbole dans app/core.py, app/services/ ou "
        "app/routers/." % nom
    )


def __dir__():
    noms = set(globals())
    for module in _MODULES_COMPAT:
        noms.update(dir(module))
    return sorted(noms)


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", 8000))
    # SECURITE : par defaut, le serveur n'ecoute que sur cette machine (127.0.0.1).
    # C'est suffisant pour l'usage documente (frontend.html ou l'appli de bureau sur le
    # meme poste). Si l'equipe a vraiment besoin d'un acces depuis d'autres postes du
    # reseau local (plusieurs employes -> un seul serveur), definir explicitement
    # NYVORA_STOCK_HOST=0.0.0.0 -- mais alors s'assurer que le reseau lui-meme est de
    # confiance (Wi-Fi d'entreprise proteges, pas un reseau public/partage), car la
    # protection anti-force-brute limite les tentatives mais ne remplace pas un
    # reseau isole.
    host = os.environ.get("NYVORA_STOCK_HOST", "127.0.0.1")
    if host != "127.0.0.1":
        print(f"  ATTENTION : le serveur va écouter sur {host} (accessible depuis le réseau), "
              f"pas seulement depuis cet ordinateur. Assurez-vous que le réseau est de confiance.\n")
    print(f"\n  NyvoraStock API demarree -> http://localhost:{port}  (donnees dans {config.DATA_DIR})\n")
    uvicorn.run(app, host=host, port=port)
