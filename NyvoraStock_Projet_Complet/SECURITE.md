# Renforcement sécurité & performance — NyvoraStock

Ce document résume les changements apportés à `server.py` et `db.py` pour
protéger l'application contre le piratage et les erreurs, et la rendre plus
rapide. Rien n'a été retiré : toutes les fonctionnalités existantes
continuent de marcher exactement pareil, juste plus protégées.

> **Note d'organisation** — le serveur a été découpé : ce qui était dans
> `server.py` vit maintenant dans le paquet `app/` (voir README.md).
> Les mécanismes décrits ci-dessous n'ont pas changé, seuls leurs fichiers
> d'accueil ont bougé (`app/core.py`, `app/main.py`, `app/services/...`).

## 🔑 Secrets : plus aucun mot de passe ni clé dans le code source

**Avant**, deux secrets réels étaient écrits en clair dans les sources :

| Secret | Était dans | Conséquence |
|---|---|---|
| Clé de signature des licences | `licence.py` | n'importe qui ayant le code pouvait **fabriquer ses propres licences valides** |
| Mot de passe d'application Gmail | `server.py` | accès en lecture/écriture à la boîte `nyvorastock@gmail.com` |

**Maintenant**, ils sont résolus à l'exécution par `secret_store.py`, dans
cet ordre :

1. la variable d'environnement du même nom ;
2. le fichier local `data/secrets.env` (ignoré par git, jamais commité) ;
3. `<ressources embarquées>/secrets.env` quand l'application tourne empaquetée.

### Mise en place sur un nouveau poste

```bash
python outils_secrets.py init      # génère la clé de licence
python outils_secrets.py set NYVORA_EMAIL_APP_PASSWORD <mot-de-passe-application>
python outils_secrets.py status    # vérifie sans jamais afficher les valeurs
```

Voir `secrets.env.example` pour la description de chaque entrée.

> ⚠️ **Sauvegarde `data/secrets.env` dans un gestionnaire de mots de passe.**
> Perdre la clé de signature = ne plus pouvoir vérifier une seule des
> licences déjà vendues.

### Rotation de la clé de licence

```bash
python outils_secrets.py rotate-licence
```

L'ancienne clé bascule dans `NYVORA_LICENCE_SECRET_PRECEDENT` : elle reste
acceptée **en vérification** (les licences déjà vendues continuent de
fonctionner) mais n'est plus jamais utilisée pour en **fabriquer** de
nouvelles. Retirer cette ligne une fois tous les clients migrés.

La clé qui se trouvait dans le code source a déjà été tournée de cette
façon. Comme elle a été exposée, considérez-la comme compromise : toute
licence qu'elle a signée doit être remplacée, puis
`NYVORA_LICENCE_SECRET_PRECEDENT` supprimé.

> ⚠️ **Le mot de passe Gmail qui était dans le code doit être révoqué** sur
> https://myaccount.google.com/apppasswords et remplacé par un nouveau : il
> a circulé dans toutes les copies du code source déjà distribuées.

### Construction des exécutables

`CONSTRUIRE_EXE_CLIENT.bat` et `CONSTRUIRE_EXE_SERVEUR.bat` refusent
désormais de construire si aucune clé de licence n'est configurée — sinon
l'exécutable livré rejetterait toutes les licences.

## 🔒 Sécurité

### 1. Protection anti-force-brute (nouveau)
Avant : rien n'empêchait un script d'essayer des milliers de mots de passe
à la suite sur `/api/auth/login`, `/api/auth/register` ou
`/api/auth/forgot-password`.

Maintenant : après **5 échecs** (par adresse IP *et* par identifiant visé)
en moins de 15 minutes, tout nouvel essai est bloqué pendant **5 minutes**
avec une réponse claire (`429 - Trop de tentatives`). Une connexion réussie
efface immédiatement le compteur. Voir `verifier_limite_tentatives()`,
`enregistrer_echec_tentative()` dans `server.py`.

### 2. Mots de passe plus robustes
Le minimum passe de **4 à 8 caractères**, et les mots de passe les plus
évidents (`password`, `12345678`, `admin123`...) sont refusés. La règle est
centralisée dans une seule fonction `valider_mot_de_passe()`, utilisée
partout (création de compte, inscription, mot de passe oublié, changement
de mot de passe) — évite qu'un des 5 endroits l'applique différemment des
autres par erreur future.

### 3. En-têtes de sécurité HTTP (nouveau)
Chaque réponse de l'API inclut maintenant :
- `X-Content-Type-Options: nosniff` — empêche le navigateur de deviner un
  type de fichier dangereux.
- `X-Frame-Options: DENY` — empêche d'intégrer l'app dans une iframe
  invisible sur un site piégé (clickjacking).
- `Referrer-Policy: same-origin` — ne fuite pas l'URL visitée vers
  d'autres sites.
- `Permissions-Policy` — désactive caméra/micro/géolocalisation, inutiles
  ici.
- `Cache-Control: no-store` sur les routes `/api/*` — le navigateur ne
  garde pas en cache des données sensibles (stocks, clients, comptes...).

### 4. CORS resserré
Avant : `allow_origins=["*"]` avec toutes les méthodes et tous les
en-têtes acceptés sans distinction.
Maintenant : méthodes et en-têtes limités à ce dont l'app a réellement
besoin. Les origines restent ouvertes par défaut (nécessaire pour l'usage
documenté où `frontend.html` est ouvert en double-clic), mais peuvent être
restreintes avec la variable d'environnement :
```
NYVORA_STOCK_CORS_ORIGINS=http://localhost:8000,http://192.168.1.10:8000
```
Comme l'authentification utilise un jeton (`Authorization: Bearer ...`) et
non un cookie, il n'y a pas de session automatiquement envoyée par le
navigateur qu'un site tiers pourrait détourner.

### 5. Serveur accessible uniquement en local par défaut
Avant : `uvicorn.run(app, host="0.0.0.0", ...)` — l'API était exposée à
**tout le réseau local** dès le lancement, avec l'utilisateur admin par
défaut (`admin` / `admin123`) et sans protection anti-force-brute.
Maintenant : `127.0.0.1` par défaut (accessible uniquement depuis cet
ordinateur). Si l'équipe a vraiment besoin d'un accès réseau partagé,
définir `NYVORA_STOCK_HOST=0.0.0.0` explicitement — un message d'avertissement
s'affiche alors au démarrage pour le rappeler.

### 6. Taille de requête limitée (nouveau)
Les imports de PDF d'en-tête (et toute autre requête) sont désormais
limités à **25 Mo**, pour empêcher qu'un envoi volontairement énorme
sature la mémoire du serveur.

### 7. Erreurs internes qui ne fuitent plus de détails techniques
Un filet de sécurité (`@app.exception_handler(Exception)`) intercepte
maintenant toute erreur imprévue : la trace complète est journalisée côté
serveur pour le diagnostic, mais le client ne reçoit qu'un message
générique — jamais de chemin de fichier, de requête SQL ou de détail
interne.

## ⚡ Performance

### Mode WAL sur la base SQLite
`data/gestock.db` passe en mode **WAL** (Write-Ahead Logging) avec
`synchronous = NORMAL` — le réglage recommandé par SQLite lui-même pour ce
mode. Concrètement : une lecture (ouvrir la liste des produits, par
exemple) n'attend plus qu'une écriture en cours se termine, et
inversement. L'application reste réactive même quand plusieurs personnes
l'utilisent en même temps sur le même dossier `data/`.

## 🛡️ Stabilité

### Une seule instance à la fois (nouveau)
Double-cliquer plusieurs fois sur l'icône (par impatience, l'ouverture
prenant quelques secondes) lançait auparavant **un processus par clic**,
chacun essayant de démarrer son propre serveur sur le même port — ce qui
provoquait des erreurs difficiles à diagnostiquer (serveur qui ne répond
pas, fenêtre vide, port déjà utilisé). `launcher_client.py` et
`launcher_serveur.py` réservent désormais chacun un verrou dès leur tout
premier instant d'exécution : si l'application est déjà ouverte (ou en
train de s'ouvrir), un message l'indique clairement et le nouveau clic
n'a plus aucun effet indésirable, au lieu de démarrer un second serveur en
silence.

## Ce qui n'a PAS changé
- Le format des données, les endpoints, le comportement fonctionnel : tout
  reste identique.
- Le compte par défaut reste `admin` / `admin123` au tout premier
  lancement — **pensez à le changer immédiatement**, comme le rappelle déjà
  le README.

## Recommandations pour la suite
1. **Changez le mot de passe admin par défaut** dès le premier lancement.
2. Si vous distribuez l'app en `.exe`, **recompilez-la** avec la commande
   `pyinstaller` du README : l'exécutable dans `dist/` a été construit
   avant ces changements et ne les contient pas encore.
3. Envisagez de chiffrer le disque du poste qui héberge `data/gestock.db`
   si l'ordinateur peut être volé (protection au repos, complémentaire à
   celle de l'application).
4. Faites des sauvegardes régulières (`Paramètres → Sauvegardes`) — la
   fonctionnalité existait déjà et n'a pas été modifiée.
