import 'package:flutter/material.dart';

import '../../core/format.dart';
import '../../core/i18n.dart';
import '../../core/theme.dart';
import '../../state/app_state.dart';
import '../../widgets/charts.dart';
import '../../widgets/common.dart';

const _couleurProduits = Color(0xFF3F94D9);
const _couleurClients = Color(0xFFE5534B);
const _couleurCategories = Color(0xFF8257D6);

/// Statistiques (Administrateur) : KPI et panneau "Top produits, clients & catégories" (15-statistiques.js).
class PageStatistiques extends StatelessWidget {
  const PageStatistiques({super.key});

  @override
  Widget build(BuildContext context) {
    final etat = AppScope.of(context);
    final benefice = etat.produits.fold<double>(0, (s, p) => s + (p.prixVente - p.prixAchat) * p.quantite);
    List<PartGraphe> top(Iterable<PartGraphe> parts) {
      final l = parts.where((p) => p.valeur > 0).toList()..sort((a, b) => b.valeur.compareTo(a.valeur));
      return l.take(4).toList();
    }

    final produits = top(etat.produits.map((p) => PartGraphe(p.nom, p.valeurVente, _couleurProduits)));
    final clients = top(etat.clients.map((c) => PartGraphe(c.nom, c.totalDu, _couleurClients)));
    final parCategorie = <String, double>{};
    for (final p in etat.produits) {
      parCategorie[p.categorie] = (parCategorie[p.categorie] ?? 0) + p.valeurAchat;
    }
    final categories = top(parCategorie.entries.map((e) => PartGraphe(e.key, e.value, _couleurCategories)));

    return RefreshIndicator(
      onRefresh: etat.actualiser,
      child: ListView(padding: const EdgeInsets.fromLTRB(16, 18, 16, 30), children: [
        PageEntete(titre: tr('Statistiques'), sousTitre: tr("Vue d'ensemble de la valorisation du stock.")),
        Kpi(label: tr('Bénéfice potentiel total'), valeur: fmtFCFA(benefice), degrade: Kpi.k1, icone: 'trend'),
        const SizedBox(height: 12),
        Grille(colonnes: 2, enfants: [
          Kpi(label: tr('Nombre de catégories'), valeur: '${etat.categories.length}', degrade: Kpi.k2, icone: 'tag'),
          Kpi(label: tr('Nombre de mouvements'), valeur: fmtNombre(etat.stats.totalMouvements), degrade: Kpi.k3, icone: 'swap'),
        ]),
        const SizedBox(height: 14),
        Container(
          padding: const EdgeInsets.fromLTRB(16, 16, 16, 12),
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(Ny.radius),
            gradient: const LinearGradient(begin: Alignment.topLeft, end: Alignment.bottomRight, colors: [Ny.navy900, Color(0xFF13304F)]),
            boxShadow: const [BoxShadow(color: Color(0x33000000), blurRadius: 20, offset: Offset(0, 8))],
          ),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Row(children: [
              const _Pulsation(),
              const SizedBox(width: 8),
              Expanded(
                child: Text(tr('Top produits, clients & catégories'),
                    style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w700, fontSize: 14.5)),
              ),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                decoration: BoxDecoration(color: Ny.green500.withValues(alpha: .18), borderRadius: BorderRadius.circular(20)),
                child: Text(tr('TEMPS RÉEL'), style: const TextStyle(color: Color(0xFF4ED6A6), fontSize: 9.5, fontWeight: FontWeight.w800, letterSpacing: .5)),
              ),
            ]),
            const SizedBox(height: 14),
            _Groupe(couleur: _couleurProduits, titre: tr('Top produits (valeur de vente)'), parts: produits),
            _Groupe(couleur: _couleurClients, titre: tr('Top clients (montant total)'), parts: clients),
            _Groupe(couleur: _couleurCategories, titre: tr('Top catégories (valeur du stock)'), parts: categories),
            const _Bandeau(),
          ]),
        ),
      ]),
    );
  }
}

class _Groupe extends StatelessWidget {
  const _Groupe({required this.couleur, required this.titre, required this.parts});
  final Color couleur;
  final String titre;
  final List<PartGraphe> parts;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(bottom: 16),
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Row(children: [
            Container(width: 10, height: 10, decoration: BoxDecoration(color: couleur, borderRadius: BorderRadius.circular(3))),
            const SizedBox(width: 7),
            Text(titre, style: const TextStyle(color: Color(0xFFB9C7DA), fontSize: 11.5)),
          ]),
          const SizedBox(height: 8),
          if (parts.isEmpty)
            Padding(
              padding: const EdgeInsets.symmetric(vertical: 18),
              child: Text(tr('Pas encore de données.'), textAlign: TextAlign.center, style: const TextStyle(color: Color(0xFF8FA3BC), fontSize: 12)),
            )
          else
            HistogrammeGroupes(groupes: [(couleur, parts)], hauteur: 120),
        ]),
      );
}

class _Pulsation extends StatefulWidget {
  const _Pulsation();

  @override
  State<_Pulsation> createState() => _PulsationState();
}

class _PulsationState extends State<_Pulsation> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(vsync: this, duration: const Duration(milliseconds: 1400))..repeat();

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => RepaintBoundary(
        child: SizedBox(
          width: 14,
          height: 14,
          child: AnimatedBuilder(
            animation: _c,
            builder: (_, _) => Stack(alignment: Alignment.center, children: [
              Container(
                width: 6 + 8 * _c.value,
                height: 6 + 8 * _c.value,
                decoration: BoxDecoration(shape: BoxShape.circle, color: Ny.green500.withValues(alpha: .5 * (1 - _c.value))),
              ),
              Container(width: 7, height: 7, decoration: const BoxDecoration(shape: BoxShape.circle, color: Ny.green500)),
            ]),
          ),
        ),
      );
}

/// Bandeau défilant en bas du panneau (.pro-ticker).
class _Bandeau extends StatefulWidget {
  const _Bandeau();

  @override
  State<_Bandeau> createState() => _BandeauState();
}

class _BandeauState extends State<_Bandeau> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(vsync: this, duration: const Duration(seconds: 22))..repeat();

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final texte = tr('● SYNCHRONISATION AVEC LE STOCK EN COURS  —  ● DONNÉES MISES À JOUR EN CONTINU  —  ● ANALYSE DES VENTES EN TEMPS RÉEL  —  ');
    const style = TextStyle(color: Color(0xFF7FB2E8), fontSize: 10.5, fontWeight: FontWeight.w700, letterSpacing: .6);
    final largeur = (TextPainter(text: TextSpan(text: texte, style: style), textDirection: TextDirection.ltr)..layout()).width;
    return Container(
      height: 26,
      margin: const EdgeInsets.only(top: 2),
      decoration: BoxDecoration(border: Border(top: BorderSide(color: Colors.white.withValues(alpha: .1)))),
      child: RepaintBoundary(
        child: ClipRect(
        child: AnimatedBuilder(
          animation: _c,
          builder: (_, _) => OverflowBox(
            alignment: Alignment.centerLeft,
            maxWidth: double.infinity,
            child: Transform.translate(
              offset: Offset(-largeur * _c.value, 0),
              child: Text('$texte$texte$texte', style: style, maxLines: 1, softWrap: false),
            ),
          ),
        ),
        ),
      ),
    );
  }
}
