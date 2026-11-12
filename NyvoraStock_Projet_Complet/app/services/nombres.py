"""Service : nombres."""

import math


# ---------------------------------------------------------------
# Generation de documents PDF (factures, bordereaux, garanties...)
# ---------------------------------------------------------------
def fcfa(n) -> str:
    # Arrondi "moitie vers le haut" (comme Math.round en JS cote frontend) plutot que
    # l'arrondi bancaire par defaut de Python round() -- sans cela, un montant pile a
    # ,5 FCFA pouvait s'afficher differemment dans l'apercu en direct et dans le PDF
    # telecharge.
    n = int(math.floor(float(n or 0) + 0.5))
    return f"{n:,}".replace(",", " ") + " FCFA"


# ---------------------------------------------------------------
# Nombre -> texte en francais (pour "Arretee la presente facture a
# la somme de : ..." sur les documents commerciaux)
# ---------------------------------------------------------------
_UNITES = ["", "un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf",
           "dix", "onze", "douze", "treize", "quatorze", "quinze", "seize",
           "dix-sept", "dix-huit", "dix-neuf"]


_DIZAINES = ["", "", "vingt", "trente", "quarante", "cinquante", "soixante", "", "quatre-vingt", ""]


def _deux_chiffres_en_lettres(reste: int) -> str:
    """reste entre 0 et 99."""
    if reste == 0:
        return ""
    if reste < 20:
        return _UNITES[reste]
    d, u = divmod(reste, 10)
    if d == 7:  # 70-79 : soixante-dix, soixante et onze, soixante-douze...
        if u == 0:
            return "soixante-dix"
        if u == 1:
            return "soixante et onze"
        return "soixante-" + _UNITES[10 + u]
    if d == 9:  # 90-99 : quatre-vingt-dix, quatre-vingt-onze... (jamais de "et")
        return "quatre-vingt-" + _UNITES[10 + u]
    dz = _DIZAINES[d]
    if u == 0:
        return dz + ("s" if d == 8 else "")  # quatre-vingts (isole)
    if u == 1 and d != 8:
        return dz + " et un"
    return dz + "-" + _UNITES[u]


def _trois_chiffres_en_lettres(n: int) -> str:
    """n entre 1 et 999."""
    if n == 0:
        return ""
    mots = []
    centaines, reste = divmod(n, 100)
    if centaines > 0:
        if centaines == 1:
            mots.append("cent")
        else:
            mots.append(_UNITES[centaines] + " cent" + ("s" if reste == 0 else ""))
    if reste > 0:
        mots.append(_deux_chiffres_en_lettres(reste))
    return " ".join(mots)


# Echelles longues, de la plus grande a la plus petite. "mille" est invariable
# ("deux mille", jamais "deux milles"), contrairement a million/milliard.
_ECHELLES = [
    (10 ** 12, "billion", "billions"),
    (10 ** 9, "milliard", "milliards"),
    (10 ** 6, "million", "millions"),
    (10 ** 3, "mille", "mille"),
]


def _entier_en_lettres(n: int) -> str:
    """Entier positif -> texte francais, sans limite de taille.

    Recursif sur les echelles : le quotient de chaque tranche repasse par
    cette meme fonction. C'est ce qui evite le plantage historique sur les
    montants a partir d'un milliard, ou le nombre de millions (> 999) etait
    passe tel quel a _trois_chiffres_en_lettres() et debordait _UNITES.
    """
    if n < 1000:
        return _trois_chiffres_en_lettres(n)

    for valeur, singulier, pluriel in _ECHELLES:
        if n < valeur:
            continue
        quotient, reste = divmod(n, valeur)
        if quotient == 1:
            tete = singulier if singulier == "mille" else "un " + singulier
        else:
            tete = _entier_en_lettres(quotient) + " " + pluriel
        if reste == 0:
            return tete
        return tete + " " + _entier_en_lettres(reste)

    return _trois_chiffres_en_lettres(n)


def nombre_en_lettres_fr(n) -> str:
    n = int(math.floor(float(n or 0) + 0.5))  # coherent avec fcfa() : arrondi moitie vers le haut
    if n == 0:
        return "zéro"
    negatif = n < 0
    return ("moins " if negatif else "") + _entier_en_lettres(abs(n))


def montant_lettres_fcfa(n) -> str:
    texte = nombre_en_lettres_fr(n)
    return texte[0].upper() + texte[1:] + " francs CFA"
