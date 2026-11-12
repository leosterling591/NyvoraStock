"""Service : synchronisation."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from requests.adapters import HTTPAdapter
from typing import Dict, List, Optional
from urllib.parse import quote
from urllib3.connection import HTTPConnection
from urllib3.exceptions import ConnectTimeoutError, NewConnectionError
import db
import hashlib
import json
import licence
import platform
import re
import requests
import socket
import threading
import time

from app import config
from app.config import logger
from app.core import ID_LOCAL_BASE, _CLIENTS_CREES_HORS_LIGNE, _DEMANDE_VALIDATION_LOCALE


# =================================================================
# SYNCHRONISATION HORS-LIGNE (Poste Client uniquement, MODE == "client_local")
# =================================================================
# Principe general : un Poste Client fait desormais tourner CE MEME serveur
# EN LOCAL (voir launcher_client.py), avec sa propre base SQLite locale, et sa
# fenetre pointe TOUJOURS vers http://127.0.0.1:<port>/ (jamais directement
# vers le Poste Serveur distant). Pour chaque requete /api/... :
#   1) on essaie de la transmettre TELLE QUELLE au vrai Poste Serveur
#      (quelques secondes de delai maximum) -- si ca marche, la reponse
#      renvoyee est EXACTEMENT celle du Serveur : rien ne change par rapport
#      au fonctionnement actuel, l'application reste "temps reel".
#   2) si le Serveur ne repond pas :
#        - une LECTURE (GET) est servie depuis la copie locale (derniere
#          version connue) ;
#        - une ECRITURE (POST/PUT/DELETE) n'est acceptee que sur les actions
#          "metier" du quotidien (produits, stock, clients, fournisseurs,
#          documents...) -- elle est alors appliquee sur la base locale et
#          mise en file d'attente (sync_outbox) pour etre rejouee des que le
#          Serveur redevient joignable. Les actions plus sensibles (comptes,
#          licence, parametres systeme...) restent refusees hors-ligne.
#   3) une fois le Serveur a nouveau joignable, la file d'attente est rejouee
#      dans l'ordre. Toute operation que le Serveur refuse (ex: le produit a
#      ete supprime entre-temps, ou modifie par un autre poste -- voir le
#      verrou "version" sur /api/produits) part dans sync_conflits au lieu
#      d'etre appliquee de force : un administrateur la valide ou l'ignore
#      depuis l'ecran "Synchronisation" (voir /api/horsligne/conflits).

# Prefixes d'ecriture consideres comme des operations "metier" normales,
# donc acceptables en secours local quand le Serveur est injoignable.
PREFIXES_ECRITURE_HORS_LIGNE = (
    "/api/produits",
    "/api/categories",
    "/api/fournisseurs",
    "/api/mouvements",
    "/api/clients",
    "/api/alertes/",
    "/api/documents/proforma",
    "/api/documents/bordereau",
    "/api/documents/facture-achat",
    "/api/documents/garantie",
)


# Connexion/deconnexion : autorisees en secours local (sinon un poste deja
# hors-ligne au demarrage ne pourrait jamais se connecter), mais JAMAIS mises
# en file d'attente (une session n'a rien a "rejouer" plus tard).
PREFIXES_AUTH_HORS_LIGNE = ("/api/auth/login", "/api/auth/logout", "/api/auth/me")


# Requetes GET dont la reponse (si elle vient reellement du Serveur) est
# recopiee dans la base locale, pour pouvoir continuer a CONSULTER ces
# donnees si la connexion tombe juste apres. ATTENTION : "/api/comptes" est
# VOLONTAIREMENT absent de cette liste -- cette route ne renvoie jamais le
# sel/empreinte des mots de passe (a juste titre, pour l'ecran de gestion des
# comptes) ; la copie locale des comptes utilisee pour la CONNEXION
# hors-ligne passe exclusivement par /api/horsligne/comptes-sync (voir
# _synchroniser_comptes_si_admin), pour ne jamais ecraser une empreinte deja
# en cache avec une version tronquee.
CHEMINS_MIROIR_LECTURE = {
    "/api/produits": "produits",
    "/api/categories": "categories",
    "/api/fournisseurs": "fournisseurs",
    "/api/clients": "clients",
    "/api/mouvements": "mouvements",
}


# A quelle "entite" appartient un chemin d'API -- sert a etiqueter les entrees
# de sync_outbox / sync_conflits, et a savoir lesquelles beneficient d'un
# vrai remappage d'id (voir _remapper_id_si_creation ci-dessous : produits,
# categories et fournisseurs ont un id stable ; "clients" n'en a PAS dans
# cette version de l'application -- voir la note dans _capturer_dans_outbox).
def _entite_pour_chemin(chemin: str) -> str:
    for prefixe in ("/api/produits", "/api/categories", "/api/fournisseurs",
                    "/api/mouvements", "/api/clients", "/api/alertes",
                    "/api/documents"):
        if chemin.startswith(prefixe):
            return prefixe.rsplit("/", 1)[-1]
    return "autre"


ENTITES_AVEC_ID_STABLE = {"produits", "categories", "fournisseurs"}


# Ecritures "metier" envoyees au Serveur avec une cle d'idempotence : une requete partie mais
# restee sans reponse (Wi-Fi coupe en route) peut etre renvoyee, ou rejouee plus tard depuis la
# file d'attente, sans jamais etre appliquee deux fois. Les documents (PDF) n'en ont pas besoin.
PREFIXES_IDEMPOTENCE_AUTO = tuple(p for p in PREFIXES_ECRITURE_HORS_LIGNE if not p.startswith("/api/documents"))


# Champs, dans le CORPS JSON d'une operation en file d'attente, susceptibles de
# referencer l'id (provisoire, donc a corriger) d'un enregistrement d'une
# autre entite -- ex: un mouvement de stock cree hors-ligne juste apres le
# produit qu'il concerne. Utilise par _remapper_id_si_creation.
CHAMPS_REFERENCE_ID = {
    "produits": ["produitId"],
    "fournisseurs": ["fournisseur_id"],
}


# Etat de connexion au Poste Serveur distant (pertinent seulement en mode
# client_local). Mis a jour a chaque tentative de proxy et par le thread de
# fond ci-dessous.
_SYNC_LOCK = threading.RLock()


ETAT_CONNEXION = {"enLigne": True, "derniereVerif": 0.0, "derniereSynchro": None}

# Lien avec le Poste Serveur. Sur un Wi-Fi faible (partage de connexion d'un telephone), des
# paquets se perdent et le reseau se fige parfois quelques secondes : ce n'est PAS une coupure.
# Ce poste ne passe donc "hors-ligne" que sur un echec confirme (requete deja retentee, ou deux
# sondes de suite) et redevient "en ligne" des le premier echange reussi.
DELAI_RESEAU = (4.0, 20.0)  # (connexion, reponse) : une connexion dont le 1er paquet est perdu aboutit en ~3 s
DELAI_RETOUR = (2.0, 20.0)  # ecriture tentee pendant une coupure confirmee : on n'attend pas plus pour basculer en local
DELAI_SONDE = (4.0, 6.0)
# Routes ou le Serveur attend lui-meme le serveur email (Internet) avant de repondre : code de
# verification, test de la connexion Internet, Parametres > Email. Sur un Internet lent, la
# reponse peut depasser DELAI_RESEAU : on l'attend plus longtemps, et une reponse tardive n'est
# pas une coupure du Poste Serveur (il a bien recu la requete) -> ce poste reste en ligne.
CHEMINS_ATTENTE_EMAIL = ("/api/auth/register/envoyer-code", "/api/auth/forgot-password/envoyer-code",
                         "/api/auth/connexion-internet", "/api/email/")
DELAI_REPONSE_EMAIL = 60.0
# Attente des changements des autres postes (/api/sync/attendre) : le Serveur garde la requete
# jusqu'a 15 s ; une attente plus longue n'est pas une coupure.
CHEMIN_ATTENTE_CHANGEMENT = "/api/sync/attendre"
DELAI_REPONSE_ATTENTE_CHANGEMENT = 30.0
BUDGET_TENTATIVES = 8.0  # s : une micro-coupure du Wi-Fi est absorbee au lieu de basculer en local
PAUSES_TENTATIVES = (0.5, 1.0, 1.5, 2.0, 2.0)
INTERVALLE_SONDE_EN_LIGNE = 10.0
INTERVALLE_SONDE_HORS_LIGNE = 3.0
SONDES_ECHOUEES_AVANT_HORS_LIGNE = 3
_LIEN = {"dernierSucces": float("-inf"), "sondesEchouees": 0, "derniereSonde": float("-inf")}
_REVEIL_SONDE = threading.Event()

# Fils dedies aux echanges avec le Serveur : une attente reseau ne bloque jamais le travail
# local de ce poste (base locale, ecran Synchronisation, pages de l'interface).
EXECUTEUR_RESEAU = ThreadPoolExecutor(max_workers=24, thread_name_prefix="vers-serveur")


def _options_keepalive():
    options = [(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)]
    essai = socket.socket()
    try:
        for nom, valeur in (("TCP_KEEPIDLE", 2), ("TCP_KEEPINTVL", 1), ("TCP_KEEPCNT", 3)):
            if hasattr(socket, nom):
                try:
                    essai.setsockopt(socket.IPPROTO_TCP, getattr(socket, nom), valeur)
                    options.append((socket.IPPROTO_TCP, getattr(socket, nom), valeur))
                except OSError:
                    pass
    finally:
        essai.close()
    return options


class _AdaptateurKeepAlive(HTTPAdapter):
    # Sondes TCP keepalive : une connexion morte en silence (coupure Wi-Fi) est ecartee en ~5 s au lieu d'attendre 15 s.
    def init_poolmanager(self, *args, **kwargs):
        kwargs["socket_options"] = HTTPConnection.default_socket_options + _options_keepalive()
        super().init_poolmanager(*args, **kwargs)


# Connexions reutilisees vers le Poste Serveur : avant, chaque requete d'un Poste Client rouvrait une connexion TCP.
# Aucune nouvelle tentative ici : elles sont decidees par envoyer_au_serveur(), qui sait si c'est sans risque.
SESSION_PROXY = requests.Session()
SESSION_PROXY.mount("http://", _AdaptateurKeepAlive(pool_connections=2, pool_maxsize=24, max_retries=0))


# Identifiants du dernier utilisateur connecte AVEC SUCCES sur ce poste,
# gardes UNIQUEMENT en memoire (jamais ecrits sur disque), pour pouvoir se
# reconnecter tout seul au Serveur distant quand la synchronisation reprend
# (le jeton de session obtenu hors-ligne, lui, n'est valable que localement).
_IDENTIFIANTS_MEMOIRE = {"username": None, "password": None}


# Cle kv_store (voir db.kv_get_text/kv_set_text) qui persiste sur disque,
# entre deux redemarrages de ce Poste Client, le fait qu'une demande de
# validation a deja ete Acceptee mais que son rejeu n'a pas encore ete
# confirme termine. Vaut "1" tant que c'est le cas, "0" ou absente sinon.
_CLE_KV_ACCEPTEE_A_REJOUER = "horsligne_demande_acceptee_a_rejouer"


def _identifiant_poste() -> str:
    """Nom lisible de CE Poste Client, utilise pour que l'administrateur du
    Poste Serveur sache immediatement quelle machine a fait les modifications
    a valider (voir _demander_validation_synchronisation)."""
    try:
        return platform.node() or "Poste inconnu"
    except Exception:
        return "Poste inconnu"


# Nom de ce poste annonce au Poste Serveur (liste "Postes connectes" de Gestion des comptes).
# Encode : un en-tete HTTP n'accepte pas tous les caracteres d'un nom de PC.
ENTETES_POSTE = {"X-Nyvora-Poste": quote(_identifiant_poste(), safe=""), "X-Nyvora-Type": "client"}
SESSION_PROXY.headers.update(ENTETES_POSTE)


def entetes_licence_poste() -> dict:
    """Cle de licence de CET ordinateur, presentee au Poste Serveur a chaque requete."""
    locale = licence.licence_locale()
    if not locale["cle"]:
        return {}
    return {"X-Nyvora-Licence": locale["cle"], "X-Nyvora-Empreinte": locale["empreinte"]}


def entetes_vers_serveur(supplementaires: Optional[dict] = None) -> dict:
    return {**ENTETES_POSTE, **entetes_licence_poste(), **(supplementaires or {})}


def enregistrer_licence_poste(cle: str) -> dict:
    """Fait accepter la cle de CET ordinateur par le registre du Poste Serveur
    (une cle = un ordinateur) : {"etat": ...} ou {"erreur": "..."}."""
    if not config.ADRESSE_SERVEUR_DISTANT:
        return {"erreur": "Aucune adresse de Poste Serveur n'est configurée sur cet ordinateur."}
    try:
        r = envoyer_au_serveur("POST", _url_distante("/api/licence/postes/activer"), True,
                               json={"cle": cle, "empreinte": licence.empreinte_machine()}, headers=ENTETES_POSTE)
    except requests.RequestException:
        return {"erreur": "Le Poste Serveur est injoignable : la licence de chaque ordinateur doit être enregistrée "
                          "auprès de lui. Vérifiez la connexion au réseau puis réessayez."}
    if r.status_code == 404:
        return {"erreur": "Le Poste Serveur doit être mis à jour pour gérer une licence par ordinateur."}
    try:
        donnees = r.json()
    except ValueError:
        donnees = {}
    if r.status_code != 200:
        return {"erreur": donnees.get("detail") or "Le Poste Serveur a refusé cette clé de licence."}
    return {"etat": donnees}


def _url_distante(chemin: str, query: str = "") -> str:
    base = config.ADRESSE_SERVEUR_DISTANT
    if not base.startswith("http"):
        base = f"http://{base}"
    return f"{base}{chemin}" + (f"?{query}" if query else "")


def _echec_avant_envoi(erreur: Exception) -> bool:
    """Vrai si la connexion n'a jamais ete etablie : le Serveur n'a rien recu."""
    if isinstance(erreur, requests.exceptions.ConnectTimeout):
        return True
    raison = getattr(erreur.args[0], "reason", None) if erreur.args else None
    return isinstance(raison, (NewConnectionError, ConnectTimeoutError))


def envoyer_au_serveur(methode: str, url: str, rejouable: bool, delai=DELAI_RESEAU, tentatives: Optional[int] = None,
                       **options) -> requests.Response:
    """Requete vers le Poste Serveur. Si elle n'aboutit pas, nouvelles tentatives (pauses
    croissantes, dans la limite de BUDGET_TENTATIVES ou de `tentatives` essais) : toujours quand
    la connexion n'a pas pu s'etablir (le Serveur n'a rien recu), et quand la connexion a ete
    coupee en route seulement si la rejouer est sans risque (`rejouable` : lecture, ou ecriture
    munie d'une cle d'idempotence). Jamais apres un delai de reponse depasse.
    Leve requests.RequestException si le Serveur reste injoignable."""
    debut = time.monotonic()
    pauses = PAUSES_TENTATIVES[:tentatives - 1] if tentatives else PAUSES_TENTATIVES
    for numero in range(len(pauses) + 1):
        try:
            return SESSION_PROXY.request(methode, url, timeout=delai, **options)
        except requests.RequestException as erreur:
            if (numero == len(pauses) or isinstance(erreur, requests.exceptions.ReadTimeout)
                    or not (rejouable or _echec_avant_envoi(erreur))
                    or time.monotonic() - debut + pauses[numero] > BUDGET_TENTATIVES):
                raise
            time.sleep(pauses[numero])


def _distant_joignable(timeout=None) -> bool:
    try:
        r = envoyer_au_serveur("GET", _url_distante("/api/health"), True, DELAI_SONDE, 2, headers=entetes_vers_serveur())
        return r.status_code == 200
    except requests.RequestException:
        return False


def noter_echange_reussi():
    _LIEN["dernierSucces"] = time.monotonic()
    _LIEN["sondesEchouees"] = 0
    _marquer_en_ligne()


def noter_echec_reseau():
    """Echec isole (sonde, tache de fond) : hors-ligne seulement s'il se repete."""
    _LIEN["sondesEchouees"] += 1
    if _LIEN["sondesEchouees"] >= SONDES_ECHOUEES_AVANT_HORS_LIGNE:
        _marquer_hors_ligne()
    else:
        _REVEIL_SONDE.set()  # confirmation rapide plutot qu'au prochain tour normal


def noter_serveur_injoignable():
    """Une requete vient d'echouer malgre sa seconde tentative : coupure confirmee."""
    _marquer_hors_ligne()


def lien_coupe() -> bool:
    return not ETAT_CONNEXION["enLigne"]


def reveiller_sonde():
    _REVEIL_SONDE.set()


def _sonder_serveur() -> bool:
    _LIEN["derniereSonde"] = time.monotonic()
    if _distant_joignable():
        noter_echange_reussi()
        return True
    noter_echec_reseau()
    return False


def _marquer_en_ligne():
    with _SYNC_LOCK:
        redevenu_en_ligne = not ETAT_CONNEXION["enLigne"]
        ETAT_CONNEXION["enLigne"] = True
        ETAT_CONNEXION["derniereVerif"] = time.time()
    if redevenu_en_ligne:
        # IMPORTANT : on ne rejoue plus la file d'attente automatiquement ici.
        # Depuis l'ajout de la VALIDATION DE RECONNEXION (voir plus bas), un
        # Poste Client qui revient en ligne avec des modifications faites
        # hors-ligne doit d'abord se faire valider par un administrateur du
        # Poste Serveur (notification + Accepter/Rejeter) -- _executer_synchronisation()
        # n'est plus declenchee qu'une fois cette validation obtenue (voir
        # _verifier_validation_en_cours). S'il n'y a rien en attente, cette
        # demande ne fait rien (voir la garde en tete de la fonction).
        # _synchroniser_ou_demander_validation() (definie plus bas) choisit
        # aussi correctement de retenter directement le rejeu, sans redeposer
        # de demande, si une acceptation precedente n'avait pas fini de se
        # rejouer (voir CORRECTIF DOUBLONS, section 9 de
        # SYNCHRONISATION_HORS_LIGNE.md).
        threading.Thread(target=_synchroniser_ou_demander_validation, daemon=True).start()


def _marquer_hors_ligne():
    with _SYNC_LOCK:
        deja_hors_ligne = not ETAT_CONNEXION["enLigne"]
        ETAT_CONNEXION["enLigne"] = False
        ETAT_CONNEXION["derniereVerif"] = time.time()
    if deja_hors_ligne:
        return
    logger.warning("Poste Serveur injoignable : ce poste travaille sur sa copie locale.")
    _EMPREINTES_MIROIR.clear()  # apres une coupure, la premiere lecture reecrit le miroir comme avant
    SESSION_PROXY.close()  # connexions persistantes probablement mortes : on repartira sur des neuves


def _relogin_distant() -> Optional[str]:
    """Tente de rouvrir une session sur le Serveur distant avec les derniers
    identifiants connus (voir _IDENTIFIANTS_MEMOIRE). Utilise pour traduire un
    jeton local (emis pendant que ce poste etait hors-ligne) en un vrai jeton
    reconnu par le Serveur, sans redemander le mot de passe a l'utilisateur."""
    if not _IDENTIFIANTS_MEMOIRE["username"]:
        return None
    try:
        r = envoyer_au_serveur(
            "POST", _url_distante("/api/auth/login"), True,
            json={"username": _IDENTIFIANTS_MEMOIRE["username"], "password": _IDENTIFIANTS_MEMOIRE["password"]},
            headers=entetes_vers_serveur(),
        )
        if r.status_code == 200:
            return r.json().get("token")
    except Exception:
        pass
    return None


def _capturer_identifiants_si_login(chemin: str, corps_brut: bytes):
    if chemin != "/api/auth/login" or not corps_brut:
        return
    try:
        donnees = json.loads(corps_brut)
        _IDENTIFIANTS_MEMOIRE["username"] = donnees.get("username")
        _IDENTIFIANTS_MEMOIRE["password"] = donnees.get("password")
    except Exception:
        pass


def _rafraichir_entite_depuis_serveur(entite: str):
    """Recharge une entite complete depuis le Serveur distant et ecrase le
    miroir local correspondant. Utilise apres qu'un conflit a ete ignore (la
    version locale rejetee ne doit pas continuer a s'afficher comme si elle
    avait ete acceptee), et peut aussi servir de filet de securite general.
    Ne fait rien si le Serveur reste injoignable -- le prochain rafraichissement
    normal (GET declenche par le frontend) fera le travail a la place."""
    chemin = {"produits": "/api/produits", "categories": "/api/categories",
              "fournisseurs": "/api/fournisseurs", "clients": "/api/clients"}.get(entite)
    if not chemin or not config.ADRESSE_SERVEUR_DISTANT:
        return
    try:
        jeton = _relogin_distant()
        entetes = {"Authorization": f"Bearer {jeton}"} if jeton else {}
        r = envoyer_au_serveur("GET", _url_distante(chemin), True, headers=entetes_vers_serveur(entetes))
        if r.status_code == 200:
            _mettre_a_jour_miroir(chemin, r.json())
    except Exception:
        pass


def _synchroniser_comptes_si_admin(token: Optional[str], role: Optional[str]):
    """Apres une connexion reussie (proxee vers le vrai Serveur) d'un compte
    Administrateur, rapatrie discretement la liste des comptes vers la base
    locale de ce Poste Client. C'est ce qui permet, plus tard, a N'IMPORTE
    QUEL utilisateur de se connecter localement si ce poste se retrouve
    hors-ligne des le demarrage (voir CHEMINS_MIROIR_LECTURE et
    PREFIXES_AUTH_HORS_LIGNE). Sans cette copie, un Poste Client jamais
    utilise par un administrateur pendant qu'il etait en ligne ne pourrait
    tout simplement pas verifier de mot de passe hors-ligne."""
    if role != "Administrateur" or not token:
        return
    try:
        r = envoyer_au_serveur(
            "GET", _url_distante("/api/horsligne/comptes-sync"), True,
            headers=entetes_vers_serveur({"Authorization": f"Bearer {token}"}),
        )
        if r.status_code == 200:
            db.sauvegarder_comptes(r.json())
    except Exception:
        pass


def _mettre_a_jour_miroir(chemin: str, donnees):
    """Ecrit en base locale la reponse d'une lecture qui a reellement ete
    servie par le Serveur distant, pour pouvoir continuer a consulter ces
    memes donnees si la connexion tombe juste apres. Best-effort : une
    erreur ici ne doit jamais faire echouer la requete en cours."""
    try:
        entite = CHEMINS_MIROIR_LECTURE.get(chemin)
        if entite == "produits" and isinstance(donnees, list):
            db.sauvegarder_produits(donnees)
        elif entite == "categories" and isinstance(donnees, list):
            db.sauvegarder_categories(donnees)
        elif entite == "fournisseurs" and isinstance(donnees, list):
            db.sauvegarder_fournisseurs(donnees)
        elif entite == "clients" and isinstance(donnees, list):
            db.sauvegarder_clients(donnees)
        elif entite == "comptes" and isinstance(donnees, list):
            db.sauvegarder_comptes(donnees)
        elif entite == "mouvements":
            # /api/mouvements est pagine depuis les correctifs de performance et
            # repond {"items": [...], "total": N} ; l'ancienne forme (liste nue)
            # reste acceptee au cas ou.
            lignes = donnees.get("items") if isinstance(donnees, dict) else donnees
            # Table strictement additive : on ne fait qu'INSERER ce qui manque
            # localement, jamais un remplacement complet (voir _remapper_id_si_creation).
            db.inserer_mouvements_miroir([
                m for m in (lignes if isinstance(lignes, list) else [])
                if isinstance(m, dict) and isinstance(m.get("id"), int) and m["id"] < ID_LOCAL_BASE
            ])
    except Exception:
        logger.exception("Echec de la mise a jour du miroir local pour %s", chemin)


# Le miroir etait reecrit AVANT de repondre, a chaque lecture, meme sans changement : ecriture differee, sur un seul fil, si les donnees ont change.
_ECRIVAIN_MIROIR = ThreadPoolExecutor(max_workers=1, thread_name_prefix="miroir-local")
_EMPREINTES_MIROIR: Dict[str, bytes] = {}


def planifier_mise_a_jour_miroir(chemin: str, query: str, contenu: bytes):
    cle = f"{chemin}?{query}"
    empreinte = hashlib.sha1(contenu).digest()
    if _EMPREINTES_MIROIR.get(cle) == empreinte:
        return

    def ecrire():
        try:
            _mettre_a_jour_miroir(chemin, json.loads(contenu))
            _EMPREINTES_MIROIR[cle] = empreinte
        except Exception:
            logger.exception("Echec de la mise a jour differee du miroir local pour %s", chemin)

    _ECRIVAIN_MIROIR.submit(ecrire)


def _capturer_dans_outbox(methode: str, chemin: str, corps_brut: bytes, reponse_locale_json,
                          cle_idempotence: Optional[str] = None):
    """Enregistre une ecriture qui vient d'etre appliquee EN LOCAL (parce que
    le Serveur etait injoignable) dans la file d'attente sync_outbox, pour
    qu'elle soit rejouee contre le Serveur des que possible. `cle_idempotence` :
    celle deja presentee au Serveur si la requete a pu lui parvenir avant la
    coupure -- le rejeu ne l'appliquera alors pas une deuxieme fois."""
    try:
        entite = _entite_pour_chemin(chemin)
        corps = json.loads(corps_brut) if corps_brut else {}
        id_local = None
        if isinstance(reponse_locale_json, dict):
            id_local = reponse_locale_json.get("id") or reponse_locale_json.get("pk")

        if entite == "clients":
            # Voir la note plus haut : "clients" n'a pas d'id stable dans cette
            # version de l'appli (l'id expose est juste "position dans la
            # liste"). Une modification/ajout portant sur un client qui
            # EXISTAIT DEJA avant cette periode hors-ligne ne peut pas etre
            # rejouee en confiance par position une fois reconnecte (la
            # position a pu changer si d'autres postes ont ajoute/supprime des
            # clients entre-temps) : elle part DIRECTEMENT en conflit, pour
            # qu'un administrateur verifie manuellement plutot que de risquer
            # de modifier le mauvais client. Seuls les clients CREES pendant
            # cette meme periode hors-ligne restent surs (la position reste
            # coherente tant que ce poste seul les manipule).
            if methode == "POST" and chemin == "/api/clients" and id_local is not None:
                _CLIENTS_CREES_HORS_LIGNE.add(id_local)
            else:
                cible = re.match(r"^/api/clients/(\d+)", chemin)
                id_client_cible = int(cible.group(1)) if cible else None
                if id_client_cible is not None and id_client_cible not in _CLIENTS_CREES_HORS_LIGNE:
                    db.conflits_ajouter(
                        methode, chemin, corps, entite, id_client_cible,
                        "Modification faite hors-ligne sur un client déjà existant : "
                        "l'ordre des clients a pu changer entre-temps, à vérifier manuellement "
                        "avant application.",
                    )
                    return

        db.outbox_ajouter(methode, chemin, corps, entite, id_local, cle_idempotence)
    except Exception:
        logger.exception("Echec de la capture dans la file d'attente hors-ligne pour %s %s", methode, chemin)


# Libelles humains (francais) utilises pour resumer, a l'intention de
# l'administrateur du Poste Serveur, ce qu'un Poste Client a fait pendant
# qu'il etait hors-ligne -- voir _resume_outbox ci-dessous.
_LIBELLES_ENTITE_HORSLIGNE = {
    "produits": "produit(s)", "categories": "catégorie(s)", "fournisseurs": "fournisseur(s)",
    "mouvements": "mouvement(s) de stock", "clients": "client(s)", "alertes": "alerte(s)",
    "documents": "document(s)", "autre": "action(s)",
}


_LIBELLES_METHODE_HORSLIGNE = {"POST": "ajouté(s)", "PUT": "modifié(s)", "DELETE": "supprimé(s)"}


# Meme chose, mais au singulier -- utilise par _decrire_operation_horsligne() pour DECRIRE
# UNE SEULE operation ("Produit « X » ajouté", pas "ajouté(s)" qui n'a de sens qu'agrege).
_LIBELLES_METHODE_HORSLIGNE_SINGULIER = {"POST": "ajouté", "PUT": "modifié", "DELETE": "supprimé"}


def _resume_outbox() -> str:
    """Resume, en une phrase lisible, le contenu ACTUEL de la file d'attente
    (sync_outbox) de ce Poste Client -- ex: '3 produit(s) ajouté(s), 1
    mouvement(s) de stock ajouté(s)'. Joint a la demande de validation envoyee
    au Poste Serveur (voir _demander_validation_synchronisation) pour que
    l'administrateur sache, sans avoir a deviner, ce qu'il s'apprete a
    accepter ou rejeter."""
    compteurs: Dict[tuple, int] = {}
    for operation in db.outbox_lister_en_attente():
        cle = (operation.get("entite") or "autre", operation.get("methode") or "")
        compteurs[cle] = compteurs.get(cle, 0) + 1
    if not compteurs:
        return "Aucune modification en attente."
    morceaux = []
    for (entite, methode) in sorted(compteurs.keys()):
        n = compteurs[(entite, methode)]
        libelle_entite = _LIBELLES_ENTITE_HORSLIGNE.get(entite, "action(s)")
        libelle_methode = _LIBELLES_METHODE_HORSLIGNE.get(methode, "")
        morceaux.append(f"{n} {libelle_entite} {libelle_methode}".strip())
    return ", ".join(morceaux)


# Libelle du document genere, a partir du dernier segment du chemin d'API
# (ex: POST /api/documents/facture-achat -> "facture-achat") -- utilise par
# _decrire_operation_horsligne() ci-dessous.
_LIBELLES_TYPE_DOCUMENT = {
    "proforma": "Facture proforma", "bordereau": "Bordereau de livraison",
    "facture-achat": "Facture d'achat", "garantie": "Certificat de garantie",
}


def _decrire_operation_horsligne(operation: dict) -> str:
    """Construit, pour UNE SEULE operation encore en file d'attente, une
    description lisible par un humain (ex: 'Produit « Chaise en bois »
    ajouté', 'Entrée de stock : 10 sur « Table basse »'...). Complement
    INDIVIDUEL a _resume_outbox() (qui ne donne qu'un total agrege) : c'est
    ce que voit desormais l'administrateur du Poste Serveur, en detail, pour
    chaque modification -- dans Gestion des comptes (voir _details_outbox()
    juste en dessous, et view_comptes() cote frontend.html). Reste au mieux
    lisible meme sur une operation ancienne/inattendue : ne leve jamais
    d'exception, retombe sur un libelle generique si un champ attendu
    manque."""
    entite = operation.get("entite") or "autre"
    methode = operation.get("methode") or ""
    chemin = operation.get("chemin") or ""
    try:
        corps = json.loads(operation["corps"]) if operation.get("corps") else {}
    except Exception:
        corps = {}
    id_local = operation.get("idLocal")
    libelle_methode = _LIBELLES_METHODE_HORSLIGNE_SINGULIER.get(methode, methode.lower() or "traité")

    try:
        if entite == "produits":
            return f"Produit « {corps.get('nom') or ('#'+str(id_local) if id_local else '?')} » {libelle_methode}"
        if entite == "categories":
            return f"Catégorie « {corps.get('nom') or ('#'+str(id_local) if id_local else '?')} » {libelle_methode}"
        if entite == "fournisseurs":
            if "/produits" in chemin:
                nom = corps.get("nom")
                return f"Article « {nom} » du catalogue fournisseur {libelle_methode}" if nom else f"Article du catalogue fournisseur {libelle_methode}"
            return f"Fournisseur « {corps.get('nom') or ('#'+str(id_local) if id_local else '?')} » {libelle_methode}"
        if entite == "mouvements":
            sens = {"ENTREE": "Entrée de stock", "SORTIE": "Sortie de stock"}.get(corps.get("type"), "Mouvement de stock")
            quantite = corps.get("quantite")
            produit_id = corps.get("produitId")
            nom_produit = None
            if produit_id is not None:
                try:
                    p = db.charger_produit(produit_id)
                    nom_produit = p.get("nom") if p else None
                except Exception:
                    nom_produit = None
            cible = f"« {nom_produit} »" if nom_produit else (f"produit #{produit_id}" if produit_id is not None else "produit inconnu")
            return f"{sens} : {quantite if quantite is not None else '?'} sur {cible}"
        if entite == "clients":
            if "/paiement" in chemin:
                montant = corps.get("montant")
                produit_nom = corps.get("produitNom")
                base = f"Paiement de {montant} enregistré" if montant is not None else "Paiement enregistré"
                return f"{base} sur « {produit_nom} »" if produit_nom else base
            if "/produits" in chemin:
                nom = corps.get("nom")
                quantite = corps.get("quantite")
                if nom:
                    return f"Achat « {nom} » (qté {quantite}) {libelle_methode}"
                return f"Achat client {libelle_methode}"
            return f"Client « {corps.get('nom') or ('#'+str(id_local) if id_local else '?')} » {libelle_methode}"
        if entite == "alertes":
            return f"Alerte de stock #{id_local} résolue" if id_local is not None else "Alerte de stock résolue"
        if entite == "documents":
            type_doc = chemin.rstrip("/").rsplit("/", 1)[-1] if chemin else ""
            libelle_doc = _LIBELLES_TYPE_DOCUMENT.get(type_doc, "Document")
            client_nom = corps.get("clientNom")
            return f"{libelle_doc} généré pour « {client_nom} »" if client_nom else f"{libelle_doc} généré"
    except Exception:
        logger.exception("Echec de la description detaillee d'une operation hors-ligne (entite=%s)", entite)
    libelle_entite = _LIBELLES_ENTITE_HORSLIGNE.get(entite, "action(s)").replace("(s)", "")
    return f"{libelle_entite.capitalize()} {libelle_methode}".strip()


def _details_outbox() -> List[dict]:
    """Liste detaillee -- UNE entree par operation encore en attente -- de ce
    que ce Poste Client a fait pendant qu'il etait hors-ligne. A la
    difference de _resume_outbox() (un seul total agrege, ex: '3 produit(s)
    ajouté(s)'), ceci donne a l'administrateur du Poste Serveur, dans
    Gestion des comptes, le detail exact de CHAQUE modification avant de
    decider d'Accepter ou de Rejeter (voir _demander_validation_synchronisation
    ci-dessous, qui joint cette liste a la demande de validation)."""
    resultat = []
    for operation in db.outbox_lister_en_attente():
        resultat.append({
            "dateHeure": operation.get("dateHeure"),
            "entite": operation.get("entite"),
            "methode": operation.get("methode"),
            "description": _decrire_operation_horsligne(operation),
        })
    return resultat


def _remapper_id_si_creation(entite: str, id_local: int, ligne_distante: dict):
    """Une fois qu'une creation faite hors-ligne (id provisoire >= ID_LOCAL_BASE)
    a ete acceptee par le Serveur (qui lui attribue son id DEFINITIF), on
    remplace l'id provisoire par le vrai id partout ou il apparait localement :
    l'enregistrement lui-meme, les tables qui le referencent (mouvements et
    alertes pour un produit, catalogue pour un fournisseur), et toute
    operation ENCORE en file d'attente qui le referencait (ex: un mouvement de
    stock cree juste apres, hors-ligne, sur ce meme produit)."""
    if entite not in ENTITES_AVEC_ID_STABLE:
        return
    id_distant = ligne_distante.get("id")
    if not id_distant or id_distant == id_local:
        return
    db.id_map_definir(entite, id_local, id_distant)
    conn = db.get_conn()
    with db.transaction():
        table = entite
        conn.execute(f"UPDATE {table} SET id=? WHERE id=?", (id_distant, id_local))
        if entite == "produits":
            conn.execute("UPDATE mouvements SET produitId=? WHERE produitId=?", (id_distant, id_local))
            conn.execute("UPDATE alertes SET produitId=? WHERE produitId=?", (id_distant, id_local))
        elif entite == "fournisseurs":
            conn.execute("UPDATE fournisseur_produits SET fournisseur_id=? WHERE fournisseur_id=?", (id_distant, id_local))
    # Reecrit les operations encore en attente qui ciblaient l'ancien id local
    # (ex: PUT /api/produits/900000001 -> PUT /api/produits/42), dans le
    # chemin ET dans le corps JSON le cas echeant (ex: un mouvement de stock
    # cree hors-ligne juste apres ce produit, qui le reference par
    # "produitId" dans son propre corps -- voir CHAMPS_REFERENCE_ID).
    champs_reference = CHAMPS_REFERENCE_ID.get(entite, [])
    for op in db.outbox_lister_en_attente():
        chemin_change = op["chemin"].replace(f"/{id_local}", f"/{id_distant}")
        try:
            corps = json.loads(op["corps"]) if op["corps"] else {}
        except Exception:
            corps = {}
        corps_modifie = False
        for champ in champs_reference:
            if corps.get(champ) == id_local:
                corps[champ] = id_distant
                corps_modifie = True
        if (op["entite"] == entite and op["idLocal"] == id_local) or chemin_change != op["chemin"] or corps_modifie:
            db.outbox_maj_corps(op["pk"], corps, chemin_change)


def _extraire_message_erreur(reponse: requests.Response) -> str:
    try:
        return str(reponse.json().get("detail", reponse.text))[:500]
    except Exception:
        return f"Erreur HTTP {reponse.status_code}"


def _executer_synchronisation():
    """Rejoue la file d'attente locale contre le Serveur distant, dans l'ordre.
    N'est plus appelee automatiquement des que la connexion revient : depuis
    l'ajout de la VALIDATION DE RECONNEXION, elle n'est declenchee qu'une fois
    qu'un administrateur du Poste Serveur a explicitement Accepte la demande
    de validation correspondante (voir _verifier_validation_en_cours) -- ou
    manuellement via POST /api/horsligne/forcer (qui redepose d'abord une
    demande de validation, voir plus bas)."""
    if config.MODE != "client_local" or not config.ADRESSE_SERVEUR_DISTANT:
        return
    with _SYNC_LOCK:
        for reference in db.outbox_lister_en_attente():
            # IMPORTANT : on relit l'operation A CET INSTANT (et non la copie
            # obtenue par le SELECT initial ci-dessus), car un remappage d'id
            # declenche par une operation PRECEDENTE dans cette meme boucle
            # (ex: creation d'un produit hors-ligne suivie d'un mouvement de
            # stock sur ce meme produit) a pu reecrire son corps/chemin entre
            # temps -- voir _remapper_id_si_creation. Utiliser la copie
            # perimee renverrait encore l'ancien id provisoire au Serveur.
            operation = db.outbox_obtenir(reference["pk"])
            if not operation:
                continue  # deja traitee/supprimee entre-temps
            try:
                corps = json.loads(operation["corps"]) if operation["corps"] else None
            except Exception:
                corps = None
            jeton = None
            if _IDENTIFIANTS_MEMOIRE["username"]:
                jeton = _relogin_distant()
            entetes = {"Authorization": f"Bearer {jeton}"} if jeton else {}
            # Protege contre une DOUBLE CREATION cote donnees si la reponse
            # d'une PRECEDENTE tentative de rejeu de cette meme operation
            # s'est perdue en route alors que le Serveur l'avait deja
            # executee avec succes (voir idempotence_rejeu_horsligne() plus
            # bas, et db.outbox_ajouter qui genere cette cle UNE SEULE FOIS
            # a la creation de l'operation).
            if operation.get("cleIdempotence"):
                entetes["Idempotency-Key"] = operation["cleIdempotence"]
            try:
                r = envoyer_au_serveur(
                    operation["methode"], _url_distante(operation["chemin"]), bool(operation.get("cleIdempotence")),
                    json=corps, headers=entetes_vers_serveur(entetes),
                )
            except requests.RequestException:
                noter_echec_reseau()
                return  # le Serveur est reparti hors-ligne en cours de route : on reessaiera plus tard
            if r.status_code < 300:
                if operation["methode"] == "POST" and operation["idLocal"] and operation["idLocal"] >= ID_LOCAL_BASE:
                    try:
                        _remapper_id_si_creation(operation["entite"], operation["idLocal"], r.json())
                    except Exception:
                        logger.exception("Echec du remappage d'id apres synchronisation pour %s", operation["entite"])
                db.outbox_supprimer(operation["pk"])
            elif r.status_code in (400, 404, 409, 422):
                db.conflits_ajouter(
                    operation["methode"], operation["chemin"], corps or {}, operation["entite"],
                    operation["idLocal"], _extraire_message_erreur(r),
                )
                db.outbox_marquer(operation["pk"], "conflit")
            else:
                logger.warning("Synchronisation : reponse inattendue %s pour %s %s",
                                r.status_code, operation["methode"], operation["chemin"])
                return  # erreur cote Serveur (5xx...) : on laisse en attente, on retentera plus tard
        with _SYNC_LOCK:
            ETAT_CONNEXION["derniereSynchro"] = datetime.now().isoformat()


# =================================================================
# VALIDATION DE RECONNEXION (Poste Client -> Poste Serveur)
# =================================================================
# Principe : un Poste Client qui retrouve la connexion et a des modifications
# en attente (sync_outbox non vide) ne les renvoie PLUS automatiquement.
# Il depose d'abord une "demande de validation" aupres du Poste Serveur, qui
# fait apparaitre une NOTIFICATION sur le Poste Serveur ("tel poste a des
# modifications a valider"), avec un choix explicite Accepter/Rejeter pour un
# administrateur. La file d'attente n'est rejouee (_executer_synchronisation)
# qu'apres acceptation ; en cas de rejet, elle part dans sync_conflits (voir
# _rejeter_localement_la_file_dattente) pour verification manuelle sur CE
# Poste Client, exactement comme un conflit ordinaire.
# Cote Serveur : voir la table db.sync_validations et les endpoints
# /api/horsligne/demandes-validation* plus bas (jamais transmis via le
# middleware de secours local -- ils s'executent toujours sur la machine qui
# les recoit, ce qui est justement le but : le Client les appelle
# explicitement contre l'ADRESSE distante, jamais en local).

def _demander_validation_synchronisation():
    """Remplace l'ancien appel direct a _executer_synchronisation() des que ce
    Poste Client redevient joignable (voir _marquer_en_ligne) : ne fait rien
    si la file d'attente est vide (rien de NOUVEAU a faire valider -- une
    simple reconnexion sans modification ne doit jamais notifier personne),
    sinon depose/renouvelle une demande de validation aupres du Poste
    Serveur.

    CORRECTIF DOUBLONS : ne fait rien non plus si la DERNIERE demande connue
    a deja ete Acceptee par un administrateur mais que son rejeu
    (_executer_synchronisation) n'est pas encore totalement termine (coupure
    reseau en cours de route, etc.) -- sinon ce sont les MEMES modifications,
    deja autorisees, qui repartaient a tort comme une demande toute neuve
    (nouvelle notification, doublon visible dans Gestion des comptes /
    Journal d'activites) des que la file d'attente n'etait pas totalement
    vide au tour suivant. C'est desormais _boucle_synchronisation_arriere_plan
    qui retente _executer_synchronisation() directement dans ce cas, jamais
    une nouvelle demande de validation."""
    if config.MODE != "client_local" or not config.ADRESSE_SERVEUR_DISTANT:
        return
    with _SYNC_LOCK:
        if _DEMANDE_VALIDATION_LOCALE.get("statut") == "acceptee":
            return
    n = db.outbox_compter_en_attente()
    if n == 0:
        with _SYNC_LOCK:
            _DEMANDE_VALIDATION_LOCALE["id"] = None
            _DEMANDE_VALIDATION_LOCALE["statut"] = None
        return
    jeton = _relogin_distant() if _IDENTIFIANTS_MEMOIRE["username"] else None
    entetes = {"Authorization": f"Bearer {jeton}"} if jeton else {}
    try:
        r = envoyer_au_serveur(
            "POST", _url_distante("/api/horsligne/demandes-validation"), True,
            json={
                "poste": _identifiant_poste(),
                "utilisateur": _IDENTIFIANTS_MEMOIRE["username"],
                "nbOperations": n,
                "resume": _resume_outbox(),
                "details": _details_outbox(),
            },
            headers=entetes_vers_serveur(entetes),
        )
    except requests.RequestException:
        noter_echec_reseau()
        return
    if r.status_code == 200:
        try:
            donnees = r.json()
        except Exception:
            donnees = {}
        with _SYNC_LOCK:
            _DEMANDE_VALIDATION_LOCALE["id"] = donnees.get("id")
            _DEMANDE_VALIDATION_LOCALE["statut"] = donnees.get("statut", "en_attente")


def _rejeter_localement_la_file_dattente():
    """Applique un REJET decide par un administrateur du Poste Serveur : bascule
    chaque operation encore en attente dans sync_conflits (avec un motif
    explicite) au lieu de la perdre silencieusement -- un administrateur de CE
    Poste Client peut ensuite la consulter depuis l'ecran Synchronisation
    habituel (bandeau -> Ignorer/Reessayer, exactement comme un conflit
    ordinaire, voir /api/horsligne/conflits)."""
    with _SYNC_LOCK:
        for operation in db.outbox_lister_en_attente():
            try:
                corps = json.loads(operation["corps"]) if operation["corps"] else {}
            except Exception:
                corps = {}
            db.conflits_ajouter(
                operation["methode"], operation["chemin"], corps, operation["entite"],
                operation["idLocal"],
                "Rejeté par un administrateur du Poste Serveur lors de la validation de reconnexion.",
            )
            db.outbox_marquer(operation["pk"], "conflit")
        ETAT_CONNEXION["derniereSynchro"] = datetime.now().isoformat()


def _rejouer_apres_acceptation():
    """Retente le rejeu (_executer_synchronisation) d'un lot de modifications
    DEJA Accepte par un administrateur du Poste Serveur, mais dont le rejeu
    n'avait pas ete confirme termine la derniere fois (coupure reseau en
    cours de route, redemarrage du Poste Client avant la fin...). Idempotente
    et sans effet si la file d'attente est deja vide. Utilisee a la fois par
    _verifier_validation_en_cours() (juste apres avoir reçu "acceptee") et
    par _synchroniser_ou_demander_validation() (tour suivant, et apres un
    redemarrage -- voir la restauration en tete de
    _boucle_synchronisation_arriere_plan). Ne redepose JAMAIS de nouvelle
    demande de validation pour ces memes modifications (voir CORRECTIF
    DOUBLONS, section 9 de SYNCHRONISATION_HORS_LIGNE.md)."""
    _executer_synchronisation()
    if db.outbox_compter_en_attente() == 0:
        with _SYNC_LOCK:
            _DEMANDE_VALIDATION_LOCALE["statut"] = None
        try:
            db.kv_set_text(_CLE_KV_ACCEPTEE_A_REJOUER, "0")
        except Exception:
            logger.exception("Echec de l'effacement du marqueur 'demande acceptee a rejouer'")


def _synchroniser_ou_demander_validation():
    """Point d'entree UNIQUE pour decider quoi faire de la file d'attente
    locale des que ce Poste Client est joignable (reconnexion automatique
    dans _marquer_en_ligne, tour de la boucle de fond, bouton "Forcer la
    synchronisation" via /api/horsligne/forcer) :
      1. une demande precedente a deja ete Acceptee mais son rejeu n'est pas
         confirme termine -> on retente DIRECTEMENT le rejeu, jamais une
         nouvelle demande de validation pour les memes modifications ;
      2. une demande est deja en_attente d'une decision -> on se contente
         d'interroger son statut ;
      3. la file d'attente contient quelque chose de nouveau -> on
         depose/renouvelle une demande de validation.
    Centraliser ce choix ici (plutot que de le dupliquer a chaque appelant)
    evite qu'un appelant oublie le cas 1 et redeclenche le meme doublon que
    celui corrige a la section 9 de SYNCHRONISATION_HORS_LIGNE.md -- c'est
    exactement ce qui se serait reproduit si /api/horsligne/forcer avait
    continue d'appeler _demander_validation_synchronisation() directement
    apres l'ajout de son garde-fou anti-doublon (qui la fait alors ne rien
    faire du tout, silencieusement, tant que le rejeu n'est pas termine)."""
    if _DEMANDE_VALIDATION_LOCALE.get("statut") == "acceptee":
        _rejouer_apres_acceptation()
    elif _DEMANDE_VALIDATION_LOCALE.get("id"):
        _verifier_validation_en_cours()
    elif db.outbox_compter_en_attente() > 0:
        _demander_validation_synchronisation()


def _verifier_validation_en_cours():
    """Interroge le Poste Serveur sur le sort de la demande de validation
    actuellement en attente pour ce Poste Client (voir
    _demander_validation_synchronisation) ; appelee a chaque tour du thread de
    fond tant qu'une demande est en cours. Rejoue la file d'attente
    (_executer_synchronisation) si elle vient d'etre Acceptee, la bascule en
    conflits si elle vient d'etre Rejetee, ne fait rien tant qu'elle reste
    'en_attente'."""
    demande_id = _DEMANDE_VALIDATION_LOCALE.get("id")
    if not demande_id or config.MODE != "client_local" or not config.ADRESSE_SERVEUR_DISTANT:
        return
    jeton = _relogin_distant() if _IDENTIFIANTS_MEMOIRE["username"] else None
    entetes = {"Authorization": f"Bearer {jeton}"} if jeton else {}
    try:
        r = envoyer_au_serveur(
            "GET", _url_distante(f"/api/horsligne/demandes-validation/{demande_id}"), True,
            headers=entetes_vers_serveur(entetes),
        )
    except requests.RequestException:
        noter_echec_reseau()
        return
    if r.status_code == 404:
        # La demande a disparu cote Serveur (ex: base recreee) : on en
        # redeposera une nouvelle au prochain tour si necessaire.
        with _SYNC_LOCK:
            _DEMANDE_VALIDATION_LOCALE["id"] = None
            _DEMANDE_VALIDATION_LOCALE["statut"] = None
        return
    if r.status_code != 200:
        return
    try:
        statut = r.json().get("statut")
    except Exception:
        return
    with _SYNC_LOCK:
        _DEMANDE_VALIDATION_LOCALE["statut"] = statut
    if statut == "acceptee":
        # CORRECTIF DOUBLONS : on efface bien l'id (plus besoin d'interroger
        # le Serveur sur le sort de CETTE demande, la decision est connue),
        # mais on GARDE la trace "acceptee" tant que la file d'attente n'est
        # pas confirmee vide -- sinon _demander_validation_synchronisation
        # pourrait redeposer une toute nouvelle demande pour les memes
        # modifications si _executer_synchronisation ci-dessous est
        # interrompue en cours de route (voir boucle de fond). Persiste aussi
        # sur disque (kv_store) : sans ca, un redemarrage du Poste Client
        # AVANT la fin du rejeu perdrait ce souvenir et reproduirait le meme
        # doublon (voir _rejouer_apres_acceptation et la restauration en tete
        # de _boucle_synchronisation_arriere_plan).
        with _SYNC_LOCK:
            _DEMANDE_VALIDATION_LOCALE["id"] = None
            _DEMANDE_VALIDATION_LOCALE["statut"] = "acceptee"
        try:
            db.kv_set_text(_CLE_KV_ACCEPTEE_A_REJOUER, "1")
        except Exception:
            logger.exception("Echec de l'ecriture du marqueur 'demande acceptee a rejouer'")
        _rejouer_apres_acceptation()
    elif statut == "rejetee":
        _rejeter_localement_la_file_dattente()
        with _SYNC_LOCK:
            _DEMANDE_VALIDATION_LOCALE["id"] = None
            _DEMANDE_VALIDATION_LOCALE["statut"] = None


def _boucle_synchronisation_arriere_plan():
    # Restauration apres un redemarrage de ce Poste Client (coupure de
    # courant, redemarrage Windows...) survenu APRES qu'une demande de
    # validation ait ete Acceptee par un administrateur mais AVANT que son
    # rejeu ait ete confirme termine : _DEMANDE_VALIDATION_LOCALE (en RAM)
    # est alors reinitialisee a {"id": None, "statut": None} comme a tout
    # demarrage, ce qui ferait perdre le souvenir "deja acceptee" et
    # reproduirait le meme doublon que celui corrige a la section 9 de
    # SYNCHRONISATION_HORS_LIGNE.md (une demande toute neuve serait
    # redeposee pour des modifications deja autorisees). On la restaure donc
    # ici depuis kv_store (voir db.kv_set_text ci-dessus dans
    # _verifier_validation_en_cours), qui lui a bien survecu au redemarrage.
    try:
        if db.kv_get_text(_CLE_KV_ACCEPTEE_A_REJOUER) == "1" and db.outbox_compter_en_attente() > 0:
            with _SYNC_LOCK:
                _DEMANDE_VALIDATION_LOCALE["statut"] = "acceptee"
    except Exception:
        logger.exception("Echec de la restauration du marqueur 'demande acceptee a rejouer' au demarrage")
    premier_tour = True
    time.sleep(2)  # etat reel du lien des le demarrage, une fois l'application lancee
    while True:
        if not premier_tour:
            en_ligne_stable = ETAT_CONNEXION["enLigne"] and not _LIEN["sondesEchouees"]
            _REVEIL_SONDE.wait(INTERVALLE_SONDE_EN_LIGNE if en_ligne_stable else INTERVALLE_SONDE_HORS_LIGNE)
            _REVEIL_SONDE.clear()
            if time.monotonic() - _LIEN["derniereSonde"] < 1.0:
                continue  # reveils en rafale (une requete par clic hors-ligne) : une sonde par seconde suffit
        premier_tour = False
        try:
            # Des echanges reussis a l'instant prouvent deja que le lien fonctionne : pas de sonde en plus.
            trafic_recent = time.monotonic() - _LIEN["dernierSucces"] < INTERVALLE_SONDE_EN_LIGNE
            if (ETAT_CONNEXION["enLigne"] and trafic_recent) or _sonder_serveur():
                # Toute la decision "que faire de la file d'attente locale ?"
                # (retenter un rejeu deja Accepte / verifier une demande en
                # cours / en deposer une nouvelle) est centralisee dans
                # _synchroniser_ou_demander_validation(), reutilisee aussi par
                # /api/horsligne/forcer et par _marquer_en_ligne() -- voir son
                # docstring pour le detail des 3 cas.
                _synchroniser_ou_demander_validation()
        except Exception:
            logger.exception("Erreur dans la boucle de synchronisation hors-ligne")


# Licence : chaque ordinateur a la sienne, geree localement (voir licence.licence_locale).
CHEMINS_EXCLUS_DU_PROXY = {"/api/health", "/api/licence/etat", "/api/licence/empreinte",
                           "/api/licence/activer", "/api/licence/historique"}


# Seule la restauration de sauvegarde a besoin de l'exclusivite totale sur la
# base (voir db.exclusivite_totale()) : elle gere ca elle-meme et doit donc
# etre exemptee de garde_lecteurs_ecrivain ci-dessous, sous peine d'attendre
# indefiniment sa propre place (elle detiendrait une "place de lecteur" tout
# en attendant que tous les lecteurs, y compris elle-meme, terminent).
RW_EXEMPTES = {"/api/system/restore"}


if config.MODE == "client_local":
    threading.Thread(target=_boucle_synchronisation_arriere_plan, daemon=True).start()
