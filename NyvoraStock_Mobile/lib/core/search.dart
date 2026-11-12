/// Recherche insensible aux accents et multi-mots (portage de 02-recherche-texte.js).
library;

const _accents = {
  'à': 'a', 'á': 'a', 'â': 'a', 'ã': 'a', 'ä': 'a', 'å': 'a',
  'ç': 'c',
  'è': 'e', 'é': 'e', 'ê': 'e', 'ë': 'e',
  'ì': 'i', 'í': 'i', 'î': 'i', 'ï': 'i',
  'ñ': 'n',
  'ò': 'o', 'ó': 'o', 'ô': 'o', 'õ': 'o', 'ö': 'o',
  'ù': 'u', 'ú': 'u', 'û': 'u', 'ü': 'u',
  'ý': 'y', 'ÿ': 'y',
  'œ': 'oe', 'æ': 'ae',
};

// Toutes ces lettres tiennent sur une seule unité de code UTF-16.
final _accentsParCode = {for (final e in _accents.entries) e.key.codeUnitAt(0): e.value};

/// Minuscules sans accents. Appelée pour chaque fiche à chaque frappe : aucun objet créé pour un texte ASCII.
String normaliserTexte(String? s) {
  if (s == null || s.isEmpty) return '';
  final bas = s.toLowerCase();
  var i = 0;
  while (i < bas.length && bas.codeUnitAt(i) < 128) {
    i++;
  }
  if (i == bas.length) return bas;
  final b = StringBuffer(bas.substring(0, i));
  for (; i < bas.length; i++) {
    final c = bas.codeUnitAt(i);
    final remplacement = c < 128 ? null : _accentsParCode[c];
    if (remplacement != null) {
      b.write(remplacement);
    } else {
      b.writeCharCode(c);
    }
  }
  return b.toString();
}

List<String> motsDeRecherche(String? q) =>
    normaliserTexte(q).split(RegExp(r'\s+')).where((m) => m.isNotEmpty).toList();

/// Vrai si chaque mot de la requête se retrouve dans au moins un des champs.
bool correspondTousLesMots(Iterable<String?> champs, List<String> mots) {
  if (mots.isEmpty) return false;
  final botte = normaliserTexte(champs.whereType<String>().where((c) => c.isNotEmpty).join(' '));
  return mots.every(botte.contains);
}

/// Filtre pratique : liste complète si la requête est vide.
List<T> filtrer<T>(List<T> elements, String q, Iterable<String?> Function(T) champs) {
  final mots = motsDeRecherche(q);
  if (mots.isEmpty) return elements;
  return elements.where((e) => correspondTousLesMots(champs(e), mots)).toList();
}

/// Comme [filtrer], avec une clé déjà normalisée (calculée une fois au chargement des données).
List<T> filtrerParCle<T>(List<T> elements, String q, String Function(T) cle) {
  final mots = motsDeRecherche(q);
  if (mots.isEmpty) return elements;
  return elements.where((e) {
    final k = cle(e);
    return mots.every(k.contains);
  }).toList();
}
