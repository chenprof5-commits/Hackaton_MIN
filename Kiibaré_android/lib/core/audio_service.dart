// Lecture des pistes vocales locales.
//
// Regles du cahier des charges :
//   - une seule piste a la fois ;
//   - « Reecouter » relance la piste ;
//   - quitter un ecran arrete la piste ;
//   - un son manquant ne doit jamais faire tomber l'application
//     (le texte reste affiche).

import 'package:audioplayers/audioplayers.dart';

import 'mode_test.dart';

class ServiceAudio {
  ServiceAudio._();

  static final ServiceAudio instance = ServiceAudio._();

  final AudioPlayer _joueur = AudioPlayer();

  /// Vrai si la derniere lecture a echoue (piste absente du paquet).
  bool sonIndisponible = false;

  /// Chemin de la piste en cours.
  String? pisteEnCours;

  Future<void> jouer(String chemin) async {
    if (chemin.isEmpty) return;
    final relatif = chemin.startsWith('assets/')
        ? chemin.substring('assets/'.length)
        : chemin;
    if (ModeTest.sonManquantSimule) {
      // Cas T5 : le fichier n existe pas dans le paquet.
      await _joueur.stop();
      sonIndisponible = true;
      pisteEnCours = null;
      return;
    }
    try {
      await _joueur.stop();
      await _joueur.setReleaseMode(ReleaseMode.stop);
      await _joueur.play(AssetSource(relatif));
      pisteEnCours = chemin;
      sonIndisponible = false;
    } catch (e) {
      sonIndisponible = true;
      pisteEnCours = null;
    }
  }

  /// Arrete la lecture en cours (changement d ecran, nouvelle question).
  Future<void> arreter() async {
    try {
      await _joueur.stop();
    } catch (e) {
      // un arret qui echoue ne doit pas bloquer la navigation
    }
    pisteEnCours = null;
  }

  /// Pause volontaire : l usager peut relancer avec « Reecouter ».
  Future<void> mettreEnPause() async {
    try {
      await _joueur.pause();
    } catch (e) {
      // ignore
    }
  }

  Future<void> liberer() async {
    try {
      await _joueur.dispose();
    } catch (e) {
      // ignore
    }
  }
}
