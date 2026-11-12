import 'dart:async';

import 'package:flutter/material.dart';
import 'package:intl/date_symbol_data_local.dart';

import 'app.dart';
import 'core/icons.dart';
import 'core/storage.dart';
import 'state/app_state.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  // Réglages et formats de date (français et anglais seulement) lus en parallèle avant la première image.
  final (reglages, _) = await (Reglages.charger(), Future.wait([initializeDateFormatting('fr'), initializeDateFormatting('en')])).wait;
  runApp(NyvoraApp(etat: AppState(reglages)));
  unawaited(precacherIcones());
}
