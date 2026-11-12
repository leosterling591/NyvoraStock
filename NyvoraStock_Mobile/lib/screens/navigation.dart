import '../core/i18n.dart';

/// Une entrée du menu latéral (NAV de 08-navigation.js).
class ElementMenu {
  const ElementMenu(this.route, this.libelle, this.icone, {this.admin = false});
  final String route, libelle, icone;
  final bool admin;
}

const menuPrincipal = <ElementMenu>[
  ElementMenu('dashboard', 'Tableau de bord', 'grid'),
  ElementMenu('clients', 'Clients', 'users'),
  ElementMenu('produits', 'Gestion des produits', 'box'),
  ElementMenu('categories', 'Gestion des catégories', 'tag'),
  ElementMenu('fournisseurs', 'Gestion des fournisseurs', 'truck'),
  ElementMenu('entree', 'Entrée de stock', 'plus'),
  ElementMenu('sortie', 'Sortie de stock', 'minus'),
  ElementMenu('recherche', 'Recherche rapide', 'search'),
  ElementMenu('alertes', 'Alertes', 'bell'),
  ElementMenu('previsions', 'Prévisions de réappro.', 'trend'),
  ElementMenu('assistant-ia', 'Assistant IA', 'chat'),
  ElementMenu('statistiques', 'Statistiques', 'chart', admin: true),
  ElementMenu('rapports', 'Rapports', 'file'),
  ElementMenu('export', 'Export CSV', 'download'),
  ElementMenu('journal', "Journal d'activités", 'clock', admin: true),
  ElementMenu('sauvegardes', 'Sauvegardes', 'archive', admin: true),
  ElementMenu('documents', 'Documents commerciaux', 'doc'),
  ElementMenu('comptes', 'Gestion des comptes', 'users', admin: true),
  ElementMenu('parametres', 'Paramètres', 'settings'),
];

const routesAdmin = {'statistiques', 'journal', 'sauvegardes', 'comptes'};

String titreRoute(String route) => switch (route) {
      'notifications' => tr('Notifications'),
      _ => tr(menuPrincipal.firstWhere((e) => e.route == route, orElse: () => menuPrincipal.first).libelle),
    };

/// Barre du bas : les écrans les plus utilisés au quotidien sur un téléphone.
const ongletsBas = <(String, String, String)>[
  ('dashboard', 'Accueil', 'home'),
  ('produits', 'Produits', 'box'),
  ('entree', 'Mouvements', 'swap'),
  ('clients', 'Clients', 'users'),
];

int? indexOnglet(String route) {
  final r = route == 'sortie' ? 'entree' : route;
  final i = ongletsBas.indexWhere((o) => o.$1 == r);
  return i < 0 ? null : i;
}
