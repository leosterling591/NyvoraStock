import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:nyvorastock/core/csv.dart';
import 'package:nyvorastock/core/format.dart';
import 'package:nyvorastock/core/models.dart';
import 'package:nyvorastock/core/search.dart';
import 'package:nyvorastock/core/storage.dart';
import 'package:nyvorastock/screens/licence_screen.dart';
import 'package:nyvorastock/state/donnees.dart';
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

  test('normalisation rapide identique à la version lettre par lettre', () {
    expect(normaliserTexte('Riz BASMATI 5kg'), 'riz basmati 5kg');
    expect(normaliserTexte('Épicerie Fine — Crème brûlée'), 'epicerie fine — creme brulee');
    expect(normaliserTexte('Œufs & Cœur'), 'oeufs & coeur');
    expect(normaliserTexte('Ça 🍚 marche'), 'ca 🍚 marche');
    expect(normaliserTexte(null), '');
  });

  test('recherche sur clé précalculée', () {
    final produits = [
      Produit.fromJson({'id': 1, 'nom': 'Riz basmati', 'categorie': 'Épicerie', 'fournisseur': 'Sodéco'}),
      Produit.fromJson({'id': 2, 'nom': 'Huile', 'categorie': 'Épicerie', 'fournisseur': 'Azur'}),
    ];
    expect(filtrerParCle(produits, 'EPICERIE sodeco', (p) => p.cleRecherche).map((p) => p.id), [1]);
    expect(filtrerParCle(produits, '  ', (p) => p.cleRecherche).length, 2);
  });

  test('décodage des réponses du serveur, en isolat au-delà de 48 Ko', () async {
    final produits = jsonEncode([
      for (var i = 0; i < 600; i++) {'id': i, 'nom': 'Produit $i', 'categorie': 'Cat', 'quantite': i, 'prixAchat': 100, 'prixVente': 150},
    ]);
    expect(produits.length, greaterThan(48 * 1024));
    final d = await decoderSources({
      Source.produits: produits,
      Source.dashboard: '{"totalMouvements": 12, "valeurVentesTotal": 3500}',
      Source.clients: 'pas du json',
    });
    expect(d.produits!.length, 600);
    expect(d.produits![599].valeurAchat, 59900);
    expect(d.stats!.totalMouvements, 12);
    expect(d.clients, isNull);
    expect(d.categories, isNull);
  });

  test('copie locale : relue pour le même compte uniquement, effacée à la demande', () async {
    final dossier = await Directory.systemTemp.createTemp('nyvora_cache_');
    try {
      final cache = CacheDonnees(Directory('${dossier.path}/cache'));
      await cache.ecrire('192.168.1.10:8000|admin', {Source.categories: '[{"id": 1, "nom": "Boissons"}]'});
      final relue = await cache.lire('192.168.1.10:8000|admin');
      expect(relue!.$1.categories!.single.nom, 'Boissons');
      expect(relue.$2[Source.categories], '[{"id": 1, "nom": "Boissons"}]');
      expect(await cache.lire('192.168.1.10:8000|caisse'), isNull);
      await cache.ecrire('192.168.1.10:8000|caisse', {Source.alertes: '[]'});
      expect((await cache.lire('192.168.1.10:8000|caisse'))!.$2.keys, [Source.alertes]);
      await cache.vider();
      expect(await cache.lire('192.168.1.10:8000|caisse'), isNull);
    } finally {
      await dossier.delete(recursive: true);
    }
  });
}
