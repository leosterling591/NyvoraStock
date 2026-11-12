import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../core/api.dart';
import '../../core/format.dart';
import '../../core/i18n.dart';
import '../../core/icons.dart';
import '../../core/models.dart';
import '../../core/theme.dart';
import '../../state/app_state.dart';
import '../../widgets/common.dart';
import '../../widgets/dialogs.dart';

const versionApplication = '1.0.0';

/// Paramètres : ce téléphone (tous les utilisateurs) et réglages du Poste Serveur (administrateurs).
class PageParametres extends StatelessWidget {
  const PageParametres({super.key});

  @override
  Widget build(BuildContext context) {
    final etat = AppScope.of(context);
    final ny = context.ny;
    final r = etat.reglages;
    final jours = etat.joursLicenceRestants;
    Widget tuile(String icone, String titre, String description, VoidCallback onTap) => Panel(
          marge: const EdgeInsets.only(bottom: 10),
          padding: EdgeInsets.zero,
          child: InkWell(
            onTap: onTap,
            borderRadius: BorderRadius.circular(Ny.radius),
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Row(children: [
                Container(
                  width: 38,
                  height: 38,
                  alignment: Alignment.center,
                  decoration: BoxDecoration(color: ny.blue100, borderRadius: BorderRadius.circular(9)),
                  child: NyIcon(icone, taille: 19, couleur: Ny.blue500),
                ),
                const SizedBox(width: 14),
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(titre, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14.5)),
                    const SizedBox(height: 3),
                    Text(description, style: TextStyle(fontSize: 12.5, color: ny.muted, height: 1.4)),
                  ]),
                ),
                NyIcon('chev', taille: 15, couleur: ny.muted),
              ]),
            ),
          ),
        );

    return ListView(padding: const EdgeInsets.fromLTRB(16, 18, 16, 30), children: [
      PageEntete(titre: tr('Paramètres'), sousTitre: tr('Configuration de ce téléphone et du magasin.')),
      Panel(
        titre: tr('Apparence'),
        child: SegmentedButton<String>(
          segments: [
            ButtonSegment(value: 'clair', label: Text(tr('Clair')), icon: const NyIcon('sun', taille: 15)),
            ButtonSegment(value: 'sombre', label: Text(tr('Sombre')), icon: const NyIcon('moon', taille: 15)),
            ButtonSegment(value: 'systeme', label: Text(tr('Auto')), icon: const NyIcon('phone', taille: 15)),
          ],
          selected: {r.theme},
          showSelectedIcon: false,
          onSelectionChanged: (s) => etat.changerTheme(s.first),
        ),
      ),
      Panel(
        titre: tr('Langue'),
        child: SegmentedButton<String>(
          segments: const [ButtonSegment(value: 'fr', label: Text('Français')), ButtonSegment(value: 'en', label: Text('English'))],
          selected: {langue.value},
          showSelectedIcon: false,
          onSelectionChanged: (s) => etat.changerLangue(s.first),
        ),
      ),
      Panel(
        titre: tr('Ce téléphone'),
        child: Column(children: [
          KvRow(label: tr('Serveur'), valeur: r.adresseServeur),
          KvRow(label: tr('Nom de cet appareil'), valeur: r.nomAppareil),
          KvRow(label: tr('Empreinte'), valeur: r.empreinte, onTap: () async {
            await Clipboard.setData(ClipboardData(text: r.empreinte));
            toast(tr('Empreinte copiée.'));
          }),
          KvRow(
            label: tr('Licence de ce téléphone'),
            valeur: r.licenceIllimitee ? tr('Licence illimitée') : (jours == null ? '—' : '${tr('Expire le')} ${fmtDateLongue(r.licenceExpiration)}'),
            couleur: jours != null && jours <= 7 ? Ny.amber600 : null,
          ),
          KvRow(label: tr('Version'), valeur: versionApplication, dernier: true),
          const SizedBox(height: 10),
          Row(children: [
            Expanded(
              child: BoutonNy(
                label: tr('Changer de serveur'),
                icone: 'server',
                style: StyleBouton.contour,
                petit: true,
                onPressed: () async {
                  if (!await confirmer(context,
                      titre: tr('Changer de serveur ?'), message: tr('Vous serez déconnecté.'), ton: TonConfirmation.neutre, libelleOk: tr('Continuer'))) {
                    return;
                  }
                  await etat.deconnecter();
                  etat.revenirALaConfiguration();
                },
              ),
            ),
          ]),
        ]),
      ),
      if (etat.estAdmin) ...[
        Padding(
          padding: const EdgeInsets.fromLTRB(4, 8, 4, 10),
          child: Text(tr('POSTE SERVEUR').toUpperCase(), style: TextStyle(fontSize: 11, letterSpacing: .8, fontWeight: FontWeight.w700, color: ny.muted)),
        ),
        tuile('doc', tr('Entreprise & documents'), tr('Nom, coordonnées, taux de TVA et signataire des documents.'),
            () => Navigator.push(context, MaterialPageRoute<void>(builder: (_) => const _EcranEntreprise()))),
        tuile('cpu', tr('Intelligence artificielle'), tr('Analyse de marché, prévisions de réappro. et chatbot assistés par IA.'),
            () => Navigator.push(context, MaterialPageRoute<void>(builder: (_) => const _EcranIA()))),
        tuile('key', tr('Licence'), tr("État de l'activation, date d'expiration et licences des postes."),
            () => Navigator.push(context, MaterialPageRoute<void>(builder: (_) => const _EcranLicenceServeur()))),
      ],
    ]);
  }
}

class _EcranEntreprise extends StatefulWidget {
  const _EcranEntreprise();

  @override
  State<_EcranEntreprise> createState() => _EcranEntrepriseState();
}

class _EcranEntrepriseState extends State<_EcranEntreprise> {
  static const _champsTexte = [
    ('nomEntreprise', "Nom légal de l'entreprise"),
    ('activite', 'Activité / slogan'),
    ('adresse', 'Adresse'),
    ('ville', 'Ville'),
    ('telephone', 'Téléphone'),
    ('email', 'Email'),
    ('rccm', 'RCCM'),
    ('niu', 'NIU'),
    ('signataireNom', 'Nom du signataire'),
    ('signataireFonction', 'Fonction du signataire'),
  ];
  Map<String, dynamic>? _config;
  String? _erreur;
  final _controleurs = <String, TextEditingController>{};
  final _tva = TextEditingController(), _ir = TextEditingController();

  @override
  void initState() {
    super.initState();
    Future.microtask(_charger);
  }

  @override
  void dispose() {
    for (final c in [..._controleurs.values, _tva, _ir]) {
      c.dispose();
    }
    super.dispose();
  }

  Future<void> _charger() async {
    try {
      final r = await AppScope.lire(context).api.get('/api/config/entreprise', delai: const Duration(seconds: 40));
      final c = Map<String, dynamic>.from(r as Map);
      for (final (cle, _) in _champsTexte) {
        _controleurs[cle] = TextEditingController(text: '${c[cle] ?? ''}');
      }
      _tva.text = '${c['tauxTVA'] ?? 0}';
      _ir.text = '${c['tauxIR'] ?? 0}';
      if (mounted) setState(() => _config = c);
    } on ApiException catch (e) {
      if (mounted) setState(() => _erreur = e.message);
    }
  }

  Future<void> _enregistrer() async {
    final etat = AppScope.lire(context);
    final complet = {
      ...?_config,
      for (final e in _controleurs.entries) e.key: e.value.text.trim(),
      'tauxTVA': lireNombre(_tva.text),
      'tauxIR': lireNombre(_ir.text),
    };
    try {
      await etat.api.put('/api/config/entreprise', complet, const Duration(seconds: 40));
      toast(tr('Paramètres enregistrés.'));
      await etat.chargerTout();
      if (mounted) Navigator.pop(context);
    } on ApiException catch (e) {
      toast(e.message, erreur: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final ny = context.ny;
    return Scaffold(
      backgroundColor: ny.bg,
      appBar: AppBar(title: Text(tr('Entreprise & documents'))),
      body: _config == null
          ? (_erreur == null ? const BlocChargement() : Vide(texte: _erreur!, icone: 'wifiOff'))
          : ListView(padding: const EdgeInsets.fromLTRB(16, 16, 16, 30), children: [
              Bandeau(tr("Le logo, l'en-tête PDF, les couleurs et la mise en page se règlent sur le Poste Serveur."), icone: 'info'),
              const SizedBox(height: 14),
              Panel(
                child: Column(children: [
                  for (final (cle, libelle) in _champsTexte) ChampTexte(label: tr(libelle), controleur: _controleurs[cle]!),
                  Row(children: [
                    Expanded(child: ChampNombre(label: tr('Taux TVA (%)'), controleur: _tva, decimal: true)),
                    const SizedBox(width: 12),
                    Expanded(child: ChampNombre(label: tr('Taux IR (%, 0 = masqué)'), controleur: _ir, decimal: true)),
                  ]),
                ]),
              ),
              BoutonNy(label: tr("Enregistrer l'en-tête des documents"), icone: 'check', pleineLargeur: true, onPressed: _enregistrer),
            ]),
    );
  }
}

class _EcranIA extends StatefulWidget {
  const _EcranIA();

  @override
  State<_EcranIA> createState() => _EcranIAState();
}

class _EcranIAState extends State<_EcranIA> {
  Map<String, dynamic>? _r;
  String? _erreur;
  bool _actif = false;
  String _fournisseur = 'gemini';
  final _cle = TextEditingController();
  final _modele = TextEditingController();

  @override
  void initState() {
    super.initState();
    final api = AppScope.lire(context).api;
    Future.microtask(() async {
      try {
        final r = Map<String, dynamic>.from(await api.get('/api/ia/settings') as Map);
        if (!mounted) return;
        setState(() {
          _r = r;
          _actif = r['actif'] == true;
          _fournisseur = '${r['fournisseur'] ?? 'gemini'}';
          _modele.text = '${(_fournisseur == 'anthropic' ? r['modele'] : r['geminiModele']) ?? ''}';
        });
      } on ApiException catch (e) {
        if (mounted) setState(() => _erreur = e.message);
      }
    });
  }

  @override
  void dispose() {
    _cle.dispose();
    _modele.dispose();
    super.dispose();
  }

  Future<void> _enregistrer() async {
    final r = _r!;
    final gemini = _fournisseur == 'gemini';
    try {
      await AppScope.lire(context).api.put('/api/ia/settings', {
        'actif': _actif,
        'fournisseur': _fournisseur,
        'modele': gemini ? r['modele'] : _modele.text.trim(),
        'geminiModele': gemini ? _modele.text.trim() : r['geminiModele'],
        if (_cle.text.trim().isNotEmpty && gemini) 'geminiApiKey': _cle.text.trim(),
        if (_cle.text.trim().isNotEmpty && !gemini) 'apiKey': _cle.text.trim(),
      });
      toast(tr('Paramètres enregistrés.'));
      if (mounted) Navigator.pop(context);
    } on ApiException catch (e) {
      toast(e.message, erreur: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final ny = context.ny;
    final r = _r;
    final cleConfiguree = r != null && (_fournisseur == 'gemini' ? r['geminiApiKeyConfigure'] == true : r['apiKeyConfigure'] == true);
    return Scaffold(
      backgroundColor: ny.bg,
      appBar: AppBar(title: Text(tr('Intelligence artificielle'))),
      body: r == null
          ? (_erreur == null ? const BlocChargement() : Vide(texte: _erreur!, icone: 'wifiOff'))
          : ListView(padding: const EdgeInsets.fromLTRB(16, 16, 16, 30), children: [
              Panel(
                child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  SwitchListTile(
                    contentPadding: EdgeInsets.zero,
                    value: _actif,
                    onChanged: (v) => setState(() => _actif = v),
                    title: Text(tr("Activer l'IA"), style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 14)),
                  ),
                  ListeDeroulante<String>(
                    label: tr('Fournisseur'),
                    valeur: _fournisseur,
                    elements: const [('gemini', 'Google Gemini'), ('anthropic', 'Anthropic Claude')],
                    onChanged: (v) => setState(() {
                      _fournisseur = v ?? 'gemini';
                      _modele.text = '${(_fournisseur == 'anthropic' ? r['modele'] : r['geminiModele']) ?? ''}';
                    }),
                  ),
                  ChampTexte(label: tr('Modèle'), controleur: _modele),
                  ChampTexte(
                    label: tr('Clé API'),
                    controleur: _cle,
                    motDePasse: true,
                    aide: cleConfiguree ? tr('(déjà configuré — laisser vide pour ne pas changer)') : null,
                  ),
                ]),
              ),
              BoutonNy(label: tr('Enregistrer'), icone: 'check', pleineLargeur: true, onPressed: _enregistrer),
            ]),
    );
  }
}

class _EcranLicenceServeur extends StatefulWidget {
  const _EcranLicenceServeur();

  @override
  State<_EcranLicenceServeur> createState() => _EcranLicenceServeurState();
}

class _EcranLicenceServeurState extends State<_EcranLicenceServeur> {
  late final Future<List<dynamic>> _donnees = () {
    final api = AppScope.lire(context).api;
    return Future.wait([api.get('/api/licence/etat'), api.get('/api/licence/postes')]);
  }();

  @override
  Widget build(BuildContext context) {
    final ny = context.ny;
    return Scaffold(
      backgroundColor: ny.bg,
      appBar: AppBar(title: Text(tr('Licence'))),
      body: FutureBuilder<List<dynamic>>(
        future: _donnees,
        builder: (_, s) {
          if (s.connectionState != ConnectionState.done) return const BlocChargement();
          if (s.hasError) return Vide(texte: '${s.error}', icone: 'wifiOff');
          final l = LicenceEtat.fromJson(Map<String, dynamic>.from(s.data![0] as Map));
          final postes = (s.data![1] as List? ?? const []).whereType<Map>().toList();
          final (texte, ton) = l.illimitee
              ? (tr('Licence illimitée'), Ton.vert)
              : l.active
                  ? ('${tr('Active')} — ${l.joursRestants} ${tr('jour(s) restant(s)')}', (l.joursRestants ?? 99) <= 7 ? Ton.ambre : Ton.vert)
                  : l.statut == 'expiree'
                      ? (tr('Expirée'), Ton.rouge)
                      : (tr('Aucune licence active'), Ton.gris);
          return ListView(padding: const EdgeInsets.fromLTRB(16, 16, 16, 30), children: [
            Panel(
              titre: tr('Licence du Poste Serveur'),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Pill(texte, ton: ton),
                const SizedBox(height: 8),
                if (l.dateExpiration != null) Text('${tr('Expire le')} ${fmtDateLongue(l.dateExpiration)}', style: TextStyle(color: ny.muted, fontSize: 12.5)),
                if (l.cleMasquee != null) Text(l.cleMasquee!, style: TextStyle(fontFamily: 'monospace', color: ny.muted, fontSize: 12)),
                const SizedBox(height: 8),
                Text(tr('Le renouvellement se fait sur le Poste Serveur, dans Paramètres > Licence.'), style: TextStyle(color: ny.muted, fontSize: 12)),
              ]),
            ),
            Panel(
              titre: tr('Licences des postes'),
              child: postes.isEmpty
                  ? Vide(texte: tr('Aucun poste client enregistré.'), icone: 'monitor')
                  : Column(children: [
                      for (final p in postes)
                        Padding(
                          padding: const EdgeInsets.symmetric(vertical: 7),
                          child: Row(children: [
                            Container(
                              width: 8,
                              height: 8,
                              margin: const EdgeInsets.only(right: 10),
                              decoration: BoxDecoration(shape: BoxShape.circle, color: p['enLigne'] == true ? Ny.green500 : const Color(0xFF8A96AA)),
                            ),
                            Expanded(
                              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                                Text('${p['nomPoste'] ?? p['empreinte'] ?? ''}', style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13)),
                                Text('${p['empreinte'] ?? ''} · ${p['cleMasquee'] ?? ''}', style: TextStyle(fontFamily: 'monospace', fontSize: 11, color: ny.muted)),
                              ]),
                            ),
                            Pill(
                              p['illimitee'] == true
                                  ? tr('Illimitée')
                                  : p['statut'] == 'active'
                                      ? fmtDateLongue('${p['dateExpiration'] ?? ''}')
                                      : tr('Expirée'),
                              ton: p['statut'] == 'active' ? Ton.vert : Ton.rouge,
                            ),
                          ]),
                        ),
                    ]),
            ),
          ]);
        },
      ),
    );
  }
}
