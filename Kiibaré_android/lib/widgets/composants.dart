// Petits composants partages par les ecrans.

import 'package:flutter/material.dart';

import '../core/theme.dart';

/// Bandeau « Exercice de demonstration ».
/// Le texte et l icone portent l information : la couleur seule ne suffit pas.
class BandeauDemo extends StatelessWidget {
  const BandeauDemo({super.key, required this.texte});

  final String texte;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      container: true,
      label: texte,
      child: Container(
        width: double.infinity,
        color: Palette.alerte,
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
        child: Row(
          children: [
            const Icon(Icons.info_outline, color: Colors.white, size: 26),
            const SizedBox(width: 12),
            Expanded(
              child: Text(
                texte,
                style: const TextStyle(
                  color: Colors.white,
                  fontSize: 16,
                  fontWeight: FontWeight.w700,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Bouton d action principal : pictogramme + texte, 64 dp de haut minimum.
class BoutonPrincipal extends StatelessWidget {
  const BoutonPrincipal({
    super.key,
    required this.libelle,
    required this.onPressed,
    this.icone,
    this.couleur,
    this.couleurTexte,
    this.semantique,
  });

  final String libelle;
  final VoidCallback? onPressed;
  final IconData? icone;
  final Color? couleur;
  final Color? couleurTexte;
  final String? semantique;

  @override
  Widget build(BuildContext context) {
    final fond = couleur ?? Palette.primaire;
    final texte = couleurTexte ?? Colors.white;
    return Semantics(
      button: true,
      enabled: onPressed != null,
      label: semantique ?? libelle,
      child: SizedBox(
        width: double.infinity,
        height: kHauteurBouton,
        child: ElevatedButton(
          onPressed: onPressed,
          style: ElevatedButton.styleFrom(
            backgroundColor: fond,
            foregroundColor: texte,
            disabledBackgroundColor: fond.withValues(alpha: 0.4),
            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
            padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 12),
          ),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              if (icone != null) ...[
                Icon(icone, size: 30),
                const SizedBox(width: 14),
              ],
              Flexible(
                child: Text(
                  libelle,
                  textAlign: TextAlign.center,
                  style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w700),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// Bouton secondaire (contour).
class BoutonSecondaire extends StatelessWidget {
  const BoutonSecondaire({
    super.key,
    required this.libelle,
    required this.onPressed,
    this.icone,
    this.semantique,
  });

  final String libelle;
  final VoidCallback? onPressed;
  final IconData? icone;
  final String? semantique;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      button: true,
      enabled: onPressed != null,
      label: semantique ?? libelle,
      child: SizedBox(
        width: double.infinity,
        height: kHauteurBouton,
        child: OutlinedButton.icon(
          onPressed: onPressed,
          style: OutlinedButton.styleFrom(
            foregroundColor: Palette.primaire,
            side: const BorderSide(color: Palette.primaire, width: 2),
            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
            padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 12),
          ),
          icon: icone == null ? const SizedBox.shrink() : Icon(icone, size: 28),
          label: Text(
            libelle,
            textAlign: TextAlign.center,
            style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w600),
          ),
        ),
      ),
    );
  }
}

/// Affichage d un pictogramme embarque (avec repli si le fichier manque).
class Pictogramme extends StatelessWidget {
  const Pictogramme({super.key, required this.chemin, this.taille = 120});

  final String chemin;
  final double taille;

  @override
  Widget build(BuildContext context) {
    final asset = chemin.startsWith('assets/')
        ? chemin.substring('assets/'.length)
        : chemin;
    return Image.asset(
      asset,
      width: taille,
      height: taille,
      fit: BoxFit.contain,
      errorBuilder: (context, erreur, pile) => Container(
        width: taille,
        height: taille,
        decoration: BoxDecoration(
          border: Border.all(color: Palette.bordure, width: 2),
          borderRadius: BorderRadius.circular(12),
        ),
        alignment: Alignment.center,
        child: const Icon(Icons.image_not_supported_outlined, size: 40),
      ),
    );
  }
}

/// Selecteur de langue (FR / MO) affiche dans la barre de titre.
class SelecteurLangue extends StatelessWidget {
  const SelecteurLangue({
    super.key,
    required this.langue,
    required this.surChangement,
  });

  final String langue;
  final ValueChanged<String> surChangement;

  @override
  Widget build(BuildContext context) {
    Widget bouton(String code, String nom) {
      final actif = langue == code;
      return Semantics(
        button: true,
        selected: actif,
        label: 'Changer la langue : $nom',
        child: InkWell(
          onTap: () => surChangement(code),
          borderRadius: BorderRadius.circular(8),
          child: Container(
            constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
            alignment: Alignment.center,
            decoration: BoxDecoration(
              color: actif ? Colors.white : Colors.transparent,
              borderRadius: BorderRadius.circular(8),
              border: Border.all(
                color: actif ? Colors.white : Colors.white70,
                width: 2,
              ),
            ),
            child: Text(
              code.toUpperCase(),
              style: TextStyle(
                color: actif ? Palette.primaire : Colors.white,
                fontSize: 16,
                fontWeight: FontWeight.w800,
              ),
            ),
          ),
        ),
      );
    }

    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [bouton('fr', 'français'), bouton('mo', 'mooré')],
    );
  }
}
