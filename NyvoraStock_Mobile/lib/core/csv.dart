import 'dart:convert';

import 'format.dart';
import 'i18n.dart';
import 'natif.dart';

/// CSV identique à l'export du poste (doExport) : BOM UTF-8, virgules, valeurs entre guillemets.
String versCsv(List<String> entetes, List<List<Object?>> lignes) {
  String cellule(Object? v) => '"${(v ?? '').toString().replaceAll('"', '""')}"';
  return '\uFEFF${[entetes.join(','), ...lignes.map((l) => l.map(cellule).join(','))].join('\r\n')}';
}

String horodatageFichier([DateTime? d]) {
  final x = d ?? DateTime.now();
  return '${x.year}${deuxChiffres(x.month)}${deuxChiffres(x.day)}_${deuxChiffres(x.hour)}${deuxChiffres(x.minute)}';
}

/// Écrit le fichier puis ouvre le partage Android (WhatsApp, e-mail, Drive...).
Future<bool> partagerTexte(String nomFichier, String contenu, {String type = 'text/csv'}) async {
  final f = await Natif.ecrireDocument(nomFichier, utf8.encode(contenu));
  return Natif.partager(f, type: type, titre: tr('Partager'));
}
