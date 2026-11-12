import 'package:flutter/foundation.dart';

import 'i18n_en.dart';

/// Langue de l'interface ("fr" ou "en"), comme le sélecteur de langue du poste.
final ValueNotifier<String> langue = ValueNotifier<String>('fr');

bool get enAnglais => langue.value == 'en';

/// Texte de l'interface : le français sert de clé, comme dans 32-i18n.js.
String tr(String fr) {
  if (langue.value != 'en') return fr;
  return _enMobile[fr] ?? i18nEnWeb[fr] ?? fr;
}

/// Texte avec variables : `trf('{n} produit(s)', {'n': 3})`.
String trf(String fr, Map<String, Object?> valeurs) {
  var t = tr(fr);
  valeurs.forEach((k, v) => t = t.replaceAll('{$k}', '${v ?? ''}'));
  return t;
}

/// Traductions propres à l'application mobile (absentes du poste ordinateur).
const Map<String, String> _enMobile = {
  'Accueil': 'Home',
  'Plus': 'More',
  'Mouvements': 'Movements',
  'Connexion au serveur': 'Server connection',
  'Adresse du serveur': 'Server address',
  'Nom de cet appareil': 'Name of this device',
  'Tester et continuer': 'Test and continue',
  'Le Poste Serveur répond.': 'The server computer is responding.',
  'Saisissez l\'adresse du serveur.': 'Enter the server address.',
  'Ce téléphone se connecte au Poste Serveur NyvoraStock de votre réseau (Wi-Fi), exactement comme un Poste Client.':
      'This phone connects to the NyvoraStock server computer on your network (Wi-Fi), exactly like a client computer.',
  'Adresse affichée sur le Poste Serveur, dans Gestion des comptes (ex. 192.168.1.10:8000).':
      'Address shown on the server computer, in Account management (e.g. 192.168.1.10:8000).',
  'Le téléphone et le Poste Serveur doivent être connectés au même réseau Wi-Fi.':
      'The phone and the server computer must be connected to the same Wi-Fi network.',
  'Serveur injoignable : vérifiez l\'adresse et que le téléphone est sur le même Wi-Fi que le Poste Serveur.':
      'Server unreachable: check the address and that the phone is on the same Wi-Fi as the server computer.',
  'Poste Serveur injoignable. Nouvelle tentative automatique…': 'Server computer unreachable. Retrying automatically…',
  'Activez la licence de ce téléphone': 'Activate the licence of this phone',
  'Chaque appareil du réseau utilise sa propre clé de licence, avec sa propre durée. Entrez la clé de ce téléphone pour continuer.':
      'Each device on the network uses its own licence key, with its own duration. Enter this phone\'s key to continue.',
  'Pas encore de clé pour ce téléphone ? Envoyez son empreinte à votre fournisseur :':
      'No key for this phone yet? Send its fingerprint to your supplier:',
  'Changer de serveur': 'Change server',
  'Copier': 'Copy',
  'Copié !': 'Copied!',
  'Activation…': 'Activating…',
  'Licence activée.': 'Licence activated.',
  'Réessayer': 'Retry',
  'Données actualisées.': 'Data refreshed.',
  'Partager': 'Share',
  'Ouvrir / imprimer': 'Open / print',
  'Document prêt.': 'Document ready.',
  'Génération du document…': 'Generating document…',
  'Mode sombre': 'Dark mode',
  'Langue': 'Language',
  'Ce téléphone': 'This phone',
  'Licence de ce téléphone': 'Licence of this phone',
  'Version': 'Version',
  'À propos': 'About',
  'Tout voir': 'See all',
  'Rechercher': 'Search',
  'Filtrer': 'Filter',
  'Effacer les filtres': 'Clear filters',
  'Charger plus': 'Load more',
  'Plus récents': 'Most recent',
  'Nouveaux mouvements': 'New movements',
  'Reste': 'Remaining',
  'Soldé': 'Paid',
  'Fermer': 'Close',
  'Enregistrer': 'Save',
  'Supprimer': 'Delete',
  'Modifier': 'Edit',
  'Détails': 'Details',
  'Total dû': 'Total due',
  'Payé': 'Paid',
  'Statut': 'Status',
  'Entrée': 'Entry',
  'Sortie': 'Exit',
  'Entrées': 'Entries',
  'Sorties': 'Exits',
  'Session expirée. Merci de vous reconnecter.': 'Session expired. Please log in again.',
  'Impossible de joindre le serveur NyvoraStock.': 'Unable to reach the NyvoraStock server.',
  'Appuyez encore pour quitter.': 'Press again to exit.',
  'Ligne à régler': 'Line to settle',
  'Montant payé (FCFA)': 'Amount paid (FCFA)',
  'Montant dû (FCFA)': 'Amount due (FCFA)',
  'Paiement enregistré.': 'Payment recorded.',
  'Ligne ajoutée.': 'Line added.',
  'Ligne supprimée.': 'Line deleted.',
  'Ligne mise à jour.': 'Line updated.',
  'Produits livrés à l\'entreprise': 'Products delivered to the company',
  'Catalogue produits fournis': 'Supplied products catalogue',
  'Nouvelle ligne': 'New line',
  'Désignation': 'Description',
  'Prix unitaire (FCFA)': 'Unit price (FCFA)',
  'Lignes du document': 'Document lines',
  'Ajouter une ligne': 'Add a line',
  'Générer le PDF': 'Generate PDF',
  'Ajoutez au moins une ligne.': 'Add at least one line.',
  'Le nom du client est requis.': 'The client name is required.',
  'Choisir un client enregistré': 'Choose a saved client',
  'Choisir un produit': 'Choose a product',
  'Date d\'émission': 'Issue date',
  'Durée de garantie': 'Warranty period',
  'Détailler TVA et IR': 'Detail VAT and IR',
  'Postes connectés': 'Connected devices',
  'En ligne': 'Online',
  'Hors ligne': 'Offline',
  'Vous': 'You',
  'Nouvelle conversation': 'New conversation',
  'Conversations': 'Conversations',
  'Écrivez votre question...': 'Write your question...',
  'Envoyer': 'Send',
  'L\'assistant réfléchit...': 'The assistant is thinking...',
};
