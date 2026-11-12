import 'package:flutter/material.dart';

import '../../core/api.dart';
import '../../core/format.dart';
import '../../core/i18n.dart';
import '../../core/models.dart';
import '../../core/search.dart';
import '../../core/theme.dart';
import '../../state/app_state.dart';
import '../../widgets/common.dart';
import '../../widgets/dialogs.dart';

class PageAlertes extends StatefulWidget {
  const PageAlertes({super.key});

  @override
  State<PageAlertes> createState() => _PageAlertesState();
}

class _PageAlertesState extends State<PageAlertes> {
  String _q = '';

  @override
  Widget build(BuildContext context) {
    final etat = AppScope.of(context);
    final ny = context.ny;
    final mots = motsDeRecherche(_q);
    bool garde(Alerte a) => mots.isEmpty || correspondTousLesMots([a.produitNom, a.message, libelleNiveau(a.niveau)], mots);
    final actives = etat.alertes.where((a) => a.active && garde(a)).toList();
    final resolues = etat.alertes.where((a) => !a.active && garde(a)).toList().reversed.take(10).toList();
    final nbActives = etat.alertes.where((a) => a.active).length;
    return RefreshIndicator(
      onRefresh: etat.actualiser,
      child: ListView(padding: const EdgeInsets.fromLTRB(16, 18, 16, 30), children: [
        PageEntete(
          titre: tr('Alertes'),
          sousTitre: enAnglais
              ? '$nbActives active alert(s) out of ${etat.alertes.length} total'
              : '$nbActives alerte(s) active(s) sur ${etat.alertes.length} au total',
        ),
        ChampRecherche(indice: tr('Rechercher un produit ou un message...'), onChanged: (v) => setState(() => _q = v)),
        const SizedBox(height: 12),
        Panel(
          titre: tr('Alertes actives'),
          couleurPoint: Ny.red600,
          child: actives.isEmpty
              ? Vide(texte: tr('Aucune alerte de stock pour le moment.'), icone: 'check')
              : Column(children: [
                  for (var i = 0; i < actives.length; i++)
                    Container(
                      padding: const EdgeInsets.symmetric(vertical: 10),
                      decoration: BoxDecoration(border: i == actives.length - 1 ? null : Border(bottom: BorderSide(color: ny.borderSoft))),
                      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        Expanded(
                          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                            Row(children: [
                              Pill(libelleNiveau(actives[i].niveau), ton: tonNiveau(actives[i].niveau)),
                              const SizedBox(width: 8),
                              Expanded(
                                child: Text(actives[i].produitNom,
                                    overflow: TextOverflow.ellipsis, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13.5)),
                              ),
                            ]),
                            const SizedBox(height: 5),
                            Text(actives[i].message, style: const TextStyle(fontSize: 12.5, height: 1.35)),
                            const SizedBox(height: 3),
                            Text(actives[i].dateHeure, style: TextStyle(fontSize: 11.5, color: ny.muted)),
                          ]),
                        ),
                        const SizedBox(width: 8),
                        BoutonNy(
                          label: tr('Marquer résolue'),
                          style: StyleBouton.contour,
                          petit: true,
                          onPressed: () async {
                            try {
                              await etat.api.post('/api/alertes/${actives[i].id}/resolve');
                              toast(tr('Alerte marquée comme résolue.'));
                              await etat.chargerTout();
                            } on ApiException catch (e) {
                              toast(e.message, erreur: true);
                            }
                          },
                        ),
                      ]),
                    ),
                ]),
        ),
        Panel(
          titre: tr('Historique résolu'),
          couleurPoint: const Color(0xFF8A96AA),
          child: resolues.isEmpty
              ? Vide(texte: tr('Aucune alerte résolue.'), icone: 'clock')
              : Column(children: [
                  for (var i = 0; i < resolues.length; i++)
                    Container(
                      padding: const EdgeInsets.symmetric(vertical: 9),
                      decoration: BoxDecoration(border: i == resolues.length - 1 ? null : Border(bottom: BorderSide(color: ny.borderSoft))),
                      child: Row(children: [
                        Pill(libelleNiveau(resolues[i].niveau)),
                        const SizedBox(width: 8),
                        Expanded(
                          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                            Text(resolues[i].produitNom, style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13)),
                            Text(resolues[i].message, maxLines: 2, overflow: TextOverflow.ellipsis, style: TextStyle(fontSize: 12, color: ny.muted)),
                          ]),
                        ),
                        Text(resolues[i].dateHeure.split(' ').first, style: TextStyle(fontSize: 11, color: ny.muted)),
                      ]),
                    ),
                ]),
        ),
      ]),
    );
  }
}
