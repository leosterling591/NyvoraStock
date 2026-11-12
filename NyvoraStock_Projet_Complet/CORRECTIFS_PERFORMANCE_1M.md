# Correctifs de performance — objectif "1 million de mouvements"

Ce document résume les tests effectués et les correctifs appliqués à `db.py`
et `server.py` pour vérifier que NyvoraStock supporte 1 million de mouvements
de stock en fonctionnement normal.

## Méthode

Les correctifs ont été testés en appelant directement `server.create_mouvement()`
(le vrai code de production, pas une simulation), en conditions réelles :
transaction SQLite complète, mise à jour du produit, création de notification,
journalisation — exactement ce qui se passe pour une vraie entrée/sortie de
stock dans l'application.

## Problème n°1 (corrigé) — calcul de l'id du mouvement

**Avant** : `create_mouvement()` appelait `charger_mouvements()`, qui charge
**toute** la table `mouvements` en mémoire (conversion en liste de dictionnaires
Python), uniquement pour calculer `max(id) + 1`. Le coût de cette étape grandit
avec le nombre de mouvements déjà enregistrés : chaque nouveau mouvement devient
plus lent que le précédent.

**Mesuré avant correctif** :
| Mouvements déjà en base | Débit    |
|---|---|
| 0       | 445 ops/s |
| 1 385   | 105 ops/s |
| 3 385   | 57 ops/s  |
| 5 385   | 36 ops/s  |

À cette tendance, atteindre 1 million de mouvements aurait pris plusieurs
**semaines**, et passé quelques centaines de milliers de mouvements, chaque
entrée/sortie de stock aurait pris plusieurs secondes.

**Correctif** : ajout de `db.prochain_id_mouvement()`, qui calcule l'id suivant
avec une requête SQL indexée (`SELECT MAX(id) FROM mouvements`), au lieu de
charger toute la table. Même principe que `prochain_id_alerte()` et
`prochain_id_notification()`, déjà présents dans le code.

## Problème n°2 (corrigé) — colonne `ordre` non indexée

**Avant** : le calcul de l'ordre d'affichage (`SELECT MAX(ordre) ...`), exécuté
à **chaque** insertion sur `mouvements`, `notifications`, `produits`, `alertes`,
`clients`, `categories`, `fournisseurs`, `comptes` et `demandes`, ne s'appuyait
sur aucun index : SQLite devait parcourir toute la table à chaque fois.
`notifications` est particulièrement concernée car **une notification est
créée à chaque mouvement**, achat ou vente.

**Correctif** : ajout d'un index sur la colonne `ordre` de ces 9 tables.

## Résultat mesuré après les deux correctifs

Débit stable, indépendamment du volume déjà en base — testé en conditions
réelles jusqu'à 1 000 000 de mouvements :

| Mouvements déjà en base | Débit |
|---|---|
| 73 385   | 2 961 ops/s |
| 313 385  | 3 181 ops/s |
| 513 385  | 3 176 ops/s |
| 713 385  | 3 116 ops/s |
| 913 385  | 2 941 ops/s |

**1 000 000 mouvements insérés au total en ~5 minutes 30**, débit constant du
début à la fin.

## Intégrité des données à 1 000 000 de mouvements (vérifiée)

- 1 000 000 lignes, aucun doublon d'id, ids 1 à 1 000 000 sans trou.
- Quantité du produit test = exactement la somme des entrées enregistrées.
- 1 000 000 notifications créées (1 par mouvement), aucun doublon.

**Aucune perte ni corruption de données à aucun moment du test.**

## Problème n°3 (corrigé) — chargement complet côté frontend

En inspectant `frontend.html`, l'application chargeait **l'intégralité** de
l'historique des mouvements en mémoire du navigateur à **chaque démarrage**
(`apiGet("/mouvements")` dans le chargement initial), et la gardait en mémoire
pour le tableau de bord, les rapports, la recherche et l'export.

Mesuré à 1 000 000 de mouvements (uniquement le temps serveur, hors réseau et
hors traitement navigateur) :
- Lecture + conversion Python : **8,3 s**
- Sérialisation JSON : **2,4 s**
- Taille de la réponse : **≈ 208 Mo**

Ce coût était payé à **chaque connexion**, pas une seule fois — et grossissait
avec l'historique.

### Correctif appliqué

**Backend** (`db.py` / `server.py`) :
- `db.rechercher_mouvements(...)` — recherche paginée et filtrée (type,
  catégorie, date, texte, période), avec jointure SQL sur `produits` pour la
  catégorie. Le coût dépend du filtre appliqué, pas du volume total.
- `db.rapport_periode_mouvements(...)` — agrégats (entrées/sorties/coûts/
  alertes) et mouvements récents pour un rapport, calculés en SQL.
- `GET /api/mouvements` — réécrit en version paginée/filtrée
  (`?type=&categorie=&date=&q=&depuis=&limit=&offset=`), retourne
  `{items, total}` au lieu de toute la table.
- `GET /api/mouvements/export` — export complet (sans pagination), réservé
  aux actions explicites (bouton Export, génération de rapport Excel).
- `GET /api/rapports/periode` — agrégats pour un rapport par période.
- Index supplémentaire `(type, ordre)` sur `mouvements`, pour que les
  requêtes filtrées + triées + paginées restent instantanées à tout volume.

**Frontend** (`frontend.html`) :
- Le chargement initial (`loadAll`) ne récupère plus qu'un résumé
  (`/api/dashboard`, déjà calculé en SQL) au lieu de tout l'historique.
- La page "Entrée/Sortie de stock" (historique par produit) et la recherche
  rapide interrogent désormais le serveur de façon paginée et asynchrone
  (avec mise en cache par filtre), au lieu de filtrer un tableau chargé en
  mémoire.
- Les rapports (hebdomadaire/mensuel/annuel) et les exports (Excel/CSV)
  récupèrent leurs données à la demande via les nouveaux endpoints, plutôt
  que depuis l'historique complet préchargé.
- ~~"Tout afficher" dans l'historique est borné à 2000 lignes~~ — remplacé par
  l'historique illimité ci-dessous.

## Historique illimité des entrées/sorties (octobre 2026)

L'historique des pages Entrée/Sortie de stock n'a plus de plafond : c'est une
liste virtualisée (seules les ~20 lignes visibles existent dans la page), dont
les pages de 100 mouvements sont chargées pendant le défilement. Toutes les pages
sont figées sur une `ancre` (dernier mouvement au premier chargement) ; la page
suivante est lue directement après le dernier `ordre` reçu (`avant`), sans
recompter le total (`compter=false`). Si d'autres postes enregistrent des
mouvements pendant la lecture, une pastille « N nouveaux mouvements » s'affiche
au lieu de déplacer la liste.

Base de données :
- index `(produitId, type, ordre)` (filtre catégorie) et index sur le jour
  `AAAAMMJJ` + type + ordre (filtre date, rapports, IA) ; les anciens index
  `(produitId)` et `(dateHeure)` sont supprimés ;
- table `mouvements_cumuls` tenue à jour par déclencheurs (tableau de bord),
  vérifiée et reconstruite au démarrage si nécessaire ;
- rapports Excel et analyse IA ne lisent plus que leur période ;
- `temp_store = MEMORY`, `init_db()` relancé après une restauration de sauvegarde.

Mesuré sur 1 000 000 de mouvements (avant → après) :

| Opération | Avant | Après |
|---|---|---|
| Première page de l'historique (avec total) | 634 ms | 51 ms |
| Page suivante pendant le défilement | — | 2,5 ms |
| Filtre par date | 1 007 ms | 1,5 ms |
| Filtre par catégorie | 716 ms | 4,8 ms |
| Recherche texte (mot fréquent / absent) | 3,1 s / 6,6 s | 0,9 s / 0,9 s |
| Tableau de bord (à chaque synchronisation) | 886 ms | 0,4 ms |
| Rapport de période 30 jours | 4,2 s | 52 ms |
| Rapport Excel / analyse IA (lecture complète) | 19,7 s | 0,1 s |

Migration unique au premier démarrage : ~10 s pour 1 000 000 de mouvements
(création des index et des cumuls), quasi instantanée pour un historique courant.

### Résultat mesuré après correctif (testé en conditions réelles, via HTTP,
sur la base à 1 000 000 de mouvements)

| Requête | Temps |
|---|---|
| `GET /api/dashboard` | ~0,06 s |
| `GET /api/mouvements?type=ENTREE&limit=5` | ~0,1 s |
| `GET /api/mouvements?type=SORTIE&limit=5` (0 résultat, pire cas) | < 0,001 s |
| `GET /api/rapports/periode?depuis=...` | ~0,75 s |
| `GET /api/mouvements/export` (1 000 000 lignes, export complet) | ~7 s |
| Ajout d'un mouvement puis relecture immédiate | cohérent, sans délai perceptible |

Le chargement de l'application (`/api/dashboard` + le reste) ne dépend plus
du volume d'historique : il resterait rapide même à plusieurs millions de
mouvements. Seul l'export complet (action volontaire et ponctuelle) prend
plusieurs secondes, ce qui est normal pour ce type d'opération.

**Limite connue et acceptée** : la recherche texte dans l'historique des
mouvements (page Entrée/Sortie et recherche rapide) est insensible à la
casse mais **pas aux accents** — contrairement à la recherche sur les
produits/fournisseurs/clients, qui reste en mémoire et garde son
comportement d'origine. C'est un compromis délibéré pour rester rapide sans
fonction de normalisation appelée ligne par ligne sur un historique pouvant
compter plusieurs centaines de milliers de lignes. Voir les commentaires
dans `db.rechercher_mouvements()`.

### Ce qui n'a pas pu être testé

Faute de navigateur dans cet environnement, les changements côté frontend
ont été validés par :
- vérification systématique de la syntaxe JavaScript après chaque
  modification (`node --check`),
- relecture manuelle complète de chaque fonction modifiée,
- test de bout en bout du backend via HTTP réel (démarrage du serveur,
  connexion, appels aux nouveaux endpoints, création d'un mouvement puis
  relecture immédiate) — tout est cohérent, aucune erreur serveur.

Un test manuel dans un vrai navigateur (ouvrir chaque page concernée :
Entrée/Sortie de stock, Recherche rapide, Rapports, Export) reste recommandé
avant mise en production, en particulier pour l'aspect visuel des nouveaux
états de chargement.

## Fichiers livrés

- `db.py` — corrigé (problèmes n°1, n°2 et n°3).
- `server.py` — corrigé (problèmes n°1 et n°3).
- `frontend.html` — corrigé (problème n°3).
- Remplacez simplement vos fichiers actuels par ceux-ci ; le schéma se met à
  jour automatiquement au prochain démarrage (`CREATE INDEX IF NOT EXISTS`).
  Aucune migration manuelle n'est nécessaire.

