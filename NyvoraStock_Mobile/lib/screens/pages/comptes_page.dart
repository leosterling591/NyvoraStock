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

const _roles = ['Opérateur', 'Administrateur'];

/// Gestion des comptes (Administrateur) : demandes, synchronisations hors-ligne, comptes et postes connectés.
class PageComptes extends StatefulWidget {
  const PageComptes({super.key});

  @override
  State<PageComptes> createState() => _PageComptesState();
}

class _PageComptesState extends State<PageComptes> {
  List<Compte>? _comptes;
  List<Demande> _demandes = [];
  List<Map<String, dynamic>> _validations = [];
  Map<String, dynamic>? _postes;
  String? _erreur;
  String _q = '';
  int _versionVue = -1;
  Timer? _minuteriePostes;

  @override
  void initState() {
    super.initState();
    _minuteriePostes = Timer.periodic(const Duration(seconds: 5), (_) => _chargerPostes());
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    final v = AppScope.of(context).versionDonnees;
    if (v != _versionVue) {
      _versionVue = v;
      Future.microtask(_charger);
    }
  }

  @override
  void dispose() {
    _minuteriePostes?.cancel();
    super.dispose();
  }

  Future<void> _charger() async {
    final api = AppScope.lire(context).api;
    try {
      final r = await Future.wait([
        api.get('/api/comptes'),
        api.get('/api/demandes'),
        api.get('/api/horsligne/demandes-validation').catchError((_) => <dynamic>[]),
      ]);
      if (!mounted) return;
      List<Map<String, dynamic>> maps(Object? v) => v is List ? v.whereType<Map>().map((m) => Map<String, dynamic>.from(m)).toList() : [];
      setState(() {
        _comptes = maps(r[0]).map(Compte.fromJson).toList();
        _demandes = maps(r[1]).map(Demande.fromJson).toList();
        _validations = maps(r[2]);
        _erreur = null;
      });
      await _chargerPostes();
    } on ApiException catch (e) {
      if (mounted) setState(() => _erreur = e.message);
    }
  }

  Future<void> _chargerPostes() async {
    if (!mounted) return;
    try {
      final r = await AppScope.lire(context).api.get('/api/postes');
      if (mounted && r is Map) setState(() => _postes = Map<String, dynamic>.from(r));
    } catch (_) {}
  }

  Future<void> _appel(Future<dynamic> Function() f, String succes) async {
    try {
      await f();
      toast(succes);
      await _charger();
    } on ApiException catch (e) {
      toast(e.message, erreur: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final etat = AppScope.of(context);
    final ny = context.ny;
    final comptes = _comptes;
    final enAttente = _demandes.where((d) => d.enAttente).toList();
    final traitees = _demandes.where((d) => !d.enAttente).toList().reversed.take(10).toList();
    return Scaffold(
      backgroundColor: Colors.transparent,
      floatingActionButton: FloatingActionButton.extended(
        heroTag: 'nouveau-compte',
        onPressed: () => _formulaire(null),
        backgroundColor: Ny.blue600,
        foregroundColor: Colors.white,
        icon: const NyIcon('plus', taille: 18, couleur: Colors.white),
        label: Text(tr('Nouveau compte'), style: const TextStyle(fontWeight: FontWeight.w700)),
      ),
      body: RefreshIndicator(
        onRefresh: _charger,
        child: ListView(padding: const EdgeInsets.fromLTRB(16, 18, 16, 96), children: [
          PageEntete(
            titre: tr('Gestion des comptes'),
            sousTitre: comptes == null
                ? null
                : (enAnglais ? '${comptes.length} user(s) with access to the application.' : '${comptes.length} utilisateur(s) ayant accès à l\'application.'),
          ),
          if (comptes == null)
            _erreur == null ? const BlocChargement() : Vide(texte: _erreur!, icone: 'wifiOff')
          else ...[
            Panel(
              titre: '${tr('Demandes en attente')}${enAttente.isEmpty ? '' : ' (${enAttente.length})'}',
              couleurPoint: enAttente.isEmpty ? Ny.blue500 : Ny.amber600,
              child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                Text(tr("Inscriptions et changements de mot de passe qui attendent ton accord. Rien ne prend effet tant que tu n'as pas approuvé."),
                    style: TextStyle(color: ny.muted, fontSize: 12.5, height: 1.4)),
                const SizedBox(height: 8),
                if (enAttente.isEmpty) Vide(texte: tr('Aucune demande en attente.'), icone: 'check'),
                for (final d in enAttente) _demande(d, ny),
              ]),
            ),
            if (_validations.isNotEmpty)
              Panel(
                titre: '${tr('Synchronisations hors-ligne à valider')} (${_validations.length})',
                couleurPoint: Ny.amber600,
                child: Column(children: [for (final v in _validations) _validation(v, ny)]),
              ),
            Panel(
              titre: tr('Comptes'),
              child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                ChampRecherche(indice: tr('Rechercher un utilisateur...'), onChanged: (v) => setState(() => _q = v)),
                const SizedBox(height: 6),
                for (final u in filtrer(comptes, _q, (u) => [u.username, u.email, u.role])) _compte(u, etat, ny),
              ]),
            ),
            if (traitees.isNotEmpty)
              Panel(
                titre: tr('Demandes traitées récemment'),
                couleurPoint: const Color(0xFF8A96AA),
                child: Column(children: [
                  for (final d in traitees)
                    Padding(
                      padding: const EdgeInsets.symmetric(vertical: 6),
                      child: Row(children: [
                        Expanded(
                          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                            Text(d.username, style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13)),
                            Text('${tr(d.inscription ? 'Création de compte' : 'Changement de mot de passe')} · ${d.dateTraitement} · ${d.traitePar}',
                                style: TextStyle(color: ny.muted, fontSize: 11.5)),
                          ]),
                        ),
                        Pill(tr(d.statut == 'APPROUVEE' ? 'Approuvée' : 'Rejetée'), ton: d.statut == 'APPROUVEE' ? Ton.vert : Ton.rouge),
                      ]),
                    ),
                ]),
              ),
            _panneauPostes(ny),
          ],
        ]),
      ),
    );
  }

  Widget _demande(Demande d, NyPalette ny) {
    final api = AppScope.lire(context).api;
    return Container(
      margin: const EdgeInsets.only(top: 8),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(color: ny.tintPanel, borderRadius: BorderRadius.circular(10), border: Border.all(color: ny.border)),
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Row(children: [
          Pill(tr(d.inscription ? 'Création de compte' : 'Changement de mot de passe'), ton: d.inscription ? Ton.bleu : Ton.gris),
          const SizedBox(width: 8),
          if (d.inscription) Pill(tr(d.role)),
        ]),
        const SizedBox(height: 8),
        Text(d.username, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14)),
        Text('${d.email.isEmpty ? '—' : d.email} · ${d.dateCreation}', style: TextStyle(color: ny.muted, fontSize: 12)),
        const SizedBox(height: 10),
        Row(children: [
          Expanded(
            child: BoutonNy(
              label: tr('Approuver'),
              icone: 'check',
              style: StyleBouton.vert,
              petit: true,
              onPressed: () async {
                if (d.inscription && d.role == 'Administrateur') {
                  final ok = await confirmer(context,
                      titre: tr('Approuver un compte Administrateur ?'),
                      message: tr('Ce compte aura accès à toutes les fonctions, y compris la gestion des comptes.'),
                      ton: TonConfirmation.avertissement,
                      libelleOk: tr('Approuver'));
                  if (!ok) return;
                }
                await _appel(() => api.post('/api/demandes/${d.id}/approuver'), tr('Demande approuvée.'));
              },
            ),
          ),
          const SizedBox(width: 8),
          Expanded(
            child: BoutonNy(
              label: tr('Rejeter'),
              style: StyleBouton.contour,
              petit: true,
              onPressed: () async {
                final motif = await demanderTexte(context, titre: tr('Rejeter la demande'), label: tr('Motif (facultatif)'), ok: tr('Rejeter'));
                if (motif == null) return;
                await _appel(() => api.post('/api/demandes/${d.id}/rejeter', {'motif': motif}), tr('Demande rejetée.'));
              },
            ),
          ),
        ]),
      ]),
    );
  }

  Widget _validation(Map<String, dynamic> v, NyPalette ny) {
    final api = AppScope.lire(context).api;
    final id = v['pk'] ?? v['id'];
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 8),
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Text('${v['poste'] ?? ''}', style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13.5)),
        Text('${v['nbOperations'] ?? 0} ${tr('modification(s)')} · ${v['utilisateur'] ?? ''} · ${v['dateCreation'] ?? v['date'] ?? ''}',
            style: TextStyle(color: ny.muted, fontSize: 12)),
        if ('${v['resume'] ?? ''}'.isNotEmpty) Text('${v['resume']}', style: const TextStyle(fontSize: 12.5, height: 1.4)),
        const SizedBox(height: 8),
        Row(children: [
          Expanded(
            child: BoutonNy(
              label: tr('Accepter'),
              style: StyleBouton.vert,
              petit: true,
              onPressed: () => _appel(() => api.post('/api/horsligne/demandes-validation/$id/accepter'), tr('Modifications acceptées.')),
            ),
          ),
          const SizedBox(width: 8),
          Expanded(
            child: BoutonNy(
              label: tr('Rejeter'),
              style: StyleBouton.contour,
              petit: true,
              onPressed: () async {
                if (!await confirmer(context, titre: tr('Rejeter ces modifications ?'), message: tr('Elles ne seront jamais appliquées au Poste Serveur.'))) return;
                await _appel(() => api.post('/api/horsligne/demandes-validation/$id/rejeter'), tr('Modifications rejetées.'));
              },
            ),
          ),
        ]),
      ]),
    );
  }

  Widget _compte(Compte u, AppState etat, NyPalette ny) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 6),
        child: Row(children: [
          Avatar(u.username, taille: 36, couleur: u.role == 'Administrateur' ? Ny.blue600 : const Color(0xFF8A96AA)),
          const SizedBox(width: 10),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Row(children: [
                Flexible(child: Text(u.username, overflow: TextOverflow.ellipsis, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13.5))),
                if (u.username == etat.utilisateur) ...[const SizedBox(width: 6), Pill(tr('vous'), ton: Ton.vert)],
              ]),
              Text('${u.email.isEmpty ? '—' : u.email} · ${u.dateCreation}', overflow: TextOverflow.ellipsis, style: TextStyle(color: ny.muted, fontSize: 11.5)),
            ]),
          ),
          Pill(tr(u.role), ton: u.role == 'Administrateur' ? Ton.bleu : Ton.gris),
          BoutonIcone('edit', onPressed: () => _formulaire(u)),
          BoutonIcone('trash', onPressed: u.username == etat.utilisateur ? null : () => _supprimer(u)),
        ]),
      );

  Future<void> _supprimer(Compte u) async {
    if (!await confirmer(context, titre: trf('Supprimer le compte "{nom}" ?', {'nom': u.username}), message: tr('Cette action est irréversible.'))) return;
    if (!mounted) return;
    await _appel(() => AppScope.lire(context).api.delete('/api/comptes/${u.id}'), tr('Compte supprimé.'));
  }

  Future<void> _formulaire(Compte? u) {
    final api = AppScope.lire(context).api;
    final nom = TextEditingController(text: u?.username ?? '');
    final mdp = TextEditingController();
    final email = TextEditingController(text: u?.email ?? '');
    var role = u?.role ?? 'Opérateur';
    String? erreur;
    return ouvrirFeuille<void>(
      context,
      titre: tr(u == null ? 'Nouveau compte' : 'Modifier le compte'),
      sousTitre: u?.username,
      contenu: (c) => StatefulBuilder(
        builder: (c, majEtat) => Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          if (u == null) ChampTexte(label: tr('Identifiant'), controleur: nom),
          ChampTexte(
            label: tr(u == null ? 'Mot de passe' : 'Nouveau mot de passe'),
            controleur: mdp,
            motDePasse: true,
            aide: u == null ? tr('Au moins 8 caractères.') : tr('Laisser vide pour ne pas changer.'),
          ),
          ChampTexte(label: tr('Email'), controleur: email, clavier: TextInputType.emailAddress),
          ListeDeroulante<String>(
            label: tr('Rôle'),
            valeur: role,
            elements: [for (final r in _roles) (r, tr(r))],
            onChanged: (v) => majEtat(() => role = v ?? 'Opérateur'),
          ),
          ErreurChamp(erreur),
          ActionsFormulaire(
            libelle: tr(u == null ? 'Créer le compte' : 'Enregistrer'),
            onValider: () async {
              if (u == null && (nom.text.trim().length < 3 || mdp.text.length < 8)) {
                majEtat(() => erreur = tr("L'identifiant (3 caractères min.) et le mot de passe (8 caractères min.) sont requis."));
                return;
              }
              try {
                if (u == null) {
                  await api.post('/api/comptes', {'username': nom.text.trim(), 'password': mdp.text, 'role': role, 'email': email.text.trim()});
                } else {
                  await api.put('/api/comptes/${u.id}', {
                    if (mdp.text.isNotEmpty) 'password': mdp.text,
                    'role': role,
                    'email': email.text.trim(),
                  });
                }
                if (c.mounted) Navigator.pop(c);
                toast(tr(u == null ? 'Compte créé.' : 'Compte mis à jour.'));
                await _charger();
              } on ApiException catch (e) {
                majEtat(() => erreur = e.message);
              }
            },
          ),
        ]),
      ),
    );
  }

  Widget _panneauPostes(NyPalette ny) {
    final p = _postes;
    final postes = (p?['postes'] as List? ?? const []).whereType<Map>().toList();
    final enLigne = postes.where((x) => x['enLigne'] == true).length;
    final serveur = p?['serveur'] is Map ? p!['serveur'] as Map : null;
    return Panel(
      titre: tr('Postes connectés au serveur'),
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Text(
          enAnglais
              ? '$enLigne device(s) online, ${postes.length - enLigne} offline. Refreshed every 5 seconds.'
              : '$enLigne poste(s) en ligne, ${postes.length - enLigne} hors ligne. Mise à jour toutes les 5 secondes.',
          style: TextStyle(color: ny.muted, fontSize: 12.5),
        ),
        if (serveur != null) ...[
          const SizedBox(height: 6),
          Text('${tr('Adresse du serveur à saisir sur les postes clients')} : ${serveur['adresse'] ?? ''}',
              style: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w600)),
        ],
        const SizedBox(height: 8),
        if (p == null) const BlocChargement(),
        for (final x in postes)
          Container(
            margin: const EdgeInsets.only(top: 8),
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              color: x['estVous'] == true ? ny.tintBlue : ny.tintPanel,
              borderRadius: BorderRadius.circular(10),
              border: Border.all(color: x['estVous'] == true ? Ny.blue400 : ny.border),
            ),
            child: Row(children: [
              NyIcon(x['type'] == 'serveur' ? 'server' : (x['type'] == 'navigateur' ? 'globe' : 'monitor'), taille: 24, couleur: ny.muted),
              const SizedBox(width: 12),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Row(children: [
                    Flexible(
                      child: Text('${x['nom'] ?? x['navigateur'] ?? x['type']}',
                          overflow: TextOverflow.ellipsis, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13.5)),
                    ),
                    if (x['estVous'] == true) ...[const SizedBox(width: 6), Pill(tr('Vous'), ton: Ton.bleu)],
                  ]),
                  Text(
                    [
                      '${x['ip'] ?? ''}',
                      ...((x['utilisateurs'] as List? ?? const []).whereType<Map>().map((u) => '${u['username']}')),
                    ].where((s) => s.isNotEmpty).join(' · '),
                    style: TextStyle(color: ny.muted, fontSize: 11.5),
                  ),
                ]),
              ),
              Pill(
                x['type'] == 'serveur' ? tr('Serveur') : (x['enLigne'] == true ? tr('En ligne') : tr('Hors ligne')),
                ton: x['enLigne'] == true ? Ton.vert : Ton.gris,
              ),
            ]),
          ),
      ]),
    );
  }
}
