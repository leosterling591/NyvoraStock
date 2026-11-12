import 'package:flutter/material.dart';

import '../../core/api.dart';
import '../../core/csv.dart';
import '../../core/format.dart';
import '../../core/i18n.dart';
import '../../core/models.dart';
import '../../core/theme.dart';
import '../../state/app_state.dart';
import '../../widgets/common.dart';
import '../../widgets/dialogs.dart';

enum _TypeRapport { stock, hebdo, mensuel, annuel }

/// Rapports : stock, semaine, mois, année (16-rapports.js), partageables en CSV.
class PageRapports extends StatefulWidget {
  const PageRapports({super.key});

  @override
  State<PageRapports> createState() => _PageRapportsState();
}

class _PageRapportsState extends State<PageRapports> {
  _TypeRapport? _type;
  Map<String, dynamic>? _resultat;
  String _genereLe = '';
  bool _chargement = false;

  DateTime _debut(_TypeRapport t) {
    final n = DateTime.now();
    final jour = DateTime(n.year, n.month, n.day);
    return switch (t) {
      _TypeRapport.hebdo => jour.subtract(Duration(days: jour.weekday - 1)),
      _TypeRapport.mensuel => DateTime(n.year, n.month),
      _ => DateTime(n.year),
    };
  }

  String _titre(_TypeRapport t) => tr(switch (t) {
        _TypeRapport.stock => 'Rapport de stock',
        _TypeRapport.hebdo => 'Rapport hebdomadaire',
        _TypeRapport.mensuel => 'Rapport mensuel',
        _TypeRapport.annuel => 'Rapport annuel',
      });

  Future<void> _generer(_TypeRapport t) async {
    setState(() {
      _type = t;
      _resultat = null;
      _genereLe = nowStr();
    });
    if (t == _TypeRapport.stock) return;
    setState(() => _chargement = true);
    try {
      final r = await AppScope.lire(context).api.get('/api/rapports/periode', query: {'depuis': dateIso(_debut(t))});
      if (mounted) setState(() => _resultat = Map<String, dynamic>.from(r as Map));
    } on ApiException catch (e) {
      toast(e.message, erreur: true);
    } finally {
      if (mounted) setState(() => _chargement = false);
    }
  }

  Future<void> _partager(_TypeRapport t) async {
    final etat = AppScope.lire(context);
    try {
      if (t == _TypeRapport.stock) {
        await partagerTexte(
          'NyvoraStock_rapport_stock_${horodatageFichier()}.csv',
          versCsv(
            [tr('Nom'), tr('Catégorie'), tr('Quantité'), tr('Seuil min'), tr('Stock max'), tr('Prix achat'), tr('Prix vente'), tr('Valeur stock (achat)'), tr('Fournisseur')],
            [for (final p in etat.produits) [p.nom, p.categorie, p.quantite, p.quantiteMin, p.quantiteMax, p.prixAchat, p.prixVente, p.valeurAchat, p.fournisseur]],
          ),
        );
        return;
      }
      final depuis = dateIso(_debut(t));
      final r = await etat.api.get('/api/mouvements/export', query: {'depuis': depuis}, delai: const Duration(seconds: 120));
      final items = ((r as Map)['items'] as List).whereType<Map>();
      final prefixe = switch (t) {
        _TypeRapport.hebdo => 'rapport_hebdomadaire',
        _TypeRapport.mensuel => 'rapport_mensuel',
        _ => 'rapport_annuel',
      };
      await partagerTexte(
        'NyvoraStock_${prefixe}_${horodatageFichier()}.csv',
        versCsv(
          [tr('Date / Heure'), tr('Type'), tr('Produit'), tr('Quantité'), tr('Coût total'), tr('Motif'), tr('Fournisseur / Client')],
          [
            for (final m in items)
              [m['dateHeure'], tr(m['type'] == 'ENTREE' ? 'Entrée' : 'Sortie'), m['produitNom'], m['quantite'], m['coutTotal'], m['motif'] ?? '', m['fournisseur'] ?? ''],
          ],
        ),
      );
    } on ApiException catch (e) {
      toast(e.message, erreur: true);
    } catch (_) {
      toast(tr('Impossible de partager le fichier.'), erreur: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final etat = AppScope.of(context);
    Widget carte(_TypeRapport t, String description) => Panel(
          titre: _titre(t),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Text(tr(description), style: TextStyle(fontSize: 13, color: context.ny.muted, height: 1.4)),
            const SizedBox(height: 12),
            Row(children: [
              Expanded(child: BoutonNy(label: tr('Générer'), petit: true, onPressed: () => _generer(t))),
              const SizedBox(width: 8),
              Expanded(child: BoutonNy(label: 'CSV', icone: 'share', petit: true, style: StyleBouton.contour, onPressed: () => _partager(t))),
            ]),
          ]),
        );
    final stock = _type == _TypeRapport.stock;
    final produits = etat.produits;
    return ListeParesseuse(
      padding: const EdgeInsets.fromLTRB(16, 18, 16, 30),
      entete: [
        PageEntete(titre: tr('Rapports'), sousTitre: tr('Générez un rapport instantané à partir des données actuelles.')),
        if (_type != null) stock ? _enteteStock(etat) : _rapport(etat),
      ],
      nombre: stock ? produits.length : 0,
      ligne: (_, i) => _ligneStock(produits[i], dernier: i == produits.length - 1),
      pied: [
        carte(_TypeRapport.stock, 'Récapitulatif complet des produits, quantités et valorisations.'),
        carte(_TypeRapport.hebdo, 'Entrées, sorties et alertes depuis le début de la semaine (lundi).'),
        carte(_TypeRapport.mensuel, 'Entrées, sorties et alertes depuis le 1er du mois en cours.'),
        carte(_TypeRapport.annuel, "Entrées, sorties et alertes depuis le 1er janvier de l'année en cours."),
      ],
    );
  }

  /// Rapport de stock : totaux, puis une ligne par produit (construite à l'affichage).
  Widget _enteteStock(AppState etat) {
    final ny = context.ny;
    final valeurAchat = etat.produits.fold<double>(0, (s, p) => s + p.valeurAchat);
    final valeurVente = etat.produits.fold<double>(0, (s, p) => s + p.valeurVente);
    final unites = etat.produits.fold<int>(0, (s, p) => s + p.quantite);
    return LignePanneau(
      premier: true,
      dernier: etat.produits.isEmpty,
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        TitrePanneau('${_titre(_TypeRapport.stock)} — ${tr('généré le')} $_genereLe'),
        KvRow(label: tr('Produits référencés'), valeur: '${etat.produits.length}'),
        KvRow(label: tr('Unités en stock'), valeur: fmtNombre(unites)),
        KvRow(label: tr("Valeur au prix d'achat"), valeur: fmtFCFA(valeurAchat)),
        KvRow(label: tr('Valeur au prix de vente'), valeur: fmtFCFA(valeurVente)),
        KvRow(label: tr('Bénéfice potentiel'), valeur: fmtFCFA(valeurVente - valeurAchat), couleur: ny.sombre ? Ny.green500 : Ny.green600, dernier: true),
        const SizedBox(height: 10),
      ]),
    );
  }

  Widget _ligneStock(Produit p, {required bool dernier}) {
    final ny = context.ny;
    return LignePanneau(
      dernier: dernier,
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 5),
        child: Row(children: [
          Expanded(child: Text(p.nom, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 12.5))),
          Text('${p.quantite}', style: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w700)),
          SizedBox(width: 110, child: Text(fmtFCFA(p.valeurAchat), textAlign: TextAlign.right, style: TextStyle(fontSize: 12, color: ny.muted))),
        ]),
      ),
    );
  }

  Widget _rapport(AppState etat) {
    final ny = context.ny;
    final t = _type!;
    final titre = '${_titre(t)} — ${tr('généré le')} $_genereLe';
    if (_chargement) return Panel(titre: titre, child: BlocChargement(texte: tr('Chargement...')));
    final r = _resultat;
    if (r == null) return const SizedBox.shrink();
    final recents = (r['recents'] as List? ?? const []).whereType<Map>().map((m) => Mouvement.fromJson(Map<String, dynamic>.from(m))).toList();
    final total = (r['total'] as num?)?.toInt() ?? recents.length;
    return Panel(
      titre: titre,
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        KvRow(label: tr('Période couverte'), valeur: '${tr('depuis le')} ${dateCourte(_debut(t))}'),
        KvRow(label: tr('Entrées de stock'), valeur: '${r['entrees'] ?? 0}'),
        KvRow(label: tr('Sorties de stock'), valeur: '${r['sorties'] ?? 0}'),
        KvRow(label: tr('Coût total des entrées'), valeur: fmtFCFA((r['coutEntrees'] as num?) ?? 0)),
        KvRow(label: tr('Valeur des ventes (sorties)'), valeur: fmtFCFA((r['valeurVentes'] as num?) ?? 0)),
        KvRow(label: tr('Alertes générées sur la période'), valeur: '${r['alertes'] ?? 0}', dernier: true),
        const SizedBox(height: 10),
        if (recents.isEmpty)
          Vide(texte: tr('Aucun mouvement enregistré sur cette période.'), icone: 'clock')
        else ...[
          for (final m in recents)
            Padding(
              padding: const EdgeInsets.symmetric(vertical: 5),
              child: Row(children: [
                Pill(tr(m.entree ? 'Entrée' : 'Sortie'), ton: m.entree ? Ton.vert : Ton.rouge),
                const SizedBox(width: 8),
                Expanded(child: Text(m.produitNom, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 12.5))),
                Text('${m.quantite}', style: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w700)),
                const SizedBox(width: 8),
                Text(m.dateHeure.split(' ').first, style: TextStyle(fontSize: 11, color: ny.muted)),
              ]),
            ),
          if (total > recents.length)
            Padding(
              padding: const EdgeInsets.only(top: 6),
              child: Text(
                enAnglais ? '... and ${total - recents.length} more movement(s) in the period.' : '... et ${total - recents.length} mouvement(s) supplémentaire(s) sur la période.',
                style: TextStyle(color: ny.muted, fontSize: 12),
              ),
            ),
        ],
      ]),
    );
  }
}
