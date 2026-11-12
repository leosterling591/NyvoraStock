# Système de licence NyvoraStock

NyvoraStock intègre maintenant un système d'activation par clé, comme un
logiciel commercial classique (Windows, Office, etc.) : le client doit
saisir une clé pour utiliser l'application, et celle-ci se bloque
automatiquement à l'expiration jusqu'à ce qu'une nouvelle clé soit activée.

Chaque clé peut en plus être **verrouillée à une seule machine** (l'empreinte
de celle du client) et n'est **jamais réutilisable** une fois activée — même
après expiration, même sur cette même machine.

Tout fonctionne **hors-ligne** : ni toi ni le client n'avez besoin d'internet
pour générer, activer ou vérifier une clé.

**Spécifique à la version Réseau : une clé par ordinateur.** Chaque
ordinateur a sa propre clé, verrouillée à SON empreinte, avec sa propre
durée :
- le **Poste Serveur** active sa clé (empreinte du Poste Serveur) ;
- chaque **Poste Client** affiche au premier lancement l'écran « Activez la
  licence de cet ordinateur » avec SA propre empreinte : génère-lui une clé
  pour cette empreinte. À l'activation, la clé est enregistrée auprès du
  Poste Serveur (il doit être joignable), qui tient le registre de toutes
  les clés du réseau et fixe leur date d'expiration ;
- le Poste Serveur vérifie la clé du poste à chaque requête : clé absente,
  expirée, déjà utilisée par un autre ordinateur (y compris la clé du
  serveur) ou utilisée en même temps depuis deux ordinateurs (dossier `data`
  recopié) = accès refusé sur ce poste ;
- l'accès depuis un navigateur web sur un autre ordinateur est refusé (un
  navigateur ne peut pas porter de clé) : chaque ordinateur utilise
  `NyvoraStock-Client.exe` ;
- si la licence du Poste Serveur expire, tous les postes sont suspendus
  jusqu'à son renouvellement sur le Poste Serveur.

L'administrateur voit la licence de chaque ordinateur dans *Paramètres >
Licence* (« Licences des postes clients ») et dans *Gestion des comptes >
Postes connectés au serveur*.

## Comment ça marche, en une phrase

Le client t'envoie l'**empreinte de sa machine** (affichée sur son écran
d'activation, ou dans Paramètres > Licence) → tu génères une clé avec
`generer_licence.py` en choisissant une durée et en collant cette empreinte
→ tu la donnes au client (WhatsApp, email...) → il la colle une fois dans
NyvoraStock → l'appli vérifie qu'elle correspond bien à SA machine et
qu'elle n'a jamais été utilisée, calcule sa date d'expiration, et se
reverrouille automatiquement le moment venu — sans qu'elle puisse être
réactivée ni recopiée ailleurs.

## Empreinte machine et verrouillage

- Au premier lancement, l'écran d'activation de NyvoraStock affiche
  l'empreinte de la machine (ex. `5612-1D35`), avec un bouton **Copier**.
  Elle est aussi visible à tout moment dans *Paramètres > Licence* (utile
  pour un renouvellement).
- Le client te transmet cette empreinte **avant** que tu fabriques sa clé.
- Dans `generer_licence.py`, colle cette empreinte (mode interactif : on te
  la demande ; ligne de commande : `--empreinte 5612-1D35`). La clé générée
  ne pourra être activée QUE sur la machine correspondante.
- Si tu génères une clé sans empreinte, elle reste universelle (utilisable
  sur n'importe quelle machine) — à réserver aux tests, jamais à une vraie
  vente.
- Indépendamment du verrouillage machine, **toute clé activée une première
  fois ne peut plus jamais être réactivée**, ni sur cette machine ni
  ailleurs si elle était universelle — y compris après son expiration. Pour
  renouveler un client, génère-lui toujours une **nouvelle** clé.

## Fichiers concernés

| Fichier | Rôle | À livrer au client ? |
|---|---|---|
| `licence.py` | Génère/vérifie les clés, gère l'état d'activation | Oui (nécessaire à l'appli) |
| `server.py` | Bloque l'API si la licence est absente/expirée | Oui |
| `frontend.html` | Écran d'activation + page Paramètres > Licence | Oui |
| `launcher_serveur.py` / `launcher_client.py` | Bouton "Fermer l'application" | Oui |
| **`generer_licence.py`** | **Fabrique les clés à vendre** | **NON — garde-le pour toi** |
| `licences_generees.csv` | Ton propre journal des clés vendues (créé automatiquement) | NON |

`generer_licence.py` n'est importé par aucun autre fichier : si tu
construis l'exécutable avec PyInstaller en suivant le README principal, il
ne sera **pas** inclus automatiquement dans le `.exe`. Ne l'ajoute
simplement pas non plus si tu envoies le dossier source à quelqu'un.

## Étape indispensable avant toute vente réelle : créer le secret

Le secret qui sert à signer les clés n'est écrit nulle part dans le code : il
vit dans `data/secrets.env` (ignoré par git, jamais livré au client). Crée-le
une seule fois sur ton poste :

```bash
python outils_secrets.py init
```

Sauvegarde ensuite ce fichier dans un gestionnaire de mots de passe : perdu,
plus aucune licence déjà vendue ne peut être vérifiée. La variable
d'environnement `NYVORA_LICENCE_SECRET`, si elle existe, a la priorité sur ce
fichier.

**Le secret doit être strictement identique** des deux côtés : celui qui
fabrique les clés (`generer_licence.py`) et celui embarqué dans les `.exe`
(`CONSTRUIRE_EXE_SERVEUR.bat` / `CONSTRUIRE_EXE_CLIENT.bat` refusent de
construire sans lui), sinon les clés que tu fabriques seront rejetées par l'appli.

## Générer une clé (usage quotidien)

Mode interactif (le plus simple) :

```bash
python generer_licence.py
```

Un menu te propose : essai 7 jours, 1/2/3/6/12 mois, illimitée, ou une durée
personnalisée en jours. La clé générée s'affiche à l'écran et est ajoutée à
`licences_generees.csv` pour ton suivi (client, date, durée).

Mode ligne de commande (pratique si tu veux scripter une vente en ligne) :

```bash
python generer_licence.py --duree 1_mois --client "Boutique Yaoundé Centre" --empreinte 5612-1D35
python generer_licence.py --duree 12_mois --client "Client annuel" --empreinte 5612-1D35
python generer_licence.py --jours 45 --client "Essai prolongé" --empreinte 5612-1D35
python generer_licence.py --illimitee --client "Licence à vie - VIP" --empreinte 5612-1D35
```

`--empreinte` est facultatif mais fortement recommandé (voir section
ci-dessus) : sans lui, la clé générée reste universelle.

La durée démarre **au moment où le client active la clé**, pas au moment où
tu la génères : tu peux donc préparer des clés à l'avance sans perdre de
temps de validité.

## Ce que voit le client

- **Aucune licence / clé jamais activée** : au premier lancement, un écran
  d'activation bloque tout (même la page de connexion) tant qu'aucune clé
  valide n'est saisie. Cet écran affiche aussi l'empreinte de la machine,
  avec un bouton pour la copier et te l'envoyer.
- **Licence active** : l'application fonctionne normalement. Si l'expiration
  approche (7 jours ou moins), un discret bandeau d'avertissement s'affiche
  en haut de l'écran, un peu comme les rappels d'abonnement de Microsoft 365.
- **Licence expirée** : l'écran de blocage réapparaît immédiatement (y
  compris si l'appli était déjà ouverte), avec un bouton pour saisir une
  nouvelle clé et un bouton pour fermer l'application.
- **Renouvellement anticipé** : un administrateur connecté peut aussi
  activer une nouvelle clé à tout moment depuis *Paramètres > Licence*,
  sans attendre l'expiration, et y consulter l'historique des activations.

## Limites honnêtes de ce système (à connaître)

Ce mécanisme est une vérification **hors-ligne**, comme les numéros de
série des logiciels vendus en boîte pendant des décennies, renforcée par un
verrouillage machine et un anti-réutilisation : ça empêche efficacement le
partage, la copie, et la réactivation d'une clé expirée, et donne un vrai
contrôle commercial (durée, renouvellement, blocage automatique).

Il n'est en revanche pas une protection absolue face à quelqu'un de très
déterminé : le secret de signature se trouve dans le code livré au client
(compilé dans l'exécutable), et une personne capable de décompiler ce
dernier pourrait théoriquement en extraire le secret et fabriquer ses
propres clés (y compris avec sa propre empreinte machine). L'empreinte
machine elle-même repose sur des identifiants matériels/système qui,
selon la machine, peuvent parfois changer (réinstallation du système,
changement de carte réseau...) — un client légitime qui change de machine
ou réinstalle son système aura donc besoin d'une nouvelle clé avec sa
nouvelle empreinte. Pour une protection nettement plus forte, il faudrait
ajouter une vérification en ligne auprès d'un serveur que tu contrôles
(l'appli demanderait une confirmation à ton serveur à intervalles
réguliers) — c'est une évolution possible, mais plus complexe, que ce
système ne couvre pas tel quel.

## Test rapide

```bash
python generer_licence.py --duree essai_7j --client "Test" --empreinte 1A2B-3C4D
# (remplace 1A2B-3C4D par l'empreinte affichee dans l'ecran d'activation
# de NyvoraStock sur la machine que tu testes)
# colle la cle affichee dans l'ecran d'activation de NyvoraStock
```
