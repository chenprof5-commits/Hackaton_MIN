#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Génération des ressources embarquées de l'application « AVANT LE GUICHET ».

Produit :
  assets/pictos/*.png      pictogrammes (formes neutres, dessinés par le script)
  assets/audio/fr/*.mp3    pistes vocales françaises  (facebook/mms-tts-fra)
  assets/audio/mo/*.mp3    pistes vocales mooré      (facebook/mms-tts-mos)
  assets/content/manifest_demo.json    fiche de démonstration (fictive)
  assets/content/manifest_pilote.json   gabarit de fiche pilote (à compléter par Alpha)

Toutes les pistes sont produites EN LOCAL (aucun service distant, aucun quota).
Les voix sont des synthèses : elles ne constituent pas un enregistrement validé
par un locuteur. Le contrôle qualité se fait par aller-retour ASR (tool/verifier_voix.py).

Usage :
    python tool/generer_assets.py            # ne regénère que ce qui manque
    python tool/generer_assets.py --force    # regénère tout
"""

import argparse
import json
import os
import shutil
import struct
import subprocess
import sys
import zlib

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(RACINE, "assets")
PICTOS = os.path.join(ASSETS, "pictos")
AUDIO_FR = os.path.join(ASSETS, "audio", "fr")
AUDIO_MO = os.path.join(ASSETS, "audio", "mo")
CONTENU = os.path.join(ASSETS, "content")

MODELE_FR = "facebook/mms-tts-fra"
MODELE_MO = "facebook/mms-tts-mos"

# --------------------------------------------------------------------------
# Contenu de démonstration : entièrement fictif.
# Aucun service réel, aucun guichet réel, aucune donnée administrative réelle.
# --------------------------------------------------------------------------

DEMO = {
    "schemaVersion": "1.0",
    "contentVersion": "demo-2026.12.03-1",
    "variante": "demo",
    "statut": "demo",
    "commune": "Commune de démonstration",
    "demarche": {
        "id": "copie_acte_demo",
        "libelle": {
            "fr": "Demander une copie d'un acte de naissance",
            "mo": "Sɛb-akt ki a bɛn na sɔgɔma, o bɛnɛ na kɔpie a bɛ laɲɲɛ",
        },
        "perimetre": {
            "fr": "Démonstration fictive : aucun service réel, aucune demande réelle.",
            "mo": "Dɛmɔnstrasiɔn fictive : bɛnɛ faso yɛɛrɛ walima.",
        },
    },
    "service": "Service public de démonstration (fictif)",
    "repere": {
        "fr": "Guichet fictif : bâtiment A, premier étage, à côté de la porte bleue.",
        "mo": "Guichet fictif : bâtiment A, à côté de la porte bleue.",
    },
    "source": "Contenu fictif créé pour la démonstration du 3 décembre 2026. "
              "Aucune source administrative réelle.",
    "dateVerification": "2026-12-03",
    "dateRevision": "2026-12-31",
    "langues": ["fr", "mo"],
    "etapes": [
        {
            "id": "carte_ronde",
            "pictogramme": "assets/pictos/carte_ronde.png",
            "texte": {
                "fr": "la carte ronde",
                "mo": "la karte rɔndi",
            },
            "question": {
                "fr": "Avez-vous la carte ronde ?",
                "mo": "A laɲɲa karte rɔndi wɛ?",
            },
            "recap_je_lai": {
                "fr": "Vous avez la carte ronde.",
                "mo": "A laɲɲa karte rɔndi.",
            },
            "recap_il_manque": {
                "fr": "Il vous manque la carte ronde.",
                "mo": "A ma laɲɲa karte rɔndi.",
            },
        },
        {
            "id": "carte_carree",
            "pictogramme": "assets/pictos/carte_carree.png",
            "texte": {
                "fr": "la carte carrée",
                "mo": "la karte kare",
            },
            "question": {
                "fr": "Avez-vous la carte carrée ?",
                "mo": "A laɲɲa karte kare wɛ?",
            },
            "recap_je_lai": {
                "fr": "Vous avez la carte carrée.",
                "mo": "A laɲɲa karte kare.",
            },
            "recap_il_manque": {
                "fr": "Il vous manque la carte carrée.",
                "mo": "A ma laɲɲa karte kare.",
            },
        },
        {
            "id": "carte_triangle",
            "pictogramme": "assets/pictos/carte_triangle.png",
            "texte": {
                "fr": "la carte triangle",
                "mo": "la karte trilɔŋ",
            },
            "question": {
                "fr": "Avez-vous la carte triangle ?",
                "mo": "A laɲɲa karte trilɔŋ wɛ?",
            },
            "recap_je_lai": {
                "fr": "Vous avez la carte triangle.",
                "mo": "A laɲɲa karte trilɔŋ.",
            },
            "recap_il_manque": {
                "fr": "Il vous manque la carte triangle.",
                "mo": "A ma laɲɲa karte trilɔŋ.",
            },
        },
    ],
    "sons": {
        "accueil": {
            "fr": "Bonjour. Avant le guichet. Exercice de démonstration. "
                  "Répondez en touchant l'écran, l'application vous guide à voix haute.",
            "mo": "Ma faso! A bɛnɛ na kɛnɛyaa sɔgɔma bɛnɛyaa laɲɲɛ. "
                  "Dɛmɔnstrasiɔn. A sɔntɲɛ laɲɲa, o bɛnɛ na faso.",
        },
        "j_ai": {
            "fr": "D'accord, je l'ai.",
            "mo": "A bɛn, a laɲɲa ma.",
        },
        "il_manque": {
            "fr": "D'accord, cet élément vous manque.",
            "mo": "A bɛn, a ma laɲɲa o.",
        },
        "guichet": {
            "fr": "Rendez-vous au guichet de démonstration : bâtiment A, premier étage, "
                  "à côté de la porte bleue.",
            "mo": "Ɲɩɩɩ ma faso bɛnɛ na sɔgɔma bɛnɛyaa laɲɲɛ.",
        },
        "erreur": {
            "fr": "Une erreur est survenue. Revenez en arrière ou réessayez.",
            "mo": "Ma faso! A bɛn na faso bɛnɛyaa kɔfã.",
        },
        "peremption": {
            "fr": "Attention. Cette fiche n'est plus à jour. "
                  "Vérifiez les informations auprès du service avant de vous déplacer.",
            "mo": "Ma faso! A bɛnɛ na kɔfã kɛnɛyaa laɲɲa laɲɲa, "
                  "a bɛnɛ na faso bɛnɛyaa sɔgɔma.",
        },
        "fin": {
            "fr": "Préparation terminée. Bonne visite au guichet.",
            "mo": "Kɛnɛyaa sɔgɔma sɛbɛn. Bɔn sɔgɔma bɛnɛyaa laɲɲɛ.",
        },
        "a_confirmer": {
            "fr": "Cet élément n'est pas encore confirmé. Vérifiez-le avant de partir.",
            "mo": "A bɛnɛ na yɛɛrɛ o laɲɲa ma sɔgɔma. A bɛnɛ na kɔfã laɲɲa wɛrɛ.",
        },
    },
}

# Gabarit de fiche pilote : structure conforme, valeurs encore à faire valider.
# Les marqueurs <...> et les valeurs fictives font échouer la validation pilote.
PILOTE = {
    "schemaVersion": "1.0",
    "contentVersion": "pilote-a-complir-1",
    "variante": "pilote",
    "statut": "a_valider",
    "commune": "<commune à confirmer par Alpha>",
    "demarche": {
        "id": "<identifiant stable de la démarche>",
        "libelle": {
            "fr": "<libellé de la démarche, validé par le service>",
            "mo": "<libellé en mooré, à faire valider par un locuteur>",
        },
        "perimetre": {
            "fr": "<périmètre exact couvert par cette fiche>",
            "mo": "<périmètre en mooré>",
        },
    },
    "service": "<nom du service responsable de la lecture de la fiche>",
    "repere": {
        "fr": "<repère d'accès au guichet : bâtiment, étage, repère visuel>",
        "mo": "<repère d'accès en mooré>",
    },
    "source": "<référence administrative : portail, circulaire, date de publication>",
    "dateVerification": "<AAAA-MM-JJ>",
    "dateRevision": "<AAAA-MM-JJ>",
    "langues": ["fr", "mo"],
    "etapes": [
        {
            "id": "<identifiant stable de l'élément 1>",
            "pictogramme": "assets/pictos/<pictogramme de l'élément 1>",
            "texte": {
                "fr": "<nom de la pièce, dans le libellé validé>",
                "mo": "<nom de la pièce en mooré>",
            },
            "question": {
                "fr": "<question posée à l'usager, dans la langue affichée>",
                "mo": "<question en mooré>",
            },
            "recap_je_lai": {
                "fr": "<phrase lue quand l'usager a la pièce>",
                "mo": "<phrase en mooré>",
            },
            "recap_il_manque": {
                "fr": "<phrase lue quand la pièce manque>",
                "mo": "<phrase en mooré>",
            },
        }
    ],
    "sons": {
        "accueil": {"fr": "<accueil en français>", "mo": "<accueil en mooré>"},
        "j_ai": {"fr": "<réponse « je l'ai »>", "mo": "<mooré>"},
        "il_manque": {"fr": "<réponse « il me manque »>", "mo": "<mooré>"},
        "guichet": {"fr": "<repère du guichet, en français>", "mo": "<mooré>"},
        "erreur": {"fr": "<message d'erreur>", "mo": "<mooré>"},
        "peremption": {"fr": "<avertissement de fiche périmée>", "mo": "<mooré>"},
        "fin": {"fr": "<message de fin>", "mo": "<mooré>"},
        "a_confirmer": {"fr": "<message élément non confirmé>", "mo": "<mooré>"},
    },
}

# --------------------------------------------------------------------------
# Pictogrammes : formes neutres dessinées sans dépendance graphique.
# --------------------------------------------------------------------------

import numpy as np  # noqa: E402  (après les constantes pour garder la lecture simple)

TAILLE = 192
SS = 4  # suréchantillonnage pour lisser les bords


def _grille():
    n = TAILLE * SS
    y, x = np.mgrid[0:n, 0:n].astype(np.float64)
    return x, y, n


def _disque(x, y, cx, cy, r):
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r


def _carre(x, y, cx, cy, c):
    return (np.abs(x - cx) <= c / 2) & (np.abs(y - cy) <= c / 2)


def _triangle(x, y, cx, cy, c):
    h = c * 0.87
    yy = y - (cy - h / 2)
    return (yy >= 0) & (np.abs(x - cx) <= (c / 2) * (1 - yy / h))


def _segment(x, y, x1, y1, x2, y2, r):
    dx, dy = x2 - x1, y2 - y1
    l2 = dx * dx + dy * dy
    t = np.clip(((x - x1) * dx + (y - y1) * dy) / max(l2, 1e-9), 0, 1)
    px, py = x1 + t * dx, y1 + t * dy
    return (x - px) ** 2 + (y - py) ** 2 <= r * r


def _to_rgba(mask, couleur, n=None):
    if n is None:
        n = TAILLE * SS
    img = np.zeros((n, n, 4), dtype=np.uint8)
    img[..., 0] = couleur[0]
    img[..., 1] = couleur[1]
    img[..., 2] = couleur[2]
    img[..., 3] = np.where(mask, couleur[3], 0).astype(np.uint8)
    return img


def _reduire(img):
    h = img.shape[0] // SS
    return img.reshape(h, SS, h, SS, 4).mean(axis=(1, 3)).astype(np.uint8)


def ecrire_png(chemin, rgba):
    h, w, _ = rgba.shape
    brut = b"".join(b"\x00" + rgba[y].tobytes() for y in range(h))

    def morceau(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += morceau(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
    png += morceau(b"IDAT", zlib.compress(brut, 9))
    png += morceau(b"IEND", b"")
    with open(chemin, "wb") as f:
        f.write(png)


BLEU = (13, 82, 128, 255)
VERT = (18, 120, 74, 255)
ROUGE = (170, 40, 40, 255)
NOIR = (25, 25, 25, 255)
ORANGE = (214, 118, 20, 255)


def generer_pictos(force=False):
    os.makedirs(PICTOS, exist_ok=True)
    x, y, n = _grille()
    c = n * 0.62
    centre = n / 2

    fichiers = {
        "carte_ronde.png": _to_rgba(_disque(x, y, centre, centre, c / 2), BLEU),
        "carte_carree.png": _to_rgba(_carre(x, y, centre, centre, c), BLEU),
        "carte_triangle.png": _to_rgba(_triangle(x, y, centre, centre + c * 0.06, c), BLEU),
        "guichet.png": _to_rgba(
            _carre(x, y, centre, centre, c * 0.95) | _carre(x, y, centre, centre + c * 0.2, c * 0.3),
            VERT,
        ),
        "je_lai.png": _to_rgba(
            _segment(x, y, n * 0.28, n * 0.52, n * 0.45, n * 0.70, n * 0.07)
            | _segment(x, y, n * 0.45, n * 0.70, n * 0.75, n * 0.30, n * 0.07),
            VERT,
        ),
        "il_manque.png": _to_rgba(
            _segment(x, y, n * 0.32, n * 0.32, n * 0.68, n * 0.68, n * 0.06)
            | _segment(x, y, n * 0.68, n * 0.32, n * 0.32, n * 0.68, n * 0.06),
            ROUGE,
        ),
        "avertissement.png": _to_rgba(
            _triangle(x, y, centre, centre + c * 0.05, c)
            & ~(
                _carre(x, y, centre, centre + c * 0.02, n * 0.06)
                | _disque(x, y, centre, centre + c * 0.24, n * 0.035)
            ),
            ORANGE,
        ),
        "document.png": _to_rgba(
            _carre(x, y, centre, centre, c * 0.72)
            & ~(
                _segment(x, y, centre - c * 0.22, centre - c * 0.18, centre + c * 0.22, centre - c * 0.18, n * 0.02)
                | _segment(x, y, centre - c * 0.22, centre - c * 0.02, centre + c * 0.10, centre - c * 0.02, n * 0.02)
                | _segment(x, y, centre - c * 0.22, centre + c * 0.14, centre + c * 0.22, centre + c * 0.14, n * 0.02)
            ),
            NOIR,
        ),
    }
    for nom, img in fichiers.items():
        chemin = os.path.join(PICTOS, nom)
        if force or not os.path.exists(chemin):
            ecrire_png(chemin, _reduire(img))
            print("  pictogramme :", nom)
    return list(fichiers.keys())


# --------------------------------------------------------------------------
# Synthèse vocale locale
# --------------------------------------------------------------------------


def _ffmpeg():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return shutil.which("ffmpeg")


def synthetiser(texte, modele, wav_cible):
    import torch
    from transformers import AutoTokenizer, VitsModel

    tokenizer = AutoTokenizer.from_pretrained(modele)
    model = VitsModel.from_pretrained(modele)
    entrees = tokenizer(texte, return_tensors="pt")
    with torch.no_grad():
        onde = model(**entrees).waveform[0].cpu().numpy()
    import scipy.io.wavfile as wavfile

    taux = model.config.sampling_rate
    pic = np.clip(onde, -1.0, 1.0)
    data = (pic * 32767.0).astype(np.int16)
    wavfile.write(wav_cible, taux, data)
    return len(pic) / float(taux)


def vers_mp3(wav_cible, mp3_cible):
    exe = _ffmpeg()
    if exe:
        cmd = [
            exe, "-y", "-loglevel", "error", "-i", wav_cible,
            "-codec:a", "libmp3lame", "-b:a", "32k", "-ar", "16000", "-ac", "1", mp3_cible,
        ]
        try:
            res = subprocess.run(cmd, capture_output=True, timeout=180)
            if res.returncode == 0 and os.path.exists(mp3_cible):
                return True
            print("   ffmpeg a échoué :", res.stderr.decode("utf-8", "ignore")[:300])
        except Exception as exc:
            print("   ffmpeg :", exc)
    shutil.copyfile(wav_cible, mp3_cible.replace(".mp3", ".wav"))
    return False


def generer_audio(force=False):
    import torch

    torch.set_num_threads(max(1, (os.cpu_count() or 4) - 1))
    os.makedirs(AUDIO_FR, exist_ok=True)
    os.makedirs(AUDIO_MO, exist_ok=True)

    plan = []  # (langue, cle, modele, dossier, texte)
    for etape in DEMO["etapes"]:
        for suffixe, champ in (("question", "question"),
                               ("recap_je_lai", "recap_je_lai"),
                               ("recap_il_manque", "recap_il_manque")):
            plan.append(("mo", "etape_%s_%s" % (etape["id"], suffixe),
                         MODELE_MO, AUDIO_MO, etape[champ]["mo"]))
            plan.append(("fr", "etape_%s_%s" % (etape["id"], suffixe),
                         MODELE_FR, AUDIO_FR, etape[champ]["fr"]))
    for cle, contenu in DEMO["sons"].items():
        plan.append(("mo", "son_%s" % cle, MODELE_MO, AUDIO_MO, contenu["mo"]))
        plan.append(("fr", "son_%s" % cle, MODELE_FR, AUDIO_FR, contenu["fr"]))

    chemins = {}
    modeles_charges = {}
    for langue, cle, modele, dossier, texte in plan:
        cible = os.path.join(dossier, cle + ".mp3")
        chemins["%s/%s" % (langue, cle)] = cible
        if not force and os.path.exists(cible):
            continue
        if modele not in modeles_charges:
            print("  chargement du modèle :", modele)
            from transformers import AutoTokenizer, VitsModel
            modeles_charges[modele] = (
                AutoTokenizer.from_pretrained(modele),
                VitsModel.from_pretrained(modele),
            )
        tokenizer, mod = modeles_charges[modele]
        import scipy.io.wavfile as wavfile

        entrees = tokenizer(texte, return_tensors="pt")
        with torch.no_grad():
            onde = mod(**entrees).waveform[0].cpu().numpy()
        pic = np.clip(onde, -1.0, 1.0)
        wav_cible = os.path.join(dossier, "_tmp_" + cle + ".wav")
        wavfile.write(wav_cible, mod.config.sampling_rate, (pic * 32767.0).astype(np.int16))
        vers_mp3(wav_cible, cible)
        if os.path.exists(wav_cible):
            os.remove(wav_cible)
        print("  voix %s/%s  (%.1f s)" % (langue, cle, len(pic) / float(mod.config.sampling_rate)))
    return chemins


# --------------------------------------------------------------------------
# Manifestes
# --------------------------------------------------------------------------


def annoter_audio(fiche, prefixe):
    """Transforme les textes en {langue: {texte, audio}} et ajoute les chemins des pistes.

    prefixe : "audio/fr" ou "audio/mo" pour le nom de fichier, "fr"/"mo" pour la langue.
    """
    def bloc(texte, langue, cle_fichier):
        return {
            langue: {
                "texte": texte,
                "audio": "assets/%s/%s.mp3" % (prefixe[0], cle_fichier),
            }
        }

    sortie = dict(fiche)
    etapes = []
    for etape in fiche["etapes"]:
        e = dict(etape)
        base = "etape_%s" % etape["id"]
        e["question"] = {
            "fr": {"texte": etape["question"]["fr"],
                   "audio": "assets/audio/fr/%s_question.mp3" % base},
            "mo": {"texte": etape["question"]["mo"],
                   "audio": "assets/audio/mo/%s_question.mp3" % base},
        }
        e["recap_je_lai"] = {
            "fr": {"texte": etape["recap_je_lai"]["fr"],
                   "audio": "assets/audio/fr/%s_recap_je_lai.mp3" % base},
            "mo": {"texte": etape["recap_je_lai"]["mo"],
                   "audio": "assets/audio/mo/%s_recap_je_lai.mp3" % base},
        }
        e["recap_il_manque"] = {
            "fr": {"texte": etape["recap_il_manque"]["fr"],
                   "audio": "assets/audio/fr/%s_recap_il_manque.mp3" % base},
            "mo": {"texte": etape["recap_il_manque"]["mo"],
                   "audio": "assets/audio/mo/%s_recap_il_manque.mp3" % base},
        }
        etapes.append(e)
    sortie["etapes"] = etapes
    sons = {}
    for cle, valeurs in fiche["sons"].items():
        sons[cle] = {
            "fr": {"texte": valeurs["fr"], "audio": "assets/audio/fr/son_%s.mp3" % cle},
            "mo": {"texte": valeurs["mo"], "audio": "assets/audio/mo/son_%s.mp3" % cle},
        }
    sortie["sons"] = sons
    return sortie


def ecrire_manifestes():
    os.makedirs(CONTENU, exist_ok=True)
    demo = annoter_audio(DEMO, "audio/fr")
    pilote = annoter_audio(PILOTE, "audio/fr")
    for nom, data in (("manifest_demo.json", demo), ("manifest_pilote.json", pilote)):
        with open(os.path.join(CONTENU, nom), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
        print("  manifeste :", nom)


def main():
    parseur = argparse.ArgumentParser()
    parseur.add_argument("--force", action="store_true")
    args = parseur.parse_args()

    print("1/3 pictogrammes")
    generer_pictos(force=args.force)
    print("2/3 pistes vocales (local, hors ligne)")
    generer_audio(force=args.force)
    print("3/3 manifestes")
    ecrire_manifestes()
    print("Terminé.")


if __name__ == "__main__":
    main()
