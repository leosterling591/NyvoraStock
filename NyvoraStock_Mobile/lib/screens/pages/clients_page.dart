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

class PageClients extends StatefulWidget {
  const PageClients({super.key});

  @override
  State<PageClients> createState() => _PageClientsState();
}

typedef _Vue = ({List<Widget> entete, int nombre, IndexedWidgetBuilder ligne});
typedef _Achat = ({Client client, LigneClient ligne, String cle, DateTime date});

class _PageClientsState extends State<PageClients> {
  bool _historique = false;
  String _q = '';

  // Historique trié une seule fois par chargement des clients (et non à chaque frappe dans la recherche).
  List<Client>? _achatsDe;
  List<_Achat> _achats = const [];

  @override
  Widget build(BuildContext context) {
    final etat = AppScope.of(context);
    final vue = _historique ? _vueHistorique(etat) : _vueListe(etat);
    return Scaffold(
      backgroundColor: Colors.transparent,
      floatingActionButton: _historique
          ? null
          : FloatingActionButton.extended(
              heroTag: 'nouveau-client',
              onPressed: () => ouvrirFormulaireClient(context, null),
              backgroundColor: Ny.blue600,
              foregroundColor: Colors.white,
              icon: const NyIcon('plus', taille: 18, couleur: Colors.white),
              label: Text(tr('Nouveau client'), style: const TextStyle(fontWeight: FontWeight.w700)),
            ),
      body: RefreshIndicator(
        onRefresh: etat.actualiser,
        child: ListeParesseuse(padding: const EdgeInsets.fromLTRB(16, 14, 16, 96), entete: [
          SegmentedButton<bool>(
            segments: [
              ButtonSegment(value: false, label: Text(tr('Liste des clients'))),
              ButtonSegment(value: true, label: Text(tr('Historique des achats'))),
            ],
            selected: {_historique},
            showSelectedIcon: false,
            onSelectionChanged: (s) => setState(() {
              _historique = s.first;
              _q = '';
            }),
          ),
          const SizedBox(height: 16),
          ...vue.entete,
        ], nombre: vue.nombre, ligne: vue.ligne),
      ),
    );
  }

  _Vue _vueListe(AppState etat) {
    final ny = context.ny;
    final liste = filtrerParCle(etat.clients, _q, (c) => c.cleRecherche);
    return (
      entete: [
        PageEntete(titre: tr('Liste des clients'), sousTitre: '${etat.clients.length} ${tr('client(s)/entreprise(s) enregistré(s)')}'),
        ChampRecherche(key: const ValueKey('q-clients'), indice: tr('Rechercher un client (nom)...'), onChanged: (v) => setState(() => _q = v)),
        const SizedBox(height: 12),
        if (liste.isEmpty) Vide(texte: tr('Aucun client ne correspond à la recherche.')),
      ],
      nombre: liste.length,
      ligne: (_, i) {
        final c = liste[i];
        return Padding(
          padding: const EdgeInsets.only(bottom: 10),
          child: Material(
            color: ny.card,
            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(Ny.radius), side: BorderSide(color: ny.border)),
            child: InkWell(
              borderRadius: BorderRadius.circular(Ny.radius),
              onTap: () => Navigator.push(context, MaterialPageRoute<void>(builder: (_) => EcranClient(id: c.id))),
              child: Padding(
                padding: const EdgeInsets.all(14),
                child: Row(children: [
                  Avatar(c.nom, taille: 40, couleur: c.type == 'Entreprise' ? Ny.purple500 : Ny.blue500),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      Row(children: [
                        Flexible(child: Text(c.nom, overflow: TextOverflow.ellipsis, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14))),
                        const SizedBox(width: 8),
                        Pill(tr(c.type)),
                      ]),
                      const SizedBox(height: 4),
                      Text('${tr('Total dû')} ${fmtFCFA(c.totalDu)} · ${tr('Payé')} ${fmtFCFA(c.totalPaye)}',
                          style: TextStyle(color: ny.muted, fontSize: 12)),
                    ]),
                  ),
                  const SizedBox(width: 8),
                  PillSolde(reste: c.reste),
                ]),
              ),
            ),
          ),
        );
      },
    );
  }

  List<_Achat> _achatsTries(List<Client> clients) {
    if (identical(clients, _achatsDe)) return _achats;
    _achatsDe = clients;
    return _achats = [
      for (final c in clients)
        for (final l in c.lignes) (client: c, ligne: l, cle: normaliserTexte('${c.nom} ${l.nom}'), date: lireDateHeure(l.dateHeure) ?? DateTime(0)),
    ]..sort((a, b) => b.date.compareTo(a.date));
  }

  _Vue _vueHistorique(AppState etat) {
    final ny = context.ny;
    final mots = motsDeRecherche(_q);
    final toutes = _achatsTries(etat.clients);
    final filtrees = mots.isEmpty ? toutes : toutes.where((a) => mots.every(a.cle.contains)).toList();
    return (
      entete: [
        PageEntete(
          titre: tr('Historique des achats'),
          sousTitre: enAnglais ? '${filtrees.length} product(s) taken, across all clients.' : '${filtrees.length} produit(s) pris, tous clients confondus.',
        ),
        ChampRecherche(key: const ValueKey('q-hist'), indice: tr('Rechercher un client ou un produit...'), onChanged: (v) => setState(() => _q = v)),
        const SizedBox(height: 12),
        if (filtrees.isEmpty) Vide(texte: tr('Aucun achat enregistré pour le moment.')),
      ],
      nombre: filtrees.length,
      ligne: (_, i) {
        final a = filtrees[i];
        final dernier = i == filtrees.length - 1;
        return LignePanneau(
          premier: i == 0,
          dernier: dernier,
          marge: 4,
          child: Container(
            padding: const EdgeInsets.symmetric(vertical: 10),
            decoration: BoxDecoration(border: dernier ? null : Border(bottom: BorderSide(color: ny.borderSoft))),
            child: Row(children: [
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text('${a.ligne.nom} × ${a.ligne.quantite}', style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13.5)),
                  Text('${a.client.nom} · ${a.ligne.dateHeure.isEmpty ? '—' : a.ligne.dateHeure}', style: TextStyle(color: ny.muted, fontSize: 11.5)),
                  Text('${fmtFCFA(a.ligne.montant)} · ${tr('Payé')} ${fmtFCFA(a.ligne.montantPaye)}', style: TextStyle(color: ny.muted, fontSize: 11.5)),
                ]),
              ),
              PillSolde(reste: a.ligne.reste),
            ]),
          ),
        );
      },
    );
  }
}

class PillSolde extends StatelessWidget {
  const PillSolde({super.key, required this.reste});
  final double reste;

  @override
  Widget build(BuildContext context) =>
      reste > 0 ? Pill('${tr('Reste')} ${fmtFCFA(reste)}', ton: Ton.ambre) : Pill(tr('Soldé'), ton: Ton.vert);
}

Future<void> ouvrirFormulaireClient(BuildContext context, Client? c) {
  final etat = AppScope.lire(context);
  final champs = {
    'nom': TextEditingController(text: c?.nom ?? ''),
    'siege': TextEditingController(text: c?.siege ?? ''),
    'boitePostale': TextEditingController(text: c?.boitePostale ?? ''),
    'rccm': TextEditingController(text: c?.rccm ?? ''),
    'niu': TextEditingController(text: c?.niu ?? ''),
    'contribuable': TextEditingController(text: c?.contribuable ?? ''),
    'telephone': TextEditingController(text: c?.telephone ?? ''),
    'email': TextEditingController(text: c?.email ?? ''),
    'web': TextEditingController(text: c?.web ?? ''),
  };
  var type = c?.type ?? 'Client';
  var details = c != null;
  return ouvrirFeuille<void>(
    context,
    titre: tr(c == null ? 'Ajouter un client' : 'Modifier le client'),
    sousTitre: c == null ? tr('Enregistrez un nouveau client ou une entreprise dans votre fichier clients.txt.') : null,
    contenu: (ctx) => StatefulBuilder(
      builder: (ctx, majEtat) => Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        ChampTexte(label: tr('Nom'), controleur: champs['nom']!),
        ListeDeroulante<String>(
          label: tr('Type'),
          valeur: type,
          elements: [('Client', tr('Client')), ('Entreprise', tr('Entreprise'))],
          onChanged: (v) => majEtat(() => type = v ?? 'Client'),
        ),
        InkWell(
          onTap: () => majEtat(() => details = !details),
          child: Padding(
            padding: const EdgeInsets.symmetric(vertical: 8),
            child: Row(children: [
              AnimatedRotation(turns: details ? .25 : 0, duration: const Duration(milliseconds: 180), child: NyIcon('chev', taille: 14, couleur: ctx.ny.lien)),
              const SizedBox(width: 6),
              Text(tr("Informations d'identification (facultatif)"), style: TextStyle(color: ctx.ny.lien, fontSize: 12.5, fontWeight: FontWeight.w600)),
            ]),
          ),
        ),
        if (details) ...[
          ChampTexte(label: tr('Siège social'), controleur: champs['siege']!),
          ChampTexte(label: tr('Boîte postale'), controleur: champs['boitePostale']!),
          ChampTexte(label: 'RCCM', controleur: champs['rccm']!),
          ChampTexte(label: 'NIU', controleur: champs['niu']!),
          ChampTexte(label: tr('Numéro contribuable'), controleur: champs['contribuable']!),
          ChampTexte(label: tr('Téléphone'), controleur: champs['telephone']!, clavier: TextInputType.phone),
          ChampTexte(label: tr('Email'), controleur: champs['email']!, clavier: TextInputType.emailAddress),
          ChampTexte(label: tr('Site web'), controleur: champs['web']!, clavier: TextInputType.url),
        ],
        ActionsFormulaire(
          libelle: tr(c == null ? 'Ajouter le client' : 'Enregistrer'),
          onValider: () async {
            if (champs['nom']!.text.trim().isEmpty) {
              toast(tr('Le nom est requis.'), erreur: true);
              return;
            }
            final donnees = {for (final e in champs.entries) e.key: e.value.text.trim(), 'type': type};
            try {
              if (c == null) {
                await etat.api.post('/api/clients', donnees);
              } else {
                await etat.api.put('/api/clients/${c.id}', donnees);
              }
              if (ctx.mounted) Navigator.pop(ctx);
              toast(tr(c == null ? 'Client ajouté avec succès' : 'Client mis à jour.'));
              etat.apresEcriture();
            } on ApiException catch (e) {
              toast(e.message, erreur: true);
            }
          },
        ),
      ]),
    ),
  );
}

/// Fiche client : lignes d'achat, ajout, paiement (clientDetailModal).
class EcranClient extends StatefulWidget {
  const EcranClient({super.key, required this.id});
  final int id;

  @override
  State<EcranClient> createState() => _EcranClientState();
}

class _EcranClientState extends State<EcranClient> {
  TextEditingController? _produit;
  final _qte = TextEditingController(text: '1');
  final _montant = TextEditingController(text: '0');
  final _paiement = TextEditingController(text: '0');
  int? _ligne;
  Future<List<Map<String, dynamic>>>? _emails;

  @override
  void dispose() {
    for (final c in [_qte, _montant, _paiement]) {
      c.dispose();
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final etat = AppScope.of(context);
    final ny = context.ny;
    final c = etat.clients.where((x) => x.id == widget.id).firstOrNull;
    if (c == null) return Scaffold(appBar: AppBar(), body: Vide(texte: tr('Client introuvable.')));
    final enCours = [for (var i = 0; i < c.lignes.length; i++) if (!c.lignes[i].solde) i];
    if (_ligne != null && !enCours.contains(_ligne)) _ligne = null;
    _ligne ??= enCours.isEmpty ? null : enCours.first;
    if (etat.estAdmin && c.email.isNotEmpty) {
      _emails ??= etat.api.get('/api/email/historique', query: {'email': c.email}).then(
          (r) => r is List ? r.whereType<Map>().map((m) => Map<String, dynamic>.from(m)).toList() : <Map<String, dynamic>>[]);
    }

    return Scaffold(
      backgroundColor: ny.bg,
      appBar: AppBar(
        title: Text(c.nom, overflow: TextOverflow.ellipsis),
        actions: [
          BoutonIcone('edit', tooltip: tr('Modifier'), onPressed: () => ouvrirFormulaireClient(context, c)),
          BoutonIcone('trash', tooltip: tr('Supprimer'), onPressed: () => _supprimer(c)),
        ],
      ),
      body: ListView(padding: const EdgeInsets.fromLTRB(16, 16, 16, 30), children: [
        Text('${tr(c.type)} · ${tr('Total dû')} ${fmtFCFA(c.totalDu)} · ${tr('Payé')} ${fmtFCFA(c.totalPaye)} · ${tr('Reste')} ${fmtFCFA(c.reste)}',
            style: TextStyle(color: ny.muted, fontSize: 12.5, height: 1.4)),
        const SizedBox(height: 12),
        Grille(colonnes: 2, enfants: [
          Kpi(label: tr('Total dû'), valeur: fmtFCFA(c.totalDu), degrade: Kpi.k2),
          Kpi(label: tr('Reste à payer'), valeur: fmtFCFA(c.reste), degrade: c.reste > 0 ? Kpi.kRouge : Kpi.k4),
        ]),
        const SizedBox(height: 14),
        if ([c.telephone, c.email, c.siege, c.rccm, c.niu].any((x) => x.isNotEmpty))
          Panel(
            titre: tr("Informations d'identification"),
            child: Column(children: [
              if (c.telephone.isNotEmpty) KvRow(label: tr('Téléphone'), valeur: c.telephone),
              if (c.email.isNotEmpty) KvRow(label: tr('Email'), valeur: c.email),
              if (c.siege.isNotEmpty) KvRow(label: tr('Siège social'), valeur: c.siege),
              if (c.boitePostale.isNotEmpty) KvRow(label: tr('Boîte postale'), valeur: c.boitePostale),
              if (c.rccm.isNotEmpty) KvRow(label: 'RCCM', valeur: c.rccm),
              if (c.niu.isNotEmpty) KvRow(label: 'NIU', valeur: c.niu, dernier: true),
            ]),
          ),
        Panel(
          titre: tr('Produits pris'),
          child: c.lignes.isEmpty
              ? Vide(texte: tr('Aucun produit enregistré pour ce client.'), icone: 'box')
              : Column(children: [
                  for (var i = 0; i < c.lignes.length; i++)
                    Container(
                      padding: const EdgeInsets.symmetric(vertical: 8),
                      decoration: BoxDecoration(border: i == c.lignes.length - 1 ? null : Border(bottom: BorderSide(color: ny.borderSoft))),
                      child: Row(children: [
                        Expanded(
                          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                            Text('${c.lignes[i].nom} × ${c.lignes[i].quantite}', style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13.5)),
                            Text('${fmtFCFA(c.lignes[i].montant)} · ${tr('Payé')} ${fmtFCFA(c.lignes[i].montantPaye)}', style: TextStyle(color: ny.muted, fontSize: 12)),
                            Text(c.lignes[i].dateHeure.isEmpty ? '—' : c.lignes[i].dateHeure, style: TextStyle(color: ny.muted, fontSize: 11)),
                          ]),
                        ),
                        PillSolde(reste: c.lignes[i].reste),
                        BoutonIcone('edit', onPressed: () => _modifierLigne(c, i)),
                        BoutonIcone('trash', onPressed: () => _supprimerLigne(c, i)),
                      ]),
                    ),
                ]),
        ),
        Panel(
          titre: tr('Ajouter un produit pris'),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Champ(
              label: tr('Produit'),
              child: Autocomplete<String>(
                optionsBuilder: (v) => filtrer(etat.produits.map((p) => p.nom).toList(), v.text, (n) => [n]).take(20),
                fieldViewBuilder: (ctx, controleur, focus, _) {
                  _produit = controleur;
                  return TextField(
                    controller: controleur,
                    focusNode: focus,
                    style: const TextStyle(fontSize: 14),
                    decoration: InputDecoration(hintText: tr('Tapez ou choisissez un produit...')),
                  );
                },
              ),
            ),
            Row(children: [
              Expanded(child: ChampNombre(label: tr('Quantité'), controleur: _qte)),
              const SizedBox(width: 12),
              Expanded(child: ChampNombre(label: tr('Montant dû (FCFA)'), controleur: _montant, decimal: true)),
            ]),
            BoutonNy(label: tr('Ajouter'), icone: 'plus', petit: true, onPressed: () => _ajouterLigne(c)),
          ]),
        ),
        Panel(
          titre: tr('Enregistrer un paiement'),
          couleurPoint: Ny.green500,
          child: enCours.isEmpty
              ? Padding(
                  padding: const EdgeInsets.all(8),
                  child: Text(tr('Toutes les lignes sont soldées.'), textAlign: TextAlign.center, style: TextStyle(color: ny.muted)),
                )
              : Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  ListeDeroulante<int>(
                    label: tr('Ligne à régler'),
                    valeur: _ligne,
                    elements: [
                      for (final i in enCours)
                        (i, '${c.lignes[i].nom} — ${tr('reste')} ${fmtFCFA(c.lignes[i].reste)} (${c.lignes[i].dateHeure.isEmpty ? '—' : c.lignes[i].dateHeure})'),
                    ],
                    onChanged: (v) => setState(() => _ligne = v),
                  ),
                  ChampNombre(label: tr('Montant payé (FCFA)'), controleur: _paiement, decimal: true),
                  BoutonNy(label: tr('Enregistrer le paiement'), icone: 'check', style: StyleBouton.vert, petit: true, onPressed: () => _payer(c)),
                ]),
        ),
        if (etat.estAdmin)
          Panel(
            titre: tr('Historique des emails'),
            couleurPoint: Ny.blue600,
            child: c.email.isEmpty
                ? Text(tr('Aucune adresse email enregistrée pour ce client.'), style: TextStyle(color: ny.muted, fontSize: 12.5))
                : FutureBuilder<List<Map<String, dynamic>>>(
                    future: _emails,
                    builder: (_, s) {
                      if (s.connectionState != ConnectionState.done) return BlocChargement(texte: tr("Chargement de l'historique..."));
                      if (s.hasError) return Text('${s.error}', style: TextStyle(color: ny.muted));
                      final h = s.data ?? const [];
                      if (h.isEmpty) return Text(tr('Aucun email envoyé à ce client pour le moment.'), style: TextStyle(color: ny.muted, fontSize: 12.5));
                      return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                        for (final e in h)
                          Padding(
                            padding: const EdgeInsets.symmetric(vertical: 8),
                            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                              Row(children: [
                                Expanded(child: Text('${e['sujet'] ?? ''}'.isEmpty ? tr('(sans sujet)') : '${e['sujet']}', style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 12.5))),
                                Text('${e['date'] ?? ''}', style: TextStyle(fontSize: 11, color: ny.muted)),
                              ]),
                              const SizedBox(height: 4),
                              Pill(e['estReponse'] == true ? tr('Réponse') : tr('Envoyé'), ton: e['estReponse'] == true ? Ton.ambre : Ton.vert),
                              const SizedBox(height: 4),
                              Text('${e['corps'] ?? ''}', maxLines: 4, overflow: TextOverflow.ellipsis, style: TextStyle(fontSize: 12, color: ny.muted)),
                            ]),
                          ),
                      ]);
                    },
                  ),
          ),
      ]),
    );
  }

  Future<void> _ajouterLigne(Client c) async {
    final etat = AppScope.lire(context);
    final nom = (_produit?.text ?? '').trim();
    final montant = lireNombre(_montant.text);
    if (nom.isEmpty) {
      toast(tr('Indique le nom du produit.'), erreur: true);
      return;
    }
    if (montant <= 0) {
      toast(tr('Indique un montant supérieur à 0.'), erreur: true);
      return;
    }
    try {
      await etat.api.post('/api/clients/${c.id}/produits', {'nom': nom, 'quantite': lireEntier(_qte.text) <= 0 ? 1 : lireEntier(_qte.text), 'montant': montant, 'montantPaye': 0});
      _qte.text = '1';
      _montant.text = '0';
      _produit?.clear();
      toast(tr('Produit ajouté au compte du client.'));
      etat.apresEcriture();
    } on ApiException catch (e) {
      toast(e.message, erreur: true);
    }
  }

  Future<void> _payer(Client c) async {
    final etat = AppScope.lire(context);
    final montant = lireNombre(_paiement.text);
    final i = _ligne;
    if (i == null) return;
    if (montant <= 0) {
      toast(tr('Indique un montant supérieur à 0.'), erreur: true);
      return;
    }
    try {
      await etat.api.post('/api/clients/${c.id}/paiement', {'produitNom': c.lignes[i].nom, 'montant': montant, 'index': i});
      _paiement.text = '0';
      toast(tr('Paiement enregistré.'));
      etat.apresEcriture();
    } on ApiException catch (e) {
      toast(e.message, erreur: true);
    }
  }

  Future<void> _modifierLigne(Client c, int i) {
    final etat = AppScope.lire(context);
    final l = c.lignes[i];
    final nom = TextEditingController(text: l.nom);
    final qte = TextEditingController(text: '${l.quantite}');
    final montant = TextEditingController(text: fmtSaisie(l.montant));
    final paye = TextEditingController(text: fmtSaisie(l.montantPaye));
    return ouvrirFeuille<void>(
      context,
      titre: tr('Modifier'),
      contenu: (ctx) => Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        ChampTexte(label: tr('Produit'), controleur: nom),
        ChampNombre(label: tr('Quantité'), controleur: qte),
        ChampNombre(label: tr('Montant dû (FCFA)'), controleur: montant, decimal: true),
        ChampNombre(label: tr('Montant payé (FCFA)'), controleur: paye, decimal: true),
        ActionsFormulaire(onValider: () async {
          if (nom.text.trim().isEmpty || lireNombre(montant.text) <= 0) {
            toast(tr('Nom et montant valides requis.'), erreur: true);
            return;
          }
          try {
            await etat.api.put('/api/clients/${c.id}/produits/$i', {
              'nom': nom.text.trim(),
              'quantite': lireEntier(qte.text) <= 0 ? 1 : lireEntier(qte.text),
              'montant': lireNombre(montant.text),
              'montantPaye': lireNombre(paye.text),
            });
            if (ctx.mounted) Navigator.pop(ctx);
            toast(tr('Ligne modifiée.'));
            etat.apresEcriture();
          } on ApiException catch (e) {
            toast(e.message, erreur: true);
          }
        }),
      ]),
    );
  }

  Future<void> _supprimerLigne(Client c, int i) async {
    final etat = AppScope.lire(context);
    if (!await confirmer(context, titre: tr('Supprimer cette ligne ?'), message: tr('Cette ligne sera retirée du compte de ce client.'))) return;
    try {
      await etat.api.delete('/api/clients/${c.id}/produits/$i');
      toast(tr('Ligne supprimée.'));
      etat.apresEcriture();
    } on ApiException catch (e) {
      toast(e.message, erreur: true);
    }
  }

  Future<void> _supprimer(Client c) async {
    final etat = AppScope.lire(context);
    if (!await confirmer(context, titre: trf('Supprimer le client "{nom}" ?', {'nom': c.nom}), message: tr('Cette action est irréversible.'))) return;
    try {
      await etat.api.delete('/api/clients/${c.id}');
      toast(tr('Client supprimé.'));
      if (mounted) Navigator.pop(context);
      etat.apresEcriture();
    } on ApiException catch (e) {
      toast(e.message, erreur: true);
    }
  }
}
