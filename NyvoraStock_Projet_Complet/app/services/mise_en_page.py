"""Service : mise en page."""

import db
import json


# ---------------------------------------------------------------
# Configuration entreprise (en-tete des documents commerciaux) et
# numerotation sequentielle des documents generes.
# ---------------------------------------------------------------
CONFIG_ENTREPRISE_DEFAUT = {
    "nomEntreprise": "NyvoraStock", "activite": "", "adresse": "", "ville": "Yaoundé",
    "telephone": "", "email": "", "rccm": "", "niu": "",
    "tauxTVA": 19.25, "tauxIR": 0.0,
    "logoDataUrl": "", "signataireNom": "", "signataireFonction": "Directeur Général",
    # En-tete importe (PDF) : quand enteteMode == "fichier", le bandeau habituel
    # (logo + nom + coordonnees genere depuis le formulaire) est remplace par
    # une image decoupee dans le PDF d'en-tete que l'utilisateur a importe.
    "enteteMode": "formulaire",       # "formulaire" | "fichier"
    "enteteImageDataUrl": "",         # image (PNG base64) du bandeau decoupe, prete a inserer
    "enteteHauteurMM": 35.0,          # hauteur du decoupage (mm), choisie par l'utilisateur
    "enteteNomFichier": "",           # nom du fichier importe (affichage uniquement)
    # Couleurs du tableau d'articles (entete de colonnes + ligne de total) des
    # documents commerciaux (factures, bordereaux...), personnalisables depuis
    # Parametres -> Entreprise & documents.
    "couleurTableEntete": "#8FC24E",  # fond de la ligne d'entete et de la ligne de total
    "couleurTableTexte": "#111111",   # couleur du texte sur ce fond
}


# ---------------------------------------------------------------
# Colonnes des tableaux d'articles (factures, bordereaux, garanties...)
# Personnalisable depuis Parametres -> Entreprise & documents -> Colonnes des
# tableaux : chaque type de document a sa propre liste ordonnee de colonnes,
# avec un libelle et une visibilite modifiables. Les 5 colonnes possibles sont
# toujours les memes (numero, designation, quantite, prix unitaire, prix total)
# -- seuls leur libelle, leur ordre et leur visibilite changent d'un document
# a l'autre, ce qui permet par exemple de reproduire un tableau "N° / DESIGNATION
# / QTE / PRIX UNITAIRE / PRIX TOTAL" comme celui d'un modele importe, ou au
# contraire de masquer les colonnes de prix sur un bordereau de livraison.
COLONNES_LABELS_CONNUES = {
    "numero": "N°", "designation": "Désignation", "quantite": "Qté",
    "prixUnitaire": "P.U.", "prixTotal": "P.T.",
}


COLONNES_DOCUMENTS_DEFAUT = {
    "proforma": [
        {"key": "numero", "label": "N°", "visible": True},
        {"key": "designation", "label": "Désignation", "visible": True},
        {"key": "quantite", "label": "Qté", "visible": True},
        {"key": "prixUnitaire", "label": "P.U.", "visible": True},
        {"key": "prixTotal", "label": "P.T.", "visible": True},
    ],
    "facture-achat": [
        {"key": "numero", "label": "N°", "visible": True},
        {"key": "designation", "label": "Désignation", "visible": True},
        {"key": "quantite", "label": "Qté", "visible": True},
        {"key": "prixUnitaire", "label": "P.U. achat", "visible": True},
        {"key": "prixTotal", "label": "P.T.", "visible": True},
    ],
    "bordereau": [
        {"key": "numero", "label": "N°", "visible": True},
        {"key": "designation", "label": "Désignation", "visible": True},
        {"key": "quantite", "label": "Quantité livrée", "visible": True},
        {"key": "prixUnitaire", "label": "P.U.", "visible": False},
        {"key": "prixTotal", "label": "P.T.", "visible": False},
    ],
    "garantie": [
        {"key": "numero", "label": "N°", "visible": True},
        {"key": "designation", "label": "Désignation", "visible": True},
        {"key": "quantite", "label": "Quantité", "visible": True},
        {"key": "prixUnitaire", "label": "P.U.", "visible": False},
        {"key": "prixTotal", "label": "P.T.", "visible": False},
    ],
}


def charger_colonnes_documents() -> dict:
    resultat = {k: [dict(c) for c in v] for k, v in COLONNES_DOCUMENTS_DEFAUT.items()}
    raw = db.kv_get_text("config_colonnes_documents")
    if raw:
        try:
            data = json.loads(raw)
            for kind, cols in data.items():
                if kind not in resultat or not isinstance(cols, list) or not cols:
                    continue
                nettoyees = []
                for c in cols:
                    cle = (c or {}).get("key")
                    if cle in COLONNES_LABELS_CONNUES:
                        nettoyees.append({
                            "key": cle,
                            "label": (c.get("label") or "").strip() or COLONNES_LABELS_CONNUES[cle],
                            "visible": bool(c.get("visible", True)),
                        })
                if nettoyees:
                    resultat[kind] = nettoyees
        except Exception:
            pass
    return resultat


def sauvegarder_colonnes_documents(data: dict):
    db.kv_set_text("config_colonnes_documents", json.dumps(data, ensure_ascii=False, indent=2))


def sauvegarder_config_entreprise(data: dict):
    db.kv_set_text("config_entreprise", json.dumps(data, ensure_ascii=False, indent=2))


# ---------------------------------------------------------------
# Editeur de mise en page des documents commerciaux (Parametres ->
# Editeur de mise en page) : positionnement libre ("glisser-deposer", façon
# mini Canva) des blocs de texte de l'en-tete et du pied de page des factures
# proforma, bordereaux, factures d'achat et certificats de garantie.
#
# Le tableau des articles (et sa ligne de total) reste construit
# automatiquement comme avant (police adaptative, pagination) : c'est une
# grille de donnees, pas un bloc de texte que l'on deplace a la main -- comme
# dans la plupart des editeurs de factures. Tout le reste (logo, nom et
# coordonnees de l'entreprise, titre du document, numero/date, bloc client,
# montant en toutes lettres, note, signature) est un bloc que l'utilisateur
# peut deplacer librement dans sa zone (en-tete ou pied de page), et
# eventuellement completer par ses propres blocs de texte libre.
#
# Persiste dans data/gestock.db (kv_store), donc conserve meme apres
# fermeture de l'application -- comme le reste de la configuration.
# ---------------------------------------------------------------
MISE_EN_PAGE_DEFAUT = {
    "entete": {
        "hauteurMM": 92.0,
        "blocs": {
            "logo":          {"x": 4.0,  "y": 4.0,  "largeur": 26.0,  "taille": 10.0, "gras": False, "souligne": False, "couleur": "#FFFFFF", "align": "left",   "visible": True},
            "nomEntreprise": {"x": 34.0, "y": 3.0,  "largeur": 100.0, "taille": 16.0, "gras": True,  "souligne": False, "couleur": "#FFFFFF", "align": "left",   "visible": True},
            "activite":      {"x": 34.0, "y": 21.0, "largeur": 100.0, "taille": 8.0,  "gras": False, "souligne": False, "couleur": "#CFE0F5", "align": "left",   "visible": True},
            "contact":       {"x": 96.0, "y": 6.0,  "largeur": 78.0,  "taille": 8.5,  "gras": False, "souligne": False, "couleur": "#FFFFFF", "align": "right",  "visible": True},
            "dateLigne":     {"x": 0.0,  "y": 46.0, "largeur": 178.0, "taille": 9.5,  "gras": False, "souligne": True,  "couleur": "#000000", "align": "right",  "visible": True},
            "titreDocument": {"x": 0.0,  "y": 54.0, "largeur": 178.0, "taille": 15.0, "gras": True,  "souligne": False, "couleur": "#122A45", "align": "center", "visible": True},
            "clientBloc":    {"x": 0.0,  "y": 67.0, "largeur": 178.0, "taille": 9.5,  "gras": False, "souligne": False, "couleur": "#000000", "align": "left",   "visible": True},
        },
        "libres": [],
    },
    "pied": {
        "hauteurMM": 55.0,
        "blocs": {
            "montantLettres": {"x": 0.0,   "y": 0.0,  "largeur": 178.0, "taille": 9.5, "gras": False, "souligne": False, "couleur": "#000000", "align": "left",   "visible": True},
            "note":           {"x": 0.0,   "y": 16.0, "largeur": 178.0, "taille": 8.5, "gras": False, "souligne": False, "couleur": "#6B7684", "align": "left",   "visible": True},
            "signature":      {"x": 122.0, "y": 18.0, "largeur": 56.0,  "taille": 10.0,"gras": True,  "souligne": False, "couleur": "#000000", "align": "center", "visible": True},
        },
        "libres": [],
    },
    # Bandeau colore derriere logo/nom/coordonnees, uniquement quand l'en-tete
    # est en mode "formulaire" (pas de bandeau derriere un en-tete importe).
    "bandeau": {"hauteurMM": 40.0, "couleur": "#122A45", "opacite": 0.85, "actif": True},
}


# Libelles des blocs standards, utilises par l'editeur (frontend) pour afficher
# des noms comprehensibles a la place des identifiants techniques.
MISE_EN_PAGE_LABELS = {
    "logo": "Logo", "nomEntreprise": "Nom de l'entreprise", "activite": "Activité / slogan",
    "contact": "Téléphone & email", "dateLigne": "Ville et date", "titreDocument": "Titre du document (N°)",
    "clientBloc": "Bloc client / destinataire", "montantLettres": "Montant en toutes lettres",
    "note": "Note de bas de page", "signature": "Signature / cachet",
}


def _fusionner_bloc(defaut: dict, surcharge: dict) -> dict:
    resultat = dict(defaut)
    if isinstance(surcharge, dict):
        for cle, val in surcharge.items():
            if val is not None:
                resultat[cle] = val
    return resultat


def _fusionner_zone(defaut_zone: dict, surcharge_zone: dict) -> dict:
    surcharge_zone = surcharge_zone if isinstance(surcharge_zone, dict) else {}
    hauteur = surcharge_zone.get("hauteurMM")
    resultat = {
        "hauteurMM": float(hauteur) if hauteur else defaut_zone["hauteurMM"],
        "blocs": {},
        "libres": [],
    }
    blocs_surcharge = surcharge_zone.get("blocs") or {}
    for cle, bloc_defaut in defaut_zone["blocs"].items():
        resultat["blocs"][cle] = _fusionner_bloc(bloc_defaut, blocs_surcharge.get(cle) or {})
    libres = surcharge_zone.get("libres")
    if isinstance(libres, list):
        for l in libres:
            if not isinstance(l, dict) or not (l.get("texte") or "").strip():
                continue
            resultat["libres"].append({
                "id": l.get("id") or f"libre_{len(resultat['libres']) + 1}",
                "texte": str(l.get("texte") or ""),
                "x": float(l.get("x") or 0), "y": float(l.get("y") or 0),
                "largeur": float(l.get("largeur") or 80),
                "taille": float(l.get("taille") or 9), "gras": bool(l.get("gras")),
                "souligne": bool(l.get("souligne")), "couleur": l.get("couleur") or "#333333",
                "align": l.get("align") if l.get("align") in ("left", "center", "right") else "left",
            })
    return resultat


def _mise_en_page_depuis_data(data: dict) -> dict:
    """Fusionne des donnees de mise en page partielles/brutes (venant du
    stockage ou d'un apercu non enregistre) avec les valeurs par defaut, de
    sorte que le resultat contienne toujours tous les blocs standards
    attendus par build_document_pdf, meme si `data` est incomplet."""
    data = data if isinstance(data, dict) else {}
    resultat = {
        "entete": _fusionner_zone(MISE_EN_PAGE_DEFAUT["entete"], data.get("entete") or {}),
        "pied": _fusionner_zone(MISE_EN_PAGE_DEFAUT["pied"], data.get("pied") or {}),
    }
    bandeau_defaut = MISE_EN_PAGE_DEFAUT["bandeau"]
    bandeau_surcharge = data.get("bandeau") if isinstance(data.get("bandeau"), dict) else {}
    resultat["bandeau"] = {
        "hauteurMM": float(bandeau_surcharge.get("hauteurMM") or bandeau_defaut["hauteurMM"]),
        "couleur": bandeau_surcharge.get("couleur") or bandeau_defaut["couleur"],
        "opacite": float(bandeau_surcharge.get("opacite")) if bandeau_surcharge.get("opacite") is not None else bandeau_defaut["opacite"],
        "actif": bool(bandeau_surcharge.get("actif")) if "actif" in bandeau_surcharge else bandeau_defaut["actif"],
    }
    return resultat


# Types de documents ayant chacun leur propre mise en page (independante des
# autres). "proforma" sert aussi de valeur par defaut/de secours.
MISE_EN_PAGE_TYPES = ["proforma", "facture-achat", "bordereau", "garantie"]


def _cle_kv_mise_en_page(type_document: str) -> str:
    type_document = type_document if type_document in MISE_EN_PAGE_TYPES else "proforma"
    return f"config_mise_en_page_documents_{type_document}"


def charger_mise_en_page(type_document: str = "proforma") -> dict:
    raw = db.kv_get_text(_cle_kv_mise_en_page(type_document))
    if not raw:
        # Compatibilite : avant l'introduction d'une mise en page par type de
        # document, une seule mise en page partagee etait enregistree sous
        # cette cle. On la reutilise comme point de depart tant qu'aucune
        # mise en page specifique n'a ete enregistree pour ce type.
        raw = db.kv_get_text("config_mise_en_page_documents")
    data = {}
    if raw:
        try:
            data = json.loads(raw)
        except Exception:
            data = {}
    return _mise_en_page_depuis_data(data)


def sauvegarder_mise_en_page(data: dict, type_document: str = "proforma"):
    db.kv_set_text(_cle_kv_mise_en_page(type_document), json.dumps(data, ensure_ascii=False, indent=2))
