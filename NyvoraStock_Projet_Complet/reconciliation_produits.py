#!/usr/bin/env python3
"""
Outil de reconciliation — NyvoraStock (Part A, item 4)
========================================================
Compare la table `produits` actuelle avec le journal d'audit (`journal`,
entrees "AJOUT PRODUIT" / "SUPPRESSION PRODUIT" / "MODIFICATION PRODUIT")
pour detecter tout produit qui a ete journalise comme ajoute, jamais
journalise comme supprime ensuite, mais qui est pourtant absent de la table
produits aujourd'hui : c'est le symptome exact d'une perte de mise a jour
(ecriture perdue par une course entre deux requetes concurrentes).

Usage :
    python3 reconciliation_produits.py [chemin/vers/gestock.db]

Si aucun chemin n'est donne, utilise le gestock.db du dossier data/ a cote
de ce script (meme resolution que db.py). Lecture seule : n'ecrit jamais
dans la base.
"""
import re
import sqlite3
import sys
from pathlib import Path

MOTIF_ID = re.compile(r"#(\d+)")


def resoudre_chemin_db(argv) -> Path:
    if len(argv) > 1:
        return Path(argv[1])
    return Path(__file__).resolve().parent / "data" / "gestock.db"


def charger_evenements_produits(conn) -> list:
    """Renvoie les entrees du journal concernant des produits, dans l'ordre
    chronologique (pk croissant), sous forme (pk, dateHeure, action, id_produit)."""
    cur = conn.execute(
        "SELECT pk, dateHeure, action, details FROM journal "
        "WHERE action IN ('AJOUT PRODUIT', 'MODIFICATION PRODUIT', 'SUPPRESSION PRODUIT') "
        "ORDER BY pk ASC"
    )
    evenements = []
    for row in cur.fetchall():
        m = MOTIF_ID.search(row["details"] or "")
        if not m:
            continue  # entree de journal malformee : on l'ignore plutot que de planter
        evenements.append((row["pk"], row["dateHeure"], row["action"], int(m.group(1)), row["details"]))
    return evenements


def reconcilier(db_path: Path) -> int:
    if not db_path.exists():
        print(f"ERREUR : base introuvable a {db_path}")
        return 2

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row

    evenements = charger_evenements_produits(conn)
    ids_actuels = {r["id"] for r in conn.execute("SELECT id FROM produits").fetchall()}

    # Dernier evenement connu pour chaque id de produit journalise.
    dernier_evenement = {}
    for pk, date_heure, action, produit_id, details in evenements:
        dernier_evenement[produit_id] = (pk, date_heure, action, details)

    orphelins = []  # produits dont le DERNIER evenement journalise n'est PAS une suppression,
                     # mais qui sont pourtant absents de la table produits aujourd'hui
    for produit_id, (pk, date_heure, action, details) in dernier_evenement.items():
        if action == "SUPPRESSION PRODUIT":
            continue  # suppression journalisee -> absence normale, pas une perte
        if produit_id not in ids_actuels:
            orphelins.append((produit_id, date_heure, action, details))

    print(f"Base analysee        : {db_path}")
    print(f"Produits actuels     : {len(ids_actuels)}")
    print(f"Evenements journal    : {len(evenements)} (AJOUT/MODIFICATION/SUPPRESSION PRODUIT)")
    print(f"Produits journalises distincts : {len(dernier_evenement)}")
    print()

    if not orphelins:
        print("RESULTAT : aucune perte de donnees detectee. Chaque produit journalise comme "
              "ajoute (et jamais supprime depuis) est bien present dans la table produits.")
        return 0

    orphelins.sort(key=lambda x: x[1])  # par date
    print(f"RESULTAT : {len(orphelins)} produit(s) potentiellement PERDU(S) detecte(s) :")
    print("-" * 70)
    for produit_id, date_heure, action, details in orphelins:
        print(f"  #{produit_id:<6} dernier evenement journalise : {action} le {date_heure}")
        print(f"           details : {details}")
    print("-" * 70)
    print("Interpretation : ces produits ont ete journalises comme ajoutes ou modifies, "
          "MAIS aucune suppression n'a ensuite ete journalisee pour eux, et ils sont pourtant "
          "absents de la table produits aujourd'hui. C'est le symptome attendu d'une perte de "
          "mise a jour (ecriture perdue par une course entre deux requetes concurrentes).")
    return 1


if __name__ == "__main__":
    sys.exit(reconcilier(resoudre_chemin_db(sys.argv)))
