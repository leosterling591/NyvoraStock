import 'package:flutter/material.dart';

import '../../core/api.dart';
import '../../core/format.dart';
import '../../core/i18n.dart';
import '../../core/icons.dart';
import '../../core/models.dart';
import '../../core/search.dart';
import '../../core/theme.dart';
import '../../state/app_state.dart';
import '../../widgets/common.dart';
import '../../widgets/dialogs.dart';

class PageCategories extends StatefulWidget {
  const PageCategories({super.key});

  @override
  State<PageCategories> createState() => _PageCategoriesState();
}

class _PageCategoriesState extends State<PageCategories> {
  String _q = '';

  @override
  Widget build(BuildContext context) {
    final etat = AppScope.of(context);
    final ny = context.ny;
    final liste = filtrer(etat.categories, _q, (c) => [c.nom, c.description]);
    final n = etat.categories.length;
    return Scaffold(
      backgroundColor: Colors.transparent,
      floatingActionButton: FloatingActionButton.extended(
        heroTag: 'nouvelle-categorie',
        onPressed: () => _formulaire(null),
        backgroundColor: Ny.blue600,
        foregroundColor: Colors.white,
        icon: const NyIcon('plus', taille: 18, couleur: Colors.white),
        label: Text(tr('Nouvelle catégorie'), style: const TextStyle(fontWeight: FontWeight.w700)),
      ),
      body: RefreshIndicator(
        onRefresh: etat.actualiser,
        child: ListView(padding: const EdgeInsets.fromLTRB(16, 18, 16, 96), children: [
          PageEntete(titre: tr('Gestion des catégories'), sousTitre: enAnglais ? '$n categor${n == 1 ? 'y' : 'ies'}' : '$n catégorie(s)'),
          ChampRecherche(indice: tr('Rechercher une catégorie...'), onChanged: (v) => setState(() => _q = v)),
          const SizedBox(height: 12),
          if (liste.isEmpty)
            Vide(texte: tr('Aucune catégorie ne correspond à la recherche.'))
          else
            Panel(
              padding: EdgeInsets.zero,
              child: Column(children: [
                for (var i = 0; i < liste.length; i++)
                  _LigneCategorie(
                    categorie: liste[i],
                    nbProduits: etat.produits.where((p) => p.categorie == liste[i].nom).length,
                    dernier: i == liste.length - 1,
                    onTap: () => etat.voirProduitsDeCategorie(liste[i].nom),
                    onModifier: () => _formulaire(liste[i]),
                    onSupprimer: () => _supprimer(liste[i]),
                    ny: ny,
                  ),
              ]),
            ),
        ]),
      ),
    );
  }

  Future<void> _formulaire(Categorie? cat) {
    final etat = AppScope.lire(context);
    final nom = TextEditingController(text: cat?.nom ?? '');
    final desc = TextEditingController(text: cat?.description ?? '');
    String? erreur;
    return ouvrirFeuille<void>(
      context,
      titre: tr(cat == null ? 'Nouvelle catégorie' : 'Modifier la catégorie'),
      contenu: (c) => StatefulBuilder(
        builder: (c, majEtat) => Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          ChampTexte(label: tr('Nom'), controleur: nom),
          ErreurChamp(erreur),
          ChampTexte(label: tr('Description'), controleur: desc, lignes: 3),
          ActionsFormulaire(onValider: () async {
            if (nom.text.trim().isEmpty) {
              toast(tr('Le nom est requis.'), erreur: true);
              return;
            }
            final donnees = {'nom': nom.text.trim(), 'description': desc.text.trim()};
            try {
              if (cat == null) {
                await etat.api.post('/api/categories', donnees);
              } else {
                await etat.api.put('/api/categories/${cat.id}', donnees);
              }
              if (c.mounted) Navigator.pop(c);
              toast(tr(cat == null ? 'Catégorie ajoutée.' : 'Catégorie mise à jour.'));
              await etat.chargerTout();
            } on ApiException catch (e) {
              if (RegExp('existe déjà', caseSensitive: false).hasMatch(e.message)) majEtat(() => erreur = '⚠ ${e.message}');
              toast(e.message, erreur: true);
            }
          }),
        ]),
      ),
    );
  }

  Future<void> _supprimer(Categorie cat) async {
    final etat = AppScope.lire(context);
    if (!await confirmer(context, titre: trf('Supprimer la catégorie "{nom}" ?', {'nom': cat.nom}), message: tr('Cette action est irréversible.'))) return;
    try {
      await etat.api.delete('/api/categories/${cat.id}');
      toast(tr('Catégorie supprimée.'));
      await etat.chargerTout();
    } on ApiException catch (e) {
      if (!RegExp('produit', caseSensitive: false).hasMatch(e.message)) {
        toast(e.message, erreur: true);
        return;
      }
      if (!mounted) return;
      final tout = await confirmer(context,
          titre: trf('Supprimer "{nom}" et tous ses produits ?', {'nom': cat.nom}), message: e.message, libelleOk: tr('Tout supprimer'));
      if (!tout) return;
      try {
        final r = await etat.api.delete('/api/categories/${cat.id}', query: {'force': 'true'});
        final n = r is Map && r['produitsSupprimes'] is num ? (r['produitsSupprimes'] as num).toInt() : 0;
        toast(n > 0
            ? (enAnglais ? 'Category and $n product(s) deleted.' : 'Catégorie et $n produit(s) supprimés.')
            : tr('Catégorie supprimée.'));
        await etat.chargerTout();
      } on ApiException catch (e2) {
        toast(e2.message, erreur: true);
      }
    }
  }
}

class _LigneCategorie extends StatelessWidget {
  const _LigneCategorie({
    required this.categorie,
    required this.nbProduits,
    required this.dernier,
    required this.onTap,
    required this.onModifier,
    required this.onSupprimer,
    required this.ny,
  });
  final Categorie categorie;
  final int nbProduits;
  final bool dernier;
  final VoidCallback onTap, onModifier, onSupprimer;
  final NyPalette ny;

  @override
  Widget build(BuildContext context) => InkWell(
        onTap: onTap,
        child: Container(
          padding: const EdgeInsets.fromLTRB(14, 10, 4, 10),
          decoration: BoxDecoration(border: dernier ? null : Border(bottom: BorderSide(color: ny.borderSoft))),
          child: Row(children: [
            Container(
              width: 36,
              height: 36,
              alignment: Alignment.center,
              decoration: BoxDecoration(color: ny.blue100, borderRadius: BorderRadius.circular(9)),
              child: NyIcon('tag', taille: 17, couleur: ny.lien),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(categorie.nom, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14)),
                Text(categorie.description.isEmpty ? '—' : categorie.description,
                    maxLines: 2, overflow: TextOverflow.ellipsis, style: TextStyle(color: ny.muted, fontSize: 12)),
              ]),
            ),
            Pill(enAnglais ? '$nbProduits product(s)' : '$nbProduits produit(s)', ton: nbProduits > 0 ? Ton.bleu : Ton.gris),
            BoutonIcone('edit', onPressed: onModifier, tooltip: tr('Modifier')),
            BoutonIcone('trash', onPressed: onSupprimer, tooltip: tr('Supprimer')),
          ]),
        ),
      );
}
