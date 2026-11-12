import 'package:flutter/material.dart';

import '../../core/api.dart';
import '../../core/csv.dart';
import '../../core/i18n.dart';
import '../../core/icons.dart';
import '../../core/theme.dart';
import '../../state/app_state.dart';
import '../../widgets/common.dart';
import '../../widgets/dialogs.dart';

/// Export des données en CSV (doExport du poste), partagé depuis le téléphone.
class PageExport extends StatelessWidget {
  const PageExport({super.key});

  Future<void> _exporter(AppState etat, String type) async {
    var entetes = <String>[];
    var lignes = <List<Object?>>[];
    try {
      switch (type) {
        case 'produits':
          entetes = ['ID', tr('Nom'), tr('Catégorie'), tr('Quantité'), tr('Prix achat'), tr('Prix vente'), tr('Seuil min'), tr('Stock max'), tr('Fournisseur')];
          lignes = [
            for (final p in etat.produits) [p.id, p.nom, p.categorie, p.quantite, p.prixAchat, p.prixVente, p.quantiteMin, p.quantiteMax, p.fournisseur],
          ];
        case 'fournisseurs':
          entetes = ['ID', tr('Nom'), tr('Téléphone'), tr('Email'), tr('Ville')];
          lignes = [for (final f in etat.fournisseurs) [f.id, f.nom, f.telephone, f.email, f.ville]];
        case 'mouvements':
          final r = await etat.api.get('/api/mouvements/export', delai: const Duration(seconds: 120));
          final items = ((r as Map)['items'] as List).whereType<Map>();
          entetes = ['ID', tr('Date / Heure'), tr('Type'), tr('Produit'), tr('Quantité'), tr('Coût total'), tr('Motif'), tr('Fournisseur / Client')];
          lignes = [
            for (final m in items)
              [m['id'], m['dateHeure'], tr(m['type'] == 'ENTREE' ? 'Entrée' : 'Sortie'), m['produitNom'], m['quantite'], m['coutTotal'], m['motif'], m['fournisseur']],
          ];
        case 'clients':
          entetes = ['ID', tr('Nom'), tr('Type'), tr('Total dû'), tr('Total payé')];
          lignes = [for (final c in etat.clients) [c.id, c.nom, c.type, c.totalDu, c.totalPaye]];
      }
      await partagerTexte('$type.csv', versCsv(entetes, lignes));
    } on ApiException catch (e) {
      toast(e.message, erreur: true);
    } catch (_) {
      toast(tr('Impossible de partager le fichier.'), erreur: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final etat = AppScope.of(context);
    final ny = context.ny;
    Widget carte(String titre, String type, String icone, int n) => Panel(
          titre: tr(titre),
          child: Row(children: [
            NyIcon(icone, taille: 20, couleur: ny.muted),
            const SizedBox(width: 10),
            Expanded(child: Text('$n ${tr('ligne(s)')}', style: TextStyle(color: ny.muted, fontSize: 13))),
            BoutonNy(label: 'CSV', icone: 'download', petit: true, style: StyleBouton.contour, onPressed: () => _exporter(etat, type)),
          ]),
        );
    return ListView(padding: const EdgeInsets.fromLTRB(16, 18, 16, 30), children: [
      PageEntete(titre: tr('Export des données'), sousTitre: tr('Partagez vos données au format CSV (ouvrable dans Excel).')),
      carte('Produits', 'produits', 'box', etat.produits.length),
      carte('Fournisseurs', 'fournisseurs', 'truck', etat.fournisseurs.length),
      carte('Mouvements', 'mouvements', 'swap', etat.stats.totalMouvements),
      carte('Clients', 'clients', 'users', etat.clients.length),
    ]);
  }
}
