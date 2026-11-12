"""Endpoints HTTP : emails."""

from fastapi import FastAPI, HTTPException, Request, Query
import db
import email as email_lib
import imaplib

from fastapi import APIRouter

from app.core import LOCK, _current_actor, creer_notification, journaliser, require_admin
from app.schemas import EmailEnvoiIn, EmailSettingsIn
from app.services.emailing import (
    PIED_EMAIL_MANUEL,
    _decoder_entete,
    _message_erreur_auth,
    _mot_de_passe_email,
    _recuperer_corps_texte_seul,
    _smtp_connect,
    ajouter_historique_email,
    charger_historique_email,
    charger_parametres_email,
    email_html,
    email_nouveau_produit,
    envoyer_email_reel,
    envoyer_rapport_programme,
    sauvegarder_parametres_email,
)

router = APIRouter()


@router.get("/api/email/settings")
def get_email_settings(request: Request):
    require_admin(request)
    s = charger_parametres_email()
    return {k: v for k, v in s.items() if k != "motDePasseChiffre"}


@router.put("/api/email/settings")
def put_email_settings(request: Request, body: EmailSettingsIn):
    require_admin(request)
    with LOCK, db.transaction():
        current = charger_parametres_email()
        data = body.model_dump()
        # Nettoyage des identifiants/emails : on retire les espaces en debut/fin qui viennent
        # souvent d'un copier-coller et provoquent des echecs d'authentification silencieux.
        for champ in ("emailEntreprise", "replyTo"):
            if champ in data and isinstance(data[champ], str):
                data[champ] = data[champ].strip()
        current.update(data)
        sauvegarder_parametres_email(current)
        journaliser("PARAMETRES EMAIL", f"Configuration mise a jour (actif={current['actif']})")
        creer_notification("SYSTEME", "email", "Paramètres email mis à jour",
                            f"La configuration du centre email a été modifiée par {_current_actor['name']}.",
                            titre_en="Email settings updated",
                            message_en=f"The Email center configuration was changed by {_current_actor['name']}.")
        return {k: v for k, v in current.items() if k != "motDePasseChiffre"}


@router.post("/api/email/test-connection")
def test_connexion_email(request: Request):
    require_admin(request)
    s = charger_parametres_email()
    if not s.get("smtpHost"):
        raise HTTPException(400, "Renseignez au moins l'hôte SMTP avant de tester la connexion.")
    resultat = {"smtp": None, "imap": None}
    try:
        srv = _smtp_connect(s)
        srv.noop()
        srv.quit()
        resultat["smtp"] = {"ok": True, "message": f"Connexion SMTP à {s['smtpHost']}:{s['smtpPort']} réussie."}
    except Exception as e:
        resultat["smtp"] = {"ok": False, "message": f"Échec de connexion SMTP : {_message_erreur_auth(s['smtpHost'], e)}"}
    if s.get("imapHost"):
        try:
            mdp = _mot_de_passe_email(s)
            imp = imaplib.IMAP4_SSL(s["imapHost"], int(s["imapPort"]), timeout=12)
            if s.get("imapUser"):
                imp.login(s["imapUser"], mdp)
            imp.logout()
            resultat["imap"] = {"ok": True, "message": f"Connexion IMAP à {s['imapHost']}:{s['imapPort']} réussie."}
        except Exception as e:
            resultat["imap"] = {"ok": False, "message": f"Échec de connexion IMAP : {_message_erreur_auth(s['imapHost'], e)}"}
    journaliser("TEST CONNEXION EMAIL", f"smtp_ok={resultat['smtp']['ok']}")
    return resultat


@router.get("/api/email/historique")
def get_historique_email(request: Request, email: str = ""):
    """Historique des emails envoyes (et des reponses) a une adresse donnee — utilise
    dans la fiche client pour retrouver les echanges avec un client precis."""
    require_admin(request)
    historique = charger_historique_email()
    email = (email or "").strip().lower()
    if not email:
        return []
    resultat = [h for h in historique if email in (h.get("destinataire") or "").lower()]
    resultat.sort(key=lambda h: h.get("id", 0), reverse=True)
    return resultat


@router.post("/api/email/send")
def envoyer_email_endpoint(request: Request, body: EmailEnvoiIn):
    require_admin(request)
    s = charger_parametres_email()
    try:
        envoyer_email_reel(body.destinataire, body.sujet, body.corps, s,
                           corps_html=email_html(body.sujet, "", [], message=body.corps, pied=PIED_EMAIL_MANUEL))
    except Exception as e:
        journaliser("ENVOI EMAIL ECHEC", f"{body.destinataire} : {e}")
        raise HTTPException(400, f"Échec de l'envoi : {e}")
    journaliser("ENVOI EMAIL", f"À {body.destinataire} : {body.sujet}")
    creer_notification("SYSTEME", "email", "Email envoyé", f"À {body.destinataire} — {body.sujet}",
                        titre_en="Email sent", message_en=f"To {body.destinataire} — {body.sujet}")
    ajouter_historique_email(body.destinataire, body.sujet, body.corps, body.estReponse)
    return {"ok": True}


@router.post("/api/email/notification-produit/test")
def tester_notification_produit(request: Request):
    """Envoie un exemple de la notification « nouveau produit » (avec le dernier produit ajouté)."""
    require_admin(request)
    s = charger_parametres_email()
    produits = db.charger_produits()
    if not produits:
        raise HTTPException(400, "Ajoutez d'abord un produit pour recevoir un exemple de notification.")
    dest = s.get("notifProduitsDestinataires") or s.get("emailEntreprise")
    if not dest:
        raise HTTPException(400, "Aucun destinataire : renseignez un destinataire ou l'email de l'entreprise.")
    sujet, texte, html = email_nouveau_produit(max(produits, key=lambda p: p["id"]), _current_actor["name"])
    try:
        envoyer_email_reel(dest, "[Exemple] " + sujet, texte, s, corps_html=html)
    except Exception as e:
        raise HTTPException(400, f"Échec de l'envoi de l'exemple : {e}")
    return {"ok": True, "destinataire": dest}


@router.post("/api/email/rapports-programmes/test")
def tester_rapport_programme(request: Request):
    """Génère et envoie immédiatement un rapport (bouton 'Envoyer maintenant'),
    avec la fréquence actuellement sélectionnée dans les paramètres."""
    require_admin(request)
    s = charger_parametres_email()
    try:
        resultat = envoyer_rapport_programme(s)
    except Exception as e:
        journaliser("RAPPORT AUTOMATIQUE ECHEC", str(e))
        raise HTTPException(400, f"Échec de l'envoi du rapport : {e}")
    return resultat


@router.get("/api/email/inbox")
def lire_boite_reception(request: Request, limite: int = 25):
    require_admin(request)
    s = charger_parametres_email()
    if not s.get("imapHost"):
        raise HTTPException(400, "Aucun serveur IMAP configuré. Renseignez-le dans les paramètres email.")
    mdp = _mot_de_passe_email(s)
    try:
        imp = imaplib.IMAP4_SSL(s["imapHost"], int(s["imapPort"]), timeout=15)
        imp.login(s.get("imapUser") or s.get("smtpUser"), mdp)
        imp.select("INBOX")
        status, data = imp.search(None, "ALL")
        if status != "OK":
            raise RuntimeError("Recherche IMAP échouée.")
        uids = data[0].split()[-limite:]
        messages = []
        for uid in reversed(uids):
            status, msg_data = imp.fetch(uid, "(RFC822.HEADER FLAGS)")
            if status != "OK" or not msg_data or not msg_data[0]:
                continue
            raw_header = msg_data[0][1]
            msg = email_lib.message_from_bytes(raw_header)
            flags_raw = imp.fetch(uid, "(FLAGS)")[1]
            flags = str(flags_raw[0]) if flags_raw and flags_raw[0] else ""
            messages.append({
                "uid": uid.decode(), "de": _decoder_entete(msg.get("From")),
                "sujet": _decoder_entete(msg.get("Subject")), "date": msg.get("Date", ""),
                "lu": "\\Seen" in flags,
            })
        imp.logout()
        return messages
    except imaplib.IMAP4.error as e:
        raise HTTPException(400, f"Échec d'authentification ou de lecture IMAP : {e}")
    except Exception as e:
        raise HTTPException(400, f"Impossible de contacter le serveur IMAP : {e}")


@router.get("/api/email/inbox/{uid}")
def lire_message(request: Request, uid: str):
    require_admin(request)
    s = charger_parametres_email()
    if not s.get("imapHost"):
        raise HTTPException(400, "Aucun serveur IMAP configuré.")
    mdp = _mot_de_passe_email(s)
    try:
        imp = imaplib.IMAP4_SSL(s["imapHost"], int(s["imapPort"]), timeout=15)
        imp.login(s.get("imapUser") or s.get("smtpUser"), mdp)
        imp.select("INBOX")
        # On ne recupere que les en-tetes d'abord (rapide, quelques centaines d'octets) :
        # ils suffisent pour l'affichage et pour savoir si le message est multipart.
        status, hdr_data = imp.fetch(uid.encode(), "(BODY.PEEK[HEADER])")
        if status != "OK" or not hdr_data or not hdr_data[0]:
            raise HTTPException(404, "Message introuvable.")
        msg_entetes = email_lib.message_from_bytes(hdr_data[0][1])
        corps = _recuperer_corps_texte_seul(imp, uid.encode(), msg_entetes)
        imp.store(uid.encode(), "+FLAGS", "\\Seen")
        imp.logout()
        return {"uid": uid, "de": _decoder_entete(msg_entetes.get("From")), "a": _decoder_entete(msg_entetes.get("To")),
                "sujet": _decoder_entete(msg_entetes.get("Subject")), "date": msg_entetes.get("Date", ""), "corps": corps}
    except imaplib.IMAP4.error as e:
        raise HTTPException(400, f"Échec IMAP : {e}")


@router.delete("/api/email/inbox/{uid}")
def supprimer_message(request: Request, uid: str):
    require_admin(request)
    s = charger_parametres_email()
    if not s.get("imapHost"):
        raise HTTPException(400, "Aucun serveur IMAP configuré.")
    mdp = _mot_de_passe_email(s)
    try:
        imp = imaplib.IMAP4_SSL(s["imapHost"], int(s["imapPort"]), timeout=15)
        imp.login(s.get("imapUser") or s.get("smtpUser"), mdp)
        imp.select("INBOX")
        imp.store(uid.encode(), "+FLAGS", "\\Deleted")
        imp.expunge()
        imp.logout()
        return {"ok": True}
    except imaplib.IMAP4.error as e:
        raise HTTPException(400, f"Échec IMAP : {e}")
