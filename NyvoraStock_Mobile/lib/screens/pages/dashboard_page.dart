import 'package:flutter/material.dart';

import '../../core/format.dart';
import '../../core/i18n.dart';
import '../../core/models.dart';
import '../../core/search.dart';
import '../../core/theme.dart';
import '../../state/app_state.dart';
import '../../widgets/charts.dart';
import '../../widgets/common.dart';
import '../../widgets/dialogs.dart';

const _maxCategoriesGraphe = 20;

class PageTableauDeBord extends StatefulWidget {
  const PageTableauDeBord({super.key});

  @override
  State<PageTableauDeBord> createState() => _PageTableauDeBordState();
}

class _PageTableauDeBordState extends State<PageTableauDeBord> {
  int? _selection;

  @override
  Widget build(BuildContext context) {
    final etat = AppScope.of(context);
    final ny = context.ny;
    final config = etat.configEntreprise;
    final nomMagasin = '${config['nomEntreprise'] ?? ''}'.trim().isEmpty ? 'NyvoraStock' : '${config['nomEntreprise']}';
    final ville = '${config['ville'] ?? ''}'.trim().isEmpty ? 'Yaoundé' : '${config['ville']}';
    final produits = etat.produits;
    final valeurStock = produits.fold<double>(0, (s, p) => s + p.valeurAchat);
    final valeurVente = produits.fold<double>(0, (s, p) => s + p.valeurVente);
    final alertes = etat.alertesActives;
    final faibles = produits
        .where((p) => p.niveau != NiveauStock.normal && p.niveau != NiveauStock.surstockage)
        .toList()
      ..sort((a, b) => a.quantite.compareTo(b.quantite));
    final previsions = produits.where((p) => p.quantite < p.quantiteMax && p.quantite <= p.quantiteMin).take(5).toList();

    return RefreshIndicator(
      onRefresh: etat.actualiser,
      child: ListView(padding: const EdgeInsets.fromLTRB(16, 18, 16, 24), children: [
        PageEntete(titre: tr('Bienvenue dans votre espace de gestion !'), sousTitre: '$nomMagasin · $ville · ${nowStr()}'),
        if (!etat.donneesChargees)
          BlocChargement(texte: etat.erreurChargement ?? tr('Ouverture de NyvoraStock...'))
        else ...[
          Grille(colonnes: 2, enfants: [
            Kpi(label: tr('Produits en stock'), valeur: '${produits.length}', degrade: Kpi.k1, icone: 'box', onTap: () => etat.allerA('produits')),
            Kpi(label: tr('Fournisseurs'), valeur: '${etat.fournisseurs.length}', degrade: Kpi.k2, icone: 'truck', onTap: () => etat.allerA('fournisseurs')),
            Kpi(label: tr('Valeur du stock'), valeur: fmtFCFA(valeurStock), degrade: Kpi.k3, icone: 'trend', onTap: () => etat.allerA('produits')),
            Kpi(label: tr('Clients enregistrés'), valeur: '${etat.clients.length}', degrade: Kpi.k4, onTap: () => etat.allerA('clients')),
          ]),
          const SizedBox(height: 14),
          Panel(
            titre: tr("Aujourd'hui"),
            child: Column(children: [
              KvRow(label: tr('Ventes potentielles (sorties)'), valeur: fmtFCFA(etat.stats.valeurVentesTotal)),
              KvRow(label: tr('Mouvements enregistrés'), valeur: fmtNombre(etat.stats.totalMouvements)),
              KvRow(
                label: tr('Alertes actives'),
                valeur: '${alertes.length}',
                couleur: alertes.isNotEmpty ? Ny.red600 : null,
                dernier: true,
                onTap: () => etat.allerA('alertes'),
              ),
            ]),
          ),
          Panel(
            titre: tr('Valorisation du stock'),
            child: Column(children: [
              KvRow(label: tr("Valeur au prix d'achat"), valeur: fmtFCFA(valeurStock)),
              KvRow(label: tr('Valeur au prix de vente'), valeur: fmtFCFA(valeurVente)),
              KvRow(
                label: tr('Bénéfice potentiel'),
                valeur: fmtFCFA(valeurVente - valeurStock),
                couleur: ny.sombre ? Ny.green500 : Ny.green600,
                dernier: true,
              ),
            ]),
          ),
          _repartition(etat),
          Panel(
            titre: tr('Alerte stock'),
            child: faibles.isEmpty
                ? Vide(texte: tr('Aucune alerte de stock pour le moment.'), icone: 'check')
                : Column(children: [
                    for (var i = 0; i < faibles.length && i < 5; i++) _LigneAlerte(rang: i + 1, produit: faibles[i], dernier: i == 4 || i == faibles.length - 1),
                  ]),
          ),
          Panel(
            titre: tr('Prévisions de réapprovisionnement'),
            child: previsions.isEmpty
                ? Vide(texte: tr('Aucun réapprovisionnement à prévoir.'), icone: 'check')
                : Column(children: [
                    for (var i = 0; i < previsions.length; i++)
                      _LigneSimple(
                        rang: i + 1,
                        libelle: previsions[i].nom,
                        valeur: '+${previsions[i].quantiteMax - previsions[i].quantite}',
                        couleur: ny.sombre ? Ny.green500 : Ny.green600,
                        dernier: i == previsions.length - 1,
                      ),
                  ]),
          ),
        ],
      ]),
    );
  }

  List<PartGraphe> _donneesCategories(AppState etat) {
    final comptes = <String, int>{};
    for (final p in etat.produits) {
      final nom = p.categorie.trim();
      comptes[nom] = (comptes[nom] ?? 0) + 1;
    }
    final couleurs = couleursCategories([for (final c in etat.categories) (c.id, c.nom)], comptes.keys.where((n) => n.isNotEmpty));
    final connues = etat.categories.map((c) => c.nom).toSet();
    final parts = comptes.entries
        .map((e) => PartGraphe(
              e.key.isEmpty ? tr('Sans catégorie') : e.key,
              e.value.toDouble(),
              e.key.isEmpty ? couleurSansCategorie : couleurs[e.key]!,
              cle: connues.contains(e.key) ? e.key : null,
            ))
        .toList()
      ..sort((a, b) => b.valeur.compareTo(a.valeur) != 0 ? b.valeur.compareTo(a.valeur) : a.libelle.compareTo(b.libelle));
    return parts;
  }

  List<PartGraphe> _avecPourcentages(List<PartGraphe> parts) {
    final pct = pourcentagesEntiers(parts.map((p) => p.valeur).toList());
    return [for (var i = 0; i < parts.length; i++) PartGraphe(parts[i].libelle, parts[i].valeur, parts[i].couleur, pct: textePourcentage(pct[i]), cle: parts[i].cle)];
  }

  Widget _repartition(AppState etat) {
    final ny = context.ny;
    final total = etat.produits.length;
    if (total == 0) {
      return Panel(titre: tr('Répartition des produits par catégorie'), child: Vide(texte: tr('Aucun produit enregistré pour le moment.'), icone: 'box'));
    }
    final toutes = _donneesCategories(etat);
    var parts = toutes.take(_maxCategoriesGraphe).toList();
    final reste = toutes.skip(_maxCategoriesGraphe).toList();
    if (reste.isNotEmpty) {
      parts.add(PartGraphe(
        enAnglais ? 'Other (${reste.length} categories)' : 'Autres (${reste.length} catégorie${reste.length > 1 ? 's' : ''})',
        reste.fold<double>(0, (s, p) => s + p.valeur),
        couleurAutresCategories,
        cle: '*autres*',
      ));
    }
    parts = _avecPourcentages(parts);
    final nbCat = toutes.length;
    final resume = enAnglais
        ? '$nbCat categor${nbCat > 1 ? 'ies' : 'y'} · $total product${total > 1 ? 's' : ''}'
        : '$nbCat catégorie${nbCat > 1 ? 's' : ''} · $total produit${total > 1 ? 's' : ''}';
    return Panel(
      titre: tr('Répartition des produits par catégorie'),
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Text(resume, style: TextStyle(color: ny.muted, fontSize: 12.5)),
        const SizedBox(height: 10),
        Center(
          child: GestureDetector(
            onTap: () => setState(() => _selection = null),
            child: Camembert(parts: parts, taille: 210, selection: _selection),
          ),
        ),
        const SizedBox(height: 12),
        for (var i = 0; i < parts.length; i++)
          InkWell(
            borderRadius: BorderRadius.circular(8),
            onTap: () {
              final p = parts[i];
              if (p.cle == '*autres*') {
                _toutesCategories(etat);
              } else if (p.cle != null) {
                etat.voirProduitsDeCategorie(p.cle!);
              } else {
                setState(() => _selection = _selection == i ? null : i);
              }
            },
            onLongPress: () => setState(() => _selection = _selection == i ? null : i),
            child: Padding(
              padding: const EdgeInsets.symmetric(vertical: 7, horizontal: 4),
              child: Row(children: [
                Container(width: 11, height: 11, decoration: BoxDecoration(color: parts[i].couleur, borderRadius: BorderRadius.circular(3))),
                const SizedBox(width: 10),
                Expanded(child: Text(parts[i].libelle, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600))),
                Text(_nbProduits(parts[i].valeur.toInt()), style: TextStyle(fontSize: 12, color: ny.muted)),
                SizedBox(width: 52, child: Text(parts[i].pct, textAlign: TextAlign.right, style: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w700))),
              ]),
            ),
          ),
        if (reste.isNotEmpty)
          Align(
            alignment: Alignment.centerLeft,
            child: TextButton(
              onPressed: () => _toutesCategories(etat),
              child: Text(enAnglais ? 'View all categories ($nbCat)' : 'Voir toutes les catégories ($nbCat)'),
            ),
          ),
      ]),
    );
  }

  String _nbProduits(int nb) => enAnglais ? '$nb product${nb > 1 ? 's' : ''}' : '$nb produit${nb > 1 ? 's' : ''}';

  void _toutesCategories(AppState etat) {
    final toutes = _avecPourcentages(_donneesCategories(etat));
    final max = toutes.fold<double>(1, (m, p) => p.valeur > m ? p.valeur : m);
    var q = '';
    ouvrirFeuille<void>(
      context,
      titre: tr('Toutes les catégories'),
      sousTitre: enAnglais
          ? '${toutes.length} categories · ${etat.produits.length} products, from the largest to the smallest.'
          : '${toutes.length} catégories · ${etat.produits.length} produits, de la plus fournie à la moins fournie.',
      contenu: (c) => StatefulBuilder(builder: (c, majEtat) {
        final liste = filtrer(toutes, q, (p) => [p.libelle]);
        return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          ChampRecherche(indice: tr('Rechercher une catégorie...'), onChanged: (v) => majEtat(() => q = v)),
          const SizedBox(height: 10),
          if (liste.isEmpty) Vide(texte: tr('Aucune catégorie ne correspond à la recherche.')),
          for (final p in liste)
            InkWell(
              onTap: p.cle == null
                  ? null
                  : () {
                      Navigator.pop(c);
                      etat.voirProduitsDeCategorie(p.cle!);
                    },
              child: Padding(
                padding: const EdgeInsets.symmetric(vertical: 8),
                child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  Row(children: [
                    Container(width: 10, height: 10, decoration: BoxDecoration(color: p.couleur, borderRadius: BorderRadius.circular(3))),
                    const SizedBox(width: 8),
                    Expanded(child: Text(p.libelle, overflow: TextOverflow.ellipsis, style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13))),
                    Text('${_nbProduits(p.valeur.toInt())} · ${p.pct}', style: TextStyle(fontSize: 12, color: c.ny.muted)),
                  ]),
                  const SizedBox(height: 6),
                  Jauge(fraction: p.valeur / max, couleur: p.couleur, hauteur: 6),
                ]),
              ),
            ),
        ]);
      }),
    );
  }
}

class _LigneAlerte extends StatelessWidget {
  const _LigneAlerte({required this.rang, required this.produit, required this.dernier});
  final int rang;
  final Produit produit;
  final bool dernier;

  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.symmetric(vertical: 10),
        decoration: BoxDecoration(border: dernier ? null : Border(bottom: BorderSide(color: context.ny.borderSoft))),
        child: Row(children: [
          SizedBox(width: 22, child: Text('$rang', style: TextStyle(color: context.ny.muted, fontSize: 12.5))),
          Expanded(child: Text(produit.nom, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 13.5))),
          Text('${produit.quantite}', style: const TextStyle(color: Ny.red600, fontWeight: FontWeight.w700, fontSize: 13.5)),
          const SizedBox(width: 10),
          Pill(produit.niveau.libelle, ton: produit.niveau.ton),
        ]),
      );
}

class _LigneSimple extends StatelessWidget {
  const _LigneSimple({required this.rang, required this.libelle, required this.valeur, this.couleur, required this.dernier});
  final int rang;
  final String libelle, valeur;
  final Color? couleur;
  final bool dernier;

  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.symmetric(vertical: 10),
        decoration: BoxDecoration(border: dernier ? null : Border(bottom: BorderSide(color: context.ny.borderSoft))),
        child: Row(children: [
          SizedBox(width: 22, child: Text('$rang', style: TextStyle(color: context.ny.muted, fontSize: 12.5))),
          Expanded(child: Text(libelle, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 13.5))),
          Text(valeur, style: TextStyle(color: couleur, fontWeight: FontWeight.w700, fontSize: 13.5)),
        ]),
      );
}
