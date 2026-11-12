import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:http/http.dart' as http;
import 'package:http/io_client.dart';

import 'i18n.dart';
import 'storage.dart';

class ApiException implements Exception {
  ApiException(this.message, {this.statut, this.code, this.donnees});

  final String message;
  final int? statut;
  final String? code;
  final Map<String, dynamic>? donnees;

  /// Aucune réponse du serveur (réseau coupé, adresse fausse, délai dépassé).
  bool get reseau => statut == null;

  @override
  String toString() => message;
}

const _delaiNormal = Duration(seconds: 20);

/// Appels HTTP vers le Poste Serveur, avec les en-têtes d'un Poste Client
/// (nom, empreinte et clé de licence de ce téléphone, voir app/services/postes.py).
class ApiClient {
  ApiClient(this.reglages);

  final Reglages reglages;
  // Connexion TCP limitée à 6 s : un serveur injoignable est signalé vite au lieu de bloquer 20 s.
  final http.Client _http = IOClient(HttpClient()..connectionTimeout = const Duration(seconds: 6));
  String? jeton;

  /// Appelé quand le serveur refuse la session (401) d'un utilisateur connecté.
  void Function()? surSessionExpiree;

  /// Appelé quand le serveur refuse la licence (402).
  void Function(ApiException e)? surLicenceRefusee;

  Uri uri(String chemin, [Map<String, Object?>? query]) {
    final base = Uri.parse('${reglages.urlServeur}$chemin');
    final params = <String, String>{...base.queryParameters};
    query?.forEach((k, v) {
      if (v != null && '$v'.isNotEmpty) params[k] = '$v';
    });
    params['langue'] = langue.value;
    return base.replace(queryParameters: params);
  }

  Map<String, String> entetes({bool json = true}) => {
        if (json) 'Content-Type': 'application/json',
        'X-Nyvora-Poste': Uri.encodeComponent(reglages.nomAppareil),
        'X-Nyvora-Type': 'client',
        'X-Nyvora-Empreinte': reglages.empreinte,
        if (reglages.cleLicence.isNotEmpty) 'X-Nyvora-Licence': reglages.cleLicence,
        if (jeton != null) 'Authorization': 'Bearer $jeton',
      };

  Future<dynamic> get(String chemin, {Map<String, Object?>? query, Duration delai = _delaiNormal}) =>
      _envoyer('GET', chemin, query: query, delai: delai);

  /// GET dont on garde le JSON brut : comparaison avec la réponse précédente et copie locale.
  Future<String> getTexte(String chemin, {Map<String, Object?>? query}) async =>
      utf8.decode((await _brut('GET', chemin, query: query)).bodyBytes);

  Future<dynamic> post(String chemin, [Object? corps, Duration delai = _delaiNormal]) =>
      _envoyer('POST', chemin, corps: corps ?? const {}, delai: delai);

  Future<dynamic> put(String chemin, Object? corps, [Duration delai = _delaiNormal]) =>
      _envoyer('PUT', chemin, corps: corps, delai: delai);

  Future<dynamic> delete(String chemin, {Map<String, Object?>? query}) => _envoyer('DELETE', chemin, query: query);

  /// POST qui renvoie un fichier (PDF des documents commerciaux).
  Future<Uint8List> postFichier(String chemin, Object corps) async {
    final r = await _brut('POST', chemin, corps: corps, delai: const Duration(seconds: 90));
    return r.bodyBytes;
  }

  Future<dynamic> _envoyer(String methode, String chemin,
      {Map<String, Object?>? query, Object? corps, Duration delai = _delaiNormal}) async {
    final r = await _brut(methode, chemin, query: query, corps: corps, delai: delai);
    if (r.statusCode == 204 || r.bodyBytes.isEmpty) return null;
    return jsonDecode(utf8.decode(r.bodyBytes));
  }

  Future<http.Response> _brut(String methode, String chemin,
      {Map<String, Object?>? query, Object? corps, Duration delai = _delaiNormal}) async {
    final requete = http.Request(methode, uri(chemin, query))..headers.addAll(entetes());
    if (corps != null) requete.body = jsonEncode(corps);
    final avecSession = jeton != null;
    http.Response r;
    try {
      r = await http.Response.fromStream(await _http.send(requete).timeout(delai)).timeout(delai);
    } on TimeoutException {
      throw ApiException(tr('Impossible de joindre le serveur NyvoraStock.'));
    } on http.ClientException {
      throw ApiException(tr('Impossible de joindre le serveur NyvoraStock.'));
    }
    if (r.statusCode >= 200 && r.statusCode < 300) return r;

    Map<String, dynamic> donnees = const {};
    try {
      final d = jsonDecode(utf8.decode(r.bodyBytes));
      if (d is Map) donnees = Map<String, dynamic>.from(d);
    } catch (_) {}
    final detail = donnees['detail'];
    final message = detail is String && detail.isNotEmpty ? detail : tr('Erreur serveur');
    final e = ApiException(message, statut: r.statusCode, code: donnees['code']?.toString(), donnees: donnees);
    if (r.statusCode == 401 && avecSession) {
      // Une seule déconnexion même si plusieurs requêtes parallèles reçoivent le 401.
      if (jeton != null) {
        jeton = null;
        surSessionExpiree?.call();
      }
      throw ApiException(tr('Session expirée. Merci de vous reconnecter.'), statut: 401);
    }
    if (r.statusCode == 402) surLicenceRefusee?.call(e);
    throw e;
  }
}
