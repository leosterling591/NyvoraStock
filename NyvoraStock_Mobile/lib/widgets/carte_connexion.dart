import 'package:flutter/material.dart';

import '../core/i18n.dart';
import '../core/theme.dart';
import 'common.dart';
import 'fond.dart';

/// Carte blanche centrée sur le fond marine (classe .login-card).
class CarteConnexion extends StatelessWidget {
  const CarteConnexion({super.key, required this.children, this.retour});
  final List<Widget> children;
  final VoidCallback? retour;

  @override
  Widget build(BuildContext context) {
    final ny = context.ny;
    return Scaffold(
      backgroundColor: Ny.navy900,
      resizeToAvoidBottomInset: true,
      body: FondMarine(
        child: SafeArea(
          child: Center(
            child: SingleChildScrollView(
              padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 24),
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 420),
                child: TweenAnimationBuilder<double>(
                  tween: Tween(begin: 0, end: 1),
                  duration: const Duration(milliseconds: 450),
                  curve: Curves.easeOut,
                  builder: (_, v, enfant) => Opacity(opacity: v, child: Transform.translate(offset: Offset(0, 14 * (1 - v)), child: enfant)),
                  child: Container(
                    padding: const EdgeInsets.fromLTRB(24, 30, 24, 26),
                    decoration: BoxDecoration(
                      color: ny.card,
                      borderRadius: BorderRadius.circular(14),
                      boxShadow: const [BoxShadow(color: Color(0x59000000), blurRadius: 60, offset: Offset(0, 20))],
                    ),
                    child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, mainAxisSize: MainAxisSize.min, children: [
                      Row(children: [
                        NyLogo(largeur: 32, surFondSombre: ny.sombre),
                        const SizedBox(width: 10),
                        NomMarque(taille: 17, couleur: ny.sombre ? Colors.white : Ny.navy900, couleurStock: ny.lien),
                      ]),
                      const SizedBox(height: 22),
                      if (retour != null)
                        Align(
                          alignment: Alignment.centerLeft,
                          child: InkWell(
                            onTap: retour,
                            child: Padding(
                              padding: const EdgeInsets.only(bottom: 10),
                              child: Text('‹ ${tr('Retour à la connexion')}',
                                  style: TextStyle(color: ny.lien, fontWeight: FontWeight.w600, fontSize: 13)),
                            ),
                          ),
                        ),
                      ...children,
                    ]),
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class TitreCarte extends StatelessWidget {
  const TitreCarte(this.titre, {super.key, this.sousTitre});
  final String titre;
  final String? sousTitre;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(bottom: 18),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(titre, style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w800)),
          if (sousTitre != null) ...[
            const SizedBox(height: 4),
            Text(sousTitre!, style: TextStyle(color: context.ny.muted, fontSize: 13, height: 1.45)),
          ],
        ]),
      );
}
