import 'dart:convert';
import 'dart:io';
import 'dart:math';

import 'natif.dart';

/// Port fixe du Poste Serveur NyvoraStock.
const int portServeurParDefaut = 8000;

/// "http://192.168.1.10:8000/" -> "192.168.1.10:8000" (port 8000 ajouté s'il manque).
String normaliserAdresse(String saisie) {
  var a = saisie.trim().replaceAll(RegExp(r'^https?://', caseSensitive: false), '');
  a = a.replaceAll(RegExp(r'/+.*$'), '');
  if (a.isEmpty) return '';
  final aPort = RegExp(r':\d+$').hasMatch(a) || (a.startsWith('[') && a.contains(']:'));
  return aPort ? a : '$a:$portServeurParDefaut';
}

/// Réglages de CE téléphone, conservés entre deux lancements (fichier privé de l'application).
class Reglages {
  Reglages._(this._fichier, this._v);

  static Future<Reglages> charger({Directory? dossier}) async {
    final d = dossier ?? await Natif.dossierDonnees();
    await d.create(recursive: true);
    final f = File('${d.path}/reglages.json');
    var valeurs = <String, dynamic>{};
    try {
      if (await f.exists()) valeurs = Map<String, dynamic>.from(jsonDecode(await f.readAsString()) as Map);
    } catch (_) {}
    final r = Reglages._(f, valeurs);
    if (!RegExp(r'^[0-9A-F]{4}-[0-9A-F]{4}$').hasMatch(r.empreinte)) {
      await r._ecrire({'empreinte': _nouvelleEmpreinte()});
    }
    if ((r._v['modele'] ?? '').toString().isEmpty) {
      final modele = await Natif.nomAppareil();
      if (modele.isNotEmpty) await r._ecrire({'modele': modele});
    }
    return r;
  }

  final File _fichier;
  final Map<String, dynamic> _v;

  /// Dossier privé de l'application (réglages et copie locale des données).
  Directory get dossier => _fichier.parent;

  String _s(String cle) => (_v[cle] ?? '').toString();

  Future<void> _ecrire(Map<String, Object?> changements) async {
    for (final e in changements.entries) {
      if (e.value == null) {
        _v.remove(e.key);
      } else {
        _v[e.key] = e.value;
      }
    }
    final tmp = File('${_fichier.path}.tmp');
    await tmp.writeAsString(jsonEncode(_v), flush: true);
    await tmp.rename(_fichier.path);
  }

  /// Empreinte de l'installation (comme celle d'un Poste Client) : aléatoire, tirée au premier lancement.
  static String _nouvelleEmpreinte() {
    final r = Random.secure();
    String bloc() => List.generate(4, (_) => r.nextInt(16).toRadixString(16)).join().toUpperCase();
    return '${bloc()}-${bloc()}';
  }

  String get adresseServeur => _s('serveur');
  Future<void> definirAdresseServeur(String v) => _ecrire({'serveur': normaliserAdresse(v)});
  String get urlServeur => 'http://$adresseServeur';

  String get empreinte => _s('empreinte');

  /// Nom affiché dans "Postes connectés" sur le Poste Serveur.
  String get nomAppareil {
    final n = _s('nomAppareil');
    if (n.isNotEmpty) return n;
    final modele = _s('modele');
    return modele.isNotEmpty ? modele : 'Android-${empreinte.split('-').first}';
  }

  Future<void> definirNomAppareil(String v) => _ecrire({'nomAppareil': v.trim()});

  String get cleLicence => _s('cleLicence');
  String? get licenceExpiration => _v['licenceExpiration']?.toString();
  bool get licenceIllimitee => _v['licenceIllimitee'] == true;

  Future<void> definirLicence(String cle, {String? expiration, bool illimitee = false}) =>
      _ecrire({'cleLicence': cle, 'licenceExpiration': expiration, 'licenceIllimitee': illimitee});

  String? get jeton => _v['jeton']?.toString();
  String get utilisateur => _s('utilisateur');
  String get role => _s('role');

  Future<void> definirSession(String? jeton, {String utilisateur = '', String role = ''}) => jeton == null
      ? _ecrire({'jeton': null})
      : _ecrire({'jeton': jeton, 'utilisateur': utilisateur, 'role': role, 'dernierIdentifiant': utilisateur});

  String get dernierIdentifiant => _s('dernierIdentifiant');

  /// "clair", "sombre" ou "systeme".
  String get theme => _v['theme']?.toString() ?? 'clair';
  Future<void> definirTheme(String v) => _ecrire({'theme': v});

  String get langue => _v['langue']?.toString() ?? 'fr';
  Future<void> definirLangue(String v) => _ecrire({'langue': v});
}
