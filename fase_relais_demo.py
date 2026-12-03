"""Faso Relais · Demonstration vocale bilingue, de bout en bout.

Ce script est le coeur de la demonstration. Il fait la chaine complete :
reception d'un vocal -> transcription -> orientation vers l'une des deux
demarches -> reponse synthetisee, dans la langue de la question.

Il fonctionne dans deux modes de calcul, choisis automatiquement :

  MODE API      si .env contient BURKIMBIA_API_KEY. On appelle la plateforme
                BurkimbIA (api.burkimbia.com). C'est le mode a montrer au jury
                pour le moore : la demonstration s'appuie sur une plateforme
                nationale.

  MODE LOCAL    sinon. On utilise les modeles deja en cache sur cette machine.
                Aucune connexion necessaire.

La langue est geree automatiquement :

  Francais : transcription locale (openai/whisper-small), synthese locale
             (facebook/mms-tts-fra). L'API BurkimbIA ne lit pas le francais :
             elle le retranscrit en charabia moore. On ne l'utilise donc pas
             pour le francais.

  Moore    : transcription API (bia-transcription-v2) avec repli local
             (Rekin226/whisper-small-moore-v0), synthese API (bia-tts-v1) avec
             repli local (facebook/mms-tts-mos).

Usage :
    .venv\\Scripts\\python.exe fase_relais_demo.py
    .venv\\Scripts\\python.exe fase_relais_demo.py --langue fr
    .venv\\Scripts\\python.exe fase_relais_demo.py --mode local
    .venv\\Scripts\\python.exe fase_relais_demo.py --fichier demo_fr/question_fr.wav
    .venv\\Scripts\\python.exe fase_relais_demo.py --texte "Je veux declarer la naissance de mon bebe"
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import re
import subprocess
import sys
import unicodedata
import wave
from difflib import SequenceMatcher
from pathlib import Path

PROJET = Path(__file__).resolve().parent
CONFIG = PROJET / "config_faso.json"
DOSSIER_VOCAUX = PROJET / "vocaux"
DOSSIER_DEMO = PROJET / "demo_fr"
SORTIE = PROJET / "reponses"

API_BASE = "https://api.burkimbia.com/api/v1"
FICHIER_ENV = PROJET / ".env"

# marqueurs typiques de chaque langue, pour la detection
MARQUEURS_FR = ("bonjour", "je ", "mon ", "ma ", "declar", "copie", "acte", "naissance",
                "bebe", "enfant", "que ", "comment", "ou ", "pour ", "pieces", "quel")
MARQUEURS_MOS = ("ɲ", "ɩ", "ɛ", "ɔ", "ᴐ", "ɯ", "ʋ", "ɓ", "ɛn", "wɛrɛ", "laɲɲɛ", "na", "bɛ")

# cache des modeles charges en memoire (indispensable pour le serveur)
_CACHE_ASR: dict = {}
_CACHE_TTS: dict = {}


# --------------------------------------------------------------------------
# affichage
# --------------------------------------------------------------------------
def titre(texte: str) -> None:
    print(f"\n{'=' * 70}\n{texte}\n{'=' * 70}")


def info(texte: str) -> None:
    print(f"  {texte}")


def ok(texte: str) -> None:
    print(f"  OK    {texte}")


def ko(texte: str) -> None:
    print(f"  ECHEC {texte}")


# --------------------------------------------------------------------------
# configuration
# --------------------------------------------------------------------------
def charger_config() -> dict:
    with CONFIG.open(encoding="utf-8") as flux:
        return json.load(flux)


def lire_cle_api() -> str:
    if not FICHIER_ENV.exists():
        return ""
    for ligne in FICHIER_ENV.read_text(encoding="utf-8").splitlines():
        ligne = ligne.strip()
        if ligne.startswith("BURKIMBIA_API_KEY="):
            return ligne.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


# --------------------------------------------------------------------------
# detection de langue
# --------------------------------------------------------------------------
def normaliser(texte: str) -> str:
    texte = unicodedata.normalize("NFD", texte.casefold())
    texte = "".join(c for c in texte if unicodedata.category(c) != "Mn")
    return " ".join(re.findall(r"[^\W_]+", texte, re.UNICODE))


def detecter_langue(texte: str) -> str:
    """Estime la langue d'un texte transcrit. Retourne 'fr', 'mos' ou 'inconnu'.

    Heuristique volontairement simple : les deux langues ont des reperes tres
    differents (accents latins reperes en moore, mots outils absents en moore).
    """
    plat = normaliser(texte)
    if not plat:
        return "inconnu"

    score_fr = 0
    for marqueur in MARQUEURS_FR:
        if f" {marqueur.strip()} " in f" {plat} ":
            score_fr += 1

    score_mos = 0
    for marqueur in MARQUEURS_MOS:
        if marqueur in plat:
            score_mos += 1

    if score_fr > score_mos:
        return "fr"
    if score_mos > score_fr:
        return "mos"
    return "inconnu"


# --------------------------------------------------------------------------
# orientation : reconnaitre la demarche
# --------------------------------------------------------------------------
def score_mot_cle(cle: str, texte: str) -> float:
    """Meilleure ressemblance entre un mot-cle et un morceau du texte transcrit.

    Compare le mot-cle a chaque fenetre du texte de longueur voisine : c'est ce
    qui permet de reconnaitre un mot-cle au milieu d'une phrase, meme quand la
    transcription est imparfaite.
    """
    cle, texte = normaliser(cle), normaliser(texte)
    if not cle or not texte:
        return 0.0
    longueur = len(cle)
    meilleur = 0.0
    for largeur in {max(2, longueur - 1), longueur, longueur + 1}:
        for i in range(max(1, len(texte) - largeur + 1)):
            fenetre = texte[i:i + largeur]
            meilleur = max(meilleur, SequenceMatcher(None, cle, fenetre).ratio())
    return meilleur


def orienter(texte: str, config: dict, langue: str) -> tuple[str, dict]:
    """Retourne (decision, scores).

    decision vaut :
      'declaration' ou 'copie'  -> demarche reconnue
      'ambigu'                   -> les deux demarches ressortent, il faut trancher
      'incertain'                -> rien ne ressort, il faut demander une precision
    """
    intentions = config["intentions"]
    cle_mots = "mots_cles_mos" if langue == "mos" else "mots_cles_fr"

    scores = {}
    for nom, fiche in intentions.items():
        mots = fiche.get(cle_mots) or []
        scores[nom] = max((score_mot_cle(m, texte) for m in mots), default=0.0)

    classes = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    (nom1, s1), (nom2, s2) = classes[0], classes[1]
    seuil = config.get("seuil", 0.8)
    marge = config.get("marge", 0.1)

    if s1 < seuil:
        return "incertain", scores
    if s2 >= seuil and s1 - s2 < marge:
        return "ambigu", scores
    return nom1, scores


# --------------------------------------------------------------------------
# audio
# --------------------------------------------------------------------------
def signal_local(chemin: Path) -> tuple[object, int]:
    """Convertit n'importe quel format audio vers du 16 kHz mono."""
    import numpy as np
    import imageio_ffmpeg

    sortie = subprocess.run(
        [imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-i", str(chemin), "-t", "31",
         "-ac", "1", "-ar", "16000", "-f", "f32le", "pipe:1"],
        capture_output=True, check=True,
    ).stdout
    return np.frombuffer(sortie, dtype="<f4"), 16000


def nettoyer_deraillement(texte: str, max_mots: int = 60) -> str:
    """Enleve les repetitions parasites en boucle.

    Certains modeles de transcription CTC bouclent sur un mot quand l'audio
    contient un silence. Le debut de la phrase est bon, mais la suite se
    repete indefiniment ("n soab n soab n soab ..."). On detecte la boucle et
    on coupe au bon endroit.
    """
    mots = texte.split()
    if not mots:
        return texte

    for i in range(len(mots) - 2):
        if mots[i] == mots[i + 1] == mots[i + 2]:
            return " ".join(mots[:i])

    for taille in (4, 3, 2):
        for i in range(len(mots) - 2 * taille + 1):
            groupe = mots[i:i + taille]
            if mots[i + taille:i + 2 * taille] == groupe:
                return " ".join(mots[:i])

    if len(mots) > max_mots:
        return " ".join(mots[:max_mots])
    return texte


# --------------------------------------------------------------------------
# transcription
# --------------------------------------------------------------------------
def _meilleur_score(texte: str, config: dict, langue: str) -> float:
    """Meilleur score de reconnaissance atteint par une transcription.

    Sert de routeur : une transcription qui atteint le seuil prouve qu'elle
    est dans la bonne langue.
    """
    cle_mots = "mots_cles_mos" if langue == "mos" else "mots_cles_fr"
    scores = []
    for fiche in config["intentions"].values():
        for mot in fiche.get(cle_mots) or []:
            scores.append(score_mot_cle(mot, texte))
    return max(scores, default=0.0)


def transcrire_et_router(chemin: Path, config: dict, mode: str = "auto",
                         cle: str = "") -> tuple[str, str, str]:
    """Transcrit un vocal et determine sa langue.

    Retourne (texte, langue, origine).

    Principe : on transcrit d'abord en francais. Si la transcription atteint le
    seuil de reconnaissance, la question est francaise, on s'arretes la. Sinon
    on transcrit en moore (via l'API si elle est disponible, sinon en local)
    et on garde la lecture qui reconnait le mieux sa langue.

    Pourquoi pas la detection de langue de Whisper ? Parce qu'elle se trompe
    sur du moore : le modele general rend du francais hallucine sur un vocal
    moore. En revanche, le modele specialise recognise bien le moore, et le
    score de reconnaissance tranche sans ambiguite.
    """
    seuil = config.get("seuil", 0.8)

    texte_fr = transcription_locale(chemin, config, "fr")
    score_fr = _meilleur_score(texte_fr, config, "fr")
    if score_fr >= seuil:
        return texte_fr, "fr", "FR (modele local)"

    texte_mos = ""
    origine = ""
    if mode != "local" and cle:
        try:
            texte_mos = transcription_api(chemin, cle, config, "mos")
            origine = "moore (API BurkimbIA)"
        except Exception:
            texte_mos = ""
    if not texte_mos:
        try:
            texte_mos = transcription_locale(chemin, config, "mos")
            origine = "moore (modele local)"
        except Exception:
            texte_mos = ""

    if not texte_mos:
        return texte_fr, "fr", "FR (modele local)"

    score_mos = _meilleur_score(texte_mos, config, "mos")
    if score_mos > score_fr:
        return texte_mos, "mos", origine
    return texte_fr, "fr", "FR (modele local)"


def transcription_api(chemin: Path, cle: str, config: dict, langue: str) -> str:
    import requests

    modele = config["audio"].get("modele_asr_api", "bia-transcription-v2")
    donnees = {"model": modele}
    if langue == "mos":
        donnees["language"] = "mos"

    with chemin.open("rb") as flux:
        reponse = requests.post(
            f"{API_BASE}/transcribe/file",
            files={"file": (chemin.name, flux, "audio/ogg")},
            data=donnees,
            headers={"X-API-Key": cle},
            timeout=180,
        )
    if reponse.status_code != 200:
        raise RuntimeError(f"API transcription {reponse.status_code} : {reponse.text[:200]}")
    return nettoyer_deraillement(reponse.json().get("text", "").strip())


def _charger_asr(modele: str):
    """Charge (et met en cache) un modele de reconnaissance vocale.

    Le cache est indispensable pour le serveur : sans lui, chaque message
    recharge le modele (plusieurs secondes) et le jury croit que le systeme
    est lent ou casse.
    """
    if modele in _CACHE_ASR:
        return _CACHE_ASR[modele]

    from transformers import (WhisperFeatureExtractor, WhisperTokenizerFast,
                              WhisperForConditionalGeneration)

    element = (
        WhisperFeatureExtractor.from_pretrained("openai/whisper-small"),
        WhisperTokenizerFast.from_pretrained(modele, extra_special_tokens={}),
        WhisperForConditionalGeneration.from_pretrained(modele).eval(),
    )
    _CACHE_ASR[modele] = element
    return element


def _charger_tts(modele: str):
    """Charge (et met en cache) un modele de synthese vocale."""
    if modele in _CACHE_TTS:
        return _CACHE_TTS[modele]

    from transformers import AutoTokenizer, VitsModel

    element = (AutoTokenizer.from_pretrained(modele), VitsModel.from_pretrained(modele).eval())
    _CACHE_TTS[modele] = element
    return element


def transcription_locale(chemin: Path, config: dict, langue: str) -> str:
    """Transcription locale.

    Francais : openai/whisper-small, qui reconnait bien le francais.
    Moore    : Rekin226/whisper-small-moore-v0, specialises sur le moore.
    """
    import torch

    if langue == "fr":
        modele = config["audio"].get("modele_asr_fr", "openai/whisper-small")
    else:
        modele = config["audio"].get("modele_asr_mos", "Rekin226/whisper-small-moore-v0")

    extracteur, decodeur, asr = _charger_asr(modele)

    signal, frequence = signal_local(chemin)
    x = extracteur(signal, sampling_rate=frequence, return_tensors="pt", return_attention_mask=True)

    code_langue = "fr" if langue == "fr" else "yo"
    with torch.inference_mode():
        ids = asr.generate(x.input_features, attention_mask=x.attention_mask,
                           language=code_langue, task="transcribe", max_new_tokens=128)
    return decodeur.batch_decode(ids, skip_special_tokens=True)[0].strip()


# --------------------------------------------------------------------------
# synthese vocale
# --------------------------------------------------------------------------
def synthese_api(texte: str, cle: str, config: dict) -> bytes:
    import requests

    modele = config["audio"].get("modele_tts_api", "bia-tts-v1")
    reponse = requests.post(
        f"{API_BASE}/tts",
        json={"text": texte[:250], "model": modele},
        headers={"X-API-Key": cle},
        timeout=180,
    )
    if reponse.status_code != 200:
        raise RuntimeError(f"API TTS {reponse.status_code} : {reponse.text[:200]}")
    donnees = reponse.json().get("wav", "")
    if isinstance(donnees, str):
        donnees = donnees.encode()
    return base64.b64decode(donnees)


def synthese_locale(texte: str, config: dict, langue: str) -> bytes:
    """Synthese locale : retourne les octets WAV (16 bits mono).

    Francais : facebook/mms-tts-fra.
    Moore    : facebook/mms-tts-mos.
    """
    import numpy as np
    import torch

    if langue == "fr":
        modele = config["audio"].get("modele_tts_fr", "facebook/mms-tts-fra")
    else:
        modele = config["audio"].get("modele_tts_mos", "facebook/mms-tts-mos")

    tokenizer, tts = _charger_tts(modele)

    with torch.inference_mode():
        entrees = tokenizer(texte, return_tensors="pt")
        signal = tts(**entrees).waveform[0].cpu().numpy()

    tampon = io.BytesIO()
    with wave.open(tampon, "wb") as fichier:
        fichier.setnchannels(1)
        fichier.setsampwidth(2)
        fichier.setframerate(tts.config.sampling_rate)
        fichier.writeframes((np.clip(signal, -1, 1) * 32767).astype("<i2").tobytes())
    return tampon.getvalue()


# --------------------------------------------------------------------------
# scenario
# --------------------------------------------------------------------------
def choisir_vocal(fourni: str | None) -> Path | None:
    if fourni:
        chemin = Path(fourni)
        if not chemin.is_absolute():
            chemin = PROJET / chemin
        return chemin if chemin.exists() else None

    for dossier in (DOSSIER_DEMO, DOSSIER_VOCAUX):
        if not dossier.exists():
            continue
        vocaux = sorted(
            p for p in dossier.iterdir()
            if p.suffix.lower() in (".ogg", ".opus", ".mp3", ".m4a", ".wav")
        )
        if vocaux:
            return vocaux[0]
    return None


def reponse_pour(decision: str, config: dict, langue: str) -> tuple[str, str, str, str]:
    """Retourne (reponse_complete, reponse_vocale, reponse_fr, etiquette).

    La reponse complete est le texte affiche a l'ecran (avec toutes les
    pieces). La reponse vocale est une version courte : une reponse vocale
    de 20 secondes est une mauvaise reponse vocale, et la synthese prend
    d'autant plus de temps.
    """
    intentions = config["intentions"]
    suffixe = "_moore" if langue == "mos" else "_fr"

    if decision in intentions:
        fiche = intentions[decision]
        complete = fiche.get(f"reponse{suffixe}", "")
        vocale = fiche.get(f"reponse_courte{suffixe}", "") or complete
        return (complete, vocale, fiche.get("reponse_fr", ""),
                fiche.get("libelle_fr", decision))

    inconnue = config["reponse_inconnue"]
    complete = inconnue.get(f"reponse{suffixe}", "")
    vocale = inconnue.get(f"reponse_courte{suffixe}", "") or complete
    return (complete, vocale, inconnue.get("reponse_fr", ""), "Demande non reconnue")


def prechauffer(cle: str) -> None:
    """Demarre les workers GPU avant la demande reelle.

    Sans ca, la premiere requete paie le demarrage du worker : le jury attend
    20 a 45 secondes sur une page blanche. Le warmup ne consomme pas de quota.
    """
    import requests

    try:
        for service in ("transcription", "tts"):
            requests.post(f"{API_BASE}/warmup", json={"service": service},
                          headers={"X-API-Key": cle}, timeout=30)
        info("Workers precharges (pas de quota consomme)")
    except Exception:
        info("Prechauffage ignore : ce n'est pas bloquant.")


def main() -> int:
    analyseur = argparse.ArgumentParser(description="Demonstration vocale Faso Relais")
    analyseur.add_argument("--mode", choices=["auto", "api", "local"], default="auto")
    analyseur.add_argument("--langue", choices=["auto", "fr", "mos"], default="auto",
                           help="langue attendue de la question (auto = detection)")
    analyseur.add_argument("--fichier", help="vocal a traiter")
    analyseur.add_argument("--texte", help="simuler une demande sans audio")
    analyseur.add_argument("--sans-audio", action="store_true", help="ne pas ecrire de fichier audio")
    args = analyseur.parse_args()

    config = charger_config()
    cle = lire_cle_api()

    if args.mode == "api" and not cle:
        ko("Mode API demande mais aucune cle dans .env. Lancez burkimbia_setup.py")
        return 1

    titre("Faso Relais · Demonstration vocale bilingue")
    info(f"Mode          : {args.mode.upper()}")
    info(f"Fiches        : {len(config['intentions'])} demarche(s) configuree(s)")
    info("Langues       : francais (local) | moore (API, repli local)")

    vocal = None
    # ---------- transcription
    if args.texte:
        texte = args.texte
        info("\n[1] Texte fourni directement (simulation)")
    else:
        vocal = choisir_vocal(args.fichier)
        if vocal is None:
            ko("Aucun vocal trouve. Placez un fichier dans vocaux/ ou demo_fr/, ou utilisez --texte.")
            return 1
        info(f"\n[1] Vocal : {vocal.relative_to(PROJET) if vocal.is_relative_to(PROJET) else vocal.name}")

        langue = args.langue if args.langue != "auto" else None
        if langue is None:
            # On deduit la langue du nom de fichier quand il la renseigne.
            nom = vocal.stem.lower()
            if "fr" in nom or "francais" in nom:
                langue = "fr"
            elif "mos" in nom or "moore" in nom:
                langue = "mos"

        if langue == "fr":
            # Le francais passe toujours en local : l'API ne le lit pas.
            try:
                texte = transcription_locale(vocal, config, "fr")
                ok(f"Transcription (FR, local) : {texte}")
                langue = "fr"
            except Exception as exc:
                ko(f"Transcription impossible : {exc}")
                return 1
        else:
            # Moore : on essaie l'API, on bascule en local si elle echoue.
            if args.mode == "local" or not cle:
                try:
                    texte = transcription_locale(vocal, config, "mos")
                    ok(f"Transcription (moore, local) : {texte}")
                    langue = "mos"
                except Exception as exc:
                    ko(f"Transcription impossible : {exc}")
                    return 1
            else:
                if args.mode == "auto":
                    prechauffer(cle)
                try:
                    texte = transcription_api(vocal, cle, config, "mos")
                    ok(f"Transcription (moore, API) : {texte}")
                    langue = "mos"
                except Exception as exc:
                    ko(f"Transcription API impossible : {exc}")
                    info("Bascule automatique en local.")
                    try:
                        texte = transcription_locale(vocal, config, "mos")
                        ok(f"Transcription (moore, local) : {texte}")
                        langue = "mos"
                    except Exception as exc2:
                        ko(f"Echec local aussi : {exc2}")
                        return 1

    # ---------- detection de langue si le texte vient de --texte
    if args.texte:
        detectee = detecter_langue(texte)
        langue = detectee if detectee != "inconnu" else config.get("langue_defaut", "fr")
        info(f"    langue detectee : {langue}")

    # ---------- orientation
    info("\n[2] Orientation de la demande")
    decision, scores = orienter(texte, config, langue)
    for nom, valeur in scores.items():
        info(f"    {nom:14s} {valeur:.2f}")
    if decision == "incertain":
        info("    -> incertain : le systeme demande une precision (comportement sur)")
    elif decision == "ambigu":
        info("    -> ambigu : les deux demarches ressortent, il faut trancher")
    else:
        info(f"    -> {decision} reconnu")

    # ---------- reponse
    reponse, reponse_vocale, reponse_fr, etiquette = reponse_pour(decision, config, langue)
    info("\n[3] Reponse")
    info(f"    Langue    : {langue}")
    info(f"    Demarche  : {etiquette}")
    info(f"    (FR)     : {reponse_fr[:150]}")
    if langue == "mos":
        info(f"    (moore)  : {reponse[:150]}")

    if not reponse:
        ko("Aucune reponse dans config_faso.json pour cette langue et cette demarche.")
        return 1

    # ---------- synthese
    info("\n[4] Synthese vocale")
    if langue == "fr":
        # Le francais passe en local : l'API TTS est specialisee moore et
        # prononce le francais de facon incomprehensible.
        try:
            audio = synthese_locale(reponse, config, "fr")
            ok(f"Audio genere (local, {len(audio)} octets)")
        except Exception as exc:
            ko(f"Synthese impossible : {exc}")
            return 1
    else:
        if args.mode == "local" or not cle:
            try:
                audio = synthese_locale(reponse, config, "mos")
                ok(f"Audio genere (local, {len(audio)} octets)")
            except Exception as exc:
                ko(f"Synthese impossible : {exc}")
                return 1
        else:
            try:
                audio = synthese_api(reponse_vocale, cle, config)
                ok(f"Audio genere (API, {len(audio)} octets)")
            except Exception as exc:
                ko(f"Synthese API impossible : {exc}")
                info("Bascule automatique en local.")
                try:
                    audio = synthese_locale(reponse, config, "mos")
                    ok(f"Audio genere (local, {len(audio)} octets)")
                except Exception as exc2:
                    ko(f"Echec local aussi : {exc2}")
                    return 1

    if not args.sans_audio:
        SORTIE.mkdir(exist_ok=True)
        base = vocal.stem if vocal else "simulation"
        nom = f"{base}_{langue}_{decision}.wav"
        chemin = SORTIE / nom
        chemin.write_bytes(audio)
        ok(f"Reponse ecrite : {chemin.relative_to(PROJET)}")

    # ---------- pour le jury
    titre("Scenario a dire au jury")
    if decision in config["intentions"]:
        info("1. Le parent envoie un vocal sur WhatsApp, dans sa langue.")
        info("2. Le systeme transcrit sa demande mot pour mot.")
        info(f"3. Il identifie la demarche : {etiquette}.")
        info(f"4. Il repond par la voix, en {langue}, avec les pieces a preparer.")
    else:
        info("1. Le parent envoie un vocal sur WhatsApp, dans sa langue.")
        info("2. Le systeme transcrit sa demande mot pour mot.")
        info("3. Il ne la reconnait pas et pose une question de precision.")
        info("   -> C'est le comportement voulu : mieux vaut demander que se tromper.")
    info("Le parent peut reecouter la reponse ou la transferer a un proche.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nInterrompu.")
        sys.exit(130)
