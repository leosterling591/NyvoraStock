# Synchronisation hors-ligne — NyvoraStock

Ce document explique ce qui a changé pour permettre à un **Poste Client** de
continuer à travailler (produits, stock, clients, fournisseurs, documents)
même s'il perd la connexion au **Poste Serveur**, puis de se reconnecter
automatiquement dès que la connexion revient — mais sans plus jamais
renvoyer ses modifications toute seule : une **validation explicite d'un
administrateur du Poste Serveur, depuis Gestion des comptes** (notification
+ détail complet de chaque modification + Accepter/Rejeter, voir §5bis) est
désormais requise à chaque reconnexion avec des modifications en attente, en
plus de la mise en attente pour conflit déjà existante en cas de collision
réelle.

**Rien ne change quand tout va bien.** Tant que le Poste Client arrive à
joindre le Poste Serveur, le fonctionnement est exactement le même
qu'avant : temps réel, données partagées, aucun délai ajouté. Tout ce qui
suit ne concerne QUE les moments où la connexion est coupée.

---

## 1. Ce qui a changé dans l'architecture

**Avant :** un Poste Client ne stockait aucune donnée. Sa fenêtre affichait
directement la page web du Poste Serveur (`http://<IP du serveur>:8000/`).
Si le Serveur n'était pas joignable, le Client ne pouvait strictement rien
faire.

**Maintenant :** un Poste Client fait tourner, sur sa propre machine, une
copie complète de l'application (le même `server.py`, avec sa propre base
`data/gestock.db` locale). Sa fenêtre pointe désormais vers
`http://127.0.0.1:8000/` — c'est-à-dire vers **lui-même**, jamais
directement vers le Serveur distant. Pour chaque action :

1. Le Poste Client essaie d'abord de transmettre l'action telle quelle au
   vrai Poste Serveur (quelques secondes de délai maximum). Si ça marche,
   la réponse renvoyée est exactement celle du Serveur — rien ne change.
2. Si le Serveur ne répond pas :
   - une **consultation** (liste des produits, du stock, des clients...)
     est servie depuis la dernière copie locale connue ;
   - une **action** (ajouter/modifier/supprimer un produit, enregistrer un
     mouvement de stock, une vente, un client, un fournisseur, générer un
     document) est appliquée sur la base locale et mise dans une **file
     d'attente**, pour être renvoyée au Serveur dès que possible.
3. Dès que le Serveur redevient joignable, le Poste Client **ne rejoue plus
   la file d'attente tout seul** : il dépose une demande de validation
   auprès du Serveur, et attend qu'un administrateur l'Accepte ou la
   Rejette (voir §5bis) avant de réellement la rejouer. Une action que le
   Serveur refuse à ce moment-là (parce que la situation a changé
   entre-temps — voir §3) part dans une **file de conflits** au lieu d'être
   appliquée de force, exactement comme avant.

Concrètement, pour l'utilisateur final : rien à faire de spécial. Un bandeau
discret apparaît en bas de l'écran seulement quand la connexion est coupée,
qu'une demande de validation est en attente, ou qu'une synchronisation est
en cours (voir §5) — et côté Poste Serveur, une notification (et un
bandeau dédié) apparaît pour chaque demande à traiter (voir §5bis).

---

## 2. Ce qui fonctionne hors-ligne, et ce qui ne fonctionne pas

**Fonctionne hors-ligne** (mis en attente, renvoyé au Serveur au retour de
connexion) :
- Produits : ajout, modification, suppression
- Catégories : ajout, modification, suppression
- Fournisseurs (et leur catalogue) : ajout, modification, suppression
- Mouvements de stock (entrées/sorties)
- Clients (et leurs achats/paiements) — **avec une prudence particulière,
  voir §4**
- Alertes : résolution
- Documents (proforma, bordereau, facture d'achat, garantie)
- Se connecter / se déconnecter (voir §6)

**Reste réservé aux moments où la connexion est active**, par sécurité :
- Gestion des comptes utilisateurs (création, modification, mots de passe)
- Activation de licence
- Paramètres de l'entreprise, mise en page des documents, paramètres email,
  paramètres IA
- Sauvegardes / restauration
- Demandes d'inscription

Si une de ces actions est tentée hors-ligne, l'application répond
clairement *"Action indisponible hors-ligne : cette opération nécessite une
connexion au Poste Serveur"* plutôt que d'échouer silencieusement ou de
faire n'importe quoi en local.

---

## 3. Détection des conflits

### Produits : un vrai verrou anti-collision
Chaque produit porte désormais un numéro de **version**, invisible dans
l'interface, qui augmente à chaque modification. Quand un Poste Client
renvoie une modification faite hors-ligne, il indique la version qu'il
avait lue au moment de modifier. Si cette version ne correspond plus à
celle du Serveur (parce qu'un autre poste a modifié ce produit entre-temps),
le Serveur **refuse** la modification au lieu de l'appliquer à l'aveugle :
elle part dans la file de conflits, et le produit garde la valeur la plus
récente sur le Serveur.

C'est ce mécanisme qui a été testé et validé : deux postes qui modifient le
même produit pendant qu'un des deux est hors-ligne ne peuvent plus
s'écraser silencieusement l'un l'autre.

### Autres cas de conflit
Une action hors-ligne peut aussi être refusée par le Serveur pour une
raison "métier" ordinaire (le produit visé a été supprimé entre-temps, un
nom en double existe déjà...). Ces cas partent aussi automatiquement dans
la file de conflits, avec le message exact renvoyé par le Serveur.

### Résolution (écran Synchronisation)
Un administrateur peut, pour chaque conflit en attente :
- **Ignorer** : la modification faite hors-ligne est abandonnée, la version
  du Serveur est conservée (et la copie locale est immédiatement
  rafraîchie pour refléter ce choix) ;
- **Réessayer** : à utiliser après avoir corrigé la situation à l'origine
  du conflit (par exemple renommé un produit en double directement sur le
  Serveur) — l'action est remise dans la file d'attente et retentée au
  prochain cycle de synchronisation.

---

## 4. Cas particulier des « clients » (fiches client)

Dans cette version de NyvoraStock, un client n'a **pas d'identifiant stable** :
son numéro affiché dans l'API correspond simplement à sa **position** dans
la liste au moment où elle est chargée (ce n'est pas un bug introduit par
cette mise à jour, c'est ainsi que `sauvegarder_clients()`/`charger_clients()`
fonctionnent déjà). Si d'autres postes ajoutent ou suppriment des clients
pendant qu'un poste est hors-ligne, cette numérotation peut changer.

Conséquence assumée : **créer un nouveau client hors-ligne fonctionne
normalement** (et tout ce qu'on ajoute ensuite à ce même client, tant qu'on
reste hors-ligne, reste cohérent). En revanche, **modifier, supprimer, ou
ajouter un achat/paiement à un client qui existait déjà avant la coupure**
part automatiquement dans la file de conflits pour vérification manuelle,
plutôt que de risquer de modifier le mauvais client par erreur de
position une fois reconnecté.

Si ce cas se présente souvent en pratique, la vraie solution de fond serait
de donner aux clients un identifiant stable (comme les produits) — un
changement plus profond, volontairement laissé de côté ici pour ne pas
complexifier une base de code déjà conséquente sans nécessité immédiate.

---

## 5. L'écran « Synchronisation » (bandeau en bas de l'écran)

Un bandeau apparaît automatiquement en bas de la fenêtre **uniquement sur un
Poste Client**, et seulement quand il y a quelque chose à signaler :
- **rouge**, "connexion au Poste Serveur perdue" : le poste travaille en
  local, avec le nombre d'actions en attente d'envoi ;
- **bleu**, "reconnecté — en attente de validation par le Poste Serveur" :
  la file d'attente a bien été déposée en demande de validation (voir §5bis
  ci-dessous), mais aucun administrateur ne l'a encore Acceptée ou Rejetée ;
- **orange**, "reconnecté — synchronisation en cours" : la demande vient
  d'être Acceptée et la file d'attente est en train d'être renvoyée au
  Serveur ;
- **rouge**, "N conflit(s) à valider" : cliquer sur le bandeau ouvre la
  liste des conflits avec les boutons Ignorer / Réessayer (voir §3).

Rien ne s'affiche quand tout est synchronisé et connecté — et rien ne
s'affiche jamais sur un Poste Serveur.

---

## 5bis. Validation de reconnexion (Accepter / Rejeter depuis le Poste Serveur)

**Comportement à partir de cette mise à jour : un Poste Client qui retrouve
la connexion avec des modifications faites hors-ligne ne les renvoie plus
tout seul.** Il dépose d'abord une **demande de validation** auprès du Poste
Serveur, et attend la décision explicite d'un administrateur avant que quoi
que ce soit ne soit réellement appliqué au Serveur.

Concrètement, dès qu'un Poste Client redevient joignable et que sa file
d'attente (`sync_outbox`) n'est pas vide :
1. il envoie au Poste Serveur le nom de la machine (son *hostname*), le
   nombre de modifications en attente, un résumé agrégé lisible (ex. « 3
   produit(s) ajouté(s), 1 mouvement(s) de stock ajouté(s) »), **et
   désormais le détail complet, modification par modification** (ex. «
   Produit « Chaise en bois » ajouté », « Entrée de stock : 10 sur « Table
   basse » »...) ;
2. le Poste Serveur enregistre cette demande (statut `en_attente`) et fait
   apparaître **une notification** dans son centre de notifications
   (catégorie « SYNCHRONISATION »), ainsi qu'**un bandeau dédié**, visible
   uniquement des comptes Administrateur : un clic sur ce bandeau ouvre
   directement **Gestion des comptes**, qui est désormais le SEUL endroit où
   se traitent ces demandes — chacune y est affichée avec son détail complet
   (repliable) et deux boutons : **Accepter** / **Rejeter** ;
3. tant qu'aucune décision n'est prise, le Poste Client attend (bandeau bleu,
   voir §5) — s'il redevient hors-ligne puis se reconnecte de nouveau sans
   qu'une décision ait été prise, il renouvelle simplement la même demande
   (comptage et détail mis à jour), sans créer de notification
   supplémentaire ;
4. si l'administrateur clique **Accepter** (depuis Gestion des comptes), le
   Poste Client concerné le détecte au cycle suivant de son thread de fond
   (quelques secondes) et rejoue alors sa file d'attente **normalement**,
   avec exactement les mêmes vérifications anti-collision qu'avant cette
   mise à jour (voir §3) : un vrai conflit survenu entre-temps part quand
   même dans la file de conflits plutôt que d'être appliqué à l'aveugle ;
5. si l'administrateur clique **Rejeter** (depuis Gestion des comptes), les
   modifications ne sont **jamais** envoyées au Serveur : elles basculent
   directement dans les conflits **locaux du Poste Client** (avec le motif
   « Rejeté par un administrateur du Poste Serveur lors de la validation de
   reconnexion »), consultables et traitables (Ignorer / Réessayer) depuis
   l'écran Synchronisation habituel de ce poste (voir §3).

Gestion des comptes conserve aussi, dans une section séparée en lecture
seule, les demandes déjà traitées récemment (Acceptées/Rejetées, avec leur
détail et qui a décidé) — un historique consultable, pas seulement l'instant
de la décision.

Cette notification/demande n'est déclenchée **que** s'il y a effectivement
quelque chose de nouveau à faire valider : une simple reconnexion sans
modification en attente ne génère jamais de demande ni de notification.

Le bouton "Forcer la synchronisation" (déjà présent sur le Poste Client)
suit désormais le même chemin : il dépose/renouvelle une demande de
validation au lieu de renvoyer directement la file d'attente.

**Portée volontairement limitée** : le bouton *Réessayer* d'un conflit déjà
existant (§3) continue, lui, à renvoyer directement l'action corrigée dès
que le Serveur est joignable, sans repasser par une nouvelle demande de
validation — il s'agit là d'une action ponctuelle et déjà décidée
manuellement par un utilisateur, pas d'une reconnexion en masse.

---

## 6. Se connecter hors-ligne — et le compromis de sécurité que ça implique

Pour qu'un utilisateur puisse ouvrir l'application et se connecter même si
son poste est hors-ligne **dès le démarrage** (portable resté éteint
pendant le trajet, par exemple), chaque Poste Client conserve une copie
locale de la liste des comptes, **y compris leur mot de passe salé et
haché** (jamais en clair). Cette copie est mise à jour automatiquement,
discrètement, chaque fois qu'un **administrateur** se connecte à ce poste
alors qu'il est en ligne.

**Compromis à connaître :** un poste client qui a déjà vu un administrateur
s'y connecter conserve donc, dans son propre fichier `data/gestock.db`, une
empreinte (salée) du mot de passe de tous les comptes de l'entreprise — pas
seulement du sien. C'est un compromis courant pour ce type de
fonctionnement hors-ligne, mais il mérite d'être connu : si un poste client
est volé ou compromis, ces empreintes salées pourraient en théorie faire
l'objet d'une tentative de cassage hors-ligne (plus difficile qu'un mot de
passe en clair, mais pas impossible avec un mot de passe faible — d'où
l'importance des règles de robustesse déjà en place, voir `SECURITE.md`).

Si ce compromis n'est pas acceptable pour votre usage, la connexion
hors-ligne peut être désactivée en retirant `"/api/auth/login"` de
`PREFIXES_AUTH_HORS_LIGNE` dans `server.py` — dans ce cas, un poste déjà
hors-ligne au démarrage ne pourra plus se connecter tant que le Serveur
n'est pas joignable (mais un poste dont la session était déjà ouverte
continuera de fonctionner normalement en secours local).

---

## 7. Avant de déployer sur les postes réels

Cette fonctionnalité touche au cœur de l'application (comment chaque
action est enregistrée). Le socle (file d'attente, rejeu, conflits) a été
testé de bout en bout avec deux instances séparées (créations,
modifications, mouvements de stock liés à un produit créé hors-ligne,
conflit de version réel, résolution par l'admin). **La validation de
reconnexion (§5bis) est plus récente** : sa logique de dépôt/dédoublonnage/
décision est couverte par `test_validation_reconnexion.py`, mais testez-la
explicitement avec deux véritables machines (points 4 à 7 ci-dessous)
avant tout déploiement large — **testez d'abord avec 1-2 postes non
critiques** :

1. Installez le Poste Serveur comme d'habitude.
2. Installez le nouveau Poste Client (reconstruit avec
   `CONSTRUIRE_EXE_CLIENT.bat` — il embarque maintenant `frontend.html` et
   les mêmes dépendances que le Serveur, plus volumineux qu'avant, c'est
   normal).
3. Avec le Poste Client connecté, faites-le se connecter une fois avec un
   compte **administrateur** (nécessaire pour amorcer la copie locale des
   comptes — voir §6).
4. Coupez le réseau du Poste Client (Wi-Fi, câble...) et vérifiez que vous
   pouvez toujours ajouter un produit, faire un mouvement de stock, etc.
5. Rebranchez le réseau : sur le Poste Client, le bandeau doit passer au
   bleu « en attente de validation par le Poste Serveur » — **il ne doit
   PAS redevenir invisible tout seul**. Sur le Poste Serveur, vérifiez
   qu'une notification et un bandeau dédié signalent la demande ; cliquez
   sur ce bandeau pour ouvrir **Gestion des comptes**, vérifiez que le
   détail complet des modifications faites hors-ligne y est bien affiché
   (dépliable), cliquez Accepter et vérifiez que les actions faites
   hors-ligne arrivent bien quelques secondes plus tard (et que le bandeau
   du Poste Client redevient invisible à ce moment-là).
6. Testez volontairement un conflit : modifiez un même produit sur le
   Serveur pendant que le Client est hors-ligne et modifie ce même produit
   → au retour de connexion puis après Acceptation de la demande de
   validation, vérifiez que le conflit apparaît dans le bandeau plutôt que
   d'écraser silencieusement une des deux modifications.
7. Testez aussi le **Rejet** : refaites une modification hors-ligne, puis
   cliquez Rejeter depuis Gestion des comptes sur le Poste Serveur →
   vérifiez qu'elle apparaît dans les conflits du Poste Client (et non sur
   le Serveur) avec le motif « Rejeté par un administrateur du Poste
   Serveur... ».

---

## 8. Détails techniques (pour qui reprend ce code)

- `db.py` : nouvelles tables `sync_outbox` (file d'attente), `sync_conflits`
  (conflits en attente de décision), `sync_id_map` (correspondance entre id
  provisoires et id définitifs), `sync_validations` (demandes de validation
  de reconnexion, voir §5bis) ; nouvelle colonne `version` sur `produits` ;
  nouvelle colonne `details` (JSON) sur `sync_validations` — liste, une
  entrée par modification, du détail construit par `_details_outbox()`
  côté `server.py` (en plus du `resume` agrégé déjà existant) ; migrée
  automatiquement (`_migrer_colonne_details_validations`), une demande
  déposée avant cette colonne garde `details` vide et l'écran Gestion des
  comptes retombe alors sur `resume`.
- `server.py` :
  - `MODE` / `ADRESSE_SERVEUR_DISTANT` (variables d'environnement
    `NYVORA_MODE` / `NYVORA_SERVEUR_DISTANT`, positionnées par
    `launcher_client.py`) ;
  - `synchronisation_hors_ligne_middleware` : le "proxy + secours local"
    décrit en §1 ;
  - `next_id()` attribue des id **provisoires** (≥ 900 000 000) aux
    enregistrements créés hors-ligne, pour ne jamais entrer en collision
    avec un id définitif attribué par le Serveur ;
  - `_executer_synchronisation()` : rejoue la file d'attente, gère le
    remappage d'id (`_remapper_id_si_creation`) y compris pour les
    opérations encore en attente qui référencent un id provisoire tout
    juste remplacé (ex : un mouvement de stock créé hors-ligne juste après
    le produit qu'il concerne) — n'est plus appelée automatiquement à la
    reconnexion (voir point suivant) ;
  - `_resume_outbox()` (résumé agrégé, ex. « 3 produit(s) ajouté(s) ») et,
    depuis cette mise à jour, `_decrire_operation_horsligne()` /
    `_details_outbox()` : construisent respectivement la description d'UNE
    modification (ex. « Produit « Chaise en bois » ajouté ») et la liste
    complète correspondant à la file d'attente actuelle — jointe à la
    demande de validation pour affichage détaillé dans Gestion des comptes ;
  - `_demander_validation_synchronisation()` / `_verifier_validation_en_cours()`
    / `_rejeter_localement_la_file_dattente()` : le nouveau garde-fou décrit
    en §5bis. C'est désormais uniquement `_verifier_validation_en_cours()`
    (une fois la demande Acceptée) qui appelle `_executer_synchronisation()` ;
  - endpoints `/api/horsligne/etat`, `/api/horsligne/forcer`,
    `/api/horsligne/conflits`, `/api/horsligne/conflits/{id}/ignorer`,
    `/api/horsligne/conflits/{id}/reessayer` : jamais transmis au Serveur,
    toujours traités localement ;
  - endpoints `/api/horsligne/demandes-validation` (création — tout
    utilisateur connecté, avec désormais le champ `details` — et liste —
    administrateurs), `.../{id}` (statut, interrogé par le Poste Client),
    `.../{id}/accepter` et `.../{id}/rejeter` (administrateurs) : à la
    différence des endpoints ci-dessus, ceux-ci sont conçus pour être
    appelés **à distance** par un Poste Client (via `_url_distante`), donc
    ils s'exécutent réellement sur la machine qui les reçoit — le Poste
    Serveur, puisque c'est lui que le Client appelle explicitement ;
  - `/api/horsligne/comptes-sync` : seule route qui expose les mots de
    passe salés/hachés (voir §6), réservée aux administrateurs.
- `frontend.html` :
  - bandeau + écran de conflits (Poste Client) — inchangé, ajouté en toute
    fin de fichier, indépendant du reste de l'interface ;
  - `view_comptes()` (page **Gestion des comptes**) : contient désormais
    aussi la liste des demandes de validation de reconnexion — en attente
    (avec détail dépliable et boutons Accepter/Rejeter, voir
    `syncValidationCard()`) et récemment traitées (historique en lecture
    seule) — chargée en même temps que les comptes et les demandes
    d'inscription/mot de passe ;
  - le bandeau `#vr-bandeau` (Poste Serveur, réservé aux administrateurs,
    ajouté en toute fin de fichier) ne fait plus qu'indiquer qu'il y a une
    demande à traiter : un clic ouvre directement Gestion des comptes au
    lieu d'un popup séparé — c'est désormais le SEUL endroit où
    Accepter/Rejeter.
- `launcher_client.py` : démarre désormais sa propre instance locale du
  serveur (thread + `uvicorn`, même principe que `launcher_serveur.py`) au
  lieu de pointer directement vers le Serveur distant.
- `test_validation_reconnexion.py` : test de non-régression dédié au flux
  de validation de reconnexion (dépôt, dédoublonnage, droits, Accepter,
  Rejeter) — à exécuter avec `python3 test_validation_reconnexion.py`. Ce
  test couvre le dépôt/dédoublonnage/décision mais pas encore
  spécifiquement le champ `details` (optionnel côté API, la demande reste
  valide sans lui) : à garder en tête si ce test est étendu.

---

## 9. Correctif — doublons de demandes de validation (15/09/2026)

**Symptôme observé** : dans Gestion des comptes / Journal d'activités, un
même poste pouvait se retrouver avec **deux demandes de validation
successives au détail strictement identique** (mêmes produits/catégories,
mêmes horodatages), acceptées séparément à quelques minutes d'intervalle.

**Cause** : `_verifier_validation_en_cours()` effaçait la mémoire locale
« une demande est en cours » **dès** réception du statut `acceptee`,
**avant** que `_executer_synchronisation()` ait fini de renvoyer la file
d'attente au Poste Serveur. Si ce renvoi était interrompu en cours de
route (coupure réseau transitoire touchant ne serait-ce qu'une seule
opération sur plusieurs), le Poste Client perdait toute trace que cette
demande avait déjà été Acceptée : au tour suivant de la boucle de fond, il
constatait juste « file d'attente non vide, rien en mémoire » et
redéposait — à tort — une **toute nouvelle** demande de validation pour
les **mêmes** modifications. Côté Poste Serveur, la précédente n'étant
plus `en_attente` (déjà `acceptee`), le dédoublonnage de
`validations_creer_ou_maj()` (qui ne fusionne que les demandes encore
`en_attente` d'un même poste) ne la retrouvait pas : une deuxième ligne
(et une deuxième notification) étaient créées pour un lot déjà autorisé.

**Correctif** (`server.py`) :
- `_demander_validation_synchronisation()` refuse désormais de déposer une
  nouvelle demande tant que la dernière connue reste mémorisée comme
  `"acceptee"` (rejeu pas encore confirmé terminé) ;
- `_verifier_validation_en_cours()` ne remet plus `_DEMANDE_VALIDATION_LOCALE`
  à zéro dès l'acceptation : elle garde `statut = "acceptee"` jusqu'à ce que
  `db.outbox_compter_en_attente() == 0` confirme que tout a bien été
  rejoué (avec succès ou basculé en conflit) ;
- `_boucle_synchronisation_arriere_plan()` reconnaît ce cas et **retente
  directement `_executer_synchronisation()`** au tour suivant, sans jamais
  redéposer de demande pour les mêmes modifications déjà autorisées ;
- `/api/horsligne/etat` calcule `validationEnAttente` à partir du statut
  réel (`"en_attente"`) plutôt que de la seule présence d'un id, pour que
  le bandeau (bleu « en attente d'un administrateur » / orange
  « synchronisation en cours ») reste correct pendant cette phase.

**Test de non-régression dédié** : `test_correctif_doublons_validation.py`
— simule une coupure réseau survenant *après* l'Acceptation par un
administrateur mais *pendant* le rejeu, et vérifie qu'une seule demande de
validation est jamais déposée pour un même lot de modifications (exécuté
contre l'ancien code, ce test échoue et reproduit fidèlement le doublon
observé). À exécuter avec `python3 test_correctif_doublons_validation.py`.

### 9.1 Complément — survie à un redémarrage, et bouton « Forcer »

Le correctif ci-dessus gardait la mémoire « déjà acceptée » **uniquement en
RAM** (`_DEMANDE_VALIDATION_LOCALE`). Deux angles morts restaient donc
possibles :

- **Redémarrage du Poste Client** survenant après l'acceptation mais avant
  la fin confirmée du rejeu (coupure de courant, redémarrage Windows...) :
  la mémoire RAM est réinitialisée, le même doublon peut se reproduire.
- **Bouton « Forcer la synchronisation »** (`/api/horsligne/forcer`) : après
  l'ajout du garde-fou anti-doublon, ce bouton ne faisait plus rien du tout
  (silencieusement) si une demande restait « acceptée mais pas rejouée »,
  puisqu'il appelait directement `_demander_validation_synchronisation()`.

**Correctif** :
- toute la décision « que faire de la file d'attente locale ? » est
  désormais centralisée dans une seule fonction,
  `_synchroniser_ou_demander_validation()`, réutilisée par la boucle de
  fond, par `_marquer_en_ligne()` (reconnexion automatique) **et** par
  `/api/horsligne/forcer` — un seul endroit à maintenir, plus de risque
  qu'un appelant oublie le cas « déjà accepté, à rejouer » ;
- l'état « acceptée, rejeu pas confirmé terminé » est en plus persisté sur
  disque via `db.kv_set_text("horsligne_demande_acceptee_a_rejouer", "1")`
  (effacé dès que `db.outbox_compter_en_attente() == 0`) ; la boucle de
  fond le relit au démarrage du processus pour restaurer la mémoire perdue
  après un redémarrage.

### 9.2 Complément — doublons côté DONNÉES (pas seulement la demande)

Distinct du bug ci-dessus : si le réseau coupe **juste après** que le
Serveur a reçu et exécuté avec succès une écriture rejouée (produit,
mouvement de stock, document...) mais **avant** que la réponse revienne au
Poste Client, celui-ci ne peut pas savoir si ça a marché et retente —
créant cette fois un **doublon de la donnée elle-même** (ex. un mouvement
de stock compté deux fois), pas seulement de la demande de validation.
`/api/mouvements` notamment n'a, à la différence de `/api/produits` (nom en
double détecté), aucune protection métier contre une resoumission exacte.

**Correctif** — clé d'idempotence :
- chaque opération mise en file d'attente (`db.outbox_ajouter`) reçoit,
  UNE SEULE FOIS, une clé aléatoire stable (`sync_outbox.cleIdempotence`,
  32 caractères hexadécimaux) — réutilisée pour toutes les tentatives de
  rejeu de cette même opération, y compris après un remappage d'id ou un
  redémarrage du Poste Client ;
- `_executer_synchronisation()` l'envoie dans l'en-tête `Idempotency-Key` ;
- le nouveau middleware `idempotence_rejeu_horsligne()` (déclaré en
  dernier, donc le plus extérieur de tous) mémorise, dans la table
  `sync_idempotence`, la réponse de toute écriture réussie (< 300) associée
  à cette clé ; toute requête ultérieure avec la même clé reçoit
  directement cette réponse mémorisée, **sans jamais rappeler le
  gestionnaire de route** — donc sans jamais rejouer l'écriture. Les
  réponses d'échec (409, 404, 401...) ne sont volontairement pas
  mémorisées : `_executer_synchronisation()` en fait déjà des culs-de-sac
  (conflit) qui ne sont jamais renvoyés une deuxième fois avec la même clé
  par le chemin automatique, et mémoriser un 401 transitoire figerait à
  tort un échec qui aurait pu réussir au coup suivant avec un jeton frais ;
- entièrement invisible/inoffensif pour le reste du trafic (frontend
  normal, toute autre intégration), qui n'envoie jamais cet en-tête ;
- migration automatique (`db._migrer_colonne_idempotence_outbox()`) pour
  les bases déjà déployées : ajoute la colonne et génère une clé pour
  toute opération déjà en file d'attente au moment de la mise à jour.

**Test de non-régression dédié** :
`test_correctif_doublons_donnees_idempotence.py` — confirme d'abord que le
risque est réel (sans la clé, une requête rejouée crée bien deux
mouvements de stock distincts), puis qu'avec la clé, une seule écriture a
lieu et la deuxième requête reçoit la réponse mémorisée de la première. À
exécuter avec `python3 test_correctif_doublons_donnees_idempotence.py`.
