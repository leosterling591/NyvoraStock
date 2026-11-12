"""Service : postes (machines) connectes au Poste Serveur.

Alimente la section "Postes connectes au serveur" de Gestion des comptes.
Chaque requete /api/ recue par le Poste Serveur met a jour, EN MEMOIRE, la
fiche de la machine qui l'a envoyee :
  - adresse IP = adresse socket directe (jamais un en-tete type
    X-Forwarded-For, falsifiable par n'importe quel client, voir core._client_ip) ;
  - nom du poste = en-tete X-Nyvora-Poste envoye par les Postes Client
    (voir synchronisation.ENTETES_POSTE) -- simple libelle d'affichage ;
  - utilisateur(s) connecte(s) = session validee par auth_middleware.
Une carte par ORDINATEUR et non par adresse IP (voir _identite) : un meme
Poste Client vu depuis deux adresses n'apparait plus en double.
Rien n'est ecrit sur disque : la liste repart de zero au redemarrage du
serveur et se remplit en quelques secondes (un Poste Client contacte le
serveur au moins toutes les 10 s, meme sur l'ecran de connexion).
"""

import hashlib
import ipaddress
import platform
import re
import socket
import threading
import time
from typing import Optional
from urllib.parse import unquote

import licence

DELAI_EN_LIGNE_SECONDES = 30  # > 10 s, l'intervalle du test de connexion d'un Poste Client
RETENTION_SECONDES = 24 * 3600
MAX_POSTES = 100  # borne la memoire : les en-tetes viennent du reseau, on ne leur fait pas confiance
MAX_UTILISATEURS_PAR_POSTE = 10

TYPE_SERVEUR, TYPE_CLIENT, TYPE_NAVIGATEUR = "serveur", "client", "navigateur"
_ORDRE_TYPES = {TYPE_SERVEUR: 0, TYPE_CLIENT: 1, TYPE_NAVIGATEUR: 2}

_LOCK = threading.Lock()
_POSTES = {}  # identite (voir _identite) -> fiche
_DEMARRAGE = time.time()
_IP_LOCALE = {"valeur": "127.0.0.1", "date": float("-inf")}


def adresse_ip_locale() -> str:
    """Adresse de ce PC sur le reseau local (celle a saisir sur les Postes
    Client). La "connexion" UDP n'envoie rien : elle demande seulement au
    systeme quelle carte reseau serait utilisee. Recalculee au plus une fois
    par minute (changement de Wi-Fi...)."""
    maintenant = time.monotonic()
    if maintenant - _IP_LOCALE["date"] < 60:
        return _IP_LOCALE["valeur"]
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
    except OSError:
        ip = "127.0.0.1"
    finally:
        s.close()
    _IP_LOCALE.update(valeur=ip, date=maintenant)
    return ip


def nom_machine() -> str:
    try:
        return platform.node() or "Poste serveur"
    except Exception:
        return "Poste serveur"


def nom_annonce(valeur: Optional[str]) -> Optional[str]:
    if not valeur:
        return None
    nom = "".join(c for c in unquote(valeur) if c.isprintable()).strip()[:64]
    return nom or None


def _ip_normalisee(ip: str) -> str:
    return ip[7:] if ip.startswith("::ffff:") else ip


def _est_boucle_locale(ip: str) -> bool:
    try:
        return ipaddress.ip_address(ip).is_loopback
    except ValueError:
        return False


def _type_poste(ip: str, type_annonce: Optional[str], agent: str) -> str:
    if _est_boucle_locale(ip) or ip == adresse_ip_locale():
        return TYPE_SERVEUR
    # Pas de "Mozilla/" = pas un navigateur : c'est le processus d'un Poste Client
    # (requests/urllib), meme pour ses rares appels sans en-tete X-Nyvora-Poste.
    if type_annonce == TYPE_CLIENT or not agent.startswith("Mozilla/"):
        return TYPE_CLIENT
    return TYPE_NAVIGATEUR


def _type_requete(request, ip: str) -> str:
    return _type_poste(ip, (request.headers.get("x-nyvora-type") or "").strip().lower(),
                       request.headers.get("user-agent") or "")


def _meme_nom(fiche: dict, nom: Optional[str]) -> bool:
    return bool(nom) and (fiche["nom"] or "").casefold() == nom.casefold()


def _plus_recente(cles):
    cles = list(cles)
    return max(cles, key=lambda c: _POSTES[c]["derniereActivite"]) if cles else None


def _identite(type_: str, ip: str, nom: Optional[str], empreinte: Optional[str]) -> tuple:
    """Une carte par ORDINATEUR, pas par adresse IP : un meme Poste Client peut joindre le
    serveur depuis plusieurs adresses (bail DHCP renouvele, changement de Wi-Fi, box ou
    repeteur qui relaie ses connexions...) et apparaissait alors en double. Il est reconnu a
    l'empreinte de son installation (unique par poste), a defaut a son nom, et en dernier
    recours (appel anonyme, ex. test de connexion du lanceur) a son adresse. Sous _LOCK."""
    if type_ == TYPE_SERVEUR:
        return (TYPE_SERVEUR, "local")
    if type_ == TYPE_NAVIGATEUR:
        return (TYPE_NAVIGATEUR, "ip", ip)
    if empreinte:
        return (TYPE_CLIENT, "empreinte", empreinte)
    clients = [c for c in _POSTES if c[0] == TYPE_CLIENT]
    if nom:
        return (_plus_recente(c for c in clients if _meme_nom(_POSTES[c], nom))
                or (TYPE_CLIENT, "nom", nom.casefold()))
    return _plus_recente(c for c in clients if _POSTES[c]["ip"] == ip) or (TYPE_CLIENT, "ip", ip)


def _doublons(cle: tuple, ip: str, nom: Optional[str], maintenant: float) -> list:
    """Autres fiches du MEME ordinateur, a fusionner dans `cle` : fiches provisoires (creees
    avant que son nom ou son empreinte soit connu) et, apres une reinstallation (nouvelle
    empreinte, meme nom), l'ancienne fiche si elle est inactive. Deux ordinateurs en ligne
    ne sont jamais fusionnes. Sous _LOCK."""
    if cle[0] != TYPE_CLIENT or cle[1] == "ip":
        return []
    doublons = []
    for autre, fiche in _POSTES.items():
        if autre == cle or autre[0] != TYPE_CLIENT:
            continue
        if autre[1] == "empreinte":
            if (cle[1] == "empreinte" and _meme_nom(fiche, nom)
                    and maintenant - fiche["derniereActivite"] > DELAI_EN_LIGNE_SECONDES):
                doublons.append(autre)
        elif _meme_nom(fiche, nom) or (autre[1] == "ip" and fiche["ip"] == ip):
            doublons.append(autre)
    return doublons


def _fusionner(fiche: dict, doublon: dict):
    fiche["premiereActivite"] = min(fiche["premiereActivite"], doublon["premiereActivite"])
    fiche["requetes"] += doublon["requetes"]
    fiche["nom"] = fiche["nom"] or doublon["nom"]
    fiche["empreinte"] = fiche["empreinte"] or doublon["empreinte"]
    sessions = fiche["utilisateurs"]
    for username, session in doublon["utilisateurs"].items():
        if username not in sessions or sessions[username]["vu"] < session["vu"]:
            sessions[username] = session
    while len(sessions) > MAX_UTILISATEURS_PAR_POSTE:
        del sessions[min(sessions, key=lambda u: sessions[u]["vu"])]


def _id_carte(cle: tuple) -> str:
    """Identifiant stable de la carte affichee (l'empreinte n'est pas exposee telle quelle)."""
    return f"{cle[0]}-" + hashlib.sha1("|".join(cle).encode("utf-8")).hexdigest()[:12]


def _purger(maintenant: float):
    for cle in [c for c, f in _POSTES.items() if maintenant - f["derniereActivite"] > RETENTION_SECONDES]:
        del _POSTES[cle]
    while len(_POSTES) >= MAX_POSTES:
        del _POSTES[min(_POSTES, key=lambda c: _POSTES[c]["derniereActivite"])]


def _empreinte_annoncee(request) -> Optional[str]:
    valeur = (request.headers.get("x-nyvora-empreinte") or "").strip().upper()
    return valeur if re.fullmatch(r"[0-9A-F]{4}-[0-9A-F]{4}", valeur) else None


def controler_licence_poste(request) -> Optional[dict]:
    """Une cle par ordinateur : None si la requete peut passer, sinon le contenu
    de la reponse 402. Ce Poste Serveur est couvert par sa propre licence."""
    ip = _ip_normalisee(request.client.host if request.client else "inconnue")
    type_ = _type_requete(request, ip)
    if type_ == TYPE_SERVEUR:
        return None
    if type_ == TYPE_NAVIGATEUR:
        return {"detail": "Chaque ordinateur doit utiliser NyvoraStock Client avec sa propre clé de licence : "
                           "l'accès depuis un navigateur web n'est pas autorisé.",
                "code": "LICENCE_POSTE_NAVIGATEUR", "licence": licence.etat_licence_absente()}
    resultat = licence.verifier_licence_poste(request.headers.get("x-nyvora-licence"), _empreinte_annoncee(request),
                                              nom_annonce(request.headers.get("x-nyvora-poste")) or "", ip)
    if resultat["ok"]:
        return None
    return {"detail": resultat["message"], "code": resultat["code"], "licence": resultat["etat"]}


def enregistrer_requete(request) -> None:
    ip = _ip_normalisee(request.client.host if request.client else "inconnue")
    agent = request.headers.get("user-agent") or ""
    type_ = _type_requete(request, ip)
    nom = nom_annonce(request.headers.get("x-nyvora-poste"))
    empreinte = _empreinte_annoncee(request)
    utilisateur = getattr(request.state, "user", None)
    maintenant = time.time()
    with _LOCK:
        cle = _identite(type_, ip, nom, empreinte)
        fiche = _POSTES.get(cle)
        if fiche is None:
            _purger(maintenant)
            fiche = _POSTES[cle] = {
                "type": type_, "ip": ip, "nom": None, "agent": "", "empreinte": None,
                "premiereActivite": maintenant, "requetes": 0, "utilisateurs": {},
            }
        for doublon in _doublons(cle, ip, nom, maintenant):
            _fusionner(fiche, _POSTES.pop(doublon))
        fiche["ip"] = ip  # derniere adresse utilisee par cette machine
        fiche["derniereActivite"] = maintenant
        fiche["requetes"] += 1
        if nom:
            fiche["nom"] = nom
        if empreinte:
            fiche["empreinte"] = empreinte
        if type_ == TYPE_NAVIGATEUR:
            fiche["agent"] = agent[:300]
        if utilisateur and utilisateur.get("username"):
            sessions = fiche["utilisateurs"]
            if request.url.path == "/api/auth/logout":
                if utilisateur["username"] in sessions:
                    sessions[utilisateur["username"]]["actif"] = False  # reste "dernier utilisateur"
            else:
                sessions[utilisateur["username"]] = {"role": utilisateur.get("role", ""), "vu": maintenant, "actif": True}
                while len(sessions) > MAX_UTILISATEURS_PAR_POSTE:
                    del sessions[min(sessions, key=lambda u: sessions[u]["vu"])]
    request.state.poste = cle  # lu par lister_postes() pour reconnaitre "Vous"


def _resume_navigateur(agent: str) -> str:
    nav = next((n for marque, n in (("Edg/", "Edge"), ("OPR/", "Opera"), ("Firefox/", "Firefox"),
                                     ("Chrome/", "Chrome"), ("Safari/", "Safari")) if marque in agent), "Navigateur")
    systeme = next((s for marque, s in (("iPhone", "iPhone"), ("iPad", "iPad"), ("Android", "Android"),
                                         ("Windows", "Windows"), ("Mac OS X", "macOS"), ("Linux", "Linux")) if marque in agent), "")
    return f"{nav} · {systeme}" if systeme else nav


def _horodatage(ts: float) -> str:
    return time.strftime("%d/%m/%Y %H:%M:%S", time.localtime(ts))


def lister_postes(request) -> dict:
    """Postes connus : ce Poste Serveur d'abord, puis les postes en ligne, puis les autres."""
    maintenant = time.time()
    ip_serveur = adresse_ip_locale()
    cle_demandeur = getattr(request.state, "poste", None)
    with _LOCK:
        if cle_demandeur is None:
            ip_demandeur = _ip_normalisee(request.client.host if request.client else "inconnue")
            cle_demandeur = _identite(_type_requete(request, ip_demandeur), ip_demandeur,
                                      nom_annonce(request.headers.get("x-nyvora-poste")), _empreinte_annoncee(request))
        _purger(maintenant)
        fiches = {cle: dict(f, utilisateurs=dict(f["utilisateurs"])) for cle, f in _POSTES.items()}
    fiches.setdefault((TYPE_SERVEUR, "local"), {
        "type": TYPE_SERVEUR, "ip": ip_serveur, "nom": None, "agent": "", "empreinte": None, "premiereActivite": _DEMARRAGE,
        "derniereActivite": maintenant, "requetes": 0, "utilisateurs": {},
    })

    postes = []
    for cle, f in fiches.items():
        serveur = f["type"] == TYPE_SERVEUR
        inactif = 0 if serveur else max(0, int(maintenant - f["derniereActivite"]))
        sessions = sorted(f["utilisateurs"].items(), key=lambda kv: kv[1]["vu"], reverse=True)
        postes.append({
            "id": _id_carte(cle),
            "type": f["type"],
            "nom": nom_machine() if serveur else f["nom"],
            "ip": ip_serveur if serveur else f["ip"],
            "enLigne": serveur or inactif <= DELAI_EN_LIGNE_SECONDES,
            "estVous": cle == cle_demandeur,
            "navigateur": _resume_navigateur(f["agent"]) if f["type"] == TYPE_NAVIGATEUR else None,
            "utilisateurs": [{"username": u, "role": s["role"]} for u, s in sessions
                             if s["actif"] and maintenant - s["vu"] <= DELAI_EN_LIGNE_SECONDES],
            "dernierUtilisateur": {"username": sessions[0][0], "role": sessions[0][1]["role"]} if sessions else None,
            "premiereActivite": _horodatage(f["premiereActivite"]),
            "derniereActivite": _horodatage(maintenant if serveur else f["derniereActivite"]),
            "connecteDepuisSecondes": max(0, int(maintenant - f["premiereActivite"])),
            "inactifDepuisSecondes": inactif,
            "requetes": f["requetes"],
            "licence": licence.etat_licence() if serveur else licence.resume_licence_poste(f.get("empreinte")),
        })
    # Ordre stable (pas d'activite dans la cle) : les cartes ne changent pas de place a chaque rafraichissement.
    postes.sort(key=lambda p: (p["type"] != TYPE_SERVEUR, not p["enLigne"], _ORDRE_TYPES[p["type"]],
                               (p["nom"] or "").lower(), p["ip"]))
    port = request.url.port or 80
    return {
        "disponible": True,
        "serveur": {"nom": nom_machine(), "ip": ip_serveur, "port": port, "adresse": f"{ip_serveur}:{port}"},
        "delaiEnLigneSecondes": DELAI_EN_LIGNE_SECONDES,
        "postes": postes,
    }
