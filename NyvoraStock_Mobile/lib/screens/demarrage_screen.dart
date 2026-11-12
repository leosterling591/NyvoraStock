import 'dart:ui' show lerpDouble;

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../core/i18n.dart';
import '../core/theme.dart';
import '../widgets/common.dart';
import '../widgets/fond.dart';

// Logo de l'écran de lancement Android (res/drawable/splash_logo.xml) : 1,25 dp par unité du tracé 120 x 100,
// chevrons centrés à l'écran. La première image Flutter repart exactement de là, sans saut visible.
const _largeurLogoLancement = 150.0;
const _largeurLogoFinale = 104.0;
const _remonteeLogo = 97.0;

/// Écran de démarrage : prend le relais du logo de lancement, puis dévoile le nom, l'accroche
/// et la progression le temps que l'application se prépare (sans spinner, comme le poste).
class EcranDemarrage extends StatefulWidget {
  const EcranDemarrage({super.key, required this.duree});
  final Duration duree;

  @override
  State<EcranDemarrage> createState() => _EcranDemarrageState();
}

class _EcranDemarrageState extends State<EcranDemarrage> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(vsync: this, duration: widget.duree)..forward();
  late final _intro = CurvedAnimation(parent: _c, curve: const Interval(0, .55, curve: Curves.easeInOutCubic));
  late final _textes = CurvedAnimation(parent: _c, curve: const Interval(.3, .8, curve: Curves.easeOut));
  late final _progression = CurvedAnimation(parent: _c, curve: const Interval(.35, 1, curve: Curves.easeInOut));

  @override
  void dispose() {
    _intro.dispose();
    _textes.dispose();
    _progression.dispose();
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final ecran = MediaQuery.sizeOf(context);
    final basSysteme = MediaQuery.paddingOf(context).bottom;
    // Le logo natif est centré sur tout l'écran : avant Android 15, la barre de navigation n'est pas dans la vue Flutter.
    final affichage = View.of(context).display;
    final hauteurAffichage = affichage.size.height / affichage.devicePixelRatio;
    final ecart = hauteurAffichage - ecran.height;
    final centre = ecart > 0 && ecart <= 64 ? hauteurAffichage / 2 : ecran.height / 2;
    final hauteurFinale = _largeurLogoFinale * 100 / 120;
    final hautTextes = centre - _remonteeLogo + hauteurFinale / 2 + 22;
    final textes = Column(mainAxisSize: MainAxisSize.min, children: [
      const NomMarque(taille: 36),
      const SizedBox(height: 4),
      const Text('SMART INVENTORY', style: TextStyle(fontSize: 12.5, fontWeight: FontWeight.w700, letterSpacing: 3.6, color: Ny.tealClair)),
      const SizedBox(height: 18),
      // Largeur limitée : l'accroche se coupe en deux lignes équilibrées plutôt qu'un mot seul en dessous.
      ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 270),
        child: Text(
          enAnglais ? 'NyvoraStock, to manage your stock every day' : 'NyvoraStock, pour gérer votre stock au quotidien',
          textAlign: TextAlign.center,
          style: const TextStyle(color: Color(0xFFBBD7F2), fontSize: 15.5, fontWeight: FontWeight.w500, height: 1.35),
        ),
      ),
      const SizedBox(height: 28),
      SizedBox(
        width: 220,
        height: 5,
        child: ClipRRect(
          borderRadius: BorderRadius.circular(5),
          child: Stack(fit: StackFit.expand, children: [
            ColoredBox(color: Colors.white.withValues(alpha: .14)),
            AnimatedBuilder(
              animation: _progression,
              builder: (_, _) => FractionallySizedBox(
                alignment: Alignment.centerLeft,
                widthFactor: _progression.value,
                child: const DecoratedBox(decoration: BoxDecoration(gradient: LinearGradient(colors: [Ny.blue400, Ny.blue500]))),
              ),
            ),
          ]),
        ),
      ),
    ]);

    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: SystemUiOverlayStyle.light.copyWith(statusBarColor: Colors.transparent, systemNavigationBarColor: Ny.navy900),
      child: Material(
        color: Ny.navy900,
        child: Stack(fit: StackFit.expand, children: [
          FadeTransition(opacity: _intro, child: const FondMarine(child: SizedBox.expand())),
          AnimatedBuilder(
            animation: _intro,
            builder: (_, _) {
              final t = _intro.value;
              final largeur = lerpDouble(_largeurLogoLancement, _largeurLogoFinale, t)!;
              final hauteur = largeur * 100 / 120;
              // Les chevrons sont 4 unités au-dessus du centre du tracé : 5 dp de décalage au départ.
              final centreLogo = lerpDouble(centre + 5, centre - _remonteeLogo, t)!;
              return Positioned(
                left: 0,
                right: 0,
                top: centreLogo - hauteur / 2,
                child: Center(child: NyLogo(largeur: largeur, ombre: t)),
              );
            },
          ),
          AnimatedBuilder(
            animation: _textes,
            builder: (_, enfant) => Positioned(
              left: 28,
              right: 28,
              top: hautTextes + 14 * (1 - _textes.value),
              child: Opacity(opacity: _textes.value, child: enfant),
            ),
            child: textes,
          ),
          Positioned(
            left: 0,
            right: 0,
            bottom: 22 + basSysteme,
            child: FadeTransition(
              opacity: _textes,
              child: Text('NyvoraStock — v1.0',
                  textAlign: TextAlign.center,
                  style: TextStyle(color: Colors.white.withValues(alpha: .35), fontSize: 11.5, letterSpacing: .4)),
            ),
          ),
        ]),
      ),
    );
  }
}

