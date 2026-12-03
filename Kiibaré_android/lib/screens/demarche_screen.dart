// Ecran « Demarche » : ce que l usager va faire, ou il, et ce qui est couvert.
// La reference administrative, la date de verification et le repere d acces
// au guichet sont affiches : c est ce qui permet a l usager de verifier.

import 'package:flutter/material.dart';

import '../core/audio_service.dart';
import '../core/contenu.dart';
import '../core/mode_test.dart';
import '../core/session.dart';
import '../core/theme.dart';
import '../widgets/composants.dart';

class DemarcheScreen extends StatefulWidget {
  const DemarcheScreen({super.key, required this.fiche, required this.session});

  final Fiche fiche;
  final Session session;

  @override
  State<DemarcheScreen> createState() => _DemarcheScreenState();
}

class _DemarcheScreenState extends State<DemarcheScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _lire());
  }

  Future<void> _lire() async {
    final bloc = widget.fiche.son('guichet', widget.session.langue);
    if (bloc != null) await ServiceAudio.instance.jouer(bloc.audio);
  }

  void _changerLangue(String langue) {
    setState(() {
      widget.session.langue = langue;
    });
    _lire();
  }

  void _situationDifferente() {
    final contact = widget.fiche.contact;
    final service = widget.fiche.service;
    showDialog<void>(
      context: context,
      builder: (contexte) => AlertDialog(
        title: const Text('Ma situation est différente'),
        content: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              if (contact != null && contact['texte'] != null &&
                  contact['texte']!.isNotEmpty) ...[
                Text(contact['texte']!,
                    style: const TextStyle(fontSize: 17)),
                const SizedBox(height: 12),
              ],
              Text(
                contact != null && contact['telephone'] != null &&
                        contact['telephone']!.isNotEmpty
                    ? 'Service à contacter : $service\nTéléphone : ${contact['telephone']}'
                    : 'Aucun numéro de téléphone validé à ce jour.\n'
                        'Service à contacter : $service',
                style: const TextStyle(fontSize: 17),
              ),
            ],
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(contexte).pop(),
            child: const Text('Fermer'),
          ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final fiche = widget.fiche;
    final langue = widget.session.langue;

    Widget ligne(String titre, String valeur, {IconData? icone}) {
      return Padding(
        padding: const EdgeInsets.only(bottom: 16),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            if (icone != null) ...[
              Icon(icone, size: 28, color: Palette.primaire),
              const SizedBox(width: 12),
            ],
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(titre,
                      style: const TextStyle(
                          fontSize: 15,
                          fontWeight: FontWeight.w700,
                          color: Palette.texteDoux)),
                  const SizedBox(height: 2),
                  Text(valeur, style: const TextStyle(fontSize: 19)),
                ],
              ),
            ),
          ],
        ),
      );
    }

    return Scaffold(
      appBar: AppBar(
        title: const Text('Votre démarche'),
        actions: [
          SelecteurLangue(langue: langue, surChangement: _changerLangue),
          const SizedBox(width: 8),
        ],
      ),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(20, 18, 20, 28),
          children: [
            if (fiche.estDemo) ...[
              const BandeauDemo(texte: 'Exercice de démonstration'),
              const SizedBox(height: 16),
            ],
            if (perimee(widget.fiche)) ...[
              const BandeauDemo(
                texte:
                    'Attention : cette fiche n est plus à jour. '
                    'Vérifiez les informations auprès du service.',
              ),
              const SizedBox(height: 16),
            ],
            ligne('Commune', fiche.commune, icone: Icons.location_city),
            ligne('Objet de la visite', fiche.libelleDemarche(langue),
                icone: Icons.assignment),
            ligne('Où vous présenter', fiche.repereDe(langue),
                icone: Icons.meeting_room),
            ligne('Ce que cette fiche couvre', fiche.perimetre(langue),
                icone: Icons.rule),
            const Divider(height: 28),
            Text('Source : ${fiche.source}',
                style: const TextStyle(fontSize: 15, color: Palette.texteDoux)),
            Text('Vérifié le ${fiche.dateVerification}',
                style: const TextStyle(fontSize: 15, color: Palette.texteDoux)),
            const SizedBox(height: 26),
            BoutonPrincipal(
              libelle: 'Commencer la préparation',
              icone: Icons.play_arrow,
              couleur: Palette.succes,
              onPressed: () => Navigator.of(context).pushNamed('/preparation'),
              semantique: 'Commencer la préparation de la visite',
            ),
            const SizedBox(height: 14),
            BoutonSecondaire(
              libelle: 'Ma situation est différente',
              icone: Icons.help_outline,
              onPressed: _situationDifferente,
              semantique:
                  'Ouvrir le contact du service pour une situation différente',
            ),
          ],
        ),
      ),
    );
  }
}
