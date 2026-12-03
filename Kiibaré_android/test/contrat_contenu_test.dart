// Contrat de contenu : les regles que doit respecter tout manifeste,
// quelle que soit sa variante. Ces tests evitent qu une fiche invalide
// soit embarquee par erreur.

import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:kiibare_android/core/contenu.dart';

Fiche lireManifeste(String nom) {
  final brut = File('assets/content/$nom').readAsStringSync();
  return Fiche.fromJson(json.decode(brut) as Map<String, dynamic>);
}

void main() {
  group('Manifeste de demonstration', () {
    final fiche = lireManifeste('manifest_demo.json');

    test('respecte les champs obligatoires', () {
      expect(fiche.schemaVersion, '1.0');
      expect(fiche.contentVersion, isNotEmpty);
      expect(fiche.statut, 'demo');
      expect(fiche.commune, isNotEmpty);
      expect(fiche.service, isNotEmpty);
      expect(fiche.source, isNotEmpty);
      expect(fiche.dateVerification, isNotEmpty);
      expect(fiche.dateRevision, isNotEmpty);
      expect(fiche.langues, containsAll(['fr', 'mo']));
    });

    test('les identifiants d etapes sont uniques et stables', () {
      final ids = fiche.etapes.map((e) => e.id).toList();
      expect(ids.length, greaterThanOrEqualTo(3));
      expect(ids.toSet().length, ids.length);
    });

    test('chaque etape a une question et deux recapitulatifs par langue', () {
      for (final etape in fiche.etapes) {
        for (final langue in fiche.langues) {
          expect(etape.questionDe(langue), isNotNull, reason: etape.id);
          expect(etape.recapDe(langue, true), isNotNull, reason: etape.id);
          expect(etape.recapDe(langue, false), isNotNull, reason: etape.id);
        }
      }
    });

    test('chaque piste vocale existe sur le disque', () {
      for (final etape in fiche.etapes) {
        for (final langue in fiche.langues) {
          for (final bloc in [
            etape.questionDe(langue),
            etape.recapDe(langue, true),
            etape.recapDe(langue, false),
          ]) {
            expect(bloc!.audio, isNotEmpty);
            expect(File(bloc.audio).existsSync(), isTrue, reason: bloc.audio);
          }
        }
      }
    });

    test('les sons globaux existent pour les deux langues', () {
      for (final cle in [
        'accueil',
        'j_ai',
        'il_manque',
        'guichet',
        'erreur',
        'peremption',
        'fin',
        'a_confirmer'
      ]) {
        for (final langue in fiche.langues) {
          final bloc = fiche.son(cle, langue);
          expect(bloc, isNotNull, reason: '$cle / $langue');
          expect(File(bloc!.audio).existsSync(), isTrue, reason: bloc.audio);
        }
      }
    });

    test('les pictogrammes existent sur le disque', () {
      for (final etape in fiche.etapes) {
        expect(etape.pictogramme, isNotEmpty);
        expect(File(etape.pictogramme).existsSync(), isTrue,
            reason: etape.pictogramme);
      }
    });

    test('la date de revision est posterieure a la date de verification', () {
      expect(fiche.dateVerificationLue, isNotNull);
      expect(fiche.dateRevisionLue!.isBefore(fiche.dateVerificationLue!), isFalse);
    });

    test('la fiche passe la verification de demarrage', () {
      expect(verifierFiche(fiche), isEmpty);
    });

    test('la fiche de demonstration est signalee comme telle', () {
      expect(fiche.estDemo, isTrue);
    });
  });

  group('Gabarit de fiche pilote', () {
    final fiche = lireManifeste('manifest_pilote.json');

    test('n est pas approuve : la variante pilote doit refuser de se construire',
        () {
      expect(fiche.statut, isNot('approuve'));
      expect(verifierFiche(fiche), isNotEmpty);
    });

    test('conserve la meme structure que la demonstration', () {
      expect(fiche.langues, containsAll(['fr', 'mo']));
      expect(fiche.etapes, isNotEmpty);
      expect(fiche.demarcheLibelle, isNotEmpty);
      expect(fiche.demarchePerimetre, isNotEmpty);
      expect(fiche.repere, isNotEmpty);
    });
  });

  group('Peremption', () {
    test('une fiche dont la date de revision est passee est signalee', () {
      final obsolete = Fiche.fromJson({
        'schemaVersion': '1.0',
        'contentVersion': 'x',
        'statut': 'demo',
        'commune': 'x',
        'service': 'x',
        'source': 'x',
        'dateVerification': '2020-01-01',
        'dateRevision': '2020-06-01',
        'langues': ['fr', 'mo'],
        'etapes': const [],
        'sons': const {},
      });
      expect(obsolete.perimee, isTrue);
    });

    test('une fiche a jour ne l est pas', () {
      final actuelle = Fiche.fromJson({
        'schemaVersion': '1.0',
        'contentVersion': 'x',
        'statut': 'demo',
        'commune': 'x',
        'service': 'x',
        'source': 'x',
        'dateVerification': '2026-12-01',
        'dateRevision': '2099-12-31',
        'langues': ['fr', 'mo'],
        'etapes': const [],
        'sons': const {},
      });
      expect(actuelle.perimee, isFalse);
    });
  });
}
