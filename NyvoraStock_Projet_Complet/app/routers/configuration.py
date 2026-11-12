"""Endpoints HTTP : configuration."""

from PIL import Image as PILImage
from fastapi import FastAPI, HTTPException, Request, Query
from fastapi.responses import FileResponse, Response, JSONResponse
from io import BytesIO
from typing import Dict, List, Optional
import base64
import db

from fastapi import APIRouter

from app.core import (
    LOCK,
    _current_actor,
    charger_config_entreprise,
    construire_table_document,
    journaliser,
    now_str,
    require_admin,
)
from app.schemas import (
    ColonneDocIn,
    ConfigEntrepriseIn,
    EnteteApercuIn,
    EnteteImporteIn,
    MiseEnPageIn,
)
from app.services.mise_en_page import (
    COLONNES_DOCUMENTS_DEFAUT,
    MISE_EN_PAGE_LABELS,
    MISE_EN_PAGE_TYPES,
    _mise_en_page_depuis_data,
    charger_colonnes_documents,
    charger_mise_en_page,
    sauvegarder_colonnes_documents,
    sauvegarder_config_entreprise,
    sauvegarder_mise_en_page,
)
from app.services.pdf import _decoder_data_url, _rendre_premiere_page_pdf, build_document_pdf

router = APIRouter()


@router.get("/api/config/entreprise")
def get_config_entreprise(request: Request, images: bool = True):
    cfg = charger_config_entreprise()
    if images:
        return cfg
    # Ouverture de session : sans le logo ni l'image d'en-tete (plusieurs centaines de Ko), charges juste apres.
    return {k: v for k, v in cfg.items() if k not in ("logoDataUrl", "enteteImageDataUrl")}


@router.put("/api/config/entreprise")
def put_config_entreprise(request: Request, body: ConfigEntrepriseIn):
    require_admin(request)
    with LOCK, db.transaction():
        data = body.model_dump()
        sauvegarder_config_entreprise(data)
        journaliser("CONFIGURATION", f"Configuration entreprise mise à jour par {_current_actor['name']}")
        return data


@router.get("/api/config/colonnes-documents")
def get_colonnes_documents(request: Request):
    """Colonnes des tableaux d'articles (facture proforma, facture d'achat, bordereau,
    certificat de garantie) : libelle, visibilite et ordre, personnalisables par
    type de document depuis Parametres -> Entreprise & documents."""
    return charger_colonnes_documents()


@router.put("/api/config/colonnes-documents")
def put_colonnes_documents(request: Request, body: Dict[str, List[ColonneDocIn]]):
    require_admin(request)
    with LOCK, db.transaction():
        actuel = charger_colonnes_documents()
        for kind, colonnes in body.items():
            if kind not in COLONNES_DOCUMENTS_DEFAUT:
                continue
            if not colonnes:
                raise HTTPException(400, "Un tableau doit garder au moins une colonne.")
            actuel[kind] = [c.model_dump() for c in colonnes]
        sauvegarder_colonnes_documents(actuel)
        journaliser("CONFIGURATION", f"Colonnes des documents mises à jour par {_current_actor['name']}")
        return actuel


@router.get("/api/documents/mise-en-page")
def get_mise_en_page(request: Request, defaut: bool = False, type: str = "proforma"):
    """Mise en page (position/police/couleur de chaque bloc de texte) des
    documents commerciaux, telle qu'enregistree depuis l'editeur visuel, pour
    le type de document demande (proforma / facture-achat / bordereau /
    garantie -- chacun a sa propre mise en page, independante des autres).
    ?defaut=1 renvoie la mise en page par defaut (sert au bouton
    "Réinitialiser cette zone" de l'éditeur, sans toucher a l'enregistrement
    courant). Renvoie aussi le mode d'en-tete courant ('formulaire' ou
    'fichier') afin que l'editeur puisse indiquer que le bandeau
    logo/nom/contact est masque quand un en-tete importe est actif."""
    type_document = type if type in MISE_EN_PAGE_TYPES else "proforma"
    cfg = charger_config_entreprise()
    mep = _mise_en_page_depuis_data({}) if defaut else charger_mise_en_page(type_document)
    mep["enteteMode"] = cfg.get("enteteMode", "formulaire")
    mep["labels"] = MISE_EN_PAGE_LABELS
    mep["typeDocument"] = type_document
    return mep


@router.put("/api/documents/mise-en-page")
def put_mise_en_page(request: Request, body: MiseEnPageIn, type: str = "proforma"):
    require_admin(request)
    type_document = type if type in MISE_EN_PAGE_TYPES else "proforma"
    with LOCK, db.transaction():
        data = body.model_dump()
        sauvegarder_mise_en_page(data, type_document)
        journaliser("CONFIGURATION", f"Mise en page « {DOC_LABELS_MEP.get(type_document, type_document)} » mise à jour par {_current_actor['name']}")
        resultat = _mise_en_page_depuis_data(data)
        resultat["typeDocument"] = type_document
        return resultat


# Parametres d'exemple utilises par l'apercu ("deuxieme interface"), pour que
# le rendu factice ressemble vraiment a ce que produira ce type de document
# (titre, presence des totaux, note, libelle du destinataire...).
DOC_LABELS_MEP = {
    "proforma": "Facture proforma", "facture-achat": "Facture d'achat",
    "bordereau": "Bordereau de livraison", "garantie": "Certificat de garantie",
}


MISE_EN_PAGE_APERCU_PARAMS = {
    "proforma": dict(doc_title="FACTURE PROFORMA", afficher_totaux=True, mode_totaux="detail",
                      client_label="DOIT", note="Merci de votre confiance."),
    "facture-achat": dict(doc_title="FACTURE D'ACHAT", afficher_totaux=True, mode_totaux="detail",
                           client_label="DOIT", note=""),
    "bordereau": dict(doc_title="BORDEREAU DE LIVRAISON", afficher_totaux=False, mode_totaux="unique",
                       client_label="DOIT", note="À faire signer par le destinataire à la réception de la marchandise."),
    "garantie": dict(doc_title="CERTIFICAT DE GARANTIE", afficher_totaux=False, mode_totaux="unique",
                      client_label="INFORMATION CLIENT",
                      note="DURÉE DE GARANTIE : 12 mois.\nLa garantie couvre les vices de fabrication internes et cachés."),
}


@router.post("/api/documents/mise-en-page/apercu")
def apercu_mise_en_page(request: Request, body: MiseEnPageIn, type: str = "proforma"):
    """Genere un vrai PDF d'exemple, dans le style du type de document
    demande (proforma / facture-achat / bordereau / garantie), avec la mise
    en page envoyee (enregistree ou non) : c'est "la deuxieme interface" qui
    montre exactement le rendu professionnel final, puisque c'est le meme
    moteur reportlab que pour les vraies factures."""
    require_admin(request)
    type_document = type if type in MISE_EN_PAGE_TYPES else "proforma"
    p = MISE_EN_PAGE_APERCU_PARAMS[type_document]
    cfg = charger_config_entreprise()
    lignes_exemple = [
        {"designation": "Ordinateur portable 15\" - modèle exemple", "quantite": 2, "prixUnitaire": 385000, "total": 770000},
        {"designation": "Souris sans fil", "quantite": 3, "prixUnitaire": 8500, "total": 25500},
        {"designation": "Prestation d'installation et de configuration", "quantite": 1, "prixUnitaire": 45000, "total": 45000},
    ]
    colonnes, rows = construire_table_document(type_document, lignes_exemple)
    montant_ht = sum(l["total"] for l in lignes_exemple)
    pdf = build_document_pdf(
        p["doc_title"], "0001/08/2026", now_str(),
        "SOCIÉTÉ CLIENT EXEMPLE SARL", "Douala, Cameroun",
        colonnes, rows, montant_ht, cfg.get("tauxTVA", 19.25), cfg.get("tauxIR", 0.0),
        p["note"],
        afficher_totaux=p["afficher_totaux"],
        signataire_nom=cfg.get("signataireNom", ""),
        signataire_fonction=cfg.get("signataireFonction", "Directeur Général"),
        client_extra={"telephone": "+237 6 00 00 00 00", "email": "contact@exemple.cm"},
        mode_totaux=p["mode_totaux"], client_label=p["client_label"],
        mise_en_page_override=body.model_dump(),
        type_document=type_document,
    )
    return Response(content=pdf, media_type="application/pdf")


@router.post("/api/config/entete-fichier/apercu")
def apercu_entete_fichier(request: Request, body: EnteteApercuIn):
    """Etape 1 : l'utilisateur importe son en-tete d'entreprise (PDF). On rend la
    1ere page en image pour qu'il puisse choisir, dans l'interface, la hauteur du
    bandeau du haut a conserver (le reste de la page — corps de lettre, pied de
    page — n'est pas utilise)."""
    require_admin(request)
    nom = (body.filename or "").lower()
    try:
        raw_bytes = _decoder_data_url(body.fileDataUrl)
    except Exception:
        raise HTTPException(400, "Fichier illisible.")
    if nom.endswith(".doc") or nom.endswith(".docx"):
        raise HTTPException(
            400,
            "Les fichiers Word ne peuvent pas être convertis directement sur ce poste. "
            "Dans Word, utilisez « Fichier → Exporter → Créer un PDF », puis importez "
            "ce PDF ici."
        )
    if not (nom.endswith(".pdf") or raw_bytes[:4] == b"%PDF"):
        raise HTTPException(400, "Seuls les fichiers PDF sont acceptés pour l'en-tête importé.")
    png_bytes, largeur_mm, hauteur_mm = _rendre_premiere_page_pdf(raw_bytes)
    image_data_url = "data:image/png;base64," + base64.b64encode(png_bytes).decode("ascii")
    return {"imageDataUrl": image_data_url, "pageLargeurMM": round(largeur_mm, 1),
            "pageHauteurMM": round(hauteur_mm, 1)}


@router.put("/api/config/entete-fichier")
def enregistrer_entete_fichier(request: Request, body: EnteteImporteIn):
    """Etape 2 : decoupe le haut de la page (hauteurMM choisie par l'utilisateur
    dans l'apercu) et l'enregistre comme bandeau d'en-tete pour tous les documents
    commerciaux generes ensuite (factures proforma, bordereaux, factures d'achat,
    certificats de garantie)."""
    require_admin(request)
    try:
        raw_bytes = _decoder_data_url(body.imageDataUrl)
        pil_img = PILImage.open(BytesIO(raw_bytes))
    except Exception:
        raise HTTPException(400, "Image d'aperçu illisible, réessayez d'importer le fichier.")
    px_w, px_h = pil_img.size
    # dpi utilise lors du rendu de l'apercu (voir _rendre_premiere_page_pdf) : 200
    px_par_mm = 200 / 25.4
    hauteur_max_mm = px_h / px_par_mm  # hauteur reelle de la page importee : on autorise jusqu'a la page entiere
    hauteur_mm = max(5.0, min(hauteur_max_mm, float(body.hauteurMM or 35.0)))
    crop_h_px = min(px_h, max(1, round(hauteur_mm * px_par_mm)))
    cropped = pil_img.crop((0, 0, px_w, crop_h_px)).convert("RGB")
    out_buf = BytesIO()
    cropped.save(out_buf, format="PNG")
    cropped_data_url = "data:image/png;base64," + base64.b64encode(out_buf.getvalue()).decode("ascii")

    with LOCK, db.transaction():
        cfg = charger_config_entreprise()
        cfg["enteteMode"] = "fichier"
        cfg["enteteImageDataUrl"] = cropped_data_url
        cfg["enteteHauteurMM"] = hauteur_mm
        cfg["enteteNomFichier"] = body.nomFichier or cfg.get("enteteNomFichier", "")
        sauvegarder_config_entreprise(cfg)
        journaliser("CONFIGURATION", f"En-tête des documents importé depuis un fichier par {_current_actor['name']}")
        return cfg
