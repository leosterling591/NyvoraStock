import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../core/api.dart';
import '../core/i18n.dart';
import '../core/icons.dart';
import '../core/theme.dart';
import '../state/app_state.dart';
import '../widgets/common.dart';
import '../widgets/dialogs.dart';
import 'navigation.dart';
import 'notifications_screen.dart';
import 'pages/alertes_page.dart';
import 'pages/assistant_ia_page.dart';
import 'pages/categories_page.dart';
import 'pages/clients_page.dart';
import 'pages/comptes_page.dart';
import 'pages/dashboard_page.dart';
import 'pages/documents_page.dart';
import 'pages/export_page.dart';
import 'pages/fournisseurs_page.dart';
import 'pages/journal_page.dart';
import 'pages/mouvements_page.dart';
import 'pages/parametres_page.dart';
import 'pages/previsions_page.dart';
import 'pages/produits_page.dart';
import 'pages/rapports_page.dart';
import 'pages/recherche_page.dart';
import 'pages/sauvegardes_page.dart';
import 'pages/statistiques_page.dart';

/// Structure de l'application connectée : barre du haut, menu latéral, barre du bas.
class Coquille extends StatefulWidget {
  const Coquille({super.key});

  @override
  State<Coquille> createState() => _CoquilleState();
}

class _CoquilleState extends State<Coquille> {
  final _cleScaffold = GlobalKey<ScaffoldState>();
  DateTime? _dernierRetour;

  Widget _page(AppState etat) {
    final route = routesAdmin.contains(etat.route) && !etat.estAdmin ? 'dashboard' : etat.route;
    return switch (route) {
      'produits' => const PageProduits(),
      'categories' => const PageCategories(),
      'fournisseurs' => const PageFournisseurs(),
      'entree' => const PageMouvements(entree: true),
      'sortie' => const PageMouvements(entree: false),
      'clients' => const PageClients(),
      'recherche' => const PageRecherche(),
      'alertes' => const PageAlertes(),
      'previsions' => const PagePrevisions(),
      'assistant-ia' => const PageAssistantIA(),
      'statistiques' => const PageStatistiques(),
      'rapports' => const PageRapports(),
      'export' => const PageExport(),
      'journal' => const PageJournal(),
      'sauvegardes' => const PageSauvegardes(),
      'documents' => const PageDocuments(),
      'comptes' => const PageComptes(),
      'parametres' => const PageParametres(),
      _ => const PageTableauDeBord(),
    };
  }

  void _retour(AppState etat) {
    if (_cleScaffold.currentState?.isDrawerOpen ?? false) {
      Navigator.pop(context);
      return;
    }
    if (etat.route != 'dashboard') {
      etat.allerA('dashboard');
      return;
    }
    final maintenant = DateTime.now();
    if (_dernierRetour != null && maintenant.difference(_dernierRetour!) < const Duration(seconds: 2)) {
      SystemNavigator.pop();
      return;
    }
    _dernierRetour = maintenant;
    toast(tr('Appuyez encore pour quitter.'), duree: const Duration(seconds: 2));
  }

  @override
  Widget build(BuildContext context) {
    final etat = AppScope.of(context);
    final ny = context.ny;
    final onglet = indexOnglet(etat.route);
    final jours = etat.joursLicenceRestants;
    return PopScope(
      canPop: false,
      onPopInvokedWithResult: (aQuitte, _) {
        if (!aQuitte) _retour(etat);
      },
      child: Scaffold(
        key: _cleScaffold,
        backgroundColor: ny.bg,
        drawer: const MenuLateral(),
        appBar: AppBar(
          titleSpacing: 0,
          leading: IconButton(
            tooltip: tr('Menu'),
            onPressed: () => _cleScaffold.currentState?.openDrawer(),
            icon: NyIcon('menu', taille: 21, couleur: ny.text),
          ),
          title: Text(titreRoute(etat.route), overflow: TextOverflow.ellipsis),
          actions: [
            const BoutonActualiser(),
            IconButton(
              tooltip: tr('Recherche rapide'),
              onPressed: () => etat.allerA('recherche'),
              icon: NyIcon('search', taille: 19, couleur: ny.muted),
            ),
            const BoutonNotifications(),
            const PuceUtilisateur(),
            const SizedBox(width: 6),
          ],
        ),
        body: Column(children: [
          // Données de la copie locale affichées pendant que le Poste Serveur répond.
          if (etat.donneesAnciennes && !etat.serveurInjoignable) const LinearProgressIndicator(minHeight: 2),
          if (etat.serveurInjoignable)
            _BandeauHaut(
              icone: 'wifiOff',
              texte: tr('Poste Serveur injoignable. Nouvelle tentative automatique…'),
              fond: Ny.red600,
            ),
          if (jours != null && jours <= 7)
            _BandeauHaut(
              icone: 'bell',
              texte: jours <= 0
                  ? tr('La licence de ce téléphone a expiré.')
                  : trf('La licence de ce téléphone expire dans {n} jour(s).', {'n': jours}),
              fond: Ny.amber600,
            ),
          Expanded(
            child: AnimatedSwitcher(
              duration: const Duration(milliseconds: 220),
              switchInCurve: Curves.easeOut,
              transitionBuilder: (c, a) => FadeTransition(
                opacity: a,
                child: SlideTransition(position: Tween(begin: const Offset(0, .015), end: Offset.zero).animate(a), child: c),
              ),
              child: KeyedSubtree(key: ValueKey(etat.route), child: _page(etat)),
            ),
          ),
        ]),
        bottomNavigationBar: NavigationBar(
          selectedIndex: onglet ?? ongletsBas.length,
          onDestinationSelected: (i) {
            if (i == ongletsBas.length) {
              _cleScaffold.currentState?.openDrawer();
            } else {
              etat.allerA(ongletsBas[i].$1);
            }
          },
          destinations: [
            for (final o in ongletsBas)
              NavigationDestination(
                icon: NyIcon(o.$3, taille: 21, couleur: ny.muted),
                selectedIcon: NyIcon(o.$3, taille: 21, couleur: ny.lien),
                label: tr(o.$2),
              ),
            NavigationDestination(
              icon: NyIcon('more', taille: 21, couleur: ny.muted),
              selectedIcon: NyIcon('more', taille: 21, couleur: ny.lien),
              label: tr('Plus'),
            ),
          ],
        ),
      ),
    );
  }
}

class _BandeauHaut extends StatelessWidget {
  const _BandeauHaut({required this.icone, required this.texte, required this.fond});
  final String icone, texte;
  final Color fond;

  @override
  Widget build(BuildContext context) => Material(
        color: fond,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
          child: Row(children: [
            NyIcon(icone, taille: 15, couleur: Colors.white),
            const SizedBox(width: 8),
            Expanded(child: Text(texte, style: const TextStyle(color: Colors.white, fontSize: 12.5, fontWeight: FontWeight.w600))),
          ]),
        ),
      );
}

/// Bouton "Actualiser les données" : l'icône tourne pendant le rechargement.
class BoutonActualiser extends StatefulWidget {
  const BoutonActualiser({super.key});

  @override
  State<BoutonActualiser> createState() => _BoutonActualiserState();
}

class _BoutonActualiserState extends State<BoutonActualiser> with SingleTickerProviderStateMixin {
  late final AnimationController _rotation = AnimationController(vsync: this, duration: const Duration(milliseconds: 800));

  @override
  void dispose() {
    _rotation.dispose();
    super.dispose();
  }

  Future<void> _actualiser() async {
    if (_rotation.isAnimating) return;
    _rotation.repeat();
    final debut = DateTime.now();
    final ok = await AppScope.lire(context).actualiser();
    final reste = const Duration(milliseconds: 600) - DateTime.now().difference(debut);
    if (reste > Duration.zero) await Future<void>.delayed(reste);
    if (!mounted) return;
    _rotation
      ..stop()
      ..reset();
    toast(ok ? tr('Données actualisées.') : tr('Impossible de joindre le serveur NyvoraStock.'), erreur: !ok);
  }

  @override
  Widget build(BuildContext context) => IconButton(
        tooltip: tr('Actualiser les données'),
        onPressed: _actualiser,
        icon: RotationTransition(turns: _rotation, child: NyIcon('sync', taille: 19, couleur: context.ny.muted)),
      );
}

class BoutonNotifications extends StatelessWidget {
  const BoutonNotifications({super.key});

  @override
  Widget build(BuildContext context) {
    final etat = AppScope.of(context);
    final n = etat.notificationsNonLues;
    return IconButton(
      tooltip: tr('Notifications'),
      onPressed: () => Navigator.push(context, MaterialPageRoute<void>(builder: (_) => const EcranNotifications())),
      icon: Badge(
        isLabelVisible: n > 0,
        backgroundColor: Ny.red600,
        label: Text(n > 99 ? '99+' : '$n', style: const TextStyle(fontSize: 10, fontWeight: FontWeight.w700)),
        child: NyIcon('bell', taille: 19, couleur: context.ny.muted),
      ),
    );
  }
}

class PuceUtilisateur extends StatelessWidget {
  const PuceUtilisateur({super.key});

  @override
  Widget build(BuildContext context) {
    final etat = AppScope.of(context);
    final ny = context.ny;
    return PopupMenuButton<String>(
      tooltip: etat.utilisateur,
      offset: const Offset(0, 46),
      onSelected: (choix) async {
        switch (choix) {
          case 'mdp':
            await ouvrirChangementMotDePasse(context);
          case 'parametres':
            etat.allerA('parametres');
          case 'deconnexion':
            await etat.deconnecter();
        }
      },
      itemBuilder: (_) => [
        PopupMenuItem<String>(
          enabled: false,
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(etat.utilisateur, style: TextStyle(fontWeight: FontWeight.w700, fontSize: 14, color: ny.text)),
            Text(tr(etat.role), style: TextStyle(fontSize: 12, color: ny.muted)),
          ]),
        ),
        const PopupMenuDivider(),
        _element('mdp', 'lock', tr('Changer mon mot de passe'), ny),
        _element('parametres', 'settings', tr('Paramètres'), ny),
        _element('deconnexion', 'logout', tr('Déconnexion'), ny),
      ],
      child: Padding(padding: const EdgeInsets.symmetric(horizontal: 4), child: Avatar(etat.utilisateur, taille: 32)),
    );
  }

  PopupMenuItem<String> _element(String v, String icone, String texte, NyPalette ny) => PopupMenuItem<String>(
        value: v,
        child: Row(children: [
          NyIcon(icone, taille: 16, couleur: ny.muted),
          const SizedBox(width: 10),
          Text(texte),
        ]),
      );
}

/// Menu latéral marine (classe .sidebar).
class MenuLateral extends StatelessWidget {
  const MenuLateral({super.key});

  @override
  Widget build(BuildContext context) {
    final etat = AppScope.of(context);
    final elements = menuPrincipal.where((e) => !e.admin || etat.estAdmin);
    return Drawer(
      shape: const RoundedRectangleBorder(),
      child: DecoratedBox(
        decoration: const BoxDecoration(
          gradient: LinearGradient(begin: Alignment.topCenter, end: Alignment.bottomCenter, colors: [Ny.navy900, Ny.navy800], stops: [0, .55]),
        ),
        child: SafeArea(
          child: Column(children: [
            Container(
              padding: const EdgeInsets.fromLTRB(20, 20, 20, 20),
              decoration: BoxDecoration(border: Border(bottom: BorderSide(color: Colors.white.withValues(alpha: .08)))),
              child: Row(children: [
                const NyLogo(largeur: 34),
                const SizedBox(width: 10),
                const Expanded(child: NomMarque(taille: 18)),
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 2),
                  decoration: BoxDecoration(color: Ny.green500, borderRadius: BorderRadius.circular(20)),
                  child: const Text('MOBILE', style: TextStyle(color: Colors.white, fontSize: 9.5, fontWeight: FontWeight.w700, letterSpacing: .4)),
                ),
              ]),
            ),
            Expanded(
              child: ListView(padding: const EdgeInsets.all(10), children: [
                for (final e in elements)
                  _ElementMenu(
                    icone: e.icone,
                    libelle: tr(e.libelle),
                    actif: etat.route == e.route || (e.route == 'entree' && etat.route == 'entree'),
                    badge: e.route == 'alertes' && etat.alertesActives.isNotEmpty ? '${etat.alertesActives.length}' : null,
                    onTap: () {
                      Navigator.pop(context);
                      etat.allerA(e.route);
                    },
                  ),
                Container(height: 1, margin: const EdgeInsets.symmetric(vertical: 10, horizontal: 6), color: Colors.white.withValues(alpha: .08)),
                _ElementMenu(
                  icone: 'logout',
                  libelle: tr('Déconnexion'),
                  actif: false,
                  onTap: () async {
                    Navigator.pop(context);
                    if (await confirmer(context, titre: tr('Se déconnecter ?'), ton: TonConfirmation.neutre, libelleOk: tr('Déconnexion'))) {
                      await etat.deconnecter();
                    }
                  },
                ),
              ]),
            ),
            Padding(
              padding: const EdgeInsets.fromLTRB(20, 4, 20, 14),
              child: Row(children: [
                Avatar(etat.utilisateur, taille: 30),
                const SizedBox(width: 10),
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(etat.utilisateur, overflow: TextOverflow.ellipsis, style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w700, fontSize: 13)),
                    Text(tr(etat.role), style: const TextStyle(color: Color(0xFF8FA3BC), fontSize: 11.5)),
                  ]),
                ),
              ]),
            ),
          ]),
        ),
      ),
    );
  }
}

class _ElementMenu extends StatelessWidget {
  const _ElementMenu({required this.icone, required this.libelle, required this.actif, required this.onTap, this.badge});
  final String icone, libelle;
  final bool actif;
  final VoidCallback onTap;
  final String? badge;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(bottom: 2),
        child: Material(
          color: actif ? Ny.blue600 : Colors.transparent,
          borderRadius: BorderRadius.circular(8),
          child: InkWell(
            onTap: onTap,
            borderRadius: BorderRadius.circular(8),
            splashColor: Colors.white.withValues(alpha: .06),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 11),
              child: Row(children: [
                Opacity(opacity: actif ? 1 : .85, child: NyIcon(icone, taille: 17, couleur: actif ? Colors.white : const Color(0xFFB9C7DA))),
                const SizedBox(width: 12),
                Expanded(
                  child: Text(libelle,
                      style: TextStyle(fontSize: 13.5, color: actif ? Colors.white : const Color(0xFFB9C7DA), fontWeight: actif ? FontWeight.w600 : FontWeight.w500)),
                ),
                if (badge != null)
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                    decoration: BoxDecoration(color: Ny.red600, borderRadius: BorderRadius.circular(20)),
                    child: Text(badge!, style: const TextStyle(color: Colors.white, fontSize: 10, fontWeight: FontWeight.w700)),
                  ),
              ]),
            ),
          ),
        ),
      );
}

/// Fenêtre "Changer mon mot de passe" (demande soumise à l'accord d'un administrateur s'il y en a un autre).
Future<void> ouvrirChangementMotDePasse(BuildContext context) {
  final ancien = TextEditingController(), nouveau = TextEditingController(), confirmation = TextEditingController();
  String? erreur;
  return ouvrirFeuille<void>(
    context,
    titre: tr('Changer mon mot de passe'),
    sousTitre: tr("Le nouveau mot de passe prendra effet après validation par un administrateur (immédiatement s'il n'y en a pas d'autre)."),
    contenu: (c) => StatefulBuilder(
      builder: (c, majEtat) => Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        ChampTexte(label: tr('Mot de passe actuel'), controleur: ancien, motDePasse: true),
        ChampTexte(label: tr('Nouveau mot de passe'), controleur: nouveau, motDePasse: true),
        ChampTexte(label: tr('Confirmer le nouveau mot de passe'), controleur: confirmation, motDePasse: true),
        ErreurChamp(erreur),
        ActionsFormulaire(
          libelle: tr('Envoyer la demande'),
          onValider: () async {
            if (nouveau.text.length < 8) {
              majEtat(() => erreur = tr('Le mot de passe doit faire au moins 8 caractères.'));
              return;
            }
            if (nouveau.text != confirmation.text) {
              majEtat(() => erreur = tr('Les deux mots de passe ne correspondent pas.'));
              return;
            }
            try {
              final r = await AppScope.lire(c).api.post('/api/auth/change-password', {'oldPassword': ancien.text, 'newPassword': nouveau.text});
              if (c.mounted) Navigator.pop(c);
              toast((r is Map ? r['message'] : null)?.toString() ?? tr('Mot de passe mis à jour.'));
            } on ApiException catch (e) {
              majEtat(() => erreur = e.message);
            }
          },
        ),
      ]),
    ),
  );
}
