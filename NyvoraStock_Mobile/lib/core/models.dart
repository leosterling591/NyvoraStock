import 'format.dart';
import 'search.dart';

String _s(Object? v) => v == null ? '' : '$v';
int _i(Object? v) => v is num ? v.toInt() : int.tryParse('$v') ?? 0;
double _d(Object? v) => v is num ? v.toDouble() : double.tryParse('$v') ?? 0;
bool _b(Object? v) => v == true || v == 1 || v == '1' || v == 'true';
List<Map<String, dynamic>> _liste(Object? v) =>
    v is List ? v.whereType<Map>().map((m) => Map<String, dynamic>.from(m)).toList() : const [];

class Produit {
  Produit.fromJson(Map<String, dynamic> j)
      : id = _i(j['id']),
        nom = _s(j['nom']),
        categorie = _s(j['categorie']),
        fournisseur = _s(j['fournisseur']),
        quantite = _i(j['quantite']),
        prixAchat = _d(j['prixAchat']),
        prixVente = _d(j['prixVente']),
        quantiteMin = _i(j['quantiteMin']),
        quantiteMax = _i(j['quantiteMax']),
        dateAjout = _s(j['dateAjout']),
        dateMaj = _s(j['dateMaj']),
        version = _i(j['version']),
        cleRecherche = normaliserTexte('${_s(j['nom'])} ${_s(j['categorie'])} ${_s(j['fournisseur'])}');

  final int id, quantite, quantiteMin, quantiteMax, version;
  final String nom, categorie, fournisseur, dateAjout, dateMaj;
  final double prixAchat, prixVente;

  /// Nom, catégorie et fournisseur sans accents ni majuscules.
  final String cleRecherche;

  NiveauStock get niveau => niveauStock(quantite, quantiteMin, quantiteMax);
  double get valeurAchat => prixAchat * quantite;
  double get valeurVente => prixVente * quantite;
}

class Categorie {
  Categorie.fromJson(Map<String, dynamic> j)
      : id = _i(j['id']),
        nom = _s(j['nom']),
        description = _s(j['description']);
  final int id;
  final String nom, description;
}

class LigneCatalogue {
  LigneCatalogue.fromJson(Map<String, dynamic> j)
      : nom = _s(j['nom']),
        quantite = _i(j['quantite']),
        prixUnitaire = _d(j['prixUnitaire']);
  final String nom;
  final int quantite;
  final double prixUnitaire;
}

class Fournisseur {
  Fournisseur.fromJson(Map<String, dynamic> j)
      : id = _i(j['id']),
        nom = _s(j['nom']),
        telephone = _s(j['telephone']),
        email = _s(j['email']),
        adresse = _s(j['adresse']),
        ville = _s(j['ville']),
        catalogue = _liste(j['produits']).map(LigneCatalogue.fromJson).toList(),
        produitsLies = _liste(j['produitsLies']),
        cleRecherche = normaliserTexte('${_s(j['nom'])} ${_s(j['ville'])} ${_s(j['telephone'])}');
  final int id;
  final String nom, telephone, email, adresse, ville;
  final List<LigneCatalogue> catalogue;
  final List<Map<String, dynamic>> produitsLies;

  /// Nom, ville et téléphone sans accents ni majuscules.
  final String cleRecherche;

  double get valeurCatalogue => catalogue.fold(0, (s, l) => s + l.prixUnitaire * l.quantite);
}

class LigneClient {
  LigneClient.fromJson(Map<String, dynamic> j)
      : nom = _s(j['nom']),
        quantite = _i(j['quantite']) == 0 ? 1 : _i(j['quantite']),
        montant = _d(j['montant']),
        montantPaye = _d(j['montantPaye']),
        dateHeure = _s(j['dateHeure']);
  final String nom, dateHeure;
  final int quantite;
  final double montant, montantPaye;

  double get reste => montant - montantPaye;
  bool get solde => montantPaye >= montant;
}

class Client {
  Client.fromJson(Map<String, dynamic> j)
      : id = _i(j['id']),
        nom = _s(j['nom']),
        type = _s(j['type']).isEmpty ? 'Client' : _s(j['type']),
        siege = _s(j['siege']),
        boitePostale = _s(j['boitePostale']),
        rccm = _s(j['rccm']),
        niu = _s(j['niu']),
        contribuable = _s(j['contribuable']),
        telephone = _s(j['telephone']),
        email = _s(j['email']),
        web = _s(j['web']),
        lignes = _liste(j['produits']).map(LigneClient.fromJson).toList(),
        cleRecherche = normaliserTexte(_s(j['nom']));
  final int id;
  final String nom, type, siege, boitePostale, rccm, niu, contribuable, telephone, email, web;
  final List<LigneClient> lignes;

  /// Nom sans accents ni majuscules.
  final String cleRecherche;

  double get totalDu => _totaux.$1;
  double get totalPaye => _totaux.$2;
  double get reste => totalDu - totalPaye;

  // Calculés une seule fois : la liste des clients les affiche pour chaque fiche à chaque reconstruction.
  late final (double, double) _totaux = lignes.fold((0.0, 0.0), (t, l) => (t.$1 + l.montant, t.$2 + l.montantPaye));

  Map<String, dynamic> versJson() => {
        'nom': nom, 'type': type, 'siege': siege, 'boitePostale': boitePostale, 'rccm': rccm,
        'niu': niu, 'contribuable': contribuable, 'telephone': telephone, 'email': email, 'web': web,
      };
}

class Mouvement {
  Mouvement.fromJson(Map<String, dynamic> j)
      : id = _i(j['id']),
        dateHeure = _s(j['dateHeure']),
        type = _s(j['type']),
        produitId = _i(j['produitId']),
        produitNom = _s(j['produitNom']),
        categorie = _s(j['categorie']),
        quantite = _i(j['quantite']),
        fournisseur = _s(j['fournisseur']),
        coutTotal = _d(j['coutTotal']),
        motif = _s(j['motif']),
        utilisateur = _s(j['utilisateur']),
        prixAchatUnitaire = _d(j['prixAchatUnitaire']),
        prixVenteUnitaire = _d(j['prixVenteUnitaire']),
        ordre = j['ordre'] is num ? (j['ordre'] as num).toInt() : null;
  final int id, produitId, quantite;
  final int? ordre;
  final String dateHeure, type, produitNom, categorie, fournisseur, motif, utilisateur;
  final double coutTotal, prixAchatUnitaire, prixVenteUnitaire;

  bool get entree => type == 'ENTREE';
  double get valeurVente => prixVenteUnitaire * quantite;
}

class Alerte {
  Alerte.fromJson(Map<String, dynamic> j)
      : id = _i(j['id']),
        dateHeure = _s(j['dateHeure']),
        niveau = _s(j['niveau']),
        produitId = _i(j['produitId']),
        produitNom = _s(j['produitNom']),
        message = _s(j['message']),
        statut = _s(j['statut']);
  final int id, produitId;
  final String dateHeure, niveau, produitNom, message, statut;
  bool get active => statut == 'ACTIVE';
}

class NotificationNy {
  NotificationNy.fromJson(Map<String, dynamic> j)
      : id = _i(j['id']),
        dateHeure = _s(j['dateHeure']),
        categorie = _s(j['categorie']),
        type = _s(j['type']),
        titre = _s(j['titre']),
        message = _s(j['message']),
        lu = _b(j['lu']),
        lien = _s(j['lien']);
  final int id;
  final String dateHeure, categorie, type, titre, message, lien;
  final bool lu;
}

class Compte {
  Compte.fromJson(Map<String, dynamic> j)
      : id = _i(j['id']),
        username = _s(j['username']),
        role = _s(j['role']),
        email = _s(j['email']),
        dateCreation = _s(j['dateCreation']);
  final int id;
  final String username, role, email, dateCreation;
}

class Demande {
  Demande.fromJson(Map<String, dynamic> j)
      : id = _i(j['id']),
        type = _s(j['type']),
        username = _s(j['username']),
        role = _s(j['role']),
        email = _s(j['email']),
        statut = _s(j['statut']),
        dateCreation = _s(j['dateCreation']),
        dateTraitement = _s(j['dateTraitement']),
        traitePar = _s(j['traitePar']);
  final int id;
  final String type, username, role, email, statut, dateCreation, dateTraitement, traitePar;
  bool get enAttente => statut == 'EN_ATTENTE';
  bool get inscription => type == 'INSCRIPTION';
}

class StatsTableauDeBord {
  const StatsTableauDeBord({this.totalMouvements = 0, this.valeurVentesTotal = 0});
  StatsTableauDeBord.fromJson(Map<String, dynamic> j)
      : totalMouvements = _i(j['totalMouvements']),
        valeurVentesTotal = _d(j['valeurVentesTotal']);
  final int totalMouvements;
  final double valeurVentesTotal;
}

class LicenceEtat {
  LicenceEtat.fromJson(Map<String, dynamic> j)
      : statut = _s(j['statut']).isEmpty ? 'absente' : _s(j['statut']),
        illimitee = _b(j['illimitee']),
        joursRestants = j['joursRestants'] is num ? (j['joursRestants'] as num).toInt() : null,
        dateExpiration = j['dateExpiration']?.toString(),
        cleMasquee = j['cleMasquee']?.toString(),
        portee = _s(j['portee']);
  final String statut, portee;
  final bool illimitee;
  final int? joursRestants;
  final String? dateExpiration, cleMasquee;
  bool get active => statut == 'active';
}

class Sauvegarde {
  Sauvegarde.fromJson(Map<String, dynamic> j)
      : nom = _s(j['nom']),
        tailleKo = _d(j['tailleKo']),
        dateHeure = _s(j['dateHeure']);
  final String nom, dateHeure;
  final double tailleKo;
}

class EntreeJournal {
  EntreeJournal.fromJson(Map<String, dynamic> j)
      : dateHeure = _s(j['dateHeure']),
        utilisateur = _s(j['utilisateur']),
        action = _s(j['action']),
        details = _s(j['details'] ?? j['detail']);
  final String dateHeure, utilisateur, action, details;
}
