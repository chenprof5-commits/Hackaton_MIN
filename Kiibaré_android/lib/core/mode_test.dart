// Options de test reservees a la variante de demonstration.
//
// Elles permettent de reproduire a la main les cas de la recette T5 :
//   - simuler une fiche perimee ;
//   - simuler un son manquant.
// Elles ne modifient jamais le contenu du manifeste.

import 'contenu.dart';

/// Vrai si la fiche est perimee (ou si le test T5 le simule).
bool perimee(Fiche fiche) => fiche.perimee || ModeTest.peremptionSimulee;

class ModeTest {
  static bool peremptionSimulee = false;
  static bool sonManquantSimule = false;

  static void reinitialiser() {
    peremptionSimulee = false;
    sonManquantSimule = false;
  }
}
