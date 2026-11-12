import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../../core/api.dart';
import '../../core/i18n.dart';
import '../../core/icons.dart';
import '../../core/theme.dart';
import '../../state/app_state.dart';
import '../../widgets/common.dart';
import '../../widgets/dialogs.dart';

const _accueils = [
  "Posez une première question, par exemple : « Quels produits sont en rupture ? » ou « Quel client me doit le plus d'argent ? »",
  'Ravi de vous retrouver ! Que puis-je faire pour vous aujourd\'hui ? Stocks, clients, fournisseurs... je suis à votre écoute.',
  'Je suis prêt quand vous voulez 😊 Demandez-moi ce que vous voulez savoir sur vos produits, vos ventes ou vos clients.',
];

class _Message {
  const _Message(this.role, this.contenu);
  final String role, contenu;
  bool get utilisateur => role == 'user';
}

/// Assistant IA : discussion synchronisée avec les données de NyvoraStock (14-assistant-ia.js).
class PageAssistantIA extends StatefulWidget {
  const PageAssistantIA({super.key});

  @override
  State<PageAssistantIA> createState() => _PageAssistantIAState();
}

class _PageAssistantIAState extends State<PageAssistantIA> {
  final _saisie = TextEditingController();
  final _defilement = ScrollController();
  final List<_Message> _messages = [];
  int? _conversationId;
  bool _enCours = false;
  final String _accueil = _accueils[math.Random().nextInt(_accueils.length)];

  @override
  void dispose() {
    _saisie.dispose();
    _defilement.dispose();
    super.dispose();
  }

  void _defilerEnBas() => WidgetsBinding.instance.addPostFrameCallback((_) {
        if (_defilement.hasClients) {
          _defilement.animateTo(_defilement.position.maxScrollExtent, duration: const Duration(milliseconds: 250), curve: Curves.easeOut);
        }
      });

  Future<void> _envoyer() async {
    final texte = _saisie.text.trim();
    if (texte.isEmpty || _enCours) return;
    final historique = [for (final m in _messages) {'role': m.role, 'contenu': m.contenu}];
    setState(() {
      _messages.add(_Message('user', texte));
      _saisie.clear();
      _enCours = true;
    });
    _defilerEnBas();
    try {
      final r = await AppScope.lire(context).api.post(
            '/api/ia/chat',
            {'message': texte, 'historique': historique, 'conversationId': _conversationId, 'langue': langue.value},
            const Duration(seconds: 120),
          );
      final d = Map<String, dynamic>.from(r as Map);
      if (!mounted) return;
      setState(() {
        _messages.add(_Message('assistant', '${d['reponse'] ?? ''}'));
        _conversationId = (d['conversationId'] as num?)?.toInt() ?? _conversationId;
      });
    } on ApiException catch (e) {
      toast(e.message, erreur: true);
      if (mounted) setState(() => _messages.removeLast());
      _saisie.text = texte;
    } finally {
      if (mounted) setState(() => _enCours = false);
      _defilerEnBas();
    }
  }

  void _nouvelle() => setState(() {
        _messages.clear();
        _conversationId = null;
      });

  Future<void> _historique() async {
    final api = AppScope.lire(context).api;
    await ouvrirFeuille<void>(
      context,
      titre: tr('Historique'),
      contenu: (c) => FutureBuilder<dynamic>(
        future: api.get('/api/ia/conversations'),
        builder: (c, s) {
          if (s.connectionState != ConnectionState.done) return BlocChargement(texte: tr("Chargement de l'historique..."));
          final liste = s.data is List ? (s.data as List).whereType<Map>().toList() : const <Map>[];
          if (liste.isEmpty) return Vide(texte: tr('Vos prochaines conversations apparaîtront ici...'), icone: 'chat');
          return Column(children: [
            for (final conv in liste)
              ListTile(
                contentPadding: EdgeInsets.zero,
                leading: NyIcon('chat', taille: 18, couleur: c.ny.muted),
                title: Text('${conv['titre'] ?? ''}', maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13.5)),
                subtitle: Text('${conv['apercu'] ?? conv['dateMaj'] ?? ''}', maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 12)),
                trailing: IconButton(
                  icon: NyIcon('trash', taille: 16, couleur: c.ny.muted),
                  onPressed: () async {
                    try {
                      await api.delete('/api/ia/conversations/${conv['id']}');
                      if (_conversationId == conv['id']) _nouvelle();
                      if (c.mounted) Navigator.pop(c);
                    } on ApiException catch (e) {
                      toast(e.message, erreur: true);
                    }
                  },
                ),
                onTap: () async {
                  Navigator.pop(c);
                  try {
                    final d = Map<String, dynamic>.from(await api.get('/api/ia/conversations/${conv['id']}') as Map);
                    if (!mounted) return;
                    setState(() {
                      _conversationId = (conv['id'] as num).toInt();
                      _messages
                        ..clear()
                        ..addAll((d['messages'] as List? ?? const [])
                            .whereType<Map>()
                            .map((m) => _Message('${m['role']}', '${m['contenu'] ?? ''}')));
                    });
                    _defilerEnBas();
                  } on ApiException catch (e) {
                    toast(e.message, erreur: true);
                  }
                },
              ),
          ]);
        },
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final ny = context.ny;
    return Column(children: [
      Padding(
        padding: const EdgeInsets.fromLTRB(16, 14, 8, 0),
        child: Row(children: [
          Expanded(
            child: Text(
              tr('Posez vos questions sur vos produits, clients, stocks et catégories.'),
              style: TextStyle(color: ny.muted, fontSize: 12.5, height: 1.4),
            ),
          ),
          BoutonIcone('clock', tooltip: tr('Historique'), onPressed: _historique),
          BoutonIcone('plus', tooltip: tr('Nouvelle conversation'), onPressed: _nouvelle),
        ]),
      ),
      Expanded(
        child: _messages.isEmpty
            ? Center(
                child: Padding(
                  padding: const EdgeInsets.all(30),
                  child: Column(mainAxisSize: MainAxisSize.min, children: [
                    Container(
                      width: 64,
                      height: 64,
                      alignment: Alignment.center,
                      decoration: BoxDecoration(color: ny.blue100, shape: BoxShape.circle),
                      child: NyIcon('chat', taille: 28, couleur: ny.lien),
                    ),
                    const SizedBox(height: 14),
                    Text(tr(_accueil), textAlign: TextAlign.center, style: TextStyle(color: ny.muted, fontSize: 13.5, height: 1.5)),
                  ]),
                ),
              )
            : ListView.builder(
                controller: _defilement,
                padding: const EdgeInsets.all(16),
                itemCount: _messages.length + (_enCours ? 1 : 0),
                itemBuilder: (_, i) {
                  if (i == _messages.length) {
                    return Padding(
                      padding: const EdgeInsets.symmetric(vertical: 6),
                      child: Row(children: [
                        const NySpinner(taille: 18),
                        const SizedBox(width: 10),
                        Text(tr("L'assistant réfléchit..."), style: TextStyle(color: ny.muted, fontSize: 13)),
                      ]),
                    );
                  }
                  final m = _messages[i];
                  return Align(
                    alignment: m.utilisateur ? Alignment.centerRight : Alignment.centerLeft,
                    child: Container(
                      margin: const EdgeInsets.only(bottom: 10),
                      constraints: BoxConstraints(maxWidth: MediaQuery.sizeOf(context).width * .8),
                      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 11),
                      decoration: BoxDecoration(
                        color: m.utilisateur ? Ny.blue600 : ny.card,
                        border: m.utilisateur ? null : Border.all(color: ny.border),
                        borderRadius: BorderRadius.only(
                          topLeft: const Radius.circular(14),
                          topRight: const Radius.circular(14),
                          bottomLeft: Radius.circular(m.utilisateur ? 14 : 4),
                          bottomRight: Radius.circular(m.utilisateur ? 4 : 14),
                        ),
                      ),
                      child: SelectableText(m.contenu, style: TextStyle(color: m.utilisateur ? Colors.white : ny.text, fontSize: 13.5, height: 1.45)),
                    ),
                  );
                },
              ),
      ),
      Container(
        padding: const EdgeInsets.fromLTRB(12, 10, 8, 10),
        decoration: BoxDecoration(color: ny.card, border: Border(top: BorderSide(color: ny.border))),
        child: Row(children: [
          Expanded(
            child: TextField(
              controller: _saisie,
              minLines: 1,
              maxLines: 4,
              textInputAction: TextInputAction.send,
              onSubmitted: (_) => _envoyer(),
              style: const TextStyle(fontSize: 14),
              decoration: InputDecoration(hintText: tr('Écrivez votre question...')),
            ),
          ),
          const SizedBox(width: 6),
          IconButton.filled(
            onPressed: _enCours ? null : _envoyer,
            style: IconButton.styleFrom(backgroundColor: Ny.blue600, disabledBackgroundColor: Ny.blue600.withValues(alpha: .5)),
            icon: _enCours ? const NySpinner(taille: 18, clair: true) : const NyIcon('send', taille: 18, couleur: Colors.white),
          ),
        ]),
      ),
    ]);
  }
}
