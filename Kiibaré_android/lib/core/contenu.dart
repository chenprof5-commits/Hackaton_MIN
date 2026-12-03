// Charge et vérifie le manifeste de contenu embarqué.
//
// Le manifeste est le CONTRAT entre le back-end, l'API IA et l'application :
// même format partout (voir docs/CONTRAT_CONTENU.md).
//
// Ce fichier ne contient que des données et des règles : aucun écran.

import 'dart:convert';

import 'package:flutter/services.dart';

/// Variante compilee dans l'APK : "demo" ou "pilote".
/// Fourni a la compilation par : flutter build apk --flavor <v> --dart-define=VARIANT_CONTENU=<v>
const String kVariante = String.fromEnvironment('VARIANT_CONTENU', defaultValue: 'demo');

const List<String> kLangues = ['fr', 'mo'];

/// Un texte accompagne de sa piste vocale locale.
class BlocTexte {
  final String texte;
  final String audio;

  const BlocTexte(this.texte, this.audio);

  factory BlocTexte.fromJson(Map<String, dynamic> json) {
    return BlocTexte(
      json['texte'] as String? ?? '',
      json['audio'] as String? ?? '',
    );
  }
}

/// Un element a verifier (une piece, une carte...).
class Etape {
  final String id;
  final String pictogramme;
  final Map<String, String> texte;
  final Map<String, BlocTexte> question;
  final Map<String, BlocTexte> recapJeLai;
  final Map<String, BlocTexte> recapIlManque;

  Etape({
    required this.id,
    required this.pictogramme,
    required this.texte,
    required this.question,
    required this.recapJeLai,
    required this.recapIlManque,
  });

  factory Etape.fromJson(Map<String, dynamic> json) {
    Map<String, BlocTexte> blocs(String cle) {
      final brut = (json[cle] as Map?)?.cast<String, dynamic>() ?? const {};
      return brut.map((k, v) => MapEntry(k, BlocTexte.fromJson((v as Map).cast<String, dynamic>())));
    }

    return Etape(
      id: json['id'] as String? ?? '',
      pictogramme: json['pictogramme'] as String? ?? '',
      texte: ((json['texte'] as Map?)?.cast<String, dynamic>() ?? const {})
          .map((k, v) => MapEntry(k, v.toString())),
      question: blocs('question'),
      recapJeLai: blocs('recap_je_lai'),
      recapIlManque: blocs('recap_il_manque'),
    );
  }

  String libelle(String langue) => texte[langue] ?? texte['fr'] ?? '';

  BlocTexte? questionDe(String langue) => question[langue];

  BlocTexte? recapDe(String langue, bool present) =>
      present ? recapJeLai[langue] : recapIlManque[langue];
}

/// La fiche de demarche complete.
class Fiche {
  final String schemaVersion;
  final String contentVersion;
  final String variante;
  final String statut;
  final String commune;
  final String service;
  final String source;
  final String dateVerification;
  final String dateRevision;
  final Map<String, String> demarcheLibelle;
  final Map<String, String> demarchePerimetre;
  final Map<String, String> repere;
  final List<String> langues;
  final List<Etape> etapes;
  final Map<String, Map<String, BlocTexte>> sons;

  /// Contact local valide : null tant qu aucun numero n a ete valide.
  final Map<String, String>? contact;

  Fiche({
    required this.schemaVersion,
    required this.contentVersion,
    required this.variante,
    required this.statut,
    required this.commune,
    required this.service,
    required this.source,
    required this.dateVerification,
    required this.dateRevision,
    required this.demarcheLibelle,
    required this.demarchePerimetre,
    required this.repere,
    required this.langues,
    required this.etapes,
    required this.sons,
    this.contact,
  });

  factory Fiche.fromJson(Map<String, dynamic> json) {
    Map<String, String> textes(String cle) {
      final brut = (json[cle] as Map?)?.cast<String, dynamic>() ?? const {};
      return brut.map((k, v) => MapEntry(k, v.toString()));
    }

    Map<String, Map<String, BlocTexte>> sons = {};
    final brutSons = (json['sons'] as Map?)?.cast<String, dynamic>() ?? const {};
    brutSons.forEach((cle, valeur) {
      final sous = (valeur as Map).cast<String, dynamic>();
      sons[cle] = sous.map(
        (k, v) => MapEntry(k, BlocTexte.fromJson((v as Map).cast<String, dynamic>())),
      );
    });

    return Fiche(
      schemaVersion: json['schemaVersion'] as String? ?? '',
      contentVersion: json['contentVersion'] as String? ?? '',
      variante: json['variante'] as String? ?? '',
      statut: json['statut'] as String? ?? '',
      commune: json['commune'] as String? ?? '',
      service: json['service'] as String? ?? '',
      source: json['source'] as String? ?? '',
      dateVerification: json['dateVerification'] as String? ?? '',
      dateRevision: json['dateRevision'] as String? ?? '',
      demarcheLibelle: textes('demarche'),
      demarchePerimetre: (json['demarche'] as Map?)?['perimetre'] is Map
          ? ((json['demarche'] as Map)['perimetre'] as Map)
              .map((k, v) => MapEntry(k, v.toString()))
          : const {},
      repere: textes('repere'),
      langues: ((json['langues'] as List?) ?? const []).map((e) => e.toString()).toList(),
      etapes: ((json['etapes'] as List?) ?? const [])
          .map((e) => Etape.fromJson((e as Map).cast<String, dynamic>()))
          .toList(),
      sons: sons,
      contact: json['contact'] is Map
          ? (json['contact'] as Map)
              .map((k, v) => MapEntry(k.toString(), v.toString()))
          : null,
    );
  }

  String libelleDemarche(String langue) =>
      demarcheLibelle[langue] ?? demarcheLibelle['fr'] ?? '';

  String perimetre(String langue) =>
      demarchePerimetre[langue] ?? demarchePerimetre['fr'] ?? '';

  String repereDe(String langue) => repere[langue] ?? repere['fr'] ?? '';

  BlocTexte? son(String cle, String langue) => sons[cle]?[langue];

  DateTime? get dateRevisionLue => DateTime.tryParse(dateRevision);

  DateTime? get dateVerificationLue => DateTime.tryParse(dateVerification);

  /// Vrai si la fiche a depasse sa date de revision : on avertit alors
  /// visuellement et oralement, et on oriente vers le service.
  bool get perimee {
    final date = dateRevisionLue;
    if (date == null) return false;
    final maintenant = DateTime.now();
    return date.isBefore(DateTime(maintenant.year, maintenant.month, maintenant.day));
  }

  bool get estDemo => statut == 'demo';
}

/// Charge le manifeste de la variante compilee.
Future<Fiche> chargerFiche({String? variante}) async {
  final nom = variante ?? kVariante;
  final brut = await rootBundle.loadString('assets/content/manifest_$nom.json');
  return Fiche.fromJson(json.decode(brut) as Map<String, dynamic>);
}

/// Verifications faites au demarrage, en plus du validateur de build.
///
/// Elles ne remplacent pas tool/valider_paquet.py : elles evitent qu'une
/// application mal packee demarre quand meme.
List<String> verifierFiche(Fiche fiche) {
  final problemes = <String>[];

  if (fiche.schemaVersion != '1.0') {
    problemes.add('Version de schema inconnue : ${fiche.schemaVersion}');
  }
  if (fiche.contentVersion.isEmpty) {
    problemes.add('contentVersion manquant.');
  }
  if (fiche.etapes.isEmpty) {
    problemes.add('La fiche ne contient aucune etape.');
  }
  final ids = <String>{};
  for (final etape in fiche.etapes) {
    if (etape.id.isEmpty) {
      problemes.add('Une etape n a pas d identifiant stable.');
    } else if (!ids.add(etape.id)) {
      problemes.add('Identifiant d etape en double : ${etape.id}');
    }
    for (final langue in fiche.langues) {
      if (etape.questionDe(langue) == null) {
        problemes.add('Question manquante pour ${etape.id} en $langue.');
      }
      if (etape.recapDe(langue, true) == null) {
        problemes.add('Recapitulatif manquant pour ${etape.id} en $langue.');
      }
    }
  }
  if (fiche.langues.isEmpty) {
    problemes.add('Aucune langue declaree.');
  }
  for (final langue in kLangues) {
    if (!fiche.langues.contains(langue)) {
      problemes.add('Langue $langue absente du manifeste.');
    }
  }
  if (!['demo', 'approuve'].contains(fiche.statut)) {
    problemes.add('Statut non autorise : ${fiche.statut}');
  }
  if (kVariante == 'pilote' && fiche.statut != 'approuve') {
    problemes.add(
      'Variante pilote : le contenu n est pas approuve (statut = ${fiche.statut}).',
    );
  }
  return problemes;
}
