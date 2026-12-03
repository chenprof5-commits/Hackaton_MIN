// Etat de la session.
//
// La session vit EN MEMOIRE uniquement :
//   - elle survit au passage bref en arriere-plan (l application n est pas tuee) ;
//   - elle repart de zero apres fermeture complete du processus (nouveau telephone,
//     nouveau usager) ;
//   - aucune donnee n est ecrite sur le disque, aucun identifiant n est demande.
//
// Regle metier : une reponse non renseignee ne vaut jamais « je l ai ».

import 'contenu.dart';

class Session {
  /// Langue courante : "fr" ou "mo".
  String langue = 'fr';

  /// etape id -> true (je l ai) / false (il me manque) / absent (non renseigne).
  final Map<String, bool?> reponses = <String, bool?>{};

  /// Index de l etape en cours.
  int index = 0;

  void repondre(String id, bool present) {
    reponses[id] = present;
  }

  bool? reponseDe(String id) => reponses[id];

  bool estRenseigne(String id) => reponses.containsKey(id);

  /// Elements a confirmation : tout ce qui n est pas explicitement « je l ai ».
  List<Etape> aConfirmer(List<Etape> etapes) =>
      etapes.where((e) => reponses[e.id] != true).toList();

  List<Etape> manquants(List<Etape> etapes) => etapes
      .where((e) => reponses[e.id] == false)
      .toList();

  bool toutEstPresent(List<Etape> etapes) =>
      etapes.every((e) => reponses[e.id] == true);

  /// Remise a zero pour une autre personne.
  void effacer() {
    reponses.clear();
    index = 0;
  }
}
