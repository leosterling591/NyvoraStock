import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import 'i18n.dart';
import 'theme.dart';

/// Espace fine insécable, séparateur de milliers utilisé par fmtFCFA (07-formatage.js).
const String espaceFine = '\u202F';

String fmtNombre(num? n) {
  final v = (n ?? 0).round();
  final s = v.abs().toString().replaceAllMapped(RegExp(r'\B(?=(\d{3})+(?!\d))'), (_) => espaceFine);
  return v < 0 ? '-$s' : s;
}

String fmtFCFA(num? n) => '${fmtNombre(n)} FCFA';

/// Montant court pour les graphiques (ex. 1,2 M, 850 k).
String fmtCourt(num v) {
  final a = v.abs();
  if (a >= 1e9) return '${_decimale(v / 1e9)} Md';
  if (a >= 1e6) return '${_decimale(v / 1e6)} M';
  if (a >= 1e3) return '${(v / 1e3).round()} k';
  return fmtNombre(v);
}

String _decimale(num v) {
  final t = v.toStringAsFixed(1);
  return (t.endsWith('.0') ? t.substring(0, t.length - 2) : t).replaceAll('.', ',');
}

String deuxChiffres(int v) => v.toString().padLeft(2, '0');

/// "JJ/MM/AAAA HH:MM:SS", le format des dates de l'API.
String nowStr([DateTime? d]) {
  final x = d ?? DateTime.now();
  return '${deuxChiffres(x.day)}/${deuxChiffres(x.month)}/${x.year} '
      '${deuxChiffres(x.hour)}:${deuxChiffres(x.minute)}:${deuxChiffres(x.second)}';
}

String dateIso(DateTime d) => '${d.year}-${deuxChiffres(d.month)}-${deuxChiffres(d.day)}';

String dateCourte(DateTime d) => '${deuxChiffres(d.day)}/${deuxChiffres(d.month)}/${d.year}';

DateTime? lireDateHeure(String? s) {
  if (s == null) return null;
  final m = RegExp(r'^(\d{2})/(\d{2})/(\d{4})(?:\s+(\d{2}):(\d{2})(?::(\d{2}))?)?').firstMatch(s.trim());
  if (m == null) return DateTime.tryParse(s);
  return DateTime(int.parse(m[3]!), int.parse(m[2]!), int.parse(m[1]!), int.parse(m[4] ?? '0'),
      int.parse(m[5] ?? '0'), int.parse(m[6] ?? '0'));
}

/// "à l'instant", "il y a 5 min", ... comme la liste des notifications.
String dateRelative(String? s) {
  final d = lireDateHeure(s);
  if (d == null) return s ?? '';
  final diff = DateTime.now().difference(d);
  if (diff.inSeconds < 60) return enAnglais ? 'just now' : "à l'instant";
  if (diff.inMinutes < 60) return enAnglais ? '${diff.inMinutes} min ago' : 'il y a ${diff.inMinutes} min';
  if (diff.inHours < 24) return enAnglais ? '${diff.inHours} h ago' : 'il y a ${diff.inHours} h';
  return enAnglais
      ? '${dateCourte(d)} at ${deuxChiffres(d.hour)}:${deuxChiffres(d.minute)}'
      : '${dateCourte(d)} à ${deuxChiffres(d.hour)}:${deuxChiffres(d.minute)}';
}

/// Date ISO (licences) -> "9 novembre 2026".
String fmtDateLongue(String? iso) {
  if (iso == null || iso.isEmpty) return '—';
  final d = DateTime.tryParse(iso);
  if (d == null) return iso;
  return DateFormat('d MMMM y', enAnglais ? 'en' : 'fr').format(d.toLocal());
}

String initiales(String nom) {
  final t = nom.trim();
  if (t.isEmpty) return '?';
  return t.substring(0, t.length >= 2 ? 2 : 1).toUpperCase();
}

String pluriel(int n, String singulier, [String? plurielTexte]) =>
    '$n ${n > 1 ? (plurielTexte ?? '${singulier}s') : singulier}';

// ---------------------------------------------------------------
// Niveaux de stock (niveauProduit dans 07-formatage.js)
// ---------------------------------------------------------------
enum Ton { rouge, ambre, vert, bleu, gris }

enum NiveauStock { rupture, critique, faible, surstockage, normal }

NiveauStock niveauStock(int quantite, int quantiteMin, int quantiteMax) {
  if (quantite <= 0) return NiveauStock.rupture;
  if (quantite <= quantiteMin * 0.5) return NiveauStock.critique;
  if (quantite <= quantiteMin) return NiveauStock.faible;
  if (quantite >= quantiteMax) return NiveauStock.surstockage;
  return NiveauStock.normal;
}

extension NiveauStockTexte on NiveauStock {
  String get code => const {
        NiveauStock.rupture: 'RUPTURE',
        NiveauStock.critique: 'STOCK_CRITIQUE',
        NiveauStock.faible: 'STOCK_FAIBLE',
        NiveauStock.surstockage: 'SURSTOCKAGE',
        NiveauStock.normal: 'NORMAL',
      }[this]!;

  String get libelle => libelleNiveau(code);

  Ton get ton => switch (this) {
        NiveauStock.rupture || NiveauStock.critique => Ton.rouge,
        NiveauStock.faible => Ton.ambre,
        NiveauStock.surstockage => Ton.bleu,
        NiveauStock.normal => Ton.vert,
      };
}

String libelleNiveau(String code) => tr(const {
      'RUPTURE': 'Rupture',
      'STOCK_CRITIQUE': 'Stock critique',
      'STOCK_FAIBLE': 'Stock faible',
      'SURSTOCKAGE': 'Surstockage',
      'REAPPROVISIONNEMENT': 'Réappro.',
      'NORMAL': 'Normal',
    }[code] ??
    code);

Ton tonNiveau(String code) => switch (code) {
      'RUPTURE' || 'STOCK_CRITIQUE' => Ton.rouge,
      'STOCK_FAIBLE' => Ton.ambre,
      'SURSTOCKAGE' => Ton.bleu,
      _ => Ton.gris,
    };

Color couleurTon(Ton t) => switch (t) {
      Ton.rouge => Ny.red600,
      Ton.ambre => Ny.amber600,
      Ton.bleu => Ny.blue500,
      Ton.vert => Ny.green500,
      Ton.gris => const Color(0xFF8A96AA),
    };
