// Theme de l application.
//
// Contraintes du cahier des charges :
//   - petit ecran Android, usage a une main ;
//   - texte systeme agrandi : on ne bloque pas textScaleFactor ;
//   - boutons d au moins 48 dp (on vise 64 dp pour les actions principales) ;
//   - contraste eleve ;
//   - la couleur n est jamais le seul indice (icones + textes + formes).

import 'package:flutter/material.dart';

class Palette {
  static const Color fond = Color(0xFFFFFFFF);
  static const Color texte = Color(0xFF111111);
  static const Color texteDoux = Color(0xFF3C3C3C);
  static const Color primaire = Color(0xFF0D5280);
  static const Color succes = Color(0xFF12784A);
  static const Color alerte = Color(0xFFB45309);
  static const Color erreur = Color(0xFF9B1C1C);
  static const Color bordure = Color(0xFF1A1A1A);
}

ThemeData themeApplication() {
  final base = ThemeData(
    useMaterial3: true,
    colorScheme: ColorScheme.fromSeed(
      seedColor: Palette.primaire,
      brightness: Brightness.light,
    ).copyWith(
      surface: Palette.fond,
      onSurface: Palette.texte,
      primary: Palette.primaire,
      error: Palette.erreur,
    ),
  );

  return base.copyWith(
    scaffoldBackgroundColor: Palette.fond,
    appBarTheme: const AppBarTheme(
      backgroundColor: Palette.primaire,
      foregroundColor: Colors.white,
      elevation: 0,
      centerTitle: false,
    ),
    textTheme: base.textTheme.apply(
      bodyColor: Palette.texte,
      displayColor: Palette.texte,
    ),
    iconTheme: const IconThemeData(color: Palette.texte, size: 28),
    textButtonTheme: TextButtonThemeData(
      style: TextButton.styleFrom(
        foregroundColor: Palette.primaire,
        minimumSize: const Size(48, 48),
        textStyle: const TextStyle(fontSize: 17, fontWeight: FontWeight.w600),
      ),
    ),
  );
}

/// Hauteur minimale d un bouton d action (superieure au minimum de 48 dp).
const double kHauteurBouton = 64;
