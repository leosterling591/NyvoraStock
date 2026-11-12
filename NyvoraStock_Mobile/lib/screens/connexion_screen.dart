import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../core/api.dart';
import '../core/format.dart';
import '../core/i18n.dart';
import '../core/icons.dart';
import '../core/theme.dart';
import '../state/app_state.dart';
import '../widgets/carte_connexion.dart';
import '../widgets/common.dart';
import '../widgets/dialogs.dart';

enum _Vue { connexion, inscription, codeInscription, oubli, codeOubli, attente, internet }

const _delaiEmail = Duration(seconds: 70);

/// Connexion, création de compte et mot de passe oublié (30-authentification.js).
class EcranConnexion extends StatefulWidget {
  const EcranConnexion({super.key});

  @override
  State<EcranConnexion> createState() => _EcranConnexionState();
}

class _EcranConnexionState extends State<EcranConnexion> {
  _Vue _vue = _Vue.connexion;
  _Vue _vueAvantInternet = _Vue.inscription;
  String? _erreur;
  String _messageAttente = '';
  String _motifInternet = '';
  String _identifiantEnAttente = '';
  String _role = 'Opérateur';

  final _id = TextEditingController();
  final _mdp = TextEditingController();
  final _email = TextEditingController();
  final _mdp2 = TextEditingController();
  final _code = TextEditingController();

  @override
  void initState() {
    super.initState();
    _id.text = AppScope.lire(context).reglages.dernierIdentifiant;
  }

  @override
  void dispose() {
    for (final c in [_id, _mdp, _email, _mdp2, _code]) {
      c.dispose();
    }
    super.dispose();
  }

  void _aller(_Vue v, {bool garderSaisie = false}) {
    setState(() {
      _vue = v;
      _erreur = null;
      if (!garderSaisie) {
        _mdp.clear();
        _mdp2.clear();
        _code.clear();
      }
    });
  }

  ApiClient get _api => AppScope.lire(context).api;

  Future<void> _connexion() async {
    if (_id.text.trim().isEmpty || _mdp.text.isEmpty) {
      setState(() => _erreur = tr('Identifiant ou mot de passe incorrect.'));
      return;
    }
    setState(() => _erreur = null);
    try {
      await AppScope.lire(context).connecter(_id.text, _mdp.text);
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() => _erreur = e.statut == 401 ? tr('Identifiant ou mot de passe incorrect.') : e.message);
    }
  }

  String? _verifierMotsDePasse() {
    if (_mdp.text.length < 8) return tr('Le mot de passe doit faire au moins 8 caractères.');
    if (_mdp.text != _mdp2.text) return tr('Les deux mots de passe ne correspondent pas.');
    return null;
  }

  Future<void> _envoyerCode(_Vue depuis) async {
    final inscription = depuis == _Vue.inscription;
    if (_id.text.trim().isEmpty || _email.text.trim().isEmpty || (inscription && _mdp.text.isEmpty)) {
      setState(() => _erreur = tr('Merci de remplir tous les champs.'));
      return;
    }
    if (inscription) {
      final e = _verifierMotsDePasse();
      if (e != null) {
        setState(() => _erreur = e);
        return;
      }
    }
    setState(() => _erreur = null);
    try {
      if (inscription) {
        await _api.post('/api/auth/register/envoyer-code',
            {'username': _id.text.trim(), 'email': _email.text.trim(), 'password': _mdp.text, 'role': _role}, _delaiEmail);
      } else {
        await _api.post('/api/auth/forgot-password/envoyer-code', {'username': _id.text.trim(), 'email': _email.text.trim()}, _delaiEmail);
      }
      _identifiantEnAttente = _id.text.trim();
      _aller(inscription ? _Vue.codeInscription : _Vue.codeOubli, garderSaisie: inscription);
    } on ApiException catch (e) {
      if (!mounted) return;
      if (e.statut == 503) {
        setState(() {
          _vueAvantInternet = depuis;
          _motifInternet = e.message;
          _vue = _Vue.internet;
        });
      } else {
        setState(() => _erreur = e.message);
      }
    }
  }

  Future<void> _confirmerInscription() async {
    if (_code.text.trim().length != 6) {
      setState(() => _erreur = tr('Saisis le code à 6 chiffres reçu par email.'));
      return;
    }
    try {
      final r = await _api.post('/api/auth/register/confirmer', {'username': _identifiantEnAttente, 'code': _code.text.trim()});
      _messageAttente = (r is Map ? r['message'] : null)?.toString() ?? tr("Ta demande d'inscription a été envoyée à un administrateur.");
      _aller(_Vue.attente);
    } on ApiException catch (e) {
      if (mounted) setState(() => _erreur = e.message);
    }
  }

  Future<void> _confirmerOubli() async {
    if (_code.text.trim().length != 6) {
      setState(() => _erreur = tr('Saisis le code à 6 chiffres reçu par email.'));
      return;
    }
    final e = _verifierMotsDePasse();
    if (e != null) {
      setState(() => _erreur = e);
      return;
    }
    try {
      final r = await _api.post('/api/auth/forgot-password/confirmer',
          {'username': _identifiantEnAttente, 'code': _code.text.trim(), 'newPassword': _mdp.text});
      _messageAttente = (r is Map ? r['message'] : null)?.toString() ?? tr('Ta demande a été enregistrée.');
      _aller(_Vue.attente);
    } on ApiException catch (e) {
      if (mounted) setState(() => _erreur = e.message);
    }
  }

  @override
  Widget build(BuildContext context) {
    final etat = AppScope.of(context);
    final retour = _vue == _Vue.connexion ? null : () => _aller(_Vue.connexion);
    return PopScope(
      canPop: _vue == _Vue.connexion,
      onPopInvokedWithResult: (aQuitte, _) {
        if (!aQuitte) _aller(_Vue.connexion);
      },
      child: CarteConnexion(retour: _vue == _Vue.attente ? null : retour, children: [
        ...switch (_vue) {
          _Vue.connexion => _vueConnexion(etat),
          _Vue.inscription => _vueInscription(),
          _Vue.codeInscription => _vueCodeInscription(),
          _Vue.oubli => _vueOubli(),
          _Vue.codeOubli => _vueCodeOubli(),
          _Vue.attente => _vueAttente(),
          _Vue.internet => _vueInternet(),
        },
      ]),
    );
  }

  List<Widget> _vueConnexion(AppState etat) => [
        TitreCarte(tr('Connexion'), sousTitre: tr('Connecte-toi avec ton identifiant NyvoraStock.')),
        if (etat.messageConnexion != null) ...[
          Bandeau(etat.messageConnexion!, ton: Ton.ambre, icone: 'info'),
          const SizedBox(height: 14),
        ],
        AutofillGroup(
          child: Column(children: [
            ChampTexte(label: tr('Identifiant'), controleur: _id, action: TextInputAction.next, autofill: const [AutofillHints.username]),
            ChampTexte(
              label: tr('Mot de passe'),
              controleur: _mdp,
              motDePasse: true,
              action: TextInputAction.done,
              onSubmitted: (_) => _connexion(),
              autofill: const [AutofillHints.password],
            ),
          ]),
        ),
        ErreurChamp(_erreur),
        const SizedBox(height: 4),
        BoutonNy(label: tr('Se connecter'), pleineLargeur: true, onPressed: _connexion),
        const SizedBox(height: 12),
        Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
          _Lien(tr('Mot de passe oublié ?'), () => _aller(_Vue.oubli, garderSaisie: true)),
          _Lien(tr('Créer un compte'), () => _aller(_Vue.inscription, garderSaisie: true)),
        ]),
        const SizedBox(height: 16),
        Divider(color: context.ny.borderSoft),
        const SizedBox(height: 6),
        Row(children: [
          NyIcon(etat.serveurInjoignable ? 'wifiOff' : 'server', taille: 14, couleur: context.ny.muted),
          const SizedBox(width: 6),
          Expanded(
            child: Text('${tr('Serveur')} : ${etat.reglages.adresseServeur}',
                overflow: TextOverflow.ellipsis, style: TextStyle(fontSize: 12, color: context.ny.muted)),
          ),
          _Lien(tr('Changer'), etat.revenirALaConfiguration),
        ]),
      ];

  List<Widget> _vueInscription() => [
        TitreCarte(tr('Créer un compte'),
            sousTitre: tr('Un code de vérification te sera envoyé par email. Ton compte sera créé après validation par un administrateur.')),
        ChampTexte(label: tr('Identifiant'), controleur: _id, action: TextInputAction.next),
        ChampTexte(label: tr('Adresse email'), controleur: _email, clavier: TextInputType.emailAddress, action: TextInputAction.next),
        ListeDeroulante<String>(
          label: tr('Type de compte'),
          valeur: _role,
          elements: [('Opérateur', tr('Opérateur')), ('Administrateur', tr('Administrateur'))],
          onChanged: (v) => setState(() => _role = v ?? 'Opérateur'),
        ),
        ChampTexte(label: tr('Mot de passe'), controleur: _mdp, motDePasse: true, action: TextInputAction.next),
        ChampTexte(
          label: tr('Confirmer le mot de passe'),
          controleur: _mdp2,
          motDePasse: true,
          action: TextInputAction.done,
          onSubmitted: (_) => _envoyerCode(_Vue.inscription),
        ),
        ErreurChamp(_erreur),
        BoutonNy(label: tr('Recevoir le code par email'), pleineLargeur: true, onPressed: () => _envoyerCode(_Vue.inscription)),
      ];

  Widget _champCode(VoidCallback valider) => ChampTexte(
        label: tr('Code de vérification'),
        controleur: _code,
        clavier: TextInputType.number,
        formateurs: [FilteringTextInputFormatter.digitsOnly, LengthLimitingTextInputFormatter(6)],
        autofill: const [AutofillHints.oneTimeCode],
        autofocus: true,
        action: TextInputAction.done,
        onSubmitted: (_) => valider(),
      );

  List<Widget> _vueCodeInscription() => [
        TitreCarte(tr('Vérifie ton email'),
            sousTitre: trf('Un code à 6 chiffres a été envoyé à {email}. Saisis-le ci-dessous (valable 10 minutes).', {'email': _email.text.trim()})),
        _champCode(_confirmerInscription),
        ErreurChamp(_erreur),
        BoutonNy(label: tr('Valider le code'), pleineLargeur: true, onPressed: _confirmerInscription),
      ];

  List<Widget> _vueOubli() => [
        TitreCarte(tr('Mot de passe oublié'),
            sousTitre: tr("Indique ton identifiant et l'adresse email associée à ton compte. Un code de vérification te sera envoyé par email.")),
        ChampTexte(label: tr('Identifiant'), controleur: _id, action: TextInputAction.next),
        ChampTexte(
          label: tr('Adresse email'),
          controleur: _email,
          clavier: TextInputType.emailAddress,
          action: TextInputAction.done,
          onSubmitted: (_) => _envoyerCode(_Vue.oubli),
        ),
        ErreurChamp(_erreur),
        BoutonNy(label: tr('Recevoir le code par email'), pleineLargeur: true, onPressed: () => _envoyerCode(_Vue.oubli)),
      ];

  List<Widget> _vueCodeOubli() => [
        TitreCarte(tr('Vérifie ton email'),
            sousTitre: tr("Si ton identifiant et ton email correspondent à un compte, un code à 6 chiffres vient d'être envoyé par email. Saisis-le et choisis ton nouveau mot de passe (valable 10 minutes).")),
        _champCode(() {}),
        ChampTexte(label: tr('Nouveau mot de passe'), controleur: _mdp, motDePasse: true, action: TextInputAction.next),
        ChampTexte(
          label: tr('Confirmer le nouveau mot de passe'),
          controleur: _mdp2,
          motDePasse: true,
          action: TextInputAction.done,
          onSubmitted: (_) => _confirmerOubli(),
        ),
        ErreurChamp(_erreur),
        BoutonNy(label: tr('Valider'), pleineLargeur: true, onPressed: _confirmerOubli),
      ];

  List<Widget> _vueAttente() => [
        Center(
          child: Container(
            width: 56,
            height: 56,
            alignment: Alignment.center,
            decoration: BoxDecoration(color: context.ny.pillVert, shape: BoxShape.circle),
            child: NyIcon('check', taille: 26, couleur: context.ny.sombre ? Ny.green500 : Ny.green600),
          ),
        ),
        const SizedBox(height: 14),
        Text(tr('Demande envoyée'), textAlign: TextAlign.center, style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w800)),
        const SizedBox(height: 8),
        Text(_messageAttente, textAlign: TextAlign.center, style: TextStyle(color: context.ny.muted, fontSize: 13, height: 1.5)),
        const SizedBox(height: 18),
        BoutonNy(label: tr('Retour à la connexion'), style: StyleBouton.contour, pleineLargeur: true, onPressed: () => _aller(_Vue.connexion)),
      ];

  List<Widget> _vueInternet() => [
        Row(children: [
          NyIcon('wifiOff', taille: 22, couleur: Ny.red600),
          const SizedBox(width: 10),
          Expanded(child: Text(tr('Connexion Internet requise'), style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w800))),
        ]),
        const SizedBox(height: 12),
        Text(_motifInternet, style: TextStyle(color: context.ny.muted, fontSize: 13, height: 1.5)),
        const SizedBox(height: 10),
        Bandeau(tr('Réessayez dès que la connexion est rétablie : le formulaire se rouvrira automatiquement.'), icone: 'info'),
        const SizedBox(height: 10),
        Text('${tr('Dernière vérification')} : ${nowStr().substring(11)}', style: TextStyle(color: context.ny.muted, fontSize: 12)),
        const SizedBox(height: 16),
        BoutonNy(label: tr('Réessayer'), icone: 'refresh', pleineLargeur: true, onPressed: () => _envoyerCode(_vueAvantInternet)),
      ];
}

class _Lien extends StatelessWidget {
  const _Lien(this.texte, this.onTap);
  final String texte;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(4),
        child: Padding(
          padding: const EdgeInsets.symmetric(vertical: 6, horizontal: 2),
          child: Text(texte, style: TextStyle(color: context.ny.lien, fontSize: 13, fontWeight: FontWeight.w600)),
        ),
      );
}
