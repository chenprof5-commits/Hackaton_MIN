// Ecran « Informations » : ce que l application contient, et de quoi le dire
// honnêtement au jury.
//
// En variante de demonstration, on y trouve aussi les deux commutateurs
// qui permettent de reproduire les cas de la recette T5.

import 'package:flutter/material.dart';

import '../core/mode_test.dart';
import '../core/contenu.dart';
import '../core/session.dart';
import '../core/theme.dart';

class InfosScreen extends StatefulWidget {
  const InfosScreen({super.key, required this.fiche, required this.session});

  final Fiche fiche;
  final Session session;

  @override
  State<InfosScreen> createState() => _InfosScreenState();
}

class _InfosScreenState extends State<InfosScreen> {
  @override
  Widget build(BuildContext context) {
    final fiche = widget.fiche;

    Widget bloc(String titre, Widget contenu) {
      return Padding(
        padding: const EdgeInsets.only(bottom: 22),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(titre,
                style: const TextStyle(
                    fontSize: 19, fontWeight: FontWeight.w800)),
            const SizedBox(height: 6),
            contenu,
          ],
        ),
      );
    }

    return Scaffold(
      appBar: AppBar(title: const Text('Informations')),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(20, 16, 20, 28),
          children: [
            bloc(
              'Ce que fait cette application',
              const Text(
                'Elle prépare votre visite au guichet : une question par pièce à '
                'préparer, puis la liste de ce qui vous manque et l’endroit où vous '
                'devez vous présenter. Elle informe ; c’est le service public qui '
                'décide si votre dossier est recevable.',
                style: TextStyle(fontSize: 17),
              ),
            ),
            bloc(
              'Fonctionnement',
              const Text(
                'Aucun compte, aucun serveur, aucun abonnement, aucune publicité, '
                'aucune localisation. Le micro n’est jamais utilisé : vous répondez '
                'en touchant l’écran. Tout le contenu est dans l’application : elle '
                'fonctionne en mode avion.',
                style: TextStyle(fontSize: 17),
              ),
            ),
            bloc(
              'Contenu',
              Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('Version : ${fiche.contentVersion}',
                      style: const TextStyle(fontSize: 16)),
                  Text('Statut : ${fiche.statut}',
                      style: const TextStyle(fontSize: 16)),
                  Text('Vérifié le ${fiche.dateVerification}',
                      style: const TextStyle(fontSize: 16)),
                  if (fiche.estDemo)
                    const Padding(
                      padding: EdgeInsets.only(top: 10),
                      child: Text(
                        'Cette version est une démonstration : la commune, le guichet '
                        'et les pièces sont fictifs. Aucun service réel n’est concerné.',
                        style: TextStyle(fontSize: 16, color: Palette.erreur),
                      ),
                    ),
                ],
              ),
            ),
            bloc(
              'Voix',
              const Text(
                'Les enregistrements sont des voix de démonstration synthétisées '
                'pour le prototype. Elles n’ont pas encore été validées par un '
                'locuteur natif : c’est un point à faire valider avant toute '
                'diffusion.',
                style: TextStyle(fontSize: 17),
              ),
            ),
            if (fiche.estDemo) ...[
              bloc(
                'Options de test (variante démonstration)',
                Column(
                  children: [
                    SwitchListTile(
                      contentPadding: EdgeInsets.zero,
                      value: ModeTest.peremptionSimulee,
                      title: const Text('Simuler une fiche périmée'),
                      subtitle: const Text(
                          'Affiche l’avertissement hors ligne (cas T5)'),
                      onChanged: (v) => setState(() {
                        ModeTest.peremptionSimulee = v;
                      }),
                    ),
                    SwitchListTile(
                      contentPadding: EdgeInsets.zero,
                      value: ModeTest.sonManquantSimule,
                      title: const Text('Simuler un son manquant'),
                      subtitle: const Text(
                          'Remplace une piste par un fichier absent (cas T5)'),
                      onChanged: (v) => setState(() {
                        ModeTest.sonManquantSimule = v;
                      }),
                    ),
                  ],
                ),
              ),
            ],
            const SizedBox(height: 10),
            const Text(
              'Session : les réponses vivent en mémoire. Elles survivent au passage '
              'bref en arrière-plan et sont effacées à la fermeture complète de '
              'l’application.',
              style: TextStyle(fontSize: 16, color: Palette.texteDoux),
            ),
          ],
        ),
      ),
    );
  }
}
