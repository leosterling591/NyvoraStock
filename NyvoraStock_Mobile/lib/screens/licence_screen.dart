import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../core/api.dart';
import '../core/i18n.dart';
import '../core/icons.dart';
import '../core/theme.dart';
import '../state/app_state.dart';
import '../widgets/common.dart';

const _prefixe = 'NYVR';
const _longueurContenu = 29;

/// Mise en forme de la clé pendant la saisie : NYVR-XXXX-XXXX-...-X (formatterSaisieLicence).
class FormateurCleLicence extends TextInputFormatter {
  @override
  TextEditingValue formatEditUpdate(TextEditingValue ancienne, TextEditingValue nouvelle) {
    var brut = nouvelle.text.toUpperCase().replaceAll(RegExp(r'[^A-Z0-9]'), '');
    while (brut.startsWith(_prefixe)) {
      brut = brut.substring(_prefixe.length);
    }
    if (brut.length > _longueurContenu) brut = brut.substring(0, _longueurContenu);
    if (brut.isEmpty) return const TextEditingValue();
    final groupes = <String>[];
    for (var i = 0; i < brut.length; i += 4) {
      groupes.add(brut.substring(i, i + 4 > brut.length ? brut.length : i + 4));
    }
    final texte = '$_prefixe-${groupes.join('-')}';
    return TextEditingValue(text: texte, selection: TextSelection.collapsed(offset: texte.length));
  }
}

/// Activation de la licence de ce téléphone (une clé par appareil, voir licence.verifier_licence_poste).
class EcranLicence extends StatefulWidget {
  const EcranLicence({super.key});

  @override
  State<EcranLicence> createState() => _EcranLicenceState();
}

class _EcranLicenceState extends State<EcranLicence> {
  final _cle = TextEditingController();
  String? _erreur, _succes;
  bool _exemple = false, _copie = false;

  @override
  void dispose() {
    _cle.dispose();
    super.dispose();
  }

  Future<void> _activer() async {
    final etat = AppScope.lire(context);
    final cle = _cle.text.trim();
    if (cle.replaceAll(RegExp(r'[^A-Z0-9]'), '').length < _prefixe.length + 8) {
      setState(() => _erreur = tr('Cette clé de licence est invalide.'));
      return;
    }
    setState(() => _erreur = _succes = null);
    try {
      await etat.activerLicence(cle);
      if (mounted) setState(() => _succes = tr('Licence activée.'));
    } on ApiException catch (e) {
      if (mounted) setState(() => _erreur = e.message);
    }
  }

  Future<void> _reessayer() async {
    final etat = AppScope.lire(context);
    await etat.apresConfigurationServeur();
  }

  @override
  Widget build(BuildContext context) {
    final etat = AppScope.of(context);
    final ny = context.ny;
    final info = etat.infoLicence ?? const InfoLicence(code: 'LICENCE_POSTE_ABSENTE');
    final serveur = info.licenceServeur;
    final titre = serveur
        ? tr('Licence du Poste Serveur à renouveler')
        : info.expiree
            ? tr('La licence a expiré')
            : tr('Activez la licence de ce téléphone');
    final note = serveur
        ? tr('La licence du Poste Serveur a expiré ou n\'est pas activée : NyvoraStock est suspendu sur tous les ordinateurs du réseau. Le renouvellement se fait sur le Poste Serveur, dans Paramètres > Licence.')
        : (info.message != null && info.code != 'LICENCE_POSTE_ABSENTE')
            ? info.message!
            : tr('Chaque appareil du réseau utilise sa propre clé de licence, avec sa propre durée. Entrez la clé de ce téléphone pour continuer.');
    final noteRouge = serveur || info.code != 'LICENCE_POSTE_ABSENTE';

    return Scaffold(
      backgroundColor: ny.bg,
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 20),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 520),
              child: Container(
                padding: const EdgeInsets.fromLTRB(22, 28, 22, 26),
                decoration: BoxDecoration(
                  color: ny.card,
                  borderRadius: BorderRadius.circular(10),
                  border: Border.all(color: ny.border),
                  boxShadow: const [BoxShadow(color: Color(0x38000000), blurRadius: 65, offset: Offset(0, 25))],
                ),
                child: Column(mainAxisSize: MainAxisSize.min, children: [
                  Row(mainAxisAlignment: MainAxisAlignment.center, children: [
                    NyLogo(largeur: 24, surFondSombre: ny.sombre),
                    const SizedBox(width: 9),
                    Text('NyvoraStock', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w600, color: ny.text)),
                  ]),
                  const SizedBox(height: 24),
                  Text(titre, textAlign: TextAlign.center, style: const TextStyle(fontSize: 23, fontWeight: FontWeight.w400, height: 1.25)),
                  const SizedBox(height: 8),
                  Text(note,
                      textAlign: TextAlign.center,
                      style: TextStyle(
                          fontSize: 12.5,
                          height: 1.5,
                          color: noteRouge ? Ny.red600 : ny.muted,
                          fontWeight: noteRouge ? FontWeight.w600 : FontWeight.w400)),
                  const SizedBox(height: 22),
                  const _Illustration(),
                  const SizedBox(height: 22),
                  if (!serveur) ...[
                    Text(tr('Clé de licence NyvoraStock :'), style: TextStyle(fontSize: 12.5, color: ny.muted)),
                    const SizedBox(height: 9),
                    TextField(
                      controller: _cle,
                      textAlign: TextAlign.center,
                      autocorrect: false,
                      enableSuggestions: false,
                      textCapitalization: TextCapitalization.characters,
                      inputFormatters: [FormateurCleLicence()],
                      onSubmitted: (_) => _activer(),
                      style: const TextStyle(fontFamily: 'monospace', fontSize: 13, letterSpacing: .9),
                      decoration: const InputDecoration(hintText: 'NYVR-XXXX-XXXX-XXXX-XXXX-XXXX-XXXX-XXXX-X'),
                    ),
                    if (_erreur != null) ...[
                      const SizedBox(height: 10),
                      Text(_erreur!, textAlign: TextAlign.center, style: const TextStyle(color: Ny.red600, fontSize: 12.5, height: 1.4)),
                    ],
                    if (_succes != null) ...[
                      const SizedBox(height: 10),
                      Text(_succes!, textAlign: TextAlign.center, style: TextStyle(color: ny.sombre ? Ny.green500 : Ny.green600, fontSize: 12.5, fontWeight: FontWeight.w600)),
                    ],
                    const SizedBox(height: 20),
                    SizedBox(width: 180, child: BoutonNy(label: tr('Activer'), onPressed: _activer, pleineLargeur: true)),
                    const SizedBox(height: 20),
                    TextButton(onPressed: () => setState(() => _exemple = !_exemple), child: Text(tr('Voir un exemple de clé'))),
                    if (_exemple)
                      Text('${tr('Exemple')} : NYVR-8K2M-P9QT-3XZR-Q7WT-2MXP-9ZKQ-R5TN-A',
                          textAlign: TextAlign.center,
                          style: TextStyle(fontFamily: 'monospace', fontSize: 12, color: ny.muted, letterSpacing: .6)),
                    const SizedBox(height: 14),
                    _BlocEmpreinte(
                      empreinte: etat.reglages.empreinte,
                      copie: _copie,
                      onCopie: () async {
                        await Clipboard.setData(ClipboardData(text: etat.reglages.empreinte));
                        setState(() => _copie = true);
                        await Future<void>.delayed(const Duration(milliseconds: 1600));
                        if (mounted) setState(() => _copie = false);
                      },
                    ),
                  ] else
                    SizedBox(width: 180, child: BoutonNy(label: tr('Réessayer'), icone: 'refresh', onPressed: _reessayer, pleineLargeur: true)),
                  const SizedBox(height: 16),
                  TextButton.icon(
                    onPressed: etat.revenirALaConfiguration,
                    icon: NyIcon('server', taille: 15, couleur: ny.lien),
                    label: Text('${tr('Changer de serveur')} (${etat.reglages.adresseServeur})'),
                  ),
                ]),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _BlocEmpreinte extends StatelessWidget {
  const _BlocEmpreinte({required this.empreinte, required this.copie, required this.onCopie});
  final String empreinte;
  final bool copie;
  final VoidCallback onCopie;

  @override
  Widget build(BuildContext context) {
    final ny = context.ny;
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
      decoration: BoxDecoration(
        color: ny.tintGray,
        borderRadius: BorderRadius.circular(7),
        border: Border.all(color: ny.border),
      ),
      child: Column(children: [
        Text(tr('Pas encore de clé pour ce téléphone ? Envoyez son empreinte à votre fournisseur :'),
            textAlign: TextAlign.center, style: TextStyle(fontSize: 11.5, color: ny.muted, height: 1.4)),
        const SizedBox(height: 6),
        Wrap(crossAxisAlignment: WrapCrossAlignment.center, alignment: WrapAlignment.center, spacing: 10, children: [
          SelectableText(empreinte,
              style: TextStyle(fontFamily: 'monospace', fontSize: 15, fontWeight: FontWeight.w700, letterSpacing: 1.4, color: ny.text)),
          TextButton(onPressed: onCopie, child: Text(copie ? tr('Copié !') : tr('Copier'))),
        ]),
      ]),
    );
  }
}

class _Illustration extends StatelessWidget {
  const _Illustration();

  @override
  Widget build(BuildContext context) {
    final ny = context.ny;
    return SizedBox(
      width: 150,
      height: 96,
      child: Stack(alignment: Alignment.center, children: [
        Container(
          width: 120,
          height: 80,
          decoration: BoxDecoration(color: ny.tintBlue, borderRadius: BorderRadius.circular(14), border: Border.all(color: ny.border)),
        ),
        Positioned(left: 30, child: NyIcon('lock', taille: 46, couleur: ny.lien)),
        Positioned(
          right: 22,
          bottom: 10,
          child: Container(
            padding: const EdgeInsets.all(7),
            decoration: const BoxDecoration(color: Ny.teal, shape: BoxShape.circle),
            child: const NyIcon('key', taille: 22, couleur: Colors.white),
          ),
        ),
      ]),
    );
  }
}
