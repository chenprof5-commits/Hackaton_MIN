// Ecran « Resultat » : la liste de ce qui manque, puis le guichet.
//
// Regles :
//   - on ne liste QUE ce qui manque, dans l ordre de la fiche ;
//   - une reponse non renseignee ne vaut jamais « je l ai » : l element
//     non confirme apparait dans la liste, avec une formulation distincte ;
//   - la source, la date de verification et le repere d acces sont affiches.

import 'package:flutter/material.dart';

import '../core/audio_service.dart';
import '../core/contenu.dart';
import '../core/mode_test.dart';
import '../core/session.dart';
import '../core/theme.dart';
import '../widgets/composants.dart';

class ResultatScreen extends StatefulWidget {
  const ResultatScreen({super.key, required this.fiche, required this.session});

  final Fiche fiche;
  final Session session;

  @override
  State<ResultatScreen> createState() => _ResultatScreenState();
}

class _ResultatScreenState extends State<ResultatScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _lire());
  }

  Future<void> _lire() async {
    final fiche = widget.fiche;
    final langue = widget.session.langue;
    final audio = ServiceAudio.instance;

    for (final etape in fiche.etapes) {
      final reponse = widget.session.reponseDe(etape.id);
      if (reponse == false) {
        final bloc = etape.recapDe(langue, false);
        if (bloc != null) await audio.jouer(bloc.audio);
      }
    }
    if (widget.session.manquants(fiche.etapes).length <
        fiche.etapes.length) {
      final bloc = fiche.son('a_confirmer', langue);
      if (bloc != null) await audio.jouer(bloc.audio);
    }
    final guichet = fiche.son('guichet', langue);
    if (guichet != null) await audio.jouer(guichet.audio);
  }

  void _changerLangue(String langue) {
    setState(() {
      widget.session.langue = langue;
    });
    _lire();
  }

  void _recommencer() {
    widget.session.effacer();
    Navigator.of(context).pushNamedAndRemoveUntil('/', (route) => false);
  }

  @override
  Widget build(BuildContext context) {
    final fiche = widget.fiche;
    final session = widget.session;
    final langue = session.langue;

    final manquants = session.manquants(fiche.etapes);
    final nonConfirmes =
        fiche.etapes.where((e) => !session.estRenseigne(e.id)).toList();
    final toutPresent = session.toutEstPresent(fiche.etapes);

    Widget ligneElement(Etape e, bool confirme) {
      final recap = e.recapDe(langue, confirme);
      return Padding(
        padding: const EdgeInsets.only(bottom: 14),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Pictogramme(chemin: e.pictogramme, taille: 72),
            const SizedBox(width: 14),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(e.libelle(langue),
                      style: const TextStyle(
                          fontSize: 21, fontWeight: FontWeight.w700)),
                  const SizedBox(height: 4),
                  Text(
                    recap?.texte ?? e.libelle(langue),
                    style: const TextStyle(fontSize: 17, color: Palette.texteDoux),
                  ),
                ],
              ),
            ),
          ],
        ),
      );
    }

    return Scaffold(
      appBar: AppBar(
        title: const Text('Votre résultat'),
        actions: [
          SelecteurLangue(langue: langue, surChangement: _changerLangue),
          const SizedBox(width: 8),
        ],
      ),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(20, 16, 20, 28),
          children: [
            if (fiche.estDemo) ...[
              const BandeauDemo(texte: 'Exercice de démonstration'),
              const SizedBox(height: 16),
            ],
            if (perimee(widget.fiche)) ...[
              const BandeauDemo(
                texte:
                    'Attention : cette fiche n est plus à jour. '
                    'Vérifiez les informations auprès du service avant de vous déplacer.',
              ),
              const SizedBox(height: 16),
            ],
            if (toutPresent) ...[
              const Icon(Icons.check_circle, size: 64, color: Palette.succes),
              const SizedBox(height: 14),
              const Text(
                'Vous avez coché tous les éléments de cette liste.',
                textAlign: TextAlign.center,
                style: TextStyle(fontSize: 23, fontWeight: FontWeight.w800),
              ),
            ] else ...[
              Text(
                'Il vous reste ${manquants.length + nonConfirmes.length} '
                'élément(s) à vérifier',
                style: const TextStyle(fontSize: 23, fontWeight: FontWeight.w800),
              ),
              const SizedBox(height: 16),
              if (manquants.isNotEmpty) ...[
                const Text('À prendre avant de partir',
                    style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700)),
                const SizedBox(height: 10),
                for (final etape in manquants) ligneElement(etape, false),
              ],
              if (nonConfirmes.isNotEmpty) ...[
                const Text('Pas encore confirmé',
                    style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700)),
                const SizedBox(height: 10),
                for (final etape in nonConfirmes) ligneElement(etape, false),
              ],
            ],
            const Divider(height: 30),
            Text('Où vous présenter',
                style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w700)),
            const SizedBox(height: 6),
            Text(fiche.repereDe(langue),
                style: const TextStyle(fontSize: 18)),
            const SizedBox(height: 14),
            Text('Service : ${fiche.service}',
                style: const TextStyle(fontSize: 16, color: Palette.texteDoux)),
            Text('Source : ${fiche.source}',
                style: const TextStyle(fontSize: 16, color: Palette.texteDoux)),
            Text('Vérifié le ${fiche.dateVerification}',
                style: const TextStyle(fontSize: 16, color: Palette.texteDoux)),
            Text('Version du contenu : ${fiche.contentVersion}',
                style: const TextStyle(fontSize: 16, color: Palette.texteDoux)),
            const SizedBox(height: 26),
            BoutonSecondaire(
              libelle: 'Réécouter le résultat',
              icone: Icons.volume_up,
              onPressed: _lire,
              semantique: 'Réécouter le résultat',
            ),
            const SizedBox(height: 14),
            BoutonSecondaire(
              libelle: 'Revenir aux étapes',
              icone: Icons.edit_note,
              onPressed: () =>
                  Navigator.of(context).pushReplacementNamed('/preparation'),
              semantique: 'Revenir aux étapes pour corriger une réponse',
            ),
            const SizedBox(height: 14),
            BoutonPrincipal(
              libelle: 'Recommencer pour une autre personne',
              icone: Icons.restart_alt,
              couleur: Palette.primaire,
              onPressed: _recommencer,
              semantique:
                  'Recommencer pour une autre personne : efface les réponses',
            ),
          ],
        ),
      ),
    );
  }
}
