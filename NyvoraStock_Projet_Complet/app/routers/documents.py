"""Endpoints HTTP : documents."""

from fastapi import FastAPI, HTTPException, Request, Query
from fastapi.responses import FileResponse, Response, JSONResponse

from fastapi import APIRouter

from app.core import (
    DocumentIn,
    charger_config_entreprise,
    charger_produits,
    construire_table_document,
    journaliser,
    now_str,
)
from app.services.pdf import build_document_pdf, prochain_numero_document

router = APIRouter()


def _resoudre_lignes_document(d: "DocumentIn", champ_prix: str):
    """Retourne (lignes_calculees, montant_ht) a partir soit de d.lignes (nouveau
    format multi-lignes ; un article hors catalogue est accepte, il suffit de
    saisir une designation libre), soit, si aucune ligne n'est fournie, en repli
    sur l'ancien format produitId + quantite (comportement minimal conserve)."""
    if d.lignes:
        lignes_calc = []
        for l in d.lignes:
            total = l.quantite * l.prixUnitaire
            lignes_calc.append({"designation": l.designation, "quantite": l.quantite,
                                 "prixUnitaire": l.prixUnitaire, "total": total})
        montant_ht = sum(l["total"] for l in lignes_calc)
        return lignes_calc, montant_ht
    if d.produitId is None:
        raise HTTPException(400, "Fournissez au moins une ligne d'article, ou choisissez un produit du catalogue.")
    produit = next((p for p in charger_produits() if p["id"] == d.produitId), None)
    if not produit:
        raise HTTPException(404, "Produit introuvable")
    prix = produit.get(champ_prix, 0)
    total = prix * d.quantite
    lignes_calc = [{"designation": produit["nom"], "quantite": d.quantite, "prixUnitaire": prix, "total": total}]
    return lignes_calc, total


def _client_extra(d: DocumentIn) -> dict:
    """Construit le bloc d'identification client enrichi (tous facultatifs)."""
    return {
        "siege": d.clientSiege, "boitePostale": d.clientBoitePostale,
        "rccm": d.clientRccm, "niu": d.clientNiu, "contribuable": d.clientContribuable,
        "telephone": d.clientTelephone, "email": d.clientEmail, "web": d.clientWeb,
    }


@router.post("/api/documents/proforma")
def doc_proforma(d: DocumentIn):
    lignes_calc, montant_ht = _resoudre_lignes_document(d, "prixVente")
    cfg = charger_config_entreprise()
    numero = prochain_numero_document("proforma")
    date_str = d.dateEmission or now_str()
    colonnes, rows = construire_table_document("proforma", lignes_calc)
    pdf = build_document_pdf(
        "FACTURE PROFORMA", numero, date_str, d.clientNom, d.clientAdresse,
        colonnes, rows, montant_ht, cfg["tauxTVA"], cfg["tauxIR"],
        "",
        afficher_totaux=True, signataire_nom=cfg.get("signataireNom", ""),
        signataire_fonction=cfg.get("signataireFonction", "Directeur Général"),
        client_extra=_client_extra(d), mode_totaux="detail" if d.detailTvaIr else "unique",
        type_document="proforma",
    )
    journaliser("DOCUMENT", f"Facture proforma {numero} : {len(lignes_calc)} ligne(s) pour {d.clientNom}")
    return Response(content=pdf, media_type="application/pdf",
                     headers={"Content-Disposition": 'attachment; filename="facture_proforma.pdf"'})


@router.post("/api/documents/bordereau")
def doc_bordereau(d: DocumentIn):
    lignes_calc, _ = _resoudre_lignes_document(d, "prixVente")
    cfg = charger_config_entreprise()
    numero = prochain_numero_document("bordereau")
    date_str = d.dateEmission or now_str()
    colonnes, rows = construire_table_document("bordereau", lignes_calc)
    pdf = build_document_pdf(
        "BORDEREAU DE LIVRAISON", numero, date_str, d.clientNom, d.clientAdresse,
        colonnes, rows, 0, cfg["tauxTVA"], cfg["tauxIR"],
        "À faire signer par le destinataire à la réception de la marchandise.",
        afficher_totaux=False, signataire_nom=cfg.get("signataireNom", ""),
        signataire_fonction=cfg.get("signataireFonction", "Directeur Général"),
        client_extra=_client_extra(d),
        type_document="bordereau",
    )
    journaliser("DOCUMENT", f"Bordereau de livraison {numero} : {len(lignes_calc)} ligne(s) pour {d.clientNom}")
    return Response(content=pdf, media_type="application/pdf",
                     headers={"Content-Disposition": 'attachment; filename="bordereau_livraison.pdf"'})


@router.post("/api/documents/facture-achat")
def doc_facture_achat(d: DocumentIn):
    lignes_calc, montant_ht = _resoudre_lignes_document(d, "prixAchat")
    cfg = charger_config_entreprise()
    numero = prochain_numero_document("facture-achat")
    date_str = d.dateEmission or now_str()
    fournisseur_nom = d.clientNom or "Non renseigné"
    colonnes, rows = construire_table_document("facture-achat", lignes_calc)
    pdf = build_document_pdf(
        "FACTURE D'ACHAT", numero, date_str, fournisseur_nom, d.clientAdresse,
        colonnes, rows, montant_ht, cfg["tauxTVA"], cfg["tauxIR"],
        "",
        afficher_totaux=True, signataire_nom=cfg.get("signataireNom", ""),
        signataire_fonction=cfg.get("signataireFonction", "Directeur Général"),
        client_extra=_client_extra(d), mode_totaux="detail" if d.detailTvaIr else "unique",
        type_document="facture-achat",
    )
    journaliser("DOCUMENT", f"Facture d'achat {numero} : {len(lignes_calc)} ligne(s)")
    return Response(content=pdf, media_type="application/pdf",
                     headers={"Content-Disposition": 'attachment; filename="facture_achat.pdf"'})


@router.post("/api/documents/garantie")
def doc_garantie(d: DocumentIn):
    lignes_calc, _ = _resoudre_lignes_document(d, "prixVente")
    cfg = charger_config_entreprise()
    numero = prochain_numero_document("garantie")
    date_str = d.dateEmission or now_str()
    colonnes, rows = construire_table_document("garantie", lignes_calc)
    duree = (d.dureeGarantie or "12 mois").strip()
    note = (
        f"DURÉE DE GARANTIE : Durée : {duree}\n"
        "CONDITIONS D'APPLICATIONS :\n"
        "• Le délai de garantie commence à courir à compter de la date de facture et de livraison.\n"
        "• La garantie couvre les vices de fabrication internes et cachés rendant l'article impropre à l'usage.\n"
        "• La garantie ne couvre pas les pannes et dommages résultants d'une utilisation anormale et du "
        "non-respect des mesures de sécurités (Choc, chute, immersion, Pics et surtensions de l'énergie électrique).\n"
        "• Pendant la durée de garantie, toute anomalie doit immédiatement être portée à notre attention dans "
        "les plus brefs délais. Ainsi l'article sera entièrement réparé à nos frais.\n"
        "• L'échange n'intervenant avec un matériel identique ou équivalent qu'en cas de défaut irréparable par nos soins."
    )
    pdf = build_document_pdf(
        "CERTIFICAT DE GARANTIE", numero, date_str, d.clientNom, d.clientAdresse,
        colonnes, rows, 0, cfg["tauxTVA"], cfg["tauxIR"],
        note,
        afficher_totaux=False, signataire_nom=cfg.get("signataireNom", ""),
        signataire_fonction=cfg.get("signataireFonction", "Directeur Général"),
        client_label="INFORMATION CLIENT", client_extra=_client_extra(d),
        type_document="garantie",
    )
    journaliser("DOCUMENT", f"Certificat de garantie {numero} pour {d.clientNom}")
    return Response(content=pdf, media_type="application/pdf",
                     headers={"Content-Disposition": 'attachment; filename="certificat_garantie.pdf"'})
