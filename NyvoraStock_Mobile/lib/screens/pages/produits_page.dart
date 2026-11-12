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

class PageProduits extends StatefulWidget {
  const PageProduits({super.key});

  @override
  State<PageProduits> createState() => _PageProduitsState();
}

class _PageProduitsState extends State<PageProduits> {
  final Set<int> _selection = {};

  @override
  Widget build(BuildContext context) {
    final etat = AppScope.of(context);
    final f = etat.filtreProduits;
    final mots = motsDeRecherche(f.q);
    final liste = etat.produits
        .where((p) => (mots.isEmpty || correspondTousLesMots([p.nom, p.categorie, p.fournisseur], mots)) && (f.categorie.isEmpty || p.categorie == f.categorie))
        .toList();
    final filtreActif = f.q.isNotEmpty || f.categorie.isNotEmpty;
    final compteur = enAnglais
        ? (filtreActif ? '${liste.length} product(s) found out of ${etat.produits.length} listed' : '${etat.produits.length} product(s) listed')
        : (filtreActif ? '${liste.length} produit(s) trouvé(s) sur ${etat.produits.length} référencé(s)' : '${etat.produits.length} produit(s) référencé(s)');

    return Scaffold(
      backgroundColor: Colors.transparent,
      floatingActionButton: _selection.isEmpty
          ? FloatingActionButton.extended(
              heroTag: 'nouveau-produit',
              onPressed: () => ouvrirFormulaireProduit(context, null),
              backgroundColor: Ny.blue600,
              foregroundColor: Colors.white,
              icon: const NyIcon('plus', taille: 18, couleur: Colors.white),
              label: Text(tr('Nouveau produit'), style: const TextStyle(fontWeight: FontWeight.w700)),
            )
          : null,
      body: RefreshIndicator(
        onRefresh: etat.actualiser,
        child: CustomScrollView(slivers: [
          SliverPadding(
            padding: const EdgeInsets.fromLTRB(16, 18, 16, 0),
            sliver: SliverList.list(children: [
              PageEntete(titre: tr('Gestion des produits'), sousTitre: compteur),
              if (_selection.isNotEmpty) _barreSelection(etat, liste),
              ChampRecherche(
                indice: tr('Rechercher un produit...'),
                valeurInitiale: f.q,
                onChanged: (v) => setState(() => f.q = v),
              ),
              const SizedBox(height: 10),
              SizedBox(
                height: 36,
                child: ListView(scrollDirection: Axis.horizontal, children: [
                  _Puce(tr('Toutes catégories'), f.categorie.isEmpty, () => setState(() => f.categorie = '')),
                  for (final c in etat.categories)
                    _Puce(c.nom, f.categorie == c.nom, () => setState(() => f.categorie = f.categorie == c.nom ? '' : c.nom)),
                ]),
              ),
              const SizedBox(height: 12),
            ]),
          ),
          if (liste.isEmpty)
            SliverToBoxAdapter(child: Vide(texte: tr('Aucun produit ne correspond à la recherche.')))
          else
            SliverPadding(
              padding: const EdgeInsets.fromLTRB(16, 0, 16, 96),
              sliver: SliverList.builder(
                itemCount: liste.length,
                itemBuilder: (c, i) {
                  final p = liste[i];
                  final choisi = _selection.contains(p.id);
                  return CarteProduit(
                    produit: p,
                    selectionne: choisi,
                    onTap: _selection.isNotEmpty
                        ? () => setState(() => choisi ? _selection.remove(p.id) : _selection.add(p.id))
                        : () => ouvrirFormulaireProduit(context, p),
                    onLongPress: () => setState(() => choisi ? _selection.remove(p.id) : _selection.add(p.id)),
                    onSupprimer: () => supprimerProduit(context, p),
                  );
                },
              ),
            ),
        ]),
      ),
    );
  }

  Widget _barreSelection(AppState etat, List<Produit> liste) {
    final ny = context.ny;
    return Container(
      margin: const EdgeInsets.only(bottom: 12),
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
      decoration: BoxDecoration(color: ny.tintBlue, borderRadius: BorderRadius.circular(10), border: Border.all(color: ny.border)),
      child: Row(children: [
        Checkbox(
          value: liste.every((p) => _selection.contains(p.id)),
          onChanged: (v) => setState(() => v == true ? _selection.addAll(liste.map((p) => p.id)) : _selection.clear()),
        ),
        Expanded(child: Text(trf('{n} élément(s) sélectionné(s)', {'n': _selection.length}), style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13))),
        TextButton(onPressed: () => setState(_selection.clear), child: Text(tr('Annuler'))),
        BoutonNy(
          label: tr('Supprimer'),
          style: StyleBouton.rouge,
          petit: true,
          onPressed: () async {
            final ids = [..._selection];
            if (!await confirmer(context, titre: trf('Supprimer {n} produit(s) ?', {'n': ids.length}), message: tr('Cette action est irréversible.'))) return;
            var ok = 0;
            for (final id in ids) {
              try {
                await etat.api.delete('/api/produits/$id');
                ok++;
              } on ApiException catch (e) {
                toast(e.message, erreur: true);
              }
            }
            setState(_selection.clear);
            if (ok > 0) toast(trf('{n} produit(s) supprimé(s).', {'n': ok}));
            await etat.chargerTout();
          },
        ),
      ]),
    );
  }
}

class _Puce extends StatelessWidget {
  const _Puce(this.texte, this.actif, this.onTap);
  final String texte;
  final bool actif;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final ny = context.ny;
    return Padding(
      padding: const EdgeInsets.only(right: 8),
      child: Material(
        color: actif ? Ny.blue500 : ny.card,
        shape: StadiumBorder(side: BorderSide(color: actif ? Ny.blue500 : ny.border)),
        child: InkWell(
          customBorder: const StadiumBorder(),
          onTap: onTap,
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
            child: Text(texte, style: TextStyle(fontSize: 12.5, fontWeight: FontWeight.w600, color: actif ? Colors.white : ny.text)),
          ),
        ),
      ),
    );
  }
}

/// Carte d'un produit (équivalent d'une ligne du tableau des produits).
class CarteProduit extends StatelessWidget {
  const CarteProduit({super.key, required this.produit, this.onTap, this.onLongPress, this.onSupprimer, this.selectionne = false});
  final Produit produit;
  final VoidCallback? onTap, onLongPress, onSupprimer;
  final bool selectionne;

  @override
  Widget build(BuildContext context) {
    final ny = context.ny;
    final p = produit;
    final n = p.niveau;
    final pct = p.quantiteMax <= 0 ? 1.0 : p.quantite / p.quantiteMax;
    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: Material(
        color: selectionne ? ny.tintBlue : ny.card,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(Ny.radius),
          side: BorderSide(color: selectionne ? Ny.blue400 : ny.border, width: selectionne ? 1.5 : 1),
        ),
        child: InkWell(
          borderRadius: BorderRadius.circular(Ny.radius),
          onTap: onTap,
          onLongPress: onLongPress,
          child: Padding(
            padding: const EdgeInsets.fromLTRB(14, 12, 6, 12),
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(p.nom, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14.5)),
                    const SizedBox(height: 2),
                    Text('#${p.id}${p.fournisseur.isNotEmpty ? ' · ${p.fournisseur}' : ''}',
                        overflow: TextOverflow.ellipsis, style: TextStyle(color: ny.muted, fontSize: 11.5)),
                  ]),
                ),
                const SizedBox(width: 8),
                Pill(n.libelle, ton: n.ton),
                if (onSupprimer != null)
                  SizedBox(
                    width: 36,
                    height: 30,
                    child: IconButton(
                      padding: EdgeInsets.zero,
                      onPressed: onSupprimer,
                      icon: NyIcon('trash', taille: 16, couleur: ny.muted),
                    ),
                  ),
              ]),
              const SizedBox(height: 10),
              Padding(
                padding: const EdgeInsets.only(right: 8),
                child: Row(children: [
                  Pill(p.categorie.isEmpty ? '—' : p.categorie),
                  const SizedBox(width: 10),
                  Text(trf('{q} en stock', {'q': p.quantite}), style: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w700)),
                  const Spacer(),
                  Text('min ${p.quantiteMin} · max ${p.quantiteMax}', style: TextStyle(fontSize: 11.5, color: ny.muted)),
                ]),
              ),
              const SizedBox(height: 6),
              Padding(padding: const EdgeInsets.only(right: 8), child: Jauge(fraction: pct, couleur: couleurTon(n.ton))),
              const SizedBox(height: 10),
              Padding(
                padding: const EdgeInsets.only(right: 8),
                child: Row(children: [
                  _Valeur(tr('Prix achat'), fmtFCFA(p.prixAchat)),
                  _Valeur(tr('Prix vente'), fmtFCFA(p.prixVente)),
                  _Valeur(tr('Valeur stock'), fmtFCFA(p.valeurAchat), droite: true),
                ]),
              ),
            ]),
          ),
        ),
      ),
    );
  }
}

class _Valeur extends StatelessWidget {
  const _Valeur(this.libelle, this.valeur, {this.droite = false});
  final String libelle, valeur;
  final bool droite;

  @override
  Widget build(BuildContext context) => Expanded(
        child: Column(crossAxisAlignment: droite ? CrossAxisAlignment.end : CrossAxisAlignment.start, children: [
          Text(libelle.toUpperCase(), style: TextStyle(fontSize: 9.5, letterSpacing: .5, fontWeight: FontWeight.w700, color: context.ny.muted)),
          const SizedBox(height: 2),
          FittedBox(fit: BoxFit.scaleDown, child: Text(valeur, style: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w600))),
        ]),
      );
}

final _avertissementForcable = RegExp(r"surstockage|maximum autorisé|prix de vente.*inférieur au prix d'achat", caseSensitive: false);

/// Fenêtre "Nouveau produit" / "Modifier le produit" (produitForm + openProduitForm).
Future<void> ouvrirFormulaireProduit(BuildContext context, Produit? p) {
  final etat = AppScope.lire(context);
  final nom = TextEditingController(text: p?.nom ?? '');
  final qte = TextEditingController(text: '${p?.quantite ?? 0}');
  final pa = TextEditingController(text: p == null ? '0' : fmtSaisie(p.prixAchat));
  final pv = TextEditingController(text: p == null ? '0' : fmtSaisie(p.prixVente));
  final min = TextEditingController(text: '${p?.quantiteMin ?? 5}');
  final max = TextEditingController(text: '${p?.quantiteMax ?? 50}');
  var categorie = p?.categorie ?? (etat.categories.isNotEmpty ? etat.categories.first.nom : '');
  var fournisseur = p?.fournisseur ?? (etat.fournisseurs.isNotEmpty ? etat.fournisseurs.first.nom : '');
  String? erreurNom;

  return ouvrirFeuille<void>(
    context,
    titre: tr(p == null ? 'Nouveau produit' : 'Modifier le produit'),
    sousTitre: tr(p == null ? 'Renseignez les informations du nouveau produit.' : 'Mettez à jour les informations du produit.'),
    contenu: (c) => StatefulBuilder(builder: (c, majEtat) {
      final q = lireEntier(qte.text), mx = lireEntier(max.text);
      final achat = lireNombre(pa.text), vente = lireNombre(pv.text);
      final categories = {...etat.categories.map((x) => x.nom), if (categorie.isNotEmpty) categorie}.toList();
      final fournisseurs = {'', ...etat.fournisseurs.map((x) => x.nom), fournisseur}.toList();

      Future<void> enregistrer(bool forcer) async {
        final donnees = {
          'nom': nom.text.trim(),
          'categorie': categorie,
          'fournisseur': fournisseur,
          'quantite': lireEntier(qte.text),
          'prixAchat': lireNombre(pa.text),
          'prixVente': lireNombre(pv.text),
          'quantiteMin': lireEntier(min.text),
          'quantiteMax': lireEntier(max.text),
          'forcer': forcer,
        };
        try {
          if (p == null) {
            await etat.api.post('/api/produits', donnees);
          } else {
            await etat.api.put('/api/produits/${p.id}', donnees);
          }
          if (c.mounted) Navigator.pop(c);
          toast(tr(p == null ? 'Produit ajouté.' : 'Produit mis à jour.'));
          await etat.chargerTout();
        } on ApiException catch (e) {
          if (!forcer && _avertissementForcable.hasMatch(e.message)) {
            if (c.mounted &&
                await confirmer(c, titre: tr('Confirmer quand même ?'), message: e.message, ton: TonConfirmation.avertissement, libelleOk: tr('Confirmer'))) {
              return enregistrer(true);
            }
            return;
          }
          if (RegExp(r'd[ée]j[àa] attribu[ée]|existe d[ée]j[àa]', caseSensitive: false).hasMatch(e.message)) {
            majEtat(() => erreurNom = '⚠ ${e.message}');
          }
          toast(e.message, erreur: true);
        }
      }

      return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        ChampTexte(label: tr('Nom du produit'), controleur: nom),
        ErreurChamp(erreurNom),
        ListeDeroulante<String>(
          label: tr('Catégorie'),
          valeur: categorie,
          elements: [for (final x in categories) (x, x)],
          onChanged: (v) => majEtat(() => categorie = v ?? ''),
        ),
        ListeDeroulante<String>(
          label: tr('Fournisseur'),
          valeur: fournisseur,
          elements: [for (final x in fournisseurs) (x, x.isEmpty ? '—' : x)],
          onChanged: (v) => majEtat(() => fournisseur = v ?? ''),
        ),
        ChampNombre(label: tr('Quantité en stock'), controleur: qte, onChanged: (_) => majEtat(() {})),
        Row(children: [
          Expanded(child: ChampNombre(label: tr("Prix d'achat (FCFA)"), controleur: pa, decimal: true, onChanged: (_) => majEtat(() {}))),
          const SizedBox(width: 12),
          Expanded(child: ChampNombre(label: tr('Prix de vente (FCFA)'), controleur: pv, decimal: true, onChanged: (_) => majEtat(() {}))),
        ]),
        if (vente < achat)
          ErreurChamp(trf('⚠ Le prix de vente ({pv}) est inférieur au prix d\'achat ({pa}) : vous perdriez {d} par unité vendue.',
              {'pv': fmtFCFA(vente), 'pa': fmtFCFA(achat), 'd': fmtFCFA(achat - vente)})),
        Row(children: [
          Expanded(child: ChampNombre(label: tr('Quantité min. (seuil alerte)'), controleur: min)),
          const SizedBox(width: 12),
          Expanded(child: ChampNombre(label: tr('Quantité max.'), controleur: max, onChanged: (_) => majEtat(() {}))),
        ]),
        if (mx > 0 && q > mx)
          ErreurChamp(trf('⚠ La quantité en stock ({q}) dépasse la quantité maximale autorisée ({max}) : ceci sera considéré comme du surstockage.',
              {'q': q, 'max': mx})),
        ActionsFormulaire(onValider: () async {
          if (nom.text.trim().isEmpty) {
            toast(tr('Le nom du produit est requis.'), erreur: true);
            return;
          }
          majEtat(() => erreurNom = null);
          await enregistrer(false);
        }),
      ]);
    }),
  );
}

/// Montant sans décimales inutiles pour pré-remplir un champ (1500.0 -> "1500").
String fmtSaisie(double v) => v == v.roundToDouble() ? v.toInt().toString() : v.toString();

Future<void> supprimerProduit(BuildContext context, Produit p) async {
  final etat = AppScope.lire(context);
  if (!await confirmer(context, titre: trf('Supprimer le produit "{nom}" ?', {'nom': p.nom}), message: tr('Cette action est irréversible.'))) return;
  try {
    await etat.api.delete('/api/produits/${p.id}');
    toast(tr('Produit supprimé.'));
    await etat.chargerTout();
  } on ApiException catch (e) {
    toast(e.message, erreur: true);
  }
}
