import 'package:flutter_test/flutter_test.dart';
import 'package:nyvorastock/core/csv.dart';
import 'package:nyvorastock/core/format.dart';
import 'package:nyvorastock/core/search.dart';
import 'package:nyvorastock/core/storage.dart';
import 'package:nyvorastock/screens/licence_screen.dart';
import 'package:nyvorastock/widgets/charts.dart';

void main() {
  test('montants au format du poste (espace fine insécable)', () {
    expect(fmtFCFA(1234567), '1\u202F234\u202F567 FCFA');
    expect(fmtFCFA(0), '0 FCFA');
    expect(fmtFCFA(999.6), '1\u202F000 FCFA');
    expect(fmtFCFA(-2500), '-2\u202F500 FCFA');
  });

  test('niveaux de stock identiques à niveauProduit()', () {
    expect(niveauStock(0, 5, 50), NiveauStock.rupture);
    expect(niveauStock(2, 5, 50), NiveauStock.critique);
    expect(niveauStock(5, 5, 50), NiveauStock.faible);
    expect(niveauStock(50, 5, 50), NiveauStock.surstockage);
    expect(niveauStock(20, 5, 50), NiveauStock.normal);
  });

  test('recherche multi-mots insensible aux accents', () {
    final mots = motsDeRecherche('  Riz   BASMATI ');
    expect(correspondTousLesMots(['Basmati riz parfumé', 'Épicerie'], mots), isTrue);
    expect(correspondTousLesMots(['Riz rond'], mots), isFalse);
    expect(correspondTousLesMots(['Épicerie fine'], motsDeRecherche('epicerie')), isTrue);
  });

  test("adresse du serveur normalisée avec le port 8000 par défaut", () {
    expect(normaliserAdresse('http://192.168.1.10/'), '192.168.1.10:8000');
    expect(normaliserAdresse(' 192.168.1.10:8010 '), '192.168.1.10:8010');
    expect(normaliserAdresse(''), '');
  });

  test('clé de licence mise en forme pendant la saisie', () {
    final f = FormateurCleLicence();
    final r = f.formatEditUpdate(TextEditingValue.empty, const TextEditingValue(text: 'nyvr nyvr8k2mp9qt3xzrq7wt2mxp9zkqr5tna'));
    expect(r.text, 'NYVR-8K2M-P9QT-3XZR-Q7WT-2MXP-9ZKQ-R5TN-A');
  });

  test('pourcentages entiers dont la somme fait 100', () {
    final p = pourcentagesEntiers([1, 1, 1]);
    expect(p.reduce((a, b) => a + b), 100);
    expect(pourcentagesEntiers([5, 0]), [100, 0]);
  });

  test('CSV identique à l\'export du poste', () {
    expect(versCsv(['A', 'B'], [
      ['x"y', 3],
      [null, 'é'],
    ]), '\uFEFFA,B\r\n"x""y","3"\r\n"","é"');
  });
}
