import 'package:flutter/material.dart';

import '../core/api.dart';
import '../core/i18n.dart';
import '../core/storage.dart';
import '../state/app_state.dart';
import '../widgets/carte_connexion.dart';
import '../widgets/common.dart';
import '../widgets/dialogs.dart';

/// Adresse du Poste Serveur (comme "Adresse du serveur" d'un Poste Client) et nom de ce téléphone.
class EcranConfiguration extends StatefulWidget {
  const EcranConfiguration({super.key});

  @override
  State<EcranConfiguration> createState() => _EcranConfigurationState();
}

class _EcranConfigurationState extends State<EcranConfiguration> {
  late final AppState _etat = AppScope.lire(context);
  late final _adresse = TextEditingController(text: _etat.reglages.adresseServeur);
  late final _nom = TextEditingController(text: _etat.reglages.nomAppareil);
  String? _erreur;

  @override
  void dispose() {
    _adresse.dispose();
    _nom.dispose();
    super.dispose();
  }

  Future<void> _valider() async {
    final adresse = normaliserAdresse(_adresse.text);
    if (adresse.isEmpty) {
      setState(() => _erreur = tr("Saisissez l'adresse du serveur."));
      return;
    }
    setState(() => _erreur = null);
    final ancienne = _etat.reglages.adresseServeur;
    await _etat.enregistrerServeur(adresse, _nom.text.trim().isEmpty ? _etat.reglages.nomAppareil : _nom.text);
    try {
      await _etat.api.get('/api/health', delai: const Duration(seconds: 8));
    } on ApiException catch (e) {
      if (e.reseau) {
        if (ancienne.isNotEmpty && ancienne != adresse) await _etat.reglages.definirAdresseServeur(ancienne);
        setState(() => _erreur = tr("Serveur injoignable : vérifiez l'adresse et que le téléphone est sur le même Wi-Fi que le Poste Serveur."));
        return;
      }
    }
    toast(tr('Le Poste Serveur répond.'));
    await _etat.apresConfigurationServeur();
  }

  @override
  Widget build(BuildContext context) => CarteConnexion(children: [
        TitreCarte(tr('Connexion au serveur'),
            sousTitre: tr('Ce téléphone se connecte au Poste Serveur NyvoraStock de votre réseau (Wi-Fi), exactement comme un Poste Client.')),
        ChampTexte(
          label: tr('Adresse du serveur'),
          controleur: _adresse,
          indice: '192.168.1.10:8000',
          clavier: TextInputType.url,
          aide: tr('Adresse affichée sur le Poste Serveur, dans Gestion des comptes (ex. 192.168.1.10:8000).'),
          action: TextInputAction.next,
        ),
        ChampTexte(label: tr('Nom de cet appareil'), controleur: _nom, action: TextInputAction.done, onSubmitted: (_) => _valider()),
        ErreurChamp(_erreur),
        Bandeau(tr('Le téléphone et le Poste Serveur doivent être connectés au même réseau Wi-Fi.'), icone: 'wifi'),
        const SizedBox(height: 16),
        BoutonNy(label: tr('Tester et continuer'), icone: 'check', pleineLargeur: true, onPressed: _valider),
      ]);
}
