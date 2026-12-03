// Logique de la checklist : c est la regle metier qui compte le plus.
//   - une reponse non renseignee ne vaut jamais « je l ai » ;
//   - « Recommencer pour une autre personne » efface tout ;
//   - changer de langue ne change aucune reponse.

import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:kiibare_android/core/contenu.dart';
import 'package:kiibare_android/core/session.dart';

void main() {
  final fiche = Fiche.fromJson(
    json.decode(File('assets/content/manifest_demo.json').readAsStringSync())
        as Map<String, dynamic>,
  );

  test('au depart, aucune reponse n est renseignee', () {
    final session = Session();
    expect(session.reponses, isEmpty);
    expect(session.toutEstPresent(fiche.etapes), isFalse);
    expect(session.aConfirmer(fiche.etapes).length, fiche.etapes.length);
  });

  test('un element non renseigne apparait dans la liste a confirmer', () {
    final session = Session();
    session.repondre(fiche.etapes[0].id, true);
    final aConfirmer = session.aConfirmer(fiche.etapes);
    expect(aConfirmer.length, fiche.etapes.length - 1);
    expect(aConfirmer.map((e) => e.id), isNot(contains(fiche.etapes[0].id)));
    expect(session.manquants(fiche.etapes), isEmpty);
  });

  test('un element repondu « il me manque » est compte comme manquant', () {
    final session = Session();
    session.repondre(fiche.etapes[1].id, false);
    expect(session.manquants(fiche.etapes).length, 1);
    expect(session.toutEstPresent(fiche.etapes), isFalse);
  });

  test('tout est present seulement si chaque element est repondu « je l ai »', () {
    final session = Session();
    for (final etape in fiche.etapes) {
      session.repondre(etape.id, true);
    }
    expect(session.toutEstPresent(fiche.etapes), isTrue);
    expect(session.aConfirmer(fiche.etapes), isEmpty);
  });

  test('effacer reinitialise la session pour une autre personne', () {
    final session = Session();
    session.repondre(fiche.etapes[0].id, true);
    session.langue = 'mo';
    session.index = 2;
    session.effacer();
    expect(session.reponses, isEmpty);
    expect(session.index, 0);
    expect(session.langue, 'mo', reason: 'la langue reste un choix de l usager');
  });

  test('changer de langue conserve les reponses', () {
    final session = Session();
    session.repondre(fiche.etapes[0].id, false);
    session.langue = 'mo';
    expect(session.reponseDe(fiche.etapes[0].id), isFalse);
  });
}
