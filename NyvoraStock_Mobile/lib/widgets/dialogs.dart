import 'package:flutter/material.dart';

import '../core/i18n.dart';
import '../core/icons.dart';
import '../core/theme.dart';
import 'common.dart';

final GlobalKey<ScaffoldMessengerState> cleMessager = GlobalKey<ScaffoldMessengerState>();

/// Message éphémère en bas de l'écran (classe .toast du poste).
void toast(String message, {bool erreur = false, Duration duree = const Duration(milliseconds: 2800)}) {
  final m = cleMessager.currentState;
  if (m == null) return;
  m
    ..hideCurrentSnackBar()
    ..showSnackBar(SnackBar(
      duration: erreur ? duree + const Duration(milliseconds: 1500) : duree,
      backgroundColor: erreur ? Ny.red600 : Ny.navy900,
      content: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Padding(
          padding: const EdgeInsets.only(top: 1),
          child: NyIcon(erreur ? 'alert' : 'check', taille: 17, couleur: Colors.white),
        ),
        const SizedBox(width: 9),
        Expanded(child: Text(message)),
      ]),
    ));
}

enum TonConfirmation { danger, avertissement, neutre }

/// Boîte de confirmation (classe .confirm-box) : icône, titre, message, Annuler / Confirmer.
Future<bool> confirmer(
  BuildContext context, {
  required String titre,
  String message = '',
  TonConfirmation ton = TonConfirmation.danger,
  String? libelleOk,
}) async {
  final ny = context.ny;
  final (icone, couleur, fond) = switch (ton) {
    TonConfirmation.danger => ('trash', Ny.red600, ny.sombre ? const Color(0xFF3A2020) : const Color(0xFFFBE7E5)),
    TonConfirmation.avertissement => ('bell', Ny.amber600, ny.sombre ? const Color(0xFF3A2E12) : const Color(0xFFFCF0DC)),
    TonConfirmation.neutre => ('check', ny.lien, ny.blue100),
  };
  final r = await showDialog<bool>(
    context: context,
    barrierColor: const Color(0x800E2039),
    builder: (c) => Dialog(
      insetPadding: const EdgeInsets.symmetric(horizontal: 24),
      child: Padding(
        padding: const EdgeInsets.fromLTRB(22, 24, 22, 20),
        child: Column(mainAxisSize: MainAxisSize.min, children: [
          Container(
            width: 52,
            height: 52,
            alignment: Alignment.center,
            decoration: BoxDecoration(color: fond, shape: BoxShape.circle),
            child: NyIcon(icone, taille: 24, couleur: couleur),
          ),
          const SizedBox(height: 16),
          Text(titre, textAlign: TextAlign.center, style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w800)),
          if (message.isNotEmpty) ...[
            const SizedBox(height: 8),
            Text(message, textAlign: TextAlign.center, style: TextStyle(fontSize: 13, color: ny.muted, height: 1.55)),
          ],
          const SizedBox(height: 22),
          Row(children: [
            Expanded(
              child: BoutonNy(label: tr('Annuler'), style: StyleBouton.contour, onPressed: () => Navigator.pop(c, false)),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: BoutonNy(
                label: libelleOk ?? tr(ton == TonConfirmation.danger ? 'Supprimer' : 'Confirmer'),
                style: ton == TonConfirmation.danger ? StyleBouton.rouge : StyleBouton.primaire,
                onPressed: () => Navigator.pop(c, true),
              ),
            ),
          ]),
        ]),
      ),
    ),
  );
  return r ?? false;
}

/// Formulaire en feuille modale (équivalent des fenêtres .modal du poste).
Future<T?> ouvrirFeuille<T>(
  BuildContext context, {
  required String titre,
  String? sousTitre,
  required Widget Function(BuildContext) contenu,
}) {
  return showModalBottomSheet<T>(
    context: context,
    isScrollControlled: true,
    useSafeArea: true,
    builder: (c) => Padding(
      padding: EdgeInsets.only(bottom: MediaQuery.viewInsetsOf(c).bottom),
      child: ConstrainedBox(
        constraints: BoxConstraints(maxHeight: MediaQuery.sizeOf(c).height * .92),
        child: SingleChildScrollView(
          padding: const EdgeInsets.fromLTRB(20, 0, 20, 22),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, mainAxisSize: MainAxisSize.min, children: [
            Text(titre, style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w800)),
            if (sousTitre != null) ...[
              const SizedBox(height: 4),
              Text(sousTitre, style: TextStyle(color: c.ny.muted, fontSize: 12.5, height: 1.4)),
            ],
            const SizedBox(height: 16),
            contenu(c),
          ]),
        ),
      ),
    ),
  );
}

/// Demande un court texte (ex. motif de rejet).
Future<String?> demanderTexte(BuildContext context, {required String titre, required String label, String? indice, String? ok}) {
  final c = TextEditingController();
  return ouvrirFeuille<String>(
    context,
    titre: titre,
    contenu: (ctx) => Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      ChampTexte(label: label, controleur: c, indice: indice, lignes: 3),
      const SizedBox(height: 4),
      BoutonNy(label: ok ?? tr('Confirmer'), onPressed: () => Navigator.pop(ctx, c.text.trim())),
    ]),
  );
}

/// Ligne de boutons Annuler / Enregistrer en bas des formulaires.
class ActionsFormulaire extends StatelessWidget {
  const ActionsFormulaire({super.key, required this.onValider, this.libelle, this.icone = 'check', this.style = StyleBouton.primaire});
  final Future<void> Function() onValider;
  final String? libelle;
  final String icone;
  final StyleBouton style;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(top: 6),
        child: Row(children: [
          Expanded(child: BoutonNy(label: tr('Annuler'), style: StyleBouton.contour, onPressed: () => Navigator.pop(context))),
          const SizedBox(width: 10),
          Expanded(flex: 2, child: BoutonNy(label: libelle ?? tr('Enregistrer'), icone: icone, style: style, onPressed: onValider)),
        ]),
      );
}

/// Texte d'erreur sous un champ (ex. #f-nom-erreur).
class ErreurChamp extends StatelessWidget {
  const ErreurChamp(this.message, {super.key});
  final String? message;

  @override
  Widget build(BuildContext context) => AnimatedSize(
        duration: const Duration(milliseconds: 180),
        child: message == null || message!.isEmpty
            ? const SizedBox(width: double.infinity)
            : Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: Text(message!, style: const TextStyle(color: Ny.red600, fontSize: 12.5, height: 1.4)),
              ),
      );
}
