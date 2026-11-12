"""
NyvoraStock — Système de licence par clé (activation hors-ligne)
==================================================================
Permet de vendre NyvoraStock avec des licences à durée limitée (1 mois,
2 mois, 3 mois, 6 mois, 1 an, illimitée...), un peu comme une clé de
produit Windows/Office : le client saisit une clé une fois, l'application
la vérifie et calcule elle-même sa date d'expiration — aucune connexion
internet n'est nécessaire, ni côté client ni côté toi (l'éditeur).

Depuis cette version, une clé peut aussi être VERROUILLÉE À UNE MACHINE
PRÉCISE (voir "Verrouillage machine" plus bas) et ne peut plus jamais être
réutilisée une fois activée une première fois, même sur la même machine
et même après son expiration — voir "Anti-réutilisation" plus bas.

Comment ça marche (vue d'ensemble) :
-------------------------------------
1. Le client t'envoie l'"empreinte machine" affichée sur son écran
   d'activation (fonction `empreinte_machine()` ci-dessous) — par WhatsApp,
   email, etc.
2. Toi (l'éditeur) fabriques une clé avec `generer_licence.py` (outil séparé,
   à garder uniquement sur TA machine — voir plus bas), en y collant cette
   empreinte. La clé encode la durée choisie, l'empreinte machine, et une
   signature cryptographique (HMAC-SHA256), rien d'autre : elle ne
   "contient" pas de connexion à un serveur.
3. Tu donnes cette clé au client (par email, WhatsApp, sur la facture, etc.).
4. Le client la colle une seule fois dans l'écran d'activation de
   NyvoraStock. Le serveur (`server.py`, ce fichier) vérifie la signature
   avec le même secret, vérifie que l'empreinte encodée correspond bien à
   CETTE machine, vérifie que cette clé n'a encore jamais été activée nulle
   part, et si tout est valide, calcule la date d'expiration = date
   d'activation + durée de la clé, et l'enregistre dans la base
   (data/gestock.db).
5. A chaque requête, le serveur vérifie que la licence est toujours active.
   Si elle est expirée ou absente, l'accès à toute l'application est bloqué
   (sauf l'écran d'activation lui-même) jusqu'à ce qu'une nouvelle clé
   valide soit saisie. Une clé déjà utilisée (active, expirée, peu importe)
   est définitivement refusée si on tente de la ressaisir.

Verrouillage machine :
-----------------------
Une clé générée avec une empreinte (voir `generer_cle(..., empreinte=...)`)
ne peut être activée QUE sur la machine dont l'empreinte correspond. Si la
même clé est copiée sur une autre machine, l'activation est refusée : voir
`empreinte_machine()` (calcule l'empreinte de la machine locale, à partir
d'identifiants matériels stables) et le drapeau `FLAG_MACHINE_LIEE`.
Une clé générée SANS empreinte reste universelle (utile par ex. pour des
clés d'essai génériques que tu ne personnalises pas par client) — c'est un
choix que tu fais à chaque génération.

Anti-réutilisation :
----------------------
Chaque clé, une fois activée avec succès sur une machine, est enregistrée
(sous forme de hash, jamais en clair) dans le stockage local de CETTE
machine (`CLE_KV_UTILISEES`). Toute nouvelle tentative d'activer la même
clé sur cette même machine est refusée — y compris après expiration, ce qui
empêche de "relancer" indéfiniment une licence expirée en recollant la même
clé. Comme la clé est de toute façon verrouillée à cette machine (si tu as
choisi cette option), il n'y a pas besoin de serveur central pour empêcher
ce genre de réutilisation.

IMPORTANT — à lire avant de vendre le logiciel à un vrai client :
-------------------------------------------------------------------
- Le secret de signature sert à la fois à FABRIQUER et à VÉRIFIER les clés.
  Il n'est PAS écrit dans ce fichier : il est lu au moment de son
  utilisation par `secret_store`, depuis la variable d'environnement
  NYVORA_LICENCE_SECRET ou, à défaut, depuis `data/secrets.env` (fichier
  local, ignoré par git, jamais livré au client). Génère-en un avec :
      python -c "import secrets; print(secrets.token_hex(32))"
  puis installe-le avec `python outils_secrets.py init`.
- Rotation : mets l'ancien secret dans NYVORA_LICENCE_SECRET_PRECEDENT. Il
  restera accepté pour VÉRIFIER les clés déjà vendues, mais plus jamais pour
  en fabriquer de nouvelles ; retire-le une fois tous les clients migrés.
- Ce fichier (licence.py) est livré avec l'application (il est nécessaire
  pour VÉRIFIER une clé). Le secret doit donc être fourni au poste client
  d'une manière ou d'une autre au moment du build : sous forme compilée
  dans le .exe, il reste extractible par quelqu'un de très déterminé.
  C'est une protection "hors-ligne" classique (comme beaucoup de logiciels
  vendus avec un simple numéro de série) : elle empêche la copie et le
  partage occasionnels, mais elle n'est pas infaillible. Pour une
  protection plus forte, il faudrait une vérification en ligne auprès d'un
  serveur que tu contrôles — une évolution possible, mais plus complexe,
  qui n'est pas ce que ce module fait.
- Garde `generer_licence.py` uniquement sur ton propre poste. Il n'est
  jamais utilisé par server.py ni par launcher.py, donc il ne sera pas
  inclus dans le .exe construit avec PyInstaller (voir README.md) — mais
  ne l'ajoute pas non plus manuellement au zip que tu envoies au client.
"""

import base64
import hashlib
import hmac
import json
import math
import os
import platform
import re
import secrets as _secrets
import struct
import subprocess
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Callable, Optional

import db
import secret_store

# ---------------------------------------------------------------
# SECRET DE SIGNATURE — voir l'avertissement en tete de fichier.
#
# Le secret n'est PLUS ecrit dans ce fichier. Il est lu au moment ou on en a
# besoin (et non a l'import) via secret_store, qui regarde dans cet ordre :
#   1. la variable d'environnement NYVORA_LICENCE_SECRET
#   2. le fichier data/secrets.env  (ignore par git, jamais livre au client)
#
# Rotation : quand on change de secret, on met l'ancien dans
# NYVORA_LICENCE_SECRET_PRECEDENT. Il reste accepte pour VERIFIER les cles
# deja vendues, mais plus jamais pour en FABRIQUER de nouvelles. On peut le
# retirer une fois tous les clients migres.
# ---------------------------------------------------------------
NOM_SECRET = "NYVORA_LICENCE_SECRET"
NOM_SECRET_PRECEDENT = "NYVORA_LICENCE_SECRET_PRECEDENT"


def _secret_signature() -> bytes:
    """Secret courant, utilise pour FABRIQUER et pour verifier en priorite."""
    return secret_store.require_secret(
        NOM_SECRET,
        "Il signe et verifie les cles de licence.",
    ).encode("utf-8")


def _secrets_acceptes() -> list:
    """Secrets acceptes en VERIFICATION : le courant, puis l'ancien s'il est
    encore declare (periode de rotation)."""
    acceptes = [_secret_signature()]
    precedent = secret_store.get_secret(NOM_SECRET_PRECEDENT)
    if precedent:
        acceptes.append(precedent.encode("utf-8"))
    return acceptes


def secret_non_configure() -> bool:
    """True si aucun secret de signature n'est configure (ni variable
    d'environnement, ni fichier data/secrets.env). Dans cet etat, aucune cle
    ne peut etre fabriquee ni verifiee."""
    return secret_store.secret_absent(NOM_SECRET)


PREFIXE = "NYVR"
VERSION_FORMAT = 2   # v2 : ajoute l'empreinte machine dans le payload signe (v1 n'est plus accepte)
TAILLE_PAYLOAD = 12  # version(1) + flags(1) + jours(2) + empreinte(4) + nonce(4)
TAILLE_SIGNATURE = 6
FLAG_ILLIMITEE = 0b0000_0001
FLAG_MACHINE_LIEE = 0b0000_0010
EMPREINTE_VIDE = b"\x00\x00\x00\x00"

# Durées proposées par défaut dans l'outil de génération et dans l'API.
# "jours" est ignoré (mis à 0) quand illimitee=True.
PRESETS = [
    {"id": "essai_7j",  "label": "Essai gratuit — 7 jours",  "jours": 7,   "illimitee": False},
    {"id": "1_mois",    "label": "1 mois",                    "jours": 30,  "illimitee": False},
    {"id": "2_mois",    "label": "2 mois",                    "jours": 60,  "illimitee": False},
    {"id": "3_mois",    "label": "3 mois",                    "jours": 90,  "illimitee": False},
    {"id": "6_mois",    "label": "6 mois",                    "jours": 180, "illimitee": False},
    {"id": "12_mois",   "label": "12 mois (1 an)",             "jours": 365, "illimitee": False},
    {"id": "illimitee", "label": "Illimitée (licence à vie)",  "jours": 0,   "illimitee": True},
]

CLE_KV_ETAT = "licence_etat"
CLE_KV_HISTORIQUE = "licence_historique"
CLE_KV_UTILISEES = "licence_cles_utilisees"
CLE_KV_EMPREINTE = "licence_empreinte_machine"
MAX_HISTORIQUE = 50
MAX_CLES_UTILISEES_MEMORISEES = 500


# ---------------------------------------------------------------
# Empreinte machine (pour le verrouillage d'une clé à une machine precise)
# ---------------------------------------------------------------
def _identifiants_machine_bruts() -> str:
    """Rassemble quelques identifiants materiels/systeme, a titre indicatif
    seulement (voir empreinte_machine ci-dessous pour la vraie source de
    stabilite). Ne fait aucun appel reseau.

    ATTENTION : certains de ces identifiants ne sont PAS garantis stables
    d'un lancement a l'autre sur toutes les machines. En particulier,
    uuid.getnode() retombe, quand aucune adresse reseau reelle n'est
    detectable, sur un nombre aleatoire different a CHAQUE appel (voir la
    documentation Python de uuid.getnode). C'est pourquoi cette fonction ne
    doit jamais etre utilisee seule comme empreinte : elle sert uniquement
    de "graine" optionnelle, combinee a un identifiant persistant (voir
    plus bas)."""
    morceaux = []
    try:
        import uuid as _uuid
        morceaux.append(str(_uuid.getnode()))
    except Exception:
        pass
    try:
        morceaux.append(platform.node())
        morceaux.append(platform.system())
        morceaux.append(platform.machine())
    except Exception:
        pass
    try:
        systeme = platform.system()
        if systeme == "Windows":
            r = subprocess.run(["wmic", "csproduct", "get", "UUID"], capture_output=True, text=True, timeout=3)
            if r.returncode == 0:
                lignes = [l.strip() for l in r.stdout.strip().splitlines() if l.strip() and "UUID" not in l]
                if lignes:
                    morceaux.append(lignes[-1])
        elif systeme == "Linux":
            for chemin in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
                if os.path.exists(chemin):
                    with open(chemin, "r", encoding="utf-8") as f:
                        morceaux.append(f.read().strip())
                    break
        elif systeme == "Darwin":
            r = subprocess.run(["ioreg", "-rd1", "-c", "IOPlatformExpertDevice"], capture_output=True, text=True, timeout=3)
            if r.returncode == 0:
                for ligne in r.stdout.splitlines():
                    if "IOPlatformUUID" in ligne:
                        morceaux.append(ligne.split("=")[-1].strip().strip('"'))
                        break
    except Exception:
        pass  # en cas d'echec, on retombe sur les identifiants deja recoltes ci-dessus
    return "|".join(m for m in morceaux if m)


def empreinte_machine() -> str:
    """Empreinte STABLE de cette installation NyvoraStock, lisible par un
    humain (a communiquer au fournisseur pour obtenir une clé verrouillée à
    cette machine), ex: "1A2B-3C4D".

    Contrairement a une empreinte purement materielle (qui peut se reveler
    instable selon le systeme -- machines virtuelles, droits restreints,
    outils systeme absents...), celle-ci est generee UNE SEULE FOIS puis
    conservee dans la base locale (data/gestock.db) : elle est donc
    garantie identique a chaque lancement, meme si les identifiants
    materiels bruts ne sont pas fiables sur cette machine. Elle change
    seulement si le dossier data/ est supprime ou remplace (ce qui
    correspond, du point de vue de la licence, a une reinstallation ->
    demande legitimement une nouvelle cle)."""
    try:
        existante = db.kv_get_text(CLE_KV_EMPREINTE)
    except Exception:
        existante = None
    if existante:
        return existante
    nouvelle = _generer_nouvelle_empreinte()
    try:
        db.kv_set_text(CLE_KV_EMPREINTE, nouvelle)
    except Exception:
        pass  # si l'ecriture echoue, on renverra quand meme cette valeur pour cette execution
    return nouvelle


def _generer_nouvelle_empreinte() -> str:
    # On melange ce qu'on a pu recolter comme identifiants materiels (utile
    # quand ils sont disponibles et stables) avec un sel aleatoire propre a
    # cette generation, pour garantir un identifiant unique et stable meme
    # quand les identifiants materiels ne le sont pas.
    brut = _identifiants_machine_bruts().encode("utf-8")
    sel = _secrets.token_bytes(8)
    h = hashlib.sha256(brut + sel).digest()[:4]
    hexa = h.hex().upper()
    return "-".join(hexa[i:i + 4] for i in range(0, len(hexa), 4))


def _empreinte_vers_bytes(empreinte_texte: str) -> bytes:
    nettoyee = (empreinte_texte or "").strip().upper().replace("-", "").replace(" ", "")
    if len(nettoyee) != 8:
        raise ValueError("Empreinte machine invalide : elle doit contenir exactement 8 caractères hexadécimaux (ex : 1A2B-3C4D).")
    try:
        return bytes.fromhex(nettoyee)
    except ValueError:
        raise ValueError("Empreinte machine invalide : caractères non hexadécimaux.")


def _empreinte_vers_texte(empreinte_bytes: bytes) -> str:
    hexa = empreinte_bytes.hex().upper()
    return "-".join(hexa[i:i + 4] for i in range(0, len(hexa), 4))


# ---------------------------------------------------------------
# Fabrication / vérification cryptographique des clés
# ---------------------------------------------------------------
def _signature(payload: bytes) -> bytes:
    """Signature avec le secret COURANT (fabrication de cles)."""
    return hmac.new(_secret_signature(), payload, hashlib.sha256).digest()[:TAILLE_SIGNATURE]


def _signature_reconnue(payload: bytes, signature_recue: bytes) -> bool:
    """True si la signature correspond au secret courant OU au secret
    precedent (cles vendues avant une rotation).

    La comparaison passe toujours par hmac.compare_digest et teste tous les
    secrets sans court-circuit, pour ne pas introduire de fuite temporelle.
    """
    trouve = False
    for cle in _secrets_acceptes():
        attendue = hmac.new(cle, payload, hashlib.sha256).digest()[:TAILLE_SIGNATURE]
        if hmac.compare_digest(signature_recue, attendue):
            trouve = True
    return trouve


def _formater_cle(brut: str) -> str:
    groupes = [brut[i:i + 4] for i in range(0, len(brut), 4)]
    return PREFIXE + "-" + "-".join(groupes)


def generer_cle(jours: int = 0, illimitee: bool = False, empreinte: Optional[str] = None) -> str:
    """Fabrique une clé de licence signée.

    `jours` = durée en jours A PARTIR DU MOMENT OU LE CLIENT L'ACTIVERA
    (pas de la date de génération) : une clé peut donc être créée aujourd'hui
    et activée trois mois plus tard sans perdre de durée.

    `empreinte` (optionnel) = empreinte machine du client (obtenue via
    `empreinte_machine()` sur SA machine, au format "1A2B-3C4D"). Si fournie,
    la clé ne pourra être activée que sur la machine correspondante. Si
    omise, la clé reste universelle (utilisable sur n'importe quelle
    machine) — déconseillé pour une vente réelle, pratique pour des tests.

    Réservé à l'outil `generer_licence.py` (privé, côté éditeur).
    """
    if not illimitee:
        jours = int(jours)
        if jours <= 0:
            raise ValueError("La durée doit être un nombre de jours strictement positif (utilisez illimitee=True pour une licence sans expiration).")
        if jours > 65535:
            raise ValueError("La durée maximale gérée par une clé est de 65535 jours (~179 ans). Utilisez une licence illimitée pour une durée plus longue.")
    flags = FLAG_ILLIMITEE if illimitee else 0
    if empreinte:
        empreinte_bytes = _empreinte_vers_bytes(empreinte)
        flags |= FLAG_MACHINE_LIEE
    else:
        empreinte_bytes = EMPREINTE_VIDE
    nonce = _secrets.token_bytes(4)  # rend chaque clé unique même à durée/empreinte identiques
    payload = struct.pack(">BBH4s4s", VERSION_FORMAT, flags, 0 if illimitee else int(jours), empreinte_bytes, nonce)
    sig = _signature(payload)
    brut = base64.b32encode(payload + sig).decode("ascii").rstrip("=")
    return _formater_cle(brut)


def analyser_cle(cle: str) -> dict:
    """Vérifie la signature d'une clé et retourne ses caractéristiques
    (durée, illimitée ou non, verrouillage machine), SANS regarder si elle a
    déjà été utilisée ni si l'empreinte correspond à cette machine
    (l'activation elle-même fait ces contrôles, voir `activer_cle`)."""
    if not cle or not cle.strip():
        return {"valide": False, "erreur": "Merci de saisir une clé de licence."}
    # On retire tout ce qui n'est pas une lettre/chiffre (tirets, espaces,
    # underscores...) : peu importe comment la clé a ete separee/copiee,
    # seul le contenu alphanumerique compte. Symetrique au nettoyage deja
    # fait cote frontend (formatterSaisieLicence), mais refait ici aussi
    # car cette fonction est aussi atteignable directement via l'API, sans
    # forcement passer par le formatage du champ de saisie.
    nettoyee = re.sub(r"[^A-Z0-9]", "", cle.upper())
    if nettoyee.startswith(PREFIXE):
        nettoyee = nettoyee[len(PREFIXE):]
    if not nettoyee:
        return {"valide": False, "erreur": "Format de clé invalide."}
    # Tolerance aux fautes de frappe courantes : l'alphabet base32 utilise ne
    # contient jamais les chiffres 0 ni 1 (uniquement 2-7 et les lettres),
    # donc si l'utilisateur a tape "0" au lieu de "O" ou "1" au lieu de "I",
    # on corrige avant de decoder plutot que de rejeter la cle.
    nettoyee = nettoyee.translate(str.maketrans({"0": "O", "1": "I"}))
    manque = (-len(nettoyee)) % 8
    try:
        brut = base64.b32decode((nettoyee + "=" * manque).encode("ascii"), casefold=True)
    except Exception:
        return {"valide": False, "erreur": "Format de clé invalide. Vérifiez qu'elle est copiée en entier."}
    if len(brut) != TAILLE_PAYLOAD + TAILLE_SIGNATURE:
        return {"valide": False, "erreur": "Format de clé invalide. Vérifiez qu'elle est copiée en entier."}
    payload, sig_recue = brut[:TAILLE_PAYLOAD], brut[TAILLE_PAYLOAD:]
    try:
        reconnue = _signature_reconnue(payload, sig_recue)
    except secret_store.SecretManquant:
        # Installation mal configuree : on le dit clairement plutot que de
        # laisser croire au client que sa cle est fausse.
        return {
            "valide": False,
            "erreur": "Licence non verifiable : ce poste n'a pas de secret de signature configure. "
                      "Contactez l'editeur (voir SECURITE.md).",
        }
    if not reconnue:
        return {"valide": False, "erreur": "Cette clé de licence est invalide."}
    version, flags, jours, empreinte_bytes, _nonce = struct.unpack(">BBH4s4s", payload)
    if version != VERSION_FORMAT:
        return {"valide": False, "erreur": "Cette clé provient d'une version incompatible de NyvoraStock."}
    illimitee = bool(flags & FLAG_ILLIMITEE)
    machine_liee = bool(flags & FLAG_MACHINE_LIEE)
    empreinte_attendue = _empreinte_vers_texte(empreinte_bytes) if machine_liee else None
    return {
        "valide": True,
        "illimitee": illimitee,
        "jours": 0 if illimitee else int(jours),
        "machineLiee": machine_liee,
        "empreinteAttendue": empreinte_attendue,
    }


def _hash_cle(cle_normalisee: str) -> str:
    return hashlib.sha256(cle_normalisee.encode("utf-8")).hexdigest()


def _cle_deja_utilisee(cle_hash: str) -> bool:
    try:
        utilisees = json.loads(db.kv_get_text(CLE_KV_UTILISEES) or "[]")
    except Exception:
        utilisees = []
    return cle_hash in utilisees


def _marquer_cle_utilisee(cle_hash: str):
    try:
        utilisees = json.loads(db.kv_get_text(CLE_KV_UTILISEES) or "[]")
    except Exception:
        utilisees = []
    utilisees.append(cle_hash)
    db.kv_set_text(CLE_KV_UTILISEES, json.dumps(utilisees[-MAX_CLES_UTILISEES_MEMORISEES:], ensure_ascii=False))


def _masquer_cle(cle: str) -> str:
    brut = cle.strip().upper().replace(PREFIXE + "-", "").replace("-", "")
    if len(brut) <= 8:
        return cle
    return f"{PREFIXE}-{brut[:4]}-••••-••••-••••-••••-{brut[-4:]}"


# ---------------------------------------------------------------
# Etat d'activation courant (persisté dans data/gestock.db via kv_store)
# ---------------------------------------------------------------
def _lire_etat_stocke() -> Optional[dict]:
    raw = db.kv_get_text(CLE_KV_ETAT)
    if not raw:
        return None
    try:
        return json.loads(raw)
    except Exception:
        return None


def etat_licence() -> dict:
    """Etat courant de la licence, au format renvoyé par l'API et consommé
    par le frontend. `statut` vaut "absente", "expiree" ou "active"."""
    return _etat_depuis_donnees(_lire_etat_stocke())


def etat_licence_absente() -> dict:
    return _etat_depuis_donnees(None)


def _etat_depuis_donnees(data: Optional[dict]) -> dict:
    if not data:
        return {"statut": "absente", "illimitee": False, "joursRestants": 0,
                "dateExpiration": None, "cleMasquee": None}
    if data.get("illimitee"):
        return {"statut": "active", "illimitee": True, "joursRestants": None,
                "dateExpiration": None, "cleMasquee": data.get("cleMasquee")}
    try:
        expire = datetime.fromisoformat(data["dateExpiration"])
    except Exception:
        return {"statut": "absente", "illimitee": False, "joursRestants": 0,
                "dateExpiration": None, "cleMasquee": None}
    maintenant = datetime.now(timezone.utc)
    secondes_restantes = (expire - maintenant).total_seconds()
    jours_restants = max(0, math.ceil(secondes_restantes / 86400))
    statut = "active" if secondes_restantes > 0 else "expiree"
    return {"statut": statut, "illimitee": False, "joursRestants": jours_restants,
            "dateExpiration": data["dateExpiration"], "cleMasquee": data.get("cleMasquee")}


def activer_cle(cle: str, utilisateur: str = "système",
                enregistrement_central: Optional[Callable[[str], dict]] = None) -> dict:
    """Vérifie une clé et, si elle est valide, l'active immédiatement : la
    licence devient active à partir de maintenant, pour la durée encodée
    dans la clé (ou sans limite si la clé est illimitée).

    Trois contrôles supplémentaires, dans cet ordre :
    1. Si la clé est verrouillée à une machine (voir `generer_cle`), son
       empreinte doit correspondre à celle de LA machine sur laquelle on
       tente l'activation, sinon elle est refusée.
    2. Une clé déjà activée avec succès une première fois (sur cette
       machine) ne peut plus jamais l'être à nouveau — même après
       expiration : voir `CLE_KV_UTILISEES`.
    3. Si les deux contrôles passent, on écrase l'éventuelle licence
       précédemment active sur cette machine (utile pour renouveler avant
       échéance) et on marque cette clé comme utilisée pour toujours.
    """
    analyse = analyser_cle(cle)
    if not analyse["valide"]:
        return {"ok": False, "erreur": analyse["erreur"]}
    cle_normalisee = cle.strip().upper()
    if analyse["machineLiee"]:
        empreinte_locale = empreinte_machine()
        if empreinte_locale != analyse["empreinteAttendue"]:
            return {
                "ok": False,
                "erreur": (
                    "Cette clé de licence a été générée pour une autre machine et ne peut pas "
                    f"être activée ici (empreinte de cette machine : {empreinte_locale}). "
                    "Communiquez cette empreinte à votre fournisseur pour obtenir une clé valide."
                ),
            }
    cle_hash = _hash_cle(cle_normalisee)
    if _cle_deja_utilisee(cle_hash):
        return {
            "ok": False,
            "erreur": "Cette clé de licence a déjà été utilisée et ne peut pas être réactivée. Contactez votre fournisseur pour obtenir une nouvelle clé.",
        }
    deja_prise = _lire_registre_postes().get(_hash_cle(_cle_canonique(cle_normalisee)))
    if deja_prise:
        return {"ok": False, "erreur": f"Cette clé de licence est déjà utilisée par le poste « {deja_prise.get('nomPoste')} ». "
                                       "Chaque ordinateur doit avoir sa propre clé."}
    # Poste Client : la cle doit d'abord etre acceptee par le registre du Poste Serveur
    # (une cle = un ordinateur) ; c'est lui qui fixe la date d'expiration.
    etat_central = None
    if enregistrement_central:
        retour = enregistrement_central(cle_normalisee)
        if retour.get("erreur"):
            return {"ok": False, "erreur": retour["erreur"]}
        etat_central = retour.get("etat")
    maintenant = datetime.now(timezone.utc)
    if analyse["illimitee"]:
        etat = {"illimitee": True, "cle": cle_normalisee, "cleMasquee": _masquer_cle(cle_normalisee),
                "dateActivation": maintenant.isoformat(), "dateExpiration": None, "dureeJours": None}
    else:
        expiration = maintenant + timedelta(days=analyse["jours"])
        if etat_central and etat_central.get("dateExpiration"):
            expiration = datetime.fromisoformat(etat_central["dateExpiration"])
        etat = {"illimitee": False, "cle": cle_normalisee, "cleMasquee": _masquer_cle(cle_normalisee),
                "dateActivation": maintenant.isoformat(), "dateExpiration": expiration.isoformat(),
                "dureeJours": analyse["jours"]}
    db.kv_set_text(CLE_KV_ETAT, json.dumps(etat, ensure_ascii=False))
    _marquer_cle_utilisee(cle_hash)
    try:
        historique = json.loads(db.kv_get_text(CLE_KV_HISTORIQUE) or "[]")
    except Exception:
        historique = []
    historique.append({
        "dateActivation": etat["dateActivation"], "dateExpiration": etat.get("dateExpiration"),
        "illimitee": etat["illimitee"], "dureeJours": etat.get("dureeJours"),
        "cleMasquee": etat["cleMasquee"], "activePar": utilisateur,
    })
    db.kv_set_text(CLE_KV_HISTORIQUE, json.dumps(historique[-MAX_HISTORIQUE:], ensure_ascii=False))
    _CACHE_LICENCE_LOCALE["date"] = float("-inf")
    return {"ok": True, "etat": etat_licence()}


_CACHE_LICENCE_LOCALE = {"valeur": None, "date": float("-inf")}


def licence_locale() -> dict:
    """Cle activee sur CET ordinateur + son empreinte + son etat (lu au plus toutes les 5 s)."""
    if time.monotonic() - _CACHE_LICENCE_LOCALE["date"] < 5:
        return _CACHE_LICENCE_LOCALE["valeur"]
    donnees = _lire_etat_stocke() or {}
    valeur = {"cle": donnees.get("cle"), "empreinte": empreinte_machine(), "etat": _etat_depuis_donnees(donnees or None)}
    _CACHE_LICENCE_LOCALE.update(valeur=valeur, date=time.monotonic())
    return valeur


def historique_licence() -> list:
    try:
        return list(reversed(json.loads(db.kv_get_text(CLE_KV_HISTORIQUE) or "[]")))
    except Exception:
        return []


# ---------------------------------------------------------------
# Licences des postes clients : UNE cle par ordinateur
# ---------------------------------------------------------------
# Le Poste Serveur tient le registre de toutes les cles activees par les postes
# clients du reseau (cle -> empreinte de l'ordinateur qui l'utilise, dates). Il
# le consulte a chaque requete d'un poste : cle absente, invalide, expiree, deja
# prise par un autre ordinateur ou utilisee au meme moment depuis deux
# ordinateurs (dossier data/ copie) = acces refuse a ce poste.
CLE_KV_POSTES = "licence_postes"
DELAI_USAGE_SIMULTANE = 60  # s
_VERROU_POSTES = threading.Lock()
_USAGE_POSTES = {}  # hash de cle -> (nom du poste, instant de la derniere requete)
_CACHE_REGISTRE = {"donnees": None, "date": float("-inf")}


def _cle_canonique(cle: str) -> str:
    """Contenu significatif d'une cle, quel que soit son formatage (meme nettoyage qu'analyser_cle)."""
    nettoyee = re.sub(r"[^A-Z0-9]", "", (cle or "").upper())
    if nettoyee.startswith(PREFIXE):
        nettoyee = nettoyee[len(PREFIXE):]
    return nettoyee.translate(str.maketrans({"0": "O", "1": "I"}))


def _lire_registre_postes() -> dict:
    if time.monotonic() - _CACHE_REGISTRE["date"] < 5 and _CACHE_REGISTRE["donnees"] is not None:
        return _CACHE_REGISTRE["donnees"]
    try:
        registre = json.loads(db.kv_get_text(CLE_KV_POSTES) or "{}")
    except Exception:
        registre = {}
    _CACHE_REGISTRE.update(donnees=registre, date=time.monotonic())
    return registre


def _ecrire_registre_postes(registre: dict):
    db.kv_set_text(CLE_KV_POSTES, json.dumps(registre, ensure_ascii=False))
    _CACHE_REGISTRE.update(donnees=registre, date=time.monotonic())


def _refus_poste(code: str, message: str, etat: Optional[dict] = None) -> dict:
    return {"ok": False, "code": code, "message": message, "etat": etat or _etat_depuis_donnees(None)}


def verifier_licence_poste(cle: Optional[str], empreinte: Optional[str], nom_poste: str, ip: str) -> dict:
    """Controle (et inscrit au registre a la premiere rencontre) la cle d'un poste
    client. Renvoie {"ok": True, "etat": ...} ou {"ok": False, "code", "message", "etat"}."""
    if not cle or not empreinte:
        return _refus_poste("LICENCE_POSTE_ABSENTE",
                            "Cet ordinateur n'a pas encore de licence NyvoraStock : chaque poste doit activer sa propre clé.")
    analyse = analyser_cle(cle)
    if not analyse["valide"]:
        return _refus_poste("LICENCE_POSTE_INVALIDE", analyse["erreur"])
    empreinte = empreinte.strip().upper()
    if analyse["machineLiee"] and analyse["empreinteAttendue"] != empreinte:
        return _refus_poste("LICENCE_POSTE_INVALIDE",
                            "Cette clé de licence a été générée pour un autre ordinateur : demandez à votre fournisseur une clé pour celui-ci.")
    cle_hash = _hash_cle(_cle_canonique(cle))
    etat_serveur = _lire_etat_stocke()
    if etat_serveur and etat_serveur.get("cle") and _hash_cle(_cle_canonique(etat_serveur["cle"])) == cle_hash:
        return _refus_poste("LICENCE_POSTE_DEJA_UTILISEE",
                            "Cette clé est celle du Poste Serveur : chaque ordinateur doit avoir sa propre clé de licence.")
    nom_poste = nom_poste or ip
    with _VERROU_POSTES:
        registre = dict(_lire_registre_postes())
        entree = registre.get(cle_hash)
        if entree and entree["empreinte"] != empreinte:
            return _refus_poste("LICENCE_POSTE_DEJA_UTILISEE",
                                f"Cette clé de licence est déjà utilisée par le poste « {entree.get('nomPoste') or entree['empreinte']} ». "
                                "Chaque ordinateur doit avoir sa propre clé.")
        usage = _USAGE_POSTES.get(cle_hash)
        if usage and usage[0] != nom_poste and time.monotonic() - usage[1] < DELAI_USAGE_SIMULTANE:
            return _refus_poste("LICENCE_POSTE_DEJA_UTILISEE",
                                f"Cette clé de licence est utilisée en ce moment par le poste « {usage[0]} ». "
                                "Chaque ordinateur doit avoir sa propre clé.")
        if entree is None:
            maintenant = datetime.now(timezone.utc)
            entree = {
                "empreinte": empreinte, "nomPoste": nom_poste, "ip": ip,
                "cleMasquee": _masquer_cle(cle.strip().upper()), "illimitee": analyse["illimitee"],
                "dureeJours": None if analyse["illimitee"] else analyse["jours"],
                "dateActivation": maintenant.isoformat(),
                "dateExpiration": None if analyse["illimitee"] else (maintenant + timedelta(days=analyse["jours"])).isoformat(),
            }
            registre[cle_hash] = entree
            _ecrire_registre_postes(registre)
        elif (entree.get("nomPoste"), entree.get("ip")) != (nom_poste, ip):
            registre[cle_hash] = entree = dict(entree, nomPoste=nom_poste, ip=ip)
            _ecrire_registre_postes(registre)
        _USAGE_POSTES[cle_hash] = (nom_poste, time.monotonic())
    etat = _etat_depuis_donnees(entree)
    if etat["statut"] != "active":
        date = datetime.fromisoformat(entree["dateExpiration"]).astimezone().strftime("%d/%m/%Y")
        return _refus_poste("LICENCE_POSTE_EXPIREE",
                            f"La licence de cet ordinateur a expiré le {date}. Activez une nouvelle clé pour ce poste.", etat)
    return {"ok": True, "etat": etat}


def resume_licence_poste(empreinte: Optional[str]) -> Optional[dict]:
    """Meilleure licence connue d'un ordinateur (active la plus longue, sinon la plus recente)."""
    if not empreinte:
        return None
    etats = [_etat_depuis_donnees(e) for e in _lire_registre_postes().values() if e.get("empreinte") == empreinte.strip().upper()]
    if not etats:
        return None
    return max(etats, key=lambda e: (e["statut"] == "active", e["illimitee"], e["dateExpiration"] or ""))


def lister_licences_postes() -> list:
    maintenant = time.monotonic()
    lignes = []
    for cle_hash, entree in _lire_registre_postes().items():
        usage = _USAGE_POSTES.get(cle_hash)
        lignes.append(dict(
            _etat_depuis_donnees(entree),
            nomPoste=entree.get("nomPoste"), empreinte=entree.get("empreinte"), ip=entree.get("ip"),
            dateActivation=entree.get("dateActivation"), dureeJours=entree.get("dureeJours"),
            enLigne=bool(usage) and maintenant - usage[1] < DELAI_USAGE_SIMULTANE,
        ))
    return sorted(lignes, key=lambda l: ((l["nomPoste"] or "").lower(), l["dateActivation"] or ""))
