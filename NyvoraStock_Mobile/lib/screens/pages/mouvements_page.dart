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
import '../../widgets/dialogs.dart';

const _motifs = ['Vente', 'Perte', 'Casse', 'Consommation interne', 'Expiration'];
const _taillePage = 50;

/// Entrée de stock / Sortie de stock : formulaire et historique paginé (11-mouvements.js).
class PageMouvements extends StatefulWidget {
  const PageMouvements({super.key, required this.entree});
  final bool entree;

  @override
  State<PageMouvements> createState() => _PageMouvementsState();
}

class _PageMouvementsState extends State<PageMouvements> {
  final _defilement = ScrollController();
  final _qte = TextEditingController(text: '1');
  final _cout = TextEditingController(text: '0');
  final _tiers = TextEditingController();
  int? _produitId;
  String _motif = _motifs.first;
  bool _tiersEdite = false;

  // Historique
  final List<Mouvement> _items = [];
  int _total = 0;
  int? _ancre;
  bool _chargement = true, _chargementSuite = false;
  String? _erreur;
  String _q = '', _categorie = '';
  DateTime? _date;
  int _generation = 0;
  int _versionVue = -1;
  int _nouveaux = 0;
  Timer? _attenteRecherche;

  String get _type => widget.entree ? 'ENTREE' : 'SORTIE';

  @override
  void initState() {
    super.initState();
    _defilement.addListener(() {
      if (_defilement.position.extentAfter < 400) _chargerSuite();
    });
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    final etat = AppScope.of(context);
    if (_versionVue == -1) {
      _versionVue = etat.versionDonnees;
      Future.microtask(_chargerDebut);
    } else if (etat.versionDonnees != _versionVue) {
      _versionVue = etat.versionDonnees;
      Future.microtask(_verifierNouveaux);
    }
  }

  @override
  void dispose() {
    _attenteRecherche?.cancel();
    _defilement.dispose();
    _qte.dispose();
    _cout.dispose();
    _tiers.dispose();
    super.dispose();
  }

  Map<String, Object?> get _filtres => {
        'type': _type,
        'q': _q.trim(),
        'categorie': _categorie,
        'date': _date == null ? null : dateIso(_date!),
      };

  Future<void> _chargerDebut() async {
    final gen = ++_generation;
    setState(() {
      _chargement = _items.isEmpty;
      _erreur = null;
    });
    try {
      final r = await AppScope.lire(context).api.get('/api/mouvements', query: {..._filtres, 'limit': _taillePage, 'offset': 0});
      if (!mounted || gen != _generation) return;
      final d = Map<String, dynamic>.from(r as Map);
      setState(() {
        _items
          ..clear()
          ..addAll((d['items'] as List).map((m) => Mouvement.fromJson(Map<String, dynamic>.from(m as Map))));
        _total = (d['total'] as num?)?.toInt() ?? _items.length;
        _ancre = (d['ancre'] as num?)?.toInt();
        _chargement = false;
        _nouveaux = 0;
      });
    } on ApiException catch (e) {
      if (!mounted || gen != _generation) return;
      setState(() {
        _chargement = false;
        _erreur = e.message;
      });
    }
  }

  Future<void> _chargerSuite() async {
    if (_chargementSuite || _chargement || _items.length >= _total || _items.isEmpty) return;
    final gen = _generation;
    setState(() => _chargementSuite = true);
    try {
      final dernier = _items.last;
      final r = await AppScope.lire(context).api.get('/api/mouvements', query: {
        ..._filtres,
        'limit': _taillePage,
        'compter': 'false',
        'ancre': _ancre,
        if (dernier.ordre != null) 'avant': dernier.ordre else 'offset': _items.length,
      });
      if (!mounted || gen != _generation) return;
      final items = ((r as Map)['items'] as List).map((m) => Mouvement.fromJson(Map<String, dynamic>.from(m as Map)));
      setState(() => _items.addAll(items));
    } on ApiException catch (e) {
      toast(e.message, erreur: true);
    } finally {
      if (mounted) setState(() => _chargementSuite = false);
    }
  }

  /// Données modifiées ailleurs : rechargement direct en haut de liste, sinon signalement des nouveautés.
  Future<void> _verifierNouveaux() async {
    if (!_defilement.hasClients || _defilement.offset < 300) {
      await _chargerDebut();
      return;
    }
    try {
      final r = await AppScope.lire(context).api.get('/api/mouvements', query: {..._filtres, 'limit': 1, 'offset': 0});
      final total = ((r as Map)['total'] as num?)?.toInt() ?? _total;
      if (mounted && total > _total) setState(() => _nouveaux = total - _total);
    } catch (_) {}
  }

  void _changerFiltre(VoidCallback maj) {
    setState(maj);
    _attenteRecherche?.cancel();
    _attenteRecherche = Timer(const Duration(milliseconds: 300), _chargerDebut);
  }

  Produit? _produit(AppState etat) => etat.produits.where((p) => p.id == _produitId).firstOrNull;

  Future<void> _choisirProduit(AppState etat) async {
    final p = await choisirProduit(context, etat);
    if (p == null) return;
    setState(() {
      _produitId = p.id;
      if (widget.entree && !_tiersEdite) _tiers.text = p.fournisseur;
    });
  }

  Future<void> _enregistrer({bool forcer = false}) async {
    final etat = AppScope.lire(context);
    final p = _produit(etat);
    final qte = lireEntier(_qte.text);
    if (p == null || qte <= 0) {
      toast(p == null ? tr('Choisissez un produit.') : tr('Quantité invalide.'), erreur: true);
      return;
    }
    try {
      await etat.api.post('/api/mouvements', {
        'type': _type,
        'produitId': p.id,
        'quantite': qte,
        'fournisseur': _tiers.text.trim(),
        'coutTotal': widget.entree ? lireNombre(_cout.text) : 0,
        'motif': widget.entree ? '' : _motif,
        'forcer': forcer,
      });
      toast(widget.entree ? tr('Entrée enregistrée avec succès.') : tr('Sortie enregistrée avec succès.'));
      setState(() {
        _qte.text = '1';
        _cout.text = '0';
        _tiersEdite = false;
        _tiers.text = widget.entree ? p.fournisseur : '';
      });
      etat.apresEcriture();
      unawaited(_chargerDebut());
    } on ApiException catch (e) {
      if (widget.entree && !forcer && RegExp('surstockage|maximum autorisé', caseSensitive: false).hasMatch(e.message)) {
        if (mounted &&
            await confirmer(context,
                titre: tr('Confirmer quand même cette entrée ?'), message: e.message, ton: TonConfirmation.avertissement, libelleOk: tr('Confirmer'))) {
          return _enregistrer(forcer: true);
        }
        return;
      }
      toast(e.message, erreur: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final etat = AppScope.of(context);
    final ny = context.ny;
    final p = _produit(etat);
    final entree = widget.entree;
    final filtres = _q.isNotEmpty || _categorie.isNotEmpty || _date != null;
    final avecLignes = !_chargement && _erreur == null && _items.isNotEmpty;

    return RefreshIndicator(
      onRefresh: () async {
        await etat.actualiser();
        await _chargerDebut();
      },
      child: ListeParesseuse(controller: _defilement, padding: const EdgeInsets.fromLTRB(16, 14, 16, 30), entete: [
        SegmentedButton<bool>(
          segments: [
            ButtonSegment(value: true, label: Text(tr('Entrée')), icon: const NyIcon('arrowIn', taille: 16)),
            ButtonSegment(value: false, label: Text(tr('Sortie')), icon: const NyIcon('arrowOut', taille: 16)),
          ],
          selected: {entree},
          showSelectedIcon: false,
          onSelectionChanged: (s) => etat.allerA(s.first ? 'entree' : 'sortie'),
        ),
        const SizedBox(height: 16),
        PageEntete(
          titre: tr(entree ? 'Entrée de stock' : 'Sortie de stock'),
          sousTitre: tr(entree ? 'Enregistrez une réception de marchandise.' : 'Enregistrez une vente, perte ou consommation.'),
        ),
        Panel(
          titre: tr('Nouveau mouvement'),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Champ(
              label: tr('Produit'),
              child: InkWell(
                onTap: () => _choisirProduit(etat),
                borderRadius: BorderRadius.circular(8),
                child: Container(
                  padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 11),
                  decoration: BoxDecoration(border: Border.all(color: ny.border), borderRadius: BorderRadius.circular(8)),
                  child: Row(children: [
                    NyIcon('box', taille: 17, couleur: ny.muted),
                    const SizedBox(width: 10),
                    Expanded(
                      child: p == null
                          ? Text(tr('Choisir un produit'), style: TextStyle(color: ny.muted, fontSize: 14))
                          : Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                              Text(p.nom, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14)),
                              Text('${p.categorie} · ${tr('stock')} : ${p.quantite}', style: TextStyle(color: ny.muted, fontSize: 12)),
                            ]),
                    ),
                    NyIcon('chevDown', taille: 16, couleur: ny.muted),
                  ]),
                ),
              ),
            ),
            Row(children: [
              Expanded(child: ChampNombre(label: tr('Quantité'), controleur: _qte, onChanged: (_) => setState(() {}))),
              const SizedBox(width: 12),
              Expanded(
                child: entree
                    ? ChampNombre(label: tr('Coût total (FCFA)'), controleur: _cout, decimal: true)
                    : ListeDeroulante<String>(
                        label: tr('Motif'),
                        valeur: _motif,
                        elements: [for (final m in _motifs) (m, tr(m))],
                        onChanged: (v) => setState(() => _motif = v ?? _motifs.first),
                      ),
              ),
            ]),
            ChampTexte(
              label: tr(entree ? 'Fournisseur (entreprise ou personne)' : 'Client / destinataire (entreprise ou personne)'),
              controleur: _tiers,
              indice: tr("Nom de l'entreprise ou de la personne"),
              onChanged: (_) => _tiersEdite = true,
            ),
            if (entree && p != null && p.quantiteMax > 0) _capacite(p, ny),
            const SizedBox(height: 4),
            BoutonNy(
              label: tr(entree ? "Enregistrer l'entrée" : 'Enregistrer la sortie'),
              icone: entree ? 'plus' : 'minus',
              style: entree ? StyleBouton.vert : StyleBouton.rouge,
              pleineLargeur: true,
              onPressed: _enregistrer,
            ),
          ]),
        ),
        LignePanneau(
          premier: true,
          dernier: !avecLignes,
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            TitrePanneau(
              tr(entree ? 'Historique des entrées' : 'Historique des sorties'),
              action: _chargement || _erreur != null
                  ? null
                  : Container(
                      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                      decoration: BoxDecoration(color: ny.blue100, borderRadius: BorderRadius.circular(20)),
                      child: Text(fmtNombre(_total), style: TextStyle(fontSize: 11.5, fontWeight: FontWeight.w700, color: ny.lien)),
                    ),
            ),
            ChampRecherche(
              indice: tr('Nom, produit, catégorie, client/fournisseur...'),
              valeurInitiale: _q,
              onChanged: (v) => _changerFiltre(() => _q = v),
            ),
            const SizedBox(height: 8),
            Row(children: [
              Expanded(
                child: ListeDeroulante<String>(
                  label: tr('Catégorie'),
                  valeur: _categorie,
                  elements: [('', tr('Toutes catégories')), for (final c in etat.categories) (c.nom, c.nom)],
                  onChanged: (v) => _changerFiltre(() => _categorie = v ?? ''),
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: Champ(
                  label: tr('Date'),
                  child: OutlinedButton.icon(
                    style: OutlinedButton.styleFrom(minimumSize: const Size(0, 46), alignment: Alignment.centerLeft),
                    onPressed: () async {
                      final d = await showDatePicker(
                        context: context,
                        initialDate: _date ?? DateTime.now(),
                        firstDate: DateTime(2015),
                        lastDate: DateTime.now().add(const Duration(days: 1)),
                      );
                      if (d != null) _changerFiltre(() => _date = d);
                    },
                    icon: NyIcon('calendar', taille: 16, couleur: ny.muted),
                    label: Text(_date == null ? tr('Toutes') : dateCourte(_date!), style: const TextStyle(fontWeight: FontWeight.w500, fontSize: 13.5)),
                  ),
                ),
              ),
            ]),
            if (filtres)
              Align(
                alignment: Alignment.centerLeft,
                child: TextButton.icon(
                  onPressed: () => _changerFiltre(() {
                    _q = '';
                    _categorie = '';
                    _date = null;
                  }),
                  icon: NyIcon('close', taille: 14, couleur: ny.lien),
                  label: Text(tr('Réinitialiser')),
                ),
              ),
            if (_nouveaux > 0)
              Padding(
                padding: const EdgeInsets.only(bottom: 8),
                child: BoutonNy(
                  label: enAnglais ? '$_nouveaux new movement(s)' : '$_nouveaux nouveau(x) mouvement(s)',
                  icone: 'arrowOut',
                  petit: true,
                  onPressed: () async {
                    await _chargerDebut();
                    if (_defilement.hasClients) _defilement.animateTo(0, duration: const Duration(milliseconds: 400), curve: Curves.easeOut);
                  },
                ),
              ),
            if (_chargement)
              BlocChargement(texte: tr('Chargement des mouvements...'))
            else if (_erreur != null)
              Column(children: [
                Vide(texte: _erreur!, icone: 'wifiOff'),
                BoutonNy(label: tr('Réessayer'), icone: 'refresh', style: StyleBouton.contour, onPressed: _chargerDebut),
              ])
            else if (_items.isEmpty)
              Vide(
                texte: filtres
                    ? tr('Aucun mouvement ne correspond à cette recherche.')
                    : tr(entree ? 'Aucune entrée enregistrée pour le moment.' : 'Aucune sortie enregistrée pour le moment.'),
              ),
          ]),
        ),
      ], nombre: avecLignes ? _items.length : 0, ligne: (_, i) => LignePanneau(child: LigneMouvement(m: _items[i], etat: etat, dernier: i == _items.length - 1)), pied: [
        if (avecLignes)
          LignePanneau(
            dernier: true,
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              if (_chargementSuite) const Padding(padding: EdgeInsets.all(12), child: Center(child: NySpinner())),
              Padding(
                padding: const EdgeInsets.only(top: 10),
                child: Text(
                  enAnglais
                      ? 'Rows 1 to ${fmtNombre(_items.length)} of ${fmtNombre(_total)}'
                      : 'Lignes 1 à ${fmtNombre(_items.length)} sur ${fmtNombre(_total)}',
                  textAlign: TextAlign.center,
                  style: TextStyle(color: ny.muted, fontSize: 12),
                ),
              ),
            ]),
          ),
      ]),
    );
  }

  Widget _capacite(Produit p, NyPalette ny) {
    final futur = p.quantite + lireEntier(_qte.text);
    final marge = (p.quantiteMax - p.quantite).clamp(0, 1 << 31);
    final depasse = futur > p.quantiteMax;
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: Text(
        depasse
            ? (enAnglais
                ? '⚠ Current stock ${p.quantite}/${p.quantiteMax}. This stock-in would bring the stock to $futur, above the maximum. Remaining margin: $marge unit(s).'
                : '⚠ Stock actuel ${p.quantite}/${p.quantiteMax}. Cette entrée porterait le stock à $futur, au-dessus du maximum. Marge restante : $marge unité(s).')
            : (enAnglais
                ? 'Current stock ${p.quantite}/${p.quantiteMax} — after this stock-in: $futur/${p.quantiteMax}.'
                : 'Stock actuel ${p.quantite}/${p.quantiteMax} — après cette entrée : $futur/${p.quantiteMax}.'),
        style: TextStyle(fontSize: 12.5, height: 1.4, color: depasse ? Ny.red600 : ny.muted),
      ),
    );
  }
}

/// Ligne de l'historique : date, produit (catégorie actuelle), quantité, coût ou motif, tiers.
class LigneMouvement extends StatelessWidget {
  const LigneMouvement({super.key, required this.m, required this.etat, this.dernier = false});
  final Mouvement m;
  final AppState etat;
  final bool dernier;

  @override
  Widget build(BuildContext context) {
    final ny = context.ny;
    final parties = m.dateHeure.split(' ');
    final categorie = etat.produits.where((p) => p.id == m.produitId).firstOrNull?.categorie ?? '';
    final couleur = m.entree ? (ny.sombre ? Ny.green500 : Ny.green600) : Ny.red600;
    final detail = m.entree ? fmtFCFA(m.coutTotal) : (m.motif.isEmpty ? '—' : tr(m.motif));
    return Container(
      padding: const EdgeInsets.symmetric(vertical: 10),
      decoration: BoxDecoration(border: dernier ? null : Border(bottom: BorderSide(color: ny.borderSoft))),
      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        SizedBox(
          width: 74,
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(parties.first, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600)),
            if (parties.length > 1) Text(parties[1], style: TextStyle(fontSize: 11, color: ny.muted)),
          ]),
        ),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(m.produitNom, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 13.5, fontWeight: FontWeight.w600)),
            Text(
              [categorie.isEmpty ? '—' : categorie, detail, if (m.fournisseur.isNotEmpty) m.fournisseur].join(' · '),
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
              style: TextStyle(fontSize: 11.5, color: ny.muted),
            ),
          ]),
        ),
        const SizedBox(width: 8),
        Text('${m.entree ? '+' : '-'}${m.quantite}', style: TextStyle(color: couleur, fontWeight: FontWeight.w800, fontSize: 14)),
      ]),
    );
  }
}

/// Sélecteur de produit avec recherche et filtre par catégorie (champs "Rechercher un produit" + "Produit").
Future<Produit?> choisirProduit(BuildContext context, AppState etat) {
  var q = '';
  var categorie = '';
  return ouvrirFeuille<Produit>(
    context,
    titre: tr('Choisir un produit'),
    contenu: (c) => StatefulBuilder(builder: (c, majEtat) {
      final mots = motsDeRecherche(q);
      final liste = etat.produits
          .where((p) => (mots.isEmpty || correspondTousLesMots([p.nom, p.categorie, p.fournisseur], mots)) && (categorie.isEmpty || p.categorie == categorie))
          .toList();
      final ny = c.ny;
      return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        ChampRecherche(indice: tr('Filtrer la liste des produits...'), autofocus: true, onChanged: (v) => majEtat(() => q = v)),
        const SizedBox(height: 8),
        ListeDeroulante<String>(
          label: tr('Catégorie'),
          valeur: categorie,
          elements: [('', tr('Toutes catégories')), for (final x in etat.categories) (x.nom, x.nom)],
          onChanged: (v) => majEtat(() => categorie = v ?? ''),
        ),
        if (liste.isEmpty) Vide(texte: tr('Aucun produit ne correspond')),
        for (final p in liste.take(200))
          InkWell(
            onTap: () => Navigator.pop(c, p),
            borderRadius: BorderRadius.circular(8),
            child: Padding(
              padding: const EdgeInsets.symmetric(vertical: 10, horizontal: 4),
              child: Row(children: [
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(p.nom, style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 14)),
                    Text(p.categorie, style: TextStyle(color: ny.muted, fontSize: 12)),
                  ]),
                ),
                Text('${tr('stock')} : ${p.quantite}', style: TextStyle(fontSize: 12.5, fontWeight: FontWeight.w700, color: couleurTon(p.niveau.ton))),
              ]),
            ),
          ),
      ]);
    }),
  );
}
