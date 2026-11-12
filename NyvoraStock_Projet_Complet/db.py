"""
NyvoraStock — Couche de persistance SQLite
===========================================
Remplace l'ancien stockage en fichiers texte (data/*.txt) et JSON
(data/*.json) par une unique base de donnees SQLite : data/gestock.db.

Toutes les fonctions exposees ici portent EXACTEMENT le meme nom et
retournent EXACTEMENT la meme forme de donnees (listes de dict) que les
anciennes fonctions charger_xxx()/sauvegarder_xxx() de server.py, afin que
tout le reste de l'application (les ~180 endroits qui les appellent)
continue de fonctionner sans aucune modification.

Migration automatique : au tout premier lancement apres cette mise a jour,
si data/gestock.db n'existe pas encore mais que d'anciens fichiers
data/*.txt / data/*.json sont presents, leur contenu est importe une seule
fois dans la base. Les anciens fichiers ne sont plus lus ni ecrits ensuite
(ils sont renommes en .migre.bak pour rester consultables au besoin).
"""

import contextlib
import json
import os
import sys
import secrets
import sqlite3
import threading
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Optional


def _dossier_semble_temporaire(dossier: Path) -> bool:
    """Detecte si `dossier` se trouve a l'interieur d'un emplacement
    ephemere du systeme (dossier Temp de Windows/macOS/Linux).

    Cas reel le plus frequent : l'utilisateur double-clique sur le .exe
    directement DEPUIS le ZIP telecharge, sans l'avoir extrait avant.
    L'Explorateur Windows extrait alors le contenu dans un sous-dossier
    temporaire (ex. C:\\Users\\...\\AppData\\Local\\Temp\\Temp1_xxx\\) et
    relance l'exe depuis la. Ce dossier n'est ni stable ni garanti de
    survivre a la fermeture de l'application : tout ce qui y est ecrit
    (donc data/gestock.db, et donc les notifications, produits, etc.)
    peut disparaitre au prochain lancement. On detecte ce cas pour
    basculer automatiquement vers un emplacement stable (voir
    `_dossier_secours_stable`) plutot que de perdre les donnees.
    """
    chemin = str(dossier).lower()
    candidats = []
    for variable in ("TEMP", "TMP"):
        valeur = os.environ.get(variable)
        if valeur:
            candidats.append(valeur.lower())
    # Emplacements Temp habituels meme si les variables d'environnement
    # ci-dessus ne sont pas definies pour une raison ou une autre.
    candidats.append(str(Path.home() / "AppData" / "Local" / "Temp").lower())
    candidats.append("/tmp")
    candidats.append(str(Path.home() / "tmp").lower())
    return any(chemin.startswith(c) for c in candidats if c)


def _dossier_secours_stable() -> Path:
    """Emplacement stable et propre a l'utilisateur, independant de
    l'endroit d'ou le .exe a ete lance (AppData sous Windows, ~/Library
    sous macOS, ~/.local/share sous Linux). Sert de filet de securite
    quand on detecte qu'on tourne depuis un dossier temporaire (voir
    `_dossier_semble_temporaire`) : garantit que les donnees survivent
    meme si l'utilisateur relance l'app depuis le ZIP a chaque fois.
    """
    if sys.platform.startswith("win"):
        base = os.environ.get("APPDATA") or os.environ.get("LOCALAPPDATA")
        if base:
            return Path(base) / "NyvoraStock"
    elif sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "NyvoraStock"
    else:
        base = os.environ.get("XDG_DATA_HOME")
        if base:
            return Path(base) / "NyvoraStock"
        return Path.home() / ".local" / "share" / "NyvoraStock"
    return Path.home() / ".nyvorastock"


def _dossier_persistant() -> Path:
    """Dossier ou vivent les donnees ecrites par l'application (data/...).

    Doit rester STABLE d'un lancement a l'autre. En mode normal (python
    server.py / python launcher.py), c'est simplement le dossier du projet.

    Mais une fois empaquete avec PyInstaller en .exe (--onefile), __file__
    ne pointe plus vers le dossier ou se trouve le .exe : il pointe vers le
    dossier temporaire cree par PyInstaller a CHAQUE lancement (sys._MEIPASS,
    ex. C:\\Users\\...\\Temp\\_MEIxxxxxx), et ce dossier est supprime des la
    fermeture de l'application. Si on l'utilisait pour la base de donnees,
    chaque redemarrage de l'appli repartirait avec une base neuve et vide
    (comme si tous les produits/fournisseurs/clients avaient disparu), et
    les donnees de la session precedente seraient perdues a chaque fermeture.

    On utilise donc le dossier ou se trouve le vrai executable
    (sys.executable) quand l'appli est "frozen", pour que data/gestock.db
    reste toujours au meme endroit, a cote du .exe, d'un lancement a l'autre.

    Filet de securite supplementaire : si ce dossier "vrai executable"
    est lui-meme a l'interieur d'un emplacement temporaire (utilisateur
    qui ouvre le .exe directement depuis le ZIP sans l'extraire), on
    bascule automatiquement vers un dossier stable propre a l'utilisateur
    (AppData/Library/.local selon l'OS) afin que les donnees ne se
    perdent plus jamais d'un lancement a l'autre, quelle que soit la
    facon dont l'utilisateur ouvre l'application.
    """
    if getattr(sys, "frozen", False):
        dossier_exe = Path(sys.executable).resolve().parent
        if _dossier_semble_temporaire(dossier_exe):
            return _dossier_secours_stable()
        return dossier_exe
    return Path(__file__).resolve().parent


def _dossier_donnees() -> Path:
    """Dossier `data/` effectif.

    NYVORA_DATA_DIR permet de le deplacer explicitement. C'est ce qui rend
    l'application testable : la suite de tests pointe vers un dossier
    temporaire et ne touche jamais la base reelle du poste.
    """
    force = os.environ.get("NYVORA_DATA_DIR", "").strip()
    if force:
        return Path(force).expanduser().resolve()
    return _dossier_persistant() / "data"


BASE_DIR = _dossier_persistant()
DATA_DIR = _dossier_donnees()
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "gestock.db"
# Vrai si on a bascule vers le dossier de secours stable (voir
# _dossier_semble_temporaire / _dossier_secours_stable ci-dessus). Expose
# pour que server.py puisse en informer l'utilisateur dans l'interface.
STOCKAGE_DE_SECOURS_UTILISE = bool(
    getattr(sys, "frozen", False) and _dossier_semble_temporaire(Path(sys.executable).resolve().parent)
)

_LOCK = threading.RLock()

# ---------------------------------------------------------------
# BUG CORRIGE (ecran de licence qui s'affiche par erreur en pleine
# utilisation, ex. apres l'ajout d'un produit/categorie -- y compris en
# reseau/interconnexion) :
# -------------------------------------------------------------------
# Avant ce correctif, TOUTE requete (donc TOUS les threads : ceux du
# threadpool FastAPI qui executent les routes, ET la boucle asyncio qui
# execute `auth_middleware`/`licence.etat_licence()` a chaque appel)
# partageait UN SEUL objet sqlite3.Connection global (`_conn`), ouvert avec
# check_same_thread=False. Cette option desactive uniquement la verification
# de Python qui interdit d'utiliser une connexion depuis un autre thread --
# elle ne rend PAS pour autant l'usage *concurrent* (plusieurs threads qui
# lisent/ecrivent EN MEME TEMPS) de cette meme connexion sans serialisation
# applicative. `transaction()` ci-dessous protegeait bien les ECRITURES avec
# `_LOCK`, mais toutes les LECTURES directes (kv_get_text, charger_produits,
# charger_produit, etc. -- une quarantaine d'endroits dans ce fichier)
# appelaient `conn.execute(...)` SANS jamais prendre `_LOCK`, donc en vraie
# concurrence avec les ecritures d'un autre thread sur ce meme objet.
# Resultat reproduit et confirme avec repro_bug.py (des dizaines de requetes
# concurrentes ajout-produit/categorie + lecture) : curseurs qui se
# melangent, lignes corrompues ("Could not decode to UTF-8..."), et -- pour
# licence.etat_licence(), qui fait exactement ce genre de lecture directe a
# CHAQUE requete via kv_get_text() -- une lecture de `licence_etat`
# ponctuellement corrompue/vide, interpretee comme "aucune licence active"
# -> 402 -> l'ecran de licence se rouvre en plein milieu de l'utilisation,
# de facon intermittente et donc difficile a reproduire a la main.
#
# Correctif : UNE CONNEXION SQLITE PAR THREAD (stockee dans `_LOCAL`, avec
# un compteur de generation pour invalider proprement les anciennes
# connexions apres `close_conn()` -- voir plus bas) au lieu d'une connexion
# unique partagee. Chaque thread ne touche plus jamais l'objet Connection
# d'un autre thread : plus de lecture/ecriture concurrente sur le meme
# curseur. Le mode WAL (deja active ci-dessous) est justement concu pour ce
# schema "plusieurs connexions, un seul fichier" : une connexion qui lit
# n'attend jamais une autre connexion qui ecrit (et inversement), tout en
# restant totalement coherente (chaque lecture voit soit l'etat avant,
# soit apres une ecriture -- jamais un etat partiel). `_LOCK`/`_TX_DEPTH`
# continuent de garantir qu'une SEULE transaction d'ecriture est active a
# la fois dans ce processus (necessaire pour le cycle lire-modifier-ecrire
# atomique documente plus bas) : ca ne change pas, seule la lecture "hors
# transaction" devient enfin sans risque.
# ---------------------------------------------------------------
_LOCAL = threading.local()
_TOUTES_CONNEXIONS: list = []   # registre de toutes les connexions ouvertes (tous threads), pour close_conn()
_GENERATION = 0                 # incremente a chaque close_conn() : invalide les connexions mises en cache par thread


def _nouvelle_connexion() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    # PERFORMANCE : le mode WAL (Write-Ahead Logging) permet aux lectures de ne pas
    # attendre une ecriture en cours (et inversement), au lieu du mode par defaut qui
    # verrouille tout le fichier pendant une ecriture. Sur une appli avec plusieurs
    # utilisateurs qui consultent/modifient en meme temps, ca reduit nettement les
    # blocages et rend l'appli plus reactive. "synchronous=NORMAL" est le reglage
    # recommande par SQLite lui-meme en mode WAL : bon compromis vitesse/securite des
    # donnees (fiable face a un crash de l'appli, la seule perte possible serait en cas
    # de coupure de courant brutale au tout dernier instant, un risque deja tres faible).
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA synchronous = NORMAL")
    # Tris des exports/rapports d'une periode faits en memoire plutot que dans un fichier temporaire.
    conn.execute("PRAGMA temp_store = MEMORY")
    # Le timeout par defaut de sqlite3 (5s) est deja applique par la connexion,
    # mais on le rend explicite : c'est le temps qu'une connexion (donc un
    # PROCESSUS) attend qu'une transaction d'ecriture en cours dans un AUTRE
    # processus se termine avant d'abandonner avec "database is locked". Voir
    # `transaction()` ci-dessous : c'est ce mecanisme qui rend le cycle
    # lire-modifier-ecrire atomique meme entre plusieurs processus.
    conn.execute("PRAGMA busy_timeout = 10000")
    return conn


def get_conn() -> sqlite3.Connection:
    """Renvoie la connexion sqlite3 du thread APPELANT -- jamais celle d'un
    autre thread (voir l'explication ci-dessus). Une nouvelle connexion est
    creee au premier appel sur ce thread, et re-creee si `close_conn()` a
    ete appelee depuis (compteur `_GENERATION`)."""
    conn = getattr(_LOCAL, "conn", None)
    if conn is not None and getattr(_LOCAL, "generation", -1) == _GENERATION:
        return conn
    conn = _nouvelle_connexion()
    _LOCAL.conn = conn
    _LOCAL.generation = _GENERATION
    with _LOCK:
        _TOUTES_CONNEXIONS.append(conn)
    return conn


# ---------------------------------------------------------------
# TRANSACTIONS ATOMIQUES (protection MULTI-PROCESSUS, pas seulement multi-thread)
# ---------------------------------------------------------------
# Le LOCK Python (threading.RLock, ici et dans server.py) protege les threads
# d'UN SEUL processus les uns des autres. Il ne protege PAS deux processus
# distincts qui ouvriraient chacun leur propre connexion vers le meme fichier
# gestock.db (ex: deux `python server.py` lances separement, ou un futur
# deploiement avec plusieurs workers). Pour un cycle "charger un etat -> le
# modifier en Python -> le sauvegarder" (utilise partout dans server.py pour
# produits/categories/alertes/etc.), il faut qu'AUCUNE autre connexion ne
# puisse ecrire entre le chargement et la sauvegarde, sous peine de "lost
# update" (voir race_test_stress.py / multiproc_race_client.py : reproduit et
# confirme cette perte AVANT ce correctif, avec deux vrais processus partageant
# le meme fichier .db).
#
# `BEGIN IMMEDIATE` prend le verrou d'ecriture SQLite (RESERVED) des l'ouverture
# de la transaction, pas seulement au premier INSERT/UPDATE/DELETE comme le
# BEGIN DEFERRED implicite par defaut. Tant que cette transaction n'est pas
# validee (COMMIT) ou annulee (ROLLBACK), AUCUNE autre connexion -- meme dans un
# autre processus -- ne peut a son tour obtenir ce verrou : elle attend
# (jusqu'a PRAGMA busy_timeout ci-dessus) ou echoue avec "database is locked".
# C'est ce qui rend le cycle atomique au niveau du FICHIER, independamment du
# nombre de processus qui y accedent.
#
# `transaction()` est reentrant (compteur _TX_DEPTH) : un appel imbrique (ex.
# sauvegarder_produits() qui ouvre sa propre transaction alors que
# create_produit() dans server.py a deja ouvert la sienne autour de tout le
# cycle charger/valider/sauvegarder) rejoint simplement la transaction
# englobante au lieu d'en ouvrir une seconde -- seul l'appel le plus exterieur
# valide (commit) ou annule (rollback) reellement.
_TX_DEPTH = 0


@contextlib.contextmanager
def transaction():
    """A utiliser pour envelopper TOUT cycle lire-modifier-ecrire qui doit
    rester coherent meme si un autre processus ecrit au meme moment :

        with db.transaction():
            rows = db.charger_produits()
            ... validations / modifications Python ...
            db.sauvegarder_produits(rows)

    Sans ce wrapper explicite autour du cycle complet (pas seulement autour de
    la sauvegarde finale), le chargement initial resterait fait HORS
    transaction : un autre processus pourrait ecrire entre le chargement et la
    sauvegarde, et notre sauvegarde ecraserait silencieusement son ecriture
    (perte de mise a jour) meme si la sauvegarde elle-meme est atomique.
    """
    global _TX_DEPTH
    conn = get_conn()
    with _LOCK:  # protege aussi les threads de CE processus entre eux (RLock, imbrication OK)
        if _TX_DEPTH == 0:
            conn.execute("BEGIN IMMEDIATE")
        _TX_DEPTH += 1
        try:
            yield conn
        except BaseException:
            _TX_DEPTH -= 1
            if _TX_DEPTH == 0:
                conn.rollback()
            raise
        else:
            _TX_DEPTH -= 1
            if _TX_DEPTH == 0:
                conn.commit()


@contextlib.contextmanager
def verrou_ecriture():
    """A utiliser (a la place de `transaction()`) pour les operations qui ont
    besoin d'un acces exclusif a la base -- aucune autre ecriture en cours
    dans ce processus -- mais qui ne peuvent PAS passer par un cycle
    BEGIN/COMMIT normal, typiquement parce qu'elles remplacent le FICHIER
    gestock.db lui-meme en cours de route (restauration de sauvegarde :
    `db.close_conn()` puis extraction du .zip puis `db.get_conn()`).

    BUG CORRIGE : `restaurer_sauvegarde()` utilisait auparavant
    `with LOCK, db.transaction():` pour ca. `transaction()` capture la
    connexion (`conn = get_conn()`) UNE SEULE FOIS a l'entree et appelle
    `conn.commit()`/`conn.rollback()` dessus a la sortie -- or le code a
    l'interieur fermait cette meme connexion (`db.close_conn()`) puis en
    rouvrait une AUTRE (`db.get_conn()`) apres avoir remplace le fichier.
    A la sortie du `with`, `transaction()` essayait donc de faire
    `commit()` sur l'ANCIENNE connexion, deja fermee -> "Cannot operate
    on a closed database." (repoduit avec une lecture concurrente pendant
    la restauration). `verrou_ecriture()` ne fait que tenir `_LOCK` (donc
    bloque bien toute autre ecriture pendant la restauration, comme prevu)
    sans jamais toucher a une connexion ni faire de BEGIN/COMMIT -- le
    remplacement du fichier n'a de toute facon pas besoin d'une transaction
    SQLite puisqu'il remplace le fichier en entier.
    """
    with _LOCK:
        yield


# ---------------------------------------------------------------
# GARDE LECTEURS/ECRIVAIN -- protege les requetes concurrentes pendant une
# restauration de sauvegarde (qui remplace le FICHIER gestock.db en cours de
# route, pas seulement son contenu).
# -------------------------------------------------------------------
# `_LOCK`/`transaction()` empechent deux ECRITURES de se chevaucher, et le
# mode WAL fait qu'une lecture normale n'a jamais besoin d'attendre une
# ecriture normale (transaction() ne touche jamais au fichier lui-meme,
# juste a son contenu). Une restauration est differente : elle ferme la
# connexion, supprime les fichiers -wal/-shm, remplace gestock.db par celui
# du zip, puis rouvre une connexion. Si une AUTRE requete est en train de lire
# (donc pas protegee par `_LOCK`, volontairement, pour rester rapide) exactement
# pendant ce remplacement, sa connexion se retrouve sur un fichier a moitie
# remplace ou disparu -> erreurs sqlite ("disk I/O error", "unable to open
# database file", "database disk image is malformed"), reproduit avec
# repro_bug.py en simulant des lectures concurrentes pendant une restauration.
#
# Solution : un compteur de lecteurs actifs (`acces_partage()`, pris par
# CHAQUE requete HTTP normale -- voir le middleware correspondant dans
# server.py) et une demande d'exclusivite totale (`exclusivite_totale()`,
# utilisee uniquement par la restauration) qui (1) empeche toute NOUVELLE
# requete de demarrer et (2) attend que toutes celles deja en cours se
# terminent avant de toucher au fichier -- seulement alors le remplacement
# est fait, en etant certain qu'aucune autre requete ne touche la base au
# meme moment.
# ---------------------------------------------------------------
_RW_COND = threading.Condition()
_LECTEURS_ACTIFS = 0
_EXCLUSIVITE_DEMANDEE = False


def entrer_lecture():
    """Attend (bloquant) qu'aucune restauration ne soit en attente/en cours,
    puis prend une "place de lecteur". A utiliser depuis un thread dédié
    (ex. via `await asyncio.to_thread(...)` depuis une middleware async) et
    JAMAIS directement depuis la boucle asyncio elle-meme -- une attente ici
    peut durer le temps complet d'une restauration, ce qui bloquerait alors
    TOUTES les requetes du processus, pas seulement celle-ci."""
    global _LECTEURS_ACTIFS
    with _RW_COND:
        while _EXCLUSIVITE_DEMANDEE:
            _RW_COND.wait()
        _LECTEURS_ACTIFS += 1


def sortir_lecture():
    global _LECTEURS_ACTIFS
    with _RW_COND:
        _LECTEURS_ACTIFS -= 1
        if _LECTEURS_ACTIFS == 0:
            _RW_COND.notify_all()


def restauration_en_attente() -> bool:
    """Vrai pendant qu'une restauration attend que les requetes en cours se terminent."""
    return _EXCLUSIVITE_DEMANDEE


@contextlib.contextmanager
def acces_partage():
    """Variante synchrone de entrer_lecture()/sortir_lecture(), pour un appel
    direct depuis du code deja hors de la boucle asyncio (ex. un thread de
    threadpool)."""
    entrer_lecture()
    try:
        yield
    finally:
        sortir_lecture()


@contextlib.contextmanager
def exclusivite_totale():
    """Reserve a la restauration de sauvegarde : bloque toute nouvelle requete
    (voir acces_partage()) et attend que celles deja en cours se terminent,
    avant de laisser remplacer le fichier gestock.db. La requete de
    restauration elle-meme doit etre exemptee de acces_partage() (voir
    RW_EXEMPTES dans server.py) sous peine d'attendre indefiniment sa propre
    place."""
    global _EXCLUSIVITE_DEMANDEE
    with _RW_COND:
        _EXCLUSIVITE_DEMANDEE = True
        while _LECTEURS_ACTIFS > 0:
            _RW_COND.wait()
    try:
        yield
    finally:
        with _RW_COND:
            _EXCLUSIVITE_DEMANDEE = False
            _RW_COND.notify_all()


# ---------------------------------------------------------------
# Schema
# ---------------------------------------------------------------
SCHEMA = """
CREATE TABLE IF NOT EXISTS produits (
    id INTEGER PRIMARY KEY, ordre INTEGER,
    nom TEXT, categorie TEXT, quantite INTEGER,
    prixAchat REAL, prixVente REAL, quantiteMin INTEGER, quantiteMax INTEGER,
    fournisseur TEXT, dateAjout TEXT, dateMaj TEXT,
    version INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS sync_outbox (
    pk INTEGER PRIMARY KEY AUTOINCREMENT,
    dateHeure TEXT, methode TEXT, chemin TEXT, corps TEXT,
    entite TEXT, idLocal INTEGER, statut TEXT DEFAULT 'en_attente',
    cleIdempotence TEXT
);
CREATE TABLE IF NOT EXISTS sync_idempotence (
    cle TEXT PRIMARY KEY,
    methode TEXT, chemin TEXT, statutCode INTEGER,
    corps BLOB, contentType TEXT, contentDisposition TEXT,
    dateHeure TEXT
);
CREATE TABLE IF NOT EXISTS sync_conflits (
    pk INTEGER PRIMARY KEY AUTOINCREMENT,
    dateHeure TEXT, methode TEXT, chemin TEXT, corps TEXT,
    entite TEXT, idLocal INTEGER, erreur TEXT,
    statut TEXT DEFAULT 'en_attente', resoluPar TEXT, dateResolution TEXT
);
CREATE TABLE IF NOT EXISTS sync_id_map (
    entite TEXT, idLocal INTEGER, idDistant INTEGER,
    PRIMARY KEY (entite, idLocal)
);
CREATE TABLE IF NOT EXISTS sync_validations (
    pk INTEGER PRIMARY KEY AUTOINCREMENT,
    dateHeure TEXT, poste TEXT, utilisateur TEXT, nbOperations INTEGER, resume TEXT,
    details TEXT,
    statut TEXT DEFAULT 'en_attente', traitePar TEXT, dateTraitement TEXT
);
CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY, ordre INTEGER,
    nom TEXT, description TEXT
);
CREATE TABLE IF NOT EXISTS fournisseurs (
    id INTEGER PRIMARY KEY, ordre INTEGER,
    nom TEXT, telephone TEXT, email TEXT, adresse TEXT, ville TEXT
);
CREATE TABLE IF NOT EXISTS fournisseur_produits (
    pk INTEGER PRIMARY KEY AUTOINCREMENT, fournisseur_id INTEGER, ordre INTEGER,
    nom TEXT, quantite INTEGER, prixUnitaire REAL
);
CREATE TABLE IF NOT EXISTS mouvements (
    id INTEGER PRIMARY KEY, ordre INTEGER,
    dateHeure TEXT, type TEXT, produitId INTEGER, produitNom TEXT,
    quantite INTEGER, fournisseur TEXT, coutTotal REAL, motif TEXT, utilisateur TEXT,
    prixAchatUnitaire REAL, prixVenteUnitaire REAL
);
-- Cumuls par produit et par type, tenus a jour par les declencheurs trg_cumuls_* :
-- le tableau de bord ne relit jamais l'historique complet (illimite).
CREATE TABLE IF NOT EXISTS mouvements_cumuls (
    produitId INTEGER NOT NULL, type TEXT NOT NULL,
    nb INTEGER NOT NULL DEFAULT 0, quantite INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (produitId, type)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS alertes (
    id INTEGER PRIMARY KEY, ordre INTEGER,
    dateHeure TEXT, niveau TEXT, produitId INTEGER, produitNom TEXT,
    message TEXT, statut TEXT, messageEn TEXT
);
CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY, ordre INTEGER,
    dateHeure TEXT, categorie TEXT, type TEXT, titre TEXT, message TEXT,
    lu INTEGER, lien TEXT, titreEn TEXT, messageEn TEXT
);
CREATE TABLE IF NOT EXISTS clients (
    pk INTEGER PRIMARY KEY AUTOINCREMENT, ordre INTEGER,
    nom TEXT, type TEXT, siege TEXT, boitePostale TEXT, rccm TEXT, niu TEXT,
    contribuable TEXT, telephone TEXT, email TEXT, web TEXT
);
CREATE TABLE IF NOT EXISTS client_produits (
    pk INTEGER PRIMARY KEY AUTOINCREMENT, client_pk INTEGER, ordre INTEGER,
    nom TEXT, quantite INTEGER, montant REAL, montantPaye REAL, dateHeure TEXT
);
CREATE TABLE IF NOT EXISTS journal (
    pk INTEGER PRIMARY KEY AUTOINCREMENT,
    dateHeure TEXT, utilisateur TEXT, action TEXT, details TEXT
);
CREATE TABLE IF NOT EXISTS comptes (
    id INTEGER PRIMARY KEY, ordre INTEGER,
    username TEXT, salt TEXT, hash TEXT, role TEXT, email TEXT, dateCreation TEXT
);
CREATE TABLE IF NOT EXISTS demandes (
    id INTEGER PRIMARY KEY, ordre INTEGER,
    type TEXT, username TEXT, salt TEXT, hash TEXT, role TEXT, email TEXT, statut TEXT,
    dateCreation TEXT, dateTraitement TEXT, traitePar TEXT
);
CREATE TABLE IF NOT EXISTS kv_store (
    key TEXT PRIMARY KEY, value TEXT
);
CREATE TABLE IF NOT EXISTS ia_conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT, titre TEXT,
    dateCreation TEXT, dateMaj TEXT,
    messages TEXT
);
CREATE TABLE IF NOT EXISTS sync_meta (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    version INTEGER NOT NULL DEFAULT 0,
    derniereMaj TEXT
);

-- PERFORMANCE : index sur les colonnes utilisees pour filtrer, joindre ou trier.
-- Sans eux, SQLite doit relire la table entiere (scan complet) a chaque requete de
-- ce type ; l'effet n'est pas visible avec peu de lignes mais devient net des que
-- les mouvements/produits/clients s'accumulent (des quelques milliers de lignes).
CREATE INDEX IF NOT EXISTS idx_mouvements_ordre ON mouvements(ordre);
CREATE INDEX IF NOT EXISTS idx_mouvements_type_ordre ON mouvements(type, ordre);
CREATE INDEX IF NOT EXISTS idx_mouvements_produit_type_ordre ON mouvements(produitId, type, ordre);
-- Jour AAAAMMJJ : l'expression doit rester identique a _JOUR_MVT / _DATE_EXPR_M (sinon l'index est ignore).
CREATE INDEX IF NOT EXISTS idx_mouvements_jour_type_ordre
    ON mouvements((substr(dateHeure,7,4) || substr(dateHeure,4,2) || substr(dateHeure,1,2)), type, ordre);
CREATE INDEX IF NOT EXISTS idx_produits_ordre ON produits(ordre);
CREATE INDEX IF NOT EXISTS idx_categories_ordre ON categories(ordre);
CREATE INDEX IF NOT EXISTS idx_fournisseurs_ordre ON fournisseurs(ordre);
CREATE INDEX IF NOT EXISTS idx_alertes_ordre ON alertes(ordre);
CREATE INDEX IF NOT EXISTS idx_notifications_ordre ON notifications(ordre);
CREATE INDEX IF NOT EXISTS idx_clients_ordre ON clients(ordre);
CREATE INDEX IF NOT EXISTS idx_comptes_ordre ON comptes(ordre);
CREATE INDEX IF NOT EXISTS idx_demandes_ordre ON demandes(ordre);
CREATE INDEX IF NOT EXISTS idx_alertes_produitId ON alertes(produitId);
CREATE INDEX IF NOT EXISTS idx_alertes_statut ON alertes(statut);
CREATE INDEX IF NOT EXISTS idx_fournisseur_produits_fournisseur_id ON fournisseur_produits(fournisseur_id);
CREATE INDEX IF NOT EXISTS idx_client_produits_client_pk ON client_produits(client_pk);
CREATE INDEX IF NOT EXISTS idx_produits_categorie ON produits(categorie);
CREATE INDEX IF NOT EXISTS idx_produits_fournisseur ON produits(fournisseur);
CREATE INDEX IF NOT EXISTS idx_journal_dateHeure ON journal(dateHeure);
CREATE INDEX IF NOT EXISTS idx_comptes_username ON comptes(username);
CREATE INDEX IF NOT EXISTS idx_demandes_username ON demandes(username);
CREATE INDEX IF NOT EXISTS idx_ia_conversations_username ON ia_conversations(username);
CREATE INDEX IF NOT EXISTS idx_notifications_lu ON notifications(lu);

-- INSERT garde par NOT EXISTS (et non OR IGNORE) : la politique de conflit d'une requete
-- englobante (ex. INSERT OR REPLACE) s'appliquerait sinon aussi aux cumuls.
CREATE TRIGGER IF NOT EXISTS trg_cumuls_mouvements_insert AFTER INSERT ON mouvements BEGIN
    INSERT INTO mouvements_cumuls (produitId, type)
        SELECT COALESCE(NEW.produitId, 0), COALESCE(NEW.type, '')
        WHERE NOT EXISTS (SELECT 1 FROM mouvements_cumuls
                          WHERE produitId = COALESCE(NEW.produitId, 0) AND type = COALESCE(NEW.type, ''));
    UPDATE mouvements_cumuls SET nb = nb + 1, quantite = quantite + COALESCE(NEW.quantite, 0)
        WHERE produitId = COALESCE(NEW.produitId, 0) AND type = COALESCE(NEW.type, '');
END;
CREATE TRIGGER IF NOT EXISTS trg_cumuls_mouvements_delete AFTER DELETE ON mouvements BEGIN
    UPDATE mouvements_cumuls SET nb = nb - 1, quantite = quantite - COALESCE(OLD.quantite, 0)
        WHERE produitId = COALESCE(OLD.produitId, 0) AND type = COALESCE(OLD.type, '');
END;
CREATE TRIGGER IF NOT EXISTS trg_cumuls_mouvements_update AFTER UPDATE OF produitId, type, quantite ON mouvements BEGIN
    UPDATE mouvements_cumuls SET nb = nb - 1, quantite = quantite - COALESCE(OLD.quantite, 0)
        WHERE produitId = COALESCE(OLD.produitId, 0) AND type = COALESCE(OLD.type, '');
    INSERT INTO mouvements_cumuls (produitId, type)
        SELECT COALESCE(NEW.produitId, 0), COALESCE(NEW.type, '')
        WHERE NOT EXISTS (SELECT 1 FROM mouvements_cumuls
                          WHERE produitId = COALESCE(NEW.produitId, 0) AND type = COALESCE(NEW.type, ''));
    UPDATE mouvements_cumuls SET nb = nb + 1, quantite = quantite + COALESCE(NEW.quantite, 0)
        WHERE produitId = COALESCE(NEW.produitId, 0) AND type = COALESCE(NEW.type, '');
END;
"""

# ---------------------------------------------------------------
# SYNCHRONISATION TEMPS REEL
# ---------------------------------------------------------------
# Principe : la base SQLite est la seule source de verite. Chaque table
# "metier" ci-dessous recoit 3 triggers (INSERT/UPDATE/DELETE) qui
# incrementent un compteur de version unique (table sync_meta), quelle que
# soit la fonction Python qui a ecrit la donnee (y compris les ecritures en
# "tout remplacer" de _replace_all()). Le frontend interroge regulierement
# GET /api/sync/etat (voir server.py) et ne recharge ses donnees que si le
# numero de version a change depuis sa derniere verification : plusieurs
# postes/utilisateurs ouverts en meme temps restent ainsi synchronises avec
# la base, sans qu'aucune ecriture existante n'ait besoin d'etre modifiee.
TABLES_SYNCHRONISEES = [
    "produits", "categories", "fournisseurs", "fournisseur_produits",
    "mouvements", "alertes", "notifications", "clients", "client_produits",
    "journal", "comptes", "demandes",
]


def _sql_triggers_sync() -> str:
    blocs = []
    for table in TABLES_SYNCHRONISEES:
        for evenement in ("INSERT", "UPDATE", "DELETE"):
            nom = f"trg_sync_{table}_{evenement.lower()}"
            blocs.append(
                f"CREATE TRIGGER IF NOT EXISTS {nom} AFTER {evenement} ON {table} BEGIN "
                f"UPDATE sync_meta SET version = version + 1, "
                f"derniereMaj = strftime('%Y-%m-%dT%H:%M:%fZ', 'now') WHERE id = 1; "
                f"END;"
            )
    return "\n".join(blocs)


def _migrer_colonnes_email():
    """Ajoute la colonne 'email' a comptes/demandes si elle n'existe pas encore
    (bases creees avant l'ajout de la creation de compte / mot de passe oublie
    par email). Sans ca, une base existante garderait l'ancien schema et les
    requetes INSERT qui referencent 'email' echoueraient."""
    conn = get_conn()
    for table in ("comptes", "demandes"):
        colonnes = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
        if "email" not in colonnes:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN email TEXT DEFAULT ''")
    conn.commit()


def _migrer_colonne_version_produits():
    """Ajoute la colonne 'version' a produits si elle n'existe pas encore (bases
    creees avant la synchronisation hors-ligne). Sert de compteur optimiste :
    chaque modification l'incremente, ce qui permet de detecter qu'un produit a
    ete modifie ailleurs entre le moment ou un poste hors-ligne l'a lu et le
    moment ou il tente de renvoyer sa modification (voir server.py, /api/produits)."""
    conn = get_conn()
    colonnes = {row["name"] for row in conn.execute("PRAGMA table_info(produits)").fetchall()}
    if "version" not in colonnes:
        conn.execute("ALTER TABLE produits ADD COLUMN version INTEGER NOT NULL DEFAULT 1")
    conn.commit()


def _migrer_colonne_details_validations():
    """Ajoute la colonne 'details' a sync_validations si elle n'existe pas
    encore (bases creees avant le detail complet des modifications hors-ligne,
    voir _details_outbox() cote server.py). Stocke, en JSON, la liste des
    operations individuelles (une par modification) qui composaient la
    demande -- avant cette colonne, seul un resume agrege ('resume') etait
    conserve. Les demandes deja en base gardent 'details' a NULL : l'ecran
    Gestion des comptes retombe alors sur 'resume' pour elles (voir
    view_comptes() cote frontend.html)."""
    conn = get_conn()
    colonnes = {row["name"] for row in conn.execute("PRAGMA table_info(sync_validations)").fetchall()}
    if "details" not in colonnes:
        conn.execute("ALTER TABLE sync_validations ADD COLUMN details TEXT")
    conn.commit()


def _migrer_colonnes_notifications_en():
    """Ajoute les colonnes 'titreEn'/'messageEn' a notifications si elles
    n'existent pas encore (bases creees avant la traduction anglaise des
    notifications). Pour les notifications deja en base au moment de la
    migration, on recopie le texte francais existant par defaut : mieux vaut
    une ancienne notification encore en francais qu'une notification vide
    quand l'utilisateur bascule en anglais."""
    conn = get_conn()
    colonnes = {row["name"] for row in conn.execute("PRAGMA table_info(notifications)").fetchall()}
    if "titreEn" not in colonnes:
        conn.execute("ALTER TABLE notifications ADD COLUMN titreEn TEXT")
        conn.execute("UPDATE notifications SET titreEn = titre WHERE titreEn IS NULL")
    if "messageEn" not in colonnes:
        conn.execute("ALTER TABLE notifications ADD COLUMN messageEn TEXT")
        conn.execute("UPDATE notifications SET messageEn = message WHERE messageEn IS NULL")
    conn.commit()


def _migrer_colonne_alertes_en():
    """Meme principe que _migrer_colonnes_notifications_en() mais pour la
    table alertes (message d'alerte de stock : 'Stock critique : 5 unite(s)...')."""
    conn = get_conn()
    colonnes = {row["name"] for row in conn.execute("PRAGMA table_info(alertes)").fetchall()}
    if "messageEn" not in colonnes:
        conn.execute("ALTER TABLE alertes ADD COLUMN messageEn TEXT")
        conn.execute("UPDATE alertes SET messageEn = message WHERE messageEn IS NULL")
    conn.commit()


def _migrer_colonne_idempotence_outbox():
    """Ajoute sync_outbox.cleIdempotence sur une base deja deployee (la table
    SCHEMA ci-dessus ne cree la colonne que pour une INSTALLATION NEUVE).
    Cette cle protege contre une DOUBLE CREATION cote donnees -- pas
    seulement une demande de validation en double (voir CORRECTIF DOUBLONS,
    section 9 de SYNCHRONISATION_HORS_LIGNE.md) -- quand un Poste Client
    retente une ecriture de sa file d'attente hors-ligne apres un
    timeout/une coupure reseau alors que le Serveur avait en realite deja
    recu ET execute la premiere tentative avec succes (seule la REPONSE
    s'est perdue en route) : voir idempotence_rejeu_horsligne() cote
    server.py, qui memorise chaque reponse reussie sous cette cle pour
    pouvoir la renvoyer telle quelle a une tentative ulterieure, SANS
    jamais rejouer l'ecriture une deuxieme fois. Les operations DEJA en
    file d'attente au moment de cette mise a jour (rares : entre le
    redemarrage de ce Poste Client sur la nouvelle version et son prochain
    rejeu) recoivent chacune une cle fraiche, pour ne pas rester
    indefiniment sans cette protection."""
    conn = get_conn()
    colonnes = {row["name"] for row in conn.execute("PRAGMA table_info(sync_outbox)").fetchall()}
    if "cleIdempotence" not in colonnes:
        conn.execute("ALTER TABLE sync_outbox ADD COLUMN cleIdempotence TEXT")
        for ligne in conn.execute("SELECT pk FROM sync_outbox WHERE cleIdempotence IS NULL").fetchall():
            conn.execute(
                "UPDATE sync_outbox SET cleIdempotence=? WHERE pk=?",
                (secrets.token_hex(16), ligne["pk"]),
            )
    conn.commit()


def _migrer_colonnes_prix_mouvements():
    """Prix unitaires d'achat et de vente AU MOMENT du mouvement : sans eux, les rapports
    valorisaient les ventes passees au prix actuel. Les mouvements anciens restent a NULL."""
    conn = get_conn()
    colonnes = {row["name"] for row in conn.execute("PRAGMA table_info(mouvements)").fetchall()}
    for colonne in ("prixAchatUnitaire", "prixVenteUnitaire"):
        if colonne not in colonnes:
            conn.execute(f"ALTER TABLE mouvements ADD COLUMN {colonne} REAL")
    conn.commit()


def _migrer_index_mouvements():
    """Supprime les index remplaces : (produitId) est couvert par (produitId, type, ordre), et
    (dateHeure) au format JJ/MM/AAAA ne servait a aucun tri ni filtre -- voir idx_mouvements_jour_type_ordre."""
    conn = get_conn()
    conn.execute("DROP INDEX IF EXISTS idx_mouvements_produitId")
    conn.execute("DROP INDEX IF EXISTS idx_mouvements_dateHeure")
    conn.commit()


def _verifier_cumuls_mouvements():
    """Construit mouvements_cumuls au premier lancement (bases existantes) et le reconstruit s'il ne
    correspond plus au nombre reel de mouvements. NOT INDEXED : une lecture sequentielle de la table
    est bien plus rapide ici qu'un parcours par index suivi d'une lecture ligne a ligne."""
    conn = get_conn()
    nb_cumule = conn.execute("SELECT COALESCE(SUM(nb), 0) FROM mouvements_cumuls").fetchone()[0]
    nb_reel = conn.execute("SELECT COUNT(*) FROM mouvements").fetchone()[0]
    if nb_cumule != nb_reel:
        conn.execute("DELETE FROM mouvements_cumuls")
        conn.execute(
            "INSERT INTO mouvements_cumuls (produitId, type, nb, quantite) "
            "SELECT COALESCE(produitId, 0), COALESCE(type, ''), COUNT(*), COALESCE(SUM(quantite), 0) "
            "FROM mouvements NOT INDEXED GROUP BY 1, 2"
        )
    conn.commit()


def init_db():
    with _LOCK:
        conn = get_conn()
        conn.executescript(SCHEMA)
        _migrer_colonnes_email()
        _migrer_colonne_version_produits()
        _migrer_colonne_details_validations()
        _migrer_colonnes_notifications_en()
        _migrer_colonne_alertes_en()
        _migrer_colonne_idempotence_outbox()
        _migrer_colonnes_prix_mouvements()
        _migrer_index_mouvements()
        _verifier_cumuls_mouvements()
        conn.execute("INSERT OR IGNORE INTO sync_meta (id, version, derniereMaj) VALUES (1, 0, NULL)")
        conn.executescript(_sql_triggers_sync())
        conn.commit()
        # Purge best-effort des reponses memorisees pour l'idempotence des
        # rejeux hors-ligne (voir sync_idempotence / idempotence_enregistrer)
        # : au-dela de 30 jours, aucun rejeu tardif plausible ne les
        # reclamera plus -- inutile de les garder indefiniment.
        try:
            idempotence_purger_anciennes()
        except Exception:
            pass


def obtenir_stats_dashboard() -> dict:
    """Chiffres cles du tableau de bord, calcules directement en SQL (COUNT/SUM)
    plutot qu'en chargeant chaque table entiere en memoire pour la parcourir en
    Python. PERFORMANCE : evite de transferer/deserialiser des dizaines de milliers
    de lignes de mouvements/produits juste pour en afficher le total."""
    conn = get_conn()
    p = conn.execute(
        "SELECT COUNT(*) AS n, "
        "COALESCE(SUM(prixAchat * quantite), 0) AS valeurStock, "
        "COALESCE(SUM(prixVente * quantite), 0) AS valeurVente "
        "FROM produits"
    ).fetchone()
    nb_fournisseurs = conn.execute("SELECT COUNT(*) AS n FROM fournisseurs").fetchone()["n"]
    nb_alertes_actives = conn.execute(
        "SELECT COUNT(*) AS n FROM alertes WHERE statut = 'ACTIVE'"
    ).fetchone()["n"]
    # Lu dans mouvements_cumuls (une ligne par produit et par type) : cout constant quelle que
    # soit la taille de l'historique. Les ventes des produits supprimes ne sont pas valorisees.
    cumuls = conn.execute(
        "SELECT COALESCE(SUM(c.nb), 0) AS nb, "
        "COALESCE(SUM(CASE WHEN c.type = 'SORTIE' THEN c.quantite * p.prixVente END), 0) AS ventes "
        "FROM mouvements_cumuls c LEFT JOIN produits p ON p.id = c.produitId"
    ).fetchone()
    nb_mouvements = cumuls["nb"]
    valeur_ventes_total = cumuls["ventes"]
    valeur_stock = p["valeurStock"]
    valeur_vente = p["valeurVente"]
    return {
        "totalProduits": p["n"],
        "totalFournisseurs": nb_fournisseurs,
        "valeurStock": valeur_stock,
        "valeurVente": valeur_vente,
        "beneficePotentiel": valeur_vente - valeur_stock,
        "alertesActives": nb_alertes_actives,
        "totalMouvements": nb_mouvements,
        "valeurVentesTotal": valeur_ventes_total,
    }


def obtenir_sync_version() -> dict:
    """Etat courant de la synchronisation : un simple entier qui augmente a
    chaque ecriture en base. Le frontend s'en sert pour detecter, en temps
    reel, qu'un autre poste a modifie des donnees et qu'il doit rafraichir
    son affichage."""
    conn = get_conn()
    row = conn.execute("SELECT version, derniereMaj FROM sync_meta WHERE id = 1").fetchone()
    return {"version": row["version"] if row else 0, "derniereMaj": row["derniereMaj"] if row else None}


# ---------------------------------------------------------------
# SYNCHRONISATION HORS-LIGNE (poste Client uniquement)
# ---------------------------------------------------------------
# Principe : quand un Poste Client ne parvient plus a joindre le Poste
# Serveur, il continue de fonctionner contre SA PROPRE base locale (ce
# module tourne alors localement, comme sur le Serveur). Chaque ecriture
# (POST/PUT/DELETE) reussie en local est enregistree ici dans une "boite
# d'envoi" (sync_outbox). Des que le Serveur redevient joignable, ces
# operations lui sont rejouees dans l'ordre. Une operation qui echoue cote
# Serveur (produit supprime entre-temps, doublon, etc.) part dans
# sync_conflits pour validation manuelle au lieu d'etre perdue ou de forcer
# une ecriture incertaine.
def outbox_ajouter(methode: str, chemin: str, corps: dict, entite: str, id_local: Optional[int],
                   cle_idempotence: Optional[str] = None) -> int:
    conn = get_conn()
    # Cle STABLE, generee UNE SEULE FOIS ici et reutilisee pour TOUTES les
    # tentatives de rejeu de CETTE MEME operation (y compris apres un
    # remappage d'id via outbox_maj_corps, qui ne touche jamais cette
    # colonne, et apres un redemarrage du Poste Client) -- voir
    # idempotence_rejeu_horsligne() cote server.py. Celle deja envoyee au
    # Serveur est reprise si la requete d'origine a pu lui parvenir.
    cle_idempotence = cle_idempotence or secrets.token_hex(16)
    with transaction() as c:
        cur = c.execute(
            "INSERT INTO sync_outbox (dateHeure, methode, chemin, corps, entite, idLocal, statut, cleIdempotence) "
            "VALUES (?,?,?,?,?,?, 'en_attente', ?)",
            (datetime.now().isoformat(), methode, chemin, json.dumps(corps), entite, id_local, cle_idempotence),
        )
        return cur.lastrowid


def outbox_lister_en_attente() -> List[dict]:
    conn = get_conn()
    cur = conn.execute("SELECT * FROM sync_outbox WHERE statut='en_attente' ORDER BY pk ASC")
    return [dict(r) for r in cur.fetchall()]


def outbox_compter_en_attente() -> int:
    conn = get_conn()
    return conn.execute("SELECT COUNT(*) AS n FROM sync_outbox WHERE statut='en_attente'").fetchone()["n"]


def outbox_maj_corps(pk: int, corps: dict, chemin: Optional[str] = None):
    """Reecrit le corps (et eventuellement le chemin) d'une operation encore en
    attente, pour y substituer un id local provisoire par le id definitif
    obtenu du Serveur entre-temps (voir 'remappage d'id' dans server.py)."""
    conn = get_conn()
    with transaction() as c:
        if chemin is not None:
            c.execute("UPDATE sync_outbox SET corps=?, chemin=? WHERE pk=?", (json.dumps(corps), chemin, pk))
        else:
            c.execute("UPDATE sync_outbox SET corps=? WHERE pk=?", (json.dumps(corps), pk))


def outbox_marquer(pk: int, statut: str):
    with transaction() as c:
        c.execute("UPDATE sync_outbox SET statut=? WHERE pk=?", (statut, pk))


def outbox_obtenir(pk: int) -> Optional[dict]:
    conn = get_conn()
    r = conn.execute("SELECT * FROM sync_outbox WHERE pk=?", (pk,)).fetchone()
    return dict(r) if r else None


def outbox_supprimer(pk: int):
    with transaction() as c:
        c.execute("DELETE FROM sync_outbox WHERE pk=?", (pk,))


# ---------------------------------------------------------------
# IDEMPOTENCE DES REJEUX HORS-LIGNE (voir idempotence_rejeu_horsligne() cote
# server.py, et sync_outbox.cleIdempotence ci-dessus) -- protege contre une
# DOUBLE CREATION cote donnees quand un Poste Client retente une ecriture
# apres avoir perdu la reponse d'une premiere tentative que le Serveur avait
# pourtant deja executee avec succes.
# ---------------------------------------------------------------
def idempotence_obtenir(cle: str) -> Optional[dict]:
    conn = get_conn()
    r = conn.execute("SELECT * FROM sync_idempotence WHERE cle=?", (cle,)).fetchone()
    return dict(r) if r else None


def idempotence_enregistrer(cle: str, methode: str, chemin: str, statut_code: int,
                             corps: bytes, content_type: Optional[str],
                             content_disposition: Optional[str]):
    with transaction() as c:
        c.execute(
            "INSERT INTO sync_idempotence "
            "(cle, methode, chemin, statutCode, corps, contentType, contentDisposition, dateHeure) "
            "VALUES (?,?,?,?,?,?,?,?) "
            "ON CONFLICT(cle) DO UPDATE SET "
            "statutCode=excluded.statutCode, corps=excluded.corps, contentType=excluded.contentType, "
            "contentDisposition=excluded.contentDisposition, dateHeure=excluded.dateHeure",
            (cle, methode, chemin, statut_code, corps, content_type, content_disposition,
             datetime.now().isoformat()),
        )


def idempotence_purger_anciennes(jours: int = 30):
    seuil = (datetime.now() - timedelta(days=jours)).isoformat()
    with transaction() as c:
        c.execute("DELETE FROM sync_idempotence WHERE dateHeure < ?", (seuil,))


def conflits_ajouter(methode: str, chemin: str, corps: dict, entite: str, id_local: Optional[int], erreur: str) -> int:
    with transaction() as c:
        cur = c.execute(
            "INSERT INTO sync_conflits (dateHeure, methode, chemin, corps, entite, idLocal, erreur, statut) "
            "VALUES (?,?,?,?,?,?,?, 'en_attente')",
            (datetime.now().isoformat(), methode, chemin, json.dumps(corps), entite, id_local, erreur),
        )
        return cur.lastrowid


def conflits_lister(statut: Optional[str] = "en_attente") -> List[dict]:
    conn = get_conn()
    if statut:
        cur = conn.execute("SELECT * FROM sync_conflits WHERE statut=? ORDER BY pk DESC", (statut,))
    else:
        cur = conn.execute("SELECT * FROM sync_conflits ORDER BY pk DESC")
    return [dict(r) for r in cur.fetchall()]


def conflits_compter_en_attente() -> int:
    conn = get_conn()
    return conn.execute("SELECT COUNT(*) AS n FROM sync_conflits WHERE statut='en_attente'").fetchone()["n"]


def conflits_resoudre(pk: int, statut: str, resolu_par: str):
    with transaction() as c:
        c.execute(
            "UPDATE sync_conflits SET statut=?, resoluPar=?, dateResolution=? WHERE pk=?",
            (statut, resolu_par, datetime.now().isoformat(), pk),
        )


def conflit_obtenir(pk: int) -> Optional[dict]:
    conn = get_conn()
    r = conn.execute("SELECT * FROM sync_conflits WHERE pk=?", (pk,)).fetchone()
    return dict(r) if r else None


def id_map_definir(entite: str, id_local: int, id_distant: int):
    with transaction() as c:
        c.execute(
            "INSERT INTO sync_id_map (entite, idLocal, idDistant) VALUES (?,?,?) "
            "ON CONFLICT(entite, idLocal) DO UPDATE SET idDistant=excluded.idDistant",
            (entite, id_local, id_distant),
        )


# ---------------------------------------------------------------
# VALIDATION DE RECONNEXION (poste Serveur uniquement)
# ---------------------------------------------------------------
# Principe : quand un Poste Client qui etait hors-ligne redevient joignable
# ET a des modifications en attente (sync_outbox non vide), il ne les
# renvoie plus automatiquement -- il depose ici une "demande de validation"
# a l'intention d'un administrateur du Poste Serveur (notification +
# ecran dedie, voir server.py). Rien n'est applique tant que l'administrateur
# n'a pas explicitement Accepte ou Rejete cette demande.
def _deserialiser_details_validation(r: dict) -> dict:
    """Remplace la colonne brute 'details' (JSON stocke en TEXT, voir
    _migrer_colonne_details_validations) par une vraie liste Python, prete a
    etre renvoyee telle quelle par l'API a l'ecran Gestion des comptes
    (voir view_comptes() cote frontend.html). Une demande deposee avant
    cette mise a jour (ou par un ancien Poste Client pas encore reconstruit)
    n'a pas de details -> liste vide, l'ecran retombe alors sur 'resume'."""
    try:
        r["details"] = json.loads(r["details"]) if r.get("details") else []
    except Exception:
        r["details"] = []
    return r


def validations_creer_ou_maj(
    poste: str, utilisateur: Optional[str], nb_operations: int, resume: str,
    details: Optional[List[dict]] = None,
) -> dict:
    """Cree une nouvelle demande 'en_attente' pour ce poste, ou met a jour celle
    deja en attente pour ce MEME poste (evite les doublons/re-notifications
    si le poste redemande avant qu'un administrateur ait traite la
    precedente -- ex: reconnexion breve suivie d'une nouvelle coupure). Le
    champ 'nouvelle' du resultat indique si une notification doit etre creee
    par l'appelant (uniquement pour une toute nouvelle demande). 'details'
    est la liste (une entree par modification) construite par
    _details_outbox() cote server.py -- stockee telle quelle en JSON, en
    plus du 'resume' agrege deja existant, pour que l'administrateur puisse
    voir dans Gestion des comptes le detail exact de chaque modification."""
    details_json = json.dumps(details or [])
    with transaction() as c:
        existante = c.execute(
            "SELECT pk FROM sync_validations WHERE poste=? AND statut='en_attente'", (poste,)
        ).fetchone()
        if existante:
            c.execute(
                "UPDATE sync_validations SET utilisateur=?, nbOperations=?, resume=?, details=?, dateHeure=? WHERE pk=?",
                (utilisateur, nb_operations, resume, details_json, datetime.now().isoformat(), existante["pk"]),
            )
            r = dict(c.execute("SELECT * FROM sync_validations WHERE pk=?", (existante["pk"],)).fetchone())
            r["nouvelle"] = False
            return _deserialiser_details_validation(r)
        cur = c.execute(
            "INSERT INTO sync_validations (dateHeure, poste, utilisateur, nbOperations, resume, details, statut) "
            "VALUES (?,?,?,?,?,?,'en_attente')",
            (datetime.now().isoformat(), poste, utilisateur, nb_operations, resume, details_json),
        )
        r = dict(c.execute("SELECT * FROM sync_validations WHERE pk=?", (cur.lastrowid,)).fetchone())
        r["nouvelle"] = True
        return _deserialiser_details_validation(r)


def validations_lister(statut: Optional[str] = "en_attente") -> List[dict]:
    conn = get_conn()
    if statut:
        cur = conn.execute("SELECT * FROM sync_validations WHERE statut=? ORDER BY pk DESC", (statut,))
    else:
        cur = conn.execute("SELECT * FROM sync_validations ORDER BY pk DESC")
    return [_deserialiser_details_validation(dict(r)) for r in cur.fetchall()]


def validations_compter_en_attente() -> int:
    conn = get_conn()
    return conn.execute("SELECT COUNT(*) AS n FROM sync_validations WHERE statut='en_attente'").fetchone()["n"]


def validation_obtenir(pk: int) -> Optional[dict]:
    conn = get_conn()
    r = conn.execute("SELECT * FROM sync_validations WHERE pk=?", (pk,)).fetchone()
    return _deserialiser_details_validation(dict(r)) if r else None


def validations_resoudre(pk: int, statut: str, traite_par: str):
    with transaction() as c:
        c.execute(
            "UPDATE sync_validations SET statut=?, traitePar=?, dateTraitement=? WHERE pk=?",
            (statut, traite_par, datetime.now().isoformat(), pk),
        )


def id_map_resoudre(entite: str, id_local: int) -> Optional[int]:
    conn = get_conn()
    r = conn.execute(
        "SELECT idDistant FROM sync_id_map WHERE entite=? AND idLocal=?", (entite, id_local)
    ).fetchone()
    return r["idDistant"] if r else None


# ---------------------------------------------------------------
# Aide generique : tables "liste plate" reecrites en entier a chaque
# sauvegarde (memes semantiques que les anciens sauvegarder_xxx() qui
# reecrivaient tout le fichier .txt).
# ---------------------------------------------------------------
def _replace_all(table: str, rows: List[dict], columns: List[str], id_field: str = "id"):
    # Rejoint la transaction englobante ouverte par l'appelant (voir
    # `transaction()` ci-dessus) si il y en a une, sinon en ouvre une nouvelle
    # qui couvre au moins ce DELETE+INSERT (mieux que rien, mais un appelant
    # qui a lu l'etat AVANT d'appeler cette fonction doit envelopper tout son
    # cycle dans son propre `with db.transaction():` pour etre reellement
    # protege -- voir server.py).
    with transaction() as conn:
        conn.execute(f"DELETE FROM {table}")
        cols_sql = ", ".join([id_field] + ["ordre"] + [c for c in columns if c != id_field])
        for i, r in enumerate(rows):
            values = [r[id_field], i] + [r.get(c) for c in columns if c != id_field]
            conn.execute(
                f"INSERT INTO {table} ({cols_sql}) VALUES ({', '.join(['?'] * len(values))})",
                values,
            )


# ---------------------------------------------------------------
# PRODUITS
# ---------------------------------------------------------------
def charger_produits() -> List[dict]:
    conn = get_conn()
    cur = conn.execute("SELECT * FROM produits ORDER BY ordre ASC")
    return [
        {
            "id": r["id"], "nom": r["nom"], "categorie": r["categorie"], "quantite": r["quantite"],
            "prixAchat": r["prixAchat"], "prixVente": r["prixVente"],
            "quantiteMin": r["quantiteMin"], "quantiteMax": r["quantiteMax"],
            "fournisseur": r["fournisseur"], "dateAjout": r["dateAjout"], "dateMaj": r["dateMaj"],
            "version": r["version"] if r["version"] is not None else 1,
        }
        for r in cur.fetchall()
    ]


def charger_produit(produit_id: int) -> Optional[dict]:
    """Lit UN SEUL produit par id (SELECT ... WHERE, indexe sur la cle primaire),
    au lieu de charger tout le catalogue pour retrouver une seule ligne -- utilise
    par exemple par create_mouvement() dans server.py, appelee a chaque
    entree/sortie de stock."""
    conn = get_conn()
    r = conn.execute("SELECT * FROM produits WHERE id=?", (produit_id,)).fetchone()
    if not r:
        return None
    return {
        "id": r["id"], "nom": r["nom"], "categorie": r["categorie"], "quantite": r["quantite"],
        "prixAchat": r["prixAchat"], "prixVente": r["prixVente"],
        "quantiteMin": r["quantiteMin"], "quantiteMax": r["quantiteMax"],
        "fournisseur": r["fournisseur"], "dateAjout": r["dateAjout"], "dateMaj": r["dateMaj"],
        "version": r["version"] if r["version"] is not None else 1,
    }


def sauvegarder_produits(rows: List[dict]):
    rows = [dict(r, version=r.get("version") or 1) for r in rows]
    _replace_all(
        "produits", rows,
        ["id", "nom", "categorie", "quantite", "prixAchat", "prixVente",
         "quantiteMin", "quantiteMax", "fournisseur", "dateAjout", "dateMaj", "version"],
    )


# ---------------------------------------------------------------
# PERFORMANCE : operations CIBLEES sur un seul produit (INSERT/UPDATE/DELETE
# par id), a utiliser a la place de sauvegarder_produits() des qu'on ne
# touche qu'une seule ligne (creation, modification, suppression, mouvement
# de stock). sauvegarder_produits() reecrit l'integralite de la table
# (DELETE puis reinsertion ligne par ligne) : correct mais couteux, et son
# cout grandit avec la taille du catalogue -- un simple mouvement de stock
# sur UN produit finissait par reecrire des milliers de lignes inchangees.
# Ces fonctions ciblees rendent le cout d'une operation independant de la
# taille du catalogue. sauvegarder_produits() reste utile pour les cas
# reellement massifs (migration, suppression en cascade d'une categorie
# entiere -> voir supprimer_produits ci-dessous).
# ---------------------------------------------------------------
def inserer_produit(row: dict):
    with transaction() as conn:
        n = conn.execute("SELECT COALESCE(MAX(ordre), -1) + 1 AS n FROM produits").fetchone()["n"]
        conn.execute(
            "INSERT INTO produits (id, ordre, nom, categorie, quantite, prixAchat, prixVente, "
            "quantiteMin, quantiteMax, fournisseur, dateAjout, dateMaj, version) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (row["id"], n, row["nom"], row["categorie"], row["quantite"], row["prixAchat"], row["prixVente"],
             row["quantiteMin"], row["quantiteMax"], row["fournisseur"], row["dateAjout"], row["dateMaj"],
             row.get("version") or 1),
        )


def modifier_produit(row: dict, version_attendue: Optional[int] = None) -> bool:
    """Met a jour un produit. Si version_attendue est fourni, l'UPDATE ne
    s'applique QUE si la version en base est encore celle-la (verrou optimiste
    utilise par la synchronisation hors-ligne pour detecter qu'un autre poste a
    modifie ce produit entre-temps) ; retourne False dans ce cas sans rien
    ecrire. Si version_attendue est None (usage normal, poste connecte), le
    comportement est inchange : l'ecriture s'applique toujours."""
    with transaction() as conn:
        if version_attendue is not None:
            cur = conn.execute(
                "UPDATE produits SET nom=?, categorie=?, quantite=?, prixAchat=?, prixVente=?, "
                "quantiteMin=?, quantiteMax=?, fournisseur=?, dateAjout=?, dateMaj=?, version=version+1 "
                "WHERE id=? AND version=?",
                (row["nom"], row["categorie"], row["quantite"], row["prixAchat"], row["prixVente"],
                 row["quantiteMin"], row["quantiteMax"], row["fournisseur"], row["dateAjout"], row["dateMaj"],
                 row["id"], version_attendue),
            )
            return cur.rowcount > 0
        conn.execute(
            "UPDATE produits SET nom=?, categorie=?, quantite=?, prixAchat=?, prixVente=?, "
            "quantiteMin=?, quantiteMax=?, fournisseur=?, dateAjout=?, dateMaj=?, version=version+1 WHERE id=?",
            (row["nom"], row["categorie"], row["quantite"], row["prixAchat"], row["prixVente"],
             row["quantiteMin"], row["quantiteMax"], row["fournisseur"], row["dateAjout"], row["dateMaj"],
             row["id"]),
        )
        return True


def supprimer_produit(produit_id: int):
    with transaction() as conn:
        conn.execute("DELETE FROM produits WHERE id=?", (produit_id,))


def supprimer_produits(ids: List[int]):
    """Supprime PLUSIEURS produits en une seule requete cible (ex: suppression
    en cascade avec une categorie), sans reecrire toute la table."""
    if not ids:
        return
    with transaction() as conn:
        marques = ",".join(["?"] * len(ids))
        conn.execute(f"DELETE FROM produits WHERE id IN ({marques})", list(ids))


# ---------------------------------------------------------------
# CATEGORIES
# ---------------------------------------------------------------
def charger_categories() -> List[dict]:
    conn = get_conn()
    cur = conn.execute("SELECT * FROM categories ORDER BY ordre ASC")
    return [{"id": r["id"], "nom": r["nom"], "description": r["description"] or ""} for r in cur.fetchall()]


def sauvegarder_categories(rows: List[dict]):
    rows = [{"id": c["id"], "nom": c["nom"], "description": c.get("description", "")} for c in rows]
    _replace_all("categories", rows, ["id", "nom", "description"])


# ---------------------------------------------------------------
# FOURNISSEURS (+ catalogue produits fournis)
# ---------------------------------------------------------------
def charger_fournisseurs() -> List[dict]:
    conn = get_conn()
    fournisseurs = [
        {
            "id": r["id"], "nom": r["nom"], "telephone": r["telephone"] or "",
            "email": r["email"] or "", "adresse": r["adresse"] or "", "ville": r["ville"] or "",
            "produits": [],
        }
        for r in conn.execute("SELECT * FROM fournisseurs ORDER BY ordre ASC").fetchall()
    ]
    par_id = {f["id"]: f for f in fournisseurs}
    for r in conn.execute("SELECT * FROM fournisseur_produits ORDER BY fournisseur_id ASC, ordre ASC").fetchall():
        fo = par_id.get(r["fournisseur_id"])
        if fo is not None:
            fo["produits"].append({"nom": r["nom"], "quantite": r["quantite"], "prixUnitaire": r["prixUnitaire"]})
    return fournisseurs


def sauvegarder_fournisseurs(rows: List[dict]):
    with transaction() as conn:
        conn.execute("DELETE FROM fournisseurs")
        conn.execute("DELETE FROM fournisseur_produits")
        for i, fo in enumerate(rows):
            conn.execute(
                "INSERT INTO fournisseurs (id, ordre, nom, telephone, email, adresse, ville) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (fo["id"], i, fo["nom"], fo.get("telephone", ""), fo.get("email", ""),
                 fo.get("adresse", ""), fo.get("ville", "")),
            )
            for j, pr in enumerate(fo.get("produits", [])):
                conn.execute(
                    "INSERT INTO fournisseur_produits (fournisseur_id, ordre, nom, quantite, prixUnitaire) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (fo["id"], j, pr["nom"], pr.get("quantite", 0), pr.get("prixUnitaire", 0)),
                )


# ---------------------------------------------------------------
# MOUVEMENTS
# ---------------------------------------------------------------
def charger_mouvements() -> List[dict]:
    conn = get_conn()
    cur = conn.execute("SELECT * FROM mouvements ORDER BY ordre ASC")
    return [
        {
            "id": r["id"], "dateHeure": r["dateHeure"], "type": r["type"],
            "produitId": r["produitId"], "produitNom": r["produitNom"], "quantite": r["quantite"],
            "fournisseur": r["fournisseur"], "coutTotal": r["coutTotal"], "motif": r["motif"],
            "utilisateur": r["utilisateur"],
            "prixAchatUnitaire": r["prixAchatUnitaire"], "prixVenteUnitaire": r["prixVenteUnitaire"],
        }
        for r in cur.fetchall()
    ]


def prochain_id_mouvement() -> int:
    """PERFORMANCE : calcule le prochain id via MAX(id) indexe en SQL,
    au lieu de charger_mouvements() (toute la table) juste pour prendre le
    max en Python -- cout independant du nombre de mouvements deja
    enregistres. Meme principe que prochain_id_alerte()/prochain_id_notification()."""
    conn = get_conn()
    return (conn.execute("SELECT MAX(id) AS n FROM mouvements").fetchone()["n"] or 0) + 1


def ajouter_mouvement(m: dict):
    with transaction() as conn:
        n = conn.execute("SELECT COALESCE(MAX(ordre), -1) + 1 AS n FROM mouvements").fetchone()["n"]
        conn.execute(
            "INSERT INTO mouvements (id, ordre, dateHeure, type, produitId, produitNom, quantite, "
            "fournisseur, coutTotal, motif, utilisateur, prixAchatUnitaire, prixVenteUnitaire) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (m["id"], n, m["dateHeure"], m["type"], m["produitId"], m["produitNom"], m["quantite"],
             m["fournisseur"], m["coutTotal"], m["motif"], m["utilisateur"],
             m.get("prixAchatUnitaire"), m.get("prixVenteUnitaire")),
        )


def _seuil_date(depuis_iso: str) -> str:
    """Convertit une date 'YYYY-MM-DD' (format natif d'un <input type=date>) en
    'YYYYMMDD', comparable lexicographiquement avec l'expression SQL
    substr(dateHeure,7,4)||substr(dateHeure,4,2)||substr(dateHeure,1,2), qui
    reconstruit la meme forme a partir du format stocke 'DD/MM/YYYY HH:MM:SS'.

    Leve ValueError si la date n'est pas au format attendu (l'appelant doit alors
    simplement ignorer ce filtre)."""
    parties = (depuis_iso or "").split("-")
    if len(parties) != 3:
        raise ValueError(f"date invalide : {depuis_iso!r}")
    y, mo, d = parties
    if not (len(y) == 4 and len(mo) == 2 and len(d) == 2 and y.isdigit() and mo.isdigit() and d.isdigit()):
        raise ValueError(f"date invalide : {depuis_iso!r}")
    return f"{y}{mo}{d}"


_DATE_EXPR_M = "(substr(m.dateHeure,7,4) || substr(m.dateHeure,4,2) || substr(m.dateHeure,1,2))"
_JOUR_MVT = "(substr(dateHeure,7,4) || substr(dateHeure,4,2) || substr(dateHeure,1,2))"
_COLONNES_MVT = ("m.id, m.ordre, m.dateHeure, m.type, m.produitId, m.produitNom, m.quantite, m.fournisseur, "
                 "m.coutTotal, m.motif, m.utilisateur, m.prixAchatUnitaire, m.prixVenteUnitaire")


def ancre_mouvements() -> Optional[int]:
    """Plus grand `ordre` enregistre : passe en `ancre` a rechercher_mouvements(), il fige une
    liste paginee (les mouvements enregistres ensuite ne decalent pas ses pages)."""
    return get_conn().execute("SELECT MAX(ordre) FROM mouvements").fetchone()[0]


def rechercher_mouvements(type_=None, categorie=None, date_iso=None, q=None,
                           depuis_iso=None, limit=50, offset=0, ancre=None, avant=None, compter=True):
    """Recherche paginee et filtree sur mouvements, sans limite de profondeur. Chaque filtre
    s'appuie sur un index (type/ordre, produit, jour) : le cout depend de la page demandee,
    pas de la taille de l'historique. Voir CORRECTIFS_PERFORMANCE_1M.md.

    limit=-1 signifie "pas de limite" (utilise par les exports).
    ancre  : ignore les mouvements d'ordre > ancre (liste figee pendant qu'on la parcourt).
    avant  : ne lit que les mouvements d'ordre < avant -- page suivante d'un parcours continu,
             lue directement par l'index au lieu de sauter `offset` lignes.
    compter: False evite de recompter le total (pages suivantes d'une liste deja comptee).

    Retourne (lignes, total) : `total` est le nombre de mouvements qui correspondent aux
    filtres, avant pagination (None si compter=False).

    Limite connue : la recherche texte (q) est insensible a la casse mais PAS aux accents
    (LIKE de SQLite), un compromis deliberement choisi pour rester rapide sur un historique
    de plusieurs centaines de milliers de mouvements.
    """
    conn = get_conn()
    where, params = [], []
    if type_:
        where.append("m.type = ?")
        params.append(type_)
    if ancre is not None:
        # "+" : simple filtre, pour ne pas detourner SQLite des index du type, du jour ou de `avant`.
        where.append("+m.ordre <= ?")
        params.append(ancre)
    if categorie:
        where.append("m.produitId IN (SELECT id FROM produits WHERE categorie = ?)")
        params.append(categorie)
    # NOTE : la clause SQL et son parametre doivent toujours etre ajoutes ENSEMBLE ; une date
    # mal formee est simplement ignoree (jamais de placeholder sans parametre).
    if date_iso:
        try:
            jour = _seuil_date(date_iso)
        except ValueError:
            pass
        else:
            where.append(f"{_DATE_EXPR_M} = ?")
            params.append(jour)
    seuil = None
    if depuis_iso:
        try:
            seuil = _seuil_date(depuis_iso)
        except ValueError:
            pass
        else:
            where.append(f"{_DATE_EXPR_M} >= ?")
            params.append(seuil)
    for mot in (q or "").lower().split():
        # LIKE est deja insensible a la casse (ASCII) : pas de LOWER() ni de concatenation par ligne.
        motif = "%" + mot.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        where.append(
            "(m.produitNom LIKE ? ESCAPE '\\' OR m.fournisseur LIKE ? ESCAPE '\\' OR m.motif LIKE ? ESCAPE '\\' "
            "OR (CASE WHEN m.type = 'ENTREE' THEN 'entree' ELSE 'sortie' END) LIKE ? ESCAPE '\\' "
            "OR m.produitId IN (SELECT id FROM produits WHERE categorie LIKE ? ESCAPE '\\'))"
        )
        params += [motif] * 5

    total = None
    if compter:
        where_sql = ("WHERE " + " AND ".join(where)) if where else ""
        total = conn.execute(f"SELECT COUNT(*) FROM mouvements m {where_sql}", params).fetchone()[0]
        if offset >= total:
            return [], total
    if avant is not None:
        where.append("m.ordre < ?")
        params.append(avant)
    where_sql = ("WHERE " + " AND ".join(where)) if where else ""
    # Export d'une periode : lue par l'index du jour puis triee, plutot que de parcourir tout
    # l'historique dans l'ordre ("+" empeche d'utiliser l'index de `ordre` pour le tri).
    tri = "+m.ordre DESC" if seuil is not None and limit < 0 else "m.ordre DESC"
    cur = conn.execute(
        f"SELECT {_COLONNES_MVT} FROM mouvements m {where_sql} ORDER BY {tri} LIMIT ? OFFSET ?",
        params + [limit, offset],
    )
    return [dict(r) for r in cur.fetchall()], total


def mouvements_periode(debut_iso: str, fin_iso: str) -> List[dict]:
    """Mouvements des jours debut_iso..fin_iso inclus (AAAA-MM-JJ), lus par l'index du jour
    (rapports periodiques) au lieu de parcourir tout l'historique."""
    cur = get_conn().execute(
        f"SELECT {_COLONNES_MVT} FROM mouvements m WHERE {_DATE_EXPR_M} BETWEEN ? AND ?",
        (_seuil_date(debut_iso), _seuil_date(fin_iso)),
    )
    return [dict(r) for r in cur.fetchall()]


def quantites_sorties_par_produit(depuis_iso: str, recent_depuis_iso: str) -> dict:
    """{nom du produit: (quantite sortie depuis depuis_iso, quantite sortie depuis recent_depuis_iso)}."""
    cur = get_conn().execute(
        # "+type" : la periode, plus selective, fait choisir l'index du jour.
        f"SELECT produitNom, SUM(quantite) AS total, "
        f"SUM(CASE WHEN {_JOUR_MVT} >= ? THEN quantite ELSE 0 END) AS recent "
        f"FROM mouvements WHERE +type = 'SORTIE' AND {_JOUR_MVT} >= ? GROUP BY produitNom",
        (_seuil_date(recent_depuis_iso), _seuil_date(depuis_iso)),
    )
    return {r["produitNom"]: (r["total"] or 0, r["recent"] or 0) for r in cur.fetchall()}


def inserer_mouvements_miroir(lignes: List[dict]):
    """Copie locale (Poste Client) d'une page de mouvements lue sur le Serveur, en une seule
    transaction. Les lignes deja presentes sont ignorees, et `ordre` reprend celui du Serveur :
    l'historique hors-ligne reste chronologique quel que soit l'ordre de consultation des pages."""
    valeurs = [
        (m["id"], m.get("ordre", m["id"]), m.get("dateHeure"), m.get("type"), m.get("produitId"),
         m.get("produitNom"), m.get("quantite"), m.get("fournisseur"), m.get("coutTotal"), m.get("motif"),
         m.get("utilisateur"), m.get("prixAchatUnitaire"), m.get("prixVenteUnitaire"))
        for m in lignes
    ]
    if not valeurs:
        return
    with transaction() as conn:
        conn.executemany(
            "INSERT OR IGNORE INTO mouvements (id, ordre, dateHeure, type, produitId, produitNom, quantite, "
            "fournisseur, coutTotal, motif, utilisateur, prixAchatUnitaire, prixVenteUnitaire) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            valeurs,
        )


def rapport_periode_mouvements(depuis_iso: str, limit_recents: int = 15) -> dict:
    """Chiffres agreges (entrees/sorties/couts/alertes) + N mouvements les plus
    recents pour une periode donnee, calcules en SQL. Remplace le filtrage en
    Python de tout l'historique charge cote client (voir CORRECTIFS_PERFORMANCE_1M.md)."""
    conn = get_conn()
    seuil = _seuil_date(depuis_iso)
    date_expr = "(substr(dateHeure,7,4) || substr(dateHeure,4,2) || substr(dateHeure,1,2))"

    row = conn.execute(
        f"SELECT "
        f"COALESCE(SUM(CASE WHEN type='ENTREE' THEN 1 ELSE 0 END), 0) AS nbEntrees, "
        f"COALESCE(SUM(CASE WHEN type='SORTIE' THEN 1 ELSE 0 END), 0) AS nbSorties, "
        f"COALESCE(SUM(CASE WHEN type='ENTREE' THEN coutTotal ELSE 0 END), 0) AS coutEntrees "
        f"FROM mouvements WHERE {date_expr} >= ?",
        (seuil,),
    ).fetchone()

    valeur_ventes = conn.execute(
        f"SELECT COALESCE(SUM(m.quantite * p.prixVente), 0) AS n "
        f"FROM mouvements m JOIN produits p ON p.id = m.produitId "
        f"WHERE +m.type = 'SORTIE' AND {_DATE_EXPR_M} >= ?",
        (seuil,),
    ).fetchone()["n"]

    nb_alertes = conn.execute(
        f"SELECT COUNT(*) AS n FROM alertes WHERE {date_expr} >= ?", (seuil,)
    ).fetchone()["n"]

    recents, total = rechercher_mouvements(depuis_iso=depuis_iso, limit=limit_recents, offset=0)

    return {
        "entrees": row["nbEntrees"], "sorties": row["nbSorties"],
        "coutEntrees": row["coutEntrees"], "valeurVentes": valeur_ventes,
        "alertes": nb_alertes, "recents": recents, "total": total,
    }


# ---------------------------------------------------------------
# ALERTES
# ---------------------------------------------------------------
def charger_alertes() -> List[dict]:
    conn = get_conn()
    cur = conn.execute("SELECT * FROM alertes ORDER BY ordre ASC")
    return [
        {
            "id": r["id"], "dateHeure": r["dateHeure"], "niveau": r["niveau"],
            "produitId": r["produitId"], "produitNom": r["produitNom"], "message": r["message"],
            "statut": r["statut"], "messageEn": r["messageEn"] or r["message"],
        }
        for r in cur.fetchall()
    ]


def sauvegarder_alertes(rows: List[dict]):
    rows = [{**a, "messageEn": a.get("messageEn") or a.get("message", "")} for a in rows]
    _replace_all("alertes", rows, ["id", "dateHeure", "niveau", "produitId", "produitNom", "message", "statut", "messageEn"])


# ---------------------------------------------------------------
# PERFORMANCE : operations ciblees sur les alertes (voir commentaire au-dessus
# des operations ciblees sur produits). creer_alerte_si_necessaire() et
# resoudre_alertes_produit() dans server.py sont appelees a CHAQUE creation,
# modification, suppression ou mouvement de stock sur un produit -- avec
# sauvegarder_alertes(), chacun de ces appels reecrivait toute la table
# d'alertes.
# ---------------------------------------------------------------
def charger_alertes_produit(produit_id: int) -> List[dict]:
    """Comme charger_alertes() mais ne lit (et ne renvoie) que les alertes d'UN
    produit (indexe sur produitId), au lieu de charger toute la table pour la
    filtrer ensuite en Python -- utilise par creer_alerte_si_necessaire(),
    appelee a chaque creation/modification/mouvement de stock."""
    conn = get_conn()
    cur = conn.execute("SELECT * FROM alertes WHERE produitId=? ORDER BY ordre ASC", (produit_id,))
    return [
        {
            "id": r["id"], "dateHeure": r["dateHeure"], "niveau": r["niveau"],
            "produitId": r["produitId"], "produitNom": r["produitNom"], "message": r["message"],
            "statut": r["statut"], "messageEn": r["messageEn"] or r["message"],
        }
        for r in cur.fetchall()
    ]


def prochain_id_alerte() -> int:
    conn = get_conn()
    return (conn.execute("SELECT MAX(id) AS n FROM alertes").fetchone()["n"] or 0) + 1


def inserer_alerte(row: dict):
    with transaction() as conn:
        n = conn.execute("SELECT COALESCE(MAX(ordre), -1) + 1 AS n FROM alertes").fetchone()["n"]
        conn.execute(
            "INSERT INTO alertes (id, ordre, dateHeure, niveau, produitId, produitNom, message, statut, messageEn) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (row["id"], n, row["dateHeure"], row["niveau"], row["produitId"], row["produitNom"],
             row["message"], row["statut"], row.get("messageEn") or row["message"]),
        )


def resoudre_alertes_produit_db(produit_id: int) -> bool:
    """Marque RESOLUE toutes les alertes ACTIVE d'un produit directement en SQL
    (une seule requete cible, sans charger/reecrire toute la table). Renvoie
    True si au moins une alerte a ete modifiee."""
    with transaction() as conn:
        cur = conn.execute(
            "UPDATE alertes SET statut='RESOLUE' WHERE produitId=? AND statut='ACTIVE'",
            (produit_id,),
        )
        return cur.rowcount > 0


def resoudre_alerte_db(alerte_id: int) -> Optional[dict]:
    """Resout UNE SEULE alerte par id (UPDATE cible + relecture de la ligne),
    utilise par le bouton 'Resoudre' de l'ecran des alertes -- plus de
    chargement/reecriture de toute la table pour une seule ligne."""
    with transaction() as conn:
        cur = conn.execute("UPDATE alertes SET statut='RESOLUE' WHERE id=?", (alerte_id,))
        if cur.rowcount == 0:
            return None
        r = conn.execute("SELECT * FROM alertes WHERE id=?", (alerte_id,)).fetchone()
        return {
            "id": r["id"], "dateHeure": r["dateHeure"], "niveau": r["niveau"],
            "produitId": r["produitId"], "produitNom": r["produitNom"], "message": r["message"],
            "statut": r["statut"],
        }


# ---------------------------------------------------------------
# NOTIFICATIONS (charger_* renvoie les plus recentes en premier)
# ---------------------------------------------------------------
def charger_notifications() -> List[dict]:
    conn = get_conn()
    cur = conn.execute("SELECT * FROM notifications ORDER BY ordre ASC")
    chrono = [
        {
            "id": r["id"], "dateHeure": r["dateHeure"], "categorie": r["categorie"], "type": r["type"],
            "titre": r["titre"], "message": r["message"], "lu": bool(r["lu"]), "lien": r["lien"] or "",
            "titreEn": r["titreEn"] or r["titre"], "messageEn": r["messageEn"] or r["message"],
        }
        for r in cur.fetchall()
    ]
    return list(reversed(chrono))


def sauvegarder_notifications(rows: List[dict]):
    rows_chrono = list(reversed(rows))
    rows_chrono = [
        {**n, "lu": 1 if n["lu"] else 0, "lien": n.get("lien", ""),
         "titreEn": n.get("titreEn") or n.get("titre", ""), "messageEn": n.get("messageEn") or n.get("message", "")}
        for n in rows_chrono
    ]
    _replace_all("notifications", rows_chrono,
                 ["id", "dateHeure", "categorie", "type", "titre", "message", "lu", "lien", "titreEn", "messageEn"])


# ---------------------------------------------------------------
# PERFORMANCE : operations ciblees sur les notifications. creer_notification()
# est appelee tres souvent en arriere-plan (nouvelle alerte de stock, nouvelle
# demande de compte, sauvegarde automatique, analyse IA...) et la table n'est
# jamais purgee : avec sauvegarder_notifications(), chaque nouvelle
# notification reecrivait TOUTE la table, qui ne fait donc que grossir avec le
# temps -- l'appli devient visiblement plus lente a mesure qu'elle est
# utilisee. Idem pour le compteur de non-lues, interroge par TOUS les postes
# connectes toutes les 20 secondes (voir frontend.html) : il chargeait chaque
# fois la table entiere en Python pour ne compter que les lignes non lues,
# alors qu'un simple COUNT(*) cote SQL suffit.
# ---------------------------------------------------------------
def prochain_id_notification() -> int:
    conn = get_conn()
    return (conn.execute("SELECT MAX(id) AS n FROM notifications").fetchone()["n"] or 0) + 1


def inserer_notification(row: dict):
    with transaction() as conn:
        n = conn.execute("SELECT COALESCE(MAX(ordre), -1) + 1 AS n FROM notifications").fetchone()["n"]
        conn.execute(
            "INSERT INTO notifications (id, ordre, dateHeure, categorie, type, titre, message, lu, lien, titreEn, messageEn) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (row["id"], n, row["dateHeure"], row["categorie"], row["type"], row["titre"], row["message"],
             1 if row["lu"] else 0, row.get("lien", ""),
             row.get("titreEn") or row["titre"], row.get("messageEn") or row["message"]),
        )


def charger_notifications_recentes(limit: int) -> List[dict]:
    """Comme charger_notifications() (plus recentes en premier) mais limite la
    lecture aux `limit` dernieres directement en SQL (LIMIT), au lieu de
    charger toute la table en Python pour la tronquer ensuite."""
    conn = get_conn()
    cur = conn.execute("SELECT * FROM notifications ORDER BY ordre DESC LIMIT ?", (limit,))
    return [
        {
            "id": r["id"], "dateHeure": r["dateHeure"], "categorie": r["categorie"], "type": r["type"],
            "titre": r["titre"], "message": r["message"], "lu": bool(r["lu"]), "lien": r["lien"] or "",
            "titreEn": r["titreEn"] or r["titre"], "messageEn": r["messageEn"] or r["message"],
        }
        for r in cur.fetchall()
    ]


def compter_notifications_non_lues() -> int:
    conn = get_conn()
    return conn.execute("SELECT COUNT(*) AS n FROM notifications WHERE lu=0").fetchone()["n"]


def marquer_notification_lue(notif_id: int) -> bool:
    with transaction() as conn:
        cur = conn.execute("UPDATE notifications SET lu=1 WHERE id=?", (notif_id,))
        return cur.rowcount > 0


def marquer_toutes_notifications_lues() -> int:
    with transaction() as conn:
        cur = conn.execute("UPDATE notifications SET lu=1 WHERE lu=0")
        return cur.rowcount


def supprimer_notification_db(notif_id: int):
    with transaction() as conn:
        conn.execute("DELETE FROM notifications WHERE id=?", (notif_id,))


def vider_notifications_db():
    with transaction() as conn:
        conn.execute("DELETE FROM notifications")


# ---------------------------------------------------------------
# CLIENTS (id recalcule par position, comme dans l'ancien format texte)
# ---------------------------------------------------------------
def charger_clients() -> List[dict]:
    conn = get_conn()
    clients_db = conn.execute("SELECT * FROM clients ORDER BY ordre ASC").fetchall()
    clients = []
    par_pk = {}
    for i, r in enumerate(clients_db):
        c = {
            "id": i + 1, "nom": r["nom"], "type": r["type"] or "Client", "produits": [],
            "siege": r["siege"] or "", "boitePostale": r["boitePostale"] or "", "rccm": r["rccm"] or "",
            "niu": r["niu"] or "", "contribuable": r["contribuable"] or "",
            "telephone": r["telephone"] or "", "email": r["email"] or "", "web": r["web"] or "",
        }
        clients.append(c)
        par_pk[r["pk"]] = c
    for r in conn.execute("SELECT * FROM client_produits ORDER BY client_pk ASC, ordre ASC").fetchall():
        c = par_pk.get(r["client_pk"])
        if c is not None:
            c["produits"].append({
                "nom": r["nom"], "quantite": r["quantite"], "montant": r["montant"],
                "montantPaye": r["montantPaye"], "dateHeure": r["dateHeure"] or "",
            })
    return clients


def sauvegarder_clients(rows: List[dict]):
    champs_extra = ["siege", "boitePostale", "rccm", "niu", "contribuable", "telephone", "email", "web"]
    with transaction() as conn:
        conn.execute("DELETE FROM clients")
        conn.execute("DELETE FROM client_produits")
        for i, c in enumerate(rows):
            cur = conn.execute(
                "INSERT INTO clients (ordre, nom, type, siege, boitePostale, rccm, niu, contribuable, "
                "telephone, email, web) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (i, c["nom"], c.get("type", "Client"),
                 *[c.get(cle, "") or "" for cle in champs_extra]),
            )
            client_pk = cur.lastrowid
            for j, pr in enumerate(c.get("produits", [])):
                conn.execute(
                    "INSERT INTO client_produits (client_pk, ordre, nom, quantite, montant, montantPaye, dateHeure) "
                    "VALUES (?,?,?,?,?,?,?)",
                    (client_pk, j, pr["nom"], pr.get("quantite", 1), pr["montant"],
                     pr["montantPaye"], pr.get("dateHeure", "")),
                )


# ---------------------------------------------------------------
# JOURNAL (ajout seul, jamais reecrit en entier)
# ---------------------------------------------------------------
def journaliser_db(date_heure: str, utilisateur: str, action: str, details: str):
    with transaction() as conn:
        conn.execute(
            "INSERT INTO journal (dateHeure, utilisateur, action, details) VALUES (?,?,?,?)",
            (date_heure, utilisateur, action, details),
        )


def charger_journal() -> List[dict]:
    conn = get_conn()
    cur = conn.execute("SELECT * FROM journal ORDER BY pk ASC")
    out = [
        {"dateHeure": r["dateHeure"], "utilisateur": r["utilisateur"], "action": r["action"], "details": r["details"]}
        for r in cur.fetchall()
    ]
    return list(reversed(out))


# ---------------------------------------------------------------
# COMPTES
# ---------------------------------------------------------------
def comptes_existent() -> bool:
    conn = get_conn()
    return conn.execute("SELECT COUNT(*) AS n FROM comptes").fetchone()["n"] > 0


def charger_comptes() -> List[dict]:
    conn = get_conn()
    cur = conn.execute("SELECT * FROM comptes ORDER BY ordre ASC")
    return [
        {"id": r["id"], "username": r["username"], "salt": r["salt"], "hash": r["hash"],
         "role": r["role"], "email": r["email"] or "", "dateCreation": r["dateCreation"] or ""}
        for r in cur.fetchall()
    ]


def sauvegarder_comptes(rows: List[dict]):
    rows = [{**c, "email": c.get("email", ""), "dateCreation": c.get("dateCreation", "")} for c in rows]
    _replace_all("comptes", rows, ["id", "username", "salt", "hash", "role", "email", "dateCreation"])


# ---------------------------------------------------------------
# DEMANDES
# ---------------------------------------------------------------
def charger_demandes() -> List[dict]:
    conn = get_conn()
    cur = conn.execute("SELECT * FROM demandes ORDER BY ordre ASC")
    return [
        {
            "id": r["id"], "type": r["type"], "username": r["username"], "salt": r["salt"], "hash": r["hash"],
            "role": r["role"], "email": r["email"] or "", "statut": r["statut"], "dateCreation": r["dateCreation"] or "",
            "dateTraitement": r["dateTraitement"] or "", "traitePar": r["traitePar"] or "",
        }
        for r in cur.fetchall()
    ]


def sauvegarder_demandes(rows: List[dict]):
    rows = [
        {**d, "email": d.get("email", ""), "dateCreation": d.get("dateCreation", ""),
         "dateTraitement": d.get("dateTraitement", ""), "traitePar": d.get("traitePar", "")}
        for d in rows
    ]
    _replace_all("demandes", rows,
                 ["id", "type", "username", "salt", "hash", "role", "email", "statut",
                  "dateCreation", "dateTraitement", "traitePar"])


# ---------------------------------------------------------------
# KV STORE — remplace les fichiers JSON de parametres
# (config_entreprise, doc_compteur, email_settings, email_historique,
#  ia_settings, ia_derniere_analyse). kv_get_text renvoie None si la cle
# n'existe pas encore, exactement comme F_XXX.exists() etait teste avant.
# ---------------------------------------------------------------
def close_conn():
    """Ferme proprement TOUTES les connexions actives -- une par thread, voir
    `get_conn()` ci-dessus -- et force leur reouverture au prochain appel de
    get_conn() (sur n'importe quel thread, grace au compteur `_GENERATION`).
    Utilise avant une restauration de sauvegarde, pour eviter qu'un fichier
    gestock.db verrouille par une ancienne connexion (la sienne, ou celle
    d'un AUTRE thread encore actif) empeche son remplacement (notamment sous
    Windows)."""
    global _GENERATION
    with _LOCK:
        for conn in _TOUTES_CONNEXIONS:
            try:
                conn.close()
            except Exception:
                pass
        _TOUTES_CONNEXIONS.clear()
        _GENERATION += 1  # invalide les connexions encore en cache sur d'autres threads
    # Le thread appelant peut lui-meme avoir encore `_LOCAL.conn` reference :
    # la generation ne correspondra plus, get_conn() en recreera une propre.


def snapshot_vers(dest_path) -> None:
    """Cree une copie parfaitement coherente de la base, via l'API de
    sauvegarde native de SQLite (Connection.backup). Contrairement a une
    simple copie du fichier .db sur le disque, cette methode ne peut jamais
    capturer un etat partiellement ecrit, meme si une autre requete est en
    train d'ecrire au meme moment : SQLite gere lui-meme la coherence."""
    with _LOCK:
        source = get_conn()
        dest = sqlite3.connect(str(dest_path))
        try:
            source.backup(dest)
        finally:
            dest.close()


def kv_get_text(key: str) -> Optional[str]:
    conn = get_conn()
    row = conn.execute("SELECT value FROM kv_store WHERE key = ?", (key,)).fetchone()
    return row["value"] if row is not None else None


def kv_set_text(key: str, value: str):
    with transaction() as conn:
        conn.execute(
            "INSERT INTO kv_store (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )


# ---------------------------------------------------------------
# CONVERSATIONS IA — historique persistant du chatboard, par utilisateur
# ---------------------------------------------------------------
def ia_conv_lister(username: str) -> List[dict]:
    """Liste les conversations d'un utilisateur (les plus recentes d'abord),
    sans le detail des messages (juste de quoi afficher la liste)."""
    conn = get_conn()
    cur = conn.execute(
        "SELECT id, titre, dateCreation, dateMaj, messages FROM ia_conversations "
        "WHERE username = ? ORDER BY dateMaj DESC",
        (username,),
    )
    resultat = []
    for r in cur.fetchall():
        try:
            messages = json.loads(r["messages"]) if r["messages"] else []
        except Exception:
            messages = []
        dernier = messages[-1]["contenu"] if messages else ""
        resultat.append({
            "id": r["id"], "titre": r["titre"], "dateCreation": r["dateCreation"],
            "dateMaj": r["dateMaj"], "nbMessages": len(messages),
            "apercu": (dernier[:80] if dernier else ""),
        })
    return resultat


def ia_conv_charger(username: str, conv_id: int) -> Optional[dict]:
    conn = get_conn()
    row = conn.execute(
        "SELECT id, titre, dateCreation, dateMaj, messages FROM ia_conversations "
        "WHERE username = ? AND id = ?", (username, conv_id),
    ).fetchone()
    if row is None:
        return None
    try:
        messages = json.loads(row["messages"]) if row["messages"] else []
    except Exception:
        messages = []
    return {
        "id": row["id"], "titre": row["titre"], "dateCreation": row["dateCreation"],
        "dateMaj": row["dateMaj"], "messages": messages,
    }


def ia_conv_creer(username: str, titre: str, date_str: str) -> int:
    with transaction() as conn:
        cur = conn.execute(
            "INSERT INTO ia_conversations (username, titre, dateCreation, dateMaj, messages) "
            "VALUES (?, ?, ?, ?, ?)",
            (username, titre, date_str, date_str, "[]"),
        )
        return cur.lastrowid


def ia_conv_sauvegarder_messages(username: str, conv_id: int, messages: list, date_str: str) -> bool:
    with transaction() as conn:
        cur = conn.execute(
            "UPDATE ia_conversations SET messages = ?, dateMaj = ? WHERE id = ? AND username = ?",
            (json.dumps(messages, ensure_ascii=False), date_str, conv_id, username),
        )
        return cur.rowcount > 0


def ia_conv_renommer(username: str, conv_id: int, titre: str) -> bool:
    with transaction() as conn:
        cur = conn.execute(
            "UPDATE ia_conversations SET titre = ? WHERE id = ? AND username = ?",
            (titre, conv_id, username),
        )
        return cur.rowcount > 0


def ia_conv_supprimer(username: str, conv_id: int) -> bool:
    with transaction() as conn:
        cur = conn.execute(
            "DELETE FROM ia_conversations WHERE id = ? AND username = ?", (conv_id, username),
        )
        return cur.rowcount > 0


# =================================================================
# MIGRATION UNIQUE depuis les anciens fichiers data/*.txt et data/*.json
# =================================================================
NIVEAU = {1: "RUPTURE", 2: "STOCK_FAIBLE", 3: "STOCK_CRITIQUE", 4: "SURSTOCKAGE", 5: "REAPPROVISIONNEMENT"}
STATUT_ALERTE = {1: "ACTIVE", 2: "RESOLUE"}
TYPE_MVT = {1: "ENTREE", 2: "SORTIE"}


def _read_lines(path: Path) -> List[str]:
    if not path.exists():
        return []
    with open(path, "r", encoding="utf-8") as f:
        return [l for l in f.read().splitlines() if l.strip() and not l.startswith("#")]


def _split(line: str) -> List[str]:
    return line.rstrip("\n").rstrip("\r").split("|")


def _migrer_produits():
    rows = []
    for line in _read_lines(DATA_DIR / "produits.txt"):
        t = _split(line)
        if len(t) < 11:
            continue
        try:
            rows.append({
                "id": int(t[0]), "nom": t[1], "categorie": t[2], "quantite": int(t[3]),
                "prixAchat": float(t[4]), "prixVente": float(t[5]),
                "quantiteMin": int(t[6]), "quantiteMax": int(t[7]),
                "fournisseur": t[8], "dateAjout": t[9], "dateMaj": t[10],
            })
        except ValueError:
            continue
    if rows:
        sauvegarder_produits(rows)


def _migrer_categories():
    rows = []
    for line in _read_lines(DATA_DIR / "categories.txt"):
        t = _split(line)
        if len(t) < 2:
            continue
        rows.append({"id": int(t[0]), "nom": t[1], "description": t[2] if len(t) > 2 else ""})
    if rows:
        sauvegarder_categories(rows)


def _migrer_fournisseurs():
    path = DATA_DIR / "fournisseurs.txt"
    if not path.exists():
        return
    out, courant = [], None
    with open(path, "r", encoding="utf-8") as f:
        for line in f.read().splitlines():
            if not line.strip() or line.startswith("#"):
                continue
            t = line.split("|")
            if t[0] == "FOURNISSEUR" and len(t) >= 7:
                if courant:
                    out.append(courant)
                courant = {"id": int(t[1]), "nom": t[2], "telephone": t[3], "email": t[4],
                           "adresse": t[5], "ville": t[6], "produits": []}
            elif t[0] == "PRODUIT" and courant and len(t) >= 4:
                try:
                    courant["produits"].append({"nom": t[1], "quantite": int(float(t[2])), "prixUnitaire": float(t[3])})
                except ValueError:
                    pass
            elif t[0] not in ("FOURNISSEUR", "PRODUIT") and len(t) >= 2:
                if courant:
                    out.append(courant)
                    courant = None
                try:
                    fid = int(t[0])
                except ValueError:
                    continue
                out.append({"id": fid, "nom": t[1], "telephone": t[2] if len(t) > 2 else "",
                            "email": t[3] if len(t) > 3 else "", "adresse": t[4] if len(t) > 4 else "",
                            "ville": t[5] if len(t) > 5 else "", "produits": []})
    if courant:
        out.append(courant)
    if out:
        sauvegarder_fournisseurs(out)


def _migrer_mouvements():
    for line in _read_lines(DATA_DIR / "mouvements.txt"):
        t = _split(line)
        if len(t) < 10:
            continue
        try:
            ajouter_mouvement({
                "id": int(t[0]), "dateHeure": t[1], "type": TYPE_MVT.get(int(t[2]), "ENTREE"),
                "produitId": int(t[3]), "produitNom": t[4], "quantite": int(t[5]),
                "fournisseur": t[6], "coutTotal": float(t[7]), "motif": t[8], "utilisateur": t[9],
            })
        except ValueError:
            continue


def _migrer_alertes():
    rows = []
    for line in _read_lines(DATA_DIR / "alertes.txt"):
        t = _split(line)
        if len(t) < 7:
            continue
        try:
            rows.append({
                "id": int(t[0]), "dateHeure": t[1], "niveau": NIVEAU.get(int(t[2]), "STOCK_FAIBLE"),
                "produitId": int(t[3]), "produitNom": t[4], "message": t[5],
                "statut": STATUT_ALERTE.get(int(t[6]), "ACTIVE"),
            })
        except ValueError:
            continue
    if rows:
        sauvegarder_alertes(rows)


def _migrer_notifications():
    rows = []
    for line in _read_lines(DATA_DIR / "notifications.txt"):
        t = _split(line)
        if len(t) < 8:
            continue
        rows.append({
            "id": int(t[0]), "dateHeure": t[1], "categorie": t[2], "type": t[3],
            "titre": t[4], "message": t[5], "lu": t[6] == "1", "lien": t[7],
        })
    if rows:
        sauvegarder_notifications(list(reversed(rows)))


def _migrer_clients():
    path = DATA_DIR / "clients.txt"
    if not path.exists():
        return
    champs_extra = ["siege", "boitePostale", "rccm", "niu", "contribuable", "telephone", "email", "web"]
    clients, courant = [], None
    with open(path, "r", encoding="utf-8") as f:
        for line in f.read().splitlines():
            if not line.strip():
                continue
            t = line.split("|")
            if t[0] == "CLIENT" and len(t) >= 3:
                if courant:
                    clients.append(courant)
                courant = {"nom": t[1], "type": t[2], "produits": []}
                for i, cle in enumerate(champs_extra):
                    courant[cle] = t[3 + i] if len(t) > 3 + i else ""
            elif t[0] == "PRODUIT" and courant:
                if len(t) >= 6:
                    courant["produits"].append({"nom": t[1], "quantite": int(float(t[2])), "montant": float(t[3]),
                                                 "montantPaye": float(t[4]), "dateHeure": t[5]})
                elif len(t) >= 4:
                    courant["produits"].append({"nom": t[1], "quantite": 1, "montant": float(t[2]),
                                                 "montantPaye": float(t[3]), "dateHeure": ""})
    if courant:
        clients.append(courant)
    if clients:
        sauvegarder_clients(clients)


def _migrer_journal():
    for line in _read_lines(DATA_DIR / "journal.txt"):
        t = _split(line)
        if len(t) < 4:
            continue
        journaliser_db(t[0], t[1], t[2], t[3])


def _migrer_comptes():
    rows = []
    for line in _read_lines(DATA_DIR / "comptes.txt"):
        t = _split(line)
        if len(t) < 5:
            continue
        rows.append({"id": int(t[0]), "username": t[1], "salt": t[2], "hash": t[3],
                      "role": t[4], "dateCreation": t[5] if len(t) > 5 else ""})
    if rows:
        sauvegarder_comptes(rows)


def _migrer_demandes():
    rows = []
    for line in _read_lines(DATA_DIR / "demandes.txt"):
        t = _split(line)
        if len(t) < 7:
            continue
        rows.append({
            "id": int(t[0]), "type": t[1], "username": t[2], "salt": t[3], "hash": t[4], "role": t[5],
            "statut": t[6], "dateCreation": t[7] if len(t) > 7 else "",
            "dateTraitement": t[8] if len(t) > 8 else "", "traitePar": t[9] if len(t) > 9 else "",
        })
    if rows:
        sauvegarder_demandes(rows)


def _migrer_json(nom_fichier: str, cle_kv: str):
    path = DATA_DIR / nom_fichier
    if not path.exists():
        return
    try:
        contenu = path.read_text(encoding="utf-8")
        json.loads(contenu)  # valide que c'est bien du JSON avant import
    except Exception:
        return
    kv_set_text(cle_kv, contenu)


def migrer_depuis_fichiers():
    """A appeler une seule fois au demarrage : importe les anciens fichiers
    texte/JSON dans la base SQLite si celle-ci vient d'etre creee, puis
    renomme les anciens fichiers en .migre.bak pour eviter toute confusion."""
    anciens_fichiers = [
        "produits.txt", "categories.txt", "fournisseurs.txt", "mouvements.txt",
        "alertes.txt", "notifications.txt", "clients.txt", "journal.txt",
        "comptes.txt", "demandes.txt", "config_entreprise.json", "doc_compteur.json",
        "email_settings.json", "email_historique.json", "ia_settings.json",
        "ia_derniere_analyse.json",
    ]
    if not any((DATA_DIR / n).exists() for n in anciens_fichiers):
        return  # rien a migrer (installation neuve)

    with _LOCK:
        conn = get_conn()
        deja_peuplee = conn.execute("SELECT COUNT(*) AS n FROM produits").fetchone()["n"] > 0
    if deja_peuplee:
        return  # migration deja effectuee lors d'un lancement precedent

    _migrer_produits()
    _migrer_categories()
    _migrer_fournisseurs()
    _migrer_mouvements()
    _migrer_alertes()
    _migrer_notifications()
    _migrer_clients()
    _migrer_journal()
    _migrer_comptes()
    _migrer_demandes()
    _migrer_json("config_entreprise.json", "config_entreprise")
    _migrer_json("doc_compteur.json", "doc_compteur")
    _migrer_json("email_settings.json", "email_settings")
    _migrer_json("email_historique.json", "email_historique")
    _migrer_json("ia_settings.json", "ia_settings")
    _migrer_json("ia_derniere_analyse.json", "ia_derniere_analyse")

    for n in anciens_fichiers:
        p = DATA_DIR / n
        if p.exists():
            p.rename(p.with_suffix(p.suffix + ".migre.bak"))

    print("  NyvoraStock : anciennes donnees data/*.txt et *.json importees dans data/gestock.db.")
