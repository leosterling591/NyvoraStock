import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../../core/api.dart';
import '../../core/format.dart';
import '../../core/i18n.dart';
import '../../core/theme.dart';
import '../../state/app_state.dart';
import '../../widgets/common.dart';
import '../../widgets/dialogs.dart';

class PagePrevisions extends StatefulWidget {
  const PagePrevisions({super.key});

  @override
  State<PagePrevisions> createState() => _PagePrevisionsState();
}

class _PagePrevisionsState extends State<PagePrevisions> {
  Map<String, dynamic>? _analyse;
  bool _chargee = false, _enCours = false;

  @override
  void initState() {
    super.initState();
    Future.microtask(_charger);
  }

  Future<void> _charger() async {
    try {
      final r = await AppScope.lire(context).api.get('/api/ia/derniere-analyse');
      if (!mounted) return;
      setState(() {
        _analyse = r is Map && r['analyse'] is Map ? Map<String, dynamic>.from(r['analyse'] as Map) : null;
        _chargee = true;
      });
    } on ApiException {
      if (mounted) setState(() => _chargee = true);
    }
  }

  Future<void> _lancer() async {
    setState(() => _enCours = true);
    try {
      final r = await AppScope.lire(context).api.post('/api/ia/analyse-marche', {'langue': langue.value}, const Duration(seconds: 150));
      if (mounted && r is Map) setState(() => _analyse = Map<String, dynamic>.from(r));
    } on ApiException catch (e) {
      toast(e.message, erreur: true);
    } finally {
      if (mounted) setState(() => _enCours = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final etat = AppScope.of(context);
    final ny = context.ny;
    final liste = etat.produits.where((p) => p.quantite <= p.quantiteMin).toList();
    final a = _analyse;
    List<dynamic> lst(String cle) => a?[cle] is List ? a![cle] as List : const [];

    return RefreshIndicator(
      onRefresh: () async {
        await etat.actualiser();
        await _charger();
      },
      child: ListView(padding: const EdgeInsets.fromLTRB(16, 18, 16, 30), children: [
        PageEntete(titre: tr('Prévisions de réapprovisionnement'), sousTitre: tr('Basées sur les seuils min/max définis pour chaque produit.')),
        Panel(
          titre: tr('Produits à commander'),
          child: liste.isEmpty
              ? Vide(texte: tr('Aucun réapprovisionnement nécessaire actuellement.'), icone: 'check')
              : Column(children: [
                  for (var i = 0; i < liste.length; i++)
                    Container(
                      padding: const EdgeInsets.symmetric(vertical: 10),
                      decoration: BoxDecoration(border: i == liste.length - 1 ? null : Border(bottom: BorderSide(color: ny.borderSoft))),
                      child: Row(children: [
                        Expanded(
                          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                            Text(liste[i].nom, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13.5)),
                            const SizedBox(height: 2),
                            Text(
                              '${tr('Stock actuel')} ${liste[i].quantite} · ${tr('Seuil min')} ${liste[i].quantiteMin} · ${tr('Stock max')} ${liste[i].quantiteMax}',
                              style: TextStyle(color: ny.muted, fontSize: 12),
                            ),
                            if (liste[i].fournisseur.isNotEmpty)
                              Text(liste[i].fournisseur, style: TextStyle(color: ny.muted, fontSize: 12)),
                          ]),
                        ),
                        Text('+${math.max(liste[i].quantiteMax - liste[i].quantite, liste[i].quantiteMin * 2)}',
                            style: TextStyle(color: ny.sombre ? Ny.green500 : Ny.green600, fontWeight: FontWeight.w800, fontSize: 16)),
                      ]),
                    ),
                ]),
        ),
        Panel(
          titre: tr('Analyse IA du marché'),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Text(
              tr("L'IA étudie les produits, catégories et clients (ventes, rotations, ruptures, surstocks, impayés) pour proposer des recommandations de réapprovisionnement et des actions correctives."),
              style: TextStyle(color: ny.muted, fontSize: 12.5, height: 1.45),
            ),
            if (a != null) ...[
              const SizedBox(height: 6),
              Text('${tr('Dernière analyse')} : ${a['genereLe'] ?? ''} ${tr('par')} ${a['generePar'] ?? ''}', style: TextStyle(color: ny.muted, fontSize: 12)),
            ],
            const SizedBox(height: 12),
            BoutonNy(
              label: _enCours ? tr('Analyse en cours...') : tr(a == null ? "Lancer l'analyse IA" : "Actualiser l'analyse"),
              icone: 'cpu',
              onPressed: _enCours ? null : _lancer,
            ),
          ]),
        ),
        if (!_chargee)
          BlocChargement(texte: tr('Chargement de la dernière analyse...'))
        else if (_enCours)
          BlocChargement(texte: tr("Génération de l'analyse en cours..."))
        else if (a != null) ...[
          if ('${a['resume'] ?? ''}'.isNotEmpty)
            Panel(titre: tr('Résumé'), child: Text('${a['resume']}', style: const TextStyle(fontSize: 13.5, height: 1.6))),
          if (lst('tendances').isNotEmpty) Panel(titre: tr('Tendances observées'), child: _Puces(lst('tendances'))),
          if (lst('recommandationsReappro').isNotEmpty)
            Panel(
              titre: tr('Recommandations de réapprovisionnement'),
              child: Column(children: [
                for (final r in lst('recommandationsReappro').whereType<Map>())
                  Padding(
                    padding: const EdgeInsets.symmetric(vertical: 8),
                    child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      Expanded(
                        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                          Text('${r['produit'] ?? ''}', style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13.5)),
                          Text('${r['action'] ?? ''}', style: TextStyle(color: ny.muted, fontSize: 12.5, height: 1.4)),
                        ]),
                      ),
                      const SizedBox(width: 8),
                      switch ('${r['priorite'] ?? ''}'.toUpperCase()) {
                        'HAUTE' => Pill(tr('Priorité haute'), ton: Ton.rouge),
                        'MOYENNE' => Pill(tr('Priorité moyenne'), ton: Ton.ambre),
                        _ => Pill(tr('Priorité basse')),
                      },
                    ]),
                  ),
              ]),
            ),
          if (lst('actionsCorrectives').isNotEmpty)
            Panel(titre: tr("Actions correctives pour l'entreprise"), couleurPoint: Ny.green500, child: _Puces(lst('actionsCorrectives'))),
          if (lst('risques').isNotEmpty) Panel(titre: tr('Risques identifiés'), couleurPoint: Ny.red600, child: _Puces(lst('risques'))),
        ],
      ]),
    );
  }
}

class _Puces extends StatelessWidget {
  const _Puces(this.elements);
  final List<dynamic> elements;

  @override
  Widget build(BuildContext context) => Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        for (final e in elements)
          Padding(
            padding: const EdgeInsets.symmetric(vertical: 4),
            child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
              const Padding(padding: EdgeInsets.only(top: 7, right: 10), child: CircleAvatar(radius: 2.5, backgroundColor: Ny.blue500)),
              Expanded(child: Text('$e', style: const TextStyle(fontSize: 13.5, height: 1.55))),
            ]),
          ),
      ]);
}
