// Point d entree de l application.
//
// L application est 100 % hors ligne :
//   - aucun service distant, aucun compte, aucune localisation ;
//   - le contenu vient d un manifeste JSON embarque ;
//   - les voix sont des enregistrements embarques.

import 'package:flutter/material.dart';

import 'core/contenu.dart';
import 'core/session.dart';
import 'core/theme.dart';
import 'screens/accueil_screen.dart';
import 'screens/demarche_screen.dart';
import 'screens/infos_screen.dart';
import 'screens/preparation_screen.dart';
import 'screens/resultat_screen.dart';

class App extends StatefulWidget {
  const App({super.key});

  @override
  State<App> createState() => _AppState();
}

class _AppState extends State<App> {
  final Session _session = Session();
  late final Future<Fiche> _fiche = chargerFiche();

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<Fiche>(
      future: _fiche,
      builder: (context, instantane) {
        if (instantane.connectionState != ConnectionState.done) {
          return MaterialApp(
            key: const ValueKey('app-loading'),
            theme: themeApplication(),
            home: const Scaffold(
              body: Center(child: CircularProgressIndicator()),
            ),
          );
        }
        if (instantane.hasError) {
          return MaterialApp(
            key: const ValueKey('app-error'),
            theme: themeApplication(),
            home: EcranProblemes(
              problemes: ['Contenu illisible : ${instantane.error}'],
            ),
          );
        }

        final fiche = instantane.data!;
        final problemes = verifierFiche(fiche);
        if (problemes.isNotEmpty) {
          // Une application mal packee ne demarre pas : on dit pourquoi.
          return MaterialApp(
            key: const ValueKey('app-invalid'),
            theme: themeApplication(),
            home: EcranProblemes(problemes: problemes),
          );
        }

        return MaterialApp(
          key: const ValueKey('app-loaded'),
          title: 'Avant le guichet',
          debugShowCheckedModeBanner: false,
          theme: themeApplication(),
          initialRoute: '/',
          routes: {
            '/': (contexte) => AccueilScreen(fiche: fiche, session: _session),
            '/demarche': (contexte) => DemarcheScreen(fiche: fiche, session: _session),
            '/preparation': (contexte) => PreparationScreen(fiche: fiche, session: _session),
            '/resultat': (contexte) => ResultatScreen(fiche: fiche, session: _session),
            '/infos': (contexte) => InfosScreen(fiche: fiche, session: _session),
          },
        );
      },
    );
  }
}

/// Ecran de refus : affiche la liste des problemes de contenu detectes.
class EcranProblemes extends StatelessWidget {
  const EcranProblemes({super.key, required this.problemes});

  final List<String> problemes;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Contenu incomplet')),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(20, 18, 20, 28),
          children: [
            const Icon(Icons.error_outline, size: 56, color: Palette.erreur),
            const SizedBox(height: 12),
            const Text(
              'Cette application ne peut pas démarrer : son contenu est incomplet.',
              style: TextStyle(fontSize: 20, fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 16),
            for (final probleme in problemes)
              Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text('• ', style: TextStyle(fontSize: 17)),
                    Expanded(
                      child: Text(probleme, style: const TextStyle(fontSize: 17)),
                    ),
                  ],
                ),
              ),
          ],
        ),
      ),
    );
  }
}
