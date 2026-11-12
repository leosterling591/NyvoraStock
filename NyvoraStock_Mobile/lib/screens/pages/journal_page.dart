import 'package:flutter/material.dart';

import '../../core/api.dart';
import '../../core/format.dart';
import '../../core/i18n.dart';
import '../../core/models.dart';
import '../../core/search.dart';
import '../../core/theme.dart';
import '../../state/app_state.dart';
import '../../widgets/common.dart';

/// Journal d'activités (Administrateur).
class PageJournal extends StatefulWidget {
  const PageJournal({super.key});

  @override
  State<PageJournal> createState() => _PageJournalState();
}

class _PageJournalState extends State<PageJournal> {
  List<EntreeJournal>? _entrees;
  String? _erreur;
  String _q = '';
  int _versionVue = -1;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    final v = AppScope.of(context).versionDonnees;
    if (v != _versionVue) {
      _versionVue = v;
      Future.microtask(_charger);
    }
  }

  Future<void> _charger() async {
    try {
      final r = await AppScope.lire(context).api.get('/api/journal');
      final liste = (r as List).whereType<Map>().map((m) => EntreeJournal.fromJson(Map<String, dynamic>.from(m))).toList()
        ..sort((a, b) => (lireDateHeure(b.dateHeure) ?? DateTime(0)).compareTo(lireDateHeure(a.dateHeure) ?? DateTime(0)));
      if (mounted) setState(() => _entrees = liste);
    } on ApiException catch (e) {
      if (mounted) setState(() => _erreur = e.message);
    }
  }

  @override
  Widget build(BuildContext context) {
    final ny = context.ny;
    final entrees = _entrees;
    final liste = entrees == null ? const <EntreeJournal>[] : filtrer(entrees, _q, (j) => [j.action, j.details, j.utilisateur]);
    return RefreshIndicator(
      onRefresh: _charger,
      child: ListView(padding: const EdgeInsets.fromLTRB(16, 18, 16, 30), children: [
        PageEntete(
          titre: tr("Journal d'activités"),
          sousTitre: entrees == null ? null : (enAnglais ? '${entrees.length} action(s) recorded.' : '${entrees.length} action(s) enregistrée(s).'),
        ),
        ChampRecherche(indice: tr('Rechercher une action, un détail...'), onChanged: (v) => setState(() => _q = v)),
        const SizedBox(height: 12),
        if (entrees == null)
          _erreur == null ? const BlocChargement() : Vide(texte: _erreur!, icone: 'wifiOff')
        else if (liste.isEmpty)
          Vide(texte: tr('Aucune action ne correspond à la recherche.'))
        else
          Panel(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 4),
            child: Column(children: [
              for (var i = 0; i < liste.length && i < 500; i++)
                Container(
                  padding: const EdgeInsets.symmetric(vertical: 10),
                  decoration: BoxDecoration(border: i == liste.length - 1 ? null : Border(bottom: BorderSide(color: ny.borderSoft))),
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Row(children: [
                      Flexible(child: Pill(tr(liste[i].action), ton: Ton.bleu)),
                      const SizedBox(width: 8),
                      Text(liste[i].utilisateur, style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 12.5)),
                      const Spacer(),
                      Text(liste[i].dateHeure, style: TextStyle(fontSize: 11, color: ny.muted)),
                    ]),
                    if (liste[i].details.isNotEmpty) ...[
                      const SizedBox(height: 5),
                      Text(liste[i].details, style: const TextStyle(fontSize: 12.5, height: 1.4)),
                    ],
                  ]),
                ),
            ]),
          ),
      ]),
    );
  }
}
