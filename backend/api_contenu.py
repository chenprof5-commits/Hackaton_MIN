#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
API de contenu — chantier BACK-END (Alpha).

Ce service ne fait PAS de reconnaissance vocale : il distribue le contenu
officially validé et reçoit les propositions de mise à jour de l'API IA.

Endpoints
---------
GET  /api/sante                     état du service
GET  /api/contenu?commune=&demarche=  contenu validé à embarquer dans l'app
GET  /api/versions                  versions de contenu disponibles
GET  /api/fiche/modele              gabarit de fiche pilote (à compléter)
GET  /api/propositions              propositions en attente de relecture
POST /api/ia/propositions           l'API IA pousse une proposition (X-Cle-IA)
POST /api/propositions/<id>/valider un relecteur publie une proposition
GET  /api/propositions/<id>         détail d'une proposition

Lancement :
    python backend/api_contenu.py --port 8080

Dépendances : aucune (bibliothèque standard uniquement).
"""

import argparse
import json
import os
import re
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

RACINE = os.path.dirname(os.path.abspath(__file__))
DOSSIER_CONTENU = os.path.join(RACINE, "contenu")
DOSSIER_PROPOSITIONS = os.path.join(RACINE, "propositions")

VERSION_SERVICE = "1.0.0"

# Cle attendue dans l en-tete X-Cle-IA pour les appels de l API IA.
# Vide = appel refuse (il faut configurer la variable d environnement).
CLE_IA_ATTENDUE = os.environ.get("CLE_API_IA", "")

STATUTS_CONTENU = ("demo", "approuve")
STATUTS_PROPOSITION = ("demo", "approuve", "a_valider")


# --------------------------------------------------------------------------
# Stockage
# --------------------------------------------------------------------------

def lister_contenus():
    if not os.path.isdir(DOSSIER_CONTENU):
        return []
    return sorted(f for f in os.listdir(DOSSIER_CONTENU) if f.endswith(".json"))


def chemin_contenu(nom):
    return os.path.join(DOSSIER_CONTENU, nom)


def lister_propositions():
    if not os.path.isdir(DOSSIER_PROPOSITIONS):
        return []
    return sorted(f for f in os.listdir(DOSSIER_PROPOSITIONS) if f.endswith(".json"))


def chemin_proposition(nom):
    return os.path.join(DOSSIER_PROPOSITIONS, nom)


def ecrire_json(chemin, donnees):
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(donnees, f, ensure_ascii=False, indent=2)
        f.write("\n")


def lire_json(chemin):
    with open(chemin, "r", encoding="utf-8") as f:
        return json.load(f)


def maintenant():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


# --------------------------------------------------------------------------
# Regles de contenu
# --------------------------------------------------------------------------

def controler_manifeste(manifeste, exige_approuve=False):
    """Renvoie la liste des problemes detectes dans un manifeste."""
    problemes = []

    for champ in ("schemaVersion", "contentVersion", "statut", "commune",
                  "service", "source", "dateVerification", "dateRevision",
                  "langues", "etapes"):
        if champ not in manifeste:
            problemes.append("Champ manquant : %s" % champ)

    demarche = manifeste.get("demarche") or {}
    for champ in ("id", "libelle", "perimetre"):
        if champ not in demarche:
            problemes.append("demarche.%s manquant" % champ)

    statut = manifeste.get("statut")
    autorises = STATUTS_CONTENU if exige_approuve else STATUTS_PROPOSITION
    if statut and statut not in autorises:
        problemes.append("Statut non autorise : %s" % statut)
    if exige_approuve and statut != "approuve":
        problemes.append("Le contenu doit etre approuve pour etre publie "
                         "(statut = %s)" % statut)

    etapes = manifeste.get("etapes") or []
    if not etapes:
        problemes.append("Aucune etape dans la fiche.")

    ids = set()
    for etape in etapes:
        identifiant = etape.get("id")
        if not identifiant:
            problemes.append("Une etape n a pas d identifiant stable.")
        elif identifiant in ids:
            problemes.append("Identifiant d etape en double : %s" % identifiant)
        else:
            ids.add(identifiant)

        for champ in ("pictogramme", "texte", "question", "recap_je_lai",
                      "recap_il_manque"):
            if champ not in etape:
                problemes.append("Etape %s : champ %s manquant" % (identifiant, champ))

        for langue in manifeste.get("langues", []):
            for champ in ("question", "recap_je_lai", "recap_il_manque"):
                bloc = etape.get(champ) or {}
                if langue not in bloc:
                    problemes.append("Etape %s : %s manquant en %s"
                                     % (identifiant, champ, langue))
                elif not (bloc[langue] or {}).get("audio"):
                    problemes.append("Etape %s : %s sans piste audio en %s"
                                     % (identifiant, champ, langue))

    for champ in ("accueil", "j_ai", "il_manque", "guichet", "erreur",
                  "peremption", "fin", "a_confirmer"):
        bloc = manifeste.get("sons", {}).get(champ)
        if not bloc:
            problemes.append("Son manquant : %s" % champ)
            continue
        for langue in manifeste.get("langues", []):
            if langue not in bloc or not (bloc[langue] or {}).get("audio"):
                problemes.append("Son %s : pas de piste en %s" % (champ, langue))

    verification = manifeste.get("dateVerification")
    revision = manifeste.get("dateRevision")
    if verification and revision:
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", str(revision)):
            problemes.append("dateRevision mal formee : %s" % revision)
        elif verification > revision:
            problemes.append("dateVerification posterieure a dateRevision.")

    return problemes


def version_incrementee(version):
    """2026.12.03-1 -> 2026.12.03-2"""
    morceaux = str(version).rsplit("-", 1)
    if len(morceaux) == 2 and morceaux[1].isdigit():
        return "%s-%d" % (morceaux[0], int(morceaux[1]) + 1)
    return "%s-1" % version


# --------------------------------------------------------------------------
# Serveur
# --------------------------------------------------------------------------

class Gestionnaire(BaseHTTPRequestHandler):
    version_serveur = "FasoRelaisBackend/" + VERSION_SERVICE

    def _repondre(self, code, donnees, entetes=None):
        corps = json.dumps(donnees, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corps)))
        self.send_header("Access-Control-Allow-Origin", "*")
        for cle, valeur in (entetes or {}).items():
            self.send_header(cle, valeur)
        self.end_headers()
        self.wfile.write(corps)

    def log_message(self, format, *args):
        print("[%s] %s" % (maintenant(), format % args))

    # -- GET ---------------------------------------------------------------
    def do_GET(self):
        url = urlparse(self.path)
        parametres = parse_qs(url.query)
        chemin = url.path.rstrip("/") or "/"

        if chemin in ("/", "/api/sante"):
            return self._repondre(200, {
                "statut": "ok",
                "service": "backend-contenu",
                "version": VERSION_SERVICE,
                "horodatage": maintenant(),
                "variante_iphone": None,
            })

        if chemin == "/api/versions":
            versions = []
            for nom in lister_contenus():
                try:
                    donnees = lire_json(chemin_contenu(nom))
                except Exception:
                    continue
                versions.append({
                    "fichier": nom,
                    "contentVersion": donnees.get("contentVersion"),
                    "statut": donnees.get("statut"),
                    "demarche": (donnees.get("demarche") or {}).get("id"),
                    "commune": donnees.get("commune"),
                    "dateRevision": donnees.get("dateRevision"),
                })
            return self._repondre(200, {"versions": versions})

        if chemin == "/api/contenu":
            return self._servir_contenu(parametres)

        if chemin == "/api/fiche/modele":
            gabarit = os.path.join(RACINE, "modele", "fiche_pilote_modele.json")
            if os.path.exists(gabarit):
                return self._repondre(200, lire_json(gabarit))
            return self._repondre(404, {"erreur": "Gabarit de fiche indisponible."})

        if chemin == "/api/propositions":
            propositions = []
            for nom in lister_propositions():
                try:
                    donnees = lire_json(chemin_proposition(nom))
                except Exception:
                    continue
                propositions.append({
                    "id": donnees.get("id"),
                    "statut": donnees.get("statut"),
                    "demarche": donnees.get("demarcheId"),
                    "source": donnees.get("source"),
                    "recu_le": donnees.get("recu_le"),
                    "resume": donnees.get("resume"),
                })
            return self._repondre(200, {"propositions": propositions})

        correspondance = re.match(r"^/api/propositions/([^/]+)$", chemin)
        if correspondance:
            nom = correspondance.group(1) + ".json"
            if not os.path.exists(chemin_proposition(nom)):
                return self._repondre(404, {"erreur": "Proposition inconnue."})
            return self._repondre(200, lire_json(chemin_proposition(nom)))

        return self._repondre(404, {"erreur": "Ressource inconnue : %s" % chemin})

    def _servir_contenu(self, parametres):
        variante = (parametres.get("variante") or ["demo"])[0]
        commune = (parametres.get("commune") or [""])[0].strip()
        demarche = (parametres.get("demarche") or [""])[0].strip()

        candidats = []
        for nom in lister_contenus():
            try:
                donnees = lire_json(chemin_contenu(nom))
            except Exception:
                continue
            if variante and donnees.get("variante") != variante:
                continue
            if commune and donnees.get("commune") != commune:
                continue
            if demarche and (donnees.get("demarche") or {}).get("id") != demarche:
                continue
            candidats.append(donnees)

        if not candidats:
            return self._repondre(404, {
                "erreur": "Aucun contenu ne correspond.",
                "variante": variante, "commune": commune, "demarche": demarche,
            })

        # On publie en priorite le contenu approuve, sinon la demonstration.
        candidats.sort(key=lambda c: (c.get("statut") != "approuve", c.get("contentVersion", "")))
        return self._repondre(200, candidats[0])

    # -- POST --------------------------------------------------------------
    def do_POST(self):
        url = urlparse(self.path)
        chemin = url.path.rstrip("/") or "/"
        longueur = int(self.headers.get("Content-Length") or 0)
        corps = self.rfile.read(longueur) if longueur else b"{}"

        if chemin == "/api/ia/propositions":
            return self._recevoir_proposition(corps)

        correspondance = re.match(r"^/api/propositions/([^/]+)/valider$", chemin)
        if correspondance:
            return self._valider_proposition(correspondance.group(1), corps)

        return self._repondre(404, {"erreur": "Ressource inconnue : %s" % chemin})

    def _recevoir_proposition(self, corps):
        cle = self.headers.get("X-Cle-IA", "")
        if not CLE_IA_ATTENDUE or cle != CLE_IA_ATTENDUE:
            return self._repondre(401, {
                "erreur": "Cle API IA absente ou invalide (en-tete X-Cle-IA).",
            })
        try:
            proposition = json.loads(corps.decode("utf-8"))
        except Exception as exc:
            return self._repondre(400, {"erreur": "JSON invalide : %s" % exc})

        erreurs = controler_proposition(proposition)
        if erreurs:
            return self._repondre(422, {"erreur": "Proposition refusee.", "details": erreurs})

        identifiant = proposition.get("id") or ("prop-" + uuid.uuid4().hex[:8])
        proposition["id"] = identifiant
        proposition["statut"] = proposition.get("statut") or "a_revoir"
        proposition["recu_le"] = maintenant()
        ecrire_json(chemin_proposition(identifiant + ".json"), proposition)
        return self._repondre(201, {
            "statut": "recue",
            "id": identifiant,
            "message": "Proposition enregistree. Elle doit etre relue avant publication.",
        })

    def _valider_proposition(self, identifiant, corps):
        nom = identifiant + ".json"
        if not os.path.exists(chemin_proposition(nom)):
            return self._repondre(404, {"erreur": "Proposition inconnue."})
        proposition = lire_json(chemin_proposition(nom))
        try:
            relecture = json.loads(corps.decode("utf-8")) if corps else {}
        except Exception:
            relecture = {}

        if relecture.get("decision") == "refusee":
            proposition["statut"] = "refusee"
            proposition["relu_le"] = maintenant()
            proposition["motif_refus"] = relecture.get("motif", "")
            ecrire_json(chemin_proposition(nom), proposition)
            return self._repondre(200, {"statut": "refusee", "id": identifiant})

        manifeste = proposition.get("manifeste")
        if not isinstance(manifeste, dict):
            return self._repondre(400, {
                "erreur": "La proposition ne contient pas de manifeste.",
            })

        manifeste = dict(manifeste)
        manifeste["statut"] = "approuve"
        problemes = controler_manifeste(manifeste, exige_approuve=True)
        if problemes:
            return self._repondre(422, {
                "erreur": "Publication refusee : le contenu n est pas conforme.",
                "details": problemes,
            })

        manifeste["contentVersion"] = version_incrementee(manifeste.get("contentVersion", "0"))
        manifeste["dateValidation"] = maintenant()[:10]
        fichier = "%s.json" % (manifeste.get("demarche", {}).get("id") or identifiant)
        ecrire_json(chemin_contenu(fichier), manifeste)

        proposition["statut"] = "publiee"
        proposition["relu_le"] = maintenant()
        proposition["contentVersion"] = manifeste["contentVersion"]
        ecrire_json(chemin_proposition(nom), proposition)
        return self._repondre(200, {
            "statut": "publiee",
            "id": identifiant,
            "contentVersion": manifeste["contentVersion"],
            "fichier": fichier,
        })


def controler_proposition(proposition):
    """Controle de forme d une proposition envoyee par l API IA."""
    erreurs = []
    if not isinstance(proposition, dict):
        return ["La proposition doit etre un objet JSON."]

    if not proposition.get("source"):
        erreurs.append("source obligatoire (URL de la page officielle).")
    if not proposition.get("demarcheId"):
        erreurs.append("demarcheId obligatoire.")
    if not proposition.get("resume"):
        erreurs.append("resume obligatoire (ce qui a change, en une phrase).")
    if not proposition.get("changements"):
        erreurs.append("changements obligatoire (liste des champs modifies).")

    manifeste = proposition.get("manifeste")
    if not isinstance(manifeste, dict):
        erreurs.append("manifeste obligatoire.")
    else:
        erreurs.extend(controler_manifeste(manifeste))

    return erreurs


def main():
    parseur = argparse.ArgumentParser(description="API de contenu (chantier back-end).")
    parseur.add_argument("--port", type=int, default=8080)
    parseur.add_argument("--hote", default="127.0.0.1")
    args = parseur.parse_args()

    os.makedirs(DOSSIER_CONTENU, exist_ok=True)
    os.makedirs(DOSSIER_PROPOSITIONS, exist_ok=True)

    serveur = ThreadingHTTPServer((args.hote, args.port), Gestionnaire)
    print("API de contenu sur http://%s:%d/api/sante" % (args.hote, args.port))
    if not CLE_IA_ATTENDUE:
        print("ATTENTION : variable CLE_API_IA non definie, "
              "les appels de l API IA seront refuses.")
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        print("\nArret du serveur.")


if __name__ == "__main__":
    main()
