@titre: Documentation technique
@sous_titre: Architecture, fonctionnement du code et algorithmes de NyvoraStock
@version: 1.0
@date: Octobre 2026
@reference: NYV-DT-2026-01
@diffusion: Interne — Confidentiel (équipe technique NyvoraStock)
@entete: NyvoraStock — Documentation technique
@pied: © 2026 NyvoraStock — Document confidentiel
@bandeau: Référence technique de l'application NyvoraStock 1.0 (Poste Serveur et Postes Client)
@avertissement: Ce document décrit le code source de NyvoraStock. Il est confidentiel et ne doit pas être remis aux clients. Il ne contient aucun secret (clé de signature, mot de passe) : ceux-ci ne doivent jamais être recopiés dans une documentation.

@sommaire

# 1. Introduction

## 1.1 Objet du document

Ce document explique comment NyvoraStock est construit et comment il fonctionne : architecture, organisation du code, modèle de données, sécurité, système de licence, algorithmes métier, services, synchronisation réseau, interface, tests et construction des exécutables. Il sert de référence pour maintenir l'application, corriger un défaut, ajouter une fonctionnalité ou intégrer un nouveau développeur.

## 1.2 Périmètre

La version décrite est **NyvoraStock 1.0** (projet NyvoraStock_Projet_Complet). Les fonctions côté utilisateur sont décrites dans le Guide d'utilisation (référence NYV-GU-2026-01) ; ce document se concentre sur le « comment ».

## 1.3 Chiffres clés

@colonnes: 55,45
| Indicateur | Valeur |
|---|---|
| Code Python du paquet `app/` | ≈ 8 100 lignes |
| Code Python à la racine (`db.py`, `licence.py`, lanceurs, outils…) | ≈ 5 100 lignes |
| Interface JavaScript (35 fichiers) | ≈ 8 500 lignes |
| Feuille de style CSS | ≈ 1 200 lignes |
| Points d'accès HTTP (endpoints) | 112 (18 routeurs) |
| Tables SQLite | 21 |
| Tests automatisés | 12 fichiers, 279 cas de test |
| Volume validé en charge | 1 000 000 de mouvements de stock |

# 2. Architecture générale

## 2.1 Principes de conception

- **Logiciel installé sur site** : les données restent dans l'entreprise, dans une base SQLite unique ; aucun serveur Internet n'est nécessaire pour le travail quotidien.
- **Application web dans une fenêtre native** : l'interface est une application web (HTML, CSS, JavaScript sans framework) affichée dans une fenêtre Windows par pywebview (moteur Microsoft Edge WebView2). Le même code sert l'interface du Poste Serveur et celle des Postes Client.
- **API locale** : l'interface dialogue exclusivement avec une API REST FastAPI exécutée dans le même processus que la fenêtre.
- **Multiposte avec tolérance aux coupures** : un Poste Serveur détient la base de référence ; chaque Poste Client exécute sa propre copie locale du serveur, qui relaie les requêtes vers le Poste Serveur et bascule automatiquement en mode hors-ligne en cas de coupure.
- **Exécutables autonomes** : chaque poste reçoit un unique fichier `.exe` produit par PyInstaller ; aucune installation de Python n'est nécessaire chez le client.

## 2.2 Pile technologique

@colonnes: 24,20,14,42
| Couche | Technologie | Version | Rôle |
|---|---|---|---|
| Langage serveur | Python | 3.14 | Langage de l'API et des outils |
| API REST | FastAPI, Starlette | 0.139.0, 1.3.1 | Routage, validation, middlewares |
| Serveur HTTP | Uvicorn | 0.50.2 | Serveur ASGI |
| Validation | Pydantic | 2.13.4 | Schémas d'entrée et règles de validation |
| Base de données | SQLite (module `sqlite3`) | intégré | Persistance, mode WAL |
| Fenêtre de bureau | pywebview | 6.2.1 | Fenêtre native (WebView2) |
| Documents PDF | ReportLab | 5.0.0 | Factures, bordereaux, garanties, aperçus |
| Rendu de PDF importé | PyMuPDF | 1.28.0 | Conversion du papier à en-tête PDF en image |
| Images | Pillow | 12.3.0 | Découpe et conversion d'images |
| Excel (serveur) | openpyxl | 3.1.5 | Rapports Excel envoyés par email |
| Excel (interface) | xlsx-js-style 1.2.0 + JSZip 3.10.1 | CDN | Exports Excel depuis l'interface |
| Cryptographie | cryptography | 49.0.0 | Chiffrement Fernet des secrets applicatifs |
| Client HTTP | requests | 2.34.2 | Relais Poste Client → Poste Serveur, appels IA |
| Empaquetage | PyInstaller | 6.21.0 | Exécutables Windows « onefile » |
| Interface | HTML5, CSS3, JavaScript ES2020 | — | 35 scripts classiques, sans framework |

## 2.3 Vue d'ensemble des composants

```
 POSTE SERVEUR (NyvoraStock-Serveur.exe)            POSTE CLIENT (NyvoraStock-Client.exe)
 +----------------------------------------+         +----------------------------------------+
 | Fenêtre pywebview (WebView2)           |         | Fenêtre pywebview (WebView2)           |
 |   frontend.html + assets/js (35)       |         |   même interface                       |
 |          | HTTP 127.0.0.1:8000          |         |          | HTTP 127.0.0.1:8000          |
 | API FastAPI (MODE = "serveur")         |  LAN    | API FastAPI (MODE = "client_local")    |
 |   middlewares, 18 routeurs, services   |<--------|   relais (proxy) + secours local       |
 |   écoute 0.0.0.0:8000                  |  HTTP   |   miroir, file d'attente, rejeu        |
 | SQLite data/gestock.db (référence)     |         | SQLite data/gestock.db (copie locale)  |
 | backups/*.zip, ADRESSE_DU_SERVEUR.txt  |         | serveur_nyvorastock.json (adresse)     |
 +----------------------------------------+         +----------------------------------------+
          | Internet (facultatif) : SMTP/IMAP Gmail, API Google Gemini / Anthropic Claude
```

## 2.4 Cycle d'une requête

1. L'utilisateur agit dans l'interface ; le script concerné appelle la fonction `api()` de `03-api-client.js`, qui ajoute l'en-tête `Authorization: Bearer <jeton>`.
2. La requête traverse la chaîne de middlewares (voir 5.2) : idempotence, garde lecteurs/écrivain, relais hors-ligne (Poste Client), authentification et licence, suivi des postes, limites et en-têtes de sécurité.
3. Le routeur FastAPI valide le corps avec Pydantic, prend le verrou applicatif et ouvre une transaction SQLite (`with LOCK, db.transaction():`).
4. La logique métier s'exécute (fonctions de `app/core.py` et de `app/services/`), puis écrit en base. Les déclencheurs SQLite incrémentent le numéro de version des données.
5. La réponse JSON revient à l'interface, qui met à jour son état et réaffiche l'écran. Les autres postes détectent le changement de version lors de leur interrogation périodique (toutes les 4 secondes) et se rafraîchissent.

# 3. Organisation du code source

## 3.1 Arborescence

```
NyvoraStock_Projet_Complet/
  app/
    config.py           chemins, mode, journalisation
    core.py             état partagé, accès aux données, règles métier communes
    schemas.py          modèles Pydantic (corps de requêtes et réponses)
    main.py             application FastAPI, middlewares, branchement des routeurs
    services/           pdf, excel, emailing, ia, synchronisation, sauvegarde,
                        mise_en_page, nombres, postes
    routers/            auth, comptes, produits, fournisseurs, clients, mouvements,
                        documents, emails, ia, configuration, systeme, notifications,
                        journal, dashboard, licence, horsligne, postes, frontend
  db.py                 couche de persistance SQLite (schéma, migrations, requêtes)
  licence.py            fabrication et vérification des clés, registre des postes
  secret_store.py       résolution des secrets (environnement, fichier, ressources)
  outils_secrets.py     outil en ligne de commande de gestion des secrets
  generer_licence.py    outil privé de fabrication des clés (jamais livré)
  server.py             façade de compatibilité (python server.py)
  launcher_serveur.py   lanceur de bureau du Poste Serveur
  launcher_client.py    lanceur de bureau du Poste Client
  reconciliation_produits.py   diagnostic d'intégrité du catalogue
  frontend.html         squelette de l'interface (≈ 200 lignes)
  assets/css/nyvorastock.css, assets/js/NN-*.js (35), assets/icons, assets/img
  tests/                suite pytest
  CONSTRUIRE_EXE_SERVEUR.bat, CONSTRUIRE_EXE_CLIENT.bat
```

## 3.2 Règles de dépendance

- `app/core.py` ne dépend que de `app/config.py` et de `app/schemas.py` (plus `db.py`) ;
- les services et les routeurs ne dépendent que de `core` (et des services entre eux) ;
- `app/main.py` assemble l'ensemble.

Il n'existe donc **aucune dépendance circulaire** : on peut lire un routeur sans connaître le reste. `server.py` n'est plus qu'une façade qui réexporte `app` pour la compatibilité (`python server.py`, `import server`).

> [ATTENTION] `server.X = valeur` ne se propage pas au paquet. Pour modifier une configuration à l'exécution (notamment dans les tests), viser le module qui la porte : `app.config.MODE = "client_local"`.

## 3.3 Organisation de l'interface

`frontend.html` ne contient que le balisage. Le comportement est réparti dans 35 **scripts classiques** (et non des modules ES) qui partagent la même portée globale : aucune instruction `import`/`export` n'est nécessaire et la page reste ouvrable depuis le disque. En contrepartie, **l'ordre des balises script est significatif** ; il est verrouillé par un test (`tests/test_interface_web.py`).

@colonnes: 30,70
| Scripts | Responsabilité |
|---|---|
| 01 à 07 | Icônes, recherche textuelle normalisée, client API, état global, notifications, sélection multiple, formatage (montants, dates) |
| 08 à 09 | Navigation, menu, thème, composants communs (modales, confirmations, bouton de chargement automatique) |
| 10 à 18 | Vues métier : stock et tableau de bord, mouvements, recherche globale, alertes et prévisions, assistant IA, statistiques, rapports, export Excel, journal et sauvegardes |
| 19 à 25 | Paramètres, email, documents commerciaux, mise en page, éditeur de document, comptes, clients |
| 26 à 33 | Rendu central (`render()`), recherche rapide, synchronisation temps réel, écran de licence, authentification, initialisation, traduction, écran de démarrage |
| 90 à 91 | Widget hors-ligne (Poste Client) et bandeau des validations hors-ligne (administrateurs) |

# 4. Démarrage et modes d'exécution

## 4.1 Lanceur du Poste Serveur (`launcher_serveur.py`)

1. **Verrou d'instance unique** : réservation du port local 47811 dès le premier instant ; si l'application est déjà ouverte, un message l'indique et le second lancement s'arrête.
2. Autorisation des téléchargements dans pywebview (`webview.settings["ALLOW_DOWNLOADS"] = True`), sans laquelle les PDF ne pourraient pas être enregistrés.
3. Démarrage de l'API Uvicorn dans un fil d'exécution (thread) secondaire, sur le port fixe **8000**, toutes interfaces réseau.
4. Détection de l'adresse IP locale et écriture du fichier `ADRESSE_DU_SERVEUR.txt` à côté de l'exécutable, puis affichage d'une boîte d'information indiquant l'adresse à saisir sur les Postes Client.
5. Ouverture immédiate de la fenêtre (maximisée) sur une page de démarrage statique, pendant que le serveur se charge.
6. Dès que l'API répond (attente maximale de 60 s), chargement de `http://127.0.0.1:8000/#demarrage=<ms>` ; l'écran de démarrage de l'interface déduit le temps déjà écoulé pour une durée totale d'environ 7,5 s. En cas d'échec, une page d'erreur explique la marche à suivre.

## 4.2 Lanceur du Poste Client (`launcher_client.py`)

1. Verrou d'instance unique sur le port 47810.
2. Lecture de l'adresse du Poste Serveur dans `serveur_nyvorastock.json`. Au premier lancement, une boîte de dialogue la demande ; une IP seule est complétée en `IP:8000`.
3. Si le Poste Serveur ne répond pas (délai de 2,5 s), une boîte propose de continuer en mode hors-ligne ou de saisir une autre adresse.
4. Positionnement de `NYVORA_MODE=client_local` et `NYVORA_SERVEUR_DISTANT=<adresse>` **avant** l'import du serveur, puis démarrage d'une copie locale de l'API sur `127.0.0.1:8000` (accessible uniquement depuis ce poste).
5. Attente de l'API locale (10 s maximum) puis chargement de l'interface, comme pour le Poste Serveur.

## 4.3 Modes de fonctionnement

@colonnes: 22,78
| Mode | Comportement |
|---|---|
| `serveur` (défaut) | L'API sert directement sa base `data/gestock.db`. Utilisé par le Poste Serveur et par une installation monoposte |
| `client_local` | L'API locale relaie chaque requête `/api/...` vers le Poste Serveur ; en cas d'échec, elle sert les lectures depuis sa copie locale et met les écritures en file d'attente (voir chapitre 11) |

## 4.4 Variables d'environnement

@colonnes: 44,56
| Variable | Effet |
|---|---|
| `NYVORA_MODE` | `serveur` ou `client_local` |
| `NYVORA_SERVEUR_DISTANT` | Adresse `IP:port` du Poste Serveur (mode `client_local`) |
| `NYVORA_DATA_DIR` | Dossier des données (défaut : `data/` à côté de l'exécutable). Utilisé par les tests pour isoler la base |
| `NYVORA_LICENCE_SECRET` | Secret de signature des licences (prioritaire sur le fichier de secrets) |
| `NYVORA_LICENCE_SECRET_PRECEDENT` | Ancien secret, accepté en vérification uniquement, après une rotation |
| `NYVORA_EMAIL_APP_PASSWORD` | Mot de passe d'application du compte d'envoi des emails |
| `NYVORA_SECRETS_FILE` | Chemin alternatif du fichier de secrets |
| `NYVORA_STOCK_HOST` | Interface d'écoute lorsque l'API est lancée directement (`127.0.0.1` par défaut, `0.0.0.0` pour le réseau, avec avertissement) |
| `NYVORA_STOCK_CORS_ORIGINS` | Liste d'origines CORS autorisées (par défaut toutes) |
| `PORT` | Port d'écoute (8000 par défaut) |

## 4.5 Emplacement des fichiers

- `RESOURCE_DIR` : fichiers embarqués (interface, icônes) ; dans un exécutable, dossier d'extraction temporaire de PyInstaller (`sys._MEIPASS`).
- `BASE_DIR` : dossier de l'exécutable (ou racine du projet en développement). Contient `backups/` et `ADRESSE_DU_SERVEUR.txt`.
- `DATA_DIR` : `BASE_DIR/data` (ou `NYVORA_DATA_DIR`). Contient `gestock.db` (et ses fichiers `-wal`/`-shm`) et `.email_key` (clé de chiffrement locale).
- Protection : si l'exécutable est lancé depuis un dossier temporaire (archive ZIP ouverte directement), les données sont redirigées vers le dossier applicatif de l'utilisateur (`%APPDATA%\NyvoraStock` sous Windows) afin de ne pas être perdues au prochain nettoyage.

# 5. Couche serveur (API FastAPI)

## 5.1 Assemblage

`app/main.py` crée l'application FastAPI, déclare les middlewares, branche les 18 routeurs, installe les gestionnaires d'erreurs et démarre les tâches de fond (sauvegarde automatique, rapports programmés, synchronisation du Poste Client). La documentation interactive OpenAPI est disponible sur `/docs` lorsque l'API tourne.

## 5.2 Chaîne de middlewares

Les middlewares s'exécutent de l'extérieur vers l'intérieur dans l'ordre suivant :

@colonnes: 30,70
| Middleware | Rôle |
|---|---|
| `idempotence_rejeu_horsligne` | Si la requête porte un en-tête `Idempotency-Key` déjà traité avec succès, renvoie la réponse mémorisée sans réexécuter l'écriture (voir 11.6) |
| `garde_lecteurs_ecrivain` | Compte les requêtes en cours ; pendant une restauration de sauvegarde, bloque toute nouvelle requête jusqu'au remplacement de la base |
| `synchronisation_hors_ligne_middleware` | En mode `client_local` uniquement : relaie la requête vers le Poste Serveur, ou applique le secours local (voir chapitre 11). Ajoute les en-têtes de licence du poste |
| `auth_middleware` | Laisse passer les chemins publics ; sinon vérifie la licence (réponse 402) puis le jeton de session (réponse 401) ; renseigne `request.state.user` et l'acteur courant pour le journal |
| `suivi_postes_connectes` | Enregistre chaque requête dans le registre des postes connectés (type, IP, nom, utilisateur) |
| `limite_taille_et_entetes_securite` | Refuse les corps de plus de 25 Mo (413), ajoute les en-têtes de sécurité et de cache, compresse en gzip les réponses JSON de plus de 1 400 octets destinées à un autre ordinateur |

Le middleware CORS de Starlette est configuré avec les seules méthodes et en-têtes nécessaires.

**Chemins publics** (sans jeton) : `/`, les fichiers `/assets/*`, `/api/health`, `/api/auth/login`, les étapes d'inscription et de mot de passe oublié, `/api/auth/connexion-internet`, ainsi que `/api/licence/etat`, `/api/licence/empreinte` et `/api/licence/activer`.

## 5.3 Gestion des erreurs et en-têtes

- Les erreurs de validation Pydantic sont réduites à un message lisible en français (400).
- Toute exception imprévue est journalisée côté serveur avec sa trace complète ; le client ne reçoit qu'un message générique (500), sans chemin de fichier ni requête SQL.
- En-têtes ajoutés à chaque réponse : `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: same-origin`, `Permissions-Policy` (caméra, micro, géolocalisation désactivés).
- Cache : `Cache-Control: no-store` sur `/api/*` ; `no-cache` (revalidation) sur l'interface et ses fichiers, pour qu'une mise à jour soit prise en compte immédiatement.

## 5.4 Concurrence et transactions

- **Verrou applicatif** `LOCK` (`threading.RLock`, réentrant) : protège les cycles lecture-modification-écriture effectués en Python.
- **Transactions SQLite** `db.transaction()` : ouvertes en `BEGIN IMMEDIATE` (verrou d'écriture pris dès le début), réentrantes (un compteur de profondeur fait rejoindre la transaction englobante), avec `COMMIT` en fin de bloc et `ROLLBACK` automatique en cas d'exception.
- **Garde lecteurs/écrivain** : `acces_partage()` entoure chaque requête ; la restauration appelle `exclusivite_totale()`, qui attend la fin des requêtes en cours et bloque les nouvelles le temps de remplacer le fichier de base.
- `PRAGMA busy_timeout = 10000` : une écriture concurrente attend jusqu'à 10 secondes au lieu d'échouer immédiatement.

## 5.5 Routeurs

@colonnes: 20,10,70
| Routeur | Endpoints | Responsabilité |
|---|---|---|
| auth | 9 | Connexion, déconnexion, session courante, changement de mot de passe, inscription et mot de passe oublié avec code email, test Internet |
| comptes | 7 | Comptes utilisateurs et demandes en attente (administrateur) |
| produits | 8 | Produits et catégories |
| fournisseurs | 8 | Fournisseurs, produits liés et catalogue fournisseur |
| clients | 8 | Clients, produits pris, paiements |
| mouvements | 6 | Mouvements, export, rapport de période, alertes |
| documents | 4 | Génération des quatre documents PDF |
| configuration | 9 | Entreprise, colonnes, mise en page, en-tête importé |
| emails | 10 | Paramètres email, tests, envoi, historique, boîte de réception |
| ia | 9 | Paramètres IA, analyse de marché, assistant et conversations |
| notifications | 6 | Lecture, marquage, suppression des notifications |
| licence | 6 | État, empreinte, activation, licences des postes, historique |
| horsligne | 11 | État de synchronisation, demandes de validation, conflits |
| systeme | 7 | Santé, version de synchronisation, sauvegardes, restauration |
| dashboard, journal, postes, frontend | 4 | Tableau de bord, journal, postes connectés, interface |

La liste complète figure en annexe A.

# 6. Persistance des données (SQLite)

## 6.1 Base de données

Toutes les données sont stockées dans un fichier unique, `data/gestock.db`. Chaque connexion applique les réglages suivants :

@colonnes: 38,62
| Réglage | Raison |
|---|---|
| `PRAGMA foreign_keys = ON` | Intégrité référentielle |
| `PRAGMA journal_mode = WAL` | Les lectures ne sont pas bloquées par une écriture en cours |
| `PRAGMA synchronous = NORMAL` | Réglage recommandé en mode WAL : durable en cas d'arrêt de l'application |
| `PRAGMA temp_store = MEMORY` | Tris et agrégations en mémoire |
| `PRAGMA busy_timeout = 10000` | Attente de 10 s en cas d'écriture concurrente |

## 6.2 Modèle de données

@colonnes: 24,76
| Table | Contenu |
|---|---|
| `produits` | id, ordre, nom, catégorie, quantité, prix d'achat, prix de vente, quantité min., quantité max., fournisseur, date d'ajout, date de mise à jour, **version** (verrou optimiste) |
| `categories` | id, ordre, nom, description |
| `fournisseurs` | id, ordre, nom, téléphone, email, adresse, ville |
| `fournisseur_produits` | Catalogue de chaque fournisseur : produit, quantité, prix unitaire |
| `mouvements` | id, ordre, date-heure, type (ENTREE/SORTIE), produit (id et nom), quantité, tiers, coût total, motif, utilisateur, **prix d'achat et de vente unitaires au moment du mouvement** |
| `mouvements_cumuls` | Nombre et quantité cumulés par produit et par type, tenus à jour par déclencheurs |
| `alertes` | Niveau, produit, message (FR et EN), statut ACTIVE/RESOLUE, date |
| `notifications` | Catégorie, type, titre et message (FR et EN), lu, lien vers l'élément concerné |
| `clients` | Identité, type, siège, boîte postale, RCCM, NIU, numéro de contribuable, téléphone, email, site web |
| `client_produits` | Lignes de produits pris par un client : produit, quantité, montant, montant payé, date |
| `journal` | Date-heure, utilisateur, action, détails |
| `comptes` | Identifiant, sel, empreinte du mot de passe, rôle, email, date de création |
| `demandes` | Demandes d'inscription et de changement de mot de passe, statut, date et auteur du traitement |
| `ia_conversations` | Conversations de l'assistant IA par utilisateur (messages en JSON) |
| `kv_store` | Paramètres et états divers sous forme clé-valeur (voir 6.5) |
| `sync_meta` | Ligne unique : numéro de version des données et date de dernière modification |
| `sync_outbox` | File d'attente des écritures faites hors-ligne (Poste Client) |
| `sync_idempotence` | Réponses mémorisées par clé d'idempotence |
| `sync_conflits` | Opérations hors-ligne refusées, à traiter par l'utilisateur |
| `sync_validations` | Demandes de validation de reconnexion (Poste Serveur) |
| `sync_id_map` | Correspondance identifiant provisoire (hors-ligne) → identifiant définitif |

## 6.3 Index et déclencheurs

- **Index** sur les colonnes filtrées et triées : ordre d'affichage de chaque table, `mouvements(type, ordre)`, `mouvements(produitId, type, ordre)`, catégorie et fournisseur des produits, statut des alertes, état « lu » des notifications, identifiants de comptes et de demandes.
- **Index sur expression** : le jour du mouvement au format AAAAMMJJ, calculé à partir de la date `JJ/MM/AAAA` stockée. L'expression utilisée dans les requêtes doit être **strictement identique** à celle de l'index, sinon SQLite l'ignore.
- **Déclencheurs de version** : après chaque insertion, modification ou suppression dans les tables métier, `sync_meta.version` est incrémenté. C'est ce numéro que les interfaces interrogent pour savoir s'il faut se rafraîchir.
- **Déclencheurs de cumuls** : `mouvements_cumuls` est tenu à jour à chaque insertion, modification ou suppression de mouvement. Le tableau de bord lit ainsi quelques lignes au lieu de parcourir l'historique complet. Au démarrage, `_verifier_cumuls_mouvements()` reconstruit la table si elle est incohérente.

## 6.4 Migrations automatiques

`init_db()` crée les tables manquantes puis applique les migrations nécessaires, sans perte de données. Chaque migration vérifie d'abord la présence des colonnes (`PRAGMA table_info`) :

- ajout de l'email aux comptes et aux demandes ;
- ajout de la colonne `version` des produits (verrou optimiste) ;
- ajout du détail des demandes de validation ;
- ajout des textes anglais des notifications et des alertes ;
- ajout de la clé d'idempotence de la file d'attente (clés générées rétroactivement pour les opérations déjà en attente) ;
- ajout des prix unitaires des mouvements (les anciens mouvements restent à NULL et sont signalés « Prix estimé » dans les rapports) ;
- remplacement des anciens index inutiles et contrôle des cumuls.

Les très anciennes versions stockaient les données dans des fichiers texte `data/*.txt`. Au premier lancement de la version SQLite, ces fichiers sont importés **une seule fois** puis renommés en `*.migre.bak`.

## 6.5 Table clé-valeur

@colonnes: 36,64
| Clé | Contenu |
|---|---|
| `config_entreprise` | Identité de l'entreprise, taux de TVA et d'IR, logo, en-tête importé, couleurs |
| `parametres_email` | Paramètres d'envoi, notifications et rapports programmés |
| `parametres_ia` | Fournisseur, modèles, clés API chiffrées |
| `parametres_sauvegarde`, `derniere_sauvegarde_auto` | Sauvegarde automatique |
| `licence_etat`, `licence_cles_utilisees`, `licence_empreinte_machine` | Licence du poste |
| `licence_postes` | Registre des licences des postes du réseau (Poste Serveur) |
| `rapports_dernier_envoi_<fréquence>` | Date du dernier rapport programmé envoyé |
| `email_historique` | 500 derniers emails envoyés |
| `ia_derniere_analyse` | Dernière analyse de marché |
| Compteurs de documents, mise en page et colonnes | Numérotation et personnalisation des documents |

# 7. Sécurité

## 7.1 Authentification

- **Stockage des mots de passe** : PBKDF2-HMAC-SHA256, **100 000 itérations**, sel aléatoire propre à chaque compte (`secrets.token_hex(16)`). La comparaison se fait en temps constant (`secrets.compare_digest`). Aucun mot de passe n'est stocké en clair.
- **Sessions** : jeton aléatoire de 48 caractères hexadécimaux (`secrets.token_hex(24)`), valable **12 heures**, conservé **uniquement en mémoire** (dictionnaire `SESSIONS`). Un redémarrage du serveur impose donc une nouvelle connexion. La déconnexion supprime le jeton.
- **Compte initial** : `seed_compte_admin_si_absent()` crée `admin` / `admin123` lorsqu'aucun compte n'existe. Ce mot de passe doit être changé à la première connexion.

## 7.2 Protection contre les essais répétés

`verifier_limite_tentatives()` et `enregistrer_echec_tentative()` protègent la connexion, l'inscription et le mot de passe oublié. Après **5 échecs en 15 minutes**, comptés à la fois par adresse IP et par identifiant visé, les essais sont refusés pendant **5 minutes** (réponse 429). Une connexion réussie remet le compteur à zéro.

## 7.3 Règles des mots de passe et des emails

`valider_mot_de_passe()` impose 8 caractères minimum et refuse une liste de mots de passe courants. La même fonction est utilisée partout (création de compte, inscription, mot de passe oublié, changement), ce qui garantit une règle unique. Les identifiants font au moins 3 caractères ; les emails sont vérifiés par une expression régulière.

## 7.4 Vérification par email

L'inscription et le mot de passe oublié se déroulent en deux étapes :

1. `.../envoyer-code` : vérifie la connexion Internet (sinon 503 `INTERNET_INDISPONIBLE`), valide les données, génère un code à 6 chiffres et l'envoie par email. L'envoi SMTP est fait **hors du verrou applicatif** pour ne pas bloquer les autres utilisateurs pendant l'aller-retour réseau.
2. `.../confirmer` : vérifie le code (validité **10 minutes**, **5 essais**), puis crée une **demande en attente**. Pour le mot de passe oublié, la réponse est volontairement identique que le compte existe ou non.

## 7.5 Rôles et contrôle d'accès

- Deux rôles : **Administrateur** et **Opérateur**.
- Côté serveur, les routes sensibles appellent `require_admin(request)`, qui renvoie 403 si l'utilisateur n'est pas administrateur (comptes, demandes, journal, emails, paramètres IA, écriture des paramètres d'entreprise et de mise en page, sauvegardes, licences des postes, validations hors-ligne).
- Côté interface, `ADMIN_ONLY_ROUTES` empêche l'affichage des écrans d'administration à un opérateur, même si la route est forcée depuis la console.
- Garde-fous : impossible de supprimer son propre compte ou le dernier administrateur.

## 7.6 Approbation des demandes

Les demandes d'inscription, de changement de mot de passe et de mot de passe oublié sont stockées avec le statut `EN_ATTENTE` (avec le mot de passe déjà haché) et ne prennent effet qu'après approbation par un administrateur. Exception : s'il n'existe **aucun autre administrateur** (`aucun_autre_administrateur()`), le changement de mot de passe est appliqué immédiatement, pour éviter un blocage définitif.

## 7.7 Chiffrement des secrets applicatifs

Les clés API des services d'IA et le mot de passe éventuel de messagerie sont chiffrés en base avec **Fernet** (AES-128-CBC + HMAC-SHA256, bibliothèque `cryptography`). La clé est générée au premier usage dans `data/.email_key` (droits restreints) ; elle est incluse dans les sauvegardes pour que celles-ci restent déchiffrables. Les API ne renvoient jamais une clé en clair, seulement un indicateur « configurée ».

## 7.8 Secrets de l'éditeur

`secret_store.py` résout chaque secret dans l'ordre suivant :

1. variable d'environnement du même nom ;
2. fichier `data/secrets.env` (ou le chemin de `NYVORA_SECRETS_FILE`) ;
3. fichier `secrets.env` embarqué dans les ressources de l'exécutable.

`outils_secrets.py` propose les commandes `init` (génère le secret de licence), `set NOM VALEUR`, `status` (indique les secrets configurés sans jamais afficher leur valeur) et `rotate-licence` (nouveau secret ; l'ancien passe dans `NYVORA_LICENCE_SECRET_PRECEDENT`, accepté en vérification seulement).

## 7.9 Journal d'audit

`journaliser(action, details)` enregistre dans la table `journal` la date, l'utilisateur courant et l'action : connexions, créations, modifications et suppressions, mouvements, paiements, documents générés, sauvegardes, demandes de comptes, échecs d'envoi d'email…

## 7.10 Points de vigilance

> [IMPORTANT] Les scripts de construction embarquent `data/secrets.env` dans les exécutables livrés. Ce fichier contient le **secret de signature des licences** et le **mot de passe d'application du compte email**. Une archive PyInstaller s'extrait facilement : toute personne disposant de l'exécutable peut donc récupérer ces secrets, fabriquer des clés de licence valides et accéder à la boîte email commune. Recommandations : passer à une **signature asymétrique** (Ed25519 : la clé privée reste chez l'éditeur, seule la clé publique est embarquée) et confier l'envoi des emails à un service relais côté éditeur, ou à un compte propre à chaque client.

- **Licence symétrique** : la vérification utilise le même secret que la fabrication (HMAC). Même sans la fuite précédente, ce secret doit être présent sur chaque poste.
- **Boîte email partagée** : tous les postes de tous les clients utilisent le même compte d'envoi ; la consultation de la boîte de réception (IMAP) est désactivée dans l'interface (`CENTRE_EMAIL_VISIBLE = false`) mais reste techniquement possible pour un administrateur.
- **Réseau local en HTTP** : les échanges entre postes ne sont pas chiffrés. Le réseau local doit donc être de confiance (Wi-Fi protégé, pas de réseau public).
- **CORS ouvert par défaut** : sans incidence pour un jeton porté par en-tête (aucun cookie), mais restreignable avec `NYVORA_STOCK_CORS_ORIGINS`.
- **Sessions en mémoire** : perdues au redémarrage (comportement voulu).

# 8. Système de licence

## 8.1 Principes

- Activation par clé, **entièrement hors-ligne** : ni l'éditeur ni le client n'ont besoin d'Internet.
- Clé **liée à l'empreinte** d'une installation et **à usage unique** : une clé activée ne peut plus jamais être réactivée, même après expiration.
- Durée comptée à partir de l'**activation**.
- En réseau, **une licence par ordinateur**, enregistrée et contrôlée par le Poste Serveur.

## 8.2 Format de la clé

La clé est composée d'une charge utile de 12 octets et d'une signature de 6 octets :

@colonnes: 26,14,60
| Champ | Taille | Contenu |
|---|---|---|
| version | 1 octet | Format de clé (actuellement 2) ; les autres versions sont refusées |
| flags | 1 octet | Bit 0 : licence illimitée ; bit 1 : clé liée à une machine |
| jours | 2 octets | Durée en jours (0 si illimitée ; 65 535 au maximum) |
| empreinte | 4 octets | Empreinte de la machine autorisée (zéros si la clé est universelle) |
| nonce | 4 octets | Aléa qui rend chaque clé unique à paramètres identiques |
| signature | 6 octets | 6 premiers octets du HMAC-SHA256 de la charge utile |

Les 18 octets sont encodés en **Base32** (29 caractères sans remplissage), découpés en groupes de 4 et préfixés par `NYVR` : `NYVR-XXXX-XXXX-XXXX-XXXX-XXXX-XXXX-XXXX-X`. La charge utile est empaquetée avec `struct.pack(">BBH4s4s", ...)`.

## 8.3 Fabrication des clés

`generer_licence.py` est un outil **privé** de l'éditeur ; il n'est importé par aucun autre module et n'est jamais embarqué dans les exécutables. Il propose : essai de 7 jours, 1, 2, 3, 6 ou 12 mois, illimitée, ou une durée personnalisée (`--jours`), avec `--client` (étiquette) et `--empreinte` (liaison à une machine). Chaque clé est consignée dans `licences_generees.csv` (date, client, durée, empreinte).

## 8.4 Vérification d'une clé

`analyser_cle()` :

1. normalise la saisie : majuscules, suppression des séparateurs et du préfixe, correction des confusions courantes (0 → O, 1 → I) ;
2. décode la chaîne Base32 et sépare charge utile et signature ;
3. recalcule la signature avec **chaque** secret accepté (courant et précédent) et compare avec `hmac.compare_digest`, sans s'arrêter au premier résultat, pour ne pas introduire de fuite temporelle ;
4. vérifie la version, puis extrait la durée, les drapeaux et l'empreinte.

## 8.5 Empreinte de l'installation

`empreinte_machine()` calcule une fois pour toutes `SHA-256(identifiants matériels et système + sel aléatoire de 8 octets)` et en garde les 4 premiers octets, affichés sous la forme `XXXX-XXXX`. Le résultat est mémorisé dans la base (clé `licence_empreinte_machine`) : il reste stable d'un lancement à l'autre, et change si le dossier `data/` est supprimé, ce qui équivaut à une réinstallation.

## 8.6 Activation et état

- Le hachage SHA-256 de chaque clé activée est ajouté au registre des clés utilisées (500 dernières conservées) ; une clé déjà présente est refusée.
- L'historique des activations (50 dernières) est conservé pour l'écran Paramètres > Licence.
- `etat_licence()` renvoie l'état (absente, active, expirée), la date d'expiration (`date d'activation + jours`) et le nombre de jours restants ; l'interface affiche un bandeau à 7 jours ou moins de l'échéance.
- Licence absente ou expirée : `auth_middleware` répond **402** avec le code `LICENCE_INVALIDE` sur toutes les routes non publiques ; l'interface affiche l'écran d'activation.

## 8.7 Licences par poste

- Chaque Poste Client possède sa propre clé, liée à **son** empreinte. À l'activation, le poste l'enregistre auprès du Poste Serveur (`POST /api/licence/postes/activer`), qui fixe la date d'expiration selon **son** horloge et tient le registre `licence_postes` (clé hachée, empreinte, nom du poste, IP, dates).
- Chaque requête d'un Poste Client porte les en-têtes `X-Nyvora-Licence`, `X-Nyvora-Empreinte`, `X-Nyvora-Poste` et `X-Nyvora-Type`. `verifier_licence_poste()` refuse : une clé absente ou expirée, une clé enregistrée pour une autre empreinte, la clé du Poste Serveur, et une même clé utilisée depuis deux ordinateurs différents à moins de **60 secondes** d'intervalle (dossier `data/` recopié).
- Un navigateur web ouvert depuis un autre ordinateur est refusé (`LICENCE_POSTE_NAVIGATEUR`) : il ne peut pas porter de clé.
- Si la licence du Poste Serveur expire, les Postes Client reçoivent `LICENCE_SERVEUR_INVALIDE` et sont suspendus.

## 8.8 Limites

La vérification d'expiration d'un poste isolé repose sur l'horloge de cet ordinateur ; en réseau, l'expiration des Postes Client est calculée par le Poste Serveur. Le secret de signature étant symétrique et embarqué (voir 7.10), la robustesse du système dépend de la confidentialité des exécutables.

# 9. Algorithmes métier

## 9.1 Normalisation des noms et doublons

Pour détecter les doublons (produits, catégories, fournisseurs, clients), les noms sont comparés sous une forme normalisée :

```
normaliser_nom(nom) :
    texte = décomposition Unicode NFKD de nom, encodée en ASCII en ignorant les accents
    renvoyer les mots de texte, en minuscules, séparés par un seul espace
```

« Pàchi  Sarl », « PACHI SARL » et « pachi sarl » sont ainsi considérés comme identiques. Un produit ou une catégorie en double est refusé (400).

## 9.2 Niveau de stock

```
niveau_produit(p) :
    si p.quantite <= 0                      -> "RUPTURE"
    si p.quantite <= p.quantiteMin * 0,5    -> "STOCK_CRITIQUE"
    si p.quantite <= p.quantiteMin          -> "STOCK_FAIBLE"
    si p.quantiteMax > 0 et p.quantite >= p.quantiteMax -> "SURSTOCKAGE"
    sinon                                   -> aucun (stock normal)
```

## 9.3 Gestion des alertes

`creer_alerte_si_necessaire(produit)` est appelée après chaque création, modification de produit et chaque mouvement :

1. calcul du niveau actuel ;
2. si aucun niveau (stock normal) : clôture de toutes les alertes actives du produit, puis fin ;
3. si une alerte active du **même niveau** existe déjà : rien à faire (pas de doublon) ;
4. sinon : clôture des alertes actives du produit, création d'une alerte du nouveau niveau (message en français et en anglais), notification, et email pour les niveaux RUPTURE et STOCK_CRITIQUE si l'option est activée.

La suppression d'un produit clôture aussi ses alertes.

## 9.4 Contrôles sur les produits

À la création comme à la modification :

- doublon de nom : refus ;
- surstockage (quantité supérieure au maximum) et prix de vente inférieur au prix d'achat : refus, **sauf** si la requête porte `forcer = true` (l'utilisateur a confirmé) ;
- seuil minimum supérieur au maximum : refus.

**Verrou optimiste** : chaque produit porte un numéro `version`. Si une modification est envoyée avec la version lue et que le produit a changé entre-temps, la mise à jour est refusée (409) au lieu d'écraser la modification de l'autre poste.

## 9.5 Mouvements de stock

```
creer_mouvement(m) :
    produit = lecture ciblée du produit m.produitId (404 s'il n'existe pas)
    si m.type = SORTIE et m.quantite > produit.quantite -> 400 (stock insuffisant)
    si m.type = ENTREE et surstockage et non m.forcer   -> 400 (confirmation requise)
    produit.quantite += m.quantite (ENTREE) ou -= m.quantite (SORTIE) ; mise à jour ciblée
    coût = m.coutTotal, ou prixAchat × quantité si non saisi (ENTREE)
    enregistrer le mouvement avec prixAchatUnitaire et prixVenteUnitaire du moment
    alertes, journal, notification ("Grosse vente réalisée" si valeur >= 100 000 FCFA)
```

- La quantité d'un mouvement est **strictement positive** ; c'est le type qui donne le sens. Une quantité négative ou nulle est refusée par le schéma (elle permettait autrefois de contourner le contrôle de stock).
- L'identifiant est obtenu par `SELECT MAX(id)` indexé (temps constant), et non en relisant l'historique.
- Les prix unitaires mémorisés permettent des rapports de marge exacts même si les prix du produit changent ensuite.
- Un mouvement n'est ni modifiable ni supprimable par l'API : on corrige par un mouvement inverse.

## 9.6 Réapprovisionnement

Pour chaque produit tel que `quantite <= quantiteMin` :

@centre: `quantité recommandée = max(quantiteMax − quantite, 2 × quantiteMin)`

## 9.7 Clients et créances

- Total dû = somme des montants des lignes ; total payé = somme des montants payés ; reste = max(total dû − total payé, 0) ; statut « Soldé » si le reste est nul.
- Un paiement vise une ligne précise par son **index** (le nom du produit n'est utilisé qu'en repli, pour la compatibilité) ; il est plafonné au reste dû de la ligne. Le ciblage par index corrige un ancien défaut où plusieurs lignes portant le même nom recevaient toujours le paiement sur la première.
- Les lignes clients ne modifient pas le stock : c'est un registre commercial distinct des mouvements.

## 9.8 Tableau de bord

Les indicateurs sont calculés en SQL :

```
SELECT COUNT(*), SUM(prixAchat * quantite), SUM(prixVente * quantite) FROM produits;
SELECT SUM(c.nb), SUM(CASE WHEN c.type = 'SORTIE' THEN c.quantite * p.prixVente END)
  FROM mouvements_cumuls c LEFT JOIN produits p ON p.id = c.produitId;
```

Le bénéfice potentiel est la différence entre la valeur au prix de vente et la valeur au prix d'achat. Le graphique de répartition par catégorie affiche les 20 premières catégories et regroupe le reste dans « Autres » ; les pourcentages sont arrondis par la méthode du plus fort reste (leur somme fait toujours 100 %) ; les étiquettes ne sont affichées qu'à partir de 8 % ; chaque catégorie reçoit une couleur stable dérivée de son identifiant (palette, puis teinte calculée par l'angle d'or en cas de collision).

## 9.9 Documents commerciaux

- **Types** : `proforma`, `facture-achat`, `bordereau` (sans montants), `garantie` (sans montants, avec durée et conditions).
- **Numérotation** : un compteur par type, conservé en base, jamais remis à zéro ; format `NNN/MM/AAAA` (par exemple 042/10/2026).
- **Montants** : total HT = Σ quantité × prix unitaire ; TVA = HT × taux ; TTC = HT + TVA ; si un taux d'IR est défini : IR = HT × taux d'IR et Net à percevoir = TTC − IR. Mode « montant unique » possible.
- **Génération PDF** (ReportLab) : en-tête par formulaire (bandeau, logo, nom, coordonnées, RCCM, NIU) ou en-tête importé ; blocs positionnés selon la mise en page enregistrée pour chaque type ; tableau d'articles avec colonnes renommables et masquables, police adaptée au nombre de lignes ; totaux intégrés au tableau ; montant TTC en toutes lettres ; signataire ; centrage vertical du contenu lorsque la page n'est pas remplie.
- **En-tête importé** : le PDF de l'entreprise est rendu en image par PyMuPDF, puis Pillow découpe la hauteur choisie ; l'image est stockée en base et dessinée en tête (ou en fond de page si elle dépasse 60 mm).
- Les lignes peuvent contenir des articles hors catalogue ; l'ancien format (un seul produit) reste accepté.

## 9.10 Montant en toutes lettres

`montant_lettres_fcfa()` (module `app/services/nombres.py`) applique les règles de l'orthographe française :

- 0 à 16 : mots fixes ; 17 à 19 : « dix-sept »… ;
- dizaines : « vingt », « trente »… « soixante » ; « et » devant « un » (« vingt et un », « soixante et onze ») ;
- 70 à 79 : « soixante-dix » à « soixante-dix-neuf » ; 80 : « quatre-vingts » ; 81 à 99 : « quatre-vingt-un »… « quatre-vingt-dix-neuf » ;
- centaines : « cent », « deux cents » (pluriel uniquement si rien ne suit), « deux cent trois » ;
- échelles traitées récursivement : « mille » (invariable, jamais « un mille »), « million(s) », « milliard(s) », « billion(s) » ;
- ajout de « francs CFA ».

Exemple : 325 553 → « trois cent vingt-cinq mille cinq cent cinquante-trois francs CFA ».

## 9.11 Rapports Excel

`generer_rapport_excel()` (openpyxl) produit, selon les options : une feuille **Produits** (statut, valeur du stock), **Clients** (dû, payé, reste), un **Résumé** des mouvements de la période (entrées, sorties, coûts, valeur des ventes, marge brute et taux de marge), puis les feuilles **Entrées de stock** et **Sorties de stock**. Mise en forme : titre et sous-titre, en-tête à la couleur de l'entreprise, lignes alternées, format `#,##0" FCFA"`, ligne de totaux, volets figés, filtres automatiques, largeurs calculées. Les mouvements antérieurs à l'enregistrement des prix unitaires sont valorisés au tarif actuel et signalés « Prix estimé (tarif actuel) ».

## 9.12 Recherche

- **Interface** : normalisation NFD avec suppression des diacritiques et passage en minuscules ; chaque mot saisi doit être présent (ET logique) ; surlignage des correspondances.
- **Serveur** : la recherche dans les mouvements est faite en SQL avec pagination, car l'historique peut compter des millions de lignes.

## 9.13 Contrôle d'intégrité du catalogue

`reconciliation_produits.py` relit le journal des actions sur les produits (ajout, modification, suppression), conserve le dernier événement de chaque produit, et signale les produits dont le dernier événement n'est pas une suppression mais qui n'existent plus dans la table `produits`. Ce diagnostic détecte d'éventuelles pertes de mises à jour.

# 10. Services

## 10.1 Emails

- **Compte d'envoi** fixe de l'éditeur ; SMTP `smtp.gmail.com:587` (STARTTLS), IMAP `imap.gmail.com:993` (SSL). Le mot de passe d'application provient des secrets ; s'il est absent, l'envoi est désactivé proprement.
- **Types** : codes de vérification, alertes de stock, nouveau client, nouveau fournisseur, achat effectué, changement de mot de passe, nouveau produit (email détaillé), rapports Excel programmés. Les emails d'événement sont envoyés en version HTML et texte ; un échec n'annule jamais l'action métier (il est journalisé).
- **Rapports programmés** : un fil d'exécution vérifie **chaque minute** (`_boucle_rapports_automatiques`) si un rapport est dû (`_rapport_est_du`) : fréquence active, heure programmée dépassée, lundi pour l'hebdomadaire, 1er du mois pour le mensuel, et aucun envoi déjà enregistré pour la période (`rapports_dernier_envoi_<fréquence>`). Le rapport couvre la période **terminée** (veille, semaine précédente, mois précédent).
- **Test Internet** : `internet_disponible()` tente une connexion TCP vers le serveur SMTP dans un fil borné à quelques secondes ; le résultat est mémorisé 20 s s'il est positif, 3 s s'il est négatif.
- **Historique** : les 500 derniers envois sont conservés, consultables par adresse.

## 10.2 Intelligence artificielle

- **Fournisseurs** : Google Gemini (par défaut, offre gratuite possible) et Anthropic Claude. Les modèles obsolètes enregistrés sont migrés automatiquement vers le modèle courant.
- **Analyse de marché** (`POST /api/ia/analyse-marche`) : envoi d'un **résumé agrégé** (indicateurs globaux, produits en alerte et en surstock, meilleures ventes sur 90 jours, produits dormants, statistiques par catégorie, meilleurs clients et impayés) ; réponse JSON structurée (résumé, tendances, recommandations avec priorité, actions correctives, risques), mémorisée comme dernière analyse. Limite de 2 200 jetons, délai de 90 s.
- **Assistant** (`POST /api/ia/chat`) : envoi d'un instantané des données (produits, catégories, fournisseurs, clients et impayés, alertes actives) et des 20 derniers messages ; réponse en texte libre, limitée à 900 jetons ; conversations conservées par utilisateur.
- **Langue** : une directive insérée dans l'invite système impose la langue de l'interface (FR ou EN).
- **Erreurs** : clé manquante (400), service injoignable ou réponse invalide (502) avec un message explicite.
- Aucun mot de passe, jeton ni secret n'est transmis aux services d'IA.

## 10.3 Sauvegardes

- `_executer_sauvegarde()` capture la base avec l'**API de sauvegarde native de SQLite** (`db.snapshot_vers()`), cohérente même si une écriture est en cours, puis crée `backups/nyvorastock_backup_AAAAMMJJ_HHMMSS.zip` (compression DEFLATE) contenant la base et les autres fichiers de `data/`.
- Copie optionnelle vers un **dossier externe** ; un échec de cette copie n'invalide pas la sauvegarde principale.
- **Sauvegarde automatique** : un fil d'exécution se réveille **toutes les heures** et lance une sauvegarde si le délai paramétré (24 h par défaut) est écoulé depuis `derniere_sauvegarde_auto`.
- **Restauration** (`POST /api/system/restore`) : obtention de l'exclusivité totale (voir 5.4), remplacement des fichiers, réouverture de la base et réexécution de `init_db()` (migrations, cumuls).
- Aucune rotation automatique : la purge des anciennes sauvegardes est laissée à l'administrateur.

# 11. Réseau, synchronisation et mode hors-ligne

## 11.1 Relais du Poste Client

En mode `client_local`, `synchronisation_hors_ligne_middleware` intercepte chaque requête `/api/...` :

1. Tentative de relais vers le Poste Serveur avec une session HTTP persistante (`requests.Session`, maintien de connexion TCP pour détecter une coupure en quelques secondes, nouvel essai automatique pour les lectures) et un délai `DELAI_PROXY = (2,0 s de connexion ; 15,0 s de lecture)`. Les en-têtes d'identification du poste et de licence sont ajoutés.
2. Si le relais réussit, la réponse du serveur est renvoyée telle quelle. Pour les lectures listées dans `CHEMINS_MIROIR_LECTURE` (produits, catégories, fournisseurs, clients, mouvements), la réponse est recopiée dans la base locale (**miroir**) en arrière-plan.
3. Si le serveur est injoignable : les lectures sont servies depuis la base locale ; les écritures dont le chemin figure dans `PREFIXES_ECRITURE_HORS_LIGNE` (produits, catégories, fournisseurs, mouvements, clients, alertes, quatre documents) sont appliquées localement puis **mises en file d'attente**. La connexion et la déconnexion restent possibles hors-ligne mais ne sont jamais mises en file d'attente.

## 11.2 Miroir local

L'écriture du miroir est différée et effectuée par un unique fil (`ThreadPoolExecutor(max_workers=1)`). Une empreinte du contenu reçu est conservée par chemin : le miroir n'est réécrit que si les données ont changé. Les comptes ne passent pas par ce miroir : la copie locale des comptes utilisée pour la connexion hors-ligne transite exclusivement par `/api/horsligne/comptes-sync`, afin de ne jamais écraser les empreintes de mots de passe.

## 11.3 File d'attente et identifiants provisoires

Chaque écriture hors-ligne est enregistrée dans `sync_outbox` (méthode, chemin, corps, entité, identifiant local, date, statut, **clé d'idempotence**). Les créations reçoivent un identifiant provisoire à partir de **900 000 000** (`ID_LOCAL_BASE`), plage qui ne peut pas entrer en collision avec les identifiants du serveur.

## 11.4 Validation de reconnexion

1. Quand le Poste Serveur redevient joignable et que la file n'est pas vide, le Poste Client dépose une **demande de validation** (`sync_validations`) avec le nom du poste, l'utilisateur, le nombre d'opérations, un résumé et le détail de chaque opération.
2. Les administrateurs du Poste Serveur sont notifiés et acceptent ou rejettent la demande dans Gestion des comptes.
3. Accepté : le Poste Client rejoue sa file. Rejeté : les opérations passent en conflits locaux et ne sont jamais envoyées.
4. Un indicateur persistant (`horsligne_demande_acceptee_a_rejouer`) empêche de déposer une seconde demande si le rejeu est interrompu (redémarrage, nouvelle coupure).

## 11.5 Rejeu

`_executer_synchronisation()` traite les opérations dans l'ordre : reconnexion au serveur si nécessaire, envoi avec l'en-tête `Idempotency-Key` (délai de 8 s), puis :

- succès : remappage d'identifiant pour une création (`sync_id_map`, mise à jour de l'enregistrement local, de ses références et des opérations encore en attente) et retrait de la file ;
- refus du serveur (400, 404, 409, 422) : passage en conflit (`sync_conflits`) avec le message du serveur ;
- erreur serveur ou réseau : arrêt du cycle, nouvel essai au cycle suivant.

## 11.6 Idempotence

Si le serveur a exécuté une écriture mais que sa réponse s'est perdue, le Poste Client renverra la même opération. Pour éviter un doublon, la **première** exécution réussie d'une clé d'idempotence voit sa réponse mémorisée dans `sync_idempotence` ; toute nouvelle requête portant la même clé reçoit cette réponse **sans réexécuter** l'écriture. Les échecs ne sont pas mémorisés (un 401 transitoire doit pouvoir réussir au prochain essai). Le trafic normal de l'interface, qui n'envoie jamais cet en-tête, n'est pas concerné.

## 11.7 Conflits

Un conflit (version de produit dépassée, élément supprimé, données invalides) est présenté à l'utilisateur du Poste Client. **Ignorer** abandonne la modification et recharge immédiatement la version du serveur ; **Réessayer** remet l'opération en file d'attente.

## 11.8 Rafraîchissement en temps réel

- Chaque écriture incrémente `sync_meta.version` par déclencheur. L'interface interroge `GET /api/sync/etat` toutes les **4 secondes** (une seule vérification à la fois) et ne recharge les données que si la version a changé.
- Le widget hors-ligne interroge `/api/horsligne/etat` toutes les **8 secondes** (premier appel après 3 s) ; le bandeau des validations interroge les demandes en attente toutes les 8 secondes.
- Les réponses JSON destinées à un autre ordinateur sont compressées en gzip au-delà de 1 400 octets.

## 11.9 Postes connectés

`app/services/postes.py` tient en mémoire un registre indexé par (type, adresse IP), alimenté par le middleware de suivi : type (serveur, client, navigateur), nom annoncé, nombre de requêtes, première et dernière activité, utilisateurs. Un poste est « en ligne » s'il a été actif dans les 30 dernières secondes. `GET /api/postes` (administrateur) expose ce registre, enrichi de l'état de licence de chaque poste.

# 12. Interface utilisateur

## 12.1 État et rendu

- L'état de l'application est centralisé dans l'objet global `state` (`04-etat-application.js`) : produits, catégories, fournisseurs, clients, mouvements, alertes, configuration, caches.
- La variable globale `route` désigne l'écran courant ; `render()` (`26-rendu.js`) vérifie les droits, met à jour le menu, construit le HTML de l'écran, branche les événements et **restaure le focus et la position du curseur** d'un champ de recherche en cours de saisie.
- `refresh()` recharge les données via `loadAll()` ; les données lourdes (configuration d'entreprise de plusieurs centaines de Ko, journal) ne sont pas rechargées à chaque synchronisation.

## 12.2 Client API

`api()` (`03-api-client.js`) ajoute le jeton, gère les erreurs et centralise les cas particuliers : **401** (session expirée) renvoie à l'écran de connexion, **402** (licence) affiche l'écran de licence, les autres erreurs produisent un message à l'utilisateur. L'adresse du serveur est celle de la page (`location.host`) ; une adresse personnalisée peut être mémorisée dans le navigateur (`gestock_server_host`).

## 12.3 Composants transverses

- **Bouton de chargement automatique** (`09-interface-commune.js`) : tout gestionnaire de clic asynchrone qui renvoie une promesse affiche automatiquement un indicateur de chargement après 200 ms et désactive le bouton jusqu'à la fin du traitement. Les gestionnaires doivent donc être branchés avec `addEventListener` et **renvoyer leur promesse**.
- **Confirmations** : remplacement de `confirm()` par une fenêtre modale qui renvoie une promesse booléenne.
- **Historique virtualisé** : seules les lignes visibles existent dans le DOM ; les pages de 100 mouvements sont chargées au défilement, avec une ancre figée pour éviter les décalages lorsque d'autres postes ajoutent des mouvements.
- **Thème** : attribut `data-theme` sur l'élément racine, bascule animée par l'API View Transitions, choix mémorisé (`gestock_theme`).

## 12.4 Traduction

`32-i18n.js` contient un dictionnaire français → anglais et la fonction `translateString()`. Les textes générés côté serveur avec des valeurs variables (notifications, alertes) sont stockés **dans les deux langues** dès leur création, car ils ne peuvent pas être traduits a posteriori par dictionnaire.

## 12.5 Bibliothèques externes de l'interface

Les exports Excel de l'interface utilisent xlsx-js-style et JSZip, chargés de manière asynchrone depuis le CDN unpkg. Sans Internet, un message invite à utiliser l'export CSV. Les rapports Excel envoyés par email sont, eux, générés côté serveur (openpyxl) et ne dépendent pas d'Internet pour leur production.

# 13. Performances

Des tests de charge ont été menés sur une base de **1 000 000 de mouvements**. Deux causes de dégradation ont été corrigées : le calcul de l'identifiant de mouvement relisait toute la table, et la colonne d'ordre d'affichage n'était pas indexée.

@colonnes: 46,27,27
| Opération (1 million de mouvements) | Avant | Après |
|---|---|---|
| Première page de l'historique | 634 ms | 51 ms |
| Page suivante | — | 2,5 ms |
| Filtre par date | 1 007 ms | 1,5 ms |
| Filtre par catégorie | 716 ms | 4,8 ms |
| Recherche texte | 3,1 à 6,6 s | 0,9 s |
| Tableau de bord | 886 ms | 0,4 ms |
| Rapport de période (30 jours) | 4,2 s | 52 ms |

Le débit d'insertion reste stable (environ 3 000 opérations par seconde) quel que soit le volume. Principes retenus : lectures et écritures ciblées par clé primaire, cumuls tenus par déclencheurs, index sur expression pour les dates, pagination par ancre, virtualisation de l'affichage, compression réseau et sessions HTTP persistantes.

# 14. Qualité et tests

## 14.1 Organisation

- Exécution : `pip install -r requirements.txt -r requirements-dev.txt`, puis `python -m pytest`.
- Isolation : `tests/conftest.py` positionne, **avant tout import** de l'application, un dossier de données temporaire (`NYVORA_DATA_DIR`), le mode `serveur`, un secret de licence de test et un fichier de secrets inexistant. La base réelle n'est jamais touchée. Le test de connexion Internet est remplacé par une réponse positive.
- Les dépendances sont **épinglées** à des versions exactes (`==`) : une mise à jour se fait en changeant un numéro puis en relançant toute la suite.

## 14.2 Couverture

@colonnes: 38,62
| Fichier de test | Domaine couvert |
|---|---|
| `test_documents_pdf.py` | Génération des quatre documents, numérotation, cas limites (textes longs, caractères spéciaux, gros montants) |
| `test_montants.py` | Formatage FCFA et montants en toutes lettres |
| `test_rapports_excel.py` | Structure des classeurs, feuilles, largeurs, bornes de période, couleurs |
| `test_exports.py` | Exports complets ou paginés, filtres, journal, tableau de bord |
| `test_historique_illimite.py` | Pagination, ancre, index, cumuls |
| `test_inscription_type_compte.py` | Inscription par code, type de compte, approbation |
| `test_internet_requis.py` | Refus propre (503) de l'inscription et du mot de passe oublié sans Internet |
| `test_licence_secrets.py` | Absence de secret dans le code, signature, rejet d'un secret inconnu |
| `test_licence_par_poste.py` | Une clé par poste, empreinte, usage simultané, licence du serveur |
| `test_postes_connectes.py` | Registre des postes, types, IP |
| `test_notification_nouveau_produit.py` | Email de nouveau produit |
| `test_interface_web.py` | Service de l'interface, fichiers, ordre des scripts |

Les scripts `test_*.py` situés à la racine du projet sont des bancs d'essai manuels (plusieurs serveurs réels sur différents ports, scénarios de synchronisation) : `python test_reseau_2_postes.py`.

# 15. Construction et déploiement

## 15.1 Préparation du poste de construction

1. Installer Python et les dépendances (`pip install -r requirements.txt`).
2. Créer le secret de licence une seule fois : `python outils_secrets.py init`, puis `python outils_secrets.py set NYVORA_EMAIL_APP_PASSWORD <mot de passe d'application>`. Sauvegarder `data/secrets.env` dans un gestionnaire de mots de passe : sa perte rendrait invérifiables toutes les licences vendues.

## 15.2 Construction

`CONSTRUIRE_EXE_SERVEUR.bat` et `CONSTRUIRE_EXE_CLIENT.bat` :

1. vérifient Python et installent les dépendances ;
2. suppriment l'ancien exécutable (sans toucher aux dossiers `data` et `backups` existants) ;
3. **refusent de construire** si aucun secret de licence n'est configuré (un exécutable sans secret rejetterait toutes les licences) ;
4. lancent PyInstaller en mode `--onefile --windowed` avec l'interface, les ressources et l'icône ;
5. produisent `dist_serveur\NyvoraStock-Serveur.exe` et `dist_client\NyvoraStock-Client.exe`, accompagnés d'un dossier `data` vide.

> [ATTENTION] Ne jamais livrer le contenu du dossier `data` du poste de construction (secrets, base de test), ni `generer_licence.py`, ni `licences_generees.csv`.

## 15.3 Mise à jour chez un client

1. Créer une sauvegarde depuis l'application, puis fermer NyvoraStock sur tous les postes.
2. Remplacer uniquement le fichier `.exe` ; conserver les dossiers `data` et `backups`.
3. Relancer : les migrations de schéma s'appliquent automatiquement au premier démarrage.

# 16. Maintenance

## 16.1 Ajouter une fonctionnalité

1. **Serveur** : ajouter le schéma dans `app/schemas.py`, la logique commune dans `app/core.py` ou un service, puis l'endpoint dans le routeur concerné (avec `require_admin` si nécessaire, `with LOCK, db.transaction():` pour une écriture, et `journaliser()`).
2. **Base** : toute nouvelle colonne passe par une fonction de migration idempotente appelée par `init_db()`.
3. **Hors-ligne** : si l'écriture doit être possible hors-ligne, ajouter son préfixe à `PREFIXES_ECRITURE_HORS_LIGNE` et vérifier le rejeu.
4. **Interface** : ajouter la vue dans le script thématique, la route dans `render()`, l'entrée de menu dans `NAV` (et `ADMIN_ONLY_ROUTES` si réservée), les libellés dans le dictionnaire de traduction.
5. **Tests** : ajouter les cas dans `tests/` et relancer toute la suite.

## 16.2 Diagnostic

- Journal applicatif : logger `nyvora_stock` (niveau WARNING), traces complètes des erreurs 500.
- Journal d'activités dans l'application (administrateur).
- `python reconciliation_produits.py` : contrôle d'intégrité du catalogue.
- `GET /api/health` : santé de l'API ; `GET /api/sync/etat` : version des données.

## 16.3 Rotation du secret de licence

`python outils_secrets.py rotate-licence`, reconstruction des exécutables, remise de nouvelles clés aux clients, puis suppression de `NYVORA_LICENCE_SECRET_PRECEDENT` une fois tous les clients migrés.

# 17. Limites connues et recommandations

@colonnes: 32,68
| Sujet | Recommandation |
|---|---|
| Secrets embarqués dans les exécutables | Signature asymétrique des licences (Ed25519) et envoi des emails par un relais de l'éditeur ; ne plus embarquer `secrets.env` |
| Compte email commun à tous les clients | Compte ou domaine d'envoi professionnel, et option d'un compte SMTP propre à chaque client |
| Réseau local non chiffré | Réseau de confiance obligatoire ; à terme, HTTPS entre les postes |
| Licence PyMuPDF (AGPL) | Pour une distribution commerciale fermée : licence commerciale Artifex, ou remplacement par pypdfium2 (licence permissive) |
| Dépendance au CDN pour les exports Excel de l'interface | Embarquer xlsx-js-style et JSZip dans `assets/` |
| Sauvegardes sans rotation | Purge automatique au-delà d'un nombre de sauvegardes paramétrable |
| Paramètres > Général (nom du magasin, ville, téléphone, seuil d'alerte) conservés uniquement en mémoire, donc perdus à la fermeture | Les enregistrer côté serveur (table clé-valeur), comme les paramètres d'entreprise |
| Sessions en mémoire | Comportement assumé ; à revoir si l'API devait redémarrer souvent |

# Annexe A. Liste des endpoints

Accès : **Public** = sans connexion ; **Connecté** = tout utilisateur authentifié ; **Admin** = administrateur ; **Poste** = appelé par un Poste Client.

@colonnes: 10,50,14,26
| Méthode | Chemin | Accès | Rôle |
|---|---|---|---|
| GET | / | Public | Interface web |
| GET | /api/health | Public | Santé de l'API |
| GET | /api/sync/etat | Connecté | Version des données |
| GET | /api/auth/connexion-internet | Public | Test Internet |
| POST | /api/auth/login | Public | Connexion |
| POST | /api/auth/logout | Connecté | Déconnexion |
| GET | /api/auth/me | Connecté | Utilisateur courant |
| POST | /api/auth/change-password | Connecté | Demande de changement |
| POST | /api/auth/register/envoyer-code | Public | Inscription, étape 1 |
| POST | /api/auth/register/confirmer | Public | Inscription, étape 2 |
| POST | /api/auth/forgot-password/envoyer-code | Public | Mot de passe oublié, étape 1 |
| POST | /api/auth/forgot-password/confirmer | Public | Mot de passe oublié, étape 2 |
| GET | /api/demandes | Admin | Demandes en attente |
| POST | /api/demandes/{id}/approuver | Admin | Approuver |
| POST | /api/demandes/{id}/rejeter | Admin | Rejeter |
| GET, POST | /api/comptes | Admin | Lister, créer |
| PUT, DELETE | /api/comptes/{id} | Admin | Modifier, supprimer |
| GET, POST | /api/produits | Connecté | Lister, créer |
| PUT, DELETE | /api/produits/{id} | Connecté | Modifier, supprimer |
| GET, POST | /api/categories | Connecté | Lister, créer |
| PUT, DELETE | /api/categories/{id} | Connecté | Modifier, supprimer (`force` = avec produits) |
| GET, POST | /api/fournisseurs | Connecté | Lister, créer |
| PUT, DELETE | /api/fournisseurs/{id} | Connecté | Modifier, supprimer |
| GET | /api/fournisseurs/{id}/produits-lies | Connecté | Produits livrés |
| POST | /api/fournisseurs/{id}/produits | Connecté | Ajout au catalogue |
| PUT, DELETE | /api/fournisseurs/{id}/produits/{index} | Connecté | Ligne de catalogue |
| GET, POST | /api/clients | Connecté | Lister, créer |
| PUT, DELETE | /api/clients/{id} | Connecté | Modifier, supprimer |
| POST | /api/clients/{id}/produits | Connecté | Produit pris |
| PUT, DELETE | /api/clients/{id}/produits/{index} | Connecté | Ligne client |
| POST | /api/clients/{id}/paiement | Connecté | Paiement |
| GET, POST | /api/mouvements | Connecté | Historique paginé, création |
| GET | /api/mouvements/export | Connecté | Export complet |
| GET | /api/rapports/periode | Connecté | Rapport de période |
| GET | /api/alertes | Connecté | Alertes |
| POST | /api/alertes/{id}/resolve | Connecté | Clôturer une alerte |
| GET | /api/dashboard | Connecté | Indicateurs |
| POST | /api/documents/proforma, /bordereau, /facture-achat, /garantie | Connecté | Génération PDF |
| GET | /api/config/entreprise | Connecté | Lecture |
| PUT | /api/config/entreprise | Admin | Écriture |
| GET | /api/config/colonnes-documents | Connecté | Lecture |
| PUT | /api/config/colonnes-documents | Admin | Écriture |
| GET | /api/documents/mise-en-page | Connecté | Lecture |
| PUT | /api/documents/mise-en-page | Admin | Écriture |
| POST | /api/documents/mise-en-page/apercu | Admin | PDF d'exemple |
| POST | /api/config/entete-fichier/apercu | Admin | Import du PDF d'en-tête |
| PUT | /api/config/entete-fichier | Admin | Découpe et enregistrement |
| GET, PUT | /api/email/settings | Admin | Paramètres email |
| POST | /api/email/test-connection | Admin | Test SMTP/IMAP |
| GET | /api/email/historique | Admin | Historique par adresse |
| POST | /api/email/send | Admin | Envoi manuel |
| POST | /api/email/notification-produit/test | Admin | Exemple de notification |
| POST | /api/email/rapports-programmes/test | Admin | Rapport immédiat |
| GET | /api/email/inbox, /api/email/inbox/{uid} | Admin | Boîte de réception |
| DELETE | /api/email/inbox/{uid} | Admin | Supprimer un message |
| GET, PUT | /api/ia/settings | Admin | Paramètres IA |
| GET | /api/ia/derniere-analyse | Connecté | Dernière analyse |
| POST | /api/ia/analyse-marche | Connecté | Nouvelle analyse |
| POST | /api/ia/chat | Connecté | Assistant |
| GET | /api/ia/conversations | Connecté | Conversations |
| GET, PUT, DELETE | /api/ia/conversations/{id} | Connecté | Lire, renommer, supprimer |
| GET | /api/notifications | Connecté | Liste |
| GET | /api/notifications/unread-count | Connecté | Nombre non lues |
| POST | /api/notifications/{id}/lire, /tout-lire | Connecté | Marquer lu |
| DELETE | /api/notifications, /api/notifications/{id} | Connecté | Supprimer |
| GET | /api/journal | Admin | Journal d'activités |
| GET | /api/postes | Admin | Postes connectés |
| GET | /api/licence/etat, /api/licence/empreinte | Public | État, empreinte |
| POST | /api/licence/activer | Public | Activer une clé |
| POST | /api/licence/postes/activer | Poste | Enregistrer la clé d'un poste |
| GET | /api/licence/postes, /api/licence/historique | Admin | Registre, historique |
| GET | /api/horsligne/etat | Connecté | État de synchronisation |
| POST | /api/horsligne/forcer | Connecté | Forcer une synchronisation |
| GET | /api/horsligne/comptes-sync | Admin | Comptes pour la connexion hors-ligne |
| POST | /api/horsligne/demandes-validation | Poste | Déposer une demande |
| GET | /api/horsligne/demandes-validation/{id} | Poste | Statut d'une demande |
| GET | /api/horsligne/demandes-validation | Admin | Demandes à valider |
| POST | /api/horsligne/demandes-validation/{id}/accepter, /rejeter | Admin | Décision |
| GET | /api/horsligne/conflits | Admin | Conflits |
| POST | /api/horsligne/conflits/{id}/ignorer, /reessayer | Admin | Traitement d'un conflit |
| POST | /api/system/backup | Admin | Sauvegarde immédiate |
| GET | /api/system/backups | Admin | Liste des sauvegardes |
| GET, POST | /api/system/backup-parametres | Admin | Sauvegarde automatique |
| POST | /api/system/restore | Admin | Restauration |

# Annexe B. Codes de réponse particuliers

@colonnes: 14,34,52
| Code | Identifiant | Signification |
|---|---|---|
| 400 | — | Données invalides ou règle métier non respectée (message en français) |
| 401 | — | Jeton absent, invalide ou expiré |
| 402 | `LICENCE_INVALIDE` | Licence absente ou expirée sur ce poste |
| 402 | `LICENCE_SERVEUR_INVALIDE` | Licence du Poste Serveur absente ou expirée (vue d'un Poste Client) |
| 402 | `LICENCE_POSTE_NAVIGATEUR` | Accès depuis un navigateur d'un autre ordinateur |
| 402 | `LICENCE_POSTE_DEJA_UTILISEE` | Clé utilisée au même moment par un autre poste |
| 403 | — | Action réservée aux administrateurs |
| 409 | — | Verrou optimiste : produit modifié entre-temps |
| 413 | — | Requête de plus de 25 Mo |
| 429 | — | Trop de tentatives (5 en 15 min, blocage de 5 min) |
| 502 | — | Service externe (IA) injoignable ou réponse invalide |
| 503 | `INTERNET_INDISPONIBLE` | Envoi d'email impossible faute d'Internet |
