import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../core/format.dart';
import '../core/theme.dart';

/// Palette des catégories (PALETTE_CATEGORIES de 10-vues-stock.js).
const paletteCategories = [
  Color(0xFFF2C14E), Color(0xFF8DB8E8), Color(0xFFD9534F), Color(0xFF4CAF50), Color(0xFF9C27B0), Color(0xFFB8962E),
  Color(0xFF1D5FA3), Color(0xFF00A6A6), Color(0xFFF57C00), Color(0xFFE91E63), Color(0xFF607D8B), Color(0xFF8BC34A),
];
final couleursClaires = {const Color(0xFFF2C14E), const Color(0xFF8DB8E8), const Color(0xFF8BC34A), const Color(0xFFA0AEC0)};
const couleurSansCategorie = Color(0xFFA0AEC0);
const couleurAutresCategories = Color(0xFF64748B);

/// Couleur stable de chaque catégorie : celle de son id dans la palette, sauf si déjà prise.
Map<String, Color> couleursCategories(List<(int, String)> categoriesConnues, Iterable<String> nomsUtilises) {
  final couleurs = <String, Color>{};
  final prises = <Color>{};
  final n = paletteCategories.length;
  void attribuer(String nom, int rang) {
    var c = paletteCategories[((rang % n) + n) % n];
    if (prises.contains(c)) {
      c = paletteCategories.firstWhere((p) => !prises.contains(p),
          orElse: () => HSLColor.fromAHSL(1, (prises.length * 137.508) % 360, .58, .46).toColor());
    }
    prises.add(c);
    couleurs[nom] = c;
  }

  final tries = [...categoriesConnues]..sort((a, b) => a.$1.compareTo(b.$1));
  for (final c in tries) {
    attribuer(c.$2, c.$1 - 1);
  }
  final restants = nomsUtilises.where((nom) => !couleurs.containsKey(nom)).toList()..sort();
  for (final nom in restants) {
    attribuer(nom, couleurs.length);
  }
  return couleurs;
}

/// Pourcentages entiers dont la somme fait toujours 100 (méthode du plus fort reste).
List<int> pourcentagesEntiers(List<num> valeurs) {
  final total = valeurs.fold<num>(0, (s, v) => s + v);
  final t = total == 0 ? 1 : total;
  final bruts = valeurs.map((v) => v * 100 / t).toList();
  final entiers = bruts.map((b) => b.floor()).toList();
  var reste = 100 - entiers.fold<int>(0, (s, v) => s + v);
  final ordre = List.generate(valeurs.length, (i) => i)..sort((a, b) => (bruts[b] - entiers[b]).compareTo(bruts[a] - entiers[a]));
  for (final i in ordre) {
    if (reste <= 0) break;
    entiers[i]++;
    reste--;
  }
  return entiers;
}

String textePourcentage(int pct) => pct == 0 ? '< 1 %' : '$pct %';

class PartGraphe {
  const PartGraphe(this.libelle, this.valeur, this.couleur, {this.pct = '', this.cle});
  final String libelle;
  final double valeur;
  final Color couleur;
  final String pct;
  final String? cle;
}

/// Camembert animé (répartition des produits par catégorie).
class Camembert extends StatelessWidget {
  const Camembert({super.key, required this.parts, this.taille = 220, this.selection});
  final List<PartGraphe> parts;
  final double taille;
  final int? selection;

  @override
  Widget build(BuildContext context) => TweenAnimationBuilder<double>(
        tween: Tween(begin: 0, end: 1),
        duration: const Duration(milliseconds: 900),
        curve: Curves.easeOutCubic,
        builder: (_, t, _) => CustomPaint(
          size: Size.square(taille),
          painter: _CamembertPainter(parts, t, selection, context.ny.card),
        ),
      );
}

class _CamembertPainter extends CustomPainter {
  _CamembertPainter(this.parts, this.t, this.selection, this.fond);
  final List<PartGraphe> parts;
  final double t;
  final int? selection;
  final Color fond;

  @override
  void paint(Canvas canvas, Size size) {
    final total = parts.fold<double>(0, (s, p) => s + p.valeur);
    if (total <= 0) return;
    final c = size.center(Offset.zero);
    final r = size.width / 2 - 8;
    var angle = -math.pi / 2;
    final balayage = 2 * math.pi * t;
    for (var i = 0; i < parts.length; i++) {
      final p = parts[i];
      final ouverture = p.valeur / total * balayage;
      final milieu = angle + ouverture / 2;
      final decalage = selection == i ? Offset(math.cos(milieu) * 7, math.sin(milieu) * 7) : Offset.zero;
      final opacite = selection == null || selection == i ? 1.0 : .45;
      final rect = Rect.fromCircle(center: c + decalage, radius: r);
      final pinceau = Paint()..color = p.couleur.withValues(alpha: opacite);
      if (parts.length == 1) {
        canvas.drawCircle(c, r, pinceau);
      } else {
        canvas.drawArc(rect, angle, ouverture, true, pinceau);
        canvas.drawArc(rect, angle, ouverture, true,
            Paint()
              ..color = fond
              ..style = PaintingStyle.stroke
              ..strokeWidth = 1.5);
      }
      if (t > .98 && p.valeur / total >= .08) {
        final pos = parts.length == 1 ? c : c + decalage + Offset(math.cos(milieu) * r * .6, math.sin(milieu) * r * .6);
        final couleurTexte = couleursClaires.contains(p.couleur) ? const Color(0xFF1E293B) : Colors.white;
        final tp = TextPainter(
          text: TextSpan(text: p.pct, style: TextStyle(fontFamily: 'Inter', fontSize: 12, fontWeight: FontWeight.w800, color: couleurTexte)),
          textDirection: TextDirection.ltr,
        )..layout();
        tp.paint(canvas, pos - Offset(tp.width / 2, tp.height / 2));
      }
      angle += ouverture;
    }
  }

  @override
  bool shouldRepaint(_CamembertPainter old) => old.t != t || old.selection != selection || old.parts != parts || old.fond != fond;
}

/// Barres horizontales simples (classe .bar-row).
class BarreHorizontale extends StatelessWidget {
  const BarreHorizontale({super.key, required this.libelle, required this.valeur, required this.max, this.texteValeur, this.couleur});
  final String libelle;
  final double valeur, max;
  final String? texteValeur;
  final Color? couleur;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(bottom: 10),
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Row(children: [
            Expanded(child: Text(libelle, overflow: TextOverflow.ellipsis, style: TextStyle(fontSize: 12.5, color: context.ny.muted))),
            Text(texteValeur ?? fmtFCFA(valeur), style: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w700)),
          ]),
          const SizedBox(height: 5),
          TweenAnimationBuilder<double>(
            tween: Tween(begin: 0, end: max <= 0 ? 0 : valeur / max),
            duration: const Duration(milliseconds: 800),
            curve: Curves.easeOutCubic,
            builder: (_, f, _) => ClipRRect(
              borderRadius: BorderRadius.circular(5),
              child: Container(
                height: 12,
                color: context.ny.bg,
                alignment: Alignment.centerLeft,
                child: FractionallySizedBox(
                  widthFactor: f.clamp(0.0, 1.0),
                  child: Container(
                    decoration: BoxDecoration(
                      borderRadius: BorderRadius.circular(5),
                      gradient: LinearGradient(colors: couleur == null ? const [Ny.blue600, Ny.blue400] : [couleur!, couleur!.withValues(alpha: .7)]),
                    ),
                  ),
                ),
              ),
            ),
          ),
        ]),
      );
}

/// Histogramme vertical groupé (panneau "Top produits, clients & catégories" des Statistiques).
class HistogrammeGroupes extends StatelessWidget {
  const HistogrammeGroupes({super.key, required this.groupes, this.hauteur = 210});
  final List<(Color, List<PartGraphe>)> groupes;
  final double hauteur;

  @override
  Widget build(BuildContext context) {
    final max = groupes.expand((g) => g.$2).fold<double>(0, (m, p) => math.max(m, p.valeur));
    return TweenAnimationBuilder<double>(
      tween: Tween(begin: 0, end: 1),
      duration: const Duration(milliseconds: 900),
      curve: Curves.easeOutCubic,
      builder: (_, t, _) => SizedBox(
        height: hauteur + 54,
        child: Row(crossAxisAlignment: CrossAxisAlignment.end, children: [
          for (var g = 0; g < groupes.length; g++) ...[
            if (g > 0) Container(width: 1, height: hauteur, margin: const EdgeInsets.symmetric(horizontal: 6), color: Colors.white.withValues(alpha: .12)),
            for (final p in groupes[g].$2)
              Expanded(
                child: Column(mainAxisAlignment: MainAxisAlignment.end, children: [
                  Text(fmtCourt(p.valeur), style: const TextStyle(color: Colors.white, fontSize: 10, fontWeight: FontWeight.w700)),
                  const SizedBox(height: 4),
                  Container(
                    height: max <= 0 ? 2 : math.max(2, hauteur * .82 * p.valeur / max * t),
                    margin: const EdgeInsets.symmetric(horizontal: 3),
                    decoration: BoxDecoration(
                      borderRadius: const BorderRadius.vertical(top: Radius.circular(5)),
                      gradient: LinearGradient(
                        begin: Alignment.topCenter,
                        end: Alignment.bottomCenter,
                        colors: [groupes[g].$1, groupes[g].$1.withValues(alpha: .45)],
                      ),
                    ),
                  ),
                  const SizedBox(height: 6),
                  SizedBox(
                    height: 30,
                    child: Text(p.libelle,
                        maxLines: 2,
                        overflow: TextOverflow.ellipsis,
                        textAlign: TextAlign.center,
                        style: const TextStyle(color: Color(0xFFB9C7DA), fontSize: 9.5, height: 1.2)),
                  ),
                ]),
              ),
          ],
        ]),
      ),
    );
  }
}
