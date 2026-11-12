"""Endpoints HTTP : auth."""

from fastapi import FastAPI, HTTPException, Request, Query
from fastapi.responses import JSONResponse
import db
import secrets
import smtplib

from fastapi import APIRouter

from app import config
from app.core import (
    LOCK,
    SESSIONS,
    _current_actor,
    _generer_code_verification,
    _stocker_code,
    _verifier_code,
    aucun_autre_administrateur,
    charger_comptes,
    charger_demandes,
    creer_notification,
    creer_session,
    current_user,
    enregistrer_echec_tentative,
    hash_password,
    journaliser,
    next_id,
    now_str,
    reinitialiser_tentatives,
    sauvegarder_comptes,
    sauvegarder_demandes,
    valider_email,
    valider_mot_de_passe,
    verifier_limite_tentatives,
    verify_password,
)
from app.schemas import (
    ChangePasswordIn,
    ForgotConfirmerIn,
    ForgotEnvoyerCodeIn,
    LoginIn,
    RegisterConfirmerIn,
    RegisterEnvoyerCodeIn,
)
from app.services.emailing import (
    email_code_inscription,
    email_code_mot_de_passe,
    envoyer_email_reel,
    internet_disponible,
    signaler_internet_indisponible,
)
from app.services.ia import _role_en

router = APIRouter()

ROLES_INSCRIPTION = ("Opérateur", "Administrateur")

MESSAGE_INTERNET_INDISPONIBLE = ("Connexion Internet indisponible : le code de vérification ne peut pas être envoyé "
                                 "par email. Vérifiez la connexion Internet puis réessayez.")


def _reponse_internet_indisponible() -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": MESSAGE_INTERNET_INDISPONIBLE, "code": "INTERNET_INDISPONIBLE"})


def _erreur_reseau(e: Exception) -> bool:
    # smtplib.SMTPException herite d'OSError : un refus d'identifiants n'est pas une coupure reseau.
    if isinstance(e, (smtplib.SMTPServerDisconnected, smtplib.SMTPConnectError)):
        return True
    return isinstance(e, OSError) and not isinstance(e, smtplib.SMTPException)


@router.get("/api/auth/connexion-internet")
def connexion_internet():
    """Creation de compte et mot de passe oublie envoient un code par email : l'ecran de
    connexion verifie d'abord que ce serveur (celui qui envoie l'email) a acces a Internet."""
    if config.MODE == "client_local":
        return {"internet": False, "motif": "serveur"}  # reponse locale = Poste Serveur injoignable
    return {"internet": internet_disponible()}


@router.post("/api/auth/login")
def login(body: LoginIn, request: Request):
    username_normalise = body.username.strip().lower()
    verifier_limite_tentatives("login", request, username_normalise)
    comptes = charger_comptes()
    user = next((c for c in comptes if c["username"].lower() == username_normalise), None)
    if not user or not verify_password(body.password, user["salt"], user["hash"]):
        enregistrer_echec_tentative("login", request, username_normalise)
        creer_notification("SYSTEME", "connexion-echec", "Tentative de connexion échouée",
                            f"Identifiant utilisé : « {body.username.strip()} ». Vérifiez qu'il ne s'agit pas d'une tentative non autorisée.",
                            titre_en="Failed login attempt",
                            message_en=f"Username used: \"{body.username.strip()}\". Make sure this isn't an unauthorized attempt.")
        raise HTTPException(401, "Identifiant ou mot de passe incorrect.")
    reinitialiser_tentatives("login", request, username_normalise)
    token = creer_session(user["username"], user["role"])
    _current_actor["name"] = user["username"]
    journaliser("CONNEXION", user["username"])
    creer_notification("SYSTEME", "connexion", "Connexion détectée", f"{user['username']} ({user['role']}) vient de se connecter.",
                        titre_en="Login detected",
                        message_en=f"{user['username']} ({_role_en(user['role'])}) just logged in.")
    _current_actor["name"] = "système"
    return {"token": token, "username": user["username"], "role": user["role"]}


@router.post("/api/auth/logout")
def logout(request: Request):
    token = (request.headers.get("authorization") or "").replace("Bearer ", "").strip()
    SESSIONS.pop(token, None)
    return {"ok": True}


@router.get("/api/auth/me")
def me(request: Request):
    u = current_user(request)
    return {"username": u.get("username"), "role": u.get("role")}


@router.post("/api/auth/change-password")
def change_password(request: Request, body: ChangePasswordIn):
    """Un utilisateur ne peut pas changer son mot de passe instantanément : sa demande
    est enregistrée en attente et ne prend effet qu'après validation par un administrateur
    (Gestion des comptes -> onglet Demandes). EXCEPTION : s'il n'existe aucun AUTRE compte
    Administrateur (poste unique / admin seul), il n'y a personne pour valider -> le nouveau
    mot de passe est appliqué immédiatement."""
    u = current_user(request)
    with LOCK, db.transaction():
        comptes = charger_comptes()
        row = next((c for c in comptes if c["username"] == u["username"]), None)
        if not row:
            raise HTTPException(404, "Compte introuvable.")
        if not verify_password(body.oldPassword, row["salt"], row["hash"]):
            raise HTTPException(401, "Mot de passe actuel incorrect.")
        valider_mot_de_passe(body.newPassword)
        demandes = charger_demandes()
        if any(d["type"] == "MOT_DE_PASSE" and d["username"] == row["username"] and d["statut"] == "EN_ATTENTE" for d in demandes):
            raise HTTPException(400, "Une demande de changement de mot de passe est déjà en attente pour ce compte.")
        salt = secrets.token_hex(16)
        nouveau_hash = hash_password(body.newPassword, salt)

        if aucun_autre_administrateur(comptes, row["username"]):
            row["salt"] = salt
            row["hash"] = nouveau_hash
            sauvegarder_comptes(comptes)
            journaliser("CHANGEMENT MOT DE PASSE (AUCUN AUTRE ADMIN)", row["username"])
            return {"ok": True, "enAttente": False,
                    "message": "Ton mot de passe a été changé immédiatement (aucun autre administrateur n'est disponible pour valider)."}

        demande = {
            "id": next_id(demandes), "type": "MOT_DE_PASSE", "username": row["username"], "salt": salt,
            "hash": nouveau_hash, "role": "", "email": row.get("email", ""),
            "statut": "EN_ATTENTE", "dateCreation": now_str(), "dateTraitement": "", "traitePar": "",
        }
        demandes.append(demande)
        sauvegarder_demandes(demandes)
        journaliser("DEMANDE CHANGEMENT MOT DE PASSE", row["username"])
        creer_notification("SYSTEME", "demande-mdp", "Demande de changement de mot de passe",
                            f"{row['username']} demande à changer son mot de passe. Validation requise dans Gestion des comptes.",
                            titre_en="Password change request",
                            message_en=f"{row['username']} is requesting a password change. Approval required in Account management.")
        return {"ok": True, "enAttente": True,
                "message": "Ta demande a été envoyée. Le nouveau mot de passe ne sera actif qu'après validation par un administrateur."}


@router.post("/api/auth/register/envoyer-code")
def register_envoyer_code(body: RegisterEnvoyerCodeIn, request: Request):
    """Étape 1 de l'inscription : vérifie l'identifiant/mot de passe et envoie un code
    à 6 chiffres à l'adresse email fournie, pour prouver que l'utilisateur en a bien
    l'usage avant d'aller plus loin."""
    verifier_limite_tentatives("register", request)
    if not internet_disponible():
        return _reponse_internet_indisponible()
    username = body.username.strip()
    if not username or len(username) < 3:
        raise HTTPException(400, "L'identifiant doit faire au moins 3 caractères.")
    email = valider_email(body.email)
    valider_mot_de_passe(body.password)
    if body.role not in ROLES_INSCRIPTION:
        raise HTTPException(400, "Type de compte invalide.")
    with LOCK, db.transaction():
        comptes = charger_comptes()
        if any(c["username"].lower() == username.lower() for c in comptes):
            raise HTTPException(400, "Ce nom d'utilisateur existe déjà.")
        demandes = charger_demandes()
        if any(d["type"] == "INSCRIPTION" and d["username"].lower() == username.lower() and d["statut"] == "EN_ATTENTE" for d in demandes):
            raise HTTPException(400, "Une demande d'inscription est déjà en attente pour cet identifiant.")
        salt = secrets.token_hex(16)
        code = _generer_code_verification()
    # PERFORMANCE : l'envoi SMTP (reseau, potentiellement 1 a 5 secondes) se fait
    # volontairement HORS du bloc "with LOCK" ci-dessus. Le tenir pendant l'envoi
    # bloquerait TOUTE l'application (tous les autres utilisateurs/requetes) le temps
    # de l'aller-retour reseau vers le serveur SMTP.
    try:
        sujet, texte, html = email_code_inscription(username, email, body.role, code)
        envoyer_email_reel(email, sujet, texte, corps_html=html)
    except Exception as e:
        if _erreur_reseau(e):
            signaler_internet_indisponible()
            return _reponse_internet_indisponible()
        raise HTTPException(400, f"Impossible d'envoyer l'email de vérification : {e}")
    _stocker_code("register", username, code, {
        "email": email, "password_salt": salt, "password_hash": hash_password(body.password, salt),
        "role": body.role,
    })
    journaliser("CODE VERIFICATION INSCRIPTION ENVOYE", f"{username} -> {email}")
    return {"ok": True, "message": f"Un code de vérification a été envoyé à {email}."}


@router.post("/api/auth/register/confirmer")
def register_confirmer(body: RegisterConfirmerIn, request: Request):
    """Étape 2 de l'inscription : le code saisi correspond -> la demande d'inscription
    part vers la file d'attente admin, exactement comme avant (le compte n'est créé
    qu'après validation par un administrateur, avec le type de compte choisi)."""
    username = body.username.strip()
    verifier_limite_tentatives("register", request, username.lower())
    entree = _verifier_code("register", username, body.code)
    with LOCK, db.transaction():
        comptes = charger_comptes()
        if any(c["username"].lower() == username.lower() for c in comptes):
            raise HTTPException(400, "Ce nom d'utilisateur existe déjà.")
        demandes = charger_demandes()
        if any(d["type"] == "INSCRIPTION" and d["username"].lower() == username.lower() and d["statut"] == "EN_ATTENTE" for d in demandes):
            raise HTTPException(400, "Une demande d'inscription est déjà en attente pour cet identifiant.")
        demande = {
            "id": next_id(demandes), "type": "INSCRIPTION", "username": username,
            "salt": entree["password_salt"], "hash": entree["password_hash"], "email": entree["email"],
            "role": entree["role"], "statut": "EN_ATTENTE",
            "dateCreation": now_str(), "dateTraitement": "", "traitePar": "",
        }
        demandes.append(demande)
        sauvegarder_demandes(demandes)
        reinitialiser_tentatives("register", request, username.lower())
        _current_actor["name"] = username
        journaliser("DEMANDE INSCRIPTION", f"{username} ({entree['email']}) — {entree['role']}")
        _current_actor["name"] = "système"
        creer_notification("SYSTEME", "demande-inscription", "Nouvelle demande d'inscription",
                            f"« {username} » ({entree['email']}) souhaite créer un compte {entree['role']}. Validation requise dans Gestion des comptes.",
                            titre_en="New registration request",
                            message_en=f"\"{username}\" ({entree['email']}) wants to create an {_role_en(entree['role'])} account. Approval required in Account management.")
        return {"ok": True, "message": "Ton adresse email a été vérifiée. Ta demande d'inscription a été envoyée à un administrateur ; tu pourras te connecter une fois qu'elle sera validée."}


@router.post("/api/auth/forgot-password/envoyer-code")
def forgot_envoyer_code(body: ForgotEnvoyerCodeIn, request: Request):
    """Étape 1 du mot de passe oublié : si l'identifiant et l'email correspondent à un
    compte existant, un code à 6 chiffres est envoyé à cette adresse. Reponse volontairement
    identique en cas de non-correspondance, pour ne pas confirmer l'existence d'un compte."""
    username = body.username.strip()
    verifier_limite_tentatives("forgot", request, username.lower())
    if not internet_disponible():
        return _reponse_internet_indisponible()
    email = valider_email(body.email)
    message_generique = "Si cet identifiant et cette adresse email correspondent à un compte, un code de vérification vient d'être envoyé."
    with LOCK, db.transaction():
        comptes = charger_comptes()
        row = next((c for c in comptes if c["username"].lower() == username.lower()), None)
        if not row or not row.get("email") or row["email"].strip().lower() != email.lower():
            enregistrer_echec_tentative("forgot", request, username.lower())
            return {"ok": True, "message": message_generique}
        demandes = charger_demandes()
        if any(d["type"] == "MOT_DE_PASSE" and d["username"] == row["username"] and d["statut"] == "EN_ATTENTE" for d in demandes):
            raise HTTPException(400, "Une demande de changement de mot de passe est déjà en attente pour ce compte.")
        code = _generer_code_verification()
        row_username, row_email = row["username"], row["email"]
    # PERFORMANCE : meme logique que pour l'inscription — l'envoi SMTP part APRES avoir
    # relache le verrou global, pour ne pas geler le reste de l'application pendant
    # l'aller-retour reseau vers le serveur SMTP.
    try:
        sujet, texte, html = email_code_mot_de_passe(row_username, code)
        envoyer_email_reel(row_email, sujet, texte, corps_html=html)
    except Exception as e:
        if _erreur_reseau(e):
            signaler_internet_indisponible()
            return _reponse_internet_indisponible()
        raise HTTPException(400, f"Impossible d'envoyer l'email de vérification : {e}")
    _stocker_code("forgot", row_username, code, {"email": row_email})
    reinitialiser_tentatives("forgot", request, username.lower())
    journaliser("CODE VERIFICATION MOT DE PASSE ENVOYE", f"{row_username} -> {row_email}")
    return {"ok": True, "message": message_generique}


@router.post("/api/auth/forgot-password/confirmer")
def forgot_confirmer(body: ForgotConfirmerIn, request: Request):
    """Étape 2 du mot de passe oublié : code vérifié -> la demande de changement de mot de
    passe part normalement vers la file d'attente admin (le nouveau mot de passe ne devient
    actif qu'après validation par un administrateur). EXCEPTION CRITIQUE : si aucun AUTRE
    compte Administrateur n'existe (poste unique, compte admin seul), personne ne pourrait
    jamais se connecter pour approuver cette demande -> l'utilisateur resterait bloqué dehors
    pour toujours. Dans ce cas précis, le nouveau mot de passe est appliqué immédiatement."""
    username = body.username.strip()
    verifier_limite_tentatives("forgot", request, username.lower())
    valider_mot_de_passe(body.newPassword)
    entree = _verifier_code("forgot", username, body.code)
    with LOCK, db.transaction():
        comptes = charger_comptes()
        row = next((c for c in comptes if c["username"].lower() == username.lower()), None)
        if not row:
            raise HTTPException(404, "Compte introuvable.")
        demandes = charger_demandes()
        if any(d["type"] == "MOT_DE_PASSE" and d["username"] == row["username"] and d["statut"] == "EN_ATTENTE" for d in demandes):
            raise HTTPException(400, "Une demande de changement de mot de passe est déjà en attente pour ce compte.")
        salt = secrets.token_hex(16)
        nouveau_hash = hash_password(body.newPassword, salt)

        if aucun_autre_administrateur(comptes, row["username"]):
            row["salt"] = salt
            row["hash"] = nouveau_hash
            sauvegarder_comptes(comptes)
            reinitialiser_tentatives("forgot", request, username.lower())
            _current_actor["name"] = row["username"]
            journaliser("MOT DE PASSE REINITIALISE (AUCUN AUTRE ADMIN)", row["username"])
            _current_actor["name"] = "système"
            return {"ok": True, "enAttente": False,
                    "message": "Ton email a été vérifié. Comme aucun autre administrateur n'est disponible pour valider la demande, ton nouveau mot de passe est actif immédiatement : tu peux te reconnecter."}

        demande = {
            "id": next_id(demandes), "type": "MOT_DE_PASSE", "username": row["username"], "salt": salt,
            "hash": nouveau_hash, "role": "", "email": row.get("email", ""),
            "statut": "EN_ATTENTE", "dateCreation": now_str(), "dateTraitement": "", "traitePar": "",
        }
        demandes.append(demande)
        sauvegarder_demandes(demandes)
        reinitialiser_tentatives("forgot", request, username.lower())
        _current_actor["name"] = row["username"]
        journaliser("DEMANDE MOT DE PASSE OUBLIE", row["username"])
        _current_actor["name"] = "système"
        creer_notification("SYSTEME", "demande-mdp", "Mot de passe oublié",
                            f"{row['username']} a vérifié son email et demande une réinitialisation de mot de passe. Validation requise dans Gestion des comptes.",
                            titre_en="Forgotten password",
                            message_en=f"{row['username']} verified their email and is requesting a password reset. Approval required in Account management.")
        return {"ok": True, "enAttente": True, "message": "Ton email a été vérifié. Ta demande a été envoyée à un administrateur ; le nouveau mot de passe ne sera actif qu'après validation."}
