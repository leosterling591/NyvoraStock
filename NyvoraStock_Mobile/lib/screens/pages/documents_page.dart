import 'package:flutter/material.dart';

import '../../core/api.dart';
import '../../core/format.dart';
import '../../core/i18n.dart';
import '../../core/icons.dart';
import '../../core/models.dart';
import '../../core/natif.dart';
import '../../core/theme.dart';
import '../../state/app_state.dart';
import '../../widgets/common.dart';
import '../../widgets/dialogs.dart';
import 'mouvements_page.dart' show choisirProduit;
import 'produits_page.dart' show fmtSaisie;

class _TypeDocument {
  const _TypeDocument(this.cle, this.titre, this.description, this.fichier, this.icone,
      {this.prixAchat = false, this.totaux = true, this.detail = false, this.libelleClient = 'Client'});
  final String cle, titre, description, fichier, icone, libelleClient;
  final bool prixAchat, totaux, detail;
}

const _types = [
  _TypeDocument('proforma', 'Facture proforma', 'Devis pour un client avant commande.', 'facture_proforma.pdf', 'doc', detail: true),
  _TypeDocument('bordereau', 'Bordereau de livraison', 'Accompagne une livraison de marchandise.', 'bordereau_livraison.pdf', 'truck', totaux: false),
  _TypeDocument('facture-achat', "Facture d'achat", 'Justificatif d\'achat fournisseur.', 'facture_achat.pdf', 'file',
      prixAchat: true, detail: true, libelleClient: 'Fournisseur'),
  _TypeDocument('garantie', 'Certificat de garantie', 'Garantie remise au client.', 'certificat_garantie.pdf', 'check', totaux: false),
];

/// Documents commerciaux : PDF générés par le Poste Serveur, ouverts ou partagés depuis le téléphone.
class PageDocuments extends StatelessWidget {
  const PageDocuments({super.key});

  @override
  Widget build(BuildContext context) {
    final ny = context.ny;
    return ListView(padding: const EdgeInsets.fromLTRB(16, 18, 16, 30), children: [
      PageEntete(
        titre: tr('Documents commerciaux'),
        sousTitre: tr('Générez un vrai PDF, avec plusieurs lignes d\'articles et numérotation automatique.'),
      ),
      for (final t in _types)
        Panel(
          child: InkWell(
            onTap: () => Navigator.push(context, MaterialPageRoute<void>(builder: (_) => _EditeurDocument(type: t))),
            child: Row(children: [
              Container(
                width: 44,
                height: 44,
                alignment: Alignment.center,
                decoration: BoxDecoration(color: ny.blue100, borderRadius: BorderRadius.circular(10)),
                child: NyIcon(t.icone, taille: 20, couleur: ny.lien),
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(tr(t.titre), style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14.5)),
                  const SizedBox(height: 3),
                  Text(tr(t.description), style: TextStyle(color: ny.muted, fontSize: 12.5)),
                ]),
              ),
              NyIcon('chev', taille: 15, couleur: ny.muted),
            ]),
          ),
        ),
    ]);
  }
}

class _Ligne {
  _Ligne(String designation, num quantite, double prix)
      : designation = TextEditingController(text: designation),
        quantite = TextEditingController(text: '$quantite'),
        prix = TextEditingController(text: fmtSaisie(prix));
  final TextEditingController designation, quantite, prix;
  double get total => lireNombre(quantite.text) * lireNombre(prix.text);
  void liberer() {
    designation.dispose();
    quantite.dispose();
    prix.dispose();
  }
}

class _EditeurDocument extends StatefulWidget {
  const _EditeurDocument({required this.type});
  final _TypeDocument type;

  @override
  State<_EditeurDocument> createState() => _EditeurDocumentState();
}

class _EditeurDocumentState extends State<_EditeurDocument> {
  final _champs = {
    for (final c in ['clientNom', 'clientAdresse', 'clientSiege', 'clientBoitePostale', 'clientRccm', 'clientNiu', 'clientContribuable', 'clientTelephone', 'clientEmail', 'clientWeb'])
      c: TextEditingController(),
  };
  final _duree = TextEditingController(text: '12 mois');
  final List<_Ligne> _lignes = [];
  DateTime _date = DateTime.now();
  bool _detail = false, _identification = false;

  @override
  void dispose() {
    for (final c in _champs.values) {
      c.dispose();
    }
    _duree.dispose();
    for (final l in _lignes) {
      l.liberer();
    }
    super.dispose();
  }

  void _remplirDepuisClient(Client c) {
    setState(() {
      _champs['clientNom']!.text = c.nom;
      _champs['clientAdresse']!.text = c.siege;
      _champs['clientSiege']!.text = c.siege;
      _champs['clientBoitePostale']!.text = c.boitePostale;
      _champs['clientRccm']!.text = c.rccm;
      _champs['clientNiu']!.text = c.niu;
      _champs['clientContribuable']!.text = c.contribuable;
      _champs['clientTelephone']!.text = c.telephone;
      _champs['clientEmail']!.text = c.email;
      _champs['clientWeb']!.text = c.web;
    });
  }

  void _remplirDepuisFournisseur(Fournisseur f) {
    setState(() {
      _champs['clientNom']!.text = f.nom;
      _champs['clientAdresse']!.text = [f.adresse, f.ville].where((x) => x.isNotEmpty).join(', ');
      _champs['clientTelephone']!.text = f.telephone;
      _champs['clientEmail']!.text = f.email;
    });
  }

  Future<void> _ajouterProduit(AppState etat) async {
    final p = await choisirProduit(context, etat);
    if (p == null) return;
    setState(() => _lignes.add(_Ligne(p.nom, 1, widget.type.prixAchat ? p.prixAchat : p.prixVente)));
  }

  Future<void> _generer() async {
    final etat = AppScope.lire(context);
    final t = widget.type;
    if (_champs['clientNom']!.text.trim().isEmpty) {
      toast(tr('Le nom du client est requis.'), erreur: true);
      return;
    }
    final lignes = _lignes.where((l) => l.designation.text.trim().isNotEmpty).toList();
    if (lignes.isEmpty) {
      toast(tr('Ajoutez au moins une ligne.'), erreur: true);
      return;
    }
    final corps = {
      for (final e in _champs.entries) e.key: e.value.text.trim(),
      'dateEmission': dateCourte(_date),
      'detailTvaIr': t.detail && _detail,
      if (t.cle == 'garantie') 'dureeGarantie': _duree.text.trim(),
      'lignes': [
        for (final l in lignes)
          {'designation': l.designation.text.trim(), 'quantite': lireNombre(l.quantite.text) <= 0 ? 1 : lireNombre(l.quantite.text), 'prixUnitaire': lireNombre(l.prix.text)},
      ],
    };
    try {
      final octets = await etat.api.postFichier('/api/documents/${t.cle}', corps);
      final nom = t.fichier.replaceFirst('.pdf', '_${DateTime.now().millisecondsSinceEpoch}.pdf');
      final fichier = await Natif.ecrireDocument(nom, octets);
      if (!mounted) return;
      await ouvrirFeuille<void>(
        context,
        titre: tr('Document prêt.'),
        sousTitre: tr(t.titre),
        contenu: (c) => Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          BoutonNy(
            label: tr('Ouvrir / imprimer'),
            icone: 'eye',
            pleineLargeur: true,
            onPressed: () async {
              if (!await Natif.ouvrir(fichier)) toast(tr('Aucune application pour ouvrir un PDF : utilisez Partager.'), erreur: true);
            },
          ),
          const SizedBox(height: 10),
          BoutonNy(
            label: tr('Partager'),
            icone: 'share',
            style: StyleBouton.contour,
            pleineLargeur: true,
            onPressed: () => Natif.partager(fichier, titre: tr(t.titre)),
          ),
        ]),
      );
    } on ApiException catch (e) {
      toast(e.message, erreur: true);
    } catch (_) {
      toast(tr('Impossible d\'enregistrer le document sur le téléphone.'), erreur: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final etat = AppScope.of(context);
    final ny = context.ny;
    final t = widget.type;
    final total = _lignes.fold<double>(0, (s, l) => s + l.total);
    final tauxTva = (etat.configEntreprise['tauxTVA'] as num?)?.toDouble() ?? 0;
    return Scaffold(
      backgroundColor: ny.bg,
      appBar: AppBar(title: Text(tr(t.titre))),
      body: ListView(padding: const EdgeInsets.fromLTRB(16, 16, 16, 30), children: [
        Panel(
          titre: tr(t.libelleClient),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            if (t.prixAchat && etat.fournisseurs.isNotEmpty)
              ListeDeroulante<int>(
                label: tr('Choisir un fournisseur enregistré'),
                valeur: null,
                elements: [for (final f in etat.fournisseurs) (f.id, f.nom)],
                onChanged: (id) => _remplirDepuisFournisseur(etat.fournisseurs.firstWhere((f) => f.id == id)),
              )
            else if (!t.prixAchat && etat.clients.isNotEmpty)
              ListeDeroulante<int>(
                label: tr('Choisir un client enregistré'),
                valeur: null,
                elements: [for (final c in etat.clients) (c.id, c.nom)],
                onChanged: (id) => _remplirDepuisClient(etat.clients.firstWhere((c) => c.id == id)),
              ),
            ChampTexte(label: tr('Nom'), controleur: _champs['clientNom']!),
            ChampTexte(label: tr('Adresse'), controleur: _champs['clientAdresse']!),
            InkWell(
              onTap: () => setState(() => _identification = !_identification),
              child: Padding(
                padding: const EdgeInsets.symmetric(vertical: 6),
                child: Text('${_identification ? '▾' : '▸'} ${tr("Informations d'identification (facultatif)")}',
                    style: TextStyle(color: ny.lien, fontWeight: FontWeight.w600, fontSize: 12.5)),
              ),
            ),
            if (_identification) ...[
              ChampTexte(label: tr('Siège social'), controleur: _champs['clientSiege']!),
              ChampTexte(label: tr('Boîte postale'), controleur: _champs['clientBoitePostale']!),
              ChampTexte(label: 'RCCM', controleur: _champs['clientRccm']!),
              ChampTexte(label: 'NIU', controleur: _champs['clientNiu']!),
              ChampTexte(label: tr('Numéro contribuable'), controleur: _champs['clientContribuable']!),
              ChampTexte(label: tr('Téléphone'), controleur: _champs['clientTelephone']!, clavier: TextInputType.phone),
              ChampTexte(label: tr('Email'), controleur: _champs['clientEmail']!, clavier: TextInputType.emailAddress),
              ChampTexte(label: tr('Site web'), controleur: _champs['clientWeb']!),
            ],
          ]),
        ),
        Panel(
          titre: tr('Lignes du document'),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Champ(
              label: tr("Date d'émission"),
              child: OutlinedButton.icon(
                style: OutlinedButton.styleFrom(minimumSize: const Size(0, 46), alignment: Alignment.centerLeft),
                onPressed: () async {
                  final d = await showDatePicker(context: context, initialDate: _date, firstDate: DateTime(2015), lastDate: DateTime(2100));
                  if (d != null) setState(() => _date = d);
                },
                icon: NyIcon('calendar', taille: 16, couleur: ny.muted),
                label: Text(dateCourte(_date), style: const TextStyle(fontWeight: FontWeight.w500)),
              ),
            ),
            if (t.cle == 'garantie') ChampTexte(label: tr('Durée de garantie'), controleur: _duree),
            for (var i = 0; i < _lignes.length; i++)
              Container(
                key: ObjectKey(_lignes[i]),
                margin: const EdgeInsets.only(bottom: 10),
                padding: const EdgeInsets.fromLTRB(12, 10, 4, 0),
                decoration: BoxDecoration(color: ny.tintPanel, borderRadius: BorderRadius.circular(10), border: Border.all(color: ny.border)),
                child: Column(children: [
                  Row(children: [
                    Expanded(child: ChampTexte(label: '${tr('Désignation')} ${i + 1}', controleur: _lignes[i].designation)),
                    BoutonIcone('trash', onPressed: () {
                      final l = _lignes[i];
                      setState(() => _lignes.removeAt(i));
                      WidgetsBinding.instance.addPostFrameCallback((_) => l.liberer());
                    }),
                  ]),
                  Padding(
                    padding: const EdgeInsets.only(right: 8),
                    child: Row(children: [
                      Expanded(child: ChampNombre(label: tr('Quantité'), controleur: _lignes[i].quantite, decimal: true, onChanged: (_) => setState(() {}))),
                      const SizedBox(width: 10),
                      Expanded(
                        flex: 2,
                        child: ChampNombre(label: tr('Prix unitaire (FCFA)'), controleur: _lignes[i].prix, decimal: true, onChanged: (_) => setState(() {})),
                      ),
                    ]),
                  ),
                ]),
              ),
            Row(children: [
              Expanded(child: BoutonNy(label: tr('Choisir un produit'), icone: 'box', style: StyleBouton.contour, petit: true, onPressed: () => _ajouterProduit(etat))),
              const SizedBox(width: 8),
              Expanded(
                child: BoutonNy(
                  label: tr('Ajouter une ligne'),
                  icone: 'plus',
                  style: StyleBouton.contour,
                  petit: true,
                  onPressed: () => setState(() => _lignes.add(_Ligne('', 1, 0))),
                ),
              ),
            ]),
            if (t.totaux) ...[
              const SizedBox(height: 14),
              KvRow(label: tr('Montant total'), valeur: fmtFCFA(total), dernier: !t.detail),
              if (t.detail)
                SwitchListTile(
                  contentPadding: EdgeInsets.zero,
                  value: _detail,
                  onChanged: (v) => setState(() => _detail = v),
                  title: Text(tr('Détailler TVA et IR'), style: const TextStyle(fontSize: 13.5, fontWeight: FontWeight.w600)),
                  subtitle: tauxTva > 0 ? Text('TVA ${fmtSaisie(tauxTva)} %', style: TextStyle(fontSize: 12, color: ny.muted)) : null,
                ),
            ],
          ]),
        ),
        BoutonNy(label: tr('Générer le PDF'), icone: 'doc', pleineLargeur: true, onPressed: _generer),
      ]),
    );
  }
}
