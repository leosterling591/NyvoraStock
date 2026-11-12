import 'dart:async';

import 'package:flutter/widgets.dart';

import '../core/api.dart';
import '../core/i18n.dart';
import '../core/models.dart';
import '../core/storage.dart';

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

  /// Incrémenté à chaque rechargement : les écrans qui chargent leurs propres données s'y abonnent.
  int versionDonnees = 0;
  int _versionSync = -1;

  String route = 'dashboard';
  final FiltreProduits filtreProduits = FiltreProduits();

  bool _auPremierPlan = true;
  int _generationSync = 0;
  Timer? _minuterieNotifications;
  Future<void>? _chargeEnCours;
  bool _rechargerEnsuite = false;

  List<Alerte> get alertesActives => alertes.where((a) => a.active).toList();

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
    try {
      final moi = await api.get('/api/auth/me');
      if (moi is Map) {
        utilisateur = '${moi['username'] ?? utilisateur}';
        role = '${moi['role'] ?? role}';
      }
    } on ApiException catch (e) {
      // 401 / 402 : les rappels de l'ApiClient ouvrent déjà la connexion ou la licence.
      if (e.statut == 401 || e.statut == 402) return;
      serveurInjoignable = e.reseau;
    } on FormatException {
      // Réponse illisible : l'écran principal affichera l'erreur au chargement des données.
    }
    if (phase == Phase.demarrage) _ouvrirApplication();
  }

  Future<void> enregistrerServeur(String adresse, String nomAppareil) async {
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
    _viderDonnees();
    if (phase != Phase.licence) _changerPhase(Phase.connexion);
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
    notificationsNonLues = 0;
    donneesChargees = false;
    _versionSync = -1;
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
  Future<void> chargerTout() async {
    if (_chargeEnCours != null) {
      _rechargerEnsuite = true;
      return _chargeEnCours;
    }
    final f = _charger();
    _chargeEnCours = f;
    try {
      await f;
    } finally {
      _chargeEnCours = null;
    }
    if (_rechargerEnsuite) {
      _rechargerEnsuite = false;
      await chargerTout();
    }
  }

  Future<void> _charger() async {
    if (api.jeton == null) return;
    final erreurs = <ApiException>[];
    Future<dynamic> sur(String chemin, [Map<String, Object?>? query]) =>
        api.get(chemin, query: query).catchError((Object e) {
          if (e is ApiException) erreurs.add(e);
          return null;
        });
    final r = await Future.wait([
      sur('/api/produits'),
      sur('/api/categories'),
      sur('/api/fournisseurs'),
      sur('/api/dashboard'),
      sur('/api/alertes'),
      sur('/api/clients'),
      sur('/api/config/entreprise', {'images': 'false'}),
      sur('/api/notifications/unread-count'),
    ]);
    if (phase != Phase.application) return;
    List<Map<String, dynamic>> liste(Object? v) =>
        v is List ? v.whereType<Map>().map((m) => Map<String, dynamic>.from(m)).toList() : const [];
    if (r[0] is List) produits = liste(r[0]).map(Produit.fromJson).toList();
    if (r[1] is List) categories = liste(r[1]).map(Categorie.fromJson).toList();
    if (r[2] is List) fournisseurs = liste(r[2]).map(Fournisseur.fromJson).toList();
    if (r[3] is Map) stats = StatsTableauDeBord.fromJson(Map<String, dynamic>.from(r[3] as Map));
    if (r[4] is List) alertes = liste(r[4]).map(Alerte.fromJson).toList();
    if (r[5] is List) clients = liste(r[5]).map(Client.fromJson).toList();
    if (r[6] is Map) configEntreprise = Map<String, dynamic>.from(r[6] as Map);
    if (r[7] is Map && (r[7] as Map)['count'] is num) notificationsNonLues = ((r[7] as Map)['count'] as num).toInt();
    final toutEnEchec = erreurs.length == r.length;
    serveurInjoignable = toutEnEchec && erreurs.every((e) => e.reseau);
    erreurChargement = toutEnEchec ? erreurs.first.message : null;
    if (!toutEnEchec) donneesChargees = true;
    versionDonnees++;
    notifyListeners();
  }

  /// Bouton "Actualiser" : recharge tout depuis le Poste Serveur.
  Future<bool> actualiser() async {
    await chargerTout();
    return !serveurInjoignable && erreurChargement == null;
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
          if (ancienServeur) await Future<void>.delayed(const Duration(seconds: 4));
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
        if (_versionSync >= 0 && v != _versionSync || retourDeCoupure) {
          _versionSync = v;
          await chargerTout();
        } else {
          _versionSync = v;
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
