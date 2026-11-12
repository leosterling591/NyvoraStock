import 'package:flutter/material.dart';

import '../../core/api.dart';
import '../../core/i18n.dart';
import '../../core/models.dart';
import '../../core/search.dart';
import '../../core/theme.dart';
import '../../state/app_state.dart';
import '../../widgets/common.dart';
import '../../widgets/dialogs.dart';

/// Sauvegardes (Administrateur) : création, liste, restauration et sauvegarde automatique.
class PageSauvegardes extends StatefulWidget {
  const PageSauvegardes({super.key});

  @override
  State<PageSauvegardes> createState() => _PageSauvegardesState();
}

class _PageSauvegardesState extends State<PageSauvegardes> {
  List<Sauvegarde>? _liste;
  String? _erreur;
  String _q = '';
  bool _auto = false;
  final _frequence = TextEditingController(text: '24');
  final _dossier = TextEditingController();

  @override
  void initState() {
    super.initState();
    Future.microtask(_charger);
  }

  @override
  void dispose() {
    _frequence.dispose();
    _dossier.dispose();
    super.dispose();
  }

  Future<void> _charger() async {
    final api = AppScope.lire(context).api;
    try {
      final r = await Future.wait([api.get('/api/system/backups'), api.get('/api/system/backup-parametres')]);
      if (!mounted) return;
      final p = Map<String, dynamic>.from(r[1] as Map);
      setState(() {
        _liste = (r[0] as List).whereType<Map>().map((m) => Sauvegarde.fromJson(Map<String, dynamic>.from(m))).toList();
        _auto = p['auto'] == true;
        _frequence.text = '${p['frequenceHeures'] ?? 24}';
        _dossier.text = '${p['dossierExterne'] ?? ''}';
        _erreur = null;
      });
    } on ApiException catch (e) {
      if (mounted) setState(() => _erreur = e.message);
    }
  }

  Future<void> _creer() async {
    try {
      await AppScope.lire(context).api.post('/api/system/backup', null, const Duration(seconds: 120));
      toast(tr('Sauvegarde créée.'));
      await _charger();
    } on ApiException catch (e) {
      toast(e.message, erreur: true);
    }
  }

  Future<void> _restaurer(Sauvegarde s) async {
    final etat = AppScope.lire(context);
    final ok = await confirmer(
      context,
      titre: tr('Restaurer cette sauvegarde ?'),
      message: enAnglais
          ? 'This operation will replace all your current data with the data from ${s.dateHeure}. Are you sure?'
          : 'Cette opération remplacera toutes vos données actuelles par celles du ${s.dateHeure}. Êtes-vous sûr(e) ?',
      ton: TonConfirmation.avertissement,
      libelleOk: tr('Restaurer'),
    );
    if (!ok) return;
    try {
      await etat.api.post('/api/system/restore', {'fichier': s.nom}, const Duration(seconds: 180));
      toast(tr('Reconnectez-vous pour repartir sur des données à jour.'));
      await etat.deconnecter(message: tr('Reconnectez-vous pour repartir sur des données à jour.'));
    } on ApiException catch (e) {
      toast(e.message, erreur: true);
    }
  }

  Future<void> _enregistrerParametres() async {
    try {
      await AppScope.lire(context).api.post('/api/system/backup-parametres', {
        'auto': _auto,
        'frequenceHeures': lireEntier(_frequence.text) < 1 ? 1 : lireEntier(_frequence.text),
        'dossierExterne': _dossier.text.trim(),
      });
      toast(tr('Paramètres de sauvegarde enregistrés.'));
    } on ApiException catch (e) {
      toast(e.message, erreur: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final ny = context.ny;
    final liste = _liste;
    final filtrees = liste == null ? const <Sauvegarde>[] : filtrer(liste, _q, (s) => [s.nom, s.dateHeure]);
    return RefreshIndicator(
      onRefresh: _charger,
      child: ListView(padding: const EdgeInsets.fromLTRB(16, 18, 16, 30), children: [
        PageEntete(titre: tr('Sauvegardes'), sousTitre: tr('Copie complète des données (base + paramètres) sur le disque, restaurable à tout moment.')),
        BoutonNy(label: tr('Créer une sauvegarde maintenant'), icone: 'archive', pleineLargeur: true, onPressed: _creer),
        const SizedBox(height: 14),
        Panel(
          titre: tr('Sauvegarde automatique'),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            SwitchListTile(
              contentPadding: EdgeInsets.zero,
              value: _auto,
              onChanged: (v) => setState(() => _auto = v),
              title: Text(tr('Activer la sauvegarde automatique'), style: const TextStyle(fontSize: 13.5, fontWeight: FontWeight.w600)),
            ),
            ChampNombre(label: tr('Fréquence (heures)'), controleur: _frequence),
            ChampTexte(
              label: tr('Dossier externe (optionnel)'),
              controleur: _dossier,
              aide: tr("Une copie de chaque sauvegarde y sera automatiquement déposée en plus du dossier backups/ local, pour survivre à une panne du disque principal."),
            ),
            BoutonNy(label: tr('Enregistrer'), icone: 'check', petit: true, onPressed: _enregistrerParametres),
          ]),
        ),
        ChampRecherche(indice: tr('Rechercher par nom, date...'), onChanged: (v) => setState(() => _q = v)),
        const SizedBox(height: 12),
        if (liste == null)
          _erreur == null ? const BlocChargement() : Vide(texte: _erreur!, icone: 'wifiOff')
        else if (filtrees.isEmpty)
          Vide(texte: tr('Aucune sauvegarde ne correspond — créez-en une pour commencer'), icone: 'archive')
        else
          Panel(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 4),
            child: Column(children: [
              for (var i = 0; i < filtrees.length; i++)
                Container(
                  padding: const EdgeInsets.symmetric(vertical: 10),
                  decoration: BoxDecoration(border: i == filtrees.length - 1 ? null : Border(bottom: BorderSide(color: ny.borderSoft))),
                  child: Row(children: [
                    Expanded(
                      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        Text(filtrees[i].nom, overflow: TextOverflow.ellipsis, style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13)),
                        Text('${filtrees[i].dateHeure} · ${filtrees[i].tailleKo.toStringAsFixed(0)} Ko', style: TextStyle(fontSize: 11.5, color: ny.muted)),
                      ]),
                    ),
                    BoutonNy(label: tr('Restaurer'), style: StyleBouton.contour, petit: true, onPressed: () => _restaurer(filtrees[i])),
                  ]),
                ),
            ]),
          ),
      ]),
    );
  }
}
