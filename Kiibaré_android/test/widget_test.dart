// Test de fumee : l application demarre et propose les deux langues.

import 'package:flutter_test/flutter_test.dart';
import 'package:kiibare_android/app.dart';

void main() {
  testWidgets('l accueil affiche le choix de langue', (tester) async {
    await tester.pumpWidget(const App());

    // On attend l affichage du contenu (pas de pumpAndSettle : l ecran de
    // chargement a une animation en boucle).
    for (var i = 0; i < 30 && find.text('Français').evaluate().isEmpty; i++) {
      await tester.pump(const Duration(milliseconds: 100));
    }

    expect(find.text('Français'), findsOneWidget);
    expect(find.text('Mooré'), findsOneWidget);
    expect(find.text('Exercice de démonstration'), findsOneWidget);
  });
}
