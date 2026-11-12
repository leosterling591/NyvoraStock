import 'package:flutter/material.dart';

import '../core/api.dart';
import '../core/format.dart';
import '../core/i18n.dart';
import '../core/icons.dart';
import '../core/models.dart';
import '../core/theme.dart';
import '../state/app_state.dart';
import '../widgets/common.dart';
import '../widgets/dialogs.dart';

String _iconeCategorie(String categorie) => switch (categorie) {
      'VENTE' => 'money',
      'ACHAT' => 'arrowIn',
      'CLIENT' => 'users',
      'FOURNISSEUR' => 'truck',
      'INVENTAIRE' => 'box',
      'SYNCHRONISATION' => 'sync',
      _ => 'bell',
    };

/// Centre de notifications (liste déroulante de la cloche sur le poste).
class EcranNotifications extends StatefulWidget {
  const EcranNotifications({super.key});

  @override
  State<EcranNotifications> createState() => _EcranNotificationsState();
}

class _EcranNotificationsState extends State<EcranNotifications> {
  List<NotificationNy>? _liste;
  String? _erreur;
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
    final etat = AppScope.lire(context);
    try {
      final r = await etat.api.get('/api/notifications', query: {'limit': 50});
      if (!mounted) return;
      setState(() {
        _liste = (r as List).whereType<Map>().map((m) => NotificationNy.fromJson(Map<String, dynamic>.from(m))).toList();
        _erreur = null;
      });
      await etat.rafraichirNotifications();
    } on ApiException catch (e) {
      if (mounted) setState(() => _erreur = e.message);
    }
  }

  Future<void> _action(Future<dynamic> Function() appel) async {
    try {
      await appel();
      await _charger();
    } on ApiException catch (e) {
      toast(e.message, erreur: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final api = AppScope.of(context).api;
    final ny = context.ny;
    final liste = _liste;
    final nonLues = liste?.where((n) => !n.lu).length ?? 0;
    return Scaffold(
      backgroundColor: ny.bg,
      appBar: AppBar(
        title: Text(nonLues > 0 ? '${tr('Notifications')} ($nonLues)' : tr('Notifications')),
        actions: [
          if (liste != null && liste.isNotEmpty)
            PopupMenuButton<String>(
              icon: NyIcon('more', taille: 19, couleur: ny.muted),
              onSelected: (v) async {
                if (v == 'lire') await _action(() => api.post('/api/notifications/tout-lire'));
                if (v != 'effacer' || !context.mounted) return;
                if (await confirmer(context, titre: tr('Effacer toutes les notifications ?'), ton: TonConfirmation.neutre, libelleOk: tr('Tout effacer'))) {
                  await _action(() => api.delete('/api/notifications'));
                }
              },
              itemBuilder: (_) => [
                PopupMenuItem(value: 'lire', child: Text(tr('Tout marquer lu'))),
                PopupMenuItem(value: 'effacer', child: Text(tr('Tout effacer'))),
              ],
            ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: _charger,
        child: liste == null
            ? ListView(children: [_erreur == null ? const BlocChargement() : Vide(texte: _erreur!, icone: 'wifiOff')])
            : liste.isEmpty
                ? ListView(children: [Vide(texte: tr('Aucune notification pour le moment.'), icone: 'bell')])
                : ListView.separated(
                    itemCount: liste.length,
                    separatorBuilder: (_, _) => Divider(height: 1, color: ny.borderSoft),
                    itemBuilder: (_, i) {
                      final n = liste[i];
                      return Dismissible(
                        key: ValueKey(n.id),
                        direction: DismissDirection.endToStart,
                        background: Container(
                          color: Ny.red600,
                          alignment: Alignment.centerRight,
                          padding: const EdgeInsets.only(right: 20),
                          child: const NyIcon('trash', couleur: Colors.white),
                        ),
                        onDismissed: (_) => _action(() => api.delete('/api/notifications/${n.id}')),
                        child: Material(
                          color: n.lu ? ny.card : ny.tintBlue,
                          child: InkWell(
                            onTap: n.lu ? null : () => _action(() => api.post('/api/notifications/${n.id}/lire')),
                            child: Padding(
                              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
                              child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                                Container(
                                  width: 34,
                                  height: 34,
                                  alignment: Alignment.center,
                                  decoration: BoxDecoration(color: n.lu ? ny.tintGray : ny.blue100, shape: BoxShape.circle),
                                  child: NyIcon(_iconeCategorie(n.categorie), taille: 16, couleur: n.lu ? ny.muted : ny.lien),
                                ),
                                const SizedBox(width: 12),
                                Expanded(
                                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                                    Text(n.titre, style: TextStyle(fontSize: 13.5, fontWeight: FontWeight.w700, color: ny.titreNotif)),
                                    const SizedBox(height: 2),
                                    Text(n.message, style: TextStyle(fontSize: 12.5, color: ny.muted, height: 1.4)),
                                    const SizedBox(height: 4),
                                    Text(dateRelative(n.dateHeure), style: TextStyle(fontSize: 11, color: ny.muted)),
                                  ]),
                                ),
                                if (!n.lu)
                                  Container(
                                    width: 8,
                                    height: 8,
                                    margin: const EdgeInsets.only(top: 6, left: 6),
                                    decoration: const BoxDecoration(color: Ny.blue500, shape: BoxShape.circle),
                                  ),
                              ]),
                            ),
                          ),
                        ),
                      );
                    },
                  ),
      ),
    );
  }
}
