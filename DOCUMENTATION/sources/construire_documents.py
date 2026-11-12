"""Construit les documents Word (.docx) de NyvoraStock a partir des sources texte (.md).

Usage : python construire_documents.py
Les PDF et le sommaire sont ensuite produits par Word : voir exporter_pdf.ps1.

Syntaxe des sources : titres #, ##, ### ; puces "- " (et "  - ") ; etapes "1. " ;
encadres "> [NOTE|ASTUCE|ATTENTION|IMPORTANT] texte" ; tableaux "| a | b |" (largeurs
optionnelles avec "@colonnes: 30,70") ; images "![Legende](captures/x.jpg){largeur_cm}" ;
blocs ``` ; gras **x**, italique *x*, code `x`, champ a completer {{x}}.
Directives : @sommaire, @saut, @centre: texte, @signatures ... @fin (colonnes separees par " || ").
"""
import datetime
import re
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image

ICI = Path(__file__).resolve().parent
SORTIE = ICI.parent
LOGO_SOURCE = ICI.parent.parent / "NyvoraStock_Projet_Complet" / "assets" / "icons" / "nyvorastock.png"

MARINE, BLEU, TURQUOISE, GRIS, FOND, BORD = "122A45", "1F5FAD", "0FA9B0", "5B6675", "F3F6FA", "D0D7E2"
ENCADRES = {
    "NOTE": ("Note", "1F5FAD", "EAF2FB"),
    "ASTUCE": ("Astuce", "2E8B57", "EAF6EF"),
    "ATTENTION": ("Attention", "D9890B", "FFF6E3"),
    "IMPORTANT": ("Important", "C0392B", "FDECEC"),
}
LARGEUR_TEXTE = 9298          # twips (A4 - marges de 2,3 cm)
EMU_PAR_CM = 360000
NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
      'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
      'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
      'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"')


# ------------------------------------------------------------------ runs
def rpr(gras=False, italique=False, code=False, surligne=False, couleur=None, taille=None, police=None):
    x = []
    if code or police:
        f = police or "Consolas"
        x.append(f'<w:rFonts w:ascii="{f}" w:hAnsi="{f}" w:cs="{f}"/>')
    if gras:
        x.append("<w:b/><w:bCs/>")
    if italique:
        x.append("<w:i/><w:iCs/>")
    if couleur:
        x.append(f'<w:color w:val="{couleur}"/>')
    if taille or code:
        t = taille or 9
        x.append(f'<w:sz w:val="{int(t * 2)}"/><w:szCs w:val="{int(t * 2)}"/>')
    if surligne:
        x.append('<w:highlight w:val="yellow"/>')
    if code:
        x.append(f'<w:shd w:val="clear" w:color="auto" w:fill="{FOND}"/>')
    return f"<w:rPr>{''.join(x)}</w:rPr>" if x else ""


def run(texte, **kw):
    if texte == "":
        return ""
    morceaux = texte.split("\t")
    sortie = []
    for i, m in enumerate(morceaux):
        if i:
            sortie.append(f"<w:r>{rpr(**kw)}<w:tab/></w:r>")
        if m:
            sortie.append(f'<w:r>{rpr(**kw)}<w:t xml:space="preserve">{escape(m)}</w:t></w:r>')
    return "".join(sortie)


MOTIF_INLINE = re.compile(r"(\*\*.+?\*\*|`[^`]+`|\{\{.+?\}\}|(?<![\w*])\*(?!\s)[^*]+?(?<!\s)\*(?![\w*]))")


def inline(texte, **base):
    """Convertit le balisage en ligne (**gras**, *italique*, `code`, {{a completer}}) en runs Word."""
    sortie = []
    for morceau in MOTIF_INLINE.split(texte):
        if not morceau:
            continue
        if morceau.startswith("**") and morceau.endswith("**") and len(morceau) > 4:
            sortie.append(inline(morceau[2:-2], **{**base, "gras": True}))
        elif morceau.startswith("`") and morceau.endswith("`") and len(morceau) > 2:
            sortie.append(run(morceau[1:-1], **{**base, "code": True}))
        elif morceau.startswith("{{") and morceau.endswith("}}"):
            sortie.append(run(morceau[2:-2], **{**base, "surligne": True}))
        elif morceau.startswith("*") and morceau.endswith("*") and len(morceau) > 2:
            sortie.append(inline(morceau[1:-1], **{**base, "italique": True}))
        else:
            sortie.append(run(morceau, **base))
    return "".join(sortie)


# ------------------------------------------------------------------ paragraphes
def para(contenu, style=None, align=None, garder_suivant=False, avant=None, apres=None, retrait=None,
         suspendu=None, fond=None, bordure_gauche=None, saut_avant=False, interligne=None, garder_lignes=False):
    p = []
    if style:
        p.append(f'<w:pStyle w:val="{style}"/>')
    if garder_suivant:
        p.append("<w:keepNext/>")
    if garder_lignes:
        p.append("<w:keepLines/>")
    if saut_avant:
        p.append("<w:pageBreakBefore/>")
    if bordure_gauche:
        p.append(f'<w:pBdr><w:left w:val="single" w:sz="18" w:space="8" w:color="{bordure_gauche}"/></w:pBdr>')
    if fond:
        p.append(f'<w:shd w:val="clear" w:color="auto" w:fill="{fond}"/>')
    if avant is not None or apres is not None or interligne:
        attrs = ""
        if avant is not None:
            attrs += f' w:before="{avant}"'
        if apres is not None:
            attrs += f' w:after="{apres}"'
        if interligne:
            attrs += f' w:line="{interligne}" w:lineRule="auto"'
        p.append(f"<w:spacing{attrs}/>")
    if retrait is not None or suspendu is not None:
        attrs = f' w:left="{retrait or 0}"'
        if suspendu:
            attrs += f' w:hanging="{suspendu}"'
        p.append(f"<w:ind{attrs}/>")
    if align:
        p.append(f'<w:jc w:val="{align}"/>')
    ppr = f"<w:pPr>{''.join(p)}</w:pPr>" if p else ""
    return f"<w:p>{ppr}{contenu}</w:p>"


def saut_de_page():
    return '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'


# ------------------------------------------------------------------ tableaux
def cellule(paragraphes, largeur, fond=None, bordures=None, marges=None, valign=None):
    tc = [f'<w:tcW w:w="{largeur}" w:type="dxa"/>']
    if bordures:
        tc.append(f"<w:tcBorders>{bordures}</w:tcBorders>")
    if fond:
        tc.append(f'<w:shd w:val="clear" w:color="auto" w:fill="{fond}"/>')
    if marges:
        tc.append(f"<w:tcMar>{marges}</w:tcMar>")
    if valign:
        tc.append(f'<w:vAlign w:val="{valign}"/>')
    return f"<w:tc><w:tcPr>{''.join(tc)}</w:tcPr>{paragraphes or '<w:p/>'}</w:tc>"


def tableau_xml(lignes, largeurs, bordure=BORD, entete=True, zebre=True, taille=9.5, sans_bordure=False):
    if sans_bordure:
        bord = "".join(f'<w:{c} w:val="nil"/>' for c in ("top", "left", "bottom", "right", "insideH", "insideV"))
    else:
        bord = "".join(f'<w:{c} w:val="single" w:sz="4" w:space="0" w:color="{bordure}"/>'
                       for c in ("top", "left", "bottom", "right", "insideH", "insideV"))
    xml = [f'<w:tbl><w:tblPr><w:tblW w:w="{sum(largeurs)}" w:type="dxa"/><w:tblBorders>{bord}</w:tblBorders>'
           '<w:tblLayout w:type="fixed"/><w:tblCellMar><w:top w:w="55" w:type="dxa"/><w:left w:w="100" w:type="dxa"/>'
           '<w:bottom w:w="55" w:type="dxa"/><w:right w:w="100" w:type="dxa"/></w:tblCellMar>'
           '<w:tblLook w:val="04A0" w:firstRow="1" w:lastRow="0" w:firstColumn="0" w:lastColumn="0" w:noHBand="0" w:noVBand="1"/>'
           "</w:tblPr><w:tblGrid>" + "".join(f'<w:gridCol w:w="{l}"/>' for l in largeurs) + "</w:tblGrid>"]
    for i, ligne in enumerate(lignes):
        est_entete = entete and i == 0
        trpr = "<w:trPr><w:cantSplit/>" + ("<w:tblHeader/>" if est_entete else "") + "</w:trPr>"
        cellules = []
        for j, largeur in enumerate(largeurs):
            texte = ligne[j] if j < len(ligne) else ""
            if est_entete:
                contenu = para(inline(texte, gras=True, couleur="FFFFFF", taille=taille), apres=0, avant=0, garder_suivant=True)
                cellules.append(cellule(contenu, largeur, fond=MARINE))
            else:
                fond = "F7F9FC" if (zebre and i % 2 == 0) else None
                contenu = "".join(para(inline(t, taille=taille), apres=0, avant=0) for t in texte.split("<br>"))
                cellules.append(cellule(contenu, largeur, fond=fond))
        xml.append(f"<w:tr>{trpr}{''.join(cellules)}</w:tr>")
    xml.append("</w:tbl>")
    return "".join(xml) + para("", apres=60, avant=0)


def encadre(type_, texte):
    libelle, couleur, fond = ENCADRES[type_]
    bords = (f'<w:top w:val="nil"/><w:bottom w:val="nil"/><w:right w:val="nil"/>'
             f'<w:left w:val="single" w:sz="24" w:space="0" w:color="{couleur}"/>')
    paragraphes = []
    for k, bloc in enumerate(texte.split("<br>")):
        prefixe = run(libelle + " : ", gras=True, couleur=couleur, taille=10) if k == 0 else ""
        paragraphes.append(para(prefixe + inline(bloc, taille=10), apres=40, avant=40 if k == 0 else 0))
    tbl = (f'<w:tbl><w:tblPr><w:tblW w:w="{LARGEUR_TEXTE}" w:type="dxa"/><w:tblBorders>'
           '<w:top w:val="nil"/><w:left w:val="nil"/><w:bottom w:val="nil"/><w:right w:val="nil"/>'
           '<w:insideH w:val="nil"/><w:insideV w:val="nil"/></w:tblBorders><w:tblLayout w:type="fixed"/>'
           '<w:tblCellMar><w:top w:w="80" w:type="dxa"/><w:left w:w="160" w:type="dxa"/><w:bottom w:w="80" w:type="dxa"/>'
           '<w:right w:w="140" w:type="dxa"/></w:tblCellMar></w:tblPr>'
           f'<w:tblGrid><w:gridCol w:w="{LARGEUR_TEXTE}"/></w:tblGrid><w:tr><w:trPr><w:cantSplit/></w:trPr>'
           f'{cellule("".join(paragraphes), LARGEUR_TEXTE, fond=fond, bordures=bords)}</w:tr></w:tbl>')
    return tbl + para("", apres=40, avant=0)


# ------------------------------------------------------------------ images
class Medias:
    def __init__(self):
        self.fichiers = []   # (nom dans le docx, octets)
        self.rels = []       # (rId, cible)
        self.n = 0

    def ajouter(self, chemin: Path):
        self.n += 1
        ext = chemin.suffix.lower().lstrip(".")
        nom = f"image{self.n}.{ext}"
        self.fichiers.append((nom, chemin.read_bytes()))
        rid = f"rIdImg{self.n}"
        self.rels.append((rid, f"media/{nom}"))
        return rid, self.n


def image_xml(medias, chemin: Path, largeur_cm, bordure=True):
    rid, n = medias.ajouter(chemin)
    with Image.open(chemin) as im:
        lp, hp = im.size
    cx = int(largeur_cm * EMU_PAR_CM)
    cy = int(cx * hp / lp)
    ligne = (f'<a:ln w="6350"><a:solidFill><a:srgbClr val="{BORD}"/></a:solidFill></a:ln>' if bordure else "")
    return (f'<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/>'
            f'<wp:effectExtent l="0" t="0" r="0" b="0"/><wp:docPr id="{n}" name="Image {n}"/>'
            '<wp:cNvGraphicFramePr><a:graphicFrameLocks noChangeAspect="1"/></wp:cNvGraphicFramePr>'
            '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic>'
            f'<pic:nvPicPr><pic:cNvPr id="{n}" name="{escape(chemin.name)}"/><pic:cNvPicPr/></pic:nvPicPr>'
            f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>{ligne}</pic:spPr></pic:pic></a:graphicData></a:graphic>'
            "</wp:inline></w:drawing></w:r>")


def logo_recadre() -> Path:
    cible = ICI / "logo_nyvorastock.png"
    if not cible.exists():
        with Image.open(LOGO_SOURCE) as im:
            im = im.convert("RGBA")
            fond = Image.new("RGBA", im.size, (255, 255, 255, 255))
            fond.alpha_composite(im)
            gris = fond.convert("L").point(lambda v: 255 if v < 240 else 0)
            boite = gris.getbbox()
            fond.crop(boite).convert("RGB").save(cible)
    return cible


# ------------------------------------------------------------------ corps du document
def construire_corps(lignes, meta, medias):
    xml = []
    fig = 0
    i = 0
    nouvelle_page = meta.get("chapitre_nouvelle_page", "oui") == "oui"
    compact = meta.get("compact") == "oui"
    premier_h1 = True
    largeurs_suivantes = None
    while i < len(lignes):
        l = lignes[i].rstrip("\n")
        s = l.strip()
        if not s:
            i += 1
            continue
        if s == "@sommaire":
            xml.append(para(run("Sommaire", gras=True, couleur=MARINE, taille=18), apres=200, avant=0))
            xml.append('<w:p><w:pPr><w:pStyle w:val="TOC1"/></w:pPr><w:r><w:fldChar w:fldCharType="begin" w:dirty="true"/></w:r>'
                       '<w:r><w:instrText xml:space="preserve"> TOC \\o "1-2" \\h \\z \\u </w:instrText></w:r>'
                       '<w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t>Sommaire : clic droit puis '
                       '« Mettre à jour les champs ».</w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r></w:p>')
            i += 1
            continue
        if s == "@saut":
            xml.append(saut_de_page())
            i += 1
            continue
        if s.startswith("@colonnes:"):
            largeurs_suivantes = [float(x) for x in s.split(":", 1)[1].split(",")]
            i += 1
            continue
        if s.startswith("@centre:"):
            xml.append(para(inline(s.split(":", 1)[1].strip()), align="center", apres=80))
            i += 1
            continue
        if s == "@signatures":
            rangs = []
            i += 1
            while i < len(lignes) and lignes[i].strip() != "@fin":
                if lignes[i].strip():
                    rangs.append([c.strip() for c in lignes[i].strip().split("||")])
                i += 1
            i += 1
            nb = max(len(r) for r in rangs)
            larg = [LARGEUR_TEXTE // nb] * nb
            cellules = []
            for c in range(nb):
                ps = "".join(para(inline(r[c] if c < len(r) else ""), apres=90, garder_suivant=True) for r in rangs)
                ps += para("", apres=900) + para(run("Signature et cachet", italique=True, couleur=GRIS, taille=9), apres=0)
                bords = (f'<w:top w:val="single" w:sz="8" w:space="0" w:color="{MARINE}"/><w:left w:val="nil"/>'
                         '<w:bottom w:val="nil"/><w:right w:val="nil"/>')
                cellules.append(cellule(ps, larg[c], bordures=bords,
                                        marges='<w:left w:w="120" w:type="dxa"/><w:right w:w="240" w:type="dxa"/>'))
            grille = "".join(f'<w:gridCol w:w="{x}"/>' for x in larg)
            xml.append(f'<w:tbl><w:tblPr><w:tblW w:w="{LARGEUR_TEXTE}" w:type="dxa"/><w:tblLayout w:type="fixed"/></w:tblPr>'
                       f'<w:tblGrid>{grille}</w:tblGrid>'
                       f'<w:tr><w:trPr><w:cantSplit/></w:trPr>{"".join(cellules)}</w:tr></w:tbl>')
            xml.append(para("", apres=0))
            continue
        if s.startswith("```"):
            i += 1
            bloc = []
            while i < len(lignes) and not lignes[i].strip().startswith("```"):
                bloc.append(lignes[i].rstrip("\n"))
                i += 1
            i += 1
            plus_longue = max((len(b) for b in bloc), default=0)
            taille_code = 8.5 if plus_longue <= 80 else (7.5 if plus_longue <= 95 else 6.5)
            for k, b in enumerate(bloc):
                xml.append(para(run(b if b else " ", code=True, taille=taille_code), apres=0, avant=0, fond=FOND,
                                bordure_gauche=BLEU, retrait=170, garder_suivant=k < len(bloc) - 1, interligne=240))
            xml.append(para("", apres=40, avant=0))
            continue
        m = re.match(r"^(#{1,3})\s+(.*)$", s)
        if m:
            niveau = len(m.group(1))
            saut = niveau == 1 and nouvelle_page and not premier_h1
            if niveau == 1:
                premier_h1 = False
            xml.append(para(inline(m.group(2)), style=f"Heading{niveau}", saut_avant=saut))
            i += 1
            continue
        m = re.match(r"^!\[(.*?)\]\((.*?)\)(?:\{([\d.]+)\})?$", s)
        if m:
            fig += 1
            chemin = (ICI / m.group(2)).resolve()
            largeur = float(m.group(3) or 16)
            xml.append(para(image_xml(medias, chemin, largeur), align="center", garder_suivant=True, apres=60, avant=120))
            if m.group(1):
                xml.append(para(run(f"Figure {fig} – ", gras=True, couleur=GRIS, taille=9) + inline(m.group(1), italique=True, couleur=GRIS, taille=9),
                                style="Caption", align="center"))
            i += 1
            continue
        m = re.match(r"^>\s*\[(NOTE|ASTUCE|ATTENTION|IMPORTANT)\]\s*(.*)$", s)
        if m:
            texte = [m.group(2)]
            i += 1
            while i < len(lignes) and lignes[i].strip().startswith(">") and not re.match(r"^>\s*\[", lignes[i].strip()):
                texte.append(lignes[i].strip()[1:].strip())
                i += 1
            xml.append(encadre(m.group(1), "<br>".join(t for t in texte if t)))
            continue
        if s.startswith("|"):
            rangs = []
            while i < len(lignes) and lignes[i].strip().startswith("|"):
                cel = [c.strip() for c in lignes[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cel if c):
                    rangs.append(cel)
                i += 1
            nb = max(len(r) for r in rangs)
            poids = largeurs_suivantes if largeurs_suivantes and len(largeurs_suivantes) == nb else [1] * nb
            total = sum(poids)
            larg = [int(LARGEUR_TEXTE * p / total) for p in poids]
            larg[-1] += LARGEUR_TEXTE - sum(larg)
            xml.append(tableau_xml(rangs, larg))
            largeurs_suivantes = None
            continue
        m = re.match(r"^(\s*)[-•]\s+(.*)$", l)
        if m:
            niveau = 2 if len(m.group(1)) >= 2 else 1
            puce = "•" if niveau == 1 else "–"
            retrait = 567 if niveau == 1 else 1020
            suite_liste = compact and i + 1 < len(lignes) and re.match(r"^\s*[-•]\s+", lignes[i + 1]) is not None
            xml.append(para(run(puce + "\t", couleur=BLEU) + inline(m.group(2)), retrait=retrait, suspendu=283, apres=50,
                            garder_suivant=suite_liste))
            i += 1
            continue
        m = re.match(r"^(\d+)\.\s+(.*)$", s)
        if m:
            xml.append(para(run(m.group(1) + ".\t", gras=True, couleur=BLEU) + inline(m.group(2)),
                            retrait=454, suspendu=454, apres=70))
            i += 1
            continue
        # paragraphe : lignes consecutives non vides et non speciales
        texte = [s]
        i += 1
        while i < len(lignes):
            n = lignes[i].strip()
            if (not n or n.startswith(("#", "-", "|", ">", "@", "!", "```")) or re.match(r"^\d+\.\s", n)):
                break
            texte.append(n)
            i += 1
        paragraphe = " ".join(texte)
        libelle_seul = paragraphe.startswith("**") and paragraphe.endswith("**") and paragraphe.count("**") == 2
        j = i
        while j < len(lignes) and not lignes[j].strip():
            j += 1
        annonce_liste = (compact and paragraphe.endswith(":") and j < len(lignes)
                         and re.match(r"^\s*[-•]\s+", lignes[j]) is not None)
        xml.append(para(inline(paragraphe), align="both", garder_suivant=libelle_seul or annonce_liste))
    return "".join(xml), fig


def page_de_garde(meta, medias):
    x = []
    x.append(para("", apres=0, avant=400))
    x.append(para(image_xml(medias, logo_recadre(), 3.2, bordure=False), align="left", apres=240))
    x.append(para(run("NyvoraStock", gras=True, couleur=BLEU, taille=13), apres=60))
    x.append(para(run(meta.get("titre", ""), gras=True, couleur=MARINE, taille=30, police="Calibri Light"), apres=120, interligne=240))
    if meta.get("sous_titre"):
        x.append(para(run(meta["sous_titre"], couleur=GRIS, taille=14), apres=360))
    bande = para(run(meta.get("bandeau", "Logiciel de gestion de stock"), gras=True, couleur="FFFFFF", taille=11), apres=0, avant=0)
    x.append(f'<w:tbl><w:tblPr><w:tblW w:w="{LARGEUR_TEXTE}" w:type="dxa"/><w:tblLayout w:type="fixed"/>'
             '<w:tblCellMar><w:top w:w="140" w:type="dxa"/><w:left w:w="200" w:type="dxa"/><w:bottom w:w="140" w:type="dxa"/></w:tblCellMar>'
             f'</w:tblPr><w:tblGrid><w:gridCol w:w="{LARGEUR_TEXTE}"/></w:tblGrid><w:tr>{cellule(bande, LARGEUR_TEXTE, fond=MARINE)}</w:tr></w:tbl>')
    x.append(para("", apres=0, avant=2600))
    infos = [["Version", meta.get("version", "1.0")], ["Date", meta.get("date", "")],
             ["Référence", meta.get("reference", "")], ["Diffusion", meta.get("diffusion", "")]]
    infos = [r for r in infos if r[1]]
    lignes = []
    for k, v in infos:
        c1 = cellule(para(run(k, gras=True, couleur=MARINE, taille=10), apres=0), 2600, fond=FOND)
        c2 = cellule(para(inline(v, taille=10), apres=0), LARGEUR_TEXTE - 2600)
        lignes.append(f"<w:tr>{c1}{c2}</w:tr>")
    bord = "".join(f'<w:{c} w:val="single" w:sz="4" w:space="0" w:color="{BORD}"/>' for c in ("top", "left", "bottom", "right", "insideH", "insideV"))
    x.append(f'<w:tbl><w:tblPr><w:tblW w:w="{LARGEUR_TEXTE}" w:type="dxa"/><w:tblBorders>{bord}</w:tblBorders><w:tblLayout w:type="fixed"/>'
             '<w:tblCellMar><w:top w:w="70" w:type="dxa"/><w:left w:w="120" w:type="dxa"/><w:bottom w:w="70" w:type="dxa"/></w:tblCellMar>'
             f'</w:tblPr><w:tblGrid><w:gridCol w:w="2600"/><w:gridCol w:w="{LARGEUR_TEXTE - 2600}"/></w:tblGrid>{"".join(lignes)}</w:tbl>')
    if meta.get("avertissement"):
        x.append(para(inline(meta["avertissement"], italique=True, couleur=GRIS, taille=9), avant=200, apres=0))
    x.append(saut_de_page())
    return "".join(x)


# ------------------------------------------------------------------ parties fixes
def styles_xml(compact=False):
    def style(sid, nom, ppr="", rpr_="", base="Normal", suivant=None, sans_base=False, prio=None):
        b = "" if sans_base else f'<w:basedOn w:val="{base}"/>'
        nx = f'<w:next w:val="{suivant}"/>' if suivant else ""
        pr = f'<w:uiPriority w:val="{prio}"/>' if prio is not None else ""
        return (f'<w:style w:type="paragraph" w:styleId="{sid}"><w:name w:val="{nom}"/>{b}{nx}{pr}<w:qFormat/>'
                f"<w:pPr>{ppr}</w:pPr><w:rPr>{rpr_}</w:rPr></w:style>")

    titre = lambda taille, couleur, avant, apres, niveau, bas="": (
        f'<w:keepNext/><w:keepLines/>{bas}<w:spacing w:before="{avant}" w:after="{apres}"/><w:outlineLvl w:val="{niveau}"/>',
        f'<w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:b/><w:bCs/><w:color w:val="{couleur}"/>'
        f'<w:sz w:val="{taille}"/><w:szCs w:val="{taille}"/>')
    h1 = titre(30 if compact else 36, MARINE, 120, 160 if compact else 200, 0,
               f'<w:pBdr><w:bottom w:val="single" w:sz="12" w:space="4" w:color="{TURQUOISE}"/></w:pBdr>')
    h2 = titre(22 if compact else 27, BLEU, 170 if compact else 300, 50 if compact else 120, 1)
    h3 = titre(21 if compact else 23, MARINE, 140 if compact else 220, 60 if compact else 80, 2)
    corps, apres_defaut, interligne = (20, 70, 250) if compact else (21, 110, 264)
    return (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:styles {NS}>'
            '<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:eastAsia="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/>'
            f'<w:color w:val="1E2A38"/><w:sz w:val="{corps}"/><w:szCs w:val="{corps}"/><w:lang w:val="fr-FR" w:eastAsia="en-US" w:bidi="ar-SA"/></w:rPr></w:rPrDefault>'
            f'<w:pPrDefault><w:pPr><w:spacing w:after="{apres_defaut}" w:line="{interligne}" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
            '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style>'
            '<w:style w:type="character" w:default="1" w:styleId="DefaultParagraphFont"><w:name w:val="Default Paragraph Font"/><w:uiPriority w:val="1"/><w:semiHidden/></w:style>'
            '<w:style w:type="table" w:default="1" w:styleId="TableNormal"><w:name w:val="Normal Table"/><w:semiHidden/>'
            '<w:tblPr><w:tblInd w:w="0" w:type="dxa"/><w:tblCellMar><w:top w:w="0" w:type="dxa"/><w:left w:w="108" w:type="dxa"/>'
            '<w:bottom w:w="0" w:type="dxa"/><w:right w:w="108" w:type="dxa"/></w:tblCellMar></w:tblPr></w:style>'
            + style("Heading1", "heading 1", *h1, suivant="Normal", prio=9)
            + style("Heading2", "heading 2", *h2, suivant="Normal", prio=9)
            + style("Heading3", "heading 3", *h3, suivant="Normal", prio=9)
            + style("TOC1", "toc 1", f'<w:tabs><w:tab w:val="right" w:leader="dot" w:pos="{LARGEUR_TEXTE}"/></w:tabs><w:spacing w:before="120" w:after="40"/>',
                    f'<w:b/><w:bCs/><w:color w:val="{MARINE}"/>', suivant="Normal", prio=39)
            + style("TOC2", "toc 2", f'<w:tabs><w:tab w:val="right" w:leader="dot" w:pos="{LARGEUR_TEXTE}"/></w:tabs><w:spacing w:after="20"/><w:ind w:left="320"/>',
                    "", suivant="Normal", prio=39)
            + style("Caption", "caption", '<w:spacing w:before="0" w:after="220"/><w:jc w:val="center"/>',
                    f'<w:i/><w:color w:val="{GRIS}"/><w:sz w:val="18"/>', suivant="Normal", prio=35)
            + style("Header", "header", f'<w:tabs><w:tab w:val="right" w:pos="{LARGEUR_TEXTE}"/></w:tabs><w:spacing w:after="0"/>',
                    f'<w:color w:val="{GRIS}"/><w:sz w:val="17"/>')
            + style("Footer", "footer", f'<w:tabs><w:tab w:val="center" w:pos="{LARGEUR_TEXTE // 2}"/><w:tab w:val="right" w:pos="{LARGEUR_TEXTE}"/></w:tabs><w:spacing w:after="0"/>',
                    f'<w:color w:val="{GRIS}"/><w:sz w:val="17"/>')
            + "</w:styles>")


def entete_xml(texte_gauche, texte_droit):
    bas = f'<w:pBdr><w:bottom w:val="single" w:sz="4" w:space="4" w:color="{BORD}"/></w:pBdr>'
    p = (f'<w:p><w:pPr><w:pStyle w:val="Header"/>{bas}</w:pPr>{run(texte_gauche, gras=True, couleur=MARINE, taille=8.5)}'
         f'{run(chr(9) + texte_droit, couleur=GRIS, taille=8.5)}</w:p>')
    return f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:hdr {NS}>{p}</w:hdr>'


def pied_xml(gauche, paraphes=False):
    champ = lambda instr: (f'<w:fldSimple w:instr=" {instr} "><w:r>{rpr(taille=8.5, couleur=GRIS)}<w:t>1</w:t></w:r></w:fldSimple>')
    haut = f'<w:pBdr><w:top w:val="single" w:sz="4" w:space="4" w:color="{BORD}"/></w:pBdr>'
    lignes = []
    if paraphes:
        lignes.append(f'<w:p><w:pPr><w:pStyle w:val="Footer"/><w:spacing w:after="60"/></w:pPr>'
                      f'{run("Paraphe de l’Éditeur : ________        Paraphe du Client : ________", couleur=MARINE, taille=8.5)}</w:p>')
    lignes.append(f'<w:p><w:pPr><w:pStyle w:val="Footer"/>{haut}</w:pPr>{run(gauche, taille=8.5, couleur=GRIS)}'
                  f'{run(chr(9) + chr(9) + "Page ", taille=8.5, couleur=GRIS)}{champ("PAGE")}{run(" / ", taille=8.5, couleur=GRIS)}{champ("NUMPAGES")}</w:p>')
    return f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:ftr {NS}>{"".join(lignes)}</w:ftr>'


def vide(racine):
    return f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:{racine} {NS}><w:p/></w:{racine}>'


def construire(source: Path, cible: Path):
    texte = source.read_text(encoding="utf-8").splitlines()
    meta = {}
    corps = []
    for l in texte:
        m = re.match(r"^@(titre|sous_titre|version|date|reference|diffusion|entete|pied|bandeau|avertissement|chapitre_nouvelle_page|paraphes|compact):\s*(.*)$", l.strip())
        if m and not corps:
            meta[m.group(1)] = m.group(2).strip()
        else:
            corps.append(l)
    medias = Medias()
    garde = page_de_garde(meta, medias)
    contenu, nb_fig = construire_corps(corps, meta, medias)
    sect = ('<w:sectPr><w:headerReference w:type="default" r:id="rIdH1"/><w:headerReference w:type="first" r:id="rIdH0"/>'
            '<w:footerReference w:type="default" r:id="rIdF1"/><w:footerReference w:type="first" r:id="rIdF0"/>'
            '<w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1418" w:right="1304" w:bottom="1304" w:left="1304" '
            'w:header="652" w:footer="567" w:gutter="0"/><w:titlePg/></w:sectPr>')
    document = f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {NS}><w:body>{garde}{contenu}{sect}</w:body></w:document>'
    rels = ['<Relationship Id="rIdStyles" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>',
            '<Relationship Id="rIdSettings" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/settings" Target="settings.xml"/>',
            '<Relationship Id="rIdH0" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/header" Target="header0.xml"/>',
            '<Relationship Id="rIdH1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/header" Target="header1.xml"/>',
            '<Relationship Id="rIdF0" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer0.xml"/>',
            '<Relationship Id="rIdF1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>']
    rels += [f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="{t}"/>'
             for rid, t in medias.rels]
    maintenant = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    types = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
             '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
             '<Default Extension="xml" ContentType="application/xml"/><Default Extension="jpg" ContentType="image/jpeg"/>'
             '<Default Extension="jpeg" ContentType="image/jpeg"/><Default Extension="png" ContentType="image/png"/>'
             '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
             '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
             '<Override PartName="/word/settings.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml"/>'
             + "".join(f'<Override PartName="/word/{p}.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.{t}+xml"/>'
                       for p, t in (("header0", "header"), ("header1", "header"), ("footer0", "footer"), ("footer1", "footer")))
             + '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
             '<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/></Types>')
    settings = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:settings {NS}><w:zoom w:percent="100"/>'
                '<w:defaultTabStop w:val="708"/><w:hyphenationZone w:val="425"/><w:characterSpacingControl w:val="doNotCompress"/>'
                '<w:compat><w:compatSetting w:name="compatibilityMode" w:uri="http://schemas.microsoft.com/office/word" w:val="15"/></w:compat>'
                '<w:themeFontLang w:val="fr-FR"/><w:decimalSymbol w:val=","/><w:listSeparator w:val=";"/></w:settings>')
    core = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><cp:coreProperties '
            'xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" '
            'xmlns:dcterms="http://purl.org/dc/terms/" xmlns:dcmitype="http://purl.org/dc/dcmitype/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
            f'<dc:title>{escape(meta.get("titre", ""))}</dc:title><dc:subject>{escape(meta.get("sous_titre", ""))}</dc:subject>'
            '<dc:creator>NyvoraStock</dc:creator><cp:lastModifiedBy>NyvoraStock</cp:lastModifiedBy><dc:language>fr-FR</dc:language>'
            f'<dcterms:created xsi:type="dcterms:W3CDTF">{maintenant}</dcterms:created>'
            f'<dcterms:modified xsi:type="dcterms:W3CDTF">{maintenant}</dcterms:modified></cp:coreProperties>')
    app_xml = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" '
               'xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes"><Application>Microsoft Office Word</Application>'
               '<Company>NyvoraStock</Company></Properties>')
    racine_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
                   '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
                   '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/></Relationships>')
    doc_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                + "".join(rels) + "</Relationships>")
    cible.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(cible, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", types)
        z.writestr("_rels/.rels", racine_rels)
        z.writestr("docProps/core.xml", core)
        z.writestr("docProps/app.xml", app_xml)
        z.writestr("word/document.xml", document)
        z.writestr("word/_rels/document.xml.rels", doc_rels)
        z.writestr("word/styles.xml", styles_xml(meta.get("compact") == "oui"))
        z.writestr("word/settings.xml", settings)
        z.writestr("word/header0.xml", vide("hdr"))
        z.writestr("word/footer0.xml", vide("ftr"))
        z.writestr("word/header1.xml", entete_xml(meta.get("entete", meta.get("titre", "")), f'Version {meta.get("version", "1.0")}'))
        z.writestr("word/footer1.xml", pied_xml(meta.get("pied", "© 2026 NyvoraStock"), paraphes=meta.get("paraphes") == "oui"))
        for nom, octets in medias.fichiers:
            z.writestr(f"word/media/{nom}", octets)
    print(f"{cible.name} : {nb_fig} figure(s), {len(medias.fichiers)} image(s)")


DOCUMENTS = [
    ("guide_utilisateur.md", "NyvoraStock - Guide d'utilisation.docx"),
    ("documentation_technique.md", "NyvoraStock - Documentation technique.docx"),
    ("contrat_licence.md", "NyvoraStock - Contrat de licence et conditions generales.docx"),
]

if __name__ == "__main__":
    import sys
    choix = sys.argv[1:]
    for src, dst in DOCUMENTS:
        if choix and not any(c in src for c in choix):
            continue
        if (ICI / src).exists():
            construire(ICI / src, SORTIE / dst)
