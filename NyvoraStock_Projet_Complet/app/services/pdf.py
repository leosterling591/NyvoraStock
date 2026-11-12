"""Service : pdf."""

from PIL import Image as PILImage
from datetime import datetime, timedelta
from fastapi import FastAPI, HTTPException, Request, Query
from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image, Flowable
from typing import Dict, List, Optional
import base64
import db
import json

from app.config import fitz
from app.core import charger_config_entreprise
from app.services.mise_en_page import _mise_en_page_depuis_data, charger_mise_en_page
from app.services.nombres import fcfa, montant_lettres_fcfa


class ZoneLibre(Flowable):
    """Flowable reportlab representant une zone rectangulaire de largeur/hauteur
    FIXES, a l'interieur de laquelle plusieurs blocs de texte (ou une image)
    sont dessines a une position libre (x, y en points, origine en haut a
    gauche de la zone) -- exactement la mise en page choisie par
    l'utilisateur dans l'editeur visuel (glisser-deposer).

    Le fait que la hauteur soit fixe (et non calculee a partir du contenu,
    comme le reste des elements du document) est ce qui permet de melanger
    ces zones "libres" avec le tableau d'articles auto-paginant sans jamais
    faire chevaucher les deux : la zone occupe toujours exactement la place
    prevue dans le flux du document, ni plus ni moins.
    """

    def __init__(self, largeur_pt: float, hauteur_pt: float, dessins: list, fond=None):
        Flowable.__init__(self)
        self.largeur_pt = largeur_pt
        self.hauteur_pt = hauteur_pt
        self.dessins = dessins  # liste de dicts {"para":..,"x":..,"y":..,"w":..} ou {"image":..,"x":..,"y":..,"w":..,"h":..}
        self.fond = fond  # (couleur_hex, opacite, hauteur_pt) ou None -- bande de fond ancree en haut de la zone

    def wrap(self, availWidth, availHeight):
        return (self.largeur_pt, self.hauteur_pt)

    def draw(self):
        c = self.canv
        c.saveState()
        try:
            if self.fond:
                couleur_hex, opacite, fond_hauteur_pt = self.fond
                col = colors.HexColor(couleur_hex)
                c.setFillColor(colors.Color(col.red, col.green, col.blue, alpha=opacite))
                c.rect(0, self.hauteur_pt - fond_hauteur_pt, self.largeur_pt, fond_hauteur_pt, stroke=0, fill=1)
        except Exception:
            pass
        for d in self.dessins:
            try:
                if d.get("image") is not None:
                    c.drawImage(d["image"], d["x"], self.hauteur_pt - d["y"] - d["h"],
                                width=d["w"], height=d["h"], preserveAspectRatio=True, mask="auto")
                else:
                    para = d["para"]
                    w, h = para.wrap(d["w"], self.hauteur_pt)
                    para.drawOn(c, d["x"], self.hauteur_pt - d["y"] - h)
            except Exception:
                pass
        c.restoreState()


def _construire_bloc_texte(bloc_cfg: dict, html: str, largeur_zone_mm: float) -> Optional[dict]:
    """Construit l'entree 'dessin' (voir ZoneLibre) pour un bloc de texte,
    d'apres sa configuration (position/police/couleur/alignement/visibilite)."""
    if not html or not (bloc_cfg or {}).get("visible", True):
        return None
    align_map = {"left": TA_LEFT, "center": TA_CENTER, "right": TA_RIGHT}
    taille = float(bloc_cfg.get("taille", 9))
    gras = bool(bloc_cfg.get("gras", False))
    souligne = bool(bloc_cfg.get("souligne", False))
    couleur = bloc_cfg.get("couleur") or "#000000"
    try:
        colors.HexColor(couleur)
    except Exception:
        couleur = "#000000"
    if souligne:
        html = f"<u>{html}</u>"
    style = ParagraphStyle(
        f"libre_{id(bloc_cfg)}", fontName=("Helvetica-Bold" if gras else "Helvetica"),
        fontSize=taille, leading=taille * 1.32,
        textColor=colors.HexColor(couleur),
        alignment=align_map.get(bloc_cfg.get("align", "left"), TA_LEFT),
    )
    para = Paragraph(html, style)
    largeur = float(bloc_cfg.get("largeur") or largeur_zone_mm) * mm
    return {"para": para, "x": float(bloc_cfg.get("x", 0)) * mm, "y": float(bloc_cfg.get("y", 0)) * mm, "w": largeur}


def charger_compteur_documents() -> dict:
    raw = db.kv_get_text("doc_compteur")
    if raw is None:
        return {}
    try:
        return json.loads(raw)
    except Exception:
        return {}


def sauvegarder_compteur_documents(data: dict):
    db.kv_set_text("doc_compteur", json.dumps(data, ensure_ascii=False, indent=2))


def prochain_numero_document(kind: str) -> str:
    """Numero sequentiel par type de document, format NNN/MM/AAAA (remis a zero
    jamais automatiquement : le compteur ne fait qu'augmenter, comme un vrai
    registre de facturation)."""
    compteur = charger_compteur_documents()
    n = int(compteur.get(kind, 0)) + 1
    compteur[kind] = n
    sauvegarder_compteur_documents(compteur)
    now = datetime.now()
    return f"{n:03d}/{now.month:02d}/{now.year}"


# Paliers de taille pour le tableau d'articles des documents commerciaux,
# de la plus grande police (confortable, pour 1 seul produit) a la plus
# petite (pour un tres grand nombre de produits). build_document_pdf essaie
# ces paliers dans l'ordre et garde le premier (donc le plus grand) qui
# permet au tableau de tenir sur une seule page compte tenu de tout le reste
# du document (en-tete, titre, client, note, signature) -- au lieu de fixer
# une taille a l'avance uniquement d'apres le nombre de lignes, ce qui ne
# tenait pas compte de la place deja prise par le reste du document.
_ECHELLES_TABLE_ARTICLES = [
    dict(police=9.0, police_total=9.5, pad=6.0, pad_total=6.0),
    dict(police=8.5, police_total=9.0, pad=5.0, pad_total=5.0),
    dict(police=8.0, police_total=8.5, pad=4.5, pad_total=4.5),
    dict(police=7.5, police_total=8.0, pad=4.0, pad_total=4.0),
    dict(police=7.0, police_total=7.5, pad=3.0, pad_total=3.0),
    dict(police=6.5, police_total=7.0, pad=2.5, pad_total=2.5),
    dict(police=6.0, police_total=6.5, pad=2.0, pad_total=2.0),
    dict(police=5.5, police_total=6.0, pad=1.5, pad_total=1.5),
]


def build_document_pdf(doc_title: str, numero: str, date_str: str,
                        client_nom: str, client_adresse: str,
                        colonnes: List[str], lignes_affichage: List[list],
                        montant_ht: float, taux_tva: float, taux_ir: float,
                        note_bas: str, afficher_totaux: bool = True,
                        signataire_nom: str = "", signataire_fonction: str = "Directeur Général",
                        client_label: str = "DOIT", mode_totaux: str = "detail",
                        client_extra: dict = None, mise_en_page_override: dict = None,
                        type_document: str = "proforma") -> bytes:
    """Genere un document commercial complet (facture proforma, bordereau, facture
    d'achat, certificat de garantie) avec en-tete d'entreprise configurable, logo,
    numerotation sequentielle, plusieurs lignes d'articles et, si afficher_totaux,
    le detail HT / TVA / IR / NAP / TTC ainsi que le montant en toutes lettres.

    La position de chaque bloc de texte (en-tete et pied de page) suit la mise
    en page enregistree par l'utilisateur depuis l'editeur visuel (Parametres ->
    Editeur de mise en page) pour ce type de document (`type_document` :
    "proforma", "facture-achat", "bordereau" ou "garantie" -- chacun a sa
    propre mise en page, independante des autres) -- ou celle passee
    explicitement dans `mise_en_page_override` pour un apercu de
    modifications pas encore enregistrees."""
    cfg = charger_config_entreprise()
    mep = _mise_en_page_depuis_data(mise_en_page_override) if mise_en_page_override else charger_mise_en_page(type_document)
    styles = getSampleStyleSheet()
    BLUE = colors.HexColor("#122A45")
    MUTED = colors.HexColor("#6B7684")

    def col_alpha(hex_or_color, alpha: float):
        c = colors.HexColor(hex_or_color) if isinstance(hex_or_color, str) else hex_or_color
        return colors.Color(c.red, c.green, c.blue, alpha=alpha)

    BLUE_BG = col_alpha(BLUE, 0.85)
    ROW_ALT_BG = col_alpha("#F5F7FA", 0.55)
    ROW_WHITE_BG = col_alpha("#FFFFFF", 0.45)

    # Couleurs du tableau d'articles (entete de colonnes + ligne de total),
    # personnalisables par l'utilisateur depuis Parametres -> Entreprise &
    # documents (par defaut : vert, comme sur le modele de facture importe).
    try:
        TABLE_HEADER_BG = colors.HexColor(cfg.get("couleurTableEntete") or "#8FC24E")
    except Exception:
        TABLE_HEADER_BG = colors.HexColor("#8FC24E")
    try:
        TABLE_HEADER_TEXT = colors.HexColor(cfg.get("couleurTableTexte") or "#111111")
    except Exception:
        TABLE_HEADER_TEXT = colors.HexColor("#111111")

    elements = []

    # ---- En-tete entreprise : soit un en-tete importe (fichier PDF de l'entreprise
    # decoupe en image), soit le bandeau bleu genere depuis le formulaire ----
    #
    # Deux façons d'utiliser un en-tete importe, selon la hauteur choisie par
    # l'utilisateur au moment de l'import (curseur "Ajustez la hauteur du bandeau") :
    #   - hauteur modeste (bandeau logo/coordonnees, <= 60mm) : l'image est inseree
    #     normalement en haut du document, comme un bloc qui repousse le contenu
    #     en dessous (comportement historique).
    #   - hauteur importante (jusqu'a la page entiere) : l'utilisateur veut ici
    #     reutiliser tout son papier a en-tete (logo + filigrane + bandeau de
    #     logos partenaires en bas) comme un ARRIERE-PLAN. Dans ce cas l'image
    #     est dessinee en fond de chaque page (sous le texte, via le canvas),
    #     et NE CONSOMME PAS d'espace dans le flux du document : le contenu de
    #     la facture commence normalement en haut de page (juste sous le bandeau
    #     logo) au lieu d'etre repousse en bas ou sur la page suivante.
    SEUIL_BANDEAU_SIMPLE_MM = 60
    MARGE_HAUT_FOND_MM = 40  # espace laisse au contenu pour ne pas chevaucher le logo, en mode "arriere-plan"

    entete_inseree = False
    fond_page_callback = None
    top_margin = 14 * mm

    if cfg.get("enteteMode") == "fichier" and cfg.get("enteteImageDataUrl"):
        try:
            raw = cfg["enteteImageDataUrl"]
            if "," in raw and raw.strip().startswith("data:"):
                raw = raw.split(",", 1)[1]
            img_bytes = base64.b64decode(raw)
            pil_img = PILImage.open(BytesIO(img_bytes))
            px_w, px_h = pil_img.size
            hauteur_decoupee_mm = float(cfg.get("enteteHauteurMM") or 35.0)

            if hauteur_decoupee_mm <= SEUIL_BANDEAU_SIMPLE_MM:
                # ---- Mode "bandeau" : comportement historique, image inseree
                # dans le flux, en haut du document ----
                largeur_cible = 178 * mm  # largeur utile de la page (A4 moins les marges)
                hauteur_cible = largeur_cible * (px_h / px_w) if px_w else 0
                elements.append(Image(BytesIO(img_bytes), width=largeur_cible, height=hauteur_cible))
                elements.append(Spacer(1, 5 * mm))
                top_margin = 14 * mm
            else:
                # ---- Mode "arriere-plan" : toute la page (ou une grande partie)
                # importee est dessinee en fond, le contenu commence normalement
                # sans etre repousse ----
                page_w, page_h = A4

                def fond_page_callback(canvas, _doc, _img_bytes=img_bytes, _px_w=px_w, _px_h=px_h,
                                        _page_w=page_w, _page_h=page_h):
                    try:
                        reader = ImageReader(BytesIO(_img_bytes))
                        largeur_dessin = _page_w
                        hauteur_dessin = largeur_dessin * (_px_h / _px_w) if _px_w else 0
                        y = _page_h - hauteur_dessin  # ancre l'image en haut de la page
                        canvas.saveState()
                        canvas.drawImage(reader, 0, y, width=largeur_dessin, height=hauteur_dessin,
                                          preserveAspectRatio=True, anchor='n', mask='auto')
                        canvas.restoreState()
                    except Exception:
                        pass

                top_margin = MARGE_HAUT_FOND_MM * mm
            entete_inseree = True
        except Exception:
            entete_inseree = False

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, topMargin=top_margin, bottomMargin=16 * mm,
                             leftMargin=16 * mm, rightMargin=16 * mm)

    largeur_contenu_mm = 178.0
    entete_cfg = mep["entete"]
    bandeau_cfg = mep["bandeau"]

    # ---- Zone d'en-tete libre : bandeau logo/nom/coordonnees (mode formulaire
    # uniquement) + titre/numero/date + bloc client, tous positionnes d'apres
    # la mise en page enregistree par l'utilisateur (editeur visuel). ----
    dessins_entete = []
    fond_entete = None
    if not entete_inseree:
        fond_entete = (bandeau_cfg["couleur"], bandeau_cfg["opacite"], bandeau_cfg["hauteurMM"] * mm) if bandeau_cfg.get("actif") else None
        if cfg.get("logoDataUrl") and entete_cfg["blocs"]["logo"].get("visible", True):
            try:
                raw = cfg["logoDataUrl"]
                if "," in raw and raw.strip().startswith("data:"):
                    raw = raw.split(",", 1)[1]
                img_bytes_logo = base64.b64decode(raw)
                b = entete_cfg["blocs"]["logo"]
                taille_logo = float(b.get("largeur") or 26) * mm
                dessins_entete.append({"image": ImageReader(BytesIO(img_bytes_logo)),
                                        "x": float(b.get("x", 0)) * mm, "y": float(b.get("y", 0)) * mm,
                                        "w": taille_logo, "h": taille_logo})
            except Exception:
                pass
        d = _construire_bloc_texte(entete_cfg["blocs"]["nomEntreprise"], esc_html(cfg.get("nomEntreprise") or "NyvoraStock"), largeur_contenu_mm)
        if d:
            dessins_entete.append(d)
        if cfg.get("activite"):
            d = _construire_bloc_texte(entete_cfg["blocs"]["activite"], esc_html(cfg["activite"]), largeur_contenu_mm)
            if d:
                dessins_entete.append(d)
        contact_bits = [x for x in [
            ("Tel: " + cfg["telephone"]) if cfg.get("telephone") else "",
            ("Email: " + cfg["email"]) if cfg.get("email") else "",
        ] if x]
        if contact_bits:
            d = _construire_bloc_texte(entete_cfg["blocs"]["contact"], "<br/>".join(contact_bits), largeur_contenu_mm)
            if d:
                dessins_entete.append(d)

    # ---- Titre + numero + date ----
    date_line = f"{esc_html(cfg.get('ville') or '')} le {date_str}".strip()
    d = _construire_bloc_texte(entete_cfg["blocs"]["dateLigne"], date_line, largeur_contenu_mm)
    if d:
        dessins_entete.append(d)
    d = _construire_bloc_texte(entete_cfg["blocs"]["titreDocument"], f"{esc_html(doc_title)} N&#176; {esc_html(numero)}", largeur_contenu_mm)
    if d:
        dessins_entete.append(d)

    # ---- Bloc client / destinataire ----
    if client_nom:
        lignes_client = [f"<b>{esc_html(client_label)}&nbsp;: {esc_html(client_nom)}</b>"]
        if client_adresse:
            lignes_client.append(f"<b>ADRESSE&nbsp;: {esc_html(client_adresse)}</b>")
        champs_extra = [
            ("Siège", (client_extra or {}).get("siege")),
            ("Boîte postale", (client_extra or {}).get("boitePostale")),
            ("RCCM", (client_extra or {}).get("rccm")),
            ("NIU", (client_extra or {}).get("niu")),
            ("Numéro contribuable", (client_extra or {}).get("contribuable")),
            ("Tel", (client_extra or {}).get("telephone")),
            ("Email", (client_extra or {}).get("email")),
            ("Web", (client_extra or {}).get("web")),
        ]
        for label, val in champs_extra:
            if val and str(val).strip():
                lignes_client.append(f"<font size=8.5 color='#6B7684'>{esc_html(label)}&nbsp;: {esc_html(val)}</font>")
        if cfg.get("rccm"):
            lignes_client.append(f"<font size=8 color='#6B7684'>RCCM fournisseur&nbsp;: {esc_html(cfg['rccm'])}</font>")
        d = _construire_bloc_texte(entete_cfg["blocs"]["clientBloc"], "<br/>".join(lignes_client), largeur_contenu_mm)
        if d:
            dessins_entete.append(d)

    # Blocs de texte libre ajoutes par l'utilisateur dans l'editeur (zone en-tete).
    for libre in entete_cfg.get("libres", []):
        d = _construire_bloc_texte(libre, esc_html(libre.get("texte", "")), largeur_contenu_mm)
        if d:
            dessins_entete.append(d)

    zone_entete = ZoneLibre(largeur_contenu_mm * mm, entete_cfg["hauteurMM"] * mm, dessins_entete, fond=fond_entete)
    elements.append(zone_entete)

    # Position dans `elements` ou se termine l'en-tete et ou commence le corps
    # du document (tableau, totaux...). Sert plus bas a centrer verticalement
    # tout le corps dans l'espace restant de la page.
    index_debut_corps = len(elements)

    # ---- Zone de pied de page libre : montant en toutes lettres + note de bas
    # + signature, positionnes d'apres la mise en page enregistree par
    # l'utilisateur. Construite par cette fonction plus bas, une fois le
    # montant TTC connu (necessaire pour "Arretee la presente facture a la
    # somme de ..."), et reutilisee que le document ait un tableau ou non. ----
    pied_cfg = mep["pied"]

    def _construire_zone_pied(montant_ttc_val: float) -> ZoneLibre:
        dessins_pied = []
        if afficher_totaux:
            html_montant = (
                "<i>Arrêtée la présente facture à la somme de :</i><br/>"
                f"<b>{esc_html(montant_lettres_fcfa(montant_ttc_val).upper())}</b>"
            )
            d = _construire_bloc_texte(pied_cfg["blocs"]["montantLettres"], html_montant, largeur_contenu_mm)
            if d:
                dessins_pied.append(d)
        if note_bas:
            note_html = "<br/>".join(esc_html(l) for l in str(note_bas).split("\n"))
            d = _construire_bloc_texte(pied_cfg["blocs"]["note"], note_html, largeur_contenu_mm)
            if d:
                dessins_pied.append(d)
        # Comme sur le modele importe : pas de cadre ni de fond colore, juste le
        # titre (« LA DIRECTION » par defaut) en gras et SOULIGNE, au-dessus de
        # l'espace ou seront apposes cachet et signature manuscrite.
        titre_signataire = signataire_fonction or "LA DIRECTION"
        sign_txt = f"<u>{esc_html(titre_signataire)}</u>"
        if signataire_nom:
            sign_txt = f"<u>{esc_html(signataire_nom)}</u>"
            if signataire_fonction:
                sign_txt += f"<br/>{esc_html(signataire_fonction)}"
        d = _construire_bloc_texte(pied_cfg["blocs"]["signature"], sign_txt, largeur_contenu_mm)
        if d:
            dessins_pied.append(d)
        for libre in pied_cfg.get("libres", []):
            dl = _construire_bloc_texte(libre, esc_html(libre.get("texte", "")), largeur_contenu_mm)
            if dl:
                dessins_pied.append(dl)
        return ZoneLibre(largeur_contenu_mm * mm, pied_cfg["hauteurMM"] * mm, dessins_pied)

    footer_elements = []

    # ---- Tableau des lignes, avec la (ou les) ligne(s) de total COLLEES juste en
    # dessous, dans le meme tableau (memes bordures, meme couleur d'entete) --
    # comme sur le modele de facture importe, au lieu d'un encadre de totaux
    # separe et decolle sur la droite. ----
    #
    # La police et l'espacement du tableau ne sont PAS fixes a l'avance selon
    # le nombre de produits : on mesure d'abord la place qu'occupera tout le
    # reste du document (en-tete, titre, client, note, signature...), puis on
    # essaie plusieurs tailles de police -- de la plus grande a la plus petite
    # -- et on garde la plus grande qui permet au tableau de tenir sur une
    # seule page. Ainsi, 1 produit garde une belle police confortable, et plus
    # les produits augmentent (10, 15, 20...), plus la police et le padding se
    # reduisent automatiquement pour continuer a tenir sur une seule page.
    montant_ttc = 0.0
    if colonnes and lignes_affichage:
        data = [colonnes] + [list(r) for r in lignes_affichage]
        col_count = len(colonnes)
        nb_lignes_articles = len(lignes_affichage)
        first_w = 10 * mm
        last_cols_w = (178 * mm - first_w) / (col_count - 1) if col_count > 1 else 178 * mm
        widths = [first_w] + [last_cols_w] * (col_count - 1)

        # ---- Commandes de style STRUCTURELLES (independantes de la taille de
        # police) : grille, alignements, fonds de couleur... ----
        style_cmds_base = [
            ("BACKGROUND", (0, 0), (-1, 0), TABLE_HEADER_BG),
            ("TEXTCOLOR", (0, 0), (-1, 0), TABLE_HEADER_TEXT),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("GRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#DDDDDD")),
            ("ALIGN", (0, 0), (0, -1), "CENTER"),
            ("ALIGN", (2, 1), (-1, nb_lignes_articles), "RIGHT"),
            ("ROWBACKGROUNDS", (0, 1), (-1, nb_lignes_articles), [ROW_WHITE_BG, ROW_ALT_BG]),
            # Colonne N° coloree sur toute sa hauteur (entete + lignes d'articles),
            # avec la meme couleur que l'entete du tableau (personnalisable depuis
            # Parametres -> Entreprise & documents -> Couleur du tableau), comme
            # sur le modele de facture importe.
            ("BACKGROUND", (0, 0), (0, nb_lignes_articles), TABLE_HEADER_BG),
            ("TEXTCOLOR", (0, 0), (0, nb_lignes_articles), TABLE_HEADER_TEXT),
            ("FONTNAME", (0, 1), (0, nb_lignes_articles), "Helvetica-Bold"),
        ]

        lignes_totaux = []  # (libelle, valeur_formattee, mise_en_avant)
        if afficher_totaux and col_count > 1:
            if mode_totaux == "unique":
                montant_ttc = montant_ht
                lignes_totaux.append(("MONTANT TOTAL", fcfa(montant_ttc), True))
            else:
                tva = montant_ht * (taux_tva or 0) / 100.0
                ttc = montant_ht + tva
                montant_ttc = ttc
                lignes_totaux.append(("TOTAL HT", fcfa(montant_ht), False))
                lignes_totaux.append((f"TVA {taux_tva:g}%", fcfa(tva), False))
                if taux_ir and taux_ir > 0:
                    ir = montant_ht * taux_ir / 100.0
                    nap = ttc - ir
                    lignes_totaux.append((f"IR {taux_ir:g}%", fcfa(ir), False))
                    lignes_totaux.append(("NET A PERCEVOIR", fcfa(nap), False))
                lignes_totaux.append(("TOTAL TTC", fcfa(ttc), True))

            for i, (libelle, valeur, mise_en_avant) in enumerate(lignes_totaux):
                row_idx = nb_lignes_articles + 1 + i
                row = [""] * col_count
                row[0] = libelle
                row[-1] = valeur
                data.append(row)
                style_cmds_base.append(("SPAN", (0, row_idx), (col_count - 2, row_idx)))
                style_cmds_base.append(("ALIGN", (0, row_idx), (col_count - 2, row_idx), "CENTER"))
                style_cmds_base.append(("ALIGN", (col_count - 1, row_idx), (col_count - 1, row_idx), "RIGHT"))
                style_cmds_base.append(("FONTNAME", (0, row_idx), (-1, row_idx), "Helvetica-Bold"))
                if mise_en_avant:
                    style_cmds_base.append(("BACKGROUND", (0, row_idx), (-1, row_idx), TABLE_HEADER_BG))
                    style_cmds_base.append(("TEXTCOLOR", (0, row_idx), (-1, row_idx), TABLE_HEADER_TEXT))
                else:
                    style_cmds_base.append(("BACKGROUND", (0, row_idx), (-1, row_idx), colors.white))

        def _style_cmds_taille(echelle: dict) -> list:
            """Commandes de style qui DEPENDENT de la taille choisie (police,
            padding) : generees a part pour pouvoir les essayer plusieurs fois
            avec des tailles differentes, sans reconstruire le reste."""
            cmds = [
                ("FONTSIZE", (0, 0), (-1, -1), echelle["police"]),
                ("TOPPADDING", (0, 0), (-1, -1), echelle["pad"]),
                ("BOTTOMPADDING", (0, 0), (-1, -1), echelle["pad"]),
            ]
            for i, (_, _, mise_en_avant) in enumerate(lignes_totaux):
                row_idx = nb_lignes_articles + 1 + i
                cmds.append(("TOPPADDING", (0, row_idx), (-1, row_idx), echelle["pad_total"]))
                cmds.append(("BOTTOMPADDING", (0, row_idx), (-1, row_idx), echelle["pad_total"]))
                if mise_en_avant:
                    cmds.append(("FONTSIZE", (0, row_idx), (-1, row_idx), echelle["police_total"]))
            return cmds

        def _construire_table(echelle: dict) -> Table:
            t = Table(data, colWidths=widths, hAlign="LEFT")
            t.setStyle(TableStyle(style_cmds_base + _style_cmds_taille(echelle)))
            return t

        # ---- Zone de pied de page (montant en toutes lettres, positionnee
        # d'apres la mise en page enregistree) qui suivra le tableau. Construite
        # ici (plutot qu'apres la boucle de choix de police) pour pouvoir
        # mesurer la place qu'il lui reste, montant_ttc etant deja connu. ----
        elements_apres_table = [_construire_zone_pied(montant_ttc)]

        # ---- Choix de la plus grande police qui permet au tableau de tenir,
        # compte tenu de tout ce qu'occupent deja l'en-tete/titre/client (deja
        # dans `elements`) et ce qui suivra (note + signature, mesurees a
        # l'avance dans `footer_elements`). ----
        content_width = 178 * mm
        _, page_h = A4
        usable_height = page_h - top_margin - 16 * mm  # 16mm = bottomMargin du doc
        MARGE_SECURITE = 8 * mm  # coussin de securite contre les ecarts d'arrondi de mise en page

        def _hauteur(flowables) -> float:
            total = 0.0
            for _el in flowables:
                _, h = _el.wrap(content_width, usable_height)
                total += h
            return total

        hauteur_hors_table = _hauteur(elements) + _hauteur(elements_apres_table) + _hauteur(footer_elements)
        hauteur_disponible_table = usable_height - hauteur_hors_table - MARGE_SECURITE

        tbl = None
        for echelle in _ECHELLES_TABLE_ARTICLES:
            candidat = _construire_table(echelle)
            _, h_candidat = candidat.wrap(content_width, usable_height)
            if h_candidat <= hauteur_disponible_table:
                tbl = candidat
                break
        if tbl is None:
            # Meme la plus petite police ne suffit pas (tres grand nombre de
            # produits) : on la garde quand meme, au mieux -- le document
            # continuera sur une 2e page plutot que de couper le tableau.
            tbl = _construire_table(_ECHELLES_TABLE_ARTICLES[-1])

        elements.append(tbl)
        elements.extend(elements_apres_table)
    else:
        elements.append(_construire_zone_pied(montant_ttc))

    # ---- Centrage vertical de tout le corps du document sur la page ----
    # Avant : quand il y avait peu de lignes d'articles, le titre + tableau +
    # totaux tenaient en quelques centimetres et tout se retrouvait "colle" en
    # haut de la page, avec un grand vide en dessous. Maintenant, on mesure la
    # hauteur reelle de TOUT le contenu (en-tete non compris, qui reste un
    # bandeau fixe en haut de page) -- titre, tableau, totaux, note, signature
    # -- et, s'il reste de la place, on insere un espace juste avant le titre
    # (donc APRES l'en-tete) pour que ce bloc soit centre verticalement dans
    # la page, que la facture contienne 1 produit ou 15. Quand il y a beaucoup
    # de produits, cet espace redevient nul : la police du tableau, deja
    # ajustee juste au-dessus (_ECHELLES_TABLE_ARTICLES), fait alors
    # l'essentiel du travail pour que tout continue de tenir sur une page.
    try:
        content_width = 178 * mm
        _, page_h = A4
        usable_height = page_h - top_margin - 16 * mm  # 16mm = bottomMargin du doc
        hauteur_totale = 0.0
        for _el in elements + footer_elements:
            _, h = _el.wrap(content_width, usable_height)
            hauteur_totale += h
        espace_restant = usable_height - hauteur_totale
        if espace_restant > 6 * mm:
            elements.insert(index_debut_corps, Spacer(1, espace_restant / 2))
    except Exception:
        pass

    elements.extend(footer_elements)

    if fond_page_callback:
        doc.build(elements, onFirstPage=fond_page_callback, onLaterPages=fond_page_callback)
    else:
        doc.build(elements)
    return buf.getvalue()


def esc_html(s) -> str:
    """Echappement minimal pour les Paragraph reportlab (qui interpretent un sous-ensemble de HTML)."""
    return (str(s or "")
            .replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def build_pdf(doc_title: str, info_lines: List[str], columns: List[str], rows: List[list],
              total_label: str = None, total_value: str = None, footer: str = None) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, topMargin=18 * mm, bottomMargin=18 * mm,
                             leftMargin=18 * mm, rightMargin=18 * mm)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("doctitle", parent=styles["Heading1"], fontSize=17,
                                  textColor=colors.HexColor("#122A45"), spaceAfter=2)
    brand_style = ParagraphStyle("brand", parent=styles["Normal"], fontSize=10,
                                  textColor=colors.HexColor("#6B7684"))

    elements = [
        Paragraph("NyvoraStock", ParagraphStyle("b", fontSize=14, textColor=colors.HexColor("#1D5FA3"))),
        Paragraph(doc_title, title_style),
        Spacer(1, 3 * mm),
    ]
    for line in info_lines:
        elements.append(Paragraph(line, brand_style))
    elements.append(Spacer(1, 6 * mm))

    if columns and rows:
        data = [columns] + rows
        t = Table(data, hAlign="LEFT")
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#122A45")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, -1), 9.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("GRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#DDDDDD")),
            ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F5F7FA")]),
        ]))
        elements.append(t)

    if total_label:
        elements.append(Spacer(1, 6 * mm))
        elements.append(Paragraph(f"<b>{total_label} : {total_value}</b>",
                                   ParagraphStyle("tot", parent=styles["Normal"], fontSize=12,
                                                  alignment=2, textColor=colors.HexColor("#122A45"))))
    if footer:
        elements.append(Spacer(1, 10 * mm))
        elements.append(Paragraph(footer, ParagraphStyle("foot", parent=styles["Normal"], fontSize=9,
                                                           textColor=colors.HexColor("#6B7684"))))

    doc.build(elements)
    return buf.getvalue()


def _decoder_data_url(raw: str) -> bytes:
    if "," in raw and raw.strip().startswith("data:"):
        raw = raw.split(",", 1)[1]
    return base64.b64decode(raw)


def _rendre_premiere_page_pdf(pdf_bytes: bytes, dpi: int = 200):
    """Rend la 1ere page d'un PDF en image PNG (bytes) + dimensions de la page en mm."""
    if fitz is None:
        raise HTTPException(500, "Le module PyMuPDF n'est pas installé sur ce poste (pip install pymupdf).")
    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    except Exception:
        raise HTTPException(400, "Ce fichier n'est pas un PDF valide.")
    if doc.page_count < 1:
        raise HTTPException(400, "Ce PDF ne contient aucune page.")
    page = doc[0]
    largeur_mm = page.rect.width / 72.0 * 25.4
    hauteur_mm = page.rect.height / 72.0 * 25.4
    zoom = dpi / 72.0
    pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom))
    png_bytes = pix.tobytes("png")
    doc.close()
    return png_bytes, largeur_mm, hauteur_mm
