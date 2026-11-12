"""Service : emailing."""

from cryptography.fernet import Fernet
from datetime import datetime, timedelta
from email.header import decode_header
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Dict, List, Optional
import db
import email as email_lib
import errno
import html as html_lib
import json
import re
import secret_store
import selectors
import smtplib
import socket
import threading
import time

from app.core import (
    CODE_DUREE_SECONDES,
    _EMAIL_QUEUE,
    _cle_chiffrement,
    _dechiffrer,
    creer_notification,
    generer_rapport_excel,
    journaliser,
    now_str,
)
from app.services.nombres import fcfa


def _chiffrer(texte: str) -> str:
    if not texte:
        return ""
    return Fernet(_cle_chiffrement()).encrypt(texte.encode("utf-8")).decode("ascii")


EMAIL_SETTINGS_DEFAUT = {
    "actif": False, "emailEntreprise": "", "nomExpediteur": "NyvoraStock", "replyTo": "",
    "smtpHost": "", "smtpPort": 587, "smtpChiffrement": "STARTTLS", "smtpUser": "",
    "imapHost": "", "imapPort": 993, "imapUser": "",
    "signature": "", "motDePasseChiffre": "",
    "notifierStockFaible": True, "notifierNouveauClient": False, "notifierNouveauFournisseur": False,
    "notifierAchat": False, "notifierMotDePasse": True,
    # Un email a chaque nouveau produit ajoute ; destinataires vides = emailEntreprise.
    "notifierNouveauProduit": True, "notifProduitsDestinataires": "",
    # Rapports Excel automatiques (produits, clients, entrées/sorties de stock) envoyés
    # par email selon une fréquence choisie (quotidien / hebdomadaire / mensuel).
    "rapportsAutoActif": False,
    "rapportsFrequence": "quotidien",       # quotidien | hebdomadaire | mensuel
    "rapportsHeure": "07:00",               # heure d'envoi (HH:MM, heure locale du poste)
    "rapportsDestinataires": "",            # adresses séparées par des virgules ; vide = emailEntreprise
    "rapportsInclureProduits": True,
    "rapportsInclureClients": True,
    "rapportsInclureMouvements": True,
}


# Compte email fixe de l'entreprise : depuis la simplification de l'interface (Parametres ->
# Email), ce Serveur est toujours connecte a ce compte Gmail dedie plutot que de laisser
# chaque installation saisir son propre hote/port/utilisateur SMTP et IMAP. Seuls restent
# configurables depuis l'interface : l'activation du centre email, les notifications
# automatiques a envoyer et le(s) destinataire(s)/contenu des rapports programmes.
EMAIL_COMPTE_FIXE = "nyvorastock@gmail.com"


EMAIL_SMTP_HOST_FIXE = "smtp.gmail.com"


EMAIL_SMTP_PORT_FIXE = 587


EMAIL_SMTP_CHIFFREMENT_FIXE = "STARTTLS"


EMAIL_IMAP_HOST_FIXE = "imap.gmail.com"


EMAIL_IMAP_PORT_FIXE = 993


# Le mot de passe d'application Gmail n'est PAS dans le code source : il est lu
# via secret_store (variable d'environnement NYVORA_EMAIL_APP_PASSWORD ou
# fichier data/secrets.env). S'il est absent, le centre email se desactive
# proprement au lieu de faire tomber toute l'application.
NOM_SECRET_EMAIL = "NYVORA_EMAIL_APP_PASSWORD"


def mot_de_passe_application_email() -> str:
    return secret_store.get_secret(NOM_SECRET_EMAIL)


def email_configure() -> bool:
    return bool(mot_de_passe_application_email())


def _mot_de_passe_email(s: dict) -> str:
    """Mot de passe dechiffre du compte email. Echoue avec un message
    actionnable plutot que de tenter un login avec une chaine vide."""
    mdp = _dechiffrer(s.get("motDePasseChiffre", ""))
    if not mdp:
        raise RuntimeError(
            "Centre email non configure : le secret " + NOM_SECRET_EMAIL + " est absent. "
            "Definissez-le (variable d'environnement ou data/secrets.env) puis relancez. "
            "Voir SECURITE.md."
        )
    return mdp


def charger_parametres_email() -> dict:
    raw = db.kv_get_text("email_settings")
    if raw is None:
        merged = dict(EMAIL_SETTINGS_DEFAUT)
    else:
        try:
            data = json.loads(raw)
            merged = dict(EMAIL_SETTINGS_DEFAUT)
            merged.update(data)
        except Exception:
            merged = dict(EMAIL_SETTINGS_DEFAUT)
    # Compte email fixe (voir EMAIL_COMPTE_FIXE ci-dessus) : impose systematiquement,
    # quoi que contienne le stockage (anciens parametres saisis avant la simplification
    # de l'interface, appel API direct, etc.) — l'interface ne permet plus de le changer.
    merged["smtpHost"] = EMAIL_SMTP_HOST_FIXE
    merged["smtpPort"] = EMAIL_SMTP_PORT_FIXE
    merged["smtpChiffrement"] = EMAIL_SMTP_CHIFFREMENT_FIXE
    merged["smtpUser"] = EMAIL_COMPTE_FIXE
    merged["imapHost"] = EMAIL_IMAP_HOST_FIXE
    merged["imapPort"] = EMAIL_IMAP_PORT_FIXE
    merged["imapUser"] = EMAIL_COMPTE_FIXE
    mot_de_passe = mot_de_passe_application_email()
    merged["motDePasseChiffre"] = _chiffrer(mot_de_passe) if mot_de_passe else ""
    if not mot_de_passe:
        # Sans identifiants, on n'annonce pas un centre email "actif" qui
        # echouerait a chaque envoi.
        merged["actif"] = False
    if not merged.get("emailEntreprise"):
        merged["emailEntreprise"] = EMAIL_COMPTE_FIXE
    return merged


def sauvegarder_parametres_email(data: dict):
    db.kv_set_text("email_settings", json.dumps(data, ensure_ascii=False, indent=2))


# --- Connexion au serveur email ---------------------------------------------------------
# socket.create_connection (celle de smtplib) donnait de faux "pas d'Internet" sur des
# connexions qui fonctionnent (box, partage de connexion, Wi-Fi charge) :
#   - elle n'essaie qu'UNE connexion a la fois. Or sur ces reseaux, une partie des nouvelles
#     connexions perd tous ses paquets (aucune reponse pendant 21 s) alors que la suivante,
#     ouverte une seconde plus tard, aboutit aussitot : d'ou un Internet "qui va et vient" ;
#   - elle essaie les adresses une par une : une IPv6 annoncee mais non routee consomme tout
#     le delai avant que l'IPv4 soit tentee ; et sa resolution DNS n'est pas bornee.
# connexion_tcp() fait comme les navigateurs ("Happy Eyeballs", RFC 8305) : adresses essayees
# en parallele, decalees de 250 ms ; puis, tant que rien ne repond, une nouvelle tentative
# (nouveau port source) chaque seconde. La premiere connexion etablie gagne. Si le DNS tarde
# ou echoue, les dernieres adresses connues du serveur sont tentees.
DECALAGE_ESSAIS_CONNEXION = 0.25
RELANCE_ESSAIS_CONNEXION = 1.0
MAX_ESSAIS_SIMULTANES = 8
DELAI_DNS_AVANT_REPLI = 2.0
DELAI_SMTP = 12
_ADRESSES_CONNUES = {}  # (hote, port) -> derniere resolution DNS reussie
_CODES_SANS_REPONSE = {errno.ETIMEDOUT, getattr(errno, "WSAETIMEDOUT", errno.ETIMEDOUT)}


def _resoudre(hote: str, port: int, echeance: float) -> list:
    connues = _ADRESSES_CONNUES.get((hote, port))
    resultat = {}
    fini = threading.Event()

    def resoudre():
        try:
            resultat["adresses"] = _ADRESSES_CONNUES[(hote, port)] = socket.getaddrinfo(hote, port, 0, socket.SOCK_STREAM)
        except OSError as e:
            resultat["erreur"] = e
        finally:
            fini.set()

    threading.Thread(target=resoudre, daemon=True, name="resolution-dns").start()
    attente = echeance - time.monotonic()
    fini.wait(max(0.0, min(attente, DELAI_DNS_AVANT_REPLI) if connues else attente))
    if resultat.get("adresses"):
        return resultat["adresses"]
    if connues:
        return connues
    if "erreur" in resultat:
        raise resultat["erreur"]
    raise TimeoutError(f"Résolution DNS de {hote} trop lente.")


def _ordre_essais(adresses: list) -> list:
    """Ordre du systeme, en alternant les familles (IPv6, IPv4, IPv6...) : si toute une
    famille est en panne, l'autre est tentee des le deuxieme essai."""
    familles = {}
    for info in adresses:
        file = familles.setdefault(info[0], [])
        if all(info[4] != autre[4] for autre in file):
            file.append(info)
    files = list(familles.values())
    ordre = []
    while any(files):
        for file in files:
            if file:
                ordre.append(file.pop(0))
    return ordre


def connexion_tcp(hote: str, port: int, delai: float, adresse_source=None) -> socket.socket:
    """Comme socket.create_connection((hote, port), delai, adresse_source), sans buter sur
    une adresse injoignable (voir plus haut). `delai` borne l'ensemble, DNS compris, puis
    reste le delai des operations sur la socket rendue. Leve OSError en cas d'echec."""
    echeance = time.monotonic() + delai
    adresses = _ordre_essais(_resoudre(hote, port, echeance))
    vague = list(adresses)  # premier essai de chaque adresse
    relances = 0
    refus = False  # le serveur a repondu "non" : inutile de relancer
    selecteur = selectors.DefaultSelector()
    en_cours = []
    erreur = None
    prochain_essai = 0.0
    try:
        while True:
            maintenant = time.monotonic()
            if not vague and not en_cours:
                raise erreur or OSError(f"Aucune adresse pour {hote}.")
            if maintenant >= echeance:
                raise TimeoutError(f"{hote}:{port} n'a pas répondu en {delai:g} s.")
            relance_possible = bool(vague) or (not refus and len(en_cours) < MAX_ESSAIS_SIMULTANES)
            if (vague and not en_cours) or (relance_possible and maintenant >= prochain_essai):
                if vague:
                    info = vague.pop(0)
                    prochain_essai = maintenant + (DECALAGE_ESSAIS_CONNEXION if vague else RELANCE_ESSAIS_CONNEXION)
                else:
                    info = adresses[relances % len(adresses)]
                    relances += 1
                    prochain_essai = maintenant + RELANCE_ESSAIS_CONNEXION
                s = None
                try:
                    s = socket.socket(info[0], info[1], info[2])
                    s.setblocking(False)
                    if adresse_source:
                        s.bind(adresse_source)
                    try:
                        s.connect(info[4])
                    except (BlockingIOError, InterruptedError):
                        selecteur.register(s, selectors.EVENT_WRITE)
                        en_cours.append(s)
                        continue
                    s.settimeout(delai)
                    return s
                except OSError as e:
                    erreur = e
                    if s is not None:
                        s.close()
                    if vague:
                        prochain_essai = 0.0  # adresse suivante sans attendre
                    continue
            attente = echeance - maintenant
            if relance_possible:
                attente = min(attente, prochain_essai - maintenant)
            for cle, _ in selecteur.select(attente):
                s = cle.fileobj
                selecteur.unregister(s)
                en_cours.remove(s)
                code = s.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
                if code == 0:
                    s.settimeout(delai)
                    return s
                s.close()
                erreur = OSError(code, f"Connexion à {hote}:{port} impossible (code {code}).")
                refus = refus or code not in _CODES_SANS_REPONSE
                if vague:
                    prochain_essai = 0.0
    finally:
        for s in en_cours:
            s.close()
        selecteur.close()


class _SMTP(smtplib.SMTP):
    """smtplib.SMTP dont la connexion passe par connexion_tcp()."""

    def _get_socket(self, host, port, timeout):
        if timeout is not None and not timeout:
            raise ValueError("Non-blocking socket (timeout=0) is not supported")
        delai = timeout if isinstance(timeout, (int, float)) else DELAI_SMTP
        return connexion_tcp(host, port, delai, self.source_address)


class _SMTP_SSL(smtplib.SMTP_SSL, _SMTP):
    """SMTP_SSL._get_socket chiffre la socket fournie par _SMTP._get_socket (ordre d'heritage)."""


def _smtp_connect(s: dict):
    mdp = _mot_de_passe_email(s)
    if s["smtpChiffrement"] == "SSL":
        srv = _SMTP_SSL(s["smtpHost"], int(s["smtpPort"]), timeout=DELAI_SMTP)
    else:
        srv = _SMTP(s["smtpHost"], int(s["smtpPort"]), timeout=DELAI_SMTP)
        if s["smtpChiffrement"] == "STARTTLS":
            srv.starttls()
    if s.get("smtpUser"):
        srv.login(s["smtpUser"], mdp)
    return srv


def _message_erreur_auth(hote: str, erreur: Exception) -> str:
    """Traduit les erreurs d'authentification les plus courantes (Gmail, Outlook...) en un
    message actionnable pour l'utilisateur, plutot que de renvoyer le code brut du serveur."""
    txt = str(erreur)
    hote_l = (hote or "").lower()
    if "badcredentials" in txt.lower() or "invalid credentials" in txt.lower() or "authenticationfailed" in txt.lower() or "535" in txt:
        if "gmail" in hote_l or "google" in hote_l:
            return ("Identifiants refusés par Gmail. Vérifiez que : 1) la validation en 2 étapes est "
                     "activée sur le compte, 2) vous utilisez un mot de passe d'application généré sur "
                     "myaccount.google.com/apppasswords (pas le mot de passe Gmail habituel), "
                     "3) le champ IMAP est activé dans Gmail > Paramètres > Transfert et POP/IMAP.")
        return ("Identifiants refusés par le serveur. Vérifiez le nom d'utilisateur et le mot de "
                "passe (certains fournisseurs exigent un mot de passe d'application dédié).")
    return f"{txt}"


def charger_historique_email() -> list:
    raw = db.kv_get_text("email_historique")
    if raw is None:
        return []
    try:
        return json.loads(raw)
    except Exception:
        return []


def ajouter_historique_email(destinataire: str, sujet: str, corps: str, est_reponse: bool):
    historique = charger_historique_email()
    historique.append({
        "id": (max((h.get("id", 0) for h in historique), default=0) + 1),
        "destinataire": destinataire, "sujet": sujet, "corps": corps,
        "estReponse": est_reponse, "date": now_str(),
    })
    # on garde un historique raisonnable (les 500 derniers envois) pour ne pas laisser
    # la base grossir indefiniment sur une installation utilisee depuis longtemps
    historique = historique[-500:]
    db.kv_set_text("email_historique", json.dumps(historique, ensure_ascii=False, indent=2))


_NB_TRAVAILLEURS_EMAIL = 3  # plusieurs threads : un envoi lent (ex. piece jointe) n'en retarde pas un autre


def _travailleur_email():
    while True:
        tache = _EMAIL_QUEUE.get()
        try:
            tache()
        except Exception as e:
            try:
                journaliser("ENVOI EMAIL ARRIERE-PLAN ECHEC", str(e))
            except Exception:
                pass
        finally:
            _EMAIL_QUEUE.task_done()


for _ in range(_NB_TRAVAILLEURS_EMAIL):
    threading.Thread(target=_travailleur_email, daemon=True).start()


# Acces a Internet pour la creation de compte / le mot de passe oublie (code envoye par
# email) : on teste le serveur SMTP lui-meme, avec la meme connexion que l'envoi reel.
# Resultat garde 60 s s'il est positif, 2 s seulement s'il est negatif.
_INTERNET = {"ok": None, "date": float("-inf")}
_VERROU_INTERNET = threading.Lock()
DELAI_TEST_INTERNET = 10.0  # couvre un DNS lent et 2 pertes de paquets ; repond des la 1re connexion etablie
DUREE_INTERNET_OK = 60.0
DUREE_INTERNET_KO = 2.0


def internet_disponible() -> bool:
    with _VERROU_INTERNET:
        ok = _INTERNET["ok"]
        if ok is not None and time.monotonic() - _INTERNET["date"] < (DUREE_INTERNET_OK if ok else DUREE_INTERNET_KO):
            return ok
        try:
            connexion_tcp(EMAIL_SMTP_HOST_FIXE, EMAIL_SMTP_PORT_FIXE, DELAI_TEST_INTERNET).close()
            ok = True
        except OSError:
            ok = False
        _INTERNET.update(ok=ok, date=time.monotonic())
        return ok


def signaler_internet_indisponible():
    with _VERROU_INTERNET:
        _INTERNET.update(ok=False, date=time.monotonic())


def envoyer_email_reel(destinataire: str, sujet: str, corps: str, s: Optional[dict] = None,
                        pieces_jointes: Optional[list] = None, corps_html: Optional[str] = None) -> dict:
    """Envoie reellement un email via SMTP. Leve une exception si ca echoue (appelant responsable).
    destinataire peut contenir plusieurs adresses separees par des virgules/points-virgules.
    pieces_jointes : liste optionnelle de tuples (nom_fichier, octets) — utilisee notamment
    pour joindre les rapports Excel (produits / clients / mouvements de stock)."""
    s = s or charger_parametres_email()
    if not s.get("actif") or not s.get("smtpHost"):
        raise RuntimeError("Le centre email n'est pas configuré ou est désactivé.")
    destinataires = [d.strip() for d in re.split(r"[,;]", destinataire) if d.strip()]
    if not destinataires:
        raise RuntimeError("Aucun destinataire valide.")
    msg = MIMEMultipart()
    msg["From"] = f"{s.get('nomExpediteur') or 'NyvoraStock'} <{s.get('emailEntreprise') or s.get('smtpUser')}>"
    msg["To"] = ", ".join(destinataires)
    msg["Subject"] = sujet
    if s.get("replyTo"):
        msg["Reply-To"] = s["replyTo"]
    corps_final = corps + (f"\n\n--\n{s['signature']}" if s.get("signature") else "")
    if corps_html:
        # Version HTML + version texte : chaque messagerie affiche celle qu'elle sait lire.
        if s.get("signature"):
            signature_html = html_lib.escape(s["signature"]).replace("\n", "<br>")
            corps_html = corps_html.replace("</body>", f'<p style="max-width:600px;margin:0 auto 24px;color:#5b6b80;font-size:12.5px;font-family:Segoe UI,Arial,sans-serif;">{signature_html}</p></body>')
        alternative = MIMEMultipart("alternative")
        alternative.attach(MIMEText(corps_final, "plain", "utf-8"))
        alternative.attach(MIMEText(corps_html, "html", "utf-8"))
        msg.attach(alternative)
    else:
        msg.attach(MIMEText(corps_final, "plain", "utf-8"))
    for nom_fichier, octets in (pieces_jointes or []):
        piece = MIMEApplication(octets, Name=nom_fichier)
        piece["Content-Disposition"] = f'attachment; filename="{nom_fichier}"'
        msg.attach(piece)
    srv = _smtp_connect(s)
    try:
        srv.sendmail(s.get("smtpUser") or s.get("emailEntreprise"), destinataires, msg.as_string())
    finally:
        try:
            srv.quit()
        except (smtplib.SMTPException, OSError):
            srv.close()  # message deja accepte par le serveur : une fin de session ratee n'est pas un echec d'envoi
    return {"ok": True}


def envoyer_email_evenement(sujet: str, corps: str, destinataire: Optional[str] = None,
                            corps_html: Optional[str] = None):
    """Envoi 'best effort' declenche par un evenement metier. Ne bloque JAMAIS la requete
    HTTP en cours ni le verrou global LOCK : cette fonction se contente de deposer le job
    dans _EMAIL_QUEUE (quasi instantane) — le veritable envoi SMTP (reseau) est execute par
    un thread d'arriere-plan, voir plus haut. Ne leve jamais d'exception : un email non
    configure ou en echec ne doit jamais casser l'action metier principale."""
    try:
        s = charger_parametres_email()
        if not s.get("actif") or not s.get("smtpHost"):
            return
        dest = destinataire or s.get("emailEntreprise")
        if not dest:
            return

        def _tache_envoi():
            envoyer_email_reel(dest, sujet, corps, s, corps_html=corps_html)

        _EMAIL_QUEUE.put(_tache_envoi)
    except Exception as e:
        try:
            journaliser("ENVOI EMAIL AUTOMATIQUE ECHEC", str(e))
        except Exception:
            pass


PIED_EMAIL_AUTOMATIQUE = "Message envoyé automatiquement par NyvoraStock."
PIED_EMAIL_MANUEL = "Message envoyé depuis NyvoraStock."


def email_html(titre: str, introduction: str, sections: list, conclusion: str = "", code: Optional[str] = None,
               message: str = "", pied: str = PIED_EMAIL_AUTOMATIQUE) -> str:
    """Modele unique de TOUS les emails NyvoraStock (styles en ligne : Gmail/Outlook
    ignorent les feuilles de style). sections = [(titre, [(libelle, valeur), ...]), ...] ;
    code = code de verification mis en avant ; message = texte libre (email redige a la main)."""
    e = html_lib.escape
    blocs = ""
    for titre_section, lignes in sections:
        lignes_html = "".join(
            f'<tr><td style="padding:9px 14px;color:#5b6b80;border-bottom:1px solid #edf1f6;">{e(str(libelle))}</td>'
            f'<td style="padding:9px 14px;text-align:right;font-weight:600;color:#17222f;border-bottom:1px solid #edf1f6;">{e(str(valeur))}</td></tr>'
            for libelle, valeur in lignes)
        blocs += (f'<h3 style="margin:22px 0 8px;font-size:14px;color:#10263f;">{e(titre_section)}</h3>'
                  f'<table role="presentation" width="100%" cellspacing="0" cellpadding="0" '
                  f'style="border-collapse:collapse;font-size:13px;border:1px solid #e2e8f1;">{lignes_html}</table>')
    intro = f'<p style="margin:0;color:#5b6b80;font-size:13px;line-height:1.5;">{e(introduction)}</p>' if introduction else ""
    texte_libre = (f'<div style="margin:{16 if introduction else 0}px 0 0;color:#17222f;font-size:14px;line-height:1.6;">'
                   f'{e(message).replace(chr(10), "<br>")}</div>') if message else ""
    encadre = (
        '<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin:20px 0 0;border-collapse:collapse;">'
        '<tr><td align="center" style="padding:16px 12px;background:#f4f7fb;border:1px solid #e2e8f1;">'
        '<div style="font-size:12px;color:#5b6b80;">Code de vérification</div>'
        f'<div style="margin-top:6px;padding-left:8px;font-size:30px;font-weight:700;letter-spacing:8px;color:#10263f;'
        f'font-family:Consolas,Menlo,monospace;">{e(code)}</div></td></tr></table>') if code else ""
    fin = f'<p style="margin:20px 0 0;color:#5b6b80;font-size:12.5px;line-height:1.5;">{e(conclusion)}</p>' if conclusion else ""
    return (
        '<!DOCTYPE html><html><body style="margin:0;padding:0;background:#f1f4f9;font-family:Segoe UI,Arial,sans-serif;">'
        '<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#f1f4f9;padding:24px 0;"><tr><td align="center">'
        '<table role="presentation" width="600" cellspacing="0" cellpadding="0" style="max-width:600px;width:100%;">'
        '<tr><td style="background:#10263f;padding:18px 24px;color:#ffffff;font-size:18px;font-weight:700;">Nyvora<span style="color:#5b93db;">Stock</span></td></tr>'
        '<tr><td style="background:#ffffff;padding:24px;border:1px solid #e2e8f1;border-top:none;">'
        f'<h2 style="margin:0 0 6px;font-size:18px;color:#17222f;">{e(titre)}</h2>'
        f'{intro}{texte_libre}{encadre}{blocs}{fin}</td></tr>'
        f'<tr><td style="padding:14px 24px;color:#8a97a8;font-size:11.5px;text-align:center;">{e(pied)}</td></tr>'
        '</table></td></tr></table></body></html>'
    )


def composer_email(titre: str, introduction: str, sections: list, conclusion: str = "",
                   code: Optional[str] = None) -> tuple:
    """(texte, html) d'un email automatique : la version texte reprend le meme contenu pour
    les messageries qui n'affichent pas le HTML."""
    lignes = ["Bonjour,", "", introduction]
    if code:
        lignes += ["", f"Code de vérification NyvoraStock : {code}"]
    for titre_section, rangees in sections:
        lignes += ["", titre_section.upper()] + [f"{libelle} : {valeur}" for libelle, valeur in rangees]
    if conclusion:
        lignes += ["", conclusion]
    lignes += ["", PIED_EMAIL_AUTOMATIQUE]
    return "\n".join(lignes), email_html(titre, introduction, sections, conclusion, code=code)


def email_alerte_stock(produit: dict, niveau: str) -> tuple:
    """(sujet, texte, html) de l'alerte « rupture » ou « stock critique » d'un produit."""
    rupture = niveau == "RUPTURE"
    titre = "Rupture de stock" if rupture else "Stock critique"
    introduction = (f"Le produit « {produit['nom']} » nécessite votre attention : "
                    + ("son stock est épuisé." if rupture
                       else f"il n'en reste que {produit['quantite']} unité(s), la moitié de son seuil d'alerte ou moins."))
    lignes = [
        ("Produit", produit["nom"]),
        ("Catégorie", produit.get("categorie") or "—"),
        ("Fournisseur", produit.get("fournisseur") or "—"),
        ("Stock actuel", f"{produit['quantite']} unité(s)"),
        ("Seuil d'alerte / stock maximum", f"{produit.get('quantiteMin', 0)} / {produit.get('quantiteMax', 0)}"),
        ("Date de l'alerte", now_str()),
    ]
    texte, html = composer_email(titre, introduction, [("Fiche du produit", lignes)],
                                 "Pensez à réapprovisionner ce produit depuis le menu Entrée de stock.")
    return f"[NyvoraStock] {titre} : {produit['nom']}", texte, html


def email_nouveau_client(client: dict, auteur: str) -> tuple:
    lignes = [
        ("Client", client["nom"]),
        ("Type", client.get("type") or "—"),
        ("Téléphone", client.get("telephone") or "—"),
        ("Email", client.get("email") or "—"),
        ("Siège", client.get("siege") or "—"),
    ]
    lignes += [(libelle, client[cle]) for cle, libelle in (("boitePostale", "Boîte postale"), ("rccm", "RCCM"),
                                                          ("niu", "NIU"), ("contribuable", "Contribuable"),
                                                          ("web", "Site web")) if client.get(cle)]
    lignes.append(("Ajouté par", f"{auteur}, le {now_str()}"))
    texte, html = composer_email("Nouveau client ajouté", "Un nouveau client vient d'être enregistré dans NyvoraStock.",
                                 [("Fiche du client", lignes)])
    return f"[NyvoraStock] Nouveau client : {client['nom']}", texte, html


def email_nouveau_fournisseur(fournisseur: dict, auteur: str) -> tuple:
    lignes = [
        ("Fournisseur", fournisseur["nom"]),
        ("Ville", fournisseur.get("ville") or "—"),
        ("Adresse", fournisseur.get("adresse") or "—"),
        ("Téléphone", fournisseur.get("telephone") or "—"),
        ("Email", fournisseur.get("email") or "—"),
        ("Ajouté par", f"{auteur}, le {now_str()}"),
    ]
    texte, html = composer_email("Nouveau fournisseur ajouté",
                                 "Un nouveau fournisseur vient d'être enregistré dans NyvoraStock.",
                                 [("Fiche du fournisseur", lignes)])
    return f"[NyvoraStock] Nouveau fournisseur : {fournisseur['nom']}", texte, html


def email_achat(mouvement: dict, produit: dict) -> tuple:
    lignes = [
        ("Produit", mouvement["produitNom"]),
        ("Quantité reçue", f"{mouvement['quantite']} unité(s)"),
        ("Fournisseur", mouvement.get("fournisseur") or "—"),
        ("Coût unitaire", fcfa(mouvement.get("prixAchatUnitaire"))),
        ("Coût total", fcfa(mouvement.get("coutTotal"))),
        ("Stock après l'entrée", f"{produit['quantite']} unité(s)"),
        ("Enregistré par", f"{mouvement.get('utilisateur') or 'système'}, le {mouvement['dateHeure']}"),
    ]
    texte, html = composer_email("Achat effectué", "Une entrée de stock (achat) vient d'être enregistrée dans NyvoraStock.",
                                 [("Détail de l'achat", lignes)])
    return f"[NyvoraStock] Achat effectué : {mouvement['produitNom']}", texte, html


def email_code_inscription(username: str, email: str, role: str, code: str) -> tuple:
    lignes = [("Identifiant", username), ("Type de compte", role), ("Adresse email", email),
              ("Validité du code", f"{CODE_DUREE_SECONDES // 60} minutes")]
    texte, html = composer_email(
        "Vérification de ton adresse email",
        "Voici ton code de vérification pour ta demande de création de compte NyvoraStock.",
        [("Ta demande", lignes)],
        "Saisis ce code sur l'écran de connexion pour continuer. Ton compte sera actif après validation par un "
        "administrateur. Si tu n'es pas à l'origine de cette demande, ignore simplement cet email.",
        code=code)
    return "[NyvoraStock] Code de vérification pour ta création de compte", texte, html


def email_code_mot_de_passe(username: str, code: str) -> tuple:
    texte, html = composer_email(
        "Réinitialisation du mot de passe",
        "Voici ton code de vérification pour choisir un nouveau mot de passe NyvoraStock.",
        [("Ta demande", [("Compte", username), ("Validité du code", f"{CODE_DUREE_SECONDES // 60} minutes")])],
        "Saisis ce code sur l'écran de connexion pour choisir ton nouveau mot de passe. Si tu n'es pas à "
        "l'origine de cette demande, ignore simplement cet email : ton mot de passe actuel reste inchangé.",
        code=code)
    return "[NyvoraStock] Code de vérification pour ta réinitialisation de mot de passe", texte, html


def _notifier(reglage: str, fabrique, *args):
    """Email automatique si son reglage est coche dans Parametres > Email. Ne leve jamais :
    un email en echec ne doit pas annuler l'action (ajout, mouvement de stock...) qui le declenche."""
    try:
        s = charger_parametres_email()
        if not s.get("actif") or not s.get(reglage):
            return
        sujet, texte, html = fabrique(*args)
        envoyer_email_evenement(sujet, texte, corps_html=html)
    except Exception as e:
        try:
            journaliser("ENVOI EMAIL AUTOMATIQUE ECHEC", f"{reglage} : {e}")
        except Exception:
            pass


def notifier_alerte_stock(produit: dict, niveau: str):
    _notifier("notifierStockFaible", email_alerte_stock, produit, niveau)


def notifier_nouveau_client(client: dict, auteur: str):
    _notifier("notifierNouveauClient", email_nouveau_client, client, auteur)


def notifier_nouveau_fournisseur(fournisseur: dict, auteur: str):
    _notifier("notifierNouveauFournisseur", email_nouveau_fournisseur, fournisseur, auteur)


def notifier_achat(mouvement: dict, produit: dict):
    _notifier("notifierAchat", email_achat, mouvement, produit)


def email_nouveau_produit(produit: dict, auteur: str) -> tuple:
    """(sujet, texte, html) de la notification « nouveau produit »."""
    pa, pv, q = produit.get("prixAchat") or 0, produit.get("prixVente") or 0, produit.get("quantite") or 0
    marge = f"{fcfa(pv - pa)}" + (f" ({(pv - pa) / pv * 100:.1f} %)".replace(".", ",") if pv else "")
    lignes = [
        ("Produit", produit["nom"]),
        ("Catégorie", produit.get("categorie") or "—"),
        ("Fournisseur", produit.get("fournisseur") or "—"),
        ("Quantité initiale", f"{q} unité(s)"),
        ("Prix d'achat", fcfa(pa)),
        ("Prix de vente", fcfa(pv)),
        ("Marge unitaire", marge),
        ("Valeur du stock (achat)", fcfa(pa * q)),
        ("Seuil d'alerte / stock maximum", f"{produit.get('quantiteMin', 0)} / {produit.get('quantiteMax', 0)}"),
        ("Ajouté par", f"{auteur}, le {produit.get('dateAjout') or now_str()}"),
    ]
    sujet = f"[NyvoraStock] Nouveau produit : {produit['nom']}"
    texte = "\n".join(["Bonjour,", "", "Un nouveau produit vient d'être ajouté dans NyvoraStock.", ""]
                      + [f"{libelle} : {valeur}" for libelle, valeur in lignes]
                      + ["", "Ce message a été envoyé automatiquement par NyvoraStock."])
    html = email_html("Nouveau produit ajouté", "Un nouveau produit vient d'être ajouté dans NyvoraStock.",
                      [("Fiche du produit", lignes)])
    return sujet, texte, html


def notifier_nouveau_produit(produit: dict, auteur: str):
    s = charger_parametres_email()
    if not s.get("notifierNouveauProduit"):
        return
    sujet, texte, html = email_nouveau_produit(produit, auteur)
    envoyer_email_evenement(sujet, texte, destinataire=s.get("notifProduitsDestinataires") or None, corps_html=html)


def _destinataires_rapports(s: dict) -> str:
    return s.get("rapportsDestinataires") or s.get("emailEntreprise") or ""


def envoyer_rapport_programme(s: Optional[dict] = None, frequence: Optional[str] = None,
                              periode_terminee: bool = False) -> dict:
    """Genere et envoie immediatement le rapport Excel. Envoi automatique
    (periode_terminee=True) : derniere periode complete ; bouton 'Envoyer maintenant' :
    periode en cours jusqu'a maintenant (voir excel._bornes_periode)."""
    s = s or charger_parametres_email()
    if not s.get("actif") or not s.get("smtpHost"):
        raise RuntimeError("Le centre email n'est pas configuré ou est désactivé.")
    freq = frequence or s.get("rapportsFrequence", "quotidien")
    dest = _destinataires_rapports(s)
    if not dest:
        raise RuntimeError("Aucun destinataire configuré pour les rapports automatiques.")
    octets, nom_fichier, libelle_periode, compteurs = generer_rapport_excel(
        freq, s.get("rapportsInclureProduits", True), s.get("rapportsInclureClients", True),
        s.get("rapportsInclureMouvements", True), periode_terminee=periode_terminee,
    )
    libelle_freq = {"quotidien": "journalier", "hebdomadaire": "hebdomadaire", "mensuel": "mensuel"}.get(freq, freq)
    sujet = f"[NyvoraStock] Rapport {libelle_freq} — {libelle_periode}"
    sections = []
    if "produits" in compteurs:
        sections.append(("Stock", [
            ("Produits référencés", compteurs["produits"]),
            ("Valeur du stock (prix d'achat)", fcfa(compteurs["valeur_stock"])),
            ("Produits en rupture", compteurs["ruptures"]),
            ("Produits en stock faible", compteurs["stock_faible"]),
        ]))
    if "clients" in compteurs:
        sections.append(("Clients", [
            ("Clients enregistrés", compteurs["clients"]),
            ("Reste à encaisser", fcfa(compteurs["reste_clients"])),
        ]))
    if "entrees" in compteurs:
        sections.append(("Entrées de stock (achats)", [
            ("Mouvements", compteurs["entrees"]),
            ("Unités entrées", compteurs["qte_entree"]),
            ("Coût total des achats", fcfa(compteurs["cout_entrees"])),
        ]))
        sections.append(("Sorties de stock (ventes / retraits)", [
            ("Mouvements", compteurs["sorties"]),
            ("Unités sorties", compteurs["qte_sortie"]),
            ("Valeur des sorties (prix de vente)", fcfa(compteurs["valeur_sorties"])),
            ("Coût d'achat des marchandises sorties", fcfa(compteurs["cout_sorties"])),
            ("Marge brute", fcfa(compteurs["marge"])),
        ]))
    introduction = f"Rapport {libelle_freq} NyvoraStock — période : {libelle_periode}."
    conclusion = ("Le détail ligne par ligne se trouve dans le fichier Excel joint"
                  + (" (feuilles « Entrées de stock » et « Sorties de stock »)." if "entrees" in compteurs else "."))
    lignes_corps = ["Bonjour,", "", f"Veuillez trouver ci-joint le rapport {libelle_freq} NyvoraStock.",
                    f"Période : {libelle_periode}"]
    for titre_section, lignes in sections:
        lignes_corps += ["", titre_section.upper()] + [f"- {libelle} : {valeur}" for libelle, valeur in lignes]
    lignes_corps += ["", conclusion, "", "Ce message a été généré automatiquement par NyvoraStock."]
    envoyer_email_reel(dest, sujet, "\n".join(lignes_corps), s, pieces_jointes=[(nom_fichier, octets)],
                       corps_html=email_html(f"Rapport {libelle_freq}", introduction, sections, conclusion))
    db.kv_set_text(f"rapports_dernier_envoi_{freq}", datetime.now().isoformat())
    journaliser("RAPPORT AUTOMATIQUE ENVOYÉ", f"{libelle_freq} → {dest}")
    libelle_freq_en = {"quotidien": "daily", "hebdomadaire": "weekly", "mensuel": "monthly"}.get(freq, freq)
    creer_notification("SYSTEME", "email", f"Rapport {libelle_freq} envoyé", f"Envoyé à {dest} — {libelle_periode}",
                        titre_en=f"{libelle_freq_en.capitalize()} report sent", message_en=f"Sent to {dest} — {libelle_periode}")
    return {"ok": True, "destinataire": dest, "fichier": nom_fichier}


def _rapport_est_du(s: dict, frequence: str) -> bool:
    """Determine si le rapport de cette frequence doit partir maintenant : l'heure
    programmee (rapportsHeure) doit etre depassee pour la periode en cours, et
    aucun envoi n'a deja eu lieu pour cette periode."""
    if s.get("rapportsFrequence") != frequence:
        return False
    maintenant = datetime.now()
    try:
        heure_h, heure_m = [int(x) for x in (s.get("rapportsHeure") or "07:00").split(":")]
    except Exception:
        heure_h, heure_m = 7, 0
    heure_programmee = maintenant.replace(hour=heure_h, minute=heure_m, second=0, microsecond=0)
    if maintenant < heure_programmee:
        return False
    if frequence == "hebdomadaire" and maintenant.weekday() != 0:
        # envoi hebdomadaire fixé au lundi
        return False
    if frequence == "mensuel" and maintenant.day != 1:
        # envoi mensuel fixé au 1er du mois
        return False
    derniere = db.kv_get_text(f"rapports_dernier_envoi_{frequence}")
    if derniere:
        try:
            derniere_dt = datetime.fromisoformat(derniere)
        except Exception:
            derniere_dt = None
        if derniere_dt is not None:
            if frequence == "quotidien" and derniere_dt.date() == maintenant.date():
                return False
            if frequence == "hebdomadaire" and (maintenant - derniere_dt).days < 6:
                return False
            if frequence == "mensuel" and derniere_dt.month == maintenant.month and derniere_dt.year == maintenant.year:
                return False
    return True


def _boucle_rapports_automatiques():
    """Verifie chaque minute si le rapport Excel programme (quotidien / hebdomadaire
    / mensuel) doit partir, d'apres l'heure choisie dans Centre Email -> Rapports
    automatiques. Tourne dans un thread d'arriere-plan, sur le meme modele que la
    sauvegarde automatique (_boucle_sauvegarde_automatique) : ne necessite donc pas
    que l'application soit ouverte a l'heure precise, tant qu'elle tourne au moment
    ou l'heure programmee est atteinte."""
    while True:
        time.sleep(60)
        try:
            s = charger_parametres_email()
            if not s.get("rapportsAutoActif") or not s.get("actif") or not s.get("smtpHost"):
                continue
            for frequence in ("quotidien", "hebdomadaire", "mensuel"):
                if _rapport_est_du(s, frequence):
                    envoyer_rapport_programme(s, frequence, periode_terminee=True)
        except Exception as e:
            try:
                journaliser("RAPPORT AUTOMATIQUE ECHEC", f"[auto] {e}")
            except Exception:
                pass


def _demarrer_rapports_automatiques():
    threading.Thread(target=_boucle_rapports_automatiques, daemon=True).start()


def _decoder_entete(valeur) -> str:
    if not valeur:
        return ""
    parts = decode_header(valeur)
    out = []
    for txt, enc in parts:
        if isinstance(txt, bytes):
            out.append(txt.decode(enc or "utf-8", errors="replace"))
        else:
            out.append(txt)
    return "".join(out)


def _recuperer_corps_texte_seul(imp, uid_bytes: bytes, msg_entetes) -> str:
    """Ne telecharge que la partie texte du message (pas les pieces jointes), pour eviter
    de faire transiter plusieurs Mo de donnees inutiles quand on veut juste afficher le
    texte d'un mail. Se rabat sur un fetch complet (RFC822) uniquement si le decoupage par
    BODYSTRUCTURE echoue (formats de serveur IMAP non standards)."""
    try:
        if msg_entetes.get_content_maintype() != "multipart":
            # Message simple (non multipart) : le corps est directement la partie "1".
            status, part_data = imp.fetch(uid_bytes, "(BODY.PEEK[1])")
            if status == "OK" and part_data and part_data[0] and part_data[0][1]:
                return part_data[0][1].decode(msg_entetes.get_content_charset() or "utf-8", errors="replace")
    except Exception:
        pass
    # Repli fiable : telechargement complet puis extraction de la partie texte/plain.
    status, msg_data = imp.fetch(uid_bytes, "(RFC822)")
    if status != "OK" or not msg_data or not msg_data[0]:
        return ""
    msg = email_lib.message_from_bytes(msg_data[0][1])
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain":
                payload = part.get_payload(decode=True)
                if payload:
                    return payload.decode(part.get_content_charset() or "utf-8", errors="replace")
        return ""
    payload = msg.get_payload(decode=True)
    if not payload:
        return ""
    return payload.decode(msg.get_content_charset() or "utf-8", errors="replace")
