import 'dart:async';
import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../core/format.dart';
import '../core/i18n.dart';
import '../core/icons.dart';
import '../core/theme.dart';

// ---------------------------------------------------------------
// Logo et nom de marque (mêmes tracés que le SVG de frontend.html)
// ---------------------------------------------------------------
class NyLogo extends StatelessWidget {
  const NyLogo({super.key, this.largeur = 34, this.surFondSombre = true, this.chevronMilieu, this.ombre = 0});

  final double largeur;
  final bool surFondSombre;
  final Color? chevronMilieu;
  /// Intensité (0 à 1) de l'ombre portée qui suit les chevrons (filter: drop-shadow du poste).
  final double ombre;

  @override
  Widget build(BuildContext context) => CustomPaint(
        size: Size(largeur, largeur * 100 / 120),
        painter: _LogoPainter(chevronMilieu ?? (surFondSombre ? Ny.blueSky : Ny.logoMarine), ombre),
      );
}

class _LogoPainter extends CustomPainter {
  _LogoPainter(this.milieu, this.ombre);
  final Color milieu;
  final double ombre;

  static const _chevrons = [
    [60.0, 6.0, 112.0, 50.0, 90.0, 50.0, 60.0, 24.0, 30.0, 50.0, 8.0, 50.0],
    [60.0, 32.0, 112.0, 76.0, 90.0, 76.0, 60.0, 50.0, 30.0, 76.0, 8.0, 76.0],
    [60.0, 58.0, 92.0, 86.0, 78.0, 86.0, 60.0, 70.0, 42.0, 86.0, 28.0, 86.0],
  ];

  @override
  void paint(Canvas canvas, Size size) {
    final k = size.width / 120;
    final couleurs = [Ny.logoBleu, milieu, Ny.teal];
    final chemins = <Path>[];
    for (var i = 0; i < 3; i++) {
      final p = _chevrons[i];
      final chemin = Path()..moveTo(p[0] * k, p[1] * k);
      for (var j = 2; j < p.length; j += 2) {
        chemin.lineTo(p[j] * k, p[j + 1] * k);
      }
      chemins.add(chemin..close());
    }
    if (ombre > 0) {
      // Un seul tracé pour les trois chevrons : l'ombre ne s'assombrit pas là où leurs flous se croisent.
      final silhouette = Path();
      for (final c in chemins) {
        silhouette.addPath(c, const Offset(0, 14));
      }
      canvas.drawPath(
        silhouette,
        Paint()
          ..color = Colors.black.withValues(alpha: .35 * ombre)
          ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 15),
      );
    }
    for (var i = 0; i < 3; i++) {
      canvas.drawPath(chemins[i], Paint()..color = couleurs[i]..isAntiAlias = true);
    }
  }

  @override
  bool shouldRepaint(_LogoPainter old) => old.milieu != milieu || old.ombre != ombre;
}

class NomMarque extends StatelessWidget {
  const NomMarque({super.key, this.taille = 18, this.couleur = Colors.white, this.couleurStock = Ny.blue400});
  final double taille;
  final Color couleur, couleurStock;

  @override
  Widget build(BuildContext context) => Text.rich(
        TextSpan(children: [
          TextSpan(text: 'Nyvora', style: TextStyle(color: couleur)),
          TextSpan(text: 'Stock', style: TextStyle(color: couleurStock)),
        ]),
        style: TextStyle(fontSize: taille, fontWeight: FontWeight.w800, letterSpacing: .2),
      );
}

// ---------------------------------------------------------------
// Spinner : anneau en dégradé aux bleus de l'application (classe .spinner)
// ---------------------------------------------------------------
class NySpinner extends StatefulWidget {
  const NySpinner({super.key, this.taille = 22, this.clair = false});
  final double taille;
  final bool clair;

  @override
  State<NySpinner> createState() => _NySpinnerState();
}

class _NySpinnerState extends State<NySpinner> with SingleTickerProviderStateMixin {
  late final AnimationController _c =
      AnimationController(vsync: this, duration: const Duration(milliseconds: 850))..repeat();

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final sombre = Theme.of(context).brightness == Brightness.dark;
    final List<Color> couleurs = widget.clair
        ? [Colors.white.withValues(alpha: 0), Colors.white.withValues(alpha: .3), Colors.white.withValues(alpha: .55), Colors.white.withValues(alpha: .75), Colors.white.withValues(alpha: .9), Colors.white]
        : sombre
            ? [const Color(0x003F94D9), const Color(0x733F94D9), Ny.blue400, const Color(0xFF5BA3E6), Ny.blueSky, const Color(0xFFA9D2F7)]
            : [const Color(0x0096CDF0), const Color(0x9996CDF0), Ny.blueSky, Ny.blue400, Ny.blue500, Ny.blue600];
    return RepaintBoundary(
      child: RotationTransition(
        turns: _c,
        child: CustomPaint(size: Size.square(widget.taille), painter: _AnneauPainter(couleurs)),
      ),
    );
  }
}

class _AnneauPainter extends CustomPainter {
  _AnneauPainter(this.couleurs);
  final List<Color> couleurs;

  @override
  void paint(Canvas canvas, Size size) {
    final e = math.max(size.width * .133, 2.0);
    final centre = size.center(Offset.zero);
    final rect = Offset.zero & size;
    final degrade = SweepGradient(
      colors: couleurs,
      stops: const [0, .18, .45, .70, .88, 1],
      transform: const GradientRotation(-math.pi / 2),
    );
    canvas.drawCircle(
      centre,
      size.width / 2 - e / 2,
      Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = e
        ..shader = degrade.createShader(rect),
    );
    canvas.drawCircle(Offset(centre.dx, e / 2), e / 2, Paint()..color = couleurs.last);
  }

  @override
  bool shouldRepaint(_AnneauPainter old) => old.couleurs != couleurs;
}

class BlocChargement extends StatelessWidget {
  const BlocChargement({super.key, this.texte});
  final String? texte;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 36, horizontal: 20),
        child: Column(mainAxisSize: MainAxisSize.min, children: [
          const NySpinner(taille: 30),
          if (texte != null) ...[
            const SizedBox(height: 12),
            Text(texte!, textAlign: TextAlign.center, style: TextStyle(color: context.ny.muted, fontSize: 13)),
          ],
        ]),
      );
}

// ---------------------------------------------------------------
// Mise en page
// ---------------------------------------------------------------
class PageEntete extends StatelessWidget {
  const PageEntete({super.key, required this.titre, this.sousTitre, this.action});
  final String titre;
  final String? sousTitre;
  final Widget? action;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(bottom: 16),
        child: Row(crossAxisAlignment: CrossAxisAlignment.end, children: [
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(titre, style: const TextStyle(fontSize: 21, fontWeight: FontWeight.w800, height: 1.25)),
              if (sousTitre != null && sousTitre!.isNotEmpty) ...[
                const SizedBox(height: 4),
                Text(sousTitre!, style: TextStyle(color: context.ny.muted, fontSize: 13.5, height: 1.4)),
              ],
            ]),
          ),
          if (action != null) ...[const SizedBox(width: 10), action!],
        ]),
      );
}

class Panel extends StatelessWidget {
  const Panel({super.key, this.titre, required this.child, this.action, this.padding, this.couleurPoint, this.marge});
  final String? titre;
  final Widget child;
  final Widget? action;
  final EdgeInsetsGeometry? padding;
  final Color? couleurPoint;
  final EdgeInsetsGeometry? marge;

  @override
  Widget build(BuildContext context) {
    final ny = context.ny;
    return Container(
      margin: marge ?? const EdgeInsets.only(bottom: 14),
      decoration: BoxDecoration(
        color: ny.card,
        borderRadius: BorderRadius.circular(Ny.radius),
        border: Border.all(color: ny.border),
        boxShadow: [BoxShadow(color: const Color(0xFF0F233C).withValues(alpha: ny.sombre ? .25 : .04), blurRadius: 3, offset: const Offset(0, 1))],
      ),
      padding: padding ?? const EdgeInsets.all(16),
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, mainAxisSize: MainAxisSize.min, children: [
        if (titre != null) TitrePanneau(titre!, action: action, couleurPoint: couleurPoint),
        child,
      ]),
    );
  }
}

/// Titre d'un panneau : point de couleur, texte et action éventuelle.
class TitrePanneau extends StatelessWidget {
  const TitrePanneau(this.titre, {super.key, this.action, this.couleurPoint});
  final String titre;
  final Widget? action;
  final Color? couleurPoint;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(bottom: 12),
        child: Row(children: [
          Container(width: 7, height: 7, decoration: BoxDecoration(color: couleurPoint ?? Ny.blue500, shape: BoxShape.circle)),
          const SizedBox(width: 8),
          Expanded(child: Text(titre, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14.5))),
          ?action,
        ]),
      );
}

/// Morceau d'un [Panel] découpé en lignes (longues listes construites à l'affichage) : même cadre,
/// coins arrondis sur le premier et le dernier morceau.
class LignePanneau extends StatelessWidget {
  const LignePanneau({super.key, this.premier = false, this.dernier = false, this.marge = 16, required this.child});
  final bool premier, dernier;

  /// Espace intérieur en haut du premier morceau et en bas du dernier.
  final double marge;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    final ny = context.ny;
    const r = Radius.circular(Ny.radius);
    final cote = BorderSide(color: ny.border);
    return Container(
      margin: EdgeInsets.only(bottom: dernier ? 14 : 0),
      padding: EdgeInsets.fromLTRB(16, premier ? marge : 0, 16, dernier ? marge : 0),
      decoration: BoxDecoration(
        color: ny.card,
        borderRadius: BorderRadius.vertical(top: premier ? r : Radius.zero, bottom: dernier ? r : Radius.zero),
        border: Border(left: cote, right: cote, top: premier ? cote : BorderSide.none, bottom: dernier ? cote : BorderSide.none),
      ),
      child: child,
    );
  }
}

/// Liste défilante dont les [nombre] lignes ne sont construites qu'à l'affichage, entre un en-tête et
/// un pied fixes : remplace ListView(children: [...]) quand la liste peut compter des centaines de lignes.
class ListeParesseuse extends StatelessWidget {
  const ListeParesseuse({
    super.key,
    this.entete = const [],
    required this.nombre,
    required this.ligne,
    this.pied = const [],
    this.padding,
    this.controller,
  });
  final List<Widget> entete, pied;
  final int nombre;
  final IndexedWidgetBuilder ligne;
  final EdgeInsetsGeometry? padding;
  final ScrollController? controller;

  @override
  Widget build(BuildContext context) => ListView.builder(
        controller: controller,
        padding: padding,
        physics: const AlwaysScrollableScrollPhysics(),
        itemCount: entete.length + nombre + pied.length,
        itemBuilder: (c, i) => i < entete.length
            ? entete[i]
            : i < entete.length + nombre
                ? ligne(c, i - entete.length)
                : pied[i - entete.length - nombre],
      );
}

class KvRow extends StatelessWidget {
  const KvRow({super.key, required this.label, required this.valeur, this.couleur, this.dernier = false, this.onTap});
  final String label, valeur;
  final Color? couleur;
  final bool dernier;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final contenu = Container(
      padding: const EdgeInsets.symmetric(vertical: 9),
      decoration: BoxDecoration(border: dernier ? null : Border(bottom: BorderSide(color: context.ny.borderSoft))),
      child: Row(children: [
        Expanded(child: Text(label, style: const TextStyle(fontSize: 13.5))),
        const SizedBox(width: 10),
        Flexible(
          child: Text(valeur,
              textAlign: TextAlign.right, style: TextStyle(fontSize: 13.5, fontWeight: FontWeight.w700, color: couleur)),
        ),
      ]),
    );
    return onTap == null ? contenu : InkWell(onTap: onTap, borderRadius: BorderRadius.circular(6), child: contenu);
  }
}

class Pill extends StatelessWidget {
  const Pill(this.texte, {super.key, this.ton = Ton.gris});
  final String texte;
  final Ton ton;

  @override
  Widget build(BuildContext context) {
    final ny = context.ny;
    final (fond, texteCouleur) = switch (ton) {
      Ton.rouge => (ny.pillRouge, Ny.red600),
      Ton.ambre => (ny.pillAmbre, Ny.amber600),
      Ton.vert => (ny.pillVert, ny.sombre ? Ny.green500 : Ny.green600),
      Ton.bleu => (ny.blue100, ny.lien),
      Ton.gris => (ny.pillGris, ny.muted),
    };
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 3),
      decoration: BoxDecoration(color: fond, borderRadius: BorderRadius.circular(20)),
      child: Text(texte,
          maxLines: 1, overflow: TextOverflow.ellipsis, style: TextStyle(fontSize: 11, fontWeight: FontWeight.w700, color: texteCouleur)),
    );
  }
}

class Jauge extends StatelessWidget {
  const Jauge({super.key, required this.fraction, required this.couleur, this.hauteur = 7});
  final double fraction;
  final Color couleur;
  final double hauteur;

  @override
  Widget build(BuildContext context) => ClipRRect(
        borderRadius: BorderRadius.circular(20),
        child: SizedBox(
          height: hauteur,
          child: Stack(fit: StackFit.expand, children: [
            ColoredBox(color: context.ny.gauge),
            FractionallySizedBox(
              alignment: Alignment.centerLeft,
              widthFactor: fraction.clamp(0, 1).toDouble(),
              child: DecoratedBox(decoration: BoxDecoration(color: couleur, borderRadius: BorderRadius.circular(20))),
            ),
          ]),
        ),
      );
}

class Vide extends StatelessWidget {
  const Vide({super.key, required this.texte, this.icone = 'search'});
  final String texte;
  final String icone;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 34, horizontal: 12),
        child: Column(mainAxisSize: MainAxisSize.min, children: [
          Opacity(opacity: .5, child: NyIcon(icone, taille: 34, couleur: context.ny.muted)),
          const SizedBox(height: 10),
          Text(texte, textAlign: TextAlign.center, style: TextStyle(color: context.ny.muted, fontSize: 13.5, height: 1.4)),
        ]),
      );
}

class Avatar extends StatelessWidget {
  const Avatar(this.nom, {super.key, this.taille = 32, this.couleur = Ny.blue500});
  final String nom;
  final double taille;
  final Color couleur;

  @override
  Widget build(BuildContext context) => Container(
        width: taille,
        height: taille,
        alignment: Alignment.center,
        decoration: BoxDecoration(color: couleur, shape: BoxShape.circle),
        child: Text(initiales(nom),
            style: TextStyle(color: Colors.white, fontWeight: FontWeight.w700, fontSize: taille * .38)),
      );
}

/// Carte KPI en dégradé (classes .kpi.k1 ... .k4 et .k-red).
class Kpi extends StatelessWidget {
  const Kpi({super.key, required this.label, required this.valeur, required this.degrade, this.icone, this.onTap});
  final String label, valeur;
  final List<Color> degrade;
  final String? icone;
  final VoidCallback? onTap;

  static const k1 = [Color(0xFF123A63), Color(0xFF1B4E82)];
  static const k2 = [Color(0xFF164C81), Color(0xFF1F6FB2)];
  static const k3 = [Color(0xFF1F6FB2), Color(0xFF3F94D9)];
  static const k4 = [Color(0xFF0F7A5A), Color(0xFF1BA37B)];
  static const kRouge = [Color(0xFF8E2A24), Color(0xFFC23B34)];

  @override
  Widget build(BuildContext context) => Material(
        color: Colors.transparent,
        borderRadius: BorderRadius.circular(Ny.radius),
        clipBehavior: Clip.antiAlias,
        child: Ink(
          decoration: BoxDecoration(
            gradient: LinearGradient(colors: degrade, begin: Alignment.topLeft, end: Alignment.bottomRight),
          ),
          child: InkWell(
            onTap: onTap,
            child: Container(
              constraints: const BoxConstraints(minHeight: 96),
              padding: const EdgeInsets.fromLTRB(16, 16, 12, 14),
              child: Stack(children: [
                Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Padding(
                    padding: EdgeInsets.only(right: icone == null ? 0 : 40),
                    child: Text(label, style: const TextStyle(color: Color(0xE6FFFFFF), fontSize: 12.5)),
                  ),
                  const SizedBox(height: 10),
                  FittedBox(
                    fit: BoxFit.scaleDown,
                    alignment: Alignment.centerLeft,
                    child: Text(valeur, style: const TextStyle(color: Colors.white, fontSize: 21, fontWeight: FontWeight.w800)),
                  ),
                ]),
                if (icone != null)
                  Positioned(
                    right: 0,
                    top: 0,
                    child: Container(
                      width: 34,
                      height: 34,
                      alignment: Alignment.center,
                      decoration: BoxDecoration(
                        shape: BoxShape.circle,
                        border: Border.all(color: Colors.white.withValues(alpha: .55), width: 1.6),
                      ),
                      child: NyIcon(icone!, taille: 15, couleur: Colors.white),
                    ),
                  ),
              ]),
            ),
          ),
        ),
      );
}

// ---------------------------------------------------------------
// Boutons
// ---------------------------------------------------------------
enum StyleBouton { primaire, vert, rouge, contour, discret }

/// Bouton dont l'action peut être asynchrone : spinner après 200 ms, comme le
/// spinner automatique des boutons du poste (09-interface-commune.js).
class BoutonNy extends StatefulWidget {
  const BoutonNy({
    super.key,
    required this.label,
    required this.onPressed,
    this.icone,
    this.style = StyleBouton.primaire,
    this.petit = false,
    this.pleineLargeur = false,
  });

  final String label;
  final FutureOr<void> Function()? onPressed;
  final String? icone;
  final StyleBouton style;
  final bool petit, pleineLargeur;

  @override
  State<BoutonNy> createState() => _BoutonNyState();
}

class _BoutonNyState extends State<BoutonNy> {
  bool _enCours = false, _spinner = false;

  Future<void> _appuyer() async {
    if (_enCours || widget.onPressed == null) return;
    final r = widget.onPressed!();
    if (r is! Future) return;
    setState(() => _enCours = true);
    final minuterie = Timer(const Duration(milliseconds: 200), () {
      if (mounted && _enCours) setState(() => _spinner = true);
    });
    try {
      await r;
    } finally {
      minuterie.cancel();
      if (mounted) {
        setState(() {
          _enCours = false;
          _spinner = false;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final ny = context.ny;
    final petit = widget.petit;
    final contour = widget.style == StyleBouton.contour;
    final discret = widget.style == StyleBouton.discret;
    final fond = switch (widget.style) {
      StyleBouton.primaire => Ny.blue600,
      StyleBouton.vert => Ny.green600,
      StyleBouton.rouge => Ny.red600,
      StyleBouton.contour => ny.card,
      StyleBouton.discret => Colors.transparent,
    };
    final texte = contour ? ny.text : (discret ? ny.lien : Colors.white);
    final taille = petit ? 14.0 : 16.0;
    final enfant = Row(mainAxisSize: MainAxisSize.min, mainAxisAlignment: MainAxisAlignment.center, children: [
      if (_spinner)
        Padding(padding: const EdgeInsets.only(right: 8), child: NySpinner(taille: taille, clair: !contour && !discret))
      else if (widget.icone != null)
        Padding(padding: const EdgeInsets.only(right: 7), child: NyIcon(widget.icone!, taille: petit ? 13 : 15, couleur: texte)),
      Flexible(child: Text(widget.label, overflow: TextOverflow.ellipsis)),
    ]);
    final style = ButtonStyle(
      backgroundColor: WidgetStatePropertyAll(fond),
      foregroundColor: WidgetStatePropertyAll(texte),
      overlayColor: WidgetStatePropertyAll((contour || discret ? Ny.blue500 : Colors.white).withValues(alpha: .1)),
      elevation: const WidgetStatePropertyAll(0),
      minimumSize: WidgetStatePropertyAll(Size(widget.pleineLargeur ? double.infinity : 0, petit ? 36 : 46)),
      padding: WidgetStatePropertyAll(EdgeInsets.symmetric(horizontal: petit ? 12 : 16)),
      side: WidgetStatePropertyAll(contour ? BorderSide(color: ny.border) : BorderSide.none),
      shape: WidgetStatePropertyAll(RoundedRectangleBorder(borderRadius: BorderRadius.circular(petit ? 7 : 8))),
      textStyle: WidgetStatePropertyAll(TextStyle(fontFamily: 'Inter', fontSize: petit ? 12.5 : 14, fontWeight: FontWeight.w700)),
    );
    return Opacity(
      opacity: widget.onPressed == null ? .55 : (_enCours ? .88 : 1),
      child: TextButton(onPressed: widget.onPressed == null ? null : _appuyer, style: style, child: enfant),
    );
  }
}

class BoutonIcone extends StatelessWidget {
  const BoutonIcone(this.icone, {super.key, required this.onPressed, this.tooltip, this.couleur, this.taille = 17});
  final String icone;
  final VoidCallback? onPressed;
  final String? tooltip;
  final Color? couleur;
  final double taille;

  @override
  Widget build(BuildContext context) => IconButton(
        onPressed: onPressed,
        tooltip: tooltip,
        visualDensity: VisualDensity.compact,
        icon: NyIcon(icone, taille: taille, couleur: couleur ?? context.ny.muted),
      );
}

// ---------------------------------------------------------------
// Champs de formulaire (classe .field : libellé au-dessus du champ)
// ---------------------------------------------------------------
class Champ extends StatelessWidget {
  const Champ({super.key, required this.label, required this.child, this.aide});
  final String label;
  final Widget child;
  final String? aide;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(bottom: 12),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(label, style: TextStyle(fontSize: 12.5, fontWeight: FontWeight.w700, color: context.ny.muted)),
          const SizedBox(height: 6),
          child,
          if (aide != null) ...[
            const SizedBox(height: 5),
            Text(aide!, style: TextStyle(fontSize: 12, color: context.ny.muted, height: 1.4)),
          ],
        ]),
      );
}

class ChampTexte extends StatelessWidget {
  const ChampTexte({
    super.key,
    required this.label,
    required this.controleur,
    this.indice,
    this.clavier,
    this.lignes = 1,
    this.motDePasse = false,
    this.aide,
    this.onChanged,
    this.majuscules = false,
    this.autofocus = false,
    this.action,
    this.onSubmitted,
    this.formateurs,
    this.autofill,
  });

  final String label;
  final TextEditingController controleur;
  final String? indice, aide;
  final TextInputType? clavier;
  final int lignes;
  final bool motDePasse, majuscules, autofocus;
  final ValueChanged<String>? onChanged, onSubmitted;
  final TextInputAction? action;
  final List<TextInputFormatter>? formateurs;
  final Iterable<String>? autofill;

  @override
  Widget build(BuildContext context) => Champ(
        label: label,
        aide: aide,
        child: motDePasse
            ? ChampMotDePasse(controleur: controleur, indice: indice, onSubmitted: onSubmitted, action: action, autofill: autofill)
            : TextField(
                controller: controleur,
                keyboardType: lignes > 1 ? TextInputType.multiline : clavier,
                maxLines: lignes,
                minLines: lignes > 1 ? 2 : 1,
                autofocus: autofocus,
                onChanged: onChanged,
                onSubmitted: onSubmitted,
                textInputAction: action,
                inputFormatters: formateurs,
                autofillHints: autofill,
                textCapitalization: majuscules ? TextCapitalization.characters : TextCapitalization.none,
                style: const TextStyle(fontSize: 14),
                decoration: InputDecoration(hintText: indice),
              ),
      );
}

class ChampMotDePasse extends StatefulWidget {
  const ChampMotDePasse({super.key, required this.controleur, this.indice, this.onSubmitted, this.action, this.autofill});
  final TextEditingController controleur;
  final String? indice;
  final ValueChanged<String>? onSubmitted;
  final TextInputAction? action;
  final Iterable<String>? autofill;

  @override
  State<ChampMotDePasse> createState() => _ChampMotDePasseState();
}

class _ChampMotDePasseState extends State<ChampMotDePasse> {
  bool _visible = false;

  @override
  Widget build(BuildContext context) => TextField(
        controller: widget.controleur,
        obscureText: !_visible,
        autocorrect: false,
        enableSuggestions: false,
        onSubmitted: widget.onSubmitted,
        textInputAction: widget.action,
        autofillHints: widget.autofill,
        style: const TextStyle(fontSize: 14),
        decoration: InputDecoration(
          hintText: widget.indice,
          suffixIcon: IconButton(
            tooltip: tr(_visible ? 'Masquer le mot de passe' : 'Afficher le mot de passe'),
            onPressed: () => setState(() => _visible = !_visible),
            icon: NyIcon(_visible ? 'eyeOff' : 'eye', taille: 18, couleur: context.ny.muted),
          ),
        ),
      );
}

/// Champ numérique (quantités, montants) : chiffres uniquement.
class ChampNombre extends StatelessWidget {
  const ChampNombre({super.key, required this.label, required this.controleur, this.decimal = false, this.onChanged, this.aide});
  final String label;
  final TextEditingController controleur;
  final bool decimal;
  final ValueChanged<String>? onChanged;
  final String? aide;

  @override
  Widget build(BuildContext context) => ChampTexte(
        label: label,
        controleur: controleur,
        aide: aide,
        clavier: TextInputType.numberWithOptions(decimal: decimal),
        formateurs: [FilteringTextInputFormatter.allow(RegExp(decimal ? r'[0-9.,]' : r'[0-9]'))],
        onChanged: onChanged,
      );
}

double lireNombre(String s) => double.tryParse(s.trim().replaceAll(',', '.').replaceAll(' ', '')) ?? 0;
int lireEntier(String s) => int.tryParse(s.trim()) ?? 0;

class ListeDeroulante<T> extends StatelessWidget {
  const ListeDeroulante({super.key, required this.label, required this.valeur, required this.elements, required this.onChanged});
  final String label;
  final T? valeur;
  final List<(T, String)> elements;
  final ValueChanged<T?> onChanged;

  @override
  Widget build(BuildContext context) => Champ(
        label: label,
        child: DropdownButtonFormField<T>(
          key: ValueKey(valeur),
          initialValue: elements.any((e) => e.$1 == valeur) ? valeur : null,
          isExpanded: true,
          dropdownColor: context.ny.card,
          borderRadius: BorderRadius.circular(10),
          icon: NyIcon('chevDown', taille: 16, couleur: context.ny.muted),
          style: TextStyle(fontFamily: 'Inter', fontSize: 14, color: context.ny.text),
          items: [
            for (final e in elements)
              DropdownMenuItem<T>(value: e.$1, child: Text(e.$2, overflow: TextOverflow.ellipsis)),
          ],
          onChanged: onChanged,
        ),
      );
}

class ChampRecherche extends StatefulWidget {
  const ChampRecherche({super.key, required this.indice, required this.onChanged, this.valeurInitiale = '', this.autofocus = false});
  final String indice;
  final ValueChanged<String> onChanged;
  final String valeurInitiale;
  final bool autofocus;

  @override
  State<ChampRecherche> createState() => _ChampRechercheState();
}

class _ChampRechercheState extends State<ChampRecherche> {
  late final TextEditingController _c = TextEditingController(text: widget.valeurInitiale);

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => TextField(
        controller: _c,
        autofocus: widget.autofocus,
        onChanged: (v) {
          setState(() {});
          widget.onChanged(v);
        },
        textInputAction: TextInputAction.search,
        style: const TextStyle(fontSize: 14),
        decoration: InputDecoration(
          hintText: widget.indice,
          prefixIcon: Padding(padding: const EdgeInsets.all(12), child: NyIcon('search', taille: 17, couleur: context.ny.muted)),
          prefixIconConstraints: const BoxConstraints(minWidth: 42, minHeight: 42),
          suffixIcon: _c.text.isEmpty
              ? null
              : IconButton(
                  onPressed: () {
                    _c.clear();
                    setState(() {});
                    widget.onChanged('');
                  },
                  icon: NyIcon('close', taille: 16, couleur: context.ny.muted),
                ),
        ),
      );
}

/// Bandeau d'information (classe .login-info / .mep-info-bandeau).
class Bandeau extends StatelessWidget {
  const Bandeau(this.texte, {super.key, this.ton = Ton.bleu, this.icone});
  final String texte;
  final Ton ton;
  final String? icone;

  @override
  Widget build(BuildContext context) {
    final ny = context.ny;
    final (fond, bord, couleur) = switch (ton) {
      Ton.rouge => (ny.pillRouge, Ny.red600.withValues(alpha: .25), Ny.red600),
      Ton.ambre => (ny.pillAmbre, Ny.amber600.withValues(alpha: .3), ny.sombre ? const Color(0xFFF0C96B) : const Color(0xFF7A5A0C)),
      Ton.vert => (ny.pillVert, Ny.green600.withValues(alpha: .3), ny.sombre ? Ny.green500 : Ny.green600),
      _ => (ny.sombre ? ny.blue100 : const Color(0xFFEEF4FC), ny.sombre ? Ny.blue600 : const Color(0xFFD6E5F7), ny.sombre ? const Color(0xFFBBD7F2) : Ny.blue600),
    };
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
      decoration: BoxDecoration(color: fond, borderRadius: BorderRadius.circular(8), border: Border.all(color: bord)),
      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        if (icone != null) ...[
          Padding(padding: const EdgeInsets.only(top: 1), child: NyIcon(icone!, taille: 16, couleur: couleur)),
          const SizedBox(width: 8),
        ],
        Expanded(child: Text(texte, style: TextStyle(color: couleur, fontSize: 12.5, height: 1.45))),
      ]),
    );
  }
}

/// Grille responsive simple : n colonnes de largeur égale.
class Grille extends StatelessWidget {
  const Grille({super.key, required this.colonnes, required this.enfants, this.espace = 12});
  final int colonnes;
  final List<Widget> enfants;
  final double espace;

  @override
  Widget build(BuildContext context) {
    final lignes = <Widget>[];
    for (var i = 0; i < enfants.length; i += colonnes) {
      final morceau = enfants.sublist(i, math.min(i + colonnes, enfants.length));
      lignes.add(Padding(
        padding: EdgeInsets.only(bottom: i + colonnes < enfants.length ? espace : 0),
        child: IntrinsicHeight(
          child: Row(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            for (var j = 0; j < colonnes; j++) ...[
              if (j > 0) SizedBox(width: espace),
              Expanded(child: j < morceau.length ? morceau[j] : const SizedBox()),
            ],
          ]),
        ),
      ));
    }
    return Column(mainAxisSize: MainAxisSize.min, children: lignes);
  }
}
