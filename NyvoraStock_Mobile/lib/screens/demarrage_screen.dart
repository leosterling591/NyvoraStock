import 'dart:async';

import 'package:flutter/material.dart';

import '../core/i18n.dart';
import '../core/theme.dart';
import '../widgets/common.dart';
import '../widgets/fond.dart';

const _accroches = [
  'NyvoraStock, pour gérer votre stock au quotidien',
  'Suivez vos ventes et vos achats en temps réel',
  "Recevez une alerte dès qu'un produit vient à manquer",
  'Vos données restent en sécurité, stockées en local',
  'Des rapports clairs pour piloter votre activité',
  'Recherche instantanée sur tous vos produits',
];

const _accrochesEn = [
  'NyvoraStock, to manage your stock every day',
  'Track your sales and purchases in real time',
  'Get an alert as soon as a product runs low',
  'Your data stays safe, stored locally',
  'Clear reports to steer your business',
  'Instant search across all your products',
];

/// Écran de démarrage : logo, accroches et barre de progression (sans spinner, comme le poste).
class EcranDemarrage extends StatefulWidget {
  const EcranDemarrage({super.key, required this.duree});
  final Duration duree;

  @override
  State<EcranDemarrage> createState() => _EcranDemarrageState();
}

class _EcranDemarrageState extends State<EcranDemarrage> with TickerProviderStateMixin {
  late final AnimationController _progression = AnimationController(vsync: this, duration: widget.duree)..forward();
  late final AnimationController _pulsation =
      AnimationController(vsync: this, duration: const Duration(milliseconds: 1300))..repeat(reverse: true);
  late final Timer _rotation;
  int _i = 0;

  @override
  void initState() {
    super.initState();
    _rotation = Timer.periodic(const Duration(milliseconds: 1600), (_) => setState(() => _i = (_i + 1) % _accroches.length));
  }

  @override
  void dispose() {
    _rotation.cancel();
    _progression.dispose();
    _pulsation.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final accroches = enAnglais ? _accrochesEn : _accroches;
    return Scaffold(
      backgroundColor: Ny.navy900,
      body: FondMarine(
        child: SafeArea(
          child: Stack(children: [
            Center(
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: 28),
                child: Column(mainAxisSize: MainAxisSize.min, children: [
                  ScaleTransition(
                    scale: Tween(begin: 1.0, end: 1.045).animate(CurvedAnimation(parent: _pulsation, curve: Curves.easeInOut)),
                    child: const DecoratedBox(
                      decoration: BoxDecoration(boxShadow: [BoxShadow(color: Color(0x59000000), blurRadius: 30, offset: Offset(0, 14))]),
                      child: NyLogo(largeur: 104, chevronMilieu: Ny.logoMarine),
                    ),
                  ),
                  const SizedBox(height: 22),
                  const NomMarque(taille: 38),
                  const SizedBox(height: 4),
                  const Text('SMART INVENTORY',
                      style: TextStyle(fontSize: 12.5, fontWeight: FontWeight.w700, letterSpacing: 3.6, color: Ny.tealClair)),
                  const SizedBox(height: 18),
                  SizedBox(
                    height: 48,
                    child: AnimatedSwitcher(
                      duration: const Duration(milliseconds: 350),
                      transitionBuilder: (c, a) => FadeTransition(
                        opacity: a,
                        child: SlideTransition(position: Tween(begin: const Offset(0, .12), end: Offset.zero).animate(a), child: c),
                      ),
                      child: Text(accroches[_i],
                          key: ValueKey(_i),
                          textAlign: TextAlign.center,
                          style: const TextStyle(color: Color(0xFFBBD7F2), fontSize: 16, fontWeight: FontWeight.w500, height: 1.35)),
                    ),
                  ),
                  const SizedBox(height: 30),
                  SizedBox(
                    width: 260,
                    child: ClipRRect(
                      borderRadius: BorderRadius.circular(6),
                      child: AnimatedBuilder(
                        animation: _progression,
                        builder: (_, _) => Stack(children: [
                          Container(height: 6, color: Colors.white.withValues(alpha: .14)),
                          FractionallySizedBox(
                            widthFactor: _progression.value,
                            child: Container(
                              height: 6,
                              decoration: const BoxDecoration(
                                gradient: LinearGradient(colors: [Ny.blue400, Ny.blue500]),
                                borderRadius: BorderRadius.all(Radius.circular(6)),
                              ),
                            ),
                          ),
                        ]),
                      ),
                    ),
                  ),
                ]),
              ),
            ),
            Positioned(
              left: 0,
              right: 0,
              bottom: 22,
              child: Text('NyvoraStock — v1.0',
                  textAlign: TextAlign.center,
                  style: TextStyle(color: Colors.white.withValues(alpha: .35), fontSize: 11.5, letterSpacing: .4)),
            ),
          ]),
        ),
      ),
    );
  }
}
