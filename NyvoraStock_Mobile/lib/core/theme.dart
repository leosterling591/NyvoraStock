import 'package:flutter/material.dart';

/// Couleurs fixes de la marque (identiques aux variables CSS de nyvorastock.css).
abstract final class Ny {
  static const navy900 = Color(0xFF0B1B31);
  static const navy800 = Color(0xFF10263F);
  static const navy700 = Color(0xFF16324F);
  static const blue600 = Color(0xFF1D5FA3);
  static const blue500 = Color(0xFF2777C4);
  static const blue400 = Color(0xFF3F94D9);
  static const blueSky = Color(0xFF7FB2E8);
  static const green600 = Color(0xFF10805E);
  static const green500 = Color(0xFF17A57C);
  static const red600 = Color(0xFFC23B34);
  static const amber600 = Color(0xFFB9790C);
  static const purple600 = Color(0xFF6D3FC0);
  static const purple500 = Color(0xFF8257D6);
  static const teal = Color(0xFF17B6A7);
  static const tealClair = Color(0xFF3CD8C6);
  static const logoBleu = Color(0xFF5B93DB);
  static const logoMarine = Color(0xFF173A63);

  static const radius = 14.0;
}

/// Couleurs qui changent entre le mode clair et le mode sombre.
@immutable
class NyPalette extends ThemeExtension<NyPalette> {
  const NyPalette({
    required this.sombre,
    required this.bg,
    required this.bgAccent,
    required this.card,
    required this.border,
    required this.borderSoft,
    required this.text,
    required this.muted,
    required this.blue100,
    required this.tintBlue,
    required this.tintPanel,
    required this.tintGray,
    required this.tintHover,
    required this.pillRouge,
    required this.pillAmbre,
    required this.pillVert,
    required this.pillGris,
    required this.gauge,
    required this.titreNotif,
  });

  final bool sombre;
  final Color bg, bgAccent, card, border, borderSoft, text, muted, blue100;
  final Color tintBlue, tintPanel, tintGray, tintHover;
  final Color pillRouge, pillAmbre, pillVert, pillGris, gauge, titreNotif;

  static const clair = NyPalette(
    sombre: false,
    bg: Color(0xFFF1F4F9),
    bgAccent: Color(0xFFE7EDF6),
    card: Color(0xFFFFFFFF),
    border: Color(0xFFE2E8F1),
    borderSoft: Color(0xFFEEF1F6),
    text: Color(0xFF17222F),
    muted: Color(0xFF69748A),
    blue100: Color(0xFFE8F2FC),
    tintBlue: Color(0xFFEFF6FD),
    tintPanel: Color(0xFFF7FAFD),
    tintGray: Color(0xFFEDF1F6),
    tintHover: Color(0xFFF5F8FC),
    pillRouge: Color(0xFFFBE7E5),
    pillAmbre: Color(0xFFFBF0D8),
    pillVert: Color(0xFFE1F5EC),
    pillGris: Color(0xFFEDF1F6),
    gauge: Color(0xFFEDF0F4),
    titreNotif: Ny.navy900,
  );

  static const sombreP = NyPalette(
    sombre: true,
    bg: Color(0xFF0A111D),
    bgAccent: Color(0xFF0F1929),
    card: Color(0xFF141F33),
    border: Color(0xFF25374D),
    borderSoft: Color(0xFF223045),
    text: Color(0xFFE7EDF5),
    muted: Color(0xFF93A4B8),
    blue100: Color(0xFF173350),
    tintBlue: Color(0xFF1A2B41),
    tintPanel: Color(0xFF16223A),
    tintGray: Color(0xFF243447),
    tintHover: Color(0xFF1B2C42),
    pillRouge: Color(0xFF3A1E1C),
    pillAmbre: Color(0xFF3A2F14),
    pillVert: Color(0xFF123023),
    pillGris: Color(0xFF26364C),
    gauge: Color(0xFF223046),
    titreNotif: Color(0xFFE7EDF5),
  );

  /// Bleu des liens et des boutons secondaires, lisible sur les deux fonds.
  Color get lien => sombre ? Ny.blue400 : Ny.blue600;

  @override
  NyPalette copyWith() => this;

  @override
  NyPalette lerp(ThemeExtension<NyPalette>? other, double t) {
    if (other is! NyPalette) return this;
    Color m(Color a, Color b) => Color.lerp(a, b, t)!;
    return NyPalette(
      sombre: t < .5 ? sombre : other.sombre,
      bg: m(bg, other.bg),
      bgAccent: m(bgAccent, other.bgAccent),
      card: m(card, other.card),
      border: m(border, other.border),
      borderSoft: m(borderSoft, other.borderSoft),
      text: m(text, other.text),
      muted: m(muted, other.muted),
      blue100: m(blue100, other.blue100),
      tintBlue: m(tintBlue, other.tintBlue),
      tintPanel: m(tintPanel, other.tintPanel),
      tintGray: m(tintGray, other.tintGray),
      tintHover: m(tintHover, other.tintHover),
      pillRouge: m(pillRouge, other.pillRouge),
      pillAmbre: m(pillAmbre, other.pillAmbre),
      pillVert: m(pillVert, other.pillVert),
      pillGris: m(pillGris, other.pillGris),
      gauge: m(gauge, other.gauge),
      titreNotif: m(titreNotif, other.titreNotif),
    );
  }
}

extension NyContexte on BuildContext {
  NyPalette get ny => Theme.of(this).extension<NyPalette>()!;
}

ThemeData construireTheme({required bool sombre}) {
  final p = sombre ? NyPalette.sombreP : NyPalette.clair;
  final primaire = sombre ? Ny.blue400 : Ny.blue600;
  final scheme = ColorScheme(
    brightness: sombre ? Brightness.dark : Brightness.light,
    primary: primaire,
    onPrimary: Colors.white,
    primaryContainer: p.blue100,
    onPrimaryContainer: p.lien,
    secondary: Ny.green600,
    onSecondary: Colors.white,
    error: Ny.red600,
    onError: Colors.white,
    surface: p.card,
    onSurface: p.text,
    onSurfaceVariant: p.muted,
    outline: p.border,
    outlineVariant: p.borderSoft,
    surfaceContainerLowest: p.card,
    surfaceContainerLow: p.card,
    surfaceContainer: p.card,
    surfaceContainerHigh: p.card,
    surfaceContainerHighest: p.tintGray,
  );
  OutlineInputBorder bord(Color c, [double l = 1]) =>
      OutlineInputBorder(borderRadius: BorderRadius.circular(8), borderSide: BorderSide(color: c, width: l));
  final base = ThemeData(useMaterial3: true, colorScheme: scheme, fontFamily: 'Inter');
  final textes = base.textTheme.apply(bodyColor: p.text, displayColor: p.text, fontFamily: 'Inter');
  return base.copyWith(
    scaffoldBackgroundColor: p.bg,
    canvasColor: p.card,
    dividerColor: p.borderSoft,
    textTheme: textes,
    extensions: [p],
    splashFactory: InkRipple.splashFactory,
    appBarTheme: AppBarTheme(
      backgroundColor: p.card,
      foregroundColor: p.text,
      elevation: 0,
      scrolledUnderElevation: 0,
      surfaceTintColor: Colors.transparent,
      titleTextStyle: TextStyle(fontFamily: 'Inter', fontSize: 17, fontWeight: FontWeight.w800, color: p.text),
      shape: Border(bottom: BorderSide(color: p.border)),
    ),
    dividerTheme: DividerThemeData(color: p.borderSoft, thickness: 1, space: 1),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: p.card,
      isDense: true,
      contentPadding: const EdgeInsets.symmetric(horizontal: 12, vertical: 13),
      hintStyle: TextStyle(color: p.muted.withValues(alpha: .75), fontSize: 14),
      labelStyle: TextStyle(color: p.muted, fontSize: 14),
      floatingLabelStyle: TextStyle(color: primaire, fontWeight: FontWeight.w600),
      border: bord(p.border),
      enabledBorder: bord(p.border),
      focusedBorder: bord(Ny.blue400, 2),
      errorBorder: bord(Ny.red600),
      focusedErrorBorder: bord(Ny.red600, 2),
      errorStyle: const TextStyle(color: Ny.red600, fontSize: 12),
      prefixIconColor: p.muted,
      suffixIconColor: p.muted,
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        backgroundColor: Ny.blue600,
        foregroundColor: Colors.white,
        disabledBackgroundColor: Ny.blue600.withValues(alpha: .55),
        disabledForegroundColor: Colors.white,
        minimumSize: const Size(0, 46),
        padding: const EdgeInsets.symmetric(horizontal: 18),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8)),
        textStyle: const TextStyle(fontFamily: 'Inter', fontSize: 14, fontWeight: FontWeight.w700),
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        foregroundColor: p.text,
        backgroundColor: p.card,
        minimumSize: const Size(0, 46),
        padding: const EdgeInsets.symmetric(horizontal: 16),
        side: BorderSide(color: p.border),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8)),
        textStyle: const TextStyle(fontFamily: 'Inter', fontSize: 14, fontWeight: FontWeight.w700),
      ),
    ),
    textButtonTheme: TextButtonThemeData(
      style: TextButton.styleFrom(
        foregroundColor: p.lien,
        textStyle: const TextStyle(fontFamily: 'Inter', fontSize: 13.5, fontWeight: FontWeight.w600),
      ),
    ),
    checkboxTheme: CheckboxThemeData(
      fillColor: WidgetStateProperty.resolveWith((s) => s.contains(WidgetState.selected) ? Ny.blue600 : Colors.transparent),
      side: BorderSide(color: p.muted, width: 1.5),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(4)),
    ),
    switchTheme: SwitchThemeData(
      thumbColor: WidgetStateProperty.resolveWith((s) => s.contains(WidgetState.selected) ? Colors.white : p.muted),
      trackColor: WidgetStateProperty.resolveWith((s) => s.contains(WidgetState.selected) ? Ny.blue500 : p.tintGray),
      trackOutlineColor: WidgetStateProperty.resolveWith((s) => s.contains(WidgetState.selected) ? Ny.blue500 : p.border),
    ),
    dialogTheme: DialogThemeData(
      backgroundColor: p.card,
      surfaceTintColor: Colors.transparent,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
      titleTextStyle: TextStyle(fontFamily: 'Inter', fontSize: 16.5, fontWeight: FontWeight.w800, color: p.text),
      contentTextStyle: TextStyle(fontFamily: 'Inter', fontSize: 13.5, color: p.muted, height: 1.5),
    ),
    bottomSheetTheme: BottomSheetThemeData(
      backgroundColor: p.card,
      surfaceTintColor: Colors.transparent,
      showDragHandle: true,
      dragHandleColor: p.border,
      shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(18))),
    ),
    popupMenuTheme: PopupMenuThemeData(
      color: p.card,
      surfaceTintColor: Colors.transparent,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10), side: BorderSide(color: p.border)),
      textStyle: TextStyle(fontFamily: 'Inter', fontSize: 14, color: p.text),
    ),
    snackBarTheme: SnackBarThemeData(
      behavior: SnackBarBehavior.floating,
      backgroundColor: Ny.navy900,
      contentTextStyle: const TextStyle(fontFamily: 'Inter', fontSize: 13.5, fontWeight: FontWeight.w600, color: Colors.white, height: 1.4),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(9)),
      insetPadding: const EdgeInsets.fromLTRB(16, 0, 16, 18),
    ),
    navigationBarTheme: NavigationBarThemeData(
      backgroundColor: p.card,
      surfaceTintColor: Colors.transparent,
      indicatorColor: p.blue100,
      height: 66,
      elevation: 0,
      labelTextStyle: WidgetStateProperty.resolveWith((s) => TextStyle(
            fontFamily: 'Inter',
            fontSize: 11.5,
            fontWeight: s.contains(WidgetState.selected) ? FontWeight.w700 : FontWeight.w500,
            color: s.contains(WidgetState.selected) ? p.lien : p.muted,
          )),
    ),
    drawerTheme: const DrawerThemeData(backgroundColor: Ny.navy900, surfaceTintColor: Colors.transparent, width: 300),
    progressIndicatorTheme: ProgressIndicatorThemeData(color: Ny.blue500, linearTrackColor: p.gauge),
    tooltipTheme: TooltipThemeData(
      decoration: BoxDecoration(color: Ny.navy900, borderRadius: BorderRadius.circular(6)),
      textStyle: const TextStyle(fontFamily: 'Inter', fontSize: 12, color: Colors.white),
    ),
    segmentedButtonTheme: SegmentedButtonThemeData(
      style: ButtonStyle(
        backgroundColor: WidgetStateProperty.resolveWith((s) => s.contains(WidgetState.selected) ? Ny.blue500 : p.card),
        foregroundColor: WidgetStateProperty.resolveWith((s) => s.contains(WidgetState.selected) ? Colors.white : p.muted),
        side: WidgetStatePropertyAll(BorderSide(color: p.border)),
        textStyle: const WidgetStatePropertyAll(TextStyle(fontFamily: 'Inter', fontSize: 13, fontWeight: FontWeight.w600)),
        shape: WidgetStatePropertyAll(RoundedRectangleBorder(borderRadius: BorderRadius.circular(8))),
      ),
    ),
    listTileTheme: ListTileThemeData(iconColor: p.muted, textColor: p.text),
  );
}
