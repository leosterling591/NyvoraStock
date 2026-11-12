import 'dart:async';
import 'dart:io';
import 'dart:math' as math;

import 'package:flutter/widgets.dart';

import '../core/api.dart';
import '../core/i18n.dart';
import '../core/models.dart';
import '../core/storage.dart';
import 'donnees.dart';

enum Phase { demarrage, configuration, licence, connexion, application }

/// Pourquoi l'écran de licence est affiché (code renvoyé par le serveur avec le 402).
class InfoLicence {
  const InfoLicence({required this.code, this.message});
  final String code;
  final String? message;

  bool get licenceServeur => code == 'LICENCE_INVALIDE';
  bool get expiree => code == 'LICENCE_POSTE_EXPIREE';
}

class FiltreProduits {
  String q = '';
  String categorie = '';
}

/// État global : session, données du stock (miroir de loadAll() du poste) et
/// synchronisation en temps réel avec le Poste Serveur.
class AppState extends ChangeNotifier with WidgetsBindingObserver {
  AppState(this.reglages) : api = ApiClient(reglages) {
    api.surSessionExpiree = () => deconnecter(message: tr('Session expirée. Merci de vous reconnecter.'), appelServeur: false);
    api.surLicenceRefusee = _licenceRefusee;
    langue.value = reglages.langue;
    WidgetsBinding.instance.addObserver(this);
  }

  final Reglages reglages;
  final ApiClient api;

  Phase phase = Phase.demarrage;
  InfoLicence? infoLicence;
  String? messageConnexion;
  String utilisateur = '';
  String role = '';
  bool get estAdmin => role == 'Administrateur';

  List<Produit> produits = [];
  List<Categorie> categories = [];
  List<Fournisseur> fournisseurs = [];
  List<Client> clients = [];
  List<Alerte> alertes = [];
  StatsTableauDeBord stats = const StatsTableauDeBord();
  Map<String, dynamic> configEntreprise = {};
  int notificationsNonLues = 0;

  bool donneesChargees = false;
  bool serveurInjoignable = false;
  String? erreurChargement;

  /// Données affichées depuis la copie locale, en attendant la première réponse du Poste Serveur.
  bool donneesAnciennes = false;

  /// Incrémenté à chaque changement côté serveur : les écrans qui chargent leurs propres données s'y abonnent.
  int versionDonnees = 0;
  int _versionSync = -1;

  /// Version de synchronisation du serveur couverte par les données en mémoire.
  int _versionChargee = -1;

  String route = 'dashboard';
  final FiltreProduits filtreProduits = FiltreProduits();

  bool _auPremierPlan = true;
  int _generationSync = 0;
  Timer? _minuterieNotifications;
  Future<void>? _chargeEnCours;
  Future<void>? _prochaineCharge;
  bool _dernierChargementReussi = false;
  bool _deconnexion = false;

  // JSON reçu par source : une réponse identique n'est ni redécodée ni réaffichée.
  final Map<Source, String> _brut = {};
  late final CacheDonnees _cache = CacheDonnees(Directory('${reglages.dossier.path}/cache_donnees'));
  String get _proprietaireCache => '${reglages.adresseServeur}|$utilisateur';

  List<Alerte>? _alertesActivesDe;
  List<Alerte> _alertesActives = const [];
  List<Alerte> get alertesActives {
    if (!identical(_alertesActivesDe, alertes)) {
      _alertesActivesDe = alertes;
      _alertesActives = alertes.where((a) => a.active).toList();
    }
    return _alertesActives;
  }

  int? get joursLicenceRestants {
    if (reglages.licenceIllimitee) return null;
    final d = DateTime.tryParse(reglages.licenceExpiration ?? '');
    if (d == null) return null;
    return (d.difference(DateTime.now()).inHours / 24).ceil();
  }

  // ---------------------------------------------------------------
  // Démarrage et session
  // ---------------------------------------------------------------
  Future<void> demarrer() async {
    if (reglages.adresseServeur.isEmpty) return _changerPhase(Phase.configuration);
    if (reglages.cleLicence.isEmpty) {
      infoLicence = const InfoLicence(code: 'LICENCE_POSTE_ABSENTE');
      return _changerPhase(Phase.licence);
    }
    final jeton = reglages.jeton;
    if (jeton == null) return _changerPhase(Phase.connexion);
    api.jeton = jeton;
    utilisateur = reglages.utilisateur;
    role = reglages.role;
    // Aucune attente réseau ici : l'application s'ouvre avec la copie locale, le serveur répond ensuite
    // (session expirée ou licence refusée : les rappels de l'ApiClient changent d'écran).
    await _chargerCopieLocale();
    _ouvrirApplication();
    unawaited(_verifierSession());
  }

  Future<void> _chargerCopieLocale() async {
    final copie = await _cache.lire(_proprietaireCache);
    if (copie == null) return;
    _appliquer(copie.$1, copie.$2);
    donneesChargees = true;
    donneesAnciennes = true;
  }

  Future<void> _verifierSession() async {
    try {
      final moi = await api.get('/api/auth/me');
      if (moi is! Map || phase != Phase.application) return;
      final u = '${moi['username'] ?? utilisateur}', r = '${moi['role'] ?? role}';
      if (u == utilisateur && r == role) return;
      utilisateur = u;
      role = r;
      await reglages.definirSession(api.jeton, utilisateur: u, role: r);
      notifyListeners();
    } on ApiException {
      // 401 / 402 : déjà traités par l'ApiClient ; serveur injoignable : bandeau de la boucle de synchronisation.
    } on FormatException {
      // Réponse illisible : sans effet, les données se chargent à part.
    }
  }

  Future<void> enregistrerServeur(String adresse, String nomAppareil) async {
    if (normaliserAdresse(adresse) != reglages.adresseServeur) await _oublierDonnees();
    await reglages.definirAdresseServeur(adresse);
    await reglages.definirNomAppareil(nomAppareil);
  }

  Future<void> apresConfigurationServeur() async {
    _generationSync++;
    phase = Phase.demarrage;
    await demarrer();
  }

  Future<void> activerLicence(String cle) async {
    final cleNormalisee = cle.trim().toUpperCase();
    final etat = await api.post('/api/licence/postes/activer', {'cle': cleNormalisee, 'empreinte': reglages.empreinte});
    final e = etat is Map ? LicenceEtat.fromJson(Map<String, dynamic>.from(etat)) : null;
    await reglages.definirLicence(cleNormalisee, expiration: e?.dateExpiration, illimitee: e?.illimitee ?? false);
    infoLicence = null;
    phase = Phase.demarrage;
    await demarrer();
  }

  Future<void> connecter(String identifiant, String motDePasse) async {
    final r = await api.post('/api/auth/login', {'username': identifiant.trim(), 'password': motDePasse});
    final d = Map<String, dynamic>.from(r as Map);
    api.jeton = '${d['token']}';
    utilisateur = '${d['username']}';
    role = '${d['role']}';
    await reglages.definirSession(api.jeton, utilisateur: utilisateur, role: role);
    messageConnexion = null;
    serveurInjoignable = false;
    _ouvrirApplication();
  }

  Future<void> deconnecter({String? message, bool appelServeur = true}) async {
    if (_deconnexion) return;
    _deconnexion = true;
    try {
      _generationSync++;
      _minuterieNotifications?.cancel();
      if (appelServeur && api.jeton != null) {
        try {
          await api.post('/api/auth/logout');
        } catch (_) {}
      }
      api.jeton = null;
      await reglages.definirSession(null);
      messageConnexion = message;
      await _oublierDonnees();
      if (phase != Phase.licence) _changerPhase(Phase.connexion);
    } finally {
      _deconnexion = false;
    }
  }

  /// Efface les données en mémoire et leur copie locale (déconnexion, changement de serveur).
  Future<void> _oublierDonnees() async {
    _viderDonnees();
    await _cache.vider();
  }

  void _licenceRefusee(ApiException e) {
    _generationSync++;
    _minuterieNotifications?.cancel();
    infoLicence = InfoLicence(code: e.code ?? 'LICENCE_POSTE_ABSENTE', message: e.message);
    _changerPhase(Phase.licence);
  }

  void revenirALaConfiguration() {
    _generationSync++;
    _minuterieNotifications?.cancel();
    _changerPhase(Phase.configuration);
  }

  void _ouvrirApplication() {
    route = 'dashboard';
    _changerPhase(Phase.application);
    chargerTout();
    _demarrerSync();
  }

  void _changerPhase(Phase p) {
    phase = p;
    notifyListeners();
  }

  void _viderDonnees() {
    produits = [];
    categories = [];
    fournisseurs = [];
    clients = [];
    alertes = [];
    stats = const StatsTableauDeBord();
    configEntreprise = {};
    notificationsNonLues = 0;
    donneesChargees = false;
    donneesAnciennes = false;
    _versionSync = -1;
    _versionChargee = -1;
    _brut.clear();
  }

  // ---------------------------------------------------------------
  // Préférences d'affichage
  // ---------------------------------------------------------------
  Future<void> changerTheme(String theme) async {
    await reglages.definirTheme(theme);
    notifyListeners();
  }

  Future<void> changerLangue(String code) async {
    await reglages.definirLangue(code);
    langue.value = code;
    notifyListeners();
    if (phase == Phase.application) chargerTout();
  }

  void allerA(String r) {
    if (route == r) return;
    route = r;
    notifyListeners();
  }

  void voirProduitsDeCategorie(String categorie) {
    filtreProduits
      ..q = ''
      ..categorie = categorie;
    allerA('produits');
  }

  // ---------------------------------------------------------------
  // Chargement des données (équivalent de loadAll())
  // ---------------------------------------------------------------

  /// Recharge depuis le Poste Serveur. [versionCible] (synchronisation) : rien à faire si les données
  /// la couvrent déjà, ce qui évite un second rechargement après une écriture faite sur ce téléphone.
  Future<void> chargerTout({int? versionCible}) {
    if (versionCible != null && _versionChargee >= versionCible) return Future.value();
    final enCours = _chargeEnCours;
    if (enCours != null) {
      if (versionCible != null) return enCours.then((_) => chargerTout(versionCible: versionCible));
      // Demandé pendant un chargement : un seul rechargement de plus, partagé par tous les demandeurs.
      return _prochaineCharge ??= enCours.then((_) {
        _prochaineCharge = null;
        return chargerTout();
      });
    }
    final f = _charger().whenComplete(() => _chargeEnCours = null);
    _chargeEnCours = f;
    return f;
  }

  /// Après un ajout, une modification ou une suppression : rechargement immédiat, sans faire attendre l'écran.
  void apresEcriture() => unawaited(chargerTout());

  Future<void> _charger() async {
    if (api.jeton == null) return;
    // Version lue avant les données : celles-ci la couvrent au moins.
    int? version;
    try {
      final e = await api.get('/api/sync/etat', delai: const Duration(seconds: 10));
      if (e is Map && e['version'] is num) version = (e['version'] as num).toInt();
    } on ApiException catch (e) {
      if (e.reseau) return _signalerInjoignable(e);
    } on FormatException {
      // Serveur qui ne renvoie pas de version : chargement quand même.
    }
    if (phase != Phase.application || api.jeton == null) return;

    final erreurs = <ApiException>[];
    Future<String?> texte(Source s) => api.getTexte(s.chemin, query: s.query).then<String?>((t) => t, onError: (Object e) {
          if (e is ApiException) erreurs.add(e);
          return null;
        });
    final notifications = api.get('/api/notifications/unread-count').then<Object?>((r) => r, onError: (Object _) => null);
    final textes = await Future.wait([for (final s in Source.values) texte(s)]);
    if (phase != Phase.application || api.jeton == null) return;

    final modifiees = <Source, String>{
      for (var i = 0; i < Source.values.length; i++)
        if (textes[i] != null && textes[i] != _brut[Source.values[i]]) Source.values[i]: textes[i]!,
    };
    var changement = false;
    if (modifiees.isNotEmpty) {
      try {
        final d = await decoderSources(modifiees);
        if (phase != Phase.application || api.jeton == null) return;
        _appliquer(d, modifiees);
        unawaited(_cache.ecrire(_proprietaireCache, modifiees));
        changement = true;
      } catch (_) {
        // Réponse inattendue : données précédentes conservées, nouvel essai au prochain chargement.
      }
    }

    final n = await notifications;
    if (n is Map && n['count'] is num && (n['count'] as num).toInt() != notificationsNonLues) {
      notificationsNonLues = (n['count'] as num).toInt();
      changement = true;
    }

    final toutEnEchec = erreurs.length == Source.values.length;
    _dernierChargementReussi = !toutEnEchec;
    final injoignable = toutEnEchec && erreurs.every((e) => e.reseau);
    final erreur = toutEnEchec && !donneesChargees ? erreurs.first.message : null;
    if (injoignable != serveurInjoignable || erreur != erreurChargement) changement = true;
    serveurInjoignable = injoignable;
    erreurChargement = erreur;
    if (!toutEnEchec) {
      if (!donneesChargees || donneesAnciennes) changement = true;
      donneesChargees = true;
      donneesAnciennes = false;
      // Les écrans qui chargent leurs propres listes (historique, journal...) se mettent à jour.
      if (version == null ? modifiees.isNotEmpty : version != _versionChargee) {
        versionDonnees++;
        changement = true;
      }
      if (version != null) _versionChargee = math.max(_versionChargee, version);
    }
    if (changement) notifyListeners();
  }

  void _signalerInjoignable(ApiException e) {
    _dernierChargementReussi = false;
    final erreur = donneesChargees ? null : e.message;
    if (serveurInjoignable && erreurChargement == erreur) return;
    serveurInjoignable = true;
    erreurChargement = erreur;
    notifyListeners();
  }

  void _appliquer(Decodage d, Map<Source, String> brut) {
    if (d.produits != null) produits = d.produits!;
    if (d.categories != null) categories = d.categories!;
    if (d.fournisseurs != null) fournisseurs = d.fournisseurs!;
    if (d.stats != null) stats = d.stats!;
    if (d.alertes != null) alertes = d.alertes!;
    if (d.clients != null) clients = d.clients!;
    if (d.entreprise != null) configEntreprise = d.entreprise!;
    _brut.addAll(brut);
  }

  /// Bouton "Actualiser" : recharge tout depuis le Poste Serveur.
  Future<bool> actualiser() async {
    await chargerTout();
    return _dernierChargementReussi;
  }

  Future<void> rafraichirNotifications() async {
    try {
      final r = await api.get('/api/notifications/unread-count');
      final n = r is Map && r['count'] is num ? (r['count'] as num).toInt() : notificationsNonLues;
      if (n != notificationsNonLues) {
        notificationsNonLues = n;
        notifyListeners();
      }
    } catch (_) {}
  }

  // ---------------------------------------------------------------
  // Temps réel : attente longue de /api/sync/attendre (voir 28-synchronisation-temps-reel.js)
  // ---------------------------------------------------------------
  void _demarrerSync() {
    final generation = ++_generationSync;
    _minuterieNotifications?.cancel();
    _minuterieNotifications = Timer.periodic(const Duration(seconds: 20), (_) {
      if (_auPremierPlan && phase == Phase.application) rafraichirNotifications();
    });
    _boucleSync(generation);
  }

  bool _actif(int generation) => generation == _generationSync && phase == Phase.application && _auPremierPlan;

  Future<void> _boucleSync(int generation) async {
    var ancienServeur = false;
    while (_actif(generation)) {
      try {
        final dynamic r;
        if (_versionSync < 0 || ancienServeur) {
          if (ancienServeur) await Future<void>.delayed(const Duration(seconds: 2));
          r = await api.get('/api/sync/etat');
        } else {
          r = await api.get('/api/sync/attendre', query: {'version': _versionSync}, delai: const Duration(seconds: 35));
        }
        if (!_actif(generation)) return;
        final v = r is Map && r['version'] is num ? (r['version'] as num).toInt() : _versionSync;
        final retourDeCoupure = serveurInjoignable;
        if (retourDeCoupure) {
          serveurInjoignable = false;
          notifyListeners();
        }
        final changementServeur = _versionSync >= 0 && v != _versionSync;
        _versionSync = v;
        if (retourDeCoupure) {
          await chargerTout();
        } else if (changementServeur) {
          await chargerTout(versionCible: v);
        }
      } on ApiException catch (e) {
        if (!_actif(generation)) return;
        if (e.statut == 504) continue;
        if (e.statut == 404) {
          ancienServeur = true;
          continue;
        }
        if (e.reseau && !serveurInjoignable) {
          serveurInjoignable = true;
          notifyListeners();
        }
        await Future<void>.delayed(const Duration(seconds: 3));
      }
    }
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    final premierPlan = state == AppLifecycleState.resumed;
    if (premierPlan == _auPremierPlan) return;
    _auPremierPlan = premierPlan;
    if (!premierPlan) {
      _generationSync++;
      _minuterieNotifications?.cancel();
    } else if (phase == Phase.application) {
      chargerTout();
      _demarrerSync();
    }
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _minuterieNotifications?.cancel();
    super.dispose();
  }
}

/// Donne accès à l'AppState dans tout l'arbre de widgets.
class AppScope extends InheritedNotifier<AppState> {
  const AppScope({super.key, required AppState etat, required super.child}) : super(notifier: etat);

  /// Lecture avec abonnement : le widget se reconstruit à chaque changement.
  static AppState of(BuildContext context) => context.dependOnInheritedWidgetOfExactType<AppScope>()!.notifier!;

  /// Lecture sans abonnement (actions, callbacks).
  static AppState lire(BuildContext context) => context.getInheritedWidgetOfExactType<AppScope>()!.notifier!;
}
