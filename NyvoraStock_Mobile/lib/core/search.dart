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

String normaliserTexte(String? s) {
  final bas = (s ?? '').toLowerCase();
  final b = StringBuffer();
  for (final r in bas.runes) {
    final c = String.fromCharCode(r);
    b.write(_accents[c] ?? c);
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
