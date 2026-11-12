"""Assemblage de l'application FastAPI.

Cree `app`, installe middlewares et handlers d'exception, puis branche les
routers. Seul module qui connait tous les autres.
"""

from fastapi import FastAPI, HTTPException, Request, Query
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response, JSONResponse
from functools import partial
import asyncio
import db
import gzip
import json
import licence
import os
import requests
import secrets
import threading
import time

from app import config
from app.config import logger
from app.services import postes
from app.core import (
    LICENCE_EXEMPTES,
    PUBLIC_PATHS,
    SESSIONS,
    SESSION_DUREE_SECONDES,
    _JETONS_LOCAUX_VERS_DISTANTS,
    _current_actor,
    _hors_ligne_en_cours,
    session_valide,
)
from app.services.synchronisation import (
    CHEMIN_ATTENTE_CHANGEMENT,
    CHEMINS_ATTENTE_EMAIL,
    CHEMINS_EXCLUS_DU_PROXY,
    CHEMINS_MIROIR_LECTURE,
    DELAI_REPONSE_ATTENTE_CHANGEMENT,
    DELAI_REPONSE_EMAIL,
    DELAI_RESEAU,
    DELAI_RETOUR,
    EXECUTEUR_RESEAU,
    PREFIXES_AUTH_HORS_LIGNE,
    PREFIXES_ECRITURE_HORS_LIGNE,
    PREFIXES_IDEMPOTENCE_AUTO,
    RW_EXEMPTES,
    _capturer_dans_outbox,
    _capturer_identifiants_si_login,
    _relogin_distant,
    _synchroniser_comptes_si_admin,
    _url_distante,
    entetes_licence_poste,
    envoyer_au_serveur,
    lien_coupe,
    noter_echange_reussi,
    noter_serveur_injoignable,
    planifier_mise_a_jour_miroir,
    reveiller_sonde,
)
from app.services.temps_reel import signaler_changement


# ---------------------------------------------------------------
# API
# ---------------------------------------------------------------
app = FastAPI(title="NyvoraStock API")


# CORS : par defaut ouvert (necessaire quand frontend.html est ouvert directement en
# double-clic, ce qui donne une origine "null"/fichier different de localhost:8000).
# Sur un poste sensible ou en entreprise, on peut restreindre aux origines de confiance
# via la variable d'environnement NYVORA_STOCK_CORS_ORIGINS="http://localhost:8000,http://192.168.1.10:8000".
# Comme l'authentification se fait par jeton (Authorization: Bearer ...) et non par cookie,
# un site tiers ne peut de toute facon pas se faire passer pour un utilisateur deja connecte
# via une simple requete cross-site : il n'y a pas de session automatique a voler.
_cors_env = os.environ.get("NYVORA_STOCK_CORS_ORIGINS", "").strip()


_cors_origins = [o.strip() for o in _cors_env.split(",") if o.strip()] or ["*"]


app.add_middleware(
    CORSMiddleware, allow_origins=_cors_origins, allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


# Taille maximale acceptee pour le corps d'une requete (protege contre un envoi
# volontairement enorme -- ex. un faux "en-tete PDF" de plusieurs centaines de Mo --
# qui saturerait la memoire du serveur). 25 Mo est largement suffisant pour les PDF
# d'en-tete et les pieces jointes email utilisees par l'application.
TAILLE_MAX_REQUETE_OCTETS = 25 * 1024 * 1024


# Reponses JSON compressees pour les postes du reseau (jusqu'a 10x moins de donnees), jamais pour la fenetre locale.
TAILLE_MIN_GZIP = 1400


def _gzip_utile(request: Request, response) -> bool:
    return (request.url.path.startswith("/api/")
            and "gzip" in (request.headers.get("accept-encoding") or "")
            and (response.headers.get("content-type") or "").startswith("application/json")
            and "content-encoding" not in response.headers
            and not (request.client and request.client.host in ("127.0.0.1", "::1")))


async def _compresser_gzip(response) -> Response:
    corps = b"".join([morceau async for morceau in response.body_iterator])
    entetes = {k: v for k, v in response.headers.items() if k.lower() != "content-length"}
    if len(corps) >= TAILLE_MIN_GZIP:
        corps = await asyncio.to_thread(gzip.compress, corps, 5) if len(corps) > 100_000 else gzip.compress(corps, 5)
        entetes["Content-Encoding"] = "gzip"
        entetes["Vary"] = "Accept-Encoding"
    return Response(content=corps, status_code=response.status_code, headers=entetes)


def _refus_licence_poste_locale():
    """Poste Client : reponse 402 si CET ordinateur n'a pas de licence active, sinon None."""
    etat = licence.licence_locale()["etat"]
    if etat["statut"] == "active":
        return None
    expiree = etat["statut"] == "expiree"
    return JSONResponse(status_code=402, content={
        "detail": ("La licence de cet ordinateur a expiré : activez une nouvelle clé pour ce poste." if expiree else
                   "Cet ordinateur n'a pas encore de licence NyvoraStock : chaque poste doit activer sa propre clé."),
        "code": "LICENCE_POSTE_EXPIREE" if expiree else "LICENCE_POSTE_ABSENTE",
        "licence": dict(etat, portee="poste"),
    })


@app.middleware("http")
async def limite_taille_et_entetes_securite(request: Request, call_next):
    content_length = request.headers.get("content-length")
    if content_length and content_length.isdigit() and int(content_length) > TAILLE_MAX_REQUETE_OCTETS:
        return JSONResponse(status_code=413, content={"detail": "Fichier ou requête trop volumineuse."})
    response = await call_next(request)
    # En-tetes de securite "defense en profondeur" : n'empechent pas une attaque a eux
    # seuls, mais ferment plusieurs portes classiques (clickjacking, sniffing MIME,
    # fuite de referrer, mise en cache de donnees sensibles par le navigateur...).
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    elif "Cache-Control" not in response.headers:
        # Interface (HTML/JS/CSS) revalidee a chaque chargement : sans ca un navigateur gardait l'ancien JS apres une mise a jour.
        response.headers["Cache-Control"] = "no-cache"
    if _gzip_utile(request, response):
        return await _compresser_gzip(response)
    return response


@app.middleware("http")
async def suivi_postes_connectes(request: Request, call_next):
    """Liste des machines connectees (Gestion des comptes, voir services/postes.py).
    Declare AVANT auth_middleware, donc execute APRES lui : request.state.user
    est deja renseigne pour les requetes authentifiees."""
    if config.MODE != "client_local" and request.url.path.startswith("/api/") and request.method != "OPTIONS":
        postes.enregistrer_requete(request)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def erreur_validation_simplifiee(request: Request, exc: RequestValidationError):
    """BUG CORRIGE : par defaut, FastAPI renvoie les erreurs de validation Pydantic sous
    forme de liste d'objets ({"detail": [{"msg": "...", "loc": [...], ...}, ...]}), alors
    que tout le reste de l'API renvoie {"detail": "message texte"}. Le frontend lit
    `(await res.json()).detail` et l'affiche directement dans un toast : sans ce handler,
    une erreur de validation (ex. nom vide, quantite negative) afficherait "[object
    Object]" au lieu d'un message comprehensible. On reduit ici la liste au premier
    message d'erreur, en francais, pour rester coherent avec le reste de l'API."""
    premiere = exc.errors()[0] if exc.errors() else None
    message = premiere["msg"].replace("Value error, ", "") if premiere else "Données invalides."
    return JSONResponse(status_code=400, content={"detail": message})


@app.exception_handler(Exception)
async def erreur_interne_sans_fuite(request: Request, exc: Exception):
    """SECURITE : filet de securite pour toute exception non prevue. Sans ce handler,
    une erreur inattendue pourrait soit faire planter la reponse de facon incoherente,
    soit (selon la configuration) exposer la trace Python complete (chemins de fichiers,
    requetes SQL, structure interne...) au client. On journalise la trace complete
    cote serveur pour le diagnostic, et on ne renvoie au client qu'un message generique,
    dans le meme format {"detail": "..."} que le reste de l'API."""
    logger.exception("Erreur interne non gérée sur %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Une erreur interne est survenue. Réessayez, ou contactez un administrateur si cela persiste."})


@app.middleware("http")
async def auth_middleware(request: Request, call_next):
    if request.method == "OPTIONS" or not request.url.path.startswith("/api/") or request.url.path == "/":
        return await call_next(request)
    if request.url.path not in LICENCE_EXEMPTES and config.MODE == "client_local":
        # Poste Client servi en secours local (Poste Serveur injoignable) : c'est la
        # licence de CET ordinateur qui s'applique (une cle par ordinateur).
        refus = _refus_licence_poste_locale()
        if refus:
            return refus
    if request.url.path not in LICENCE_EXEMPTES and config.MODE != "client_local":
        # Sur un Poste Client, la licence est une notion du Poste Serveur : ce
        # n'est JAMAIS ce processus local (secours hors-ligne) qui l'applique,
        # mais le Serveur distant au moment ou la requete lui est transmise
        # (voir synchronisation_hors_ligne_middleware, qui s'execute avant
        # celui-ci). Appliquer aussi ce controle ICI bloquerait a tort tout
        # secours local, puisque ce poste n'a jamais active sa propre licence.
        etat = licence.etat_licence()
        if etat["statut"] != "active":
            return JSONResponse(
                status_code=402,
                content={
                    "detail": "Licence NyvoraStock absente ou expirée. Activez une clé de licence pour continuer.",
                    "code": "LICENCE_INVALIDE",
                    "licence": etat,
                },
            )
        refus_poste = postes.controler_licence_poste(request)
        if refus_poste:
            return JSONResponse(status_code=402, content=refus_poste)
    if request.url.path in PUBLIC_PATHS:
        return await call_next(request)
    token = (request.headers.get("authorization") or "").replace("Bearer ", "").strip()
    session = session_valide(token)
    if not session:
        return JSONResponse(status_code=401, content={"detail": "Session invalide ou expirée. Merci de vous reconnecter."})
    request.state.user = session
    _current_actor["name"] = session["username"]
    try:
        return await call_next(request)
    finally:
        _current_actor["name"] = "système"


@app.middleware("http")
async def synchronisation_hors_ligne_middleware(request: Request, call_next):
    """Middleware "proxy + secours local", actif uniquement en config.MODE ==
    "client_local" (voir le commentaire general en tete de cette section).
    Ajoute EN DERNIER (donc le plus a l'exterieur) pour s'executer avant
    l'authentification/la verification de licence locales : une requete
    transmise avec succes au vrai Serveur ne doit jamais etre bloquee par
    l'etat local (session, licence...) de ce poste."""
    chemin = request.url.path
    if (config.MODE != "client_local" or not chemin.startswith("/api/")
            or chemin in CHEMINS_EXCLUS_DU_PROXY or chemin.startswith("/api/horsligne")):
        return await call_next(request)

    methode = request.method
    corps_brut = await request.body() if methode in ("POST", "PUT", "DELETE") else b""

    if methode == "OPTIONS":
        return await call_next(request)

    refus = _refus_licence_poste_locale()
    if refus:
        return refus

    entetes_sortants = dict(entetes_licence_poste())
    jeton_original = (request.headers.get("authorization") or "").replace("Bearer ", "").strip()
    if jeton_original:
        jeton_distant = _JETONS_LOCAUX_VERS_DISTANTS.get(jeton_original, jeton_original)
        entetes_sortants["Authorization"] = f"Bearer {jeton_distant}"
    if request.headers.get("content-type"):
        entetes_sortants["Content-Type"] = request.headers["content-type"]
    cle_idempotence = None
    if methode in ("POST", "PUT", "DELETE") and chemin.startswith(PREFIXES_IDEMPOTENCE_AUTO):
        cle_idempotence = request.headers.get("idempotency-key") or secrets.token_hex(16)
        entetes_sortants["Idempotency-Key"] = cle_idempotence
    rejouable = methode == "GET" or cle_idempotence is not None or chemin in PREFIXES_AUTH_HORS_LIGNE

    # Coupure confirmee : les lectures sont servies tout de suite depuis la copie locale (aucune
    # attente reseau) ; une ecriture tente encore une fois le Serveur, au cas ou il serait deja revenu.
    hors_ligne = lien_coupe()
    if hors_ligne:
        reveiller_sonde()
    attente_email = chemin.startswith(CHEMINS_ATTENTE_EMAIL)
    attente_changement = chemin == CHEMIN_ATTENTE_CHANGEMENT
    if config.ADRESSE_SERVEUR_DISTANT and (not hors_ligne or methode != "GET"):
        boucle = asyncio.get_running_loop()
        delai = DELAI_RETOUR if hors_ligne else DELAI_RESEAU
        if attente_email:
            delai = (delai[0], DELAI_REPONSE_EMAIL)
        elif attente_changement:
            delai = (delai[0], DELAI_REPONSE_ATTENTE_CHANGEMENT)
        envoyer = partial(
            envoyer_au_serveur, methode, _url_distante(chemin, request.url.query), rejouable,
            delai, 1 if hors_ligne else None,
            headers=entetes_sortants, data=corps_brut or None,
        )
        try:
            reponse_distante = await boucle.run_in_executor(EXECUTEUR_RESEAU, envoyer)
            # Jeton local non reconnu par le Serveur (session ouverte hors-ligne,
            # jamais transmise au Serveur) : on tente une reconnexion silencieuse
            # avec les derniers identifiants connus, puis on rejoue la requete une
            # seule fois avec le vrai jeton obtenu.
            if reponse_distante.status_code == 401 and jeton_original and jeton_original not in _JETONS_LOCAUX_VERS_DISTANTS:
                nouveau_jeton = await boucle.run_in_executor(EXECUTEUR_RESEAU, _relogin_distant)
                if nouveau_jeton:
                    _JETONS_LOCAUX_VERS_DISTANTS[jeton_original] = nouveau_jeton
                    entetes_sortants["Authorization"] = f"Bearer {nouveau_jeton}"
                    reponse_distante = await boucle.run_in_executor(EXECUTEUR_RESEAU, envoyer)
            noter_echange_reussi()
            _capturer_identifiants_si_login(chemin, corps_brut)
            if chemin == "/api/auth/logout":
                SESSIONS.pop(jeton_original, None)
            if chemin == "/api/auth/login" and reponse_distante.status_code == 200:
                try:
                    info = reponse_distante.json()
                    # Miroir de session : les endpoints purement locaux
                    # (/api/horsligne/...) valident les jetons contre LES
                    # SESSIONS DE CE PROCESSUS. Comme la connexion elle-meme
                    # vient d'etre proxee (donc validee cote Serveur, jamais
                    # traitee par le handler local de login()), ce processus
                    # ne connaitrait sinon jamais ce jeton.
                    SESSIONS[info["token"]] = {
                        "username": info["username"], "role": info["role"],
                        "expires": time.time() + SESSION_DUREE_SECONDES,
                    }
                    threading.Thread(
                        target=_synchroniser_comptes_si_admin,
                        args=(info.get("token"), info.get("role")), daemon=True,
                    ).start()
                except Exception:
                    pass
            if methode == "GET" and chemin in CHEMINS_MIROIR_LECTURE and reponse_distante.status_code == 200:
                planifier_mise_a_jour_miroir(chemin, request.url.query, reponse_distante.content)
            entetes_reponse = {}
            if reponse_distante.headers.get("content-disposition"):
                entetes_reponse["Content-Disposition"] = reponse_distante.headers["content-disposition"]
            # ce middleware est plus exterieur que celui qui pose cet en-tete sur les reponses locales
            entetes_reponse["Cache-Control"] = "no-store"
            entetes_reponse["X-Nyvora-Source"] = "serveur"
            contenu = reponse_distante.content
            if reponse_distante.status_code == 402:
                try:
                    donnees = reponse_distante.json()
                    if donnees.get("code") == "LICENCE_INVALIDE":
                        donnees["code"] = "LICENCE_SERVEUR_INVALIDE"  # licence du Poste Serveur, pas de ce poste
                        contenu = json.dumps(donnees, ensure_ascii=False).encode("utf-8")
                except ValueError:
                    pass
            return Response(
                content=contenu, status_code=reponse_distante.status_code,
                media_type=reponse_distante.headers.get("content-type"), headers=entetes_reponse,
            )
        except requests.ReadTimeout:
            if attente_changement:
                # Le Serveur a recu l'attente mais sa reponse tarde : l'ecran la relancera.
                return JSONResponse(status_code=504, content={"detail": "Le Poste Serveur tarde à répondre.", "attente": True})
            if not attente_email:
                noter_serveur_injoignable()
            else:
                # Le Serveur a recu la requete mais le serveur email ne lui a pas repondu a temps.
                return JSONResponse(status_code=503, content={
                    "detail": "Le serveur email ne répond pas : la connexion Internet du Poste Serveur est "
                              "indisponible ou trop lente. Réessayez dans un instant.",
                    "code": "INTERNET_INDISPONIBLE",
                })
        except requests.RequestException:
            noter_serveur_injoignable()

    # Le Serveur distant est injoignable (ou aucune adresse configuree) :
    # bascule sur la base locale. L'interface sait ainsi qu'elle devra recharger
    # ces donnees depuis le Serveur des son retour (voir api() dans 03-api-client.js).
    if methode == "GET":
        reponse_locale = await call_next(request)
        reponse_locale.headers["X-Nyvora-Source"] = "local"
        return reponse_locale

    if chemin in PREFIXES_AUTH_HORS_LIGNE:
        # Connexion/deconnexion hors-ligne : verifiees contre la derniere
        # copie locale des comptes (voir _synchroniser_comptes_si_admin).
        # Jamais mises en file d'attente (rien a "rejouer" pour une session).
        reponse_locale = await call_next(request)
        if chemin == "/api/auth/login":
            corps_reponse = b""
            async for portion in reponse_locale.body_iterator:
                corps_reponse += portion
            _capturer_identifiants_si_login(chemin, corps_brut)
            return Response(
                content=corps_reponse, status_code=reponse_locale.status_code,
                media_type=reponse_locale.media_type, headers=dict(reponse_locale.headers),
            )
        return reponse_locale

    if not chemin.startswith(PREFIXES_ECRITURE_HORS_LIGNE):
        return JSONResponse(
            status_code=503,
            content={
                "detail": "Action indisponible hors-ligne : cette opération nécessite une connexion au Poste Serveur.",
                "horsLigne": True,
            },
        )

    jeton_ctx = _hors_ligne_en_cours.set(True)
    try:
        reponse_locale = await call_next(request)
    finally:
        _hors_ligne_en_cours.reset(jeton_ctx)

    if reponse_locale.status_code < 300:
        corps_reponse = b""
        async for portion in reponse_locale.body_iterator:
            corps_reponse += portion
        try:
            reponse_json = json.loads(corps_reponse) if corps_reponse else None
        except Exception:
            reponse_json = None
        await asyncio.to_thread(_capturer_dans_outbox, methode, chemin, corps_brut, reponse_json, cle_idempotence)
        _capturer_identifiants_si_login(chemin, corps_brut)
        entetes_locaux = dict(reponse_locale.headers)
        entetes_locaux["X-Nyvora-Source"] = "local"
        return Response(
            content=corps_reponse, status_code=reponse_locale.status_code,
            media_type=reponse_locale.media_type, headers=entetes_locaux,
        )
    return reponse_locale


@app.middleware("http")
async def signaler_ecritures_temps_reel(request: Request, call_next):
    """Apres chaque ecriture, reveille les postes qui attendent un changement (/api/sync/attendre)."""
    reponse = await call_next(request)
    if request.method in ("POST", "PUT", "PATCH", "DELETE") and request.url.path.startswith("/api/"):
        signaler_changement()
    return reponse


@app.middleware("http")
async def garde_lecteurs_ecrivain(request: Request, call_next):
    """BUG CORRIGE : une restauration de sauvegarde (/api/system/restore)
    ferme la connexion SQLite, remplace le fichier gestock.db par celui du
    zip, puis rouvre une connexion -- voir db.verrou_ecriture(). Si une AUTRE
    requete HTTP (dans n'importe quel autre onglet/poste connecte) lisait la
    base A CE MOMENT PRECIS, elle tombait sur un fichier a moitie remplace ou
    disparu : "disk I/O error", "unable to open database file", voire
    "database disk image is malformed" -- reproduit sous charge concurrente
    avec repro_bug.py. Ce middleware fait attendre chaque requete normale
    tant qu'une restauration est en attente/en cours (voir
    db.exclusivite_totale(), qui n'autorise la restauration a continuer que
    lorsque plus aucune requete n'est en cours), pour qu'aucune requete ne
    puisse jamais toucher le fichier pendant son remplacement.

    IMPORTANT (place dans le fichier) : ce middleware est declare EN DERNIER
    parmi les `@app.middleware("http")` de ce fichier, ce qui le rend le plus
    EXTERIEUR de tous (FastAPI empile les middlewares dans l'ordre inverse de
    leur declaration). Il doit englober TOUS les autres, y compris
    `auth_middleware` : celui-ci fait lui-meme une lecture en base a chaque
    requete (`licence.etat_licence()`) qui doit donc, elle aussi, attendre
    son tour derriere une eventuelle restauration en cours -- sans quoi le
    meme genre d'erreur se reproduit, juste un cran plus tot dans la chaine."""
    if request.url.path in RW_EXEMPTES:
        return await call_next(request)
    # entrer_lecture() peut bloquer (le temps d'une restauration en cours) :
    # on le fait dans un thread a part, jamais directement dans la boucle
    # asyncio, pour ne pas geler TOUTES les requetes du processus pendant
    # l'attente (voir le commentaire de entrer_lecture() dans db.py).
    await asyncio.to_thread(db.entrer_lecture)
    try:
        return await call_next(request)
    finally:
        await asyncio.to_thread(db.sortir_lecture)


@app.middleware("http")
async def idempotence_rejeu_horsligne(request: Request, call_next):
    """CORRECTIF DOUBLONS (suite, section 9 de SYNCHRONISATION_HORS_LIGNE.md) :
    protege contre une CREATION EN DOUBLE cote DONNEES -- pas seulement une
    demande de validation en double -- quand un Poste Client retente une
    ecriture de sa file d'attente hors-ligne (_executer_synchronisation)
    apres un timeout/une coupure reseau. Dans ce cas, le Serveur a pu
    recevoir ET EXECUTER la requete AVEC SUCCES, seule la REPONSE s'etant
    perdue en route : le Poste Client, ne sachant pas si ca a marche,
    retente alors EXACTEMENT la meme ecriture (meme methode, meme chemin,
    meme corps) -- sans cette protection, cela creerait un DEUXIEME
    produit/categorie/mouvement/document identique.

    Cle d'idempotence : chaque operation mise en file d'attente cote Poste
    Client recoit, UNE SEULE FOIS, une cle aleatoire stable
    (sync_outbox.cleIdempotence, voir db.outbox_ajouter) -- reutilisee pour
    TOUTES les tentatives de rejeu de CETTE MEME operation, y compris apres
    un remappage d'id ou un redemarrage du Poste Client.
    _executer_synchronisation() l'envoie dans l'entete "Idempotency-Key".
    Entierement invisible/inoffensif pour le reste du trafic (frontend
    normal, toute autre integration) qui n'envoie jamais cet entete : ce
    middleware se contente alors d'un call_next() normal, rien de plus.

    Fonctionnement : la PREMIERE fois qu'une cle est vue, la requete
    s'execute normalement -- ce middleware est volontairement declare EN
    DERNIER, donc le plus EXTERIEUR de tous (voir garde_lecteurs_ecrivain
    juste au-dessus) -- et, si elle reussit (< 300), sa reponse est
    memorisee (sync_idempotence). Toute tentative ULTERIEURE avec la MEME
    cle renvoie directement cette reponse memorisee, SANS jamais rappeler le
    gestionnaire de route -- donc sans jamais rejouer l'ecriture. Les
    reponses d'echec (409 version-conflit, 404 produit supprime entre-temps,
    5xx...) ne sont volontairement PAS memorisees : ce sont deja des culs-de-
    sac geres par _executer_synchronisation() (l'operation part dans
    sync_conflits et quitte la file d'attente, elle n'est jamais renvoyee
    une deuxieme fois avec la meme cle par le chemin automatique), et les
    memoriser figerait a tort un 401 transitoire (jeton expire pendant le
    rejeu) qui aurait pourtant pu reussir au prochain essai avec un jeton
    frais."""
    cle = request.headers.get("Idempotency-Key")
    if not cle or request.method not in ("POST", "PUT", "DELETE"):
        return await call_next(request)
    # Une nouvelle tentative peut arriver pendant que la premiere s'execute encore (connexion coupee
    # juste apres l'envoi) : elle attend sa fin puis recoit sa reponse, sans jamais s'executer.
    entree = _VERROUS_IDEMPOTENCE.setdefault(cle, [asyncio.Lock(), 0])
    entree[1] += 1
    try:
        async with entree[0]:
            return await _requete_idempotente(cle, request, call_next)
    finally:
        entree[1] -= 1
        if not entree[1]:
            _VERROUS_IDEMPOTENCE.pop(cle, None)


_VERROUS_IDEMPOTENCE: dict = {}


async def _requete_idempotente(cle: str, request: Request, call_next):
    try:
        dejavu = await asyncio.to_thread(db.idempotence_obtenir, cle)
    except Exception:
        logger.exception("Echec de la lecture du cache d'idempotence (cle=%s)", cle)
        dejavu = None
    if dejavu is not None:
        entetes = {}
        if dejavu.get("contentDisposition"):
            entetes["Content-Disposition"] = dejavu["contentDisposition"]
        return Response(
            content=dejavu["corps"], status_code=dejavu["statutCode"],
            media_type=dejavu.get("contentType"), headers=entetes,
        )
    reponse = await call_next(request)
    if reponse.status_code >= 300:
        return reponse
    corps_reponse = b""
    async for portion in reponse.body_iterator:
        corps_reponse += portion
    try:
        await asyncio.to_thread(
            db.idempotence_enregistrer, cle, request.method, request.url.path,
            reponse.status_code, corps_reponse, reponse.media_type,
            reponse.headers.get("content-disposition"),
        )
    except Exception:
        logger.exception("Echec de l'ecriture du cache d'idempotence (cle=%s)", cle)
    return Response(
        content=corps_reponse, status_code=reponse.status_code,
        media_type=reponse.media_type, headers=dict(reponse.headers),
    )



# ---------------------------------------------------------------
# Branchement des routers
#
# L'ordre reproduit celui des routes dans l'ancien server.py : deux
# chemins peuvent se recouvrir, c'est le premier enregistre qui gagne.
# ---------------------------------------------------------------
from app.routers import horsligne as routeur_horsligne
from app.routers import frontend as routeur_frontend
from app.routers import licence as routeur_licence
from app.routers import auth as routeur_auth
from app.routers import comptes as routeur_comptes
from app.routers import postes as routeur_postes
from app.routers import systeme as routeur_systeme
from app.routers import notifications as routeur_notifications
from app.routers import configuration as routeur_configuration
from app.routers import emails as routeur_emails
from app.routers import produits as routeur_produits
from app.routers import fournisseurs as routeur_fournisseurs
from app.routers import mouvements as routeur_mouvements
from app.routers import clients as routeur_clients
from app.routers import documents as routeur_documents
from app.routers import journal as routeur_journal
from app.routers import ia as routeur_ia
from app.routers import dashboard as routeur_dashboard

app.include_router(routeur_horsligne.router)
app.include_router(routeur_frontend.router)
app.include_router(routeur_licence.router)
app.include_router(routeur_auth.router)
app.include_router(routeur_comptes.router)
app.include_router(routeur_postes.router)
app.include_router(routeur_systeme.router)
app.include_router(routeur_notifications.router)
app.include_router(routeur_configuration.router)
app.include_router(routeur_emails.router)
app.include_router(routeur_produits.router)
app.include_router(routeur_fournisseurs.router)
app.include_router(routeur_mouvements.router)
app.include_router(routeur_clients.router)
app.include_router(routeur_documents.router)
app.include_router(routeur_journal.router)
app.include_router(routeur_ia.router)
app.include_router(routeur_dashboard.router)


# ---------------------------------------------------------------
# Fichiers statiques de l'interface
#
# frontend.html ne contient plus que le balisage : son CSS et son
# JavaScript vivent dans assets/css/ et assets/js/ (voir le decoupage
# decrit dans frontend.html). Ils doivent donc etre servis par l'API.
#
# Pas d'authentification requise ici : auth_middleware laisse deja passer
# tout ce qui ne commence pas par /api/, et il le faut -- ces fichiers sont
# necessaires pour afficher l'ecran de connexion lui-meme.
# ---------------------------------------------------------------
from fastapi.staticfiles import StaticFiles

app.mount("/assets", StaticFiles(directory=str(config.RESOURCE_DIR / "assets")), name="assets")


# ---------------------------------------------------------------
# Taches de demarrage
#
# Meme mecanisme que l'ancien decorateur @app.on_event("startup") :
# les fonctions vivent desormais dans leur service, seul le
# branchement est centralise ici.
# ---------------------------------------------------------------
from app.services.sauvegarde import _demarrer_sauvegarde_automatique
from app.services.emailing import _demarrer_rapports_automatiques

app.on_event("startup")(_demarrer_sauvegarde_automatique)
app.on_event("startup")(_demarrer_rapports_automatiques)
