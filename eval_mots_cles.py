"""Faso Relais · Banc d'evaluation des mots-cles, hors ligne.

Ce script ne fait pas de demonstration : il mesure. Il transcrit chaque vocal
de `demo_fr/` et de `vocaux/`, puis evalue les listes de mots-cles contre le
resultat attendu. Cela permet de regler les mots-cles sans lancer la
synthese vocale a chaque essai.

Les transcriptions sont mises en cache dans `cache_transcriptions.json` : on
ne retranscrit pas un vocal deja traite, ce qui rend le banc instantane apres
la premiere passe.

Usage :
    .venv\\Scripts\\python.exe eval_mots_cles.py
    .venv\\Scripts\\python.exe eval_mots_cles.py --retranscrire
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJET = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJET))

import fase_relais_demo as demo  # noqa: E402

CACHE = PROJET / "cache_transcriptions.json"

# (fichier, langue, demarche attendue)
CAS = [
    ("demo_fr/fr_L1_declaration.wav", "fr", "declaration"),
    ("demo_fr/fr_L1_copie.wav", "fr", "copie"),
    ("demo_fr/fr_L2_declaration.wav", "fr", "declaration"),
    ("demo_fr/fr_L2_copie.wav", "fr", "copie"),
    ("vocaux/dev_L6_declaration.ogg", "mos", "declaration"),
]


def charger_cache() -> dict:
    if CACHE.exists():
        return json.loads(CACHE.read_text(encoding="utf-8"))
    return {}


def transcrire_tout(retranscrire: bool) -> dict:
    cache = {} if retranscrire else charger_cache()
    config = demo.charger_config()

    for fichier, langue, _ in CAS:
        cle = f"{fichier}|{langue}"
        if cle in cache:
            continue
        chemin = PROJET / fichier
        if not chemin.exists():
            print(f"  absent : {fichier}")
            continue
        texte = demo.transcription_locale(chemin, config, langue)
        cache[cle] = texte
        print(f"  transcrit : {fichier}")
        print(f"             {texte[:90]}")

    CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    return cache


def main() -> int:
    analyseur = argparse.ArgumentParser(description="Banc d'evaluation des mots-cles")
    analyseur.add_argument("--retranscrire", action="store_true",
                           help="ignore le cache et retranscrit tout")
    args = analyseur.parse_args()

    config = demo.charger_config()
    print("Transcription des vocaux...")
    cache = transcrire_tout(args.retranscrire)
    print()

    # ---------- evaluation
    bonnes = claires = ambigues = mauvaises = 0
    lignes = []
    for fichier, langue, attendu in CAS:
        cle = f"{fichier}|{langue}"
        if cle not in cache:
            continue
        texte = cache[cle]
        decision, scores = demo.orienter(texte, config, langue)
        if decision == attendu:
            categorie = "bonne"
            bonnes += 1
        elif decision in ("ambigu", "incertain"):
            categorie = "clarification"
            ambigues += 1
        else:
            categorie = "mauvaise"
            mauvaises += 1
        lignes.append((fichier, langue, attendu, decision, scores, categorie))

    print(f"{'vocal':<34}{'attendu':<14}{'obtenu':<14}{'catégorie':<14}scores")
    print("-" * 96)
    for fichier, langue, attendu, decision, scores, categorie in lignes:
        detail = " ".join(f"{k[:3]}={v:.2f}" for k, v in scores.items())
        marque = {"bonne": "OK  ", "mauvaise": "ERR ", "clarification": "CLAR"}[categorie]
        print(f"{marque} {fichier.split('/')[-1]:<31}{attendu:<14}{decision:<14}{categorie:<14}{detail}")

    total = len(lignes)
    print("-" * 96)
    print(f"{bonnes} bonnes · {ambigues} demandes de clarification · {mauvaises} mauvaises "
          f"orientations · {total} vocaux")
    if total:
        print(f"Verdict : {'VOCAL LIBRE' if mauvaises == 0 and ambigues == 0 else 'PARCOURS MIXTE'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
