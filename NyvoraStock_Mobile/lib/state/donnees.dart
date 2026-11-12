import 'dart:convert';
import 'dart:io';
import 'dart:isolate';

import '../core/models.dart';

/// Les listes chargées depuis le Poste Serveur (équivalent de loadAll() du poste).
enum Source {
  produits('/api/produits'),
  categories('/api/categories'),
  fournisseurs('/api/fournisseurs'),
  dashboard('/api/dashboard'),
  alertes('/api/alertes'),
  clients('/api/clients'),
  entreprise('/api/config/entreprise', {'images': 'false'});

  const Source(this.chemin, [this.query = const {}]);
  final String chemin;
  final Map<String, Object?> query;
}

/// Données décodées ; null = source absente de ce lot (inchangée ou en échec).
class Decodage {
  List<Produit>? produits;
  List<Categorie>? categories;
  List<Fournisseur>? fournisseurs;
  StatsTableauDeBord? stats;
  List<Alerte>? alertes;
  List<Client>? clients;
  Map<String, dynamic>? entreprise;
}

// Au-delà, le décodage part dans un isolat : le JSON de milliers de produits figerait l'interface.
const _seuilIsolat = 48 * 1024;

Future<Decodage> decoderSources(Map<Source, String> brut) {
  final taille = brut.values.fold<int>(0, (s, t) => s + t.length);
  return taille > _seuilIsolat ? Isolate.run(() => _decoder(brut)) : Future.value(_decoder(brut));
}

List<T> _liste<T>(Object? v, T Function(Map<String, dynamic>) conversion) => v is List
    ? [
        for (final m in v)
          if (m is Map<String, dynamic>) conversion(m) else if (m is Map) conversion(Map<String, dynamic>.from(m)),
      ]
    : const [];

Decodage _decoder(Map<Source, String> brut) {
  final d = Decodage();
  brut.forEach((source, texte) {
    final Object? v;
    try {
      v = jsonDecode(texte);
    } on FormatException {
      return;
    }
    switch (source) {
      case Source.produits:
        if (v is List) d.produits = _liste(v, Produit.fromJson);
      case Source.categories:
        if (v is List) d.categories = _liste(v, Categorie.fromJson);
      case Source.fournisseurs:
        if (v is List) d.fournisseurs = _liste(v, Fournisseur.fromJson);
      case Source.dashboard:
        if (v is Map) d.stats = StatsTableauDeBord.fromJson(Map<String, dynamic>.from(v));
      case Source.alertes:
        if (v is List) d.alertes = _liste(v, Alerte.fromJson);
      case Source.clients:
        if (v is List) d.clients = _liste(v, Client.fromJson);
      case Source.entreprise:
        if (v is Map) d.entreprise = Map<String, dynamic>.from(v);
    }
  });
  return d;
}

/// Copie locale des dernières réponses du Poste Serveur (dossier privé de l'application) : l'application
/// s'ouvre aussitôt avec elles, puis se met à jour. Liée au serveur et au compte, effacée à la déconnexion.
class CacheDonnees {
  CacheDonnees(this._dossier);

  final Directory _dossier;
  Future<void> _ecritures = Future.value();

  /// Lecture et décodage hors du fil de l'interface (l'écran de démarrage reste fluide).
  Future<(Decodage, Map<Source, String>)?> lire(String proprietaire) {
    final chemin = _dossier.path;
    return Isolate.run(() {
      try {
        final meta = File('$chemin/meta.json');
        if (!meta.existsSync()) return null;
        final m = jsonDecode(meta.readAsStringSync());
        if (m is! Map || m['proprietaire'] != proprietaire) return null;
        final brut = <Source, String>{
          for (final s in Source.values)
            if (File('$chemin/${s.name}.json').existsSync()) s: File('$chemin/${s.name}.json').readAsStringSync(),
        };
        return brut.isEmpty ? null : (_decoder(brut), brut);
      } catch (_) {
        return null;
      }
    });
  }

  Future<void> ecrire(String proprietaire, Map<Source, String> modifiees) =>
      _ecritures = _ecritures.then((_) => _ecrire(proprietaire, modifiees)).catchError((Object _) {});

  Future<void> _ecrire(String proprietaire, Map<Source, String> modifiees) async {
    final meta = File('${_dossier.path}/meta.json');
    var memeProprietaire = false;
    try {
      final m = jsonDecode(await meta.readAsString());
      memeProprietaire = m is Map && m['proprietaire'] == proprietaire;
    } catch (_) {}
    if (!memeProprietaire && await _dossier.exists()) await _dossier.delete(recursive: true);
    await _dossier.create(recursive: true);
    for (final e in modifiees.entries) {
      final tmp = File('${_dossier.path}/${e.key.name}.json.tmp');
      await tmp.writeAsString(e.value, flush: true);
      await tmp.rename('${_dossier.path}/${e.key.name}.json');
    }
    // Propriétaire écrit en dernier : un cache interrompu n'est jamais attribué au mauvais compte.
    await meta.writeAsString(jsonEncode({'proprietaire': proprietaire, 'date': DateTime.now().toIso8601String()}), flush: true);
  }

  Future<void> vider() => _ecritures = _ecritures.then((_) async {
        if (await _dossier.exists()) await _dossier.delete(recursive: true);
      }).catchError((Object _) {});
}
