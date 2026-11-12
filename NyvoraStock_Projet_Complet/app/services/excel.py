"""Service : excel."""

from datetime import datetime, timedelta
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from typing import Dict, List, Optional


# ---------------------------------------------------------------
# RAPPORTS EXCEL AUTOMATIQUES PAR EMAIL
# ---------------------------------------------------------------
# Genere un classeur .xlsx (produits, clients, entrees/sorties de stock) et
# l'envoie par email au rythme choisi par l'utilisateur (quotidien / hebdomadaire
# / mensuel). Reprend la meme mise en forme (en-tete bleue, lignes zebrees,
# colonnes figees, filtre auto) que l'export Excel cote frontend (buildExcelSheet
# dans frontend.html) pour que les rapports recus par email aient le meme rendu
# que ceux telecharges manuellement depuis l'application.

# Couleurs de marque NyvoraStock. Le fond/texte de l'en-tête de tableau reprend
# la couleur configurable par l'utilisateur dans Paramètres -> Entreprise &
# documents (couleurTableEntete / couleurTableTexte, cfg.get(...) plus bas dans
# generer_rapport_excel) — la MÊME couleur que celle utilisée sur les factures/
# proformas/bordereaux (voir generer_document_pdf), plutôt qu'une couleur fixe
# indépendante. Titre, sous-titre, bordures et bandes zébrées restent alignés
# sur le style des rapports PDF génériques (build_pdf() / variables CSS
# --navy-800, --muted, dans frontend.html), qui eux ne sont pas personnalisables.
COULEUR_ENTETE_XLSX_DEFAUT = "8FC24E"       # = cfg["couleurTableEntete"] par defaut (voir ligne ~642)


COULEUR_ENTETE_TEXTE_XLSX_DEFAUT = "111111"  # = cfg["couleurTableTexte"] par defaut


COULEUR_TITRE_XLSX = "122A45"      # = title_style dans build_pdf() / --navy-800 (frontend.html)


COULEUR_SOUSTITRE_XLSX = "6B7684"  # = brand_style dans build_pdf() / --muted (frontend.html)


COULEUR_BORDURE_XLSX = "DDDDDD"    # = grille ("GRID") dans build_pdf()


COULEUR_ZEBRAGE_XLSX = "F5F7FA"    # = ROWBACKGROUNDS alterné dans build_pdf()


MOIS_FR = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
           "août", "septembre", "octobre", "novembre", "décembre"]


JOURS_FR = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


def _hex_sans_diese(valeur, defaut: str) -> str:
    """Normalise une couleur '#RRGGBB' (ou déjà sans '#') venant de la config
    utilisateur vers le format attendu par openpyxl (6 caracteres, sans '#')."""
    v = (valeur or defaut or "").lstrip("#").strip()
    return v if len(v) == 6 else defaut


def _parser_date_heure(valeur: str) -> Optional[datetime]:
    """Parse le format 'dd/mm/YYYY HH:MM:SS' utilise pour dateHeure dans toute
    l'application (voir now_str()). Renvoie None si le format est inattendu plutot
    que de faire echouer tout un rapport a cause d'une seule ligne mal formee."""
    if not valeur:
        return None
    for fmt in ("%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y"):
        try:
            return datetime.strptime(valeur, fmt)
        except Exception:
            continue
    return None


# Largeur min/max des colonnes et marge de confort — mêmes constantes que côté
# JS (buildExcelSheet dans frontend.html) pour un rendu identique entre les
# rapports envoyés par email (Python/openpyxl) et les exports manuels (JS).
LARGEUR_COL_MIN = 10


LARGEUR_COL_MAX = 50


MARGE_COL = 3


def _largeur_affichage(valeur, est_montant: bool) -> int:
    """Longueur d'affichage approximative d'une valeur une fois formatée
    (utilisée uniquement pour calculer la largeur de colonne — le format Excel
    natif de la cellule, lui, n'est pas modifié)."""
    if valeur is None:
        return 0
    if est_montant and isinstance(valeur, (int, float)):
        # Reproduit la longueur du format '#,##0" FCFA"' (séparateur de milliers + suffixe)
        return len(f"{round(valeur):,}".replace(",", " ")) + 5
    return len(str(valeur))


def _ajuster_colonnes_feuille(ws, headers: List[str], rows: List[list],
                               colonnes_montant: Optional[List[int]] = None) -> set:
    """Fonction utilitaire reutilisable : calcule et applique automatiquement la
    largeur optimale de chaque colonne d'une feuille a partir du contenu le plus
    long qu'elle contient (en-tete inclus), avec une marge de confort et un
    plafond (LARGEUR_COL_MAX) au-dela duquel le retour a la ligne est active.
    Renvoie l'ensemble des indices de colonnes (0-based) qui ont ete plafonnees,
    pour que l'appelant puisse y activer le wrap_text sur les cellules de donnees."""
    colonnes_montant = colonnes_montant or []
    colonnes_tronquees = set()
    for c, libelle in enumerate(headers):
        max_len = len(str(libelle))
        for row in rows:
            valeur = row[c] if c < len(row) else None
            l = _largeur_affichage(valeur, c in colonnes_montant)
            if l > max_len:
                max_len = l
        largeur_brute = max_len + MARGE_COL
        largeur = min(max(largeur_brute, LARGEUR_COL_MIN), LARGEUR_COL_MAX)
        if largeur_brute > LARGEUR_COL_MAX:
            colonnes_tronquees.add(c)
        ws.column_dimensions[get_column_letter(c + 1)].width = largeur
    return colonnes_tronquees


def _feuille_excel(wb: Workbook, nom_feuille: str, titre: str, sous_titre: str,
                    headers: List[str], rows: List[list], colonnes_montant: Optional[List[int]] = None,
                    largeurs: Optional[List[int]] = None,
                    couleur_entete_fond: Optional[str] = None, couleur_entete_texte: Optional[str] = None,
                    cellules_montant: Optional[set] = None, ligne_total: Optional[list] = None):
    """Cree une feuille formatee (titre + sous-titre fusionnes, en-tete colorée,
    lignes zebrées, colonnes figées, filtre automatique, format monétaire FCFA sur
    les colonnes indiquees, largeur de colonnes auto-ajustee au contenu) —
    equivalent Python de buildExcelSheet() cote JS.

    `couleur_entete_fond`/`couleur_entete_texte` : couleur de fond/texte de la ligne
    d'en-tête, typiquement passees par l'appelant depuis la config utilisateur
    (couleurTableEntete / couleurTableTexte, la meme que sur les factures) ; a
    defaut, la couleur par defaut de cette config (vert) est utilisee.

    `cellules_montant` : cellules (ligne, colonne) au format FCFA en plus des colonnes
    de `colonnes_montant` ; `ligne_total` : ligne de totaux en gras ajoutee en bas."""
    colonnes_montant = colonnes_montant or []
    cellules_montant = cellules_montant or set()
    couleur_fond = _hex_sans_diese(couleur_entete_fond, COULEUR_ENTETE_XLSX_DEFAUT)
    couleur_texte = _hex_sans_diese(couleur_entete_texte, COULEUR_ENTETE_TEXTE_XLSX_DEFAUT)
    nb_cols = max(1, len(headers))
    ws = wb.create_sheet(nom_feuille[:31])

    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=nb_cols)
    c_titre = ws.cell(row=1, column=1, value=titre)
    c_titre.font = Font(bold=True, size=14, color=COULEUR_TITRE_XLSX)

    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=nb_cols)
    c_sous = ws.cell(row=2, column=1, value=sous_titre)
    c_sous.font = Font(italic=True, size=10, color=COULEUR_SOUSTITRE_XLSX)

    ligne_entete = 4
    # Bordure sous l'en-tête : même teinte que le fond de l'en-tête (comme côté JS
    # dans buildExcelSheet), pour un léger relief cohérent entre les deux exports.
    bordure_entete = Border(bottom=Side(style="thin", color=couleur_fond))
    for c, libelle in enumerate(headers, start=1):
        cell = ws.cell(row=ligne_entete, column=c, value=libelle)
        cell.font = Font(bold=True, color=couleur_texte)
        cell.fill = PatternFill("solid", fgColor=couleur_fond)
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = bordure_entete

    # Largeurs de colonnes : auto-calculees a partir du contenu reel (en-tete +
    # toutes les lignes) via _ajuster_colonnes_feuille, sauf si l'appelant a
    # explicitement fourni des largeurs (parametre `largeurs`, ex: feuille resume).
    if largeurs:
        for c in range(nb_cols):
            largeur = largeurs[c] if c < len(largeurs) else LARGEUR_COL_MIN
            ws.column_dimensions[get_column_letter(c + 1)].width = largeur
        colonnes_tronquees = set()
    else:
        colonnes_tronquees = _ajuster_colonnes_feuille(ws, headers, rows + ([ligne_total] if ligne_total else []), colonnes_montant)

    bordure_fine = Border(bottom=Side(style="hair", color=COULEUR_BORDURE_XLSX))
    for i, row in enumerate(rows):
        r = ligne_entete + 1 + i
        for c, valeur in enumerate(row, start=1):
            cell = ws.cell(row=r, column=c, value=valeur)
            cell.fill = PatternFill("solid", fgColor="FFFFFF" if i % 2 == 0 else COULEUR_ZEBRAGE_XLSX)
            cell.border = bordure_fine
            nombre = isinstance(valeur, (int, float)) and not isinstance(valeur, bool)
            est_montant = nombre and ((c - 1) in colonnes_montant or (i, c - 1) in cellules_montant)
            if est_montant:
                cell.number_format = '#,##0" FCFA"'
            elif nombre:
                cell.number_format = "#,##0" if float(valeur).is_integer() else "#,##0.##"
            cell.alignment = Alignment(
                horizontal="right" if nombre else "left",
                vertical="center",
                wrap_text=(c - 1) in colonnes_tronquees,
            )

    if ligne_total:
        r = ligne_entete + 1 + len(rows)
        bordure_total = Border(top=Side(style="thin", color=COULEUR_TITRE_XLSX), bottom=Side(style="thin", color=COULEUR_TITRE_XLSX))
        for c in range(1, nb_cols + 1):
            valeur = ligne_total[c - 1] if c - 1 < len(ligne_total) else None
            cell = ws.cell(row=r, column=c, value=valeur)
            cell.font = Font(bold=True, color=COULEUR_TITRE_XLSX)
            cell.fill = PatternFill("solid", fgColor="E9EEF5")
            cell.border = bordure_total
            nombre = isinstance(valeur, (int, float)) and not isinstance(valeur, bool)
            if nombre:
                cell.number_format = '#,##0" FCFA"' if (c - 1) in colonnes_montant else "#,##0"
            cell.alignment = Alignment(horizontal="right" if nombre else "left", vertical="center")

    ws.freeze_panes = ws.cell(row=ligne_entete + 1, column=1).coordinate
    if rows:
        ws.auto_filter.ref = f"A{ligne_entete}:{get_column_letter(nb_cols)}{ligne_entete}"
    return ws


def _bornes_periode(frequence: str, periode_terminee: bool = False, maintenant: Optional[datetime] = None):
    """Renvoie (depuis, jusqu_a, libelle_periode).

    periode_terminee=True (envoi automatique, qui part au DEBUT d'une periode : chaque
    matin, chaque lundi, chaque 1er du mois) : la derniere periode COMPLETE -- la veille,
    la semaine precedente, le mois precedent. Avant, le rapport couvrait la periode qui
    venait juste de commencer, donc ses entrees/sorties de stock etaient presque vides.
    periode_terminee=False (bouton "Envoyer maintenant") : la periode en cours jusqu'a
    maintenant."""
    maintenant = maintenant or datetime.now()
    debut_jour = maintenant.replace(hour=0, minute=0, second=0, microsecond=0)
    jusqu_a_maintenant = f"{maintenant.strftime('%d/%m/%Y')} à {maintenant.strftime('%H:%M')}"
    if frequence == "hebdomadaire":
        depuis = debut_jour - timedelta(days=maintenant.weekday())
        if periode_terminee:
            depuis -= timedelta(days=7)
            jusqu_a = depuis + timedelta(days=7) - timedelta(microseconds=1)
            libelle = f"semaine du lundi {depuis.strftime('%d/%m/%Y')} au dimanche {jusqu_a.strftime('%d/%m/%Y')}"
        else:
            jusqu_a = maintenant
            libelle = f"semaine du lundi {depuis.strftime('%d/%m/%Y')} (jusqu'au {JOURS_FR[maintenant.weekday()]} {jusqu_a_maintenant})"
    elif frequence == "mensuel":
        depuis = debut_jour.replace(day=1)
        if periode_terminee:
            jusqu_a = depuis - timedelta(microseconds=1)
            depuis = jusqu_a.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            libelle = f"{MOIS_FR[depuis.month - 1]} {depuis.year}"
        else:
            jusqu_a = maintenant
            libelle = f"{MOIS_FR[depuis.month - 1]} {depuis.year} (jusqu'au {jusqu_a_maintenant})"
    else:  # quotidien (et toute valeur inattendue)
        if periode_terminee:
            depuis = debut_jour - timedelta(days=1)
            jusqu_a = debut_jour - timedelta(microseconds=1)
            libelle = f"{JOURS_FR[depuis.weekday()]} {depuis.strftime('%d/%m/%Y')}"
        else:
            depuis, jusqu_a = debut_jour, maintenant
            libelle = f"{JOURS_FR[maintenant.weekday()]} {maintenant.strftime('%d/%m/%Y')} (jusqu'à {maintenant.strftime('%H:%M')})"
    return depuis, jusqu_a, libelle
