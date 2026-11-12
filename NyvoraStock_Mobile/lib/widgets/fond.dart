import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../core/theme.dart';

/// Fond de l'écran de connexion et du démarrage : dégradé marine, quadrillage et halos (classe .login-bg).
/// Halos fixes par défaut : les animer redessine tout l'écran 60 fois par seconde pendant la saisie.
class FondMarine extends StatefulWidget {
  const FondMarine({super.key, required this.child, this.anime = false});
  final Widget child;
  final bool anime;

  @override
  State<FondMarine> createState() => _FondMarineState();
}

class _FondMarineState extends State<FondMarine> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(vsync: this, duration: const Duration(seconds: 24));

  @override
  void initState() {
    super.initState();
    if (widget.anime) _c.repeat();
  }

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => DecoratedBox(
        decoration: const BoxDecoration(
          gradient: LinearGradient(begin: Alignment.topLeft, end: Alignment.bottomRight, colors: [Ny.navy900, Ny.navy800]),
        ),
        child: Stack(fit: StackFit.expand, children: [
          RepaintBoundary(
            child: AnimatedBuilder(animation: _c, builder: (_, _) => CustomPaint(painter: _HalosPainter(_c.value))),
          ),
          const RepaintBoundary(child: CustomPaint(painter: _QuadrillagePainter())),
          widget.child,
        ]),
      );
}

class _HalosPainter extends CustomPainter {
  _HalosPainter(this.t);
  final double t;

  @override
  void paint(Canvas canvas, Size size) {
    final a = t * 2 * math.pi;
    void halo(Offset centre, double rayon, Color couleur, double opacite) {
      final rect = Rect.fromCircle(center: centre, radius: rayon);
      canvas.drawCircle(
        centre,
        rayon,
        Paint()
          ..shader = RadialGradient(colors: [couleur.withValues(alpha: opacite), couleur.withValues(alpha: 0)]).createShader(rect),
      );
    }

    final w = size.width, h = size.height;
    halo(Offset(w * .05 + 30 * math.sin(a), h * .08 + 24 * math.cos(a)), w * .75, Ny.blue500, .42);
    halo(Offset(w * .98 - 36 * math.sin(a * 1.3), h * .3 + 30 * math.sin(a)), w * .6, Ny.blue400, .3);
    halo(Offset(w * .35 + 24 * math.cos(a), h * 1.02 - 30 * math.sin(a)), w * .85, Ny.navy700, .55);
    halo(Offset(w * .9, h * .95 + 20 * math.cos(a * 1.2)), w * .45, Ny.blue600, .35);
  }

  @override
  bool shouldRepaint(_HalosPainter old) => old.t != t;
}

class _QuadrillagePainter extends CustomPainter {
  const _QuadrillagePainter();

  @override
  void paint(Canvas canvas, Size size) {
    const pas = 42.0;
    final centre = Offset(size.width / 2, size.height * .4);
    final portee = size.longestSide * .75;
    final trait = Paint()..strokeWidth = 1;
    void ligne(Offset a, Offset b) {
      final milieu = Offset((a.dx + b.dx) / 2, (a.dy + b.dy) / 2);
      final d = (milieu - centre).distance;
      final alpha = (1 - d / portee).clamp(0.0, 1.0) * .05;
      if (alpha > 0) canvas.drawLine(a, b, trait..color = Colors.white.withValues(alpha: alpha));
    }

    for (var x = 0.0; x <= size.width; x += pas) {
      for (var y = 0.0; y < size.height; y += pas) {
        ligne(Offset(x, y), Offset(x, y + pas));
      }
    }
    for (var y = 0.0; y <= size.height; y += pas) {
      for (var x = 0.0; x < size.width; x += pas) {
        ligne(Offset(x, y), Offset(x + pas, y));
      }
    }
  }

  @override
  bool shouldRepaint(_QuadrillagePainter old) => false;
}
