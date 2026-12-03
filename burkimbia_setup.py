"""Faso Relais · Création du compte API BurkimbIA et de la clé.

Parcours complet en une commande :
  1. inscription        POST /api/v1/auth/register
  2. vérification e-mail POST /api/v1/auth/verify-email   (coller le token reçu)
  3. connexion          POST /api/v1/auth/token            (JWT)
  4. acceptation CGU    POST /api/v1/auth/accept-terms    (si demandé)
  5. création de clé    POST /api/v1/auth/key              -> clé en clair, affichée UNE fois
  6. test réel          POST /api/v1/transcribe/file + POST /api/v1/tts   (2 appels de quota)

Le mot de passe est lu sans écho et n'est écrit nulle part. La clé est rangée
dans .env (jamais dans le carnet ni dans un fichier versionné).

Usage :
    .venv\\Scripts\\python.exe burkimbia_setup.py
    .venv\\Scripts\\python.exe burkimbia_setup.py --email alpha@example.bf --etape cle

L'étape par défaut est "tout" : le script s'arrête au moment de demander le
token reçu par e-mail, puis reprend au choix.
"""

from __future__ import annotations

import argparse
import base64
import getpass
import json
import os
import sys
import time
from pathlib import Path

try:
    import requests
except ImportError:
    sys.exit("Le module 'requests' est requis. Lancez : .venv\\Scripts\\python.exe -m pip install requests")

BASE = "https://api.burkimbia.com/api/v1"
PROJET = Path(__file__).resolve().parent
FICHIER_ENV = PROJET / ".env"
VOCAL_DE_TEST = PROJET / "vocaux" / "dev_L6_copie.ogg"


# --------------------------------------------------------------------------
# affichage
# --------------------------------------------------------------------------
def titre(texte: str) -> None:
    print(f"\n{'=' * 68}\n{texte}\n{'=' * 68}")


def etape(texte: str) -> None:
    print(f"\n[{texte}]")


def succes(texte: str) -> None:
    print(f"  OK   {texte}")


def info(texte: str) -> None:
    print(f"       {texte}")


def echec(texte: str) -> None:
    print(f"  ECHEC {texte}")


# --------------------------------------------------------------------------
# utilitaires
# --------------------------------------------------------------------------
def requete(methode: str, chemin: str, **kwargs) -> tuple[int, dict | str]:
    """Appel API tolérant : renvoie (code, corps analysé ou texte brut)."""
    url = BASE + chemin
    try:
        reponse = requests.request(methode, url, timeout=90, **kwargs)
    except requests.RequestException as exc:
        return 0, f"Connexion impossible : {exc}"
    try:
        return reponse.status_code, reponse.json()
    except ValueError:
        return reponse.status_code, reponse.text[:400]


def lire_env() -> dict:
    valeurs = {}
    if FICHIER_ENV.exists():
        for ligne in FICHIER_ENV.read_text(encoding="utf-8").splitlines():
            ligne = ligne.strip()
            if not ligne or ligne.startswith("#") or "=" not in ligne:
                continue
            cle, _, valeur = ligne.partition("=")
            valeurs[cle.strip()] = valeur.strip().strip('"').strip("'")
    return valeurs


def ecrire_env(**valeurs: str) -> None:
    existantes = lire_env()
    existantes.update(valeurs)
    contenu = "# Faso Relais - configuration API BurkimbIA\n"
    contenu += "# Ne pas versionner ni transmettre ce fichier.\n"
    for cle, valeur in existantes.items():
        contenu += f"{cle}={valeur}\n"
    FICHIER_ENV.write_text(contenu, encoding="utf-8")


# --------------------------------------------------------------------------
# etapes
# --------------------------------------------------------------------------
def etape_inscription(email: str | None, nom: str | None, ville: str | None, pays: str | None) -> dict:
    etape("1/6  Inscription")
    if not email:
        email = input("  Adresse e-mail  : ").strip()
    if not nom:
        nom = input("  Nom             : ").strip() or "Alpha Yaya Ouattara"
    if not ville:
        ville = input("  Ville (option)  : ").strip()
    if not pays:
        pays = input("  Pays  (option)  : ").strip()

    mot_de_passe = getpass.getpass("  Mot de passe (8 caracteres mini, invisible) : ")
    if len(mot_de_passe) < 8:
        echec("Mot de passe trop court (8 caracteres minimum).")
        return {}
    confirmation = getpass.getpass("  Confirmation     : ")
    if mot_de_passe != confirmation:
        echec("Les deux saisies different.")
        return {}

    corps = {
        "email": email,
        "name": nom,
        "password": mot_de_passe,
        "terms_accepted": True,
    }
    if ville:
        corps["city"] = ville
    if pays:
        corps["country"] = pays

    code, reponse = requete("POST", "/auth/register", json=corps)
    if code == 200 and isinstance(reponse, dict):
        succes(f"Compte cree pour {reponse.get('email', email)}")
        info(f"client_id : {reponse.get('client_id')}")
        if reponse.get("verification_required", True):
            info("Un e-mail de verification vient d'etre envoye.")
            info("Ouvrez la boite mail et relevez le token de verification.")
        else:
            info("Le compte est deja verifie, passez directement a la creation de la cle.")
        return {"email": email, "verifie": not reponse.get("verification_required", True)}
    if code == 400 or code == 409:
        echec(f"Le serveur refuse l'inscription ({code}) : {reponse}")
        info("Un compte existe peut-etre deja avec cette adresse. Utilisez --etape cle pour reprendre.")
        return {"email": email}
    echec(f"Inscription refusee (code {code}) : {reponse}")
    info("Si le code est 500, le serveur a mal gere la validation : verifiez que")
    info("l'e-mail est valide et que le mot de passe fait au moins 8 caracteres.")
    return {"email": email}


def etape_verification(email: str | None) -> bool:
    etape("2/6  Verification de l'e-mail")
    if not email:
        email = input("  Adresse e-mail  : ").strip()
    token = input("  Token recu par e-mail : ").strip()
    if not token:
        echec("Token vide, verification impossible.")
        return False

    code, reponse = requete("POST", "/auth/verify-email", json={"token": token})
    if code == 200:
        succes("E-mail verifie.")
        return True
    echec(f"Verification refusee (code {code}) : {reponse}")
    info("Le token expire peut-etre. Relancez : POST /api/v1/auth/resend-verification")
    return False


def etape_connexion(email: str | None, mot_de_passe: str | None) -> str:
    etape("3/6  Connexion")
    if not email:
        email = input("  Adresse e-mail  : ").strip()
    if not mot_de_passe:
        mot_de_passe = getpass.getpass("  Mot de passe (invisible) : ")

    code, reponse = requete(
        "POST",
        "/auth/token",
        data={"username": email, "password": mot_de_passe},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    if code == 200 and isinstance(reponse, dict) and "token" in reponse:
        succes("Connexion etablie.")
        return reponse["token"]
    echec(f"Connexion refusee (code {code}) : {reponse}")
    if code in (401, 403):
        info("E-mail non verifie ? Verifiez d'abord votre boite mail.")
    return ""


def etape_conditions(jwt: str) -> None:
    etape("4/6  Acceptation des conditions")
    version = input("  Version des CGU (laisse vide pour ignorer) : ").strip()
    if not version:
        info("Ignor : l'inscription avec terms_accepted=true suffit en general.")
        return
    code, reponse = requete(
        "POST",
        "/auth/accept-terms",
        json={"terms_version": version},
        headers={"Authorization": f"Bearer {jwt}"},
    )
    if code == 200:
        succes("Conditions acceptees.")
    else:
        info(f"Etape ignoree (code {code}) : {reponse}")


def etape_cle(jwt: str) -> str:
    etape("5/6  Creation de la cle API")
    nom_cle = input("  Nom de la cle [faso-relais-demo] : ").strip() or "faso-relais-demo"
    code, reponse = requete(
        "POST",
        "/auth/key",
        json={"name": nom_cle},
        headers={"Authorization": f"Bearer {jwt}"},
    )
    if code == 200 and isinstance(reponse, dict) and "api_key" in reponse:
        cle = reponse["api_key"]
        succes(f"Cle creee : {reponse.get('name')}")
        info(f"quota a vie      : {reponse.get('total_quota')} requetes")
        info(f"cles actives max : {reponse.get('total_keys')} (restantes : {reponse.get('remaining_slots')})")
        info(f"appels deja faits: {reponse.get('request_count')}")
        print(f"\n  >>> CLE EN CLAIR (affchee une seule fois) :\n  {cle}\n")
        ecrire_env(BURKIMBIA_API_KEY=cle, BURKIMBIA_KEY_NAME=nom_cle)
        succes(f"Cle enregistree dans {FICHIER_ENV.name}")
        return cle
    echec(f"Creation de cle refusee (code {code}) : {reponse}")
    return ""


def etape_test(cle: str) -> None:
    etape("6/6  Test reel de l'API (2 appels de quota)")
    entetes = {"X-API-Key": cle}

    # --- transcription du vocal de test du projet
    if VOCAL_DE_TEST.exists():
        with VOCAL_DE_TEST.open("rb") as flux:
            code, reponse = requete(
                "POST",
                "/transcribe/file",
                files={"file": (VOCAL_DE_TEST.name, flux, "audio/ogg")},
                data={"model": "bia-transcription-v1", "language": "mos"},
                headers=entetes,
            )
        if code == 200 and isinstance(reponse, dict):
            succes("Transcription du vocal dev_L6_copie.ogg")
            info(f"texte : {reponse.get('text')}")
            info(f"modele: {reponse.get('model')}")
        else:
            echec(f"Transcription refusee (code {code}) : {reponse}")
    else:
        info(f"Vocal absent ({VOCAL_DE_TEST}), transcription non testee.")

    # --- synthese vocale en moore
    texte = "Ne y yibeoogo. Maa faso wa?"
    code, reponse = requete(
        "POST",
        "/tts",
        json={"text": texte, "model": "bia-tts-v1"},
        headers=entetes,
    )
    if code == 200 and isinstance(reponse, dict) and reponse.get("wav"):
        donnees = reponse["wav"]
        if isinstance(donnees, str):
            donnees = donnees.encode()
        brut = base64.b64decode(donnees)
        sortie = PROJET / "burkimbia_tts_test.wav"
        sortie.write_bytes(brut)
        succes(f"Synthese vocale : {len(brut)} octets ecrits dans {sortie.name}")
        info(f"duree signalee : {reponse.get('duration')} s, {reponse.get('sample_rate')} Hz")
    else:
        echec(f"Synthese refusee (code {code}) : {reponse}")
        if code == 400 and isinstance(reponse, dict):
            info("L'API limite le texte a 250 caracteres. Pour un long message, decouper en deux.")

    # --- etat du quota
    code, reponse = requete("GET", "/auth/rate-limit-status", headers=entetes)
    if code == 200:
        info(f"quota restant : {reponse}")


# --------------------------------------------------------------------------
def principal() -> int:
    analyseur = argparse.ArgumentParser(description="Creation du compte API BurkimbIA")
    analyseur.add_argument("--email", help="adresse e-mail du compte")
    analyseur.add_argument("--nom", help="nom affiche")
    analyseur.add_argument("--ville", help="ville (optionnel)")
    analyseur.add_argument("--pays", help="pays (optionnel)")
    analyseur.add_argument(
        "--etape",
        choices=["tout", "inscription", "verification", "cle", "test"],
        default="tout",
        help="reprendre a une etape precise (defaut : tout)",
    )
    args = analyseur.parse_args()

    titre("Faso Relais · Compte API BurkimbIA")
    info(f"Base de l'API : {BASE}")
    info(f"Projet         : {PROJET}")

    env = lire_env()
    email = args.email or env.get("BURKIMBIA_EMAIL")
    cle = env.get("BURKIMBIA_API_KEY", "")

    # ---------- reprise sur une etape precise
    if args.etape == "cle":
        jwt = etape_connexion(email, None)
        if not jwt:
            return 1
        etape_conditions(jwt)
        cle = etape_cle(jwt)
        if cle:
            etape_test(cle)
        return 0 if cle else 1

    if args.etape == "verification":
        if not etape_verification(email):
            return 1
        jwt = etape_connexion(email, None)
        if not jwt:
            return 1
        etape_conditions(jwt)
        cle = etape_cle(jwt)
        if cle:
            etape_test(cle)
        return 0 if cle else 1

    if args.etape == "test":
        if not cle:
            echec("Aucune cle dans .env. Lancez d'abord les etapes inscription et cle.")
            return 1
        etape_test(cle)
        return 0

    # ---------- parcours complet
    resultat = etape_inscription(email, args.nom, args.ville, args.pays)
    if not resultat:
        return 1
    email = resultat.get("email", email)

    if not resultat.get("verifie"):
        etape("2/6  Verification de l'e-mail")
        info("L'e-mail de verification contient un lien et un token.")
        choix = input("  Vous l'avez recu ? (o/N) : ").strip().lower()
        if choix in ("o", "oui", "y", "yes"):
            if not etape_verification(email):
                return 1
        else:
            info("Relancez plus tard avec : --etape verification")
            return 2

    jwt = etape_connexion(email, None)
    if not jwt:
        return 1

    etape_conditions(jwt)
    cle = etape_cle(jwt)
    if not cle:
        return 1

    etape_test(cle)

    titre("Termine")
    succes("Compte et cle API prets.")
    info(f"Cle : {FICHIER_ENV}")
    info("Test du projet :")
    info("  .venv\\Scripts\\python.exe burkimbia_demo.py")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(principal())
    except KeyboardInterrupt:
        print("\nInterrompu.")
        sys.exit(130)
