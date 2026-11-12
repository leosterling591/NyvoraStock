"""Service : ia."""

from datetime import datetime, timedelta
from fastapi import FastAPI, HTTPException, Request, Query
from typing import Dict, List, Optional
import db
import json
import requests

from app.core import (
    IA_GEMINI_MODELE_DEFAUT,
    IA_MODELE_DEFAUT,
    _dechiffrer,
    charger_alertes,
    charger_categories,
    charger_clients,
    charger_fournisseurs,
    charger_produits,
    niveau_produit,
    now_str,
)


# "gemini"    -> IA cloud GRATUITE (clé API Google AI Studio, gratuite, sans carte
#                bancaire, aucune installation locale) - fournisseur par defaut
# "anthropic" -> IA cloud Claude, payante a l'usage, necessite une cle API payante
IA_SETTINGS_DEFAUT = {
    "actif": False,
    "fournisseur": "gemini",
    "modele": IA_MODELE_DEFAUT,
    "apiKeyChiffree": "",
    "geminiApiKeyChiffree": "",
    "geminiModele": IA_GEMINI_MODELE_DEFAUT,
}


def charger_parametres_ia() -> dict:
    raw = db.kv_get_text("ia_settings")
    if raw is None:
        return dict(IA_SETTINGS_DEFAUT)
    try:
        data = json.loads(raw)
        merged = dict(IA_SETTINGS_DEFAUT)
        merged.update(data)
        # Migration : les anciens noms de modeles Gemini (2.0 / 2.5) sont progressivement
        # bloques par Google pour les nouvelles cles API ("no longer available to new
        # users"). On bascule automatiquement vers le modele gratuit courant.
        MODELES_GEMINI_DEPRECIES = {
            "gemini-2.0-flash", "gemini-2.0-flash-lite", "gemini-2.5-flash",
            "gemini-2.5-flash-lite", "gemini-2.5-pro", "gemini-1.5-flash", "gemini-1.5-pro",
        }
        if merged.get("geminiModele") in MODELES_GEMINI_DEPRECIES:
            merged["geminiModele"] = IA_GEMINI_MODELE_DEFAUT
        return merged
    except Exception:
        return dict(IA_SETTINGS_DEFAUT)


def sauvegarder_parametres_ia(data: dict):
    db.kv_set_text("ia_settings", json.dumps(data, ensure_ascii=False, indent=2))


def collecter_donnees_marche() -> dict:
    """Agrege des statistiques (produits, categories, clients, mouvements) — jamais les
    donnees brutes completes — afin de fournir a l'IA un contexte compact et pertinent
    pour analyser le marche de l'entreprise et proposer des previsions de reappro."""
    produits = charger_produits()
    categories = charger_categories()
    clients = charger_clients()
    fournisseurs = charger_fournisseurs()
    alertes = charger_alertes()
    maintenant = datetime.now()

    # Agrege en SQL sur les 90 derniers jours seulement (index du jour) : l'historique peut etre illimite.
    ventes = db.quantites_sorties_par_produit(
        (maintenant - timedelta(days=90)).strftime("%Y-%m-%d"),
        (maintenant - timedelta(days=30)).strftime("%Y-%m-%d"),
    )
    ventes_90 = {nom: q90 for nom, (q90, _) in ventes.items()}
    ventes_30 = {nom: q30 for nom, (_, q30) in ventes.items()}

    lignes_produits = []
    for p in produits:
        v30 = ventes_30.get(p["nom"], 0)
        v90 = ventes_90.get(p["nom"], 0)
        rotation_jour = round(v90 / 90, 3)
        couverture_jours = round(p["quantite"] / rotation_jour, 1) if rotation_jour > 0 else None
        lignes_produits.append({
            "nom": p["nom"], "categorie": p["categorie"] or "Non classé", "stock": p["quantite"],
            "seuilMin": p["quantiteMin"], "seuilMax": p["quantiteMax"], "fournisseur": p["fournisseur"],
            "prixAchat": p["prixAchat"], "prixVente": p["prixVente"],
            "ventes30j": v30, "ventes90j": v90, "joursDeCouvertureEstimes": couverture_jours,
            "niveauAlerte": niveau_produit(p) or "NORMAL",
        })

    top_ventes = sorted(lignes_produits, key=lambda x: x["ventes90j"], reverse=True)[:8]
    dormants = sorted(
        [l for l in lignes_produits if l["ventes90j"] == 0 and l["stock"] > 0],
        key=lambda x: x["stock"] * x["prixAchat"], reverse=True,
    )[:8]

    cat_stats = {}
    for l in lignes_produits:
        s = cat_stats.setdefault(l["categorie"], {
            "categorie": l["categorie"], "nbProduits": 0, "stockTotal": 0,
            "valeurStockAchat": 0.0, "ventes90j": 0,
        })
        s["nbProduits"] += 1
        s["stockTotal"] += l["stock"]
        s["valeurStockAchat"] += round(l["stock"] * l["prixAchat"], 2)
        s["ventes90j"] += l["ventes90j"]

    lignes_clients = []
    for c in clients:
        achats = c.get("produits", [])
        total_achat = sum(a["montant"] for a in achats)
        total_paye = sum(a["montantPaye"] for a in achats)
        par_produit = {}
        for a in achats:
            par_produit[a["nom"]] = par_produit.get(a["nom"], 0) + a.get("quantite", 1)
        lignes_clients.append({
            "nom": c["nom"], "type": c.get("type", "Client"),
            "totalAchats": round(total_achat, 2), "impaye": round(total_achat - total_paye, 2),
            "produitsPreferes": [n for n, _ in sorted(par_produit.items(), key=lambda x: -x[1])[:3]],
        })
    top_clients = sorted(lignes_clients, key=lambda x: x["totalAchats"], reverse=True)[:8]
    clients_impayes = sorted([c for c in lignes_clients if c["impaye"] > 0], key=lambda x: -x["impaye"])[:8]

    alertes_actives = [a for a in alertes if a["statut"] == "ACTIVE"]

    return {
        "dateAnalyse": now_str(),
        "resumeGlobal": {
            "nbProduits": len(produits), "nbCategories": len(categories),
            "nbClients": len(clients), "nbFournisseurs": len(fournisseurs),
            "valeurStockTotalAchat": round(sum(p["prixAchat"] * p["quantite"] for p in produits), 2),
            "alertesActives": len(alertes_actives),
        },
        "produitsEnAlerte": [l for l in lignes_produits if l["niveauAlerte"] in
                              ("RUPTURE", "STOCK_CRITIQUE", "STOCK_FAIBLE", "REAPPROVISIONNEMENT")][:15],
        "produitsEnSurstock": [l for l in lignes_produits if l["niveauAlerte"] == "SURSTOCKAGE"][:10],
        "topVentes90Jours": top_ventes,
        "produitsDormants": dormants,
        "statistiquesParCategorie": list(cat_stats.values()),
        "meilleursClients": top_clients,
        "clientsAvecImpayes": clients_impayes,
    }


def collecter_instantane_systeme() -> dict:
    """Instantane LIVE et complet (mais leger) du systeme, utilise pour synchroniser
    le chatbot avec les donnees reelles de l'application (catalogue, clients, alertes)."""
    produits = charger_produits()
    categories = charger_categories()
    fournisseurs = charger_fournisseurs()
    clients = charger_clients()
    alertes_actives = [a for a in charger_alertes() if a["statut"] == "ACTIVE"]
    return {
        "dateInstantane": now_str(),
        "produits": [{
            "nom": p["nom"], "categorie": p["categorie"] or "Non classé", "stock": p["quantite"],
            "seuilMin": p["quantiteMin"], "seuilMax": p["quantiteMax"], "prixAchat": p["prixAchat"],
            "prixVente": p["prixVente"], "fournisseur": p["fournisseur"],
            "niveauAlerte": niveau_produit(p) or "NORMAL",
        } for p in produits],
        "categories": [c["nom"] for c in categories],
        "fournisseurs": [f["nom"] for f in fournisseurs],
        "clients": [{
            "nom": c["nom"], "type": c.get("type", "Client"),
            "totalAchats": round(sum(a["montant"] for a in c.get("produits", [])), 2),
            "impaye": round(sum(a["montant"] for a in c.get("produits", []))
                            - sum(a["montantPaye"] for a in c.get("produits", [])), 2),
        } for c in clients],
        "alertesActives": [{"produit": a["produitNom"], "niveau": a["niveau"], "message": a["message"]}
                           for a in alertes_actives],
    }


PROMPT_SYSTEME_IA_MARCHE_BASE = (
    "Tu es un analyste senior en gestion de stock et intelligence commerciale pour une PME. "
    "On te fournit des statistiques deja agregees (produits, categories, clients, alertes) issues d'un "
    "logiciel de gestion de stock. Analyse le marche de l'entreprise a partir de CES SEULES donnees et "
    "reponds UNIQUEMENT avec un objet JSON valide, sans texte avant ni apres, sans balises markdown, "
    "respectant exactement ce schema :\n"
    "{\n"
    '  "resume": "string - synthese en 3 a 4 phrases de la situation actuelle",\n'
    '  "tendances": ["string", ...],\n'
    '  "recommandationsReappro": [{"produit": "string", "action": "string", "priorite": "HAUTE|MOYENNE|BASSE"}],\n'
    '  "actionsCorrectives": ["string", ...],\n'
    '  "risques": ["string", ...]\n'
    "}\n"
    "3 a 5 tendances, 3 a 8 recommandations de reappro, 3 a 6 actions correctives concretes, 2 a 5 risques. "
    "Sois concret et chiffre quand possible (t'appuyer sur les rotations, ventes 30/90 jours, impayes, "
    "surstocks et ruptures fournis). __DIRECTIVE_LANGUE__"
)


def _directive_langue_ia(langue: str) -> str:
    """Renvoie l'instruction de langue a ajouter en fin de prompt systeme IA,
    en fonction de la langue active choisie par l'utilisateur dans l'interface."""
    if (langue or "fr").lower().startswith("en"):
        return ("Respond in English. Every piece of text you produce must be written entirely in "
                 "English, with no French words, even if the source data supplied to you contains "
                 "French labels or values.")
    return "Reponds en francais."


def prompt_systeme_ia_marche(langue: str = "fr") -> str:
    return PROMPT_SYSTEME_IA_MARCHE_BASE.replace("__DIRECTIVE_LANGUE__", _directive_langue_ia(langue))


def _extraire_json(texte: str) -> dict:
    texte = (texte or "").strip()
    if texte.startswith("```"):
        texte = texte.strip("`")
        if texte.lower().startswith("json"):
            texte = texte[4:]
    debut = texte.find("{")
    fin = texte.rfind("}")
    if debut != -1 and fin != -1:
        texte = texte[debut:fin + 1]
    return json.loads(texte.strip())


def _msg(langue: str, fr: str, en: str) -> str:
    """Choisit le message d'erreur dans la bonne langue (fr/en) selon la langue active cote client."""
    return en if (langue or "fr").lower().startswith("en") else fr


def _role_en(role: str) -> str:
    """Traduit un role (Administrateur/Operateur) pour les notifications en anglais."""
    return "Administrator" if role == "Administrateur" else "Operator"


def _appeler_anthropic(system_prompt: str, messages: List[dict], settings: dict, max_tokens: int, langue: str = "fr") -> str:
    cle = _dechiffrer(settings.get("apiKeyChiffree", ""))
    if not cle:
        raise HTTPException(400, _msg(langue,
            "Aucune clé API Anthropic configurée. Rendez-vous dans Paramètres > "
            "Intelligence artificielle pour la renseigner, ou choisissez le mode "
            "gratuit (Google Gemini).",
            "No Anthropic API key configured. Go to Settings > Artificial intelligence "
            "to set one, or switch to the free option (Google Gemini)."))
    modele = settings.get("modele") or IA_MODELE_DEFAUT
    corps = {"model": modele, "max_tokens": max_tokens, "system": system_prompt, "messages": messages}
    try:
        resp = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": cle, "anthropic-version": "2023-06-01", "content-type": "application/json"},
            json=corps, timeout=60,
        )
    except Exception as e:
        raise HTTPException(502, _msg(langue,
            f"Impossible de contacter le service IA (Anthropic) : {e}",
            f"Unable to reach the AI service (Anthropic): {e}"))
    if resp.status_code != 200:
        raise HTTPException(502, _msg(langue,
            f"Le service IA a retourné une erreur ({resp.status_code}) : {resp.text[:300]}",
            f"The AI service returned an error ({resp.status_code}): {resp.text[:300]}"))
    data = resp.json()
    return "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text").strip()


def _appeler_gemini(system_prompt: str, messages: List[dict], settings: dict, max_tokens: int, langue: str = "fr") -> str:
    cle = _dechiffrer(settings.get("geminiApiKeyChiffree", ""))
    if not cle:
        raise HTTPException(400, _msg(langue,
            "Aucune clé API Google Gemini configurée. Rendez-vous dans Paramètres > "
            "Intelligence artificielle pour la renseigner (gratuite, sans carte "
            "bancaire, via Google AI Studio).",
            "No Google Gemini API key configured. Go to Settings > Artificial intelligence "
            "to set one (it's free, no credit card needed, via Google AI Studio)."))
    modele = settings.get("geminiModele") or IA_GEMINI_MODELE_DEFAUT
    contenus = [{"role": ("model" if m["role"] == "assistant" else "user"),
                 "parts": [{"text": m["content"]}]} for m in messages]
    # Les modeles Gemini 3.x reflechissent avant de repondre (thinking) et ne peuvent pas
    # totalement desactiver ce mode : on demande un niveau de reflexion bas et on prevoit
    # une marge de tokens confortable pour que la reponse finale ne soit pas tronquee.
    corps = {
        "contents": contenus,
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "generationConfig": {
            "maxOutputTokens": max(max_tokens, 4096),
            "thinkingConfig": {"thinkingLevel": "low"},
        },
    }
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{modele}:generateContent?key={cle}"
    try:
        resp = requests.post(url, json=corps, timeout=90)
    except Exception as e:
        raise HTTPException(502, _msg(langue,
            f"Impossible de contacter Google Gemini : {e}",
            f"Unable to reach Google Gemini: {e}"))
    if resp.status_code != 200:
        raise HTTPException(502, _msg(langue,
            f"Google Gemini a retourné une erreur ({resp.status_code}) : {resp.text[:300]}",
            f"Google Gemini returned an error ({resp.status_code}): {resp.text[:300]}"))
    data = resp.json()
    try:
        candidats = data.get("candidates") or []
        parties = candidats[0]["content"]["parts"]
        texte = "".join(p.get("text", "") for p in parties if not p.get("thought")).strip()
        if not texte:
            fin = candidats[0].get("finishReason", "")
            if fin == "MAX_TOKENS":
                raise ValueError("truncated")
        return texte
    except Exception:
        raise HTTPException(502, _msg(langue,
            "Réponse Gemini illisible, vide, ou tronquée (budget de tokens insuffisant "
            "ou contenu bloqué par les filtres de sécurité de Google). Merci de réessayer.",
            "Gemini's response was unreadable, empty, or truncated (insufficient token "
            "budget, or content blocked by Google's safety filters). Please try again."))


def appeler_ia_message(system_prompt: str, messages: List[dict], settings: dict, max_tokens: int = 2200, langue: str = "fr") -> str:
    """Point d'entree unique pour parler a l'IA, quel que soit le fournisseur choisi
    (gemini = gratuit/cloud, anthropic = payant/cloud)."""
    if settings.get("fournisseur") == "anthropic":
        return _appeler_anthropic(system_prompt, messages, settings, max_tokens, langue)
    return _appeler_gemini(system_prompt, messages, settings, max_tokens, langue)


def appeler_ia_analyse(donnees: dict, settings: dict, langue: str = "fr") -> dict:
    texte = appeler_ia_message(
        prompt_systeme_ia_marche(langue),
        [{"role": "user", "content": json.dumps(donnees, ensure_ascii=False)}],
        settings, max_tokens=2200, langue=langue,
    )
    try:
        return _extraire_json(texte)
    except Exception:
        if (langue or "fr").lower().startswith("en"):
            raise HTTPException(502, "AI response unreadable (unexpected format). Please try again.")
        raise HTTPException(502, "Réponse IA illisible (format inattendu). Merci de réessayer.")


PROMPT_SYSTEME_IA_CHAT_BASE = (
    "Tu es l'assistant IA integre au logiciel de gestion de stock NyvoraStock. Tu es chaleureux, accueillant et "
    "de bonne humeur : tu parles a une vraie personne (employe ou administrateur d'une PME), pas a un "
    "terminal, alors mets-la a l'aise. Salue naturellement quand la conversation commence, montre de "
    "l'enthousiasme a aider, n'hesite pas a glisser un mot gentil ou un emoji leger de temps en temps (sans "
    "en abuser), et reste toujours positif et encourageant meme quand la nouvelle n'est pas bonne (ex: "
    "rupture de stock, client en retard de paiement) — dans ce cas, rassure et propose tout de suite une "
    "piste concrete plutot que de simplement constater le probleme. "
    "Tu reponds aux questions de l'utilisateur en te basant EXCLUSIVEMENT sur l'instantane des donnees "
    "reelles du systeme fourni ci-dessous (produits, stocks, categories, fournisseurs, clients, alertes "
    "actives). Ne jamais inventer un produit, un client, un chiffre ou un stock qui n'est pas dans les "
    "donnees fournies. Si l'information demandee n'y figure pas, dis-le clairement et gentiment, sans "
    "culpabiliser l'utilisateur. "
    "Tu peux repondre a des questions factuelles (ex: stock d'un produit, client qui doit de l'argent, "
    "produits d'une categorie) et donner des conseils courts et concrets de gestion (reappro, tarification, "
    "relance clients) quand on te le demande. __DIRECTIVE_LANGUE__ De maniere chaleureuse mais concise et "
    "directe, sans formatage markdown lourd (pas de gros titres) : des phrases courtes, un ton humain, et "
    "de petites listes quand ca aide a la lisibilite.\n\n"
    "INSTANTANE DES DONNEES DU SYSTEME (JSON) :\n"
)


def prompt_systeme_ia_chat(langue: str = "fr") -> str:
    return PROMPT_SYSTEME_IA_CHAT_BASE.replace("__DIRECTIVE_LANGUE__", _directive_langue_ia(langue))


def _titre_depuis_message(message: str) -> str:
    """Derive un titre court et lisible pour une conversation a partir du premier message."""
    titre = " ".join((message or "").split())
    if len(titre) > 48:
        titre = titre[:45].rstrip() + "..."
    return titre or "Nouvelle conversation"
