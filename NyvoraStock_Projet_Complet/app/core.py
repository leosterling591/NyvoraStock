"""Etat partage, acces aux donnees et regles metier communes.

Tout ce dont plusieurs routers ou services ont besoin vit ici. `core` ne
depend que de `config` et `schemas` : c'est ce qui garantit l'absence de
dependance circulaire dans le paquet.
"""

from cryptography.fernet import Fernet
from datetime import datetime, timedelta
from fastapi import FastAPI, HTTPException, Request, Query
from io import BytesIO
from openpyxl import Workbook
from pydantic import BaseModel, field_validator
from typing import Dict, List, Optional
import contextvars
import db
import hashlib
import json
import os
import queue
import re
import secrets
import threading
import time
import unicodedata

from app import config
from app.config import DATA_DIR
from app.services.excel import (
    COULEUR_ENTETE_TEXTE_XLSX_DEFAUT,
    COULEUR_ENTETE_XLSX_DEFAUT,
    _bornes_periode,
    _feuille_excel,
    _parser_date_heure,
)
from app.services.mise_en_page import (
    COLONNES_DOCUMENTS_DEFAUT,
    CONFIG_ENTREPRISE_DEFAUT,
    charger_colonnes_documents,
)
from app.services.nombres import fcfa


LOCK = threading.RLock()  # reentrant : evite les deadlocks quand creer_notification() est appele


# Sessions en memoire (token -> {username, role, expires}). Perdues au redemarrage du serveur :
# c'est volontaire (pas besoin de stocker de secret de session sur disque pour une petite appli locale).
SESSIONS = {}


SESSION_DUREE_SECONDES = 12 * 3600


# ---------------------------------------------------------------
# SECURITE : protection anti-force-brute sur les routes sensibles
# (connexion, inscription, mot de passe oublie). On limite par IP ET par
# identifiant vise, avec un verrou qui s'allonge a chaque nouvelle vague
# d'echecs, pour ralentir un script qui essaierait des mots de passe en
# boucle sans genes les gens qui se trompent une ou deux fois.
# ---------------------------------------------------------------
RATE_LOCK = threading.Lock()


RATE_TENTATIVES = {}  # cle ("login"/"register"/..., ip_ou_username) -> {"echecs": int, "bloque_jusqua": float}


RATE_MAX_ECHECS = 5


RATE_FENETRE_SECONDES = 15 * 60


RATE_BLOCAGE_SECONDES = 5 * 60


def _client_ip(request: Request) -> str:
    # Confiance minimale : en environnement local/LAN il n'y a pas toujours de proxy devant
    # NyvoraStock, donc on se base sur l'adresse socket directe plutot que sur des en-tetes
    # (X-Forwarded-For, etc.) qui peuvent etre falsifies par n'importe quel client.
    return request.client.host if request.client else "inconnu"


def verifier_limite_tentatives(bucket: str, request: Request, identifiant: str = ""):
    """A appeler EN DEBUT d'un endpoint sensible (avant de verifier le mot de passe).
    Leve une 429 si trop de tentatives ont echoue recemment pour cette IP ou cet
    identifiant. Ne fait rien si tout est sous le seuil."""
    ip = _client_ip(request)
    maintenant = time.time()
    with RATE_LOCK:
        for cle in (f"{bucket}:ip:{ip}", f"{bucket}:id:{identifiant.lower()}" if identifiant else None):
            if not cle:
                continue
            etat = RATE_TENTATIVES.get(cle)
            if etat and etat["bloque_jusqua"] > maintenant:
                attente = int(etat["bloque_jusqua"] - maintenant) + 1
                raise HTTPException(
                    429,
                    f"Trop de tentatives. Réessayez dans {attente // 60 + 1} minute(s).",
                )


def enregistrer_echec_tentative(bucket: str, request: Request, identifiant: str = ""):
    """A appeler quand une tentative sensible echoue (mauvais mot de passe, etc.)."""
    ip = _client_ip(request)
    maintenant = time.time()
    with RATE_LOCK:
        for cle in (f"{bucket}:ip:{ip}", f"{bucket}:id:{identifiant.lower()}" if identifiant else None):
            if not cle:
                continue
            etat = RATE_TENTATIVES.setdefault(cle, {"echecs": 0, "premiere": maintenant, "bloque_jusqua": 0})
            if maintenant - etat["premiere"] > RATE_FENETRE_SECONDES:
                etat.update(echecs=0, premiere=maintenant, bloque_jusqua=0)
            etat["echecs"] += 1
            if etat["echecs"] >= RATE_MAX_ECHECS:
                etat["bloque_jusqua"] = maintenant + RATE_BLOCAGE_SECONDES
                etat["echecs"] = 0
                etat["premiere"] = maintenant


def reinitialiser_tentatives(bucket: str, request: Request, identifiant: str = ""):
    """A appeler quand une tentative sensible reussit, pour oublier les echecs precedents."""
    ip = _client_ip(request)
    with RATE_LOCK:
        RATE_TENTATIVES.pop(f"{bucket}:ip:{ip}", None)
        if identifiant:
            RATE_TENTATIVES.pop(f"{bucket}:id:{identifiant.lower()}", None)


def valider_mot_de_passe(pwd: str):
    """Regle de robustesse centralisee pour tous les mots de passe crees/changes dans
    l'application (compte, inscription, mot de passe oublie, changement de mot de passe)."""
    if not pwd or len(pwd) < 8:
        raise HTTPException(400, "Le mot de passe doit faire au moins 8 caractères.")
    if pwd.strip().lower() in ("password", "12345678", "azertyuiop", "motdepasse", "admin123"):
        raise HTTPException(400, "Ce mot de passe est trop courant, choisissez-en un autre.")


_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def valider_email(email: str) -> str:
    email = (email or "").strip()
    if not email or not _EMAIL_RE.match(email):
        raise HTTPException(400, "Adresse email invalide.")
    return email


def aucun_autre_administrateur(comptes: list, username: str) -> bool:
    """Vrai s'il n'existe AUCUN compte Administrateur autre que 'username' (poste
    unique / compte admin seul). Dans ce cas, exiger une validation admin pour un
    changement de mot de passe bloquerait definitivement l'acces : personne d'autre
    ne pourrait jamais se connecter pour l'approuver."""
    return not any(c["role"] == "Administrateur" and c["username"].lower() != username.lower() for c in comptes)


# ---------------------------------------------------------------
# CODES DE VERIFICATION PAR EMAIL (creation de compte / mot de passe oublie)
# ---------------------------------------------------------------
# Stockage en memoire uniquement, comme les sessions : un code perdu au
# redemarrage du serveur oblige juste l'utilisateur a recommencer sa demande,
# ce qui est acceptable (et evite de stocker des secrets temporaires en base).
EMAIL_CODES_LOCK = threading.Lock()


EMAIL_CODES = {}  # cle "bucket:identifiant" -> {"code","expire","tentatives", ...donnees en attente}


CODE_DUREE_SECONDES = 10 * 60


CODE_MAX_TENTATIVES = 5


def _generer_code_verification() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def _stocker_code(bucket: str, identifiant: str, code: str, donnees: dict):
    with EMAIL_CODES_LOCK:
        EMAIL_CODES[f"{bucket}:{identifiant.lower()}"] = {
            "code": code, **donnees, "expire": time.time() + CODE_DUREE_SECONDES, "tentatives": 0,
        }


def _verifier_code(bucket: str, identifiant: str, code: str) -> dict:
    """Verifie un code saisi par l'utilisateur. Leve une HTTPException si le code est
    absent/expire/incorrect/trop de tentatives ; retourne les donnees stockees et
    consomme l'entree (a usage unique) en cas de succes."""
    cle = f"{bucket}:{identifiant.lower()}"
    with EMAIL_CODES_LOCK:
        entree = EMAIL_CODES.get(cle)
        if not entree or entree["expire"] < time.time():
            EMAIL_CODES.pop(cle, None)
            raise HTTPException(400, "Code expiré ou introuvable. Recommence la demande depuis le début.")
        if entree["tentatives"] >= CODE_MAX_TENTATIVES:
            EMAIL_CODES.pop(cle, None)
            raise HTTPException(429, "Trop de tentatives. Recommence la demande depuis le début.")
        if (code or "").strip() != entree["code"]:
            entree["tentatives"] += 1
            raise HTTPException(400, "Code incorrect.")
        EMAIL_CODES.pop(cle, None)
        return entree


# Enums (memes valeurs que GS:: cote C++)
NIVEAU = {1: "RUPTURE", 2: "STOCK_FAIBLE", 3: "STOCK_CRITIQUE", 4: "SURSTOCKAGE", 5: "REAPPROVISIONNEMENT"}


NIVEAU_INV = {v: k for k, v in NIVEAU.items()}


STATUT_ALERTE = {1: "ACTIVE", 2: "RESOLUE"}


STATUT_ALERTE_INV = {v: k for k, v in STATUT_ALERTE.items()}


TYPE_MVT = {1: "ENTREE", 2: "SORTIE"}


TYPE_MVT_INV = {v: k for k, v in TYPE_MVT.items()}


def now_str() -> str:
    return datetime.now().strftime("%d/%m/%Y %H:%M:%S")


ID_LOCAL_BASE = 900_000_000  # voir SYNCHRONISATION HORS-LIGNE : plage d'id "provisoires"


                              # attribuee par un Poste Client qui cree un enregistrement
                              # pendant qu'il ne peut pas joindre le Poste Serveur, pour ne
                              # jamais entrer en collision avec un id "definitif" attribue
                              # par le Serveur (une petite entreprise n'atteindra jamais
                              # 900 millions de produits/fournisseurs).


def next_id(rows: List[dict]) -> int:
    if config.MODE == "client_local" and _hors_ligne_en_cours.get():
        candidats = [r["id"] for r in rows if r["id"] >= ID_LOCAL_BASE]
        return max(candidats, default=ID_LOCAL_BASE) + 1
    return (max([r["id"] for r in rows], default=0)) + 1


# ContextVar (et non simple variable globale) : chaque requete HTTP traitee en
# parallele a son propre etat "suis-je en train d'ecrire en secours local ?",
# sans que deux requetes simultanees ne se marchent dessus.
_hors_ligne_en_cours: contextvars.ContextVar = contextvars.ContextVar("hors_ligne_en_cours", default=False)


# ---------------------------------------------------------------
# PRODUITS
# ---------------------------------------------------------------
def charger_produits() -> List[dict]:
    return db.charger_produits()


def sauvegarder_produits(rows: List[dict]):
    db.sauvegarder_produits(rows)


# ---------------------------------------------------------------
# CATEGORIES
# ---------------------------------------------------------------
def charger_categories() -> List[dict]:
    return db.charger_categories()


def sauvegarder_categories(rows: List[dict]):
    db.sauvegarder_categories(rows)


# ---------------------------------------------------------------
# FOURNISSEURS (format : FOURNISSEUR|id|nom|tel|email|adresse|ville
#               puis PRODUIT|nom|quantite|prixUnitaire pour chaque produit fourni)
# Compatible avec l'ancien format plat "id|nom|tel|email|adresse|ville" (sans catalogue).
# ---------------------------------------------------------------
def charger_fournisseurs() -> List[dict]:
    return db.charger_fournisseurs()


def sauvegarder_fournisseurs(rows: List[dict]):
    db.sauvegarder_fournisseurs(rows)


# ---------------------------------------------------------------
# MOUVEMENTS
# ---------------------------------------------------------------
def charger_mouvements() -> List[dict]:
    return db.charger_mouvements()


def ajouter_mouvement(m: dict):
    db.ajouter_mouvement(m)


# ---------------------------------------------------------------
# ALERTES
# ---------------------------------------------------------------
def charger_alertes() -> List[dict]:
    return db.charger_alertes()


def sauvegarder_alertes(rows: List[dict]):
    db.sauvegarder_alertes(rows)


def niveau_produit(p: dict) -> Optional[str]:
    if p["quantite"] <= 0:
        return "RUPTURE"
    if p["quantite"] <= p["quantiteMin"] * 0.5:
        return "STOCK_CRITIQUE"
    if p["quantite"] <= p["quantiteMin"]:
        return "STOCK_FAIBLE"
    if p["quantite"] >= p["quantiteMax"]:
        return "SURSTOCKAGE"
    return None


def verifier_surstockage(quantite_actuelle: int, quantite_max: int, nouvelle_quantite: int):
    """Renvoie un message d'erreur si nouvelle_quantite depasse quantite_max (sinon None)."""
    if quantite_max and nouvelle_quantite > quantite_max:
        marge = max(quantite_max - quantite_actuelle, 0)
        return (f"Cette opération ferait passer le stock à {nouvelle_quantite} unité(s), "
                f"au-dessus du maximum autorisé ({quantite_max}). "
                f"Vous pouvez encore ajouter jusqu'à {marge} unité(s) sans dépasser ce seuil, "
                f"ou confirmer quand même pour forcer le surstockage.")
    return None


def verifier_prix_incoherent(prix_achat: float, prix_vente: float):
    """Renvoie un message d'erreur si le prix de vente est inferieur au prix d'achat (sinon None)."""
    if prix_vente < prix_achat:
        perte = prix_achat - prix_vente
        return (f"Le prix de vente ({fcfa(prix_vente)}) est inférieur au prix d'achat "
                f"({fcfa(prix_achat)}). Vous perdriez {fcfa(perte)} par unité vendue. "
                f"Vous pouvez confirmer quand même si c'est volontaire (ex. déstockage, promotion).")
    return None


def normaliser_nom(nom: str) -> str:
    """Normalise un nom pour la comparaison de doublons : insensible a la casse, aux espaces
    (y compris multiples/en trop), et aux accents (Pàchi Sarl == PACHI SARL == pachi sarl)."""
    sans_accents = unicodedata.normalize("NFKD", nom or "").encode("ascii", "ignore").decode("ascii")
    return " ".join(sans_accents.strip().lower().split())


def verifier_doublon_produit(rows: List[dict], nom: str, exclure_id: Optional[int] = None) -> Optional[str]:
    """Renvoie un message d'erreur si un autre produit porte deja ce nom (comparaison insensible
    a la casse, aux espaces et aux accents), sinon None. Utilise a la creation et a la modification d'un produit."""
    nom_norm = normaliser_nom(nom)
    if not nom_norm:
        return None
    for r in rows:
        if exclure_id is not None and r["id"] == exclure_id:
            continue
        if normaliser_nom(r["nom"]) == nom_norm:
            return (f"Impossible d'enregistrer ce produit : le nom \u00ab {nom.strip()} \u00bb est deja "
                    f"attribue au produit #{r['id']} ({r['categorie']}). Veuillez saisir un nom unique, "
                    f"ou ouvrir la fiche #{r['id']} si vous souhaitez la modifier.")
    return None


def verifier_doublon_fournisseur(rows: List[dict], nom: str, exclure_id: Optional[int] = None) -> Optional[str]:
    """Meme logique que verifier_doublon_produit, appliquee aux fournisseurs."""
    nom_norm = normaliser_nom(nom)
    if not nom_norm:
        return None
    for r in rows:
        if exclure_id is not None and r["id"] == exclure_id:
            continue
        if normaliser_nom(r["nom"]) == nom_norm:
            return (f"Ce fournisseur existe déjà : « {r['nom']} » est déjà enregistré (#{r['id']}). "
                    f"Veuillez saisir un nom différent, ou ouvrir la fiche #{r['id']} si vous souhaitez la modifier.")
    return None


def verifier_doublon_categorie(rows: List[dict], nom: str, exclure_id: Optional[int] = None) -> Optional[str]:
    """Meme logique que verifier_doublon_produit, appliquee aux categories."""
    nom_norm = normaliser_nom(nom)
    if not nom_norm:
        return None
    for r in rows:
        if exclure_id is not None and r["id"] == exclure_id:
            continue
        if normaliser_nom(r["nom"]) == nom_norm:
            return (f"Cette catégorie existe déjà : « {r['nom']} » est déjà enregistrée (#{r['id']}). "
                    f"Veuillez saisir un nom différent, ou ouvrir la fiche #{r['id']} si vous souhaitez la modifier.")
    return None


def resoudre_alertes_produit(produit_id: int):
    """Marque comme resolues toutes les alertes actives d'un produit (utilise a la suppression du produit).
    PERFORMANCE : requete SQL ciblee (UPDATE ... WHERE), plus de rechargement/reecriture
    de la table entiere des alertes (voir db.resoudre_alertes_produit_db)."""
    db.resoudre_alertes_produit_db(produit_id)


def verifier_seuils_incoherents(quantite_min: int, quantite_max: int) -> Optional[str]:
    """Renvoie un message d'erreur si le seuil minimum depasse le seuil maximum
    (configuration incoherente qui rend les alertes de stock inutilisables)."""
    if quantite_max and quantite_min > quantite_max:
        return (f"Le seuil minimum ({quantite_min}) ne peut pas être supérieur au seuil "
                f"maximum ({quantite_max}). Corrigez l'un des deux seuils.")
    return None


def creer_alerte_si_necessaire(p: dict):
    """PERFORMANCE : ne charge que les alertes DE CE PRODUIT (requete indexee sur
    produitId), et n'ecrit que les lignes reellement concernees (UPDATE/INSERT
    cibles), au lieu de charger/reecrire toute la table d'alertes a chaque
    creation, modification ou mouvement de stock sur un produit."""
    niveau = niveau_produit(p)
    alertes_produit = db.charger_alertes_produit(p["id"])
    if niveau is None:
        # Le produit est revenu a un niveau normal : on resout les alertes actives restantes
        resoudre_alertes_produit(p["id"])
        return
    deja_active = any(a for a in alertes_produit if a["statut"] == "ACTIVE" and a["niveau"] == niveau)
    if deja_active:
        return
    db.resoudre_alertes_produit_db(p["id"])
    messages = {
        "RUPTURE": "Rupture de stock",
        "STOCK_CRITIQUE": f"Stock critique : {p['quantite']} unite(s) (seuil min: {p['quantiteMin']})",
        "STOCK_FAIBLE": f"Stock faible : {p['quantite']} unite(s) (seuil min: {p['quantiteMin']})",
        "SURSTOCKAGE": f"Surstockage : {p['quantite']} unite(s) (max: {p['quantiteMax']})",
    }
    messages_en = {
        "RUPTURE": "Out of stock",
        "STOCK_CRITIQUE": f"Critical stock: {p['quantite']} unit(s) (min threshold: {p['quantiteMin']})",
        "STOCK_FAIBLE": f"Low stock: {p['quantite']} unit(s) (min threshold: {p['quantiteMin']})",
        "SURSTOCKAGE": f"Overstock: {p['quantite']} unit(s) (max: {p['quantiteMax']})",
    }
    db.inserer_alerte({
        "id": db.prochain_id_alerte(), "dateHeure": now_str(), "niveau": niveau,
        "produitId": p["id"], "produitNom": p["nom"], "message": messages[niveau], "statut": "ACTIVE",
        "messageEn": messages_en[niveau],
    })
    icones = {"RUPTURE": "rupture", "STOCK_CRITIQUE": "critique", "STOCK_FAIBLE": "faible", "SURSTOCKAGE": "surstock"}
    creer_notification("INVENTAIRE", icones[niveau], f"{messages[niveau]} — {p['nom']}",
                        f"{p['nom']} : {p['quantite']} unité(s) en stock (seuil min {p['quantiteMin']}, max {p['quantiteMax']}).",
                        lien=f"produits:{p['id']}",
                        titre_en=f"{messages_en[niveau]} — {p['nom']}",
                        message_en=f"{p['nom']}: {p['quantite']} unit(s) in stock (min threshold {p['quantiteMin']}, max {p['quantiteMax']}).")
    if niveau in ("RUPTURE", "STOCK_CRITIQUE"):
        from app.services.emailing import notifier_alerte_stock  # import differe : emailing depend de core
        notifier_alerte_stock(p, niveau)


# ---------------------------------------------------------------
# NOTIFICATIONS  (centre de notifications, format :
#   id|dateHeure|categorie|type|titre|message|lu|lien)
# ---------------------------------------------------------------
CATEGORIES_NOTIF = {"INVENTAIRE", "VENTE", "ACHAT", "CLIENT", "FOURNISSEUR", "SYSTEME", "SYNCHRONISATION"}


def charger_notifications() -> List[dict]:
    return db.charger_notifications()


def sauvegarder_notifications(rows: List[dict]):
    db.sauvegarder_notifications(rows)


def creer_notification(categorie: str, type_: str, titre: str, message: str, lien: str = "",
                        titre_en: str = None, message_en: str = None):
    """Cree une notification persistante. Categorie doit etre l'une de CATEGORIES_NOTIF.
    titre_en/message_en : equivalents anglais, stockes en base des la creation
    (voir db._migrer_colonnes_notifications_en) puisqu'une notification contient
    des donnees variables (nom de produit, de client, montant...) qui ne peuvent
    pas etre traduites plus tard par un simple dictionnaire cote client -- si
    non fournis, on retombe sur le texte francais (mieux que rien).
    PERFORMANCE : INSERT cible (voir db.inserer_notification), pas de reecriture de
    toute la table -- cette fonction est appelee tres souvent en arriere-plan
    (alertes de stock, demandes de compte, sauvegardes, analyses IA...) et la
    table de notifications n'est jamais purgee, donc ne fait que grossir."""
    with LOCK, db.transaction():
        row = {
            "id": db.prochain_id_notification(), "dateHeure": now_str(), "categorie": categorie, "type": type_,
            "titre": titre, "message": message, "lu": False, "lien": lien,
            "titreEn": titre_en or titre, "messageEn": message_en or message,
        }
        db.inserer_notification(row)
        return row


# ---------------------------------------------------------------
# CLIENTS  (format : CLIENT|nom|type puis PRODUIT|nom|quantite|montant|montantPaye|dateHeure)
# ---------------------------------------------------------------
def charger_clients() -> List[dict]:
    return db.charger_clients()


def sauvegarder_clients(rows: List[dict]):
    db.sauvegarder_clients(rows)


_current_actor = {"name": "système"}  # mis a jour par le middleware d'authentification a chaque requete


def journaliser(action: str, details: str):
    db.journaliser_db(now_str(), _current_actor['name'], action, details)


def charger_journal() -> List[dict]:
    return db.charger_journal()


# ---------------------------------------------------------------
# COMPTES UTILISATEURS (authentification)
# Format : id|username|salt|hash|role|dateCreation
# ---------------------------------------------------------------
def hash_password(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000).hex()


def verify_password(password: str, salt: str, hash_attendu: str) -> bool:
    return hmac_compare(hash_password(password, salt), hash_attendu)


def hmac_compare(a: str, b: str) -> bool:
    return secrets.compare_digest(a, b)


def charger_comptes() -> List[dict]:
    return db.charger_comptes()


def sauvegarder_comptes(rows: List[dict]):
    db.sauvegarder_comptes(rows)


# ---------------------------------------------------------------
# DEMANDES EN ATTENTE (inscription / mot de passe oublié)
# Une inscription ou une réinitialisation de mot de passe ne prend effet
# qu'après validation par un administrateur (bouton "Approuver" dans
# Gestion des comptes -> onglet Demandes).
# Format : id|type|username|salt|hash|role|statut|dateCreation|dateTraitement|traitePar
# type   : INSCRIPTION | MOT_DE_PASSE
# statut : EN_ATTENTE | APPROUVEE | REJETEE
# ---------------------------------------------------------------
def charger_demandes() -> List[dict]:
    return db.charger_demandes()


def sauvegarder_demandes(rows: List[dict]):
    db.sauvegarder_demandes(rows)


def creer_session(username: str, role: str) -> str:
    token = secrets.token_hex(24)
    SESSIONS[token] = {"username": username, "role": role, "expires": time.time() + SESSION_DUREE_SECONDES}
    return token


def session_valide(token: str):
    s = SESSIONS.get(token)
    if not s:
        return None
    if s["expires"] < time.time():
        SESSIONS.pop(token, None)
        return None
    return s


# ---------------------------------------------------------------
# Seed initial (si le dossier data/ est vide) pour demarrer avec des donnees d'exemple
# ---------------------------------------------------------------
def seed_if_empty():
    # Version "vierge" pour nouveau client : aucune donnee de demonstration
    # n'est creee automatiquement (pas de produits/categories/fournisseurs
    # d'exemple). Seul le compte admin par defaut est cree, voir
    # seed_compte_admin_si_absent() ci-dessous. Le systeme demarre 100% vide,
    # pret a etre rempli par le client lui-meme.
    return


def seed_compte_admin_si_absent():
    if db.comptes_existent():
        return
    salt = secrets.token_hex(16)
    admin = {
        "id": 1, "username": "admin", "salt": salt,
        "hash": hash_password("admin123", salt),
        "role": "Administrateur", "dateCreation": now_str(),
    }
    sauvegarder_comptes([admin])
    print("\n  ATTENTION : compte par defaut cree -> identifiant 'admin' / mot de passe 'admin123'")
    print("  Pense a changer ce mot de passe des le premier lancement (menu Gestion des comptes).\n")


seed_if_empty()


seed_compte_admin_si_absent()


def construire_table_document(kind: str, lignes_calc: List[dict]):
    """Construit (colonnes_pdf, rows_pdf) pour le PDF a partir de la configuration
    de colonnes choisie par l'utilisateur pour ce type de document : ne garde que
    les colonnes visibles, dans l'ordre choisi, avec les libelles personnalises."""
    config = charger_colonnes_documents().get(kind) or COLONNES_DOCUMENTS_DEFAUT[kind]
    colonnes_visibles = [c for c in config if c.get("visible", True)]
    if not colonnes_visibles:
        # Garde-fou : un tableau sans aucune colonne visible n'a pas de sens,
        # on retombe alors sur au moins "Designation" et "Quantite".
        colonnes_visibles = [c for c in COLONNES_DOCUMENTS_DEFAUT[kind] if c["key"] in ("designation", "quantite")]
    colonnes = [c["label"] for c in colonnes_visibles]
    rows = []
    for i, l in enumerate(lignes_calc):
        valeurs = {
            "numero": str(i + 1),
            "designation": l["designation"],
            "quantite": _fmt_qte(l["quantite"]),
            "prixUnitaire": fcfa(l["prixUnitaire"]),
            "prixTotal": fcfa(l["total"]),
        }
        rows.append([valeurs.get(c["key"], "") for c in colonnes_visibles])
    return colonnes, rows


def charger_config_entreprise() -> dict:
    raw = db.kv_get_text("config_entreprise")
    if raw is None:
        return dict(CONFIG_ENTREPRISE_DEFAUT)
    try:
        data = json.loads(raw)
        merged = dict(CONFIG_ENTREPRISE_DEFAUT)
        merged.update(data)
        return merged
    except Exception:
        return dict(CONFIG_ENTREPRISE_DEFAUT)


# Routes accessibles sans etre connecte (mais qui exigent quand meme une
# licence active, sauf les 2 routes de licence elles-memes -- voir plus bas).
PUBLIC_PATHS = {
    "/", "/api/health", "/api/auth/login", "/api/auth/connexion-internet", "/api/licence/postes/activer",
    "/api/auth/register/envoyer-code", "/api/auth/register/confirmer",
    "/api/auth/forgot-password/envoyer-code", "/api/auth/forgot-password/confirmer",
    "/api/licence/etat", "/api/licence/activer", "/api/licence/empreinte",
}


# Routes accessibles meme si la licence est absente/expiree : uniquement ce qui
# est necessaire pour afficher l'ecran d'activation et activer une nouvelle cle.
# Tout le reste de l'API (y compris /api/auth/login) reste bloque tant que la
# licence n'est pas active, exactement comme une application qui exige une
# activation avant de pouvoir etre utilisee.
# /api/licence/empreinte est incluse ici : le client doit pouvoir voir et
# transmettre l'empreinte de sa machine AVANT meme d'avoir une licence active,
# puisque c'est justement cette empreinte qui sert a fabriquer sa cle.
LICENCE_EXEMPTES = {"/", "/api/health", "/api/licence/etat", "/api/licence/activer", "/api/licence/empreinte",
                    "/api/licence/postes/activer"}


def current_user(request: Request) -> dict:
    return getattr(request.state, "user", {"username": "?", "role": ""})


def require_admin(request: Request) -> dict:
    u = current_user(request)
    if u.get("role") != "Administrateur":
        raise HTTPException(403, "Reserve aux administrateurs.")
    return u


# jeton emis par CE poste pendant qu'il etait hors-ligne -> jeton obtenu du
# Serveur distant une fois la reconnexion possible (traduction transparente,
# le frontend ne voit jamais la difference).
_JETONS_LOCAUX_VERS_DISTANTS: Dict[str, str] = {}


# Clients CREES pendant la session hors-ligne en cours : seuls ceux-la
# peuvent etre modifies/complete a nouveau hors-ligne en toute confiance (voir
# note sur l'absence d'id stable pour "clients" plus haut).
_CLIENTS_CREES_HORS_LIGNE: set = set()


# Demande de validation de reconnexion actuellement en attente d'une decision
# de l'administrateur du Poste Serveur (voir section "VALIDATION DE
# RECONNEXION" plus bas) : {"id": <pk cote Serveur> ou None, "statut": ...}.
# "statut" vaut None (rien en cours), "en_attente" (decision pas encore
# prise) ou "acceptee" (Acceptee par un administrateur mais le rejeu de la
# file d'attente n'est pas encore CONFIRME termine -- voir
# _rejouer_apres_acceptation). Gardee en memoire pour un acces rapide, MAIS
# le cas "acceptee" est aussi persiste dans kv_store (voir
# _CLE_KV_ACCEPTEE_A_REJOUER juste en dessous) : perdre le seul souvenir en
# RAM d'un rejeu Accepte-mais-pas-fini (ex: redemarrage du Poste Client
# avant la fin) ferait sinon reapparaitre exactement le meme genre de
# doublon que celui corrige a la section 9 de SYNCHRONISATION_HORS_LIGNE.md,
# puisque ce Poste Client redeposerait a tort une demande de validation
# toute neuve pour des modifications deja autorisees.
_DEMANDE_VALIDATION_LOCALE: Dict[str, object] = {"id": None, "statut": None}


class LigneDocumentIn(BaseModel):
    designation: str
    quantite: float = 1
    prixUnitaire: float = 0

    @field_validator("designation")
    @classmethod
    def designation_non_vide(cls, v):
        if not v or not v.strip():
            raise ValueError("La désignation d'une ligne est requise.")
        return v

    @field_validator("quantite")
    @classmethod
    def quantite_positive(cls, v):
        if v <= 0:
            raise ValueError("La quantité d'une ligne doit être supérieure à zéro.")
        return v

    @field_validator("prixUnitaire")
    @classmethod
    def prix_non_negatif(cls, v):
        if v < 0:
            raise ValueError("Le prix unitaire ne peut pas être négatif.")
        return v


class DocumentIn(BaseModel):
    # Ancien format (conserve comme repli minimal si aucune ligne n'est fournie)
    produitId: Optional[int] = None
    quantite: int = 1
    clientNom: str = "Client comptoir"
    # Nouveau format : plusieurs lignes, articles hors catalogue acceptes
    lignes: List[LigneDocumentIn] = []
    clientAdresse: str = ""
    dateEmission: str = ""
    dureeGarantie: str = ""
    clientSiege: str = ""
    clientBoitePostale: str = ""
    clientRccm: str = ""
    clientNiu: str = ""
    clientContribuable: str = ""
    clientTelephone: str = ""
    clientEmail: str = ""
    clientWeb: str = ""
    detailTvaIr: bool = False


F_EMAIL_KEY = DATA_DIR / ".email_key"


def _cle_chiffrement() -> bytes:
    if F_EMAIL_KEY.exists():
        return F_EMAIL_KEY.read_bytes()
    key = Fernet.generate_key()
    F_EMAIL_KEY.write_bytes(key)
    try:
        os.chmod(F_EMAIL_KEY, 0o600)
    except Exception:
        pass
    return key


def _dechiffrer(token: str) -> str:
    if not token:
        return ""
    try:
        return Fernet(_cle_chiffrement()).decrypt(token.encode("ascii")).decode("utf-8")
    except Exception:
        return ""


# ---------------------------------------------------------------
# ENVOI EN ARRIERE-PLAN (PERFORMANCE)
# ---------------------------------------------------------------
# Avant ce correctif, un email declenche par un evenement metier (nouveau client,
# nouvel achat, nouveau fournisseur, alerte de stock...) etait envoye de facon
# SYNCHRONE, alors que le verrou global LOCK etait deja tenu (cycle habituel
# "with LOCK, db.transaction():" de chaque route). Un envoi SMTP reel (connexion +
# authentification + transmission vers Gmail) prend facilement 1 a 5 secondes, parfois
# davantage en cas de latence reseau. Pendant tout ce temps, LOCK etant tenu, TOUTE
# l'application restait bloquee (tout utilisateur, toute autre requete) : c'est la
# cause principale de la lenteur ressentie a l'envoi d'un email.
#
# Solution : les envois "evenementiels" (best effort, cf. envoyer_email_evenement)
# partent desormais sur un pool de threads d'arriere-plan via cette file, EN DEHORS
# de tout verrou. La requete HTTP d'origine (creation client, achat, etc.) repond donc
# immediatement, sans attendre l'aller-retour reseau vers le serveur SMTP.
_EMAIL_QUEUE: "queue.Queue" = queue.Queue()


def generer_rapport_excel(frequence: str, inclure_produits: bool, inclure_clients: bool,
                           inclure_mouvements: bool, periode_terminee: bool = False) -> tuple:
    """Construit le classeur .xlsx du rapport periodique. Renvoie (octets, nom_fichier,
    libelle_periode, compteurs) ou compteurs sert a composer le corps du mail."""
    depuis, jusqu_a, libelle_periode = _bornes_periode(frequence, periode_terminee)
    genere_le = f"Généré le {now_str()}"
    compteurs = {}

    # Couleur d'en-tête de tableau : reprise de la configuration Entreprise &
    # documents (la meme que sur les factures/proformas), pas une couleur fixe --
    # chargee une seule fois pour tout le classeur.
    cfg = charger_config_entreprise()
    couleur_entete = cfg.get("couleurTableEntete") or COULEUR_ENTETE_XLSX_DEFAUT
    couleur_entete_texte = cfg.get("couleurTableTexte") or COULEUR_ENTETE_TEXTE_XLSX_DEFAUT

    def _feuille(*args, **kwargs):
        kwargs.setdefault("couleur_entete_fond", couleur_entete)
        kwargs.setdefault("couleur_entete_texte", couleur_entete_texte)
        return _feuille_excel(*args, **kwargs)

    wb = Workbook()
    wb.remove(wb.active)  # feuille par defaut vide, une feuille dediee est creee par section

    if inclure_produits:
        produits = db.charger_produits()
        statuts = {"RUPTURE": "Rupture", "STOCK_CRITIQUE": "Stock critique", "STOCK_FAIBLE": "Stock faible",
                   "SURSTOCKAGE": "Surstockage", None: "Normal"}
        headers = ["Nom", "Catégorie", "Quantité", "Seuil min", "Stock max",
                   "Prix achat", "Prix vente", "Valeur stock (achat)", "Statut", "Fournisseur"]
        rows = [[p["nom"], p["categorie"], p["quantite"], p["quantiteMin"], p["quantiteMax"],
                 p["prixAchat"], p["prixVente"], p["prixAchat"] * p["quantite"], statuts[niveau_produit(p)], p["fournisseur"]]
                for p in produits]
        valeur_totale = sum(p["prixAchat"] * p["quantite"] for p in produits)
        compteurs["ruptures"] = sum(1 for p in produits if niveau_produit(p) == "RUPTURE")
        compteurs["stock_faible"] = sum(1 for p in produits if niveau_produit(p) in ("STOCK_CRITIQUE", "STOCK_FAIBLE"))
        _feuille(wb, "Produits", "Produits en stock — NyvoraStock",
                 f"{genere_le}  •  {len(produits)} produit(s)  •  Valeur totale du stock : {valeur_totale:,.0f} FCFA".replace(",", " "),
                 headers, rows, colonnes_montant=[5, 6, 7],
                 ligne_total=["TOTAL", "", sum(p["quantite"] for p in produits), "", "", "", "", valeur_totale, "", ""] if produits else None)
        compteurs["produits"] = len(produits)
        compteurs["valeur_stock"] = valeur_totale

    if inclure_clients:
        clients = db.charger_clients()
        headers = ["Nom", "Type", "Téléphone", "Email", "Total dû", "Total payé", "Reste à payer", "Statut"]
        rows = []
        for cl in clients:
            total = sum(p["montant"] for p in cl.get("produits", []))
            paye = sum(p["montantPaye"] for p in cl.get("produits", []))
            reste = max(total - paye, 0)
            rows.append([cl["nom"], cl["type"], cl.get("telephone", ""), cl.get("email", ""),
                         total, paye, reste, "Soldé" if reste <= 0 else "Reste à payer"])
        reste_total = sum(r[6] for r in rows)
        _feuille(wb, "Clients", "Clients — NyvoraStock",
                 f"{genere_le}  •  {len(clients)} client(s)  •  Reste à encaisser : {reste_total:,.0f} FCFA".replace(",", " "),
                 headers, rows, colonnes_montant=[4, 5, 6],
                 ligne_total=["TOTAL", "", "", "", sum(r[4] for r in rows), sum(r[5] for r in rows), reste_total, ""] if rows else None)
        compteurs["clients"] = len(clients)
        compteurs["reste_clients"] = reste_total

    if inclure_mouvements:
        produits_par_id = {p["id"]: p for p in db.charger_produits()}
        periode = []
        for m in db.mouvements_periode(depuis.strftime("%Y-%m-%d"), jusqu_a.strftime("%Y-%m-%d")):
            date_mouvement = _parser_date_heure(m["dateHeure"])
            if date_mouvement is not None and depuis <= date_mouvement <= jusqu_a:
                periode.append((date_mouvement, m))
        periode.sort(key=lambda dm: dm[0], reverse=True)

        # Prix unitaires enregistres AU MOMENT du mouvement (prixAchatUnitaire /
        # prixVenteUnitaire). Les mouvements enregistres avant cette information
        # retombent sur le prix actuel du produit et sont signales "Prix estimé".
        NOTE_ESTIME = "Prix estimé (tarif actuel)"
        rows_entrees, rows_sorties = [], []
        qte_entree = qte_sortie = 0
        cout_total_entrees = valeur_totale_sorties = cout_achat_sorties = 0.0
        estimes_entrees = estimes_sorties = 0
        produits_concernes = set()
        for _, m in periode:
            p = produits_par_id.get(m["produitId"]) or {}
            categorie = p.get("categorie") or ""
            quantite = m["quantite"] or 0
            pa_enregistre, pv_enregistre = m.get("prixAchatUnitaire"), m.get("prixVenteUnitaire")
            produits_concernes.add(m["produitId"])
            if m["type"] == "ENTREE":
                cout = m.get("coutTotal") or 0.0
                estime = not cout and pa_enregistre is None
                if not cout:
                    cout = (pa_enregistre if pa_enregistre is not None else (p.get("prixAchat") or 0.0)) * quantite
                estimes_entrees += estime
                qte_entree += quantite
                cout_total_entrees += cout
                rows_entrees.append([m["dateHeure"], m["produitNom"], categorie, quantite,
                                     cout / quantite if quantite else 0.0, cout,
                                     m.get("fournisseur") or "", m.get("utilisateur") or "", NOTE_ESTIME if estime else ""])
            elif m["type"] == "SORTIE":
                estime = pa_enregistre is None or pv_enregistre is None
                prix_vente = pv_enregistre if pv_enregistre is not None else (p.get("prixVente") or 0.0)
                prix_achat = pa_enregistre if pa_enregistre is not None else (p.get("prixAchat") or 0.0)
                valeur, cout = prix_vente * quantite, prix_achat * quantite
                estimes_sorties += estime
                qte_sortie += quantite
                valeur_totale_sorties += valeur
                cout_achat_sorties += cout
                rows_sorties.append([m["dateHeure"], m["produitNom"], categorie, quantite,
                                     prix_vente, valeur, cout, valeur - cout, m.get("motif") or "",
                                     m.get("fournisseur") or "", m.get("utilisateur") or "", NOTE_ESTIME if estime else ""])
        nb_entrees, nb_sorties = len(rows_entrees), len(rows_sorties)
        marge_brute = valeur_totale_sorties - cout_achat_sorties

        rows_resume = [
            ["Période couverte", libelle_periode],
            ["Entrées de stock (nombre de mouvements)", nb_entrees],
            ["Quantité totale entrée (unités)", qte_entree],
            ["Coût total des entrées (achats)", cout_total_entrees],
            ["Sorties de stock (nombre de mouvements)", nb_sorties],
            ["Quantité totale sortie (unités)", qte_sortie],
            ["Valeur des sorties (au prix de vente)", valeur_totale_sorties],
            ["Coût d'achat des marchandises sorties", cout_achat_sorties],
            ["Marge brute sur les sorties", marge_brute],
            ["Taux de marge sur les sorties", f"{marge_brute / valeur_totale_sorties * 100:.1f} %".replace(".", ",") if valeur_totale_sorties else "—"],
            ["Produits concernés par un mouvement", len(produits_concernes)],
        ]
        if estimes_entrees or estimes_sorties:
            rows_resume.append(["Mouvements valorisés au tarif actuel (prix d'origine non enregistré)",
                                estimes_entrees + estimes_sorties])
        _feuille(wb, "Résumé mouvements", f"Résumé des entrées / sorties de stock — {libelle_periode}",
                 genere_le, ["Indicateur", "Valeur"], rows_resume,
                 cellules_montant={(3, 1), (6, 1), (7, 1), (8, 1)}, largeurs=[58, 30])

        headers_entrees = ["Date / Heure", "Produit", "Catégorie", "Quantité entrée",
                           "Prix d'achat unitaire", "Coût total", "Fournisseur", "Utilisateur", "Remarque"]
        if not estimes_entrees:
            headers_entrees.pop()
            rows_entrees = [r[:-1] for r in rows_entrees]
        _feuille(wb, "Entrées de stock",
                 f"Entrées de stock (réapprovisionnements) — {libelle_periode}",
                 f"{genere_le}  •  {nb_entrees} entrée(s)  •  {qte_entree} unité(s)  •  Coût total : {cout_total_entrees:,.0f} FCFA".replace(",", " "),
                 headers_entrees, rows_entrees, colonnes_montant=[4, 5],
                 ligne_total=["TOTAL", "", "", qte_entree, "", cout_total_entrees] if rows_entrees else None)

        headers_sorties = ["Date / Heure", "Produit", "Catégorie", "Quantité sortie",
                           "Prix de vente unitaire", "Valeur (vente)", "Coût d'achat", "Marge brute", "Motif",
                           "Client / Destinataire", "Utilisateur", "Remarque"]
        if not estimes_sorties:
            headers_sorties.pop()
            rows_sorties = [r[:-1] for r in rows_sorties]
        _feuille(wb, "Sorties de stock",
                 f"Sorties de stock (ventes / retraits) — {libelle_periode}",
                 f"{genere_le}  •  {nb_sorties} sortie(s)  •  {qte_sortie} unité(s)  •  Valeur totale : {valeur_totale_sorties:,.0f} FCFA".replace(",", " "),
                 headers_sorties, rows_sorties, colonnes_montant=[4, 5, 6, 7],
                 ligne_total=["TOTAL", "", "", qte_sortie, "", valeur_totale_sorties, cout_achat_sorties, marge_brute] if rows_sorties else None)

        compteurs.update(entrees=nb_entrees, sorties=nb_sorties, qte_entree=qte_entree, qte_sortie=qte_sortie,
                         cout_entrees=cout_total_entrees, valeur_sorties=valeur_totale_sorties,
                         cout_sorties=cout_achat_sorties, marge=marge_brute)

    if len(wb.sheetnames) == 0:
        _feuille(wb, "Rapport", "Rapport NyvoraStock", genere_le, ["Information"],
                        [["Aucune section n'a été sélectionnée pour ce rapport."]])

    buf = BytesIO()
    wb.save(buf)
    octets = buf.getvalue()

    prefixe = {"quotidien": "journalier", "hebdomadaire": "hebdomadaire", "mensuel": "mensuel"}.get(frequence, frequence)
    horodatage = datetime.now().strftime("%Y%m%d_%H%M")
    nom_fichier = f"NyvoraStock_rapport_{prefixe}_{horodatage}.xlsx"
    return octets, nom_fichier, libelle_periode, compteurs


# ---- Fournisseurs ----
def produits_livres_par(fournisseur_nom: str) -> List[dict]:
    """Synchronise la fiche fournisseur avec la gestion de produit : renvoie, en le
    recalculant a chaque appel (donc toujours a jour), la liste des produits du module
    'Produits' dont le champ fournisseur correspond a ce fournisseur.

    Usage ponctuel (un seul fournisseur) : pour une LISTE de fournisseurs, preferer
    `_grouper_produits_par_fournisseur()` + un lookup, pour eviter de rebalayer toute
    la table produits une fois par fournisseur (voir list_fournisseurs())."""
    nom_norm = (fournisseur_nom or "").strip().lower()
    if not nom_norm:
        return []
    livres = []
    for p in charger_produits():
        if (p.get("fournisseur") or "").strip().lower() == nom_norm:
            livres.append({
                "produitId": p["id"], "nom": p["nom"], "categorie": p["categorie"],
                "quantite": p["quantite"], "prixAchat": p["prixAchat"], "prixVente": p["prixVente"],
            })
    return livres


def avec_produits_lies(row: dict) -> dict:
    """Ajoute a la fiche fournisseur le champ calcule 'produitsLies' (voir produits_livres_par)."""
    return {**row, "produitsLies": produits_livres_par(row["nom"])}


def _grouper_produits_par_fournisseur(produits: List[dict]) -> Dict[str, List[dict]]:
    """Regroupe tous les produits par nom de fournisseur normalise (minuscule, sans
    espaces superflus) en un seul passage. PERFORMANCE : utilise par list_fournisseurs()
    pour eviter de rebalayer toute la table produits une fois par fournisseur (ce qui,
    avec N fournisseurs et M produits, coutait N x M au lieu de N + M -- nettement
    plus lent des que le catalogue grossit)."""
    groupes: Dict[str, List[dict]] = {}
    for p in produits:
        nom_norm = (p.get("fournisseur") or "").strip().lower()
        if not nom_norm:
            continue
        groupes.setdefault(nom_norm, []).append({
            "produitId": p["id"], "nom": p["nom"], "categorie": p["categorie"],
            "quantite": p["quantite"], "prixAchat": p["prixAchat"], "prixVente": p["prixVente"],
        })
    return groupes


# ---- Documents commerciaux (PDF) ----
def _fmt_qte(q) -> str:
    q = float(q or 0)
    return str(int(q)) if q.is_integer() else f"{q:g}"


IA_MODELE_DEFAUT = "claude-sonnet-5"


IA_GEMINI_MODELE_DEFAUT = "gemini-3.5-flash"
