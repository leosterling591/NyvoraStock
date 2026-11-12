# NyvoraStock — Frontend + API locale

Ce dossier contient :
- `app/` — **l'API (Python/FastAPI), découpée par domaine** (voir
  « Organisation du code » ci-dessous).
- `server.py` — point d'entrée historique : `python server.py` démarre
  toujours le serveur, et `import server` continue de fonctionner.
- `db.py` — la couche de persistance : toutes les données (produits, stocks,
  fournisseurs, clients, alertes, comptes, paramètres...) sont stockées dans
  une base **SQLite**, `data/gestock.db` (un seul fichier, aucun serveur à
  installer).
- `licence.py` / `secret_store.py` / `outils_secrets.py` — licences et
  résolution des secrets (voir SECURITE.md).
- `frontend.html` + `assets/css/` + `assets/js/` — l'interface web.
- `tests/` — la suite de tests automatisés (`python -m pytest`).
- `requirements.txt` — dépendances Python, **épinglées** (voir plus bas).
- `data/` — se remplit automatiquement au premier lancement.

## Organisation du code

L'API tenait auparavant dans un seul fichier `server.py` de ~6 500 lignes, et
l'interface dans un seul `frontend.html` de ~8 100 lignes. Les deux ont été
découpés, **sans changer un seul comportement** : la liste des endpoints est
identique au octet près (107 endpoints, vérifiée par comparaison du schéma
OpenAPI avant/après).

### Côté serveur — `app/`

```
app/
  config.py          chemins, environnement, journalisation
  core.py            état partagé, accès aux données, règles métier communes
  schemas.py         modèles Pydantic (corps de requêtes/réponses)
  main.py            assemblage : app FastAPI, middlewares, branchement des routers
  services/
    pdf.py             génération des documents commerciaux
    excel.py           rapports .xlsx
    emailing.py        SMTP/IMAP, rapports programmés
    ia.py              appels aux modèles d'IA
    synchronisation.py  mode hors-ligne du Poste Client
    sauvegarde.py      sauvegardes automatiques
    mise_en_page.py    configuration des documents
    nombres.py         montants et montants en toutes lettres
  routers/           un fichier par famille d'endpoints
    auth.py  comptes.py  produits.py  fournisseurs.py  clients.py
    mouvements.py  documents.py  emails.py  ia.py  configuration.py
    systeme.py  notifications.py  journal.py  dashboard.py
    licence.py  horsligne.py  frontend.py
```

**Règle de dépendance** : `core` ne dépend que de `config` et `schemas` ; les
services et les routers ne dépendent que de `core`. Il n'y a donc aucune
dépendance circulaire, et on peut ouvrir un router sans avoir à lire le reste.

`server.py` n'est plus qu'une façade de compatibilité. Un détail à connaître :
`server.X = valeur` ne se propage **pas** au paquet. Pour modifier une
configuration à l'exécution, viser le module qui la porte :

```python
import app.config
app.config.MODE = "client_local"     # et non server.MODE = ...
```

### Côté interface — `assets/`

`frontend.html` ne contient plus que le balisage (~200 lignes). Le reste est
dans `assets/css/nyvorastock.css` et 35 fichiers `assets/js/NN-<sujet>.js`.

Ce sont des **scripts classiques**, pas des modules ES : ils partagent la même
portée globale qu'avant le découpage (aucun `import`/`export` à écrire), et la
page reste ouvrable en double-clic (`file://`). En contrepartie, **l'ordre des
balises `<script>` dans `frontend.html` est significatif** — il est verrouillé
par un test (`tests/test_interface_web.py`).

## Tests

```
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest
```

La suite (217 tests) couvre en priorité les zones les plus complexes et qui
n'avaient aucune couverture : génération des PDF, rapports Excel, exports,
montants en toutes lettres, licences et secrets, et service de l'interface.

Elle s'exécute dans un dossier de données temporaire (`NYVORA_DATA_DIR`) et ne
touche jamais la base réelle du poste.

Les scripts `test_*.py` restés à la racine sont des bancs d'essai manuels
(ils lancent de vrais serveurs sur plusieurs ports) : `python test_reseau_2_postes.py`.

## Dépendances épinglées

`requirements.txt` fixe des versions **exactes** (`==`). Un `>=` laisserait pip
installer demain une version majeure non testée, et l'application casserait
sans qu'une ligne de code ait changé. Pour mettre à jour : changer un numéro,
relancer `pytest`, ne valider que si tout passe.

## Migration automatique depuis les anciens fichiers `data/*.txt`

Si ce dossier `data/` contient déjà des fichiers `produits.txt`,
`categories.txt`, etc. (version précédente de NyvoraStock), ils sont importés
**automatiquement, une seule fois**, dans `data/gestock.db` au premier
lancement de `python server.py` avec cette version. Rien n'est perdu : les
anciens fichiers sont simplement renommés en `*.migre.bak` juste après (tu
peux les supprimer une fois que tu as vérifié que tout est bien là).

Ensuite, toute l'application (alertes de stock, mouvements, clients, comptes,
paramètres email/IA...) continue de fonctionner exactement comme avant ; seul
le stockage sur disque a changé.

## Démarrage rapide

1. Installer les dépendances (une seule fois) :
   ```
   pip install -r requirements.txt
   ```
2. Lancer le serveur :
   ```
   python server.py
   ```

   Tu dois voir : `NyvoraStock API démarrée -> http://localhost:8000`
3. Ouvrir `frontend.html` dans ton navigateur (double-clic dessus, ou glisser
   le fichier dans un onglet). Le frontend se connecte automatiquement à
   `http://localhost:8000`.

Tant que la fenêtre du serveur reste ouverte, tout ce que tu fais dans le
frontend (ajout de produit, entrée/sortie de stock, alertes, clients...) est
écrit immédiatement dans `data/*.txt`, dans le format lu par ton programme
C++.

## Application de bureau (sans navigateur, pour un usage quotidien en entreprise)

Si l'équipe va utiliser NyvoraStock tous les jours, il est plus confortable de
l'ouvrir comme un vrai logiciel : sa propre fenêtre, une icône dans la barre
des tâches, pas de barre d'adresse ni d'onglets de navigateur.

### Étape 1 — tester le lanceur

```
pip install -r requirements.txt
python launcher_serveur.py
```

Une fenêtre "NyvoraStock" s'ouvre directement (le serveur tourne en arrière-plan
dans le même processus, plus besoin d'un second terminal).

Un écran de connexion apparaît en premier. Au tout premier lancement, utilise :
- **Identifiant** : `admin`
- **Mot de passe** : `admin123`

Pense à changer ce mot de passe dès la première connexion (clique sur ton
nom en haut à droite → "Changer mon mot de passe").

### Étape 2 — en faire une icône double-clic (.exe / .app), une fois pour toutes

Le logo NyvoraStock est déjà prêt dans `assets/icons/` (`nyvorastock.ico` pour
Windows, `nyvorastock.icns` pour Mac, et des `.png` pour Linux) : c'est cette
icône qui apparaîtra sur le Bureau, avec "NyvoraStock" écrit juste en dessous.

Depuis ce dossier, sur la machine où l'app sera utilisée :

**Windows :** double-clic sur `CONSTRUIRE_EXE_SERVEUR.bat` puis sur
`CONSTRUIRE_EXE_CLIENT.bat` (voir `INSTALLATION_RESEAU.md`). Ces scripts
embarquent le secret de licence (`python outils_secrets.py init` au préalable)
et refusent de construire sans lui : ne lance pas `pyinstaller` à la main.

Cela crée `dist_serveur\NyvoraStock-Serveur.exe` et
`dist_client\NyvoraStock-Client.exe` : un seul fichier exécutable chacun, avec
le logo NyvoraStock déjà appliqué. Glisse-le sur
le Bureau (ou crée un raccourci vers lui) : tu obtiens directement une icône
NyvoraStock avec le nom "NyvoraStock" affiché dessous, comme n'importe quelle
autre application. Les employés n'ont plus jamais besoin d'ouvrir un
terminal ni un navigateur, juste double-cliquer dessus.

Astuce Windows : si l'icône du raccourci ne se met pas à jour tout de suite
(Windows met parfois son cache d'icônes en cache), fais un clic droit sur le
raccourci → Propriétés → Changer d'icône, et pointe vers
`assets\icons\nyvorastock.ico` — ou redémarre simplement l'explorateur Windows.

Note : un exécutable construit sous Windows ne fonctionne que sur Windows
(idem pour Mac). Il faut lancer la commande `pyinstaller` sur chaque type de
machine où l'app doit tourner, une seule fois — ensuite l'exécutable généré
se copie librement sur les autres postes du même système d'exploitation.

## Important : ne pas faire tourner les deux en même temps sur le même dossier

Le programme console C++ et cette API lisent/écrivent les mêmes fichiers,
mais aucun des deux ne verrouille les fichiers pendant l'écriture. Si les
deux sont ouverts simultanément sur le même dossier `data/`, l'un peut
écraser ce que l'autre vient d'enregistrer. Utilise l'un ou l'autre à la
fois, pas les deux en parallèle.

Si tu veux que cette API pointe vers le dossier `data/` de ton projet C++
existant (celui du zip), remplace simplement le dossier `data/` fourni ici
par le tien avant de lancer `python server.py` — les formats sont
compatibles (`produits.txt`, `categories.txt`, `fournisseurs.txt`,
`mouvements.txt`, `alertes.txt`).

## Nouveau : en-tête des documents importé depuis un PDF

Dans **Paramètres → Entreprise & documents**, on peut maintenant choisir entre
deux façons de construire le bandeau du haut des documents commerciaux
(factures proforma, bordereaux, factures d'achat, certificats de garantie) :

- **Formulaire** (comportement d'origine) : logo + nom + coordonnées saisis
  dans les champs du panneau.
- **Fichier importé (PDF)** : on importe le PDF du papier à en-tête officiel
  de l'entreprise, on ajuste avec un curseur la hauteur du bandeau à
  conserver (seul le haut de la page est utilisé), puis on clique sur
  « Utiliser cet en-tête ». Tous les documents générés ensuite utilisent
  automatiquement ce bandeau à la place du bandeau généré par formulaire.

Les fichiers Word (.docx) ne peuvent pas être convertis automatiquement sur
ce poste (pas de moteur de rendu Word embarqué) : dans Word, faire
« Fichier → Exporter → Créer un PDF », puis importer ce PDF.

Nécessite les paquets `pymupdf` (rendu du PDF importé) et `pillow` (découpe
de l'image), ajoutés à `requirements.txt`.

## Ce qui n'est pas encore branché

- **Paramètres** : enregistrés seulement côté navigateur (pas de fichier
  `config.txt` mis à jour depuis l'API pour l'instant).
- **Sauvegardes** : aperçu fonctionnel côté frontend, non
  connecté à des fichiers dédiés (les données réelles sont de toute façon
  déjà sauvegardées en continu dans `data/*.txt`).

## Ce qui vient d'être ajouté

- **Prévention active du surstockage** et **synchronisation renforcée avec
  les Alertes** :
  - Sur **Entrée de stock** : un indicateur en direct affiche le stock
    actuel / maximum pendant la saisie, et prévient si la quantité saisie
    va dépasser le seuil maximum autorisé pour ce produit
  - Toute **entrée** (ou création/modification de produit dans "Gestion des
    produits") qui dépasserait le stock maximum est **bloquée** avec un
    message clair indiquant la marge restante ; l'utilisateur peut choisir
    de **confirmer quand même** pour forcer le surstockage si c'est
    volontaire (ex. achat groupé, promotion à venir)
  - **Gestion des produits** : le même indicateur en direct et le même
    garde-fou s'appliquent quand on saisit directement une quantité en stock
    supérieure au maximum défini
  - **Suppression d'un produit** : ses alertes actives sont maintenant
    automatiquement marquées comme résolues (elles ne restent plus
    "actives" indéfiniment pour un produit qui n'existe plus) ; l'historique
    résolu garde la trace pour la traçabilité
  - Un produit qui redescend à un niveau de stock normal (par une sortie ou
    une correction manuelle) voit désormais ses alertes actives résolues
    automatiquement, même si aucun nouveau niveau d'alerte ne se déclenche

- **Rapports hebdomadaire et annuel** ajoutés à la page Rapports (en plus du
  rapport de stock et du rapport mensuel déjà existants). Chaque rapport
  calcule les vraies entrées/sorties de stock, le coût des entrées, la
  valeur des ventes et les alertes générées sur la période réelle
  correspondante (depuis lundi pour l'hebdomadaire, depuis le 1er du mois
  pour le mensuel, depuis le 1er janvier pour l'annuel) — au lieu de
  simplement afficher toutes les données sans filtre comme c'était le cas
  auparavant pour le rapport mensuel.

- **Vraie gestion des comptes (connexion, mots de passe, rôles)** :
  - Écran de connexion obligatoire avant d'accéder à l'application
  - Mots de passe **hachés** (PBKDF2-SHA256 + sel aléatoire par compte), jamais stockés en clair
  - Deux rôles : **Administrateur** (peut gérer les comptes) et **Opérateur**
    (accès au reste de l'application, mais pas à "Gestion des comptes")
  - Chaque utilisateur peut **changer son propre mot de passe** depuis le
    menu (clic sur son nom en haut à droite)
  - Un administrateur peut créer des comptes, réinitialiser un mot de passe,
    changer un rôle, ou supprimer un compte (avec garde-fous : impossible de
    supprimer son propre compte en session, ou le dernier administrateur)
  - Toutes les routes de l'API sont protégées : sans être connecté (ou avec
    une session expirée après 12h), l'accès est refusé
  - Le **journal d'activités** attribue maintenant chaque action au bon
    utilisateur connecté (et plus seulement "admin")

  **Compte par défaut au premier lancement** : identifiant `admin`, mot de
  passe `admin123`. Change-le immédiatement après la première connexion
  (menu utilisateur → "Changer mon mot de passe").

- **Bouton "aller au résultat"** sur toutes les barres de recherche de
  l'application : un bouton loupe apparaît à côté de chaque champ. Cliquer
  dessus (ou appuyer sur Entrée dans le champ) fait défiler directement vers
  la première donnée correspondante et la surligne brièvement en jaune, pour
  la retrouver immédiatement sans avoir à parcourir la liste. Sur les
  formulaires d'Entrée/Sortie de stock et de Documents commerciaux, la loupe
  sélectionne directement le bon produit dans la liste déroulante.
- **Catalogue produits par fournisseur** : bouton "Catalogue" sur chaque
  fournisseur, pour enregistrer précisément quels produits il fournit, avec
  la **quantité** fournie et le **prix par unité**. La valeur totale du
  catalogue est calculée automatiquement, et chaque ligne peut être modifiée
  ou supprimée. Le nombre de références catalogées s'affiche directement
  dans la liste des fournisseurs.
- **Recherche partout** : une barre de recherche a été ajoutée sur toutes les
  listes qui n'en avaient pas encore — Catégories, Fournisseurs, Alertes,
  Journal d'activités, Tri des produits, Gestion des comptes, Sauvegardes,
  ainsi qu'un filtre de produit sur Entrée/Sortie de stock et dans les
  formulaires de génération de documents.
- **Sélection multiple** : sur les listes Produits, Catégories, Fournisseurs
  et Clients, une case à cocher par ligne (+ une case "tout sélectionner" en
  en-tête) permet de choisir plusieurs éléments et de les **supprimer en une
  seule fois**, avec confirmation.
- **Documents commerciaux** génèrent maintenant de vrais PDF téléchargeables
  (facture proforma, bordereau de livraison, facture d'achat, certificat de
  garantie), via la bibliothèque `reportlab`.
- **Clients** : chaque client a une fiche détaillée ("Détails" dans la liste)
  qui permet de :
  - ajouter un produit pris, avec **quantité** et **date/heure automatique**
  - **modifier** une ligne existante (nom, quantité, montant, montant payé)
  - **supprimer** une ligne précise
  - enregistrer des paiements partiels ou complets
  - voir le total dû / payé / statut (soldé ou reste à payer)
- **Recherche** : une barre de recherche dans "Liste des clients" (par nom),
  et un avertissement anti-doublon quand vous tapez un nom qui ressemble à un
  client déjà existant sur "Ajouter un client".
- **Historique des achats** montre maintenant les vrais produits pris par
  chaque client (date, client, produit, quantité, montant, statut), avec sa
  propre barre de recherche — au lieu des mouvements de stock génériques.

Tout est persisté dans `data/clients.txt`, au même format que le module
clients du programme C++ (avec quantité et date ajoutées sur chaque ligne
produit).

**Note de compatibilité** : `data/fournisseurs.txt` utilise maintenant un
format imbriqué (`FOURNISSEUR|...` puis `PRODUIT|...` pour son catalogue),
comme `clients.txt`. Un fichier `fournisseurs.txt` existant dans l'ancien
format plat continue de se charger normalement ; il est simplement réécrit
dans le nouveau format dès la première modification.

## Intelligence artificielle (analyse de marché + chatbot)

Deux fonctionnalités IA, configurables par un administrateur dans
**Paramètres > Intelligence artificielle** :

- **Analyse IA du marché** (page « Prévisions de réappro. ») : analyse les
  produits, catégories et clients (ventes 30/90 jours, ruptures, surstocks,
  impayés) et propose un résumé, des tendances, des recommandations de
  réapprovisionnement (par produit, avec priorité) et des actions
  correctives pour l'entreprise.
- **Assistant IA** (chatbot, nouvel onglet dans le menu) : répond aux
  questions en se basant sur un instantané en direct des données réelles du
  système (stocks, catégories, fournisseurs, clients, alertes actives).

### Deux fournisseurs au choix

| Fournisseur | Coût | Prérequis |
|---|---|---|
| **Google Gemini** (par défaut) | **Gratuit** | Créer une clé sur [aistudio.google.com/apikey](https://aistudio.google.com/apikey) avec un compte Google — aucune carte bancaire nécessaire |
| **Claude (Anthropic)** | Payant à l'usage | Créer une clé API sur console.anthropic.com |

Le mode Gemini est 100% cloud (pas d'installation locale type Ollama) : il
suffit de coller la clé API dans les paramètres. Le compte Google gratuit
suffit, aucune information bancaire n'est demandée pour ce niveau d'usage.

Endpoints : `GET/PUT /api/ia/settings` (admin), `POST /api/ia/analyse-marche`,
`GET /api/ia/derniere-analyse`, `POST /api/ia/chat`.

## Système de licence (activation par clé, expiration automatique)

NyvoraStock peut désormais être vendu avec une licence à durée limitée
(1 mois, 2 mois, ..., ou illimitée), activée par une simple clé, sans
connexion internet. Voir **[LICENCE_README.md](LICENCE_README.md)** pour
tout comprendre : comment générer une clé, comment changer le secret de
signature avant une vraie vente, et ce que voit le client à l'activation
et à l'expiration.

## Endpoints principaux

`GET/POST /api/produits`, `PUT/DELETE /api/produits/{id}`
`GET/POST /api/categories`, `PUT/DELETE /api/categories/{id}`
`GET/POST /api/fournisseurs`, `PUT/DELETE /api/fournisseurs/{id}`
`GET/POST /api/mouvements` (entrée/sortie de stock, met à jour le produit et
génère une alerte si besoin)
`GET /api/alertes`, `POST /api/alertes/{id}/resolve`
`GET/POST/DELETE /api/clients`
`GET /api/journal`, `GET /api/dashboard`
`GET /api/licence/etat` (public), `POST /api/licence/activer` (public),
`GET /api/licence/historique` (admin) — voir LICENCE_README.md

Documentation interactive une fois le serveur lancé : http://localhost:8000/docs
