# NyvoraStock — Version réseau (plusieurs postes, mêmes données)

Cette version permet à plusieurs postes de l'entreprise de travailler sur
**les mêmes données en temps réel** : un PC joue le rôle de "Serveur"
(il garde la base `data/gestock.db`), les autres PC sont des "Client" et se
connectent à lui par le réseau local (même Wi-Fi / même câblage).

```
        [ Poste Serveur ]              [ Poste Client 1 ]
        héberge les données   <------>   se connecte au Serveur
        doit rester allumé               par son adresse IP

                                          [ Poste Client 2 ]
                                     <------>  ...etc
```

## Étape 1 — Une seule fois : préparer le PC de construction

1. Installe **Python** (3.11 ou 3.12) : https://python.org/downloads
   → coche **"Add python.exe to PATH"** pendant l'installation.
2. Garde ce dossier complet `NyvoraStock` sur ce PC.

## Étape 2 — Construire les deux applications

Double-clique sur :
- **`CONSTRUIRE_EXE_SERVEUR.bat`** → produit `dist_serveur\NyvoraStock-Serveur.exe`
- **`CONSTRUIRE_EXE_CLIENT.bat`** → produit `dist_client\NyvoraStock-Client.exe`

(Tu peux construire les deux depuis le même PC, pas besoin de refaire
l'installation de Python pour chacun.)

## Étape 3 — Installer le Poste Serveur

1. Choisis **un seul PC** de l'entreprise qui restera allumé pendant les
   heures de travail (ex. le PC du bureau, une caisse principale).
2. Copie tout le dossier `dist_serveur` (le `.exe` **et** le dossier `data`
   juste à côté) sur ce PC — par exemple sur le Bureau.
3. Double-clic sur `NyvoraStock-Serveur.exe`.
   - Une fenêtre affiche l'**adresse IP** à donner aux autres postes
     (aussi enregistrée dans `ADRESSE_DU_SERVEUR.txt`, à côté de l'exe).
   - L'application s'ouvre normalement sur ce poste aussi — il peut être
     utilisé comme un poste de travail en plus d'héberger les données.

Première connexion sur ce poste :
- **Identifiant** : `admin` / **Mot de passe** : `admin123` (à changer tout
  de suite).
- L'application demande une **clé de licence** au premier lancement (voir
  **[LICENCE_README.md](LICENCE_README.md)**). Chaque ordinateur a sa propre
  clé : celle-ci est la clé du Poste Serveur ; chaque Poste Client activera
  la sienne (étape 4).

## Étape 4 — Installer chaque Poste Client

1. Copie `NyvoraStock-Client.exe` sur chaque autre poste (un dossier `data`
   sera créé automatiquement à côté de l'exe au premier lancement — voir
   la note ci-dessous).
2. Double-clic dessus. Au tout premier lancement, une petite fenêtre
   demande l'**adresse IP du Poste Serveur** (celle affichée à l'étape 3).
3. Une fois saisie, l'application s'ouvre et affiche exactement les mêmes
   données que le Poste Serveur — ajouts, ventes, alertes, tout se
   synchronise en temps réel entre tous les postes.

L'adresse est mémorisée : les lancements suivants s'y reconnectent
automatiquement.

> **Nouveau : ce poste continue de fonctionner même hors-ligne.** Si un
> Poste Client perd la connexion au Poste Serveur (Wi-Fi coupé, portable
> sorti du réseau...), il continue de fonctionner sur une copie locale des
> données (dossier `data` créé à côté de l'exe) et renvoie automatiquement
> au Serveur tout ce qui a été fait dès que la connexion revient. Un
> bandeau discret prévient quand c'est le cas. Voir
> **[SYNCHRONISATION_HORS_LIGNE.md](SYNCHRONISATION_HORS_LIGNE.md)** pour le
> détail du fonctionnement et ses limites volontaires (comptes, licence et
> paramètres restent des actions en ligne uniquement).

## Points importants

- **Le Poste Serveur doit rester allumé** pendant que les Postes Client
  travaillent : c'est lui qui garde les données de référence partagées, et
  c'est là que les comptes, la licence et les paramètres se gèrent. S'il
  s'éteint, les Postes Client basculent automatiquement en secours local
  (voir [SYNCHRONISATION_HORS_LIGNE.md](SYNCHRONISATION_HORS_LIGNE.md)) le
  temps qu'il revienne — mais il doit être rallumé pour que tout se
  resynchronise et pour toute action administrative.
- Tous les postes doivent être sur **le même réseau local** (même Wi-Fi
  d'entreprise, ou même câblage) — pas besoin d'internet, tout passe par le
  réseau local.
- Si l'adresse IP du Poste Serveur change (redémarrage du routeur, autre
  réseau Wi-Fi), relance `NyvoraStock-Serveur.exe` pour voir sa nouvelle
  adresse, puis ressaisis-la sur un Poste Client via son fichier
  `serveur_nyvorastock.json` (supprime-le à côté de l'exe pour qu'il la
  redemande au prochain lancement) — ou demande-moi une option "changer de
  serveur" dans le menu de l'application si tu veux éviter cette étape
  manuelle.
- Réseau de confiance uniquement (Wi-Fi d'entreprise protégé, pas un réseau
  public) : le Poste Serveur devient accessible à toute machine sur le même
  réseau une fois `NYVORA_STOCK_HOST=0.0.0.0` actif (comportement par
  défaut de `NyvoraStock-Serveur.exe`).

## Pour reconstruire après une mise à jour

Si tu modifies `server.py`, `frontend.html` ou `db.py`, relance simplement
les deux `.bat` : ils reconstruisent des `.exe` à jour. Le dossier `data`
du Poste Serveur (ses vraies données) n'est jamais touché par une
reconstruction — pense juste à ne pas écraser `dist_serveur\data` avec un
dossier `data` vide en recopiant par-dessus.
