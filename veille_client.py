"""Client de veille ministérielle pour Faso Relais (connecté à n8n).

Interroge les webhooks du workflow n8n ``Veille infos Burkina`` :
  - GET  /webhook/infos
  - GET  /webhook/services
  - POST /webhook/veille-refresh

Maintient un cache local (``veille_cache.json``) pour assurer la continuité
si n8n est momentanément indisponible, et fournit un moteur de recherche
pour répondre aux questions citoyennes dans le chatbot.
"""

from __future__ import annotations

import json
import os
import re
import time
import unicodedata
from pathlib import Path
from typing import Any

import requests

PROJET = Path(__file__).resolve().parent
FICHIER_CACHE = PROJET / "veille_cache.json"
DOSSIER_BACKEND_CONTENU = PROJET / "backend" / "contenu"
MANIFEST_DEMO_ANDROID = PROJET / "Kiibaré_android" / "assets" / "content" / "manifest_demo.json"
N8N_BASE_URL = os.environ.get("N8N_BASE_URL", "http://127.0.0.1:5678").rstrip("/")
BACKEND_CONTENU_URL = os.environ.get("BACKEND_CONTENU_URL", "http://127.0.0.1:8080").rstrip("/")
CLE_API_IA = os.environ.get("CLE_API_IA", "")

STOPWORDS_FR = {
    "a", "au", "aux", "avec", "ce", "ces", "cette", "comment", "d", "dans", "de",
    "des", "du", "elle", "en", "est", "et", "etre", "faire", "il", "ils", "info",
    "infos", "information", "informations", "je", "l", "la", "le", "les", "leur",
    "ma", "me", "mes", "mon", "ne", "nos", "nous", "on", "ou", "par", "pas", "plus",
    "pour", "qu", "que", "quel", "quelle", "quelles", "quels", "qui", "quoi", "sa",
    "savoir", "se", "ses", "son", "sont", "sur", "ta", "te", "tes", "ton", "tous",
    "tout", "toute", "toutes", "tu", "un", "une", "veut", "veux", "voudrais", "vous",
    "y", "actualite", "actualites", "actu", "actus", "nouvelle", "nouvelles",
    "dernier", "derniere", "dernieres", "derniers", "recent", "recente", "recentes",
    "burkina", "faso", "ministere", "ministeres", "bonjour", "salut", "merci",
    "svp", "pouvez", "peux", "avoir", "obtenir", "trouver", "donner", "site",
}

DOMAINES_KEYWORDS = {
    "sante": ("sante", "hopital", "chu", "csps", "medecin", "medicament", "vaccin", "paludisme", "epidemie", "infirmier", "agrement", "clinique", "maladie"),
    "education": ("education", "ecole", "eleve", "enseignant", "universite", "etudiant", "bourse", "examen", "bac", "bepc", "cep", "rentree", "concours", "formation", "campus", "bachelier", "licence", "master", "orientation", "ujkz", "unb", "unz", "udoc", "bobo", "koudougou", "dedougou", "sankara", "mesri", "mebapln"),
    "agriculture": ("agricole", "agriculture", "recolte", "agropastorale", "elevage", "eleveur", "semence", "engrais", "cereale", "mais", "riz", "peche", "barrage", "souverainete"),
    "emploi": ("emploi", "recrutement", "stage", "chomage", "insertion", "fonction", "concours", "metier", "jeunesse", "entrepreneuriat"),
    "securite": ("securite", "defense", "militaire", "police", "gendarmerie", "vdp", "sapeurs", "protection", "frontiere", "routiere"),
    "justice": ("justice", "tribunal", "magistrat", "juridique", "judiciaire", "prison", "droits", "avocat", "greffe", "casier"),
    "economie": ("economie", "finance", "finances", "budget", "impot", "douane", "fiscal", "tresor", "marche", "marches", "appel", "offres", "commerce", "industrie", "entreprise", "fcfa", "banque", "lanaya"),
    "energie_mines": ("energie", "electricite", "sonabel", "solaire", "mine", "mines", "minier", "orpaillage", "carburant", "gasoil", "gaz"),
    "infrastructures": ("route", "bitumage", "pont", "chantier", "construction", "urbanisme", "logement", "transport", "aeroport", "eau", "forage", "sotraco", "ccva"),
    "numerique": ("numerique", "digital", "internet", "telecom", "plateforme", "identifiant", "cyber", "fasosign", "dematerialis", "poste", "enrolement"),
    "culture_sport": ("culture", "sport", "fespaco", "siao", "festival", "tourisme", "patrimoine", "cinema", "etalons", "football", "cyclisme"),
    "administration": ("conseil", "ministres", "decret", "arrete", "etat", "civil", "commune", "region", "journal", "officiel", "jobf", "cnib", "passeport", "demarche", "demarches", "procedure", "procedures", "guichet", "service", "public", "primature", "audience", "legalis"),
    "social": ("solidarite", "famille", "humanitaire", "deplaces", "femme", "enfant", "handicap", "cnss", "pension", "retraite", "allocation"),
    "diplomatie": ("diplomatie", "ambassade", "cooperation", "aes", "cedeao", "onu", "diaspora", "visa", "sommet"),
}

LABELS_DOMAINES = {
    "sante": "Santé",
    "education": "Éducation & Universités",
    "agriculture": "Agriculture & Élevage",
    "emploi": "Emploi & Concours",
    "securite": "Sécurité & Défense",
    "justice": "Justice",
    "economie": "Économie, Finances & Marchés publics",
    "energie_mines": "Énergie & Mines",
    "infrastructures": "Infrastructures & Transports",
    "numerique": "Numérique & Services en ligne",
    "culture_sport": "Culture & Sport",
    "administration": "Administration & Démarches",
    "social": "Action sociale & Famille",
    "diplomatie": "Diplomatie & Coopération",
    "autre": "Actualités gouvernementales",
}


def normaliser_texte(texte: str) -> str:
    """Minuscules sans accents ni ponctuation."""
    decomposed = unicodedata.normalize("NFD", (texte or "").casefold())
    sans_accents = "".join(c for c in decomposed if unicodedata.category(c) != "Mn")
    return " ".join(re.findall(r"[^\W_]+", sans_accents, re.UNICODE))


def _lire_cache() -> dict[str, Any]:
    if FICHIER_CACHE.exists():
        try:
            return json.loads(FICHIER_CACHE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"infos": [], "domaines": {}, "services": [], "categories": [], "updated_at": 0}


def _ecrire_cache(data: dict[str, Any]) -> None:
    try:
        FICHIER_CACHE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def statut_n8n() -> dict[str, Any]:
    """Vérifie si n8n et le back-end de contenu répondent et retourne l'état global."""
    ok = False
    try:
        r = requests.get(f"{N8N_BASE_URL}/healthz", timeout=2)
        ok = r.status_code == 200
    except Exception:
        ok = False

    backend_ok = False
    try:
        rb = requests.get(f"{BACKEND_CONTENU_URL}/api/sante", timeout=2)
        backend_ok = rb.status_code == 200
    except Exception:
        backend_ok = False

    cache = _lire_cache()
    contenus = fetch_contenus_valides()
    return {
        "n8n_url": N8N_BASE_URL,
        "n8n_en_ligne": ok,
        "backend_contenu_url": BACKEND_CONTENU_URL,
        "backend_contenu_en_ligne": backend_ok,
        "nb_contenus_valides": len(contenus.get("items", [])),
        "nb_infos_cache": len(cache.get("infos", [])),
        "nb_services_cache": len(cache.get("services", [])),
        "updated_at": cache.get("updated_at", 0),
    }


def _resumer_manifeste(m: dict[str, Any], via_backend: bool) -> dict[str, Any]:
    dem = m.get("demarche") or {}
    lib = dem.get("libelle") or {}
    rep = m.get("repere") or {}
    etapes = [
        (e.get("texte") or {}).get("fr", "")
        for e in (m.get("etapes") or [])
        if (e.get("texte") or {}).get("fr")
    ]
    return {
        "id": dem.get("id", ""),
        "contentVersion": m.get("contentVersion", ""),
        "variante": m.get("variante", ""),
        "statut": m.get("statut", ""),
        "commune": m.get("commune", ""),
        "service": m.get("service", ""),
        "libelle_fr": lib.get("fr", ""),
        "libelle_mo": lib.get("mo", ""),
        "repere_fr": rep.get("fr", ""),
        "source": m.get("source", ""),
        "dateVerification": m.get("dateVerification", ""),
        "dateRevision": m.get("dateRevision", ""),
        "etapes_fr": etapes,
        "via_backend": via_backend,
    }


def fetch_contenus_valides() -> dict[str, Any]:
    """Récupère les fiches officielles depuis backend/api_contenu.py (ou disque)."""
    items: list[dict[str, Any]] = []
    via_backend = False

    try:
        rv = requests.get(f"{BACKEND_CONTENU_URL}/api/versions", timeout=2)
        if rv.status_code == 200:
            via_backend = True
            vus = set()
            for v in rv.json().get("versions", []):
                dem = v.get("demarche") or ""
                if not dem or dem in vus:
                    continue
                vus.add(dem)
                rc = requests.get(
                    f"{BACKEND_CONTENU_URL}/api/contenu",
                    params={"variante": "", "demarche": dem},
                    timeout=2,
                )
                if rc.status_code == 200:
                    items.append(_resumer_manifeste(rc.json(), True))
    except Exception:
        via_backend = False

    if not items:
        fichiers = []
        if DOSSIER_BACKEND_CONTENU.is_dir():
            fichiers.extend(sorted(DOSSIER_BACKEND_CONTENU.glob("*.json")))
        if not fichiers and MANIFEST_DEMO_ANDROID.exists():
            fichiers.append(MANIFEST_DEMO_ANDROID)
        for fp in fichiers:
            try:
                items.append(_resumer_manifeste(json.loads(fp.read_text(encoding="utf-8")), False))
            except Exception:
                continue

    return {"total": len(items), "via_backend": via_backend, "items": items}


def fetch_infos(domaine: str = "", canal: str = "", q: str = "", limit: int = 100) -> dict[str, Any]:
    """Récupère les actualités collectées par n8n (avec repli sur cache local)."""
    params: dict[str, Any] = {"limit": min(max(limit, 1), 200)}
    if domaine:
        params["domaine"] = domaine
    if canal:
        params["canal"] = canal
    if q:
        params["q"] = q

    try:
        r = requests.get(f"{N8N_BASE_URL}/webhook/infos", params=params, timeout=5)
        if r.status_code == 200:
            payload = r.json()
            if not domaine and not canal and not q and payload.get("items"):
                cache = _lire_cache()
                cache["infos"] = payload["items"]
                cache["domaines"] = payload.get("domaines", {})
                cache["updated_at"] = int(time.time())
                _ecrire_cache(cache)
            return {
                "total": payload.get("total", len(payload.get("items", []))),
                "domaines": payload.get("domaines", {}),
                "items": payload.get("items", []),
                "via_n8n": True,
            }
    except Exception:
        pass

    cache = _lire_cache()
    items = cache.get("infos", [])
    if domaine:
        items = [i for i in items if i.get("domaine") == domaine]
    if canal:
        items = [i for i in items if i.get("canal") == canal]
    if q:
        qn = normaliser_texte(q)
        items = [i for i in items if qn in normaliser_texte(f"{i.get('titre', '')} {i.get('resume', '')}")]
    return {
        "total": len(items),
        "domaines": cache.get("domaines", {}),
        "items": items[:limit],
        "via_n8n": False,
    }


def fetch_services(categorie: str = "") -> dict[str, Any]:
    """Récupère l'annuaire officiel des démarches, universités et services (via n8n)."""
    params = {"categorie": categorie} if categorie else {}
    try:
        r = requests.get(f"{N8N_BASE_URL}/webhook/services", params=params, timeout=5)
        if r.status_code == 200:
            payload = r.json()
            if not categorie and payload.get("items"):
                cache = _lire_cache()
                cache["services"] = payload["items"]
                cache["categories"] = payload.get("categories", [])
                cache["updated_at"] = int(time.time())
                _ecrire_cache(cache)
            return {
                "total": payload.get("total", len(payload.get("items", []))),
                "categories": payload.get("categories", []),
                "items": payload.get("items", []),
                "via_n8n": True,
            }
    except Exception:
        pass

    cache = _lire_cache()
    items = cache.get("services", [])
    if categorie:
        items = [s for s in items if s.get("categorie") == categorie]
    return {
        "total": len(items),
        "categories": cache.get("categories", []),
        "items": items,
        "via_n8n": False,
    }


def refresh_veille(attendre_s: float = 9.0) -> dict[str, Any]:
    """Déclenche une collecte fraîche sur n8n puis met à jour le cache local."""
    declenche = False
    try:
        r = requests.post(f"{N8N_BASE_URL}/webhook/veille-refresh", timeout=6)
        declenche = r.status_code in (200, 201, 202)
    except Exception:
        declenche = False

    if declenche and attendre_s > 0:
        time.sleep(attendre_s)

    infos = fetch_infos(limit=200)
    services = fetch_services()
    return {
        "declenche": declenche,
        "via_n8n": infos["via_n8n"],
        "total_infos": infos["total"],
        "domaines": infos["domaines"],
        "total_services": services["total"],
    }


def _detecter_domaine(tokens: list[str], norm_q: str) -> str:
    meilleur_dom = ""
    meilleur_score = 0
    for dom, kws in DOMAINES_KEYWORDS.items():
        score = 0
        for kw in kws:
            if kw in tokens or (len(kw) >= 4 and kw in norm_q):
                score += 2 if kw in tokens else 1
        if score > meilleur_score:
            meilleur_score = score
            meilleur_dom = dom
    return meilleur_dom if meilleur_score > 0 else ""


def rechercher_reponse_veille(question: str) -> dict[str, Any]:
    """Cherche la meilleure réponse dans la veille ministérielle et l'annuaire n8n."""
    norm_q = normaliser_texte(question)
    tokens = [t for t in norm_q.split() if len(t) >= 2 and t not in STOPWORDS_FR]
    domaine = _detecter_domaine(tokens, norm_q)

    infos_data = fetch_infos(limit=200)
    services_data = fetch_services()
    contenus_data = fetch_contenus_valides()
    via_n8n = infos_data["via_n8n"] or services_data["via_n8n"]

    # 0. Scorer les fiches approuvees du back-end (backend/api_contenu.py)
    contenus_scores: list[tuple[float, dict[str, Any]]] = []
    for c in contenus_data.get("items", []):
        if c.get("statut") != "approuve":
            continue
        blob = normaliser_texte(f"{c.get('libelle_fr', '')} {c.get('commune', '')} {c.get('service', '')} {' '.join(c.get('etapes_fr', []))}")
        score = sum(2.5 for t in tokens if t in blob)
        if score >= 2.5:
            contenus_scores.append((score, c))
    contenus_scores.sort(key=lambda x: x[0], reverse=True)

    # 1. Scorer les fiches de l'annuaire officiel (/webhook/services)
    services_scores: list[tuple[float, dict[str, Any]]] = []
    for srv in services_data.get("items", []):
        blob = normaliser_texte(f"{srv.get('nom', '')} {srv.get('categorie', '')} {srv.get('description', '')}")
        score = 0.0
        for t in tokens:
            if t in blob:
                score += 2.5 if t in normaliser_texte(srv.get("nom", "")) else 1.5
        if any(k in norm_q for k in ("universite", "universites", "fac", "bachelier", "campus", "etudiant")) and srv.get("categorie") in ("universites", "enseignement_superieur"):
            score += 2.0
        if any(k in norm_q for k in ("demarche", "demarches", "procedure", "service public", "examen", "cep", "audience", "jobf", "journal officiel", "tresor", "agrement")) and srv.get("categorie") == "demarches":
            score += 1.5
        if score >= 2.0:
            services_scores.append((score, srv))
    services_scores.sort(key=lambda x: x[0], reverse=True)

    # 2. Scorer les articles / communiqués / JT (/webhook/infos)
    infos_scores: list[tuple[float, dict[str, Any]]] = []
    demande_jt = any(k in norm_q for k in ("journal televise", "jt", "rtb", "television", "telejournal", "13h", "20h", "19h"))
    demande_presse = any(k in norm_q for k in ("sidwaya", "aib", "lefaso", "burkina24", "presse", "media", "medias"))
    demande_actus = demande_jt or demande_presse or any(k in norm_q for k in ("actualite", "actualites", "actu", "nouvelle", "nouvelles", "dernier", "derniere", "dernieres", "derniers", "veille", "quoi de neuf", "communique", "conseil des ministres"))

    for item in infos_data.get("items", []):
        titre_n = normaliser_texte(item.get("titre", ""))
        src_n = normaliser_texte(item.get("source", ""))
        blob = normaliser_texte(f"{item.get('titre', '')} {item.get('resume', '')} {item.get('source', '')} {item.get('ministere', '')}")
        score = 0.0
        for t in tokens:
            if t in titre_n:
                score += 3.0
            elif t in src_n:
                score += 2.5
            elif t in blob:
                score += 1.5
        if demande_jt and item.get("canal") == "tv":
            score += 4.0
            if "jt" in titre_n:
                score += 2.0
        if demande_presse and item.get("canal") == "presse":
            score += 3.0
        if domaine and item.get("domaine") == domaine:
            score += 2.0 if demande_actus or tokens else 3.0
        if demande_actus and not domaine and not tokens:
            score += 1.0
        if score >= 2.0:
            infos_scores.append((score, item))
    infos_scores.sort(key=lambda x: (x[0], x[1].get("date", "")), reverse=True)

    top_services = [s for _, s in services_scores[:3]]
    top_infos = [i for _, i in infos_scores[:4]]

    # Si l'utilisateur demande explicitement les actualités générales / JT sans mot-clé précis
    if not top_infos and not top_services and (demande_actus or domaine):
        fallback = [
            i for i in infos_data.get("items", [])
            if (not demande_jt or i.get("canal") == "tv")
            and (not demande_presse or i.get("canal") == "presse")
            and (not domaine or i.get("domaine") == domaine)
        ][:4]
        top_infos = fallback

    if not top_services and not top_infos and not contenus_scores:
        return {
            "trouve": False,
            "demarche": "incertain",
            "etiquette": "Demande non reconnue",
            "reponse_texte": "",
            "reponse_vocale": "",
            "sources_veille": [],
            "via_n8n": via_n8n,
        }

    lignes = []
    sources_veille = []
    voix_parts = []

    if contenus_scores and (not top_infos or contenus_scores[0][0] >= infos_scores[0][0]):
        c = contenus_scores[0][1]
        label = f"Fiche validée · {c.get('commune', 'Officiel')}"
        etapes_txt = "\n".join(f"• {e}" for e in c.get("etapes_fr", []))
        lignes.append(f"{c.get('libelle_fr', '')} ({c.get('service', '')})")
        if c.get("repere_fr"):
            lignes.append(f"Guichet : {c['repere_fr']}")
        if etapes_txt:
            lignes.append(f"Pièces à préparer :\n{etapes_txt}")
        lignes.append(f"Vérifié le {c.get('dateVerification', '')} · Source : {c.get('source', '')}")
        sources_veille.append({
            "type": "contenu_valide",
            "titre": c.get("libelle_fr", c.get("id", "")),
            "source": c.get("source", "Back-end contenu"),
            "domaine": "administration",
            "url": "",
        })
        voix_parts.append(f"Pour {c.get('libelle_fr', '')}, rendez-vous à {c.get('repere_fr', c.get('service', ''))}.")
        demarche = c.get("id", "contenu_valide")
    elif top_services and (not top_infos or services_scores[0][0] >= infos_scores[0][0]):
        label = "Annuaire officiel des services publics"
        lignes.append("Voici les informations trouvées dans l'annuaire officiel des services du Burkina Faso :")
        for srv in top_services:
            desc = srv.get("description", "")
            url = srv.get("url", "")
            lien = f" ({url})" if url else ""
            lignes.append(f"• {srv['nom']}{lien} : {desc}")
            sources_veille.append({
                "type": "service",
                "titre": srv["nom"],
                "source": srv.get("source", "Annuaire officiel"),
                "domaine": srv.get("categorie", "demarches"),
                "url": url,
            })
        voix_parts.append(f"Concernant {top_services[0]['nom']}, {top_services[0]['description']}")
        if top_infos:
            lignes.append("\nDernières publications liées :")
            for inf in top_infos[:2]:
                lignes.append(f"• {inf['titre']} [{inf.get('source', '')}]")
                sources_veille.append({
                    "type": "info",
                    "titre": inf["titre"],
                    "source": inf.get("source", ""),
                    "domaine": inf.get("domaine", "autre"),
                    "url": inf.get("url", ""),
                    "date": inf.get("date", ""),
                })
        demarche = "veille_services"
    else:
        dom_aff = LABELS_DOMAINES.get(domaine or top_infos[0].get("domaine", "autre"), "Veille ministères")
        if demande_jt:
            label = "Journal Télévisé & Vidéos · RTB / AIB"
            lignes.append("Voici les dernières éditions du Journal Télévisé et reportages TV :")
        elif demande_presse:
            label = "Presse nationale · Sidwaya, AIB, Lefaso, Burkina24"
            lignes.append("Voici les dernières actualités de la presse nationale :")
        else:
            label = f"Veille ministères · {dom_aff}"
            lignes.append(f"Voici les informations les plus récentes recueillies sur les canaux officiels ({dom_aff}) :")
        for inf in top_infos:
            date_txt = (inf.get("date") or "")[:10]
            resume = (inf.get("resume") or "").strip()
            extrait = f" — {resume[:160]}..." if resume and resume != inf.get("titre") else ""
            lignes.append(f"• {inf['titre']} ({inf.get('source', 'Officiel')}, {date_txt}){extrait}")
            sources_veille.append({
                "type": "info",
                "titre": inf["titre"],
                "source": inf.get("source", ""),
                "domaine": inf.get("domaine", "autre"),
                "url": inf.get("url", ""),
                "date": inf.get("date", ""),
            })
        premier = top_infos[0]
        voix_parts.append(f"Voici une information récente de {premier.get('source', 'sources officielles')} : {premier['titre']}.")
        if len(top_infos) > 1:
            voix_parts.append(f"Une autre annonce concerne : {top_infos[1]['titre']}.")
        if top_services:
            lignes.append(f"\nService associé : {top_services[0]['nom']} — {top_services[0]['description']}")
        demarche = "veille_infos"

    return {
        "trouve": True,
        "demarche": demarche,
        "etiquette": label,
        "reponse_texte": "\n".join(lignes),
        "reponse_vocale": " ".join(voix_parts)[:320],
        "sources_veille": sources_veille,
        "via_n8n": via_n8n,
    }


def _charger_modele_manifeste() -> dict[str, Any]:
    """Charge un manifeste de base pour structurer une proposition conforme."""
    for chemin in (MANIFEST_DEMO_ANDROID, PROJET / "backend" / "contenu" / "copie_acte_demo.json"):
        if chemin.exists():
            try:
                return json.loads(chemin.read_text(encoding="utf-8"))
            except Exception:
                pass
    return {}


def generer_propositions_depuis_veille(pousser: bool = False) -> dict[str, Any]:
    """Détecte dans la veille n8n les publications liées aux démarches/état civil
    et prépare des propositions conformes à ``api_ia/contrat_proposition.schema.json``.
    Si ``pousser=True`` et ``CLE_API_IA`` est définie, les envoie au back-end.
    """
    infos = fetch_infos(limit=200).get("items", [])
    base = _charger_modele_manifeste()
    today = time.strftime("%Y-%m-%d")
    mots_demarches = ("etat civil", "acte de naissance", "declaration de naissance", "dgmec", "extrait", "cnib", "passeport", "identifiant unique", "demarche", "guichet")

    propositions = []
    for item in infos:
        if item.get("canal") not in ("site", "service", "enseignement"):
            continue
        blob = normaliser_texte(f"{item.get('titre', '')} {item.get('resume', '')} {item.get('source', '')}")
        if not any(m in blob for m in mots_demarches):
            continue
        if not item.get("url"):
            continue
        demarche_id = "declaration_naissance" if "declaration" in blob else "copie_acte"
        manifeste = json.loads(json.dumps(base)) if base else {}
        manifeste["statut"] = "a_valider"
        manifeste["variante"] = "pilote"
        manifeste["contentVersion"] = f"{demarche_id}-{today}-1"
        manifeste["dateVerification"] = today
        manifeste["dateRevision"] = f"{int(today[:4]) + 1}{today[4:]}"
        manifeste["source"] = f"{item.get('source', 'Veille n8n')} ({item.get('url')})"
        if isinstance(manifeste.get("demarche"), dict):
            manifeste["demarche"]["id"] = demarche_id

        prop = {
            "id": f"prop-{item.get('id', 'veille')}",
            "source": item.get("url", ""),
            "sourceDate": (item.get("date") or today)[:10],
            "demarcheId": demarche_id,
            "resume": f"Détection veille ({item.get('source', '')}) : {item.get('titre', '')[:160]}",
            "changements": [
                {
                    "champ": "source",
                    "ancien": str(base.get("source", ""))[:120],
                    "nouveau": item.get("url", ""),
                }
            ],
            "contenu_a_relire": [
                f"Vérifier l'impact de « {item.get('titre', '')[:120]} » sur la fiche {demarche_id}."
            ],
            "extrait_justificatif": (item.get("resume") or item.get("titre") or "")[:240],
            "confiance": 0.65,
            "manifeste": manifeste,
        }
        propositions.append(prop)
        if len(propositions) >= 5:
            break

    envoyees = []
    erreurs = []
    if pousser and propositions:
        headers = {"Content-Type": "application/json", "X-Cle-IA": CLE_API_IA}
        for prop in propositions:
            try:
                r = requests.post(
                    f"{BACKEND_CONTENU_URL}/api/ia/propositions",
                    json=prop,
                    headers=headers,
                    timeout=4,
                )
                if r.status_code in (200, 201):
                    envoyees.append(r.json())
                else:
                    erreurs.append({"id": prop["id"], "status": r.status_code, "detail": r.text[:200]})
            except Exception as exc:
                erreurs.append({"id": prop["id"], "detail": str(exc)})

    return {
        "total_detectees": len(propositions),
        "pousser": pousser,
        "envoyees": envoyees,
        "erreurs": erreurs,
        "propositions": propositions,
    }
