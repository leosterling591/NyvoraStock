import 'dart:async';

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
import 'clients_page.dart';
import 'fournisseurs_page.dart';
import 'produits_page.dart';

const _parGroupe = 8;

/// Recherche rapide : produits, fournisseurs, clients, mouvements et alertes en même temps.
class PageRecherche extends StatefulWidget {
  const PageRecherche({super.key});

  @override
  State<PageRecherche> createState() => _PageRechercheState();
}

class _PageRechercheState extends State<PageRecherche> {
  String _q = '';
  Timer? _attente;
  List<Mouvement> _mouvements = [];
  int _totalMouvements = 0;
  bool _chargementMouvements = false;
  int _generation = 0;

  @override
  void dispose() {
    _attente?.cancel();
    super.dispose();
  }

  void _saisie(String v) {
    setState(() => _q = v);
    _attente?.cancel();
    _attente = Timer(const Duration(milliseconds: 250), _chercherMouvements);
  }

  Future<void> _chercherMouvements() async {
    final gen = ++_generation;
    if (_q.trim().isEmpty) {
      setState(() {
        _mouvements = [];
        _totalMouvements = 0;
      });
      return;
    }
    setState(() => _chargementMouvements = true);
    try {
      final r = await AppScope.lire(context).api.get('/api/mouvements', query: {'q': _q.trim(), 'limit': _parGroupe, 'offset': 0});
      if (!mounted || gen != _generation) return;
      final d = Map<String, dynamic>.from(r as Map);
      setState(() {
        _mouvements = (d['items'] as List).map((m) => Mouvement.fromJson(Map<String, dynamic>.from(m as Map))).toList();
        _totalMouvements = (d['total'] as num?)?.toInt() ?? _mouvements.length;
      });
    } on ApiException {
      if (mounted && gen == _generation) setState(() => _mouvements = []);
    } finally {
      if (mounted && gen == _generation) setState(() => _chargementMouvements = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final etat = AppScope.of(context);
    final mots = motsDeRecherche(_q);
    final produits = mots.isEmpty ? <Produit>[] : etat.produits.where((p) => correspondTousLesMots([p.nom, p.categorie, p.fournisseur], mots)).toList();
    final fournisseurs = mots.isEmpty
        ? <Fournisseur>[]
        : etat.fournisseurs.where((f) => correspondTousLesMots([f.nom, f.ville, f.telephone, f.email, f.adresse], mots)).toList();
    final clients =
        mots.isEmpty ? <Client>[] : etat.clients.where((c) => correspondTousLesMots([c.nom, c.type, c.telephone, c.email, c.rccm, c.niu], mots)).toList();
    final alertes = mots.isEmpty
        ? <Alerte>[]
        : etat.alertes.where((a) => correspondTousLesMots([a.produitNom, a.message, libelleNiveau(a.niveau)], mots)).toList();
    final aucun = mots.isNotEmpty && produits.isEmpty && fournisseurs.isEmpty && clients.isEmpty && alertes.isEmpty && _mouvements.isEmpty && !_chargementMouvements;

    return ListView(padding: const EdgeInsets.fromLTRB(16, 18, 16, 30), children: [
      PageEntete(
        titre: tr('Recherche rapide'),
        sousTitre: tr('Recherchez simultanément parmi les produits, fournisseurs, clients, mouvements et alertes. Cliquez sur un résultat pour l\'ouvrir directement.'),
      ),
      ChampRecherche(indice: tr('Rechercher...'), autofocus: true, onChanged: _saisie),
      const SizedBox(height: 14),
      if (mots.isEmpty)
        Vide(texte: tr("Commencez à taper pour rechercher dans toute l'application."))
      else if (aucun)
        Vide(texte: enAnglais ? 'No results for “$_q”.' : 'Aucun résultat pour « $_q ».')
      else ...[
        _Groupe(
          titre: tr('Produits'),
          total: produits.length,
          enfants: [
            for (final p in produits.take(_parGroupe))
              _Resultat(
                icone: 'box',
                titre: p.nom,
                sous: '${p.categorie} · ${tr('stock')} ${p.quantite}',
                valeur: fmtFCFA(p.prixVente),
                onTap: () => ouvrirFormulaireProduit(context, p),
              ),
          ],
          voirTout: () {
            etat.filtreProduits
              ..q = _q
              ..categorie = '';
            etat.allerA('produits');
          },
        ),
        _Groupe(
          titre: tr('Fournisseurs'),
          total: fournisseurs.length,
          enfants: [
            for (final f in fournisseurs.take(_parGroupe))
              _Resultat(icone: 'truck', titre: f.nom, sous: [f.ville, f.telephone].where((x) => x.isNotEmpty).join(' · '), onTap: () => ouvrirCatalogueFournisseur(context, f.id)),
          ],
          voirTout: () => etat.allerA('fournisseurs'),
        ),
        _Groupe(
          titre: tr('Clients'),
          total: clients.length,
          enfants: [
            for (final c in clients.take(_parGroupe))
              _Resultat(
                icone: 'users',
                titre: c.nom,
                sous: tr(c.type),
                valeur: c.reste > 0 ? '${tr('Reste')} ${fmtFCFA(c.reste)}' : tr('Soldé'),
                onTap: () => Navigator.push(context, MaterialPageRoute<void>(builder: (_) => EcranClient(id: c.id))),
              ),
          ],
          voirTout: () => etat.allerA('clients'),
        ),
        _Groupe(
          titre: tr('Mouvements'),
          total: _totalMouvements,
          chargement: _chargementMouvements,
          enfants: [
            for (final m in _mouvements)
              _Resultat(
                icone: m.entree ? 'arrowIn' : 'arrowOut',
                titre: '${m.produitNom} (${m.entree ? '+' : '-'}${m.quantite})',
                sous: [m.dateHeure, if (m.motif.isNotEmpty) tr(m.motif), if (m.fournisseur.isNotEmpty) m.fournisseur].join(' · '),
                onTap: () {
                  final p = etat.produits.where((x) => x.id == m.produitId).firstOrNull;
                  if (p != null) ouvrirFormulaireProduit(context, p);
                },
              ),
          ],
          voirTout: () => etat.allerA(_mouvements.isNotEmpty && !_mouvements.first.entree ? 'sortie' : 'entree'),
        ),
        _Groupe(
          titre: tr('Alertes'),
          total: alertes.length,
          enfants: [
            for (final a in alertes.take(_parGroupe))
              _Resultat(icone: 'bell', titre: a.produitNom, sous: a.message, valeur: libelleNiveau(a.niveau), onTap: () => etat.allerA('alertes')),
          ],
          voirTout: () => etat.allerA('alertes'),
        ),
      ],
    ]);
  }
}

class _Groupe extends StatelessWidget {
  const _Groupe({required this.titre, required this.total, required this.enfants, required this.voirTout, this.chargement = false});
  final String titre;
  final int total;
  final List<Widget> enfants;
  final VoidCallback voirTout;
  final bool chargement;

  @override
  Widget build(BuildContext context) => Panel(
        titre: '$titre ($total)',
        action: chargement ? const NySpinner(taille: 16) : null,
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          if (enfants.isEmpty && !chargement) Text(tr('Aucun résultat.'), style: TextStyle(color: context.ny.muted, fontSize: 13)),
          ...enfants,
          if (total > enfants.length && enfants.isNotEmpty)
            Align(
              alignment: Alignment.centerLeft,
              child: TextButton(
                onPressed: voirTout,
                child: Text(enAnglais ? 'See the ${total - enfants.length} other(s) →' : 'Voir les ${total - enfants.length} autre(s) →'),
              ),
            ),
        ]),
      );
}

class _Resultat extends StatelessWidget {
  const _Resultat({required this.icone, required this.titre, required this.sous, required this.onTap, this.valeur});
  final String icone, titre, sous;
  final String? valeur;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final ny = context.ny;
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(8),
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 8, horizontal: 2),
        child: Row(children: [
          Container(
            width: 32,
            height: 32,
            alignment: Alignment.center,
            decoration: BoxDecoration(color: ny.tintGray, shape: BoxShape.circle),
            child: NyIcon(icone, taille: 15, couleur: ny.muted),
          ),
          const SizedBox(width: 10),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(titre, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13.5)),
              if (sous.isNotEmpty) Text(sous, maxLines: 1, overflow: TextOverflow.ellipsis, style: TextStyle(color: ny.muted, fontSize: 11.5)),
            ]),
          ),
          if (valeur != null) ...[
            const SizedBox(width: 8),
            Text(valeur!, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 12)),
          ],
        ]),
      ),
    );
  }
}
