import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';

import 'core/i18n.dart';
import 'core/theme.dart';
import 'screens/configuration_screen.dart';
import 'screens/connexion_screen.dart';
import 'screens/demarrage_screen.dart';
import 'screens/licence_screen.dart';
import 'screens/shell.dart';
import 'state/app_state.dart';
import 'widgets/dialogs.dart';

// Durée minimale de l'écran de démarrage : le temps de son animation, jamais celui du réseau.
const _dureeDemarrage = Duration(milliseconds: 1200);

final _themeClair = construireTheme(sombre: false);
final _themeSombre = construireTheme(sombre: true);

class NyvoraApp extends StatefulWidget {
  const NyvoraApp({super.key, required this.etat});
  final AppState etat;

  @override
  State<NyvoraApp> createState() => _NyvoraAppState();
}

class _NyvoraAppState extends State<NyvoraApp> {
  bool _demarrageVisible = true;

  @override
  void initState() {
    super.initState();
    Future.wait([widget.etat.demarrer(), Future<void>.delayed(_dureeDemarrage)]).whenComplete(() {
      if (mounted) setState(() => _demarrageVisible = false);
    });
  }

  @override
  Widget build(BuildContext context) => AppScope(
        etat: widget.etat,
        child: ValueListenableBuilder<String>(
          valueListenable: langue,
          builder: (_, code, _) => ListenableBuilder(
            listenable: widget.etat,
            builder: (_, _) {
              final theme = widget.etat.reglages.theme;
              return MaterialApp(
                title: 'NyvoraStock',
                debugShowCheckedModeBanner: false,
                scaffoldMessengerKey: cleMessager,
                theme: _themeClair,
                darkTheme: _themeSombre,
                themeMode: switch (theme) {
                  'sombre' => ThemeMode.dark,
                  'systeme' => ThemeMode.system,
                  _ => ThemeMode.light,
                },
                locale: Locale(code),
                supportedLocales: const [Locale('fr'), Locale('en')],
                localizationsDelegates: GlobalMaterialLocalizations.delegates,
                home: _Racine(demarrage: _demarrageVisible),
              );
            },
          ),
        ),
      );
}

class _Racine extends StatelessWidget {
  const _Racine({required this.demarrage});
  final bool demarrage;

  @override
  Widget build(BuildContext context) {
    final etat = AppScope.of(context);
    final Widget ecran = demarrage || etat.phase == Phase.demarrage
        ? const EcranDemarrage(key: ValueKey('demarrage'), duree: _dureeDemarrage)
        : switch (etat.phase) {
            Phase.configuration => const EcranConfiguration(key: ValueKey('configuration')),
            Phase.licence => const EcranLicence(key: ValueKey('licence')),
            Phase.connexion => const EcranConnexion(key: ValueKey('connexion')),
            _ => const Coquille(key: ValueKey('application')),
          };
    return AnimatedSwitcher(duration: const Duration(milliseconds: 350), child: ecran);
  }
}
