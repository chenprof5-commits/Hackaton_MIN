# -*- coding: utf-8 -*-
"""Refonte : la fiche et la session sont passees explicitement aux ecrans.

Raison : la resolution par InheritedWidget echoue depuis les callbacks de cadre
(construction de la route en dehors de la phase de build).
"""

import io
import os
import re
import sys

RACINE = sys.argv[1]
LIB = os.path.join(RACINE, "lib")

# ---------------------------------------------------------------- ecrans
ecrans = [
    "accueil_screen",
    "demarche_screen",
    "preparation_screen",
    "resultat_screen",
    "infos_screen",
]

for nom in ecrans:
    chemin = os.path.join(LIB, "screens", nom + ".dart")
    with io.open(chemin, "r", encoding="utf-8") as f:
        t = f.read()

    t = t.replace("import '../core/app_scope.dart';\n", "")

    if "import '../core/contenu.dart';" not in t:
        t = t.replace(
            "import '../core/theme.dart';",
            "import '../core/contenu.dart';\nimport '../core/session.dart';\nimport '../core/theme.dart';",
        )

    t = re.sub(
        r"const (\w+Screen)\(\{super\.key\}\);",
        r"const \1({super.key, required this.fiche, required this.session});\n\n"
        r"  final Fiche fiche;\n  final Session session;",
        t,
    )

    t = re.sub(r"[ ]*final scope = AppScope\.of\(context\);\n", "", t)

    t = t.replace("scope.fiche", "widget.fiche")
    t = t.replace("scope.session", "widget.session")
    t = t.replace("scope.perimee", "perimee(widget.fiche)")

    with io.open(chemin, "w", encoding="utf-8", newline="\n") as f:
        f.write(t)
    print("ecran patche :", nom)

# ---------------------------------------------------------------- application
chemin = os.path.join(LIB, "app.dart")
with io.open(chemin, "r", encoding="utf-8") as f:
    t = f.read()

t = t.replace("import 'core/app_scope.dart';\n", "")

t = t.replace(
    """          builder: (context, enfant) => AppScope(
            fiche: fiche,
            session: _session,
            child: enfant ?? const SizedBox.shrink(),
          ),
""",
    "",
)

for route, ecran in (
    ("/", "AccueilScreen"),
    ("/demarche", "DemarcheScreen"),
    ("/preparation", "PreparationScreen"),
    ("/resultat", "ResultatScreen"),
    ("/infos", "InfosScreen"),
):
    t = t.replace(
        "'%s': (contexte) => const %s()," % (route, ecran),
        "'%s': (contexte) => %s(fiche: fiche, session: _session)," % (route, ecran),
    )

with io.open(chemin, "w", encoding="utf-8", newline="\n") as f:
    f.write(t)
print("application patchee")

# ---------------------------------------------------------------- mode test
chemin = os.path.join(LIB, "core", "mode_test.dart")
with io.open(chemin, "r", encoding="utf-8") as f:
    t = f.read()

if "import 'contenu.dart';" not in t:
    t = t.replace(
        "class ModeTest {",
        "import 'contenu.dart';\n\n/// Vrai si la fiche est perimee (ou si le test T5 le simule).\nbool perimee(Fiche fiche) => fiche.perimee || ModeTest.peremptionSimulee;\n\nclass ModeTest {",
    )

with io.open(chemin, "w", encoding="utf-8", newline="\n") as f:
    f.write(t)
print("mode test patche")
