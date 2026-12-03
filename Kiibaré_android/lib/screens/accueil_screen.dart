// Ecran d accueil : choix de la langue, puis apercu ecoute avant de continuer.
// Aucun ecran d inscription, aucun compte, aucune donnee demandee.

import 'package:flutter/material.dart';

import '../core/audio_service.dart';
import '../core/contenu.dart';
import '../core/mode_test.dart';
import '../core/session.dart';
import '../core/theme.dart';
import '../widgets/composants.dart';

class AccueilScreen extends StatefulWidget {
  const AccueilScreen({super.key, required this.fiche, required this.session});

  final Fiche fiche;
  final Session session;

  @override
  State<AccueilScreen> createState() => _AccueilScreenState();
}

class _AccueilScreenState extends State<AccueilScreen> {
  String? langueChoisie;

  @override
  void initState() {
    super.initState();
    // L audio est joue apres le premier rendu, pour ne pas bloquer l affichage.
    WidgetsBinding.instance.addPostFrameCallback((_) async {
      if (perimee(widget.fiche)) {
        final bloc = widget.fiche.son('peremption', widget.session.langue);
        if (bloc != null) await ServiceAudio.instance.jouer(bloc.audio);
      }
    });
  }

  Future<void> _choisirLangue(String langue) async {
    widget.session.langue = langue;
    widget.session.effacer();
    setState(() => langueChoisie = langue);
    final bloc = widget.fiche.son('accueil', langue);
    if (bloc != null) {
      await ServiceAudio.instance.jouer(bloc.audio);
    }
  }

  void _continuer() {
    Navigator.of(context).pushNamed('/demarche');
  }

  @override
  Widget build(BuildContext context) {
    final fiche = widget.fiche;
    final session = widget.session;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Avant le guichet'),
        actions: [
          IconButton(
            tooltip: 'Informations',
            icon: const Icon(Icons.info_outline),
            onPressed: () => Navigator.of(context).pushNamed('/infos'),
          ),
        ],
      ),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(20, 16, 20, 28),
          children: [
            if (perimee(widget.fiche)) ...[
              const BandeauDemo(
                texte:
                    'Attention : cette fiche n est plus à jour. '
                    'Vérifiez les informations auprès du service avant de vous déplacer.',
              ),
              const SizedBox(height: 16),
            ],
            if (fiche.estDemo) ...[
              const BandeauDemo(texte: 'Exercice de démonstration'),
              const SizedBox(height: 16),
            ],
            const Text(
              'Avant le guichet',
              style: TextStyle(fontSize: 30, fontWeight: FontWeight.w800),
            ),
            const SizedBox(height: 8),
            Text(
              fiche.libelleDemarche(session.langue),
              style: const TextStyle(fontSize: 19, color: Palette.texteDoux),
            ),
            const SizedBox(height: 24),
            Text(
              'Choisissez votre langue',
              style: Theme.of(context).textTheme.titleLarge,
            ),
            const SizedBox(height: 14),
            BoutonPrincipal(
              libelle: 'Français',
              icone: Icons.translate,
              onPressed: () => _choisirLangue('fr'),
              semantique: 'Choisir la langue française',
            ),
            const SizedBox(height: 14),
            BoutonPrincipal(
              libelle: 'Mooré',
              icone: Icons.translate,
              couleur: Palette.succes,
              onPressed: () => _choisirLangue('mo'),
              semantique: 'Choisir la langue mooré',
            ),
            const SizedBox(height: 22),
            if (langueChoisie != null) ...[
              Text(
                'Aperçu en ${langueChoisie == 'fr' ? 'français' : 'mooré'}',
                style: const TextStyle(fontSize: 16, color: Palette.texteDoux),
              ),
              const SizedBox(height: 12),
              BoutonPrincipal(
                libelle: 'Continuer',
                icone: Icons.arrow_forward,
                couleur: Palette.succes,
                onPressed: _continuer,
                semantique: 'Continuer vers la démarche',
              ),
            ],
            const SizedBox(height: 26),
            const Text(
              'Aucune inscription. Aucune donnée personnelle demandée. '
              'Tout fonctionne sans connexion internet.',
              style: TextStyle(fontSize: 15, color: Palette.texteDoux),
            ),
          ],
        ),
      ),
    );
  }
}
