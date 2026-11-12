import 'dart:io';

import 'package:flutter/services.dart';

/// Fonctions Android de MainActivity.kt (dossiers de l'application, ouverture et partage de fichiers).
abstract final class Natif {
  static const _canal = MethodChannel('nyvora/natif');

  static Future<Directory> dossierDonnees() async {
    final d = await _canal.invokeMapMethod<String, String>('dossiers');
    return Directory(d!['donnees']!);
  }

  static Future<Directory> dossierCache() async {
    final d = await _canal.invokeMapMethod<String, String>('dossiers');
    return Directory(d!['cache']!);
  }

  /// Marque et modèle du téléphone (ex. "samsung SM-A515F").
  static Future<String> nomAppareil() async {
    try {
      return await _canal.invokeMethod<String>('appareil') ?? '';
    } on PlatformException {
      return '';
    } on MissingPluginException {
      return '';
    }
  }

  /// Écrit un document généré dans le cache partageable (voir res/xml/chemins_fichiers.xml).
  static Future<File> ecrireDocument(String nomFichier, List<int> octets) async {
    final dossier = Directory('${(await dossierCache()).path}/documents');
    await dossier.create(recursive: true);
    final f = File('${dossier.path}/$nomFichier');
    await f.writeAsBytes(octets, flush: true);
    return f;
  }

  /// Ouvre le fichier dans une application du téléphone ; false si aucune ne sait l'ouvrir.
  static Future<bool> ouvrir(File f, {String type = 'application/pdf'}) async =>
      await _canal.invokeMethod<bool>('ouvrir', {'chemin': f.path, 'type': type}) ?? false;

  static Future<bool> partager(File f, {String type = 'application/pdf', String titre = ''}) async =>
      await _canal.invokeMethod<bool>('partager', {'chemin': f.path, 'type': type, 'titre': titre}) ?? false;
}
