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
import 'produits_page.dart' show fmtSaisie;

class PageFournisseurs extends StatefulWidget {
  const PageFournisseurs({super.key});

  @override
  State<PageFournisseurs> createState() => _PageFournisseursState();
}

class _PageFournisseursState extends State<PageFournisseurs> {
  String _q = '';

  @override
  Widget build(BuildContext context) {
    final etat = AppScope.of(context);
    final ny = context.ny;
    final liste = filtrerParCle(etat.fournisseurs, _q, (f) => f.cleRecherche);
    return Scaffold(
      backgroundColor: Colors.transparent,
      floatingActionButton: FloatingActionButton.extended(
        heroTag: 'nouveau-fournisseur',
        onPressed: () => ouvrirFormulaireFournisseur(context, null),
        backgroundColor: Ny.blue600,
        foregroundColor: Colors.white,
        icon: const NyIcon('plus', taille: 18, couleur: Colors.white),
        label: Text(tr('Nouveau fournisseur'), style: const TextStyle(fontWeight: FontWeight.w700)),
      ),
      body: RefreshIndicator(
        onRefresh: etat.actualiser,
        child: ListeParesseuse(padding: const EdgeInsets.fromLTRB(16, 18, 16, 96), entete: [
          PageEntete(titre: tr('Gestion des fournisseurs'), sousTitre: '${etat.fournisseurs.length} ${tr('fournisseur(s)')}'),
          ChampRecherche(indice: tr('Rechercher un fournisseur (nom, ville, tél.)...'), onChanged: (v) => setState(() => _q = v)),
          const SizedBox(height: 12),
          if (liste.isEmpty) Vide(texte: tr('Aucun fournisseur ne correspond à la recherche.')),
        ], nombre: liste.length, ligne: (_, i) {
          final f = liste[i];
          return Padding(
              padding: const EdgeInsets.only(bottom: 10),
              child: Material(
                color: ny.card,
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(Ny.radius), side: BorderSide(color: ny.border)),
                child: InkWell(
                  borderRadius: BorderRadius.circular(Ny.radius),
                  onTap: () => ouvrirCatalogueFournisseur(context, f.id),
                  child: Padding(
                    padding: const EdgeInsets.fromLTRB(14, 12, 4, 12),
                    child: Row(children: [
                      Container(
                        width: 40,
                        height: 40,
                        alignment: Alignment.center,
                        decoration: BoxDecoration(color: ny.blue100, borderRadius: BorderRadius.circular(10)),
                        child: NyIcon('truck', taille: 19, couleur: ny.lien),
                      ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                          Text(f.nom, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14)),
                          const SizedBox(height: 2),
                          Text([if (f.telephone.isNotEmpty) f.telephone, if (f.ville.isNotEmpty) f.ville].join(' · ').ifEmpty('—'),
                              style: TextStyle(color: ny.muted, fontSize: 12)),
                          const SizedBox(height: 6),
                          Wrap(spacing: 6, runSpacing: 4, children: [
                            Pill(enAnglais ? '${f.catalogue.length} catalogued' : '${f.catalogue.length} catalogué(s)'),
                            Pill(enAnglais ? '${f.produitsLies.length} delivered' : '${f.produitsLies.length} livré(s)',
                                ton: f.produitsLies.isNotEmpty ? Ton.bleu : Ton.gris),
                          ]),
                        ]),
                      ),
                      PopupMenuButton<String>(
                        icon: NyIcon('more', taille: 18, couleur: ny.muted),
                        onSelected: (v) {
                          if (v == 'catalogue') ouvrirCatalogueFournisseur(context, f.id);
                          if (v == 'modifier') ouvrirFormulaireFournisseur(context, f);
                          if (v == 'supprimer') _supprimer(f);
                        },
                        itemBuilder: (_) => [
                          PopupMenuItem(value: 'catalogue', child: Text(tr('Catalogue'))),
                          PopupMenuItem(value: 'modifier', child: Text(tr('Modifier'))),
                          PopupMenuItem(value: 'supprimer', child: Text(tr('Supprimer'), style: const TextStyle(color: Ny.red600))),
                        ],
                      ),
                    ]),
                  ),
                ),
              ),
            );
        }),
      ),
    );
  }

  Future<void> _supprimer(Fournisseur f) async {
    final etat = AppScope.lire(context);
    if (!await confirmer(context, titre: trf('Supprimer le fournisseur "{nom}" ?', {'nom': f.nom}), message: tr('Cette action est irréversible.'))) return;
    try {
      await etat.api.delete('/api/fournisseurs/${f.id}');
      toast(tr('Fournisseur supprimé.'));
      etat.apresEcriture();
    } on ApiException catch (e) {
      toast(e.message, erreur: true);
    }
  }
}

extension on String {
  String ifEmpty(String autre) => isEmpty ? autre : this;
}

Future<void> ouvrirFormulaireFournisseur(BuildContext context, Fournisseur? f) {
  final etat = AppScope.lire(context);
  final nom = TextEditingController(text: f?.nom ?? '');
  final tel = TextEditingController(text: f?.telephone ?? '');
  final mail = TextEditingController(text: f?.email ?? '');
  final ville = TextEditingController(text: f?.ville ?? '');
  final adresse = TextEditingController(text: f?.adresse ?? '');
  String? erreur;
  return ouvrirFeuille<void>(
    context,
    titre: tr(f == null ? 'Nouveau fournisseur' : 'Modifier le fournisseur'),
    contenu: (c) => StatefulBuilder(
      builder: (c, majEtat) => Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        ChampTexte(label: tr('Nom'), controleur: nom),
        ErreurChamp(erreur),
        ChampTexte(label: tr('Téléphone'), controleur: tel, clavier: TextInputType.phone),
        ChampTexte(label: tr('Email'), controleur: mail, clavier: TextInputType.emailAddress),
        ChampTexte(label: tr('Ville'), controleur: ville),
        ChampTexte(label: tr('Adresse'), controleur: adresse),
        ActionsFormulaire(onValider: () async {
          if (nom.text.trim().isEmpty) {
            toast(tr('Le nom est requis.'), erreur: true);
            return;
          }
          final donnees = {
            'nom': nom.text.trim(),
            'telephone': tel.text.trim(),
            'email': mail.text.trim(),
            'ville': ville.text.trim(),
            'adresse': adresse.text.trim(),
          };
          try {
            if (f == null) {
              await etat.api.post('/api/fournisseurs', donnees);
            } else {
              await etat.api.put('/api/fournisseurs/${f.id}', donnees);
            }
            if (c.mounted) Navigator.pop(c);
            toast(tr(f == null ? 'Fournisseur ajouté.' : 'Fournisseur mis à jour.'));
            etat.apresEcriture();
          } on ApiException catch (e) {
            if (RegExp('existe déjà', caseSensitive: false).hasMatch(e.message)) majEtat(() => erreur = '⚠ ${e.message}');
            toast(e.message, erreur: true);
          }
        }),
      ]),
    ),
  );
}

/// Catalogue d'un fournisseur : produits livrés (synchronisés) et produits catalogués (fournisseurDetailModal).
Future<void> ouvrirCatalogueFournisseur(BuildContext context, int id) {
  return Navigator.push(context, MaterialPageRoute<void>(builder: (_) => _EcranCatalogue(id: id)));
}

class _EcranCatalogue extends StatefulWidget {
  const _EcranCatalogue({required this.id});
  final int id;

  @override
  State<_EcranCatalogue> createState() => _EcranCatalogueState();
}

class _EcranCatalogueState extends State<_EcranCatalogue> {
  @override
  Widget build(BuildContext context) {
    final etat = AppScope.of(context);
    final ny = context.ny;
    final f = etat.fournisseurs.where((x) => x.id == widget.id).firstOrNull;
    if (f == null) {
      return Scaffold(appBar: AppBar(), body: Vide(texte: tr('Fournisseur introuvable.')));
    }
    final total = f.valeurCatalogue;
    return Scaffold(
      backgroundColor: ny.bg,
      appBar: AppBar(
        title: Text(f.nom),
        actions: [BoutonIcone('edit', tooltip: tr('Modifier'), onPressed: () => ouvrirFormulaireFournisseur(context, f))],
      ),
      floatingActionButton: FloatingActionButton.extended(
        heroTag: 'ajout-catalogue',
        onPressed: () => _ligne(f, null),
        backgroundColor: Ny.blue600,
        foregroundColor: Colors.white,
        icon: const NyIcon('plus', taille: 18, couleur: Colors.white),
        label: Text(tr('Ajouter au catalogue'), style: const TextStyle(fontWeight: FontWeight.w700)),
      ),
      body: ListView(padding: const EdgeInsets.fromLTRB(16, 16, 16, 96), children: [
        Text(
          enAnglais
              ? 'Products supplied catalog · ${f.catalogue.length} item(s) · Total value ${fmtFCFA(total)}'
              : 'Catalogue produits fournis · ${f.catalogue.length} référence(s) · Valeur totale ${fmtFCFA(total)}',
          style: TextStyle(color: ny.muted, fontSize: 12.5),
        ),
        const SizedBox(height: 6),
        if (f.telephone.isNotEmpty || f.email.isNotEmpty || f.adresse.isNotEmpty || f.ville.isNotEmpty)
          Panel(
            marge: const EdgeInsets.only(top: 8, bottom: 14),
            child: Column(children: [
              if (f.telephone.isNotEmpty) KvRow(label: tr('Téléphone'), valeur: f.telephone),
              if (f.email.isNotEmpty) KvRow(label: tr('Email'), valeur: f.email),
              if (f.ville.isNotEmpty) KvRow(label: tr('Ville'), valeur: f.ville),
              if (f.adresse.isNotEmpty) KvRow(label: tr('Adresse'), valeur: f.adresse, dernier: true),
            ]),
          ),
        Container(
          margin: const EdgeInsets.only(top: 8, bottom: 14),
          padding: const EdgeInsets.all(14),
          decoration: BoxDecoration(color: ny.tintBlue, borderRadius: BorderRadius.circular(Ny.radius), border: Border.all(color: ny.border)),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Row(children: [
              Container(width: 7, height: 7, decoration: const BoxDecoration(color: Ny.blue500, shape: BoxShape.circle)),
              const SizedBox(width: 8),
              Expanded(child: Text(tr("Produits livrés à l'entreprise"), style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13))),
            ]),
            const SizedBox(height: 8),
            if (f.produitsLies.isEmpty)
              Text(tr("Aucun produit de la gestion de produit n'indique ce fournisseur pour le moment."), style: TextStyle(color: ny.muted, fontSize: 12.5))
            else
              for (final p in f.produitsLies)
                Padding(
                  padding: const EdgeInsets.symmetric(vertical: 6),
                  child: Row(children: [
                    Expanded(child: Text('${p['nom'] ?? ''}', style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600))),
                    Pill('${p['categorie'] ?? ''}'),
                    const SizedBox(width: 8),
                    Text('${p['quantite'] ?? 0}', style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13)),
                  ]),
                ),
            const SizedBox(height: 6),
            Text(trf("Cette liste se met à jour automatiquement dès qu'un produit choisit « {nom} » comme fournisseur.", {'nom': f.nom}),
                style: TextStyle(color: ny.muted, fontSize: 11.5)),
          ]),
        ),
        Panel(
          titre: tr('Catalogue produits fournis'),
          child: f.catalogue.isEmpty
              ? Vide(texte: tr('Aucun produit catalogué pour ce fournisseur.'), icone: 'box')
              : Column(children: [
                  for (var i = 0; i < f.catalogue.length; i++)
                    Container(
                      padding: const EdgeInsets.symmetric(vertical: 8),
                      decoration: BoxDecoration(border: i == f.catalogue.length - 1 ? null : Border(bottom: BorderSide(color: ny.borderSoft))),
                      child: Row(children: [
                        Expanded(
                          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                            Text(f.catalogue[i].nom, style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13.5)),
                            Text('${f.catalogue[i].quantite} × ${fmtFCFA(f.catalogue[i].prixUnitaire)}', style: TextStyle(color: ny.muted, fontSize: 12)),
                          ]),
                        ),
                        Text(fmtFCFA(f.catalogue[i].quantite * f.catalogue[i].prixUnitaire), style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13)),
                        BoutonIcone('edit', onPressed: () => _ligne(f, i)),
                        BoutonIcone('trash', onPressed: () => _supprimerLigne(f, i)),
                      ]),
                    ),
                ]),
        ),
      ]),
    );
  }

  Future<void> _ligne(Fournisseur f, int? index) {
    final etat = AppScope.lire(context);
    final existante = index == null ? null : f.catalogue[index];
    final nomLibre = TextEditingController(text: existante?.nom ?? '');
    final qte = TextEditingController(text: '${existante?.quantite ?? 1}');
    final prix = TextEditingController(text: existante == null ? '0' : fmtSaisie(existante.prixUnitaire));
    final noms = etat.produits.map((p) => p.nom).toList();
    var choix = existante == null ? (noms.isNotEmpty ? noms.first : '__libre__') : (noms.contains(existante.nom) ? existante.nom : '__libre__');
    return ouvrirFeuille<void>(
      context,
      titre: tr(index == null ? 'Ajouter un produit fourni' : 'Modifier'),
      contenu: (c) => StatefulBuilder(
        builder: (c, majEtat) => Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          ListeDeroulante<String>(
            label: tr('Produit'),
            valeur: choix,
            elements: [for (final n in noms) (n, n), ('__libre__', tr('Autre (saisir un nom)...'))],
            onChanged: (v) => majEtat(() => choix = v ?? '__libre__'),
          ),
          if (choix == '__libre__') ChampTexte(label: tr('Nom du produit'), controleur: nomLibre),
          Row(children: [
            Expanded(child: ChampNombre(label: tr('Quantité fournie'), controleur: qte)),
            const SizedBox(width: 12),
            Expanded(child: ChampNombre(label: tr('Prix par unité (FCFA)'), controleur: prix, decimal: true)),
          ]),
          ActionsFormulaire(onValider: () async {
            final nom = choix == '__libre__' ? nomLibre.text.trim() : choix;
            if (nom.isEmpty) {
              toast(tr('Le nom du produit est requis.'), erreur: true);
              return;
            }
            final donnees = {'nom': nom, 'quantite': lireEntier(qte.text), 'prixUnitaire': lireNombre(prix.text)};
            try {
              if (index == null) {
                await etat.api.post('/api/fournisseurs/${f.id}/produits', donnees);
              } else {
                await etat.api.put('/api/fournisseurs/${f.id}/produits/$index', donnees);
              }
              if (c.mounted) Navigator.pop(c);
              toast(tr(index == null ? 'Produit ajouté au catalogue.' : 'Ligne modifiée.'));
              etat.apresEcriture();
            } on ApiException catch (e) {
              toast(e.message, erreur: true);
            }
          }),
        ]),
      ),
    );
  }

  Future<void> _supprimerLigne(Fournisseur f, int index) async {
    final etat = AppScope.lire(context);
    if (!await confirmer(context, titre: tr('Supprimer ce produit du catalogue ?'), message: tr('Ce produit sera retiré du catalogue de ce fournisseur.'))) {
      return;
    }
    try {
      await etat.api.delete('/api/fournisseurs/${f.id}/produits/$index');
      toast(tr('Produit retiré du catalogue.'));
      etat.apresEcriture();
    } on ApiException catch (e) {
      toast(e.message, erreur: true);
    }
  }
}
