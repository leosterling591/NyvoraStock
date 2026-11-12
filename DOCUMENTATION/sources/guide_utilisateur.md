@titre: Guide d'utilisation
@sous_titre: Installer, configurer et utiliser NyvoraStock au quotidien
@version: 1.0
@date: Octobre 2026
@reference: NYV-GU-2026-01
@diffusion: Clients et utilisateurs de NyvoraStock
@entete: NyvoraStock — Guide d'utilisation
@pied: © 2026 NyvoraStock — Tous droits réservés
@bandeau: Logiciel de gestion de stock pensé pour les entreprises d'Afrique centrale
@avertissement: Les captures d'écran de ce guide ont été réalisées avec des données de démonstration. Les noms, montants et numéros qui y figurent sont fictifs.

@sommaire

# 1. Présentation de NyvoraStock

## 1.1 À qui s'adresse ce guide

Ce guide s'adresse à toutes les personnes qui utilisent NyvoraStock dans l'entreprise : le **responsable** qui installe le logiciel et le configure (rôle Administrateur), et les **employés** qui enregistrent chaque jour les entrées, les sorties, les ventes et les paiements des clients (rôle Opérateur).

Il décrit l'installation, le premier démarrage, chaque écran de l'application et les bonnes pratiques à suivre. Les chapitres 1 à 13 concernent tous les utilisateurs ; les chapitres 14 à 16 sont réservés aux administrateurs.

## 1.2 Ce que fait NyvoraStock

NyvoraStock est un logiciel de gestion de stock installé sur les ordinateurs de l'entreprise. Les données restent **chez vous**, sur le Poste Serveur : elles ne sont pas hébergées sur Internet.

- **Catalogue** : produits, catégories et fournisseurs, avec prix d'achat, prix de vente et seuils de stock.
- **Mouvements de stock** : entrées (achats, réceptions) et sorties (ventes, pertes, casse, consommation interne, produits expirés), avec un historique illimité.
- **Alertes automatiques** : rupture, stock critique, stock faible et surstockage, avec des propositions de réapprovisionnement.
- **Clients et créances** : produits pris par chaque client, paiements partiels, reste à encaisser.
- **Documents commerciaux** en PDF : facture proforma, facture d'achat, bordereau de livraison et certificat de garantie, avec TVA (19,25 % par défaut), RCCM, NIU et montant en toutes lettres.
- **Rapports et exports** : rapports de stock, hebdomadaires, mensuels et annuels, exports Excel et CSV, rapports envoyés automatiquement par email.
- **Assistant IA** : analyse du marché et assistant conversationnel qui répond à vos questions sur votre stock.
- **Travail en réseau** : plusieurs ordinateurs travaillent sur les mêmes données, avec un mode hors-ligne en cas de coupure du réseau.
- **Sécurité** : comptes protégés par mot de passe, deux rôles, journal d'activités, sauvegardes automatiques et licence par ordinateur.

## 1.3 Les deux rôles : Administrateur et Opérateur

Chaque utilisateur possède un compte personnel avec l'un des deux rôles suivants. Le menu de l'application n'affiche que les écrans autorisés pour le rôle de l'utilisateur connecté.

@colonnes: 46,27,27
| Écran ou fonction | Opérateur | Administrateur |
|---|---|---|
| Tableau de bord, recherche rapide, alertes | Oui | Oui |
| Produits, catégories, fournisseurs | Oui | Oui |
| Entrées et sorties de stock | Oui | Oui |
| Clients, paiements, historique des achats | Oui | Oui |
| Prévisions de réapprovisionnement, assistant IA | Oui | Oui |
| Documents commerciaux | Oui | Oui |
| Rapports et exports Excel / CSV | Oui | Oui |
| Statistiques | Non | Oui |
| Journal d'activités | Non | Oui |
| Sauvegardes et restauration | Non | Oui |
| Paramètres (entreprise, email, IA, licence…) | Non | Oui |
| Gestion des comptes et validation des demandes | Non | Oui |

> [NOTE] Le contrôle des droits est fait à la fois par l'interface et par le serveur : un opérateur ne peut pas accéder à un écran d'administration, même en tentant de forcer l'adresse de la page.

## 1.4 Conventions utilisées dans ce guide

- Les libellés affichés à l'écran sont écrits en **gras** : par exemple, cliquez sur **Enregistrer**.
- Un chemin de menu s'écrit avec le signe « > » : **Paramètres > Licence**.
- Les montants sont exprimés en francs CFA (FCFA).
- Les encadrés signalent une information utile :

> [NOTE] information complémentaire.
> [ASTUCE] conseil pour gagner du temps.
> [ATTENTION] point de vigilance : une erreur peut avoir des conséquences.
> [IMPORTANT] règle à respecter impérativement.

# 2. Installation et premier démarrage

## 2.1 Configuration requise

@colonnes: 30,70
| Élément | Recommandation |
|---|---|
| Système | Windows 10 ou Windows 11, 64 bits |
| Composant Windows | Microsoft Edge WebView2 (déjà présent sur Windows 11 et sur Windows 10 à jour) |
| Mémoire | 4 Go de RAM minimum, 8 Go conseillés pour le Poste Serveur |
| Espace disque | 500 Mo libres, plus l'espace des sauvegardes |
| Écran | 1366 × 768 minimum ; 1920 × 1080 conseillé |
| Réseau (version multiposte) | Tous les ordinateurs sur le même réseau local (Wi-Fi ou câble) |
| Internet | Facultatif pour le travail quotidien ; nécessaire pour les emails, la création de compte, le mot de passe oublié, l'assistant IA et les téléchargements au format Excel |

## 2.2 Comment fonctionne la version réseau

NyvoraStock peut être utilisé sur un seul ordinateur ou sur plusieurs ordinateurs reliés au même réseau local.

- Le **Poste Serveur** est l'ordinateur qui conserve la base de données de l'entreprise. Il doit rester **allumé** pendant que les autres postes travaillent.
- Les **Postes Client** sont les autres ordinateurs. Ils se connectent au Poste Serveur par son adresse IP et affichent les mêmes données en temps réel. Ils conservent une copie locale qui leur permet de continuer à travailler en cas de coupure du réseau (voir le chapitre 16).

> [IMPORTANT] Chaque ordinateur (le Poste Serveur et chaque Poste Client) doit avoir **sa propre clé de licence**. Une même clé ne peut pas être utilisée sur deux ordinateurs.

## 2.3 Installer le Poste Serveur

1. Copiez le dossier **NyvoraStock Serveur** fourni (il contient le fichier **NyvoraStock-Serveur.exe** et un dossier **data**) sur l'ordinateur qui jouera le rôle de serveur, par exemple dans **Documents**. Ne le placez pas dans un dossier temporaire.
2. Créez un raccourci de **NyvoraStock-Serveur.exe** sur le Bureau (clic droit > **Envoyer vers** > **Bureau**).
3. Double-cliquez sur l'application. Au premier lancement, Windows peut demander d'autoriser l'accès au réseau : cochez **Réseaux privés** puis cliquez sur **Autoriser l'accès**. Sans cette autorisation, les Postes Client ne pourront pas se connecter.
4. Une fenêtre indique l'**adresse à saisir sur chaque Poste Client** (par exemple 192.168.1.10). Notez-la : elle est aussi enregistrée dans le fichier **ADRESSE_DU_SERVEUR.txt**, à côté de l'application.
5. L'application s'ouvre et affiche l'écran d'activation de la licence (voir 2.5).

> [ATTENTION] Le dossier **data** contient toutes les données de l'entreprise. Ne le supprimez pas, ne le déplacez pas pendant que l'application est ouverte, et sauvegardez-le régulièrement (voir 15.5).

> [ASTUCE] Si l'adresse IP du Poste Serveur change (changement de réseau Wi-Fi, redémarrage du routeur), relancez le Poste Serveur et consultez à nouveau **ADRESSE_DU_SERVEUR.txt**. Pour éviter ce changement, demandez à votre technicien de réserver une adresse IP fixe au Poste Serveur dans le routeur.

## 2.4 Installer un Poste Client

1. Copiez le dossier **NyvoraStock Client** (fichier **NyvoraStock-Client.exe**) sur l'ordinateur de l'employé, puis créez un raccourci sur le Bureau.
2. Vérifiez que le Poste Serveur est allumé et que NyvoraStock y est ouvert.
3. Lancez **NyvoraStock-Client.exe**. Au premier lancement, la fenêtre **Connexion au serveur** demande l'**adresse IP du Poste Serveur** : saisissez l'adresse notée à l'étape 2.3 (par exemple 192.168.1.10). Le port 8000 est ajouté automatiquement.
4. L'adresse est mémorisée : elle ne sera plus demandée aux lancements suivants.
5. Activez la licence de ce poste (voir 2.5) puis connectez-vous.

> [NOTE] Si le Poste Serveur n'est pas joignable au démarrage, NyvoraStock propose de **continuer en mode hors-ligne** sur la copie locale des données. Cliquez sur **Non** pour saisir une autre adresse.

## 2.5 Activer la licence

Au premier lancement, NyvoraStock affiche l'écran **Entrez votre clé de licence** (ou **Activez la licence de cet ordinateur** sur un Poste Client). Aucune fonction n'est accessible tant qu'une licence valide n'est pas activée.

![Écran d'activation de la licence](captures/02-activation-licence.jpg){14}

1. Repérez l'**empreinte de cet ordinateur**, affichée en bas de l'écran (format XXXX-XXXX, par exemple 5612-1D35). Cliquez sur **Copier**.
2. Transmettez cette empreinte à NyvoraStock ou à votre revendeur, avec le nom de l'entreprise et la durée souhaitée. La clé fournie sera **liée à cet ordinateur**.
3. Saisissez la clé reçue dans le champ prévu. Le préfixe **NYVR-** et les tirets sont ajoutés automatiquement ; la clé complète a la forme NYVR-XXXX-XXXX-XXXX-XXXX-XXXX-XXXX-XXXX-X.
4. Cliquez sur **Activer**. Le message **Licence activée avec succès** indique le nombre de jours restants, ou **Licence illimitée activée avec succès**.

Les règles de la licence sont les suivantes :

- la durée commence le jour de l'**activation**, et non le jour de l'achat ;
- une clé ne peut être activée **qu'une seule fois** : pour renouveler, il faut une **nouvelle clé** ;
- sept jours avant l'expiration, un bandeau **Votre licence NyvoraStock expire dans X jours** s'affiche en haut de l'écran ;
- à l'expiration, l'application se bloque et l'écran d'activation réapparaît ; **vos données sont conservées** et redeviennent accessibles dès l'activation d'une nouvelle clé ;
- si la licence du **Poste Serveur** expire, tous les postes du réseau sont suspendus jusqu'à son renouvellement, qui se fait sur le Poste Serveur dans **Paramètres > Licence**.

> [ATTENTION] Si le dossier **data** d'un ordinateur est supprimé ou si NyvoraStock est réinstallé, l'empreinte de l'ordinateur change et une nouvelle clé est nécessaire. Conservez donc soigneusement le dossier **data**.

## 2.6 Première connexion et sécurisation

À la toute première ouverture, NyvoraStock crée un compte administrateur par défaut :

@colonnes: 30,70
| Champ | Valeur |
|---|---|
| Identifiant | admin |
| Mot de passe | admin123 |

> [IMPORTANT] Changez ce mot de passe **dès la première connexion** : menu utilisateur (en haut à droite) > **Changer mon mot de passe** (voir 3.5). Créez ensuite un compte personnel pour chaque employé (voir 15.1) : ne partagez jamais un même compte entre plusieurs personnes, sinon le journal d'activités ne permet plus de savoir qui a fait quoi.

Ensuite, l'administrateur complète la configuration initiale :

1. **Paramètres > Entreprise & documents** : nom légal, adresse, RCCM, NIU, taux de TVA, logo et signataire des documents (voir 14.3).
2. **Gestion des catégories**, puis **Gestion des fournisseurs** : créez la structure de votre catalogue (voir chapitre 6).
3. **Gestion des produits** : saisissez vos produits avec leur stock initial, leurs prix et leurs seuils minimum et maximum.
4. **Sauvegardes** : activez la sauvegarde automatique (voir 15.5).
5. Si vous le souhaitez : **Paramètres > Centre Email** (rapports automatiques) et **Paramètres > Intelligence artificielle** (assistant IA).

# 3. Se connecter et gérer son accès

## 3.1 Écran de démarrage

Au lancement, un écran de démarrage s'affiche quelques secondes pendant que le logiciel se prépare. L'application s'ouvre ensuite en plein écran sur l'écran de connexion.

![Écran de démarrage](captures/01-demarrage.jpg){13}

> [NOTE] Si vous double-cliquez plusieurs fois sur l'icône, une seule fenêtre s'ouvre : NyvoraStock signale qu'il est déjà ouvert au lieu de lancer une seconde copie.

## 3.2 Se connecter et se déconnecter

![Écran de connexion](captures/03-connexion.jpg){13}

1. Saisissez votre **Identifiant** et votre **Mot de passe**.
2. Cliquez sur **Se connecter** (ou appuyez sur Entrée).

Pour vous déconnecter, ouvrez le menu utilisateur en haut à droite et cliquez sur **Déconnexion**, ou cliquez sur **Déconnexion** en bas du menu latéral.

- Une session reste ouverte **12 heures** au maximum ; au-delà, l'application demande de se reconnecter.
- Après **5 essais de mot de passe incorrects en 15 minutes**, les nouvelles tentatives sont bloquées pendant **5 minutes**. Ce délai protège les comptes contre les tentatives d'intrusion.
- Chaque tentative de connexion échouée génère une notification, pour détecter un éventuel accès non autorisé.

## 3.3 Créer un compte

Un employé peut demander lui-même la création de son compte depuis l'écran de connexion. La demande doit être **validée par un administrateur** avant que le compte puisse être utilisé.

![Formulaire de création de compte](captures/04-creer-compte.jpg){8}

1. Sur l'écran de connexion, cliquez sur **Créer un compte**. NyvoraStock vérifie d'abord la connexion Internet (voir 3.6).
2. Renseignez l'**Identifiant** (3 caractères minimum), l'**Adresse email**, le **Type de compte** (**Opérateur** ou **Administrateur**), puis le **Mot de passe** et sa confirmation.
3. Cliquez sur **Recevoir le code par email**.
4. Saisissez le **code à 6 chiffres** reçu par email. Il est valable **10 minutes** et peut être saisi 5 fois au maximum.
5. Cliquez sur **Valider le code**. L'écran **Demande envoyée** confirme que la demande est transmise aux administrateurs.

Règles applicables aux mots de passe : **8 caractères au minimum**, et les mots de passe trop courants (par exemple 12345678, password, admin123) sont refusés.

## 3.4 Mot de passe oublié

![Mot de passe oublié](captures/05-mot-de-passe-oublie.jpg){8}

1. Sur l'écran de connexion, cliquez sur **Mot de passe oublié ?**.
2. Saisissez votre **Identifiant** et l'**Adresse email** associée à votre compte, puis cliquez sur **Recevoir le code par email**.
3. Saisissez le code reçu, choisissez un **nouveau mot de passe**, confirmez-le, puis cliquez sur **Valider**.
4. Le nouveau mot de passe devient actif après **validation par un administrateur**. S'il n'existe aucun autre administrateur, il est appliqué immédiatement.

> [NOTE] Pour des raisons de sécurité, le message affiché est le même que l'identifiant existe ou non : NyvoraStock ne révèle pas quels comptes existent.

## 3.5 Changer son mot de passe

![Changement de mot de passe](captures/64-changer-mot-de-passe.jpg){9}

1. Cliquez sur votre nom en haut à droite, puis sur **Changer mon mot de passe**.
2. Saisissez le **Mot de passe actuel**, le **Nouveau mot de passe** et sa confirmation.
3. Cliquez sur **Envoyer la demande**. Le nouveau mot de passe est actif après validation par un administrateur, ou immédiatement si vous êtes le seul administrateur.

## 3.6 Connexion Internet requise

La création de compte et la réinitialisation du mot de passe envoient un code par email : elles nécessitent une connexion Internet sur le Poste Serveur. Si Internet n'est pas disponible, l'écran **Connexion Internet requise** s'affiche avec la cause probable :

- **Cet ordinateur n'est connecté à aucun réseau** : vérifiez le Wi-Fi ou le câble réseau ;
- **Aucun accès à Internet détecté** : le réseau fonctionne mais n'a pas accès à Internet ;
- **Poste Serveur NyvoraStock injoignable** : vérifiez que le Poste Serveur est allumé et que NyvoraStock y est ouvert.

La vérification est relancée automatiquement toutes les 8 secondes ; vous pouvez aussi cliquer sur **Réessayer**. Le formulaire se rouvre tout seul dès que la connexion est rétablie, sans perdre ce que vous aviez saisi.

# 4. Prise en main de l'interface

## 4.1 Organisation de l'écran

L'écran de NyvoraStock comporte trois zones :

- le **menu latéral**, à gauche, qui donne accès à tous les écrans ;
- la **barre supérieure**, en haut, qui regroupe la langue, le thème, la recherche, les notifications et le menu utilisateur ;
- la **zone de travail**, au centre, qui affiche l'écran sélectionné.

## 4.2 La barre supérieure

@colonnes: 28,72
| Élément | Rôle |
|---|---|
| Sélecteur de langue | Affiche l'application en **Français** ou en **English**, instantanément |
| Interrupteur clair / sombre | Bascule entre le thème clair et le thème sombre ; le choix est mémorisé sur l'ordinateur |
| Loupe | Ouvre la **Recherche rapide** (raccourci clavier **Ctrl + K**) |
| Cloche | Affiche les notifications ; la pastille rouge indique le nombre de notifications non lues |
| Menu utilisateur | Affiche votre identifiant et votre rôle, **Changer mon mot de passe** et **Déconnexion** |

![Notifications : la cloche affiche les derniers événements](captures/12-notifications.jpg){15}

Les notifications signalent automatiquement les événements importants : ruptures et stocks faibles, achats et ventes (« Grosse vente réalisée » à partir de 100 000 FCFA), nouveaux produits, connexions et tentatives échouées, demandes d'inscription, sauvegardes, synchronisations à valider… Cliquez sur une notification pour ouvrir l'élément concerné. Les boutons **Tout marquer lu** et **Tout effacer** permettent de faire le ménage.

## 4.3 Le menu latéral

@colonnes: 32,52,16
| Entrée du menu | Contenu | Accès |
|---|---|---|
| Tableau de bord | Vue d'ensemble de l'activité | Tous |
| Clients | Liste des clients, Ajouter un client, Historique des achats | Tous |
| Gestion des produits | Catalogue des produits | Tous |
| Gestion des catégories | Familles de produits | Tous |
| Gestion des fournisseurs | Fournisseurs et leur catalogue | Tous |
| Entrée de stock | Réceptions de marchandises | Tous |
| Sortie de stock | Ventes, pertes, casse, consommation | Tous |
| Recherche rapide | Recherche dans toute l'application | Tous |
| Alertes | Alertes de stock actives et résolues | Tous |
| Prévisions de réappro. | Produits à commander et analyse IA | Tous |
| Assistant IA | Discussion avec l'intelligence artificielle | Tous |
| Statistiques | Indicateurs et classements | Admin |
| Rapports | Rapports PDF et Excel | Tous |
| Export CSV | Export des données en Excel ou CSV | Tous |
| Journal d'activités | Historique de toutes les actions | Admin |
| Sauvegardes | Sauvegarde et restauration | Admin |
| Paramètres | Configuration de l'application | Admin |
| Documents commerciaux | Factures, bordereaux, garanties | Tous |
| Gestion des comptes | Utilisateurs, demandes, postes connectés | Admin |

## 4.4 Fonctions communes à tous les écrans

- **Recherche dans les listes** : chaque liste possède un champ de recherche. La recherche ignore les majuscules et les accents, et tous les mots saisis doivent être présents. Appuyez sur **Entrée** ou cliquez sur la loupe à droite du champ pour faire défiler la liste jusqu'au premier résultat, qui est surligné.
- **Sélection multiple** : sur les listes de produits, de catégories, de fournisseurs et de clients, cochez plusieurs lignes (ou la case de l'en-tête pour tout sélectionner) puis cliquez sur **Supprimer la sélection**.
- **Confirmations** : toute suppression demande une confirmation dans une fenêtre dédiée. La touche Échap ou un clic à l'extérieur annule l'opération.
- **Messages** : un message bref s'affiche en bas de l'écran pour confirmer une action ou signaler une erreur.
- **Boutons en cours** : pendant un traitement, le bouton cliqué affiche un indicateur de chargement et ne peut pas être cliqué une seconde fois.
- **Formats** : les montants s'affichent avec des espaces entre les milliers (par exemple 1 500 000 FCFA) et les dates au format JJ/MM/AAAA HH:MM:SS.
- **Temps réel** : les écrans se mettent à jour automatiquement (toutes les 4 secondes environ) lorsqu'un autre poste modifie les données.

## 4.5 Mode sombre

L'interrupteur de la barre supérieure, ou **Paramètres > Apparence**, permet de passer en thème sombre, plus reposant pour les yeux en faible luminosité.

![Tableau de bord en mode sombre](captures/11-tableau-de-bord-sombre.jpg)

# 5. Tableau de bord

Le tableau de bord est le premier écran affiché après la connexion. Il résume l'état du stock et de l'activité.

![Tableau de bord](captures/10-tableau-de-bord.jpg)

@colonnes: 32,68
| Zone | Contenu |
|---|---|
| Indicateurs | **Produits en stock**, **Fournisseurs**, **Valeur du stock** (au prix d'achat) et **Clients enregistrés** |
| Aujourd'hui | **Ventes potentielles (sorties)** valorisées au prix de vente, **Mouvements enregistrés** et **Alertes actives** |
| Valorisation du stock | **Valeur au prix d'achat**, **Valeur au prix de vente** et **Bénéfice potentiel** (différence entre les deux) |
| Répartition des produits par catégorie | Graphique circulaire ; cliquez sur une part ou sur une catégorie de la légende pour afficher ses produits. Au-delà de 20 catégories, les plus petites sont regroupées dans **Autres** ; **Voir toutes les catégories** ouvre la liste complète |
| Alerte stock | Les produits dont le stock est au niveau du seuil minimum ou en dessous |
| Prévisions de réapprovisionnement | Les produits à commander et la quantité recommandée |

# 6. Gérer le catalogue

Le catalogue se construit dans cet ordre : d'abord les **catégories**, puis les **fournisseurs**, puis les **produits**, qui sont rattachés à une catégorie et à un fournisseur.

## 6.1 Catégories

Les catégories regroupent les produits par famille (par exemple Informatique, Consommables, Bureautique).

![Gestion des catégories](captures/21-categories.jpg)

1. Cliquez sur **Nouvelle catégorie**.
2. Saisissez le **Nom** (obligatoire et unique) et, si besoin, une **Description**.
3. Cliquez sur **Enregistrer**.

La liste affiche le nombre de produits de chaque catégorie. Les icônes en fin de ligne permettent de modifier ou de supprimer une catégorie.

> [ATTENTION] Si une catégorie contient encore des produits, NyvoraStock affiche leur nombre et leur nom et demande une confirmation : en confirmant, **la catégorie et tous ses produits sont supprimés**. Pour conserver les produits, modifiez d'abord leur catégorie.

## 6.2 Fournisseurs

![Gestion des fournisseurs](captures/22-fournisseurs.jpg)

1. Cliquez sur **Nouveau fournisseur**.
2. Renseignez le **Nom** (obligatoire), le **Téléphone**, l'**Email**, la **Ville** et l'**Adresse**.
3. Cliquez sur **Enregistrer**.

La colonne **Produits livrés** indique le nombre de produits du catalogue rattachés à ce fournisseur.

### Catalogue d'un fournisseur

Le bouton **Catalogue** d'un fournisseur ouvre sa fiche. Elle présente deux listes :

- **Produits livrés à l'entreprise** : les produits de la Gestion des produits dont ce fournisseur est le fournisseur habituel (liste mise à jour automatiquement) ;
- le **catalogue** proprement dit : les produits que ce fournisseur peut fournir, avec la quantité et le prix par unité négociés. La valeur totale est calculée automatiquement.

![Catalogue d'un fournisseur](captures/61-catalogue-fournisseur.jpg){8.5}

Pour compléter le catalogue, choisissez le **Produit**, la **Quantité fournie** et le **Prix par unité (FCFA)**, puis cliquez sur **Ajouter au catalogue**. Chaque ligne peut ensuite être modifiée ou supprimée.

## 6.3 Produits

![Gestion des produits](captures/20-produits.jpg)

La liste des produits affiche pour chaque article : sa catégorie, son fournisseur, le stock avec une jauge colorée et le seuil minimum, le prix d'achat, le prix de vente, la valeur du stock au prix d'achat et le **statut**. Le champ de recherche porte sur le nom, la catégorie et le fournisseur ; la liste déroulante **Toutes catégories** filtre par catégorie.

### Ajouter ou modifier un produit

![Formulaire Nouveau produit](captures/60-modale-produit.jpg){9.5}

1. Cliquez sur **Nouveau produit** (ou sur l'icône de modification d'une ligne existante).
2. Renseignez les champs du formulaire :

@colonnes: 30,70
| Champ | Description |
|---|---|
| Nom du produit | Obligatoire. Deux produits ne peuvent pas porter le même nom (majuscules, accents et espaces ne sont pas pris en compte) |
| Catégorie / Fournisseur | Choisis dans les listes créées aux étapes précédentes |
| Quantité en stock | Stock actuel (nombre entier positif ou nul) |
| Prix d'achat / Prix de vente (FCFA) | Prix unitaires ; ils servent à valoriser le stock, les ventes et les marges |
| Quantité min. (seuil alerte) | En dessous de ce niveau, le produit passe en alerte (5 par défaut) |
| Quantité max. | Au-delà, le produit est en surstockage (50 par défaut) |

3. Cliquez sur **Enregistrer**.

NyvoraStock contrôle la cohérence des informations saisies :

- un **prix de vente inférieur au prix d'achat** déclenche un avertissement indiquant la perte par unité ; vous pouvez confirmer si c'est volontaire (promotion, déstockage) ;
- une **quantité supérieure au stock maximum** est signalée comme un surstockage ; vous pouvez confirmer si c'est volontaire (achat groupé) ;
- un **seuil minimum supérieur au seuil maximum** est refusé.

> [NOTE] Si deux personnes modifient le même produit en même temps, la seconde modification est refusée avec un message invitant à recharger la fiche : aucune modification n'est écrasée sans que vous le sachiez.

> [ATTENTION] La suppression d'un produit est définitive. Ses alertes actives sont automatiquement clôturées. L'historique de ses mouvements reste consultable.

## 6.4 Comprendre les statuts de stock

Le statut de chaque produit est recalculé automatiquement après chaque modification ou mouvement de stock :

@colonnes: 24,40,36
| Statut | Condition | Conséquence |
|---|---|---|
| Rupture | Quantité égale à 0 | Alerte rouge, notification et email (si activé) |
| Stock critique | Quantité inférieure ou égale à la moitié du seuil minimum | Alerte rouge, notification et email (si activé) |
| Stock faible | Quantité inférieure ou égale au seuil minimum | Alerte orange et notification |
| Surstockage | Quantité supérieure ou égale au seuil maximum | Alerte bleue et notification |
| Normal | Entre le seuil minimum et le seuil maximum | Les alertes actives du produit sont clôturées automatiquement |

> [ASTUCE] Choisissez le seuil minimum en fonction du délai de livraison de votre fournisseur : il doit couvrir les ventes réalisées pendant ce délai. Le seuil maximum dépend de la place disponible et de la trésorerie à immobiliser.

# 7. Mouvements de stock

Le stock ne doit évoluer qu'au travers des mouvements : chaque **entrée** l'augmente, chaque **sortie** le diminue. Chaque mouvement enregistre la date et l'heure, l'utilisateur, le produit, la quantité, les prix unitaires du moment et le tiers (fournisseur ou client).

## 7.1 Entrée de stock

Utilisez l'**Entrée de stock** à chaque réception de marchandises : achat auprès d'un fournisseur, retour client, transfert.

![Entrée de stock](captures/23-entree-stock.jpg)

1. Dans le panneau **Nouveau mouvement**, recherchez le produit (champ **Rechercher un produit**), filtrez éventuellement par **Catégorie**, puis choisissez le **Produit** dans la liste. Le stock actuel est affiché à côté du nom.
2. Saisissez la **Quantité** reçue.
3. Saisissez le **Coût total (FCFA)** de la réception. S'il est laissé vide, l'entrée est valorisée au prix d'achat du produit multiplié par la quantité.
4. Vérifiez le **Fournisseur** (proposé automatiquement d'après la fiche produit, modifiable).
5. Cliquez sur **Enregistrer l'entrée**.

Pendant la saisie, un indicateur affiche le stock actuel et le stock maximum. Si l'entrée provoque un **surstockage**, NyvoraStock l'indique avec la marge restante et demande une confirmation.

Chaque entrée crée une notification **Achat effectué** et peut déclencher un email (voir 14.4).

## 7.2 Sortie de stock

Utilisez la **Sortie de stock** pour toute marchandise qui quitte le stock.

![Sortie de stock](captures/24-sortie-stock.jpg)

1. Choisissez le **Produit** (avec la recherche et le filtre de catégorie si besoin).
2. Saisissez la **Quantité**.
3. Choisissez le **Motif** : **Vente**, **Perte**, **Casse**, **Consommation interne** ou **Expiration**.
4. Indiquez le **Client** ou le destinataire (facultatif).
5. Cliquez sur **Enregistrer la sortie**.

Une sortie ne peut pas dépasser le stock disponible : dans ce cas, le message **Quantité en sortie supérieure au stock disponible** s'affiche et rien n'est enregistré.

## 7.3 Historique des mouvements

La partie droite des écrans d'entrée et de sortie affiche l'**historique** correspondant, sans limite de durée :

- les lignes se chargent au fur et à mesure du défilement, même avec des centaines de milliers de mouvements ;
- les filtres permettent de rechercher un produit, de choisir une catégorie ou une date ;
- une pastille **nouveau(x) mouvement(s)** signale les mouvements enregistrés entre-temps par d'autres postes ;
- le bouton **Haut de la page** ramène au début de la liste.

## 7.4 Corriger une erreur

> [IMPORTANT] Un mouvement enregistré ne peut être **ni modifié ni supprimé** : c'est ce qui garantit la fiabilité de l'historique. Pour corriger une erreur, enregistrez un **mouvement inverse** : par exemple, une sortie de 5 unités avec le motif adapté pour annuler une entrée de 5 unités saisie par erreur.

Pour un inventaire physique, comparez le stock compté au stock affiché, puis enregistrez l'écart par une entrée (excédent) ou une sortie avec le motif **Perte** (manquant). Évitez de modifier directement la quantité dans la fiche produit : cette correction apparaît dans le journal d'activités, mais pas dans l'historique des mouvements ni dans les rapports.

# 8. Clients et créances

Le module Clients assure le **suivi commercial** de chaque client : ce qu'il a pris, ce qu'il a payé et ce qu'il doit encore.

## 8.1 Liste des clients

![Liste des clients](captures/25-clients.jpg)

La liste affiche, pour chaque client, son type, le **total dû**, le montant **payé** et le statut : **Reste … FCFA** (en orange) ou **Soldé** (en vert). Le bouton **Détails** ouvre la fiche du client.

## 8.2 Ajouter un client

![Ajouter un client](captures/26-ajouter-client.jpg)

1. Menu **Clients > Ajouter un client**.
2. Saisissez le **Nom** et choisissez le **Type** (**Client** ou **Entreprise**). Si un client au nom proche existe déjà, un avertissement l'affiche pour éviter les doublons.
3. Dépliez **Informations d'identification (facultatif)** pour saisir : siège social, boîte postale, RCCM, NIU, numéro de contribuable, téléphone, email et site web. Ces informations sont reprises automatiquement dans les documents commerciaux.
4. Cliquez sur **Ajouter le client**.

## 8.3 Fiche client : produits pris et paiements

![Fiche d'un client](captures/62-fiche-client.jpg){8.5}

La fiche rappelle en haut le total dû, le montant payé et le reste à payer. Elle permet de :

- **Ajouter un produit pris** : choisissez le **Produit**, la **Quantité** et le **Montant dû (FCFA)**, puis cliquez sur **Ajouter**. La date et l'heure sont enregistrées automatiquement.
- **Enregistrer un paiement** : choisissez la **Ligne à régler** (la liste indique le reste dû de chaque ligne), saisissez le **Montant payé (FCFA)** et cliquez sur **Enregistrer le paiement**. Les paiements partiels sont acceptés ; un paiement ne peut pas dépasser le montant restant de la ligne.
- **Modifier ou supprimer** une ligne avec les icônes en fin de ligne.
- Consulter l'**Historique des emails** échangés avec ce client, si son adresse email est renseignée.

> [IMPORTANT] La fiche client sert au suivi des ventes et des créances : elle **ne modifie pas le stock**. Enregistrez aussi la **Sortie de stock** correspondante (motif Vente) pour que le stock reste exact.

## 8.4 Historique des achats

Le menu **Clients > Historique des achats** regroupe les produits pris par tous les clients, du plus récent au plus ancien : date, client, produit, quantité, montant, montant payé et statut. Le champ de recherche filtre par client ou par produit.

![Historique des achats](captures/27-historique-achats.jpg)

# 9. Alertes et réapprovisionnement

## 9.1 Alertes

![Alertes](captures/29-alertes.jpg)

L'écran **Alertes** liste les **alertes actives** (niveau, produit, message, date) et l'**historique résolu** (les 10 dernières alertes clôturées).

- Une alerte est créée automatiquement lorsqu'un produit passe en rupture, en stock critique, en stock faible ou en surstockage (voir 6.4).
- Elle est **clôturée automatiquement** quand le stock revient à un niveau normal ou quand le produit est supprimé.
- Le bouton **Marquer résolue** permet de la clôturer manuellement, par exemple lorsqu'une commande est déjà passée.

## 9.2 Prévisions de réapprovisionnement

![Prévisions de réapprovisionnement](captures/30-previsions.jpg)

Cet écran liste les produits dont le stock est inférieur ou égal au seuil minimum, avec le stock actuel, les seuils, le fournisseur et une **quantité recommandée** calculée ainsi :

@centre: **Quantité recommandée = la plus grande des deux valeurs : (stock maximum − stock actuel) et (2 × stock minimum)**

Exemple : pour un produit avec un stock de 3, un minimum de 6 et un maximum de 40, la quantité recommandée est la plus grande valeur entre 37 et 12, soit **37**.

## 9.3 Analyse IA du marché

Sous le tableau des prévisions, le panneau **Analyse IA du marché** propose, en un clic sur **Lancer l'analyse IA**, une étude de vos produits, catégories et clients : ventes sur 30 et 90 jours, rotations, ruptures, surstocks et impayés. L'analyse présente :

- un **Résumé** de la situation ;
- les **Tendances observées** ;
- des **Recommandations de réapprovisionnement**, produit par produit, avec une priorité ;
- des **Actions correctives pour l'entreprise** ;
- les **Risques identifiés**.

La dernière analyse est conservée avec sa date et son auteur ; **Actualiser l'analyse** en produit une nouvelle. L'intelligence artificielle doit être configurée au préalable par un administrateur (voir 14.7).

> [NOTE] Les recommandations de l'IA sont une aide à la décision. Vérifiez-les toujours avant de passer commande.

# 10. Documents commerciaux

## 10.1 Les quatre types de documents

![Documents commerciaux](captures/50-documents.jpg)

@colonnes: 28,46,26
| Document | Usage | Montants |
|---|---|---|
| Facture proforma | Devis remis au client avant la commande | Oui, avec TVA |
| Facture d'achat | Justificatif d'un achat effectué | Oui, avec TVA |
| Bordereau de livraison | Accompagne une livraison de marchandises | Non (quantités uniquement) |
| Certificat de garantie | Garantie remise au client, avec sa durée et ses conditions | Non |

## 10.2 Créer un document pas à pas

![Éditeur de document avec aperçu en direct](captures/51-editeur-document.jpg)

1. Dans **Documents commerciaux**, cliquez sur **Créer** sous le type de document voulu. Les onglets en haut de l'éditeur permettent de changer de type à tout moment.
2. Renseignez le **Client** (les clients existants sont proposés pendant la saisie), l'**Adresse client** et la **Date d'émission**. Pour un certificat de garantie, indiquez la **Durée de garantie** (par exemple 12 mois).
3. Si besoin, dépliez **Informations complémentaires du client (facultatif)** : siège social, boîte postale, RCCM, NIU, numéro de contribuable, téléphone, email, site web.
4. Ajoutez les lignes d'articles : **Article**, **Qté**, **P.U.**. Les produits du catalogue sont proposés pendant la saisie et leur prix est repris automatiquement ; vous pouvez aussi saisir un article libre (prestation, transport…). Cliquez sur **Ajouter une ligne** pour chaque article supplémentaire.
5. Choisissez l'affichage des montants : cochez **Afficher le détail TVA/IR** pour détailler le total HT, la TVA et l'IR, ou laissez décoché pour un montant unique.
6. Vérifiez l'**aperçu** à droite : il se met à jour à chaque modification.
7. Cliquez sur **Générer PDF**. Le numéro définitif est attribué à ce moment et le fichier PDF est téléchargé.

## 10.3 Numérotation et calcul des montants

- Chaque type de document a sa propre numérotation, au format **numéro/mois/année** (par exemple 001/10/2026). Le compteur ne revient jamais à zéro, ce qui garantit des numéros uniques.
- **Total HT** = somme des lignes (quantité × prix unitaire).
- **TVA** = total HT × taux de TVA (19,25 % par défaut, modifiable dans les paramètres).
- **Total TTC** = total HT + TVA.
- Si un taux d'**IR** est paramétré, le document affiche aussi l'IR (total HT × taux d'IR) et le **Net à percevoir** (total TTC − IR).
- Le montant TTC est repris **en toutes lettres** : « Arrêtée la présente facture à la somme de : … francs CFA ».

## 10.4 Exemple de document généré

![Facture proforma générée par NyvoraStock (données fictives)](captures/60-exemple-proforma.jpg){13}

L'apparence des documents se personnalise dans **Paramètres > Entreprise & documents** (en-tête, logo, couleurs, colonnes, signataire) et dans **Paramètres > Éditeur de mise en page** (position de chaque élément). Voir les sections 14.3 et 14.6.

# 11. Recherche rapide

La **Recherche rapide** interroge en une seule fois toute l'application : produits, fournisseurs, clients, mouvements de stock et alertes. Ouvrez-la avec la loupe de la barre supérieure, avec le menu **Recherche rapide** ou avec le raccourci **Ctrl + K**.

![Recherche rapide](captures/28-recherche-rapide.jpg)

- Tapez un nom, une catégorie, un numéro de téléphone, une ville… Les résultats s'affichent au fil de la frappe, regroupés par type, avec les mots trouvés surlignés.
- Chaque groupe affiche jusqu'à 8 résultats ; le lien **Voir les … autres** affiche le reste.
- Cliquez sur un résultat pour ouvrir directement la fiche correspondante.

# 12. Assistant IA

L'**Assistant IA** répond en langage naturel à vos questions sur votre activité, à partir des données réelles de NyvoraStock : stocks, catégories, fournisseurs, clients, impayés et alertes.

![Assistant IA](captures/31-assistant-ia.jpg)

1. Cliquez sur **Nouvelle conversation**.
2. Saisissez votre question dans le champ en bas, par exemple : « Quels produits sont en rupture ? », « Quel client me doit le plus d'argent ? », « Que dois-je commander cette semaine ? ».
3. Cliquez sur **Envoyer**.

Les conversations sont enregistrées : elles apparaissent dans la colonne de gauche, d'où vous pouvez les rouvrir ou les supprimer. Chaque utilisateur ne voit que ses propres conversations.

> [ATTENTION] Pour répondre, l'assistant envoie un résumé de vos données de stock et de clients au service d'intelligence artificielle choisi par l'administrateur (Google Gemini ou Anthropic Claude). Avec l'offre gratuite de Google Gemini, Google peut utiliser les contenus transmis pour améliorer ses services. N'utilisez pas l'assistant si cette transmission n'est pas acceptable pour votre entreprise. Aucun mot de passe ni aucun secret n'est transmis.

# 13. Rapports, statistiques et exports

## 13.1 Rapports

![Rapports](captures/33-rapports.jpg)

@colonnes: 30,70
| Rapport | Période couverte |
|---|---|
| Rapport de stock | État complet du stock : produits, quantités et valorisation |
| Rapport hebdomadaire | Depuis le lundi de la semaine en cours |
| Rapport mensuel | Depuis le 1er du mois en cours |
| Rapport annuel | Depuis le 1er janvier de l'année en cours |

Pour chaque rapport, **Générer** affiche le rapport à l'écran (avec les entrées, les sorties, le coût des entrées, la valeur des ventes et les alertes de la période), et **Excel** télécharge un classeur mis en forme.

## 13.2 Statistiques (administrateur)

![Statistiques](captures/32-statistiques.jpg)

L'écran **Statistiques** présente le **bénéfice potentiel total**, le **nombre de catégories** et le **nombre de mouvements**, ainsi qu'un graphique comparant les meilleurs produits (valeur de vente), les meilleurs clients (montant total) et les principales catégories (valeur du stock).

## 13.3 Export des données

![Export des données](captures/34-export.jpg)

L'écran **Export CSV** télécharge les **Produits**, les **Fournisseurs**, les **Mouvements** et les **Clients**, au format **Excel (.xlsx)** mis en forme (titre, en-têtes en couleur, lignes alternées, filtres automatiques) ou au format **CSV**, lisible par tout tableur ou logiciel de comptabilité.

> [NOTE] Les téléchargements au format Excel (écrans Export et Rapports) utilisent une bibliothèque chargée depuis Internet. Sans connexion, le message « La bibliothèque Excel n'a pas pu être chargée » s'affiche : utilisez alors le format CSV, ou réessayez une fois reconnecté.

> [ASTUCE] Pour recevoir automatiquement chaque jour, chaque semaine ou chaque mois un fichier Excel des produits, des clients et des mouvements, activez les **Rapports Excel automatiques** dans **Paramètres > Centre Email** (voir 14.4).

# 14. Paramètres (administrateur)

## 14.1 Vue d'ensemble

![Paramètres](captures/40-parametres.jpg)

L'écran **Paramètres** regroupe sept rubriques : **Général**, **Entreprise & documents**, **Centre Email**, **Apparence**, **Éditeur de mise en page**, **Intelligence artificielle** et **Licence**. Le champ **Rechercher un paramètre…** filtre les rubriques. Le lien **Retour aux paramètres** ramène à cette vue.

## 14.2 Général

![Paramètres généraux](captures/41-parametres-general.jpg)

- **Nom du magasin**, **Ville**, **Téléphone** : informations affichées en tête du tableau de bord.
- **Seuil d'alerte (%)** : valeur de référence conservée dans les préférences. Les alertes de stock sont calculées à partir des seuils minimum et maximum de chaque produit (voir 6.4).
- **Connexion au serveur** : adresse du Poste Serveur utilisée par l'interface. Elle est détectée automatiquement ; laissez le champ vide et enregistrez pour revenir à la détection automatique.

## 14.3 Entreprise & documents

![Entreprise & documents](captures/42-parametres-entreprise.jpg)

Cette rubrique définit l'identité de l'entreprise reprise sur tous les documents commerciaux.

**En-tête des documents**, deux modes au choix :

- **Formulaire** : logo (image PNG, JPG ou SVG), nom légal de l'entreprise, activité ou slogan, adresse, email, RCCM, NIU ;
- **Fichier importé (PDF)** : importez le PDF du papier à en-tête officiel de l'entreprise, réglez avec le curseur la hauteur du bandeau à conserver (ou **Prendre toute la page**), puis cliquez sur **Utiliser cet en-tête**. Un document Word doit d'abord être enregistré en PDF depuis Word (**Fichier > Exporter > Créer un PDF**).

**Fiscalité et signature** : **Taux TVA (%)** (19,25 par défaut), **Taux IR (%)** (0 = non affiché), **Nom du signataire** et **Fonction du signataire**. Cliquez sur **Enregistrer l'en-tête des documents** pour valider.

**Couleurs** : couleur de fond et couleur du texte de l'en-tête des tableaux, appliquées aux documents PDF et aux rapports Excel.

**Colonnes des tableaux de documents** : pour chaque type de document, renommez les colonnes et choisissez celles qui sont visibles. **Réinitialiser** rétablit les valeurs d'origine ; **Enregistrer les colonnes** valide.

## 14.4 Centre Email

![Centre Email](captures/43-parametres-email.jpg)

Les emails de NyvoraStock (codes de vérification, notifications, rapports) sont envoyés depuis le compte d'envoi de NyvoraStock, déjà configuré. Cette rubrique comporte quatre parties :

1. **Compte email de l'entreprise** : **Activer le centre email**, **Email de l'entreprise** (affiché aux destinataires), **Nom d'expéditeur**, **Répondre à** (facultatif) et **Signature**.
2. **Emails automatiques** : cochez les événements qui déclenchent un email : **Alerte stock faible / rupture**, **Nouveau client enregistré**, **Nouveau fournisseur enregistré**, **Achat effectué**, **Changement de mot de passe**.
3. **Nouveaux produits** : un email détaillé (catégorie, fournisseur, quantité, prix, marge, valeur du stock, auteur) à chaque produit ajouté, envoyé aux **Destinataire(s)** indiqués (séparés par des virgules). **Envoyer un exemple** permet de tester.
4. **Rapports Excel automatiques** : **Envoi automatique**, **Fréquence** (**Quotidien**, **Hebdomadaire** chaque lundi, **Mensuel** le 1er du mois), **Heure d'envoi**, **Destinataire(s)** et **Contenu du rapport** (produits, clients, entrées et sorties de stock). Le rapport porte sur la période écoulée (la veille, la semaine précédente ou le mois précédent). **Envoyer un rapport maintenant** permet de tester.

Cliquez sur **Enregistrer**, puis sur **Tester la connexion** pour vérifier l'envoi.

> [ATTENTION] Les rapports automatiques ne partent que si NyvoraStock est **ouvert** sur le Poste Serveur à l'heure programmée, et si l'ordinateur a accès à Internet.

## 14.5 Apparence

Choisissez le thème **Clair** ou **Sombre**. Le choix est mémorisé sur chaque ordinateur.

## 14.6 Éditeur de mise en page

![Éditeur de mise en page des documents](captures/45-mise-en-page.jpg)

L'éditeur permet d'adapter précisément la disposition de chaque type de document :

1. Choisissez le type de document (onglets en haut), puis la zone : **En-tête** ou **Pied de page**.
2. Cliquez sur un bloc (logo, nom de l'entreprise, coordonnées, date, titre, bloc client, montant en lettres…) et déplacez-le à la souris, ou réglez ses propriétés : position X et Y, largeur (en mm), taille du texte, couleur, alignement, gras, souligné, visible.
3. La ligne pointillée bleue marque la limite entre l'en-tête et le tableau des articles : faites-la glisser pour monter ou descendre le tableau.
4. **Texte libre** ajoute un bloc de texte personnalisé (mentions, conditions de paiement, coordonnées bancaires…).
5. En en-tête, un **bandeau coloré** peut être affiché derrière le logo et le nom, avec sa couleur et sa hauteur.
6. **Aperçu PDF réel** génère un exemple de document ; **Enregistrer** applique la mise en page ; **Réinitialiser** revient à la mise en page d'origine.

## 14.7 Intelligence artificielle

![Paramètres de l'intelligence artificielle](captures/46-parametres-ia.jpg)

1. Choisissez **Activer l'IA**.
2. Choisissez le **Fournisseur IA** : **Google Gemini** (offre gratuite, sans carte bancaire) ou **Claude (Anthropic)** (payant à l'usage).
3. Choisissez le **Modèle** (le modèle recommandé est sélectionné par défaut).
4. Collez la **Clé API** :
  - Google Gemini : créez une clé gratuite avec un compte Google sur le site Google AI Studio (aistudio.google.com/apikey) ;
  - Claude : créez une clé sur la console Anthropic (console.anthropic.com).
5. Cliquez sur **Enregistrer la configuration IA**.

La clé API est enregistrée **chiffrée** sur le Poste Serveur ; elle n'est plus jamais réaffichée en clair.

## 14.8 Licence

![Paramètres > Licence](captures/47-parametres-licence.jpg)

La rubrique **Licence** affiche :

- l'**état** de la licence de ce poste : **Licence illimitée**, **Active — N jour(s) restant(s)**, **Expirée** ou **Aucune licence active**, avec la date d'expiration ;
- le champ **Nouvelle clé de licence** et le bouton **Activer cette clé**, pour renouveler ;
- l'**empreinte de cette machine**, à communiquer pour obtenir une clé ;
- l'**Historique des activations** (date, clé masquée, durée, auteur) ;
- sur le Poste Serveur, les **Licences des postes clients** : ordinateur, adresse IP, empreinte, clé, date d'activation, expiration et statut de chaque poste.

# 15. Administration

## 15.1 Gestion des comptes

![Gestion des comptes et postes connectés](captures/55-comptes.jpg)

La liste des utilisateurs affiche l'identifiant, l'email, le rôle et la date de création de chaque compte.

- **Nouveau compte** : saisissez l'**Identifiant**, l'**Email** (nécessaire pour que l'utilisateur puisse réinitialiser son mot de passe), un **Mot de passe** de 8 caractères minimum et le **Rôle**, puis cliquez sur **Enregistrer**. Le compte est actif immédiatement.
- **Modifier** (icône crayon) : changez le rôle ou l'email, ou définissez un nouveau mot de passe (laissez le champ vide pour ne pas le changer).
- **Supprimer** (icône corbeille) : vous ne pouvez supprimer ni votre propre compte, ni le dernier administrateur.

![Création d'un compte par l'administrateur](captures/63-nouveau-compte.jpg){9}

## 15.2 Demandes en attente

Les demandes de **création de compte** et de **changement de mot de passe** apparaissent dans **Demandes en attente**, avec un compteur orange. Une notification et un bandeau signalent chaque nouvelle demande.

![Demandes en attente de validation](captures/56-demandes-en-attente.jpg)

- **Approuver** active le compte ou le nouveau mot de passe. Pour une demande de compte **Administrateur**, une confirmation supplémentaire est demandée, car ce compte aura accès à la gestion des comptes, aux paramètres, aux sauvegardes et au journal.
- **Rejeter** refuse la demande.
- Les 10 dernières demandes traitées restent visibles avec leur statut, la date et l'administrateur qui les a traitées.

> [IMPORTANT] Avant d'approuver une demande, vérifiez que la personne fait bien partie de l'entreprise et que le rôle demandé correspond à son poste.

## 15.3 Postes connectés au serveur

La section **Postes connectés au serveur** affiche une carte par ordinateur qui utilise NyvoraStock sur le réseau (mise à jour toutes les 5 secondes) : statut **En ligne** ou hors ligne, type (**Serveur** ou **Client**), nom de l'ordinateur, adresse IP, utilisateurs connectés, ancienneté de l'activité et état de la licence. L'**adresse du serveur à saisir sur les postes clients** est rappelée, avec un bouton pour la copier.

## 15.4 Journal d'activités

![Journal d'activités](captures/35-journal.jpg)

Le **Journal d'activités** conserve la trace de toutes les actions : connexions, ajouts, modifications et suppressions de produits, de catégories, de fournisseurs et de clients, entrées et sorties de stock, paiements, documents générés, sauvegardes, demandes de comptes… Chaque ligne indique la date et l'heure, l'utilisateur, l'action et les détails. Le champ de recherche filtre par action ou par détail.

## 15.5 Sauvegardes et restauration

![Sauvegardes](captures/36-sauvegardes.jpg)

Une sauvegarde est un fichier ZIP qui contient une copie complète et cohérente des données (base de données et paramètres). Les sauvegardes sont enregistrées dans le dossier **backups**, à côté de l'application, sous le nom nyvorastock_backup_AAAAMMJJ_HHMMSS.zip.

- **Créer une sauvegarde maintenant** : sauvegarde immédiate.
- **Sauvegarde automatique** : cochez **Activer la sauvegarde automatique**, choisissez la **Fréquence (heures)** (24 par défaut) et, de préférence, un **Dossier externe** (clé USB, dossier synchronisé avec un service en ligne, disque réseau) qui recevra automatiquement une copie de chaque sauvegarde. Cliquez sur **Enregistrer**.
- **Restaurer** : remplace toutes les données actuelles par celles de la sauvegarde choisie, après confirmation.

> [ATTENTION] La restauration **remplace** toutes les données actuelles : ce qui a été saisi après la date de la sauvegarde est perdu. Créez une sauvegarde de l'état actuel avant de restaurer.

> [IMPORTANT] Une sauvegarde conservée sur le même ordinateur ne protège pas contre une panne de disque, un vol ou un incendie. Gardez toujours une copie **hors de l'ordinateur** (dossier externe, clé USB rangée ailleurs). La sauvegarde automatique ne fonctionne que lorsque NyvoraStock est ouvert.

# 16. Travail en réseau et mode hors-ligne

## 16.1 Principe

Sur un Poste Client, NyvoraStock fonctionne normalement en liaison permanente avec le Poste Serveur. Si la connexion est perdue (coupure Wi-Fi, Poste Serveur éteint), le Poste Client **continue à fonctionner** sur sa copie locale :

- les consultations utilisent les dernières données reçues du serveur ;
- les ajouts et modifications (produits, catégories, fournisseurs, clients, mouvements de stock, alertes, documents) sont enregistrés localement et **mis en file d'attente** ;
- à la reconnexion, les modifications sont soumises à la validation d'un administrateur sur le Poste Serveur, puis envoyées automatiquement, sans doublon.

## 16.2 Les bandeaux d'état

@colonnes: 22,78
| Couleur | Signification |
|---|---|
| Rouge | **Connexion au Poste Serveur perdue** : travail en cours en local, avec le nombre d'actions en attente d'envoi |
| Bleu | **Reconnecté — en attente de validation par le Poste Serveur** : un administrateur doit accepter les modifications |
| Orange | **Reconnecté — synchronisation en cours** : les actions en attente sont envoyées |
| Rouge (conflits) | **Conflit(s) de synchronisation à valider** : cliquez sur le bandeau pour les traiter |

Lorsque tout est synchronisé, aucun bandeau n'est affiché.

## 16.3 Validation par l'administrateur

Sur le Poste Serveur, un bandeau signale aux administrateurs les postes qui ont des **modifications hors-ligne à valider**. Dans **Gestion des comptes**, la section **Synchronisations hors-ligne à valider** présente, pour chaque poste, le nombre de modifications, l'utilisateur et le détail ligne par ligne (**Voir le détail des modifications**).

- **Accepter** : les modifications sont appliquées sur le Poste Serveur.
- **Rejeter** : les modifications ne sont jamais appliquées ; elles restent consultables comme conflits sur le poste concerné.

## 16.4 Résoudre un conflit

Un conflit survient lorsqu'une modification faite hors-ligne ne peut pas être appliquée, par exemple parce que le même produit a été modifié entre-temps sur un autre poste, ou parce qu'il a été supprimé. En cliquant sur le bandeau, la liste des conflits s'affiche avec, pour chacun :

- **Ignorer (garder la version du Serveur)** : abandonne la modification locale ;
- **Réessayer** : renvoie la modification, par exemple après avoir corrigé la cause du problème.

> [ASTUCE] Pour limiter les conflits, évitez de modifier la même fiche produit sur deux postes pendant une coupure réseau.

# 17. Dépannage

@colonnes: 30,70
| Situation | Solution |
|---|---|
| « Cette clé de licence est invalide » | Vérifiez que la clé est complète et correspond à l'empreinte de cet ordinateur. Une clé déjà activée ne peut pas l'être une seconde fois : demandez une nouvelle clé |
| « Licence du Poste Serveur à renouveler » | La licence du Poste Serveur a expiré : renouvelez-la sur le Poste Serveur dans **Paramètres > Licence** |
| « Accès réservé aux postes NyvoraStock » | L'application a été ouverte dans un navigateur web depuis un autre ordinateur : utilisez NyvoraStock-Client.exe avec sa propre licence |
| « Identifiant ou mot de passe incorrect » | Vérifiez la touche Verr. Maj. Après 5 erreurs, attendez 5 minutes. Utilisez **Mot de passe oublié ?** si besoin |
| Le Poste Client ne trouve pas le serveur | Vérifiez que le Poste Serveur est allumé et que NyvoraStock y est ouvert, que les deux ordinateurs sont sur le même réseau, que l'adresse IP est toujours la même (fichier ADRESSE_DU_SERVEUR.txt) et que le pare-feu Windows du Poste Serveur autorise NyvoraStock |
| « NyvoraStock est déjà ouvert » | Une fenêtre est déjà ouverte, éventuellement réduite dans la barre des tâches |
| Le bouton de génération du PDF ne télécharge rien | Vérifiez qu'au moins une ligne d'article et le client sont renseignés |
| Les emails n'arrivent pas | Vérifiez la connexion Internet du Poste Serveur, l'activation dans **Paramètres > Centre Email** et les adresses des destinataires ; consultez le dossier des courriers indésirables |
| « La bibliothèque Excel n'a pas pu être chargée » | Le téléchargement Excel nécessite Internet : utilisez le format CSV ou réessayez une fois connecté |
| L'assistant IA ne répond pas | Vérifiez que l'IA est activée, que la clé API est valide et que le Poste Serveur a accès à Internet |
| Données supprimées par erreur | Restaurez la dernière sauvegarde précédant l'erreur (voir 15.5), après avoir sauvegardé l'état actuel |

# 18. Bonnes pratiques

- Un **compte personnel** par employé, avec le rôle le plus restreint possible.
- Des **mots de passe solides**, jamais communiqués, changés au départ d'un employé (et le compte de ce dernier supprimé).
- Une **sauvegarde automatique** quotidienne, avec copie dans un dossier externe, et un essai de restauration de temps en temps sur un autre ordinateur.
- Tous les mouvements saisis **au moment où ils ont lieu**, pour un stock toujours exact.
- Un **inventaire physique** régulier, avec enregistrement des écarts par des mouvements.
- Un Poste Serveur **protégé** : session Windows avec mot de passe, antivirus à jour, onduleur en cas de coupures d'électricité fréquentes.
- La **licence renouvelée** avant son expiration (le bandeau prévient sept jours avant).

# 19. Glossaire

@colonnes: 28,72
| Terme | Définition |
|---|---|
| Poste Serveur | Ordinateur qui conserve la base de données de l'entreprise |
| Poste Client | Ordinateur qui se connecte au Poste Serveur pour travailler sur les mêmes données |
| Empreinte | Identifiant de l'installation NyvoraStock d'un ordinateur (format XXXX-XXXX), auquel la clé de licence est liée |
| Clé de licence | Code NYVR-… qui active NyvoraStock sur un ordinateur pour une durée donnée |
| Mouvement | Entrée ou sortie de stock enregistrée |
| Seuil minimum / maximum | Niveaux de stock qui déclenchent les alertes |
| Proforma | Facture provisoire remise avant la commande |
| RCCM | Registre du Commerce et du Crédit Mobilier |
| NIU | Numéro d'Identifiant Unique (identifiant fiscal) |
| HT / TTC | Hors taxes / toutes taxes comprises |
| IR | Impôt sur le revenu, retenu à la source |
| Mode hors-ligne | Fonctionnement d'un Poste Client sur sa copie locale lorsque le serveur est injoignable |

# 20. Assistance

Pour toute question, demande de licence ou incident, contactez le support NyvoraStock :

@colonnes: 30,70
| Canal | Coordonnées |
|---|---|
| Email | {{adresse email du support}} |
| Téléphone / WhatsApp | {{numéro du support}} |
| Horaires | {{jours et heures d'ouverture}} |
| Adresse | {{adresse de l'entreprise}} |

Pour un traitement rapide, indiquez le nom de votre entreprise, le poste concerné (Serveur ou Client), l'empreinte de l'ordinateur pour une question de licence, et une description précise du problème, idéalement avec une capture d'écran.
