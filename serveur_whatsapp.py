"""Faso Relais · Pont WhatsApp local.

Ce serveur rend le prototype accessible depuis un telephone, avec la meme
interaction que WhatsApp : on enregistre un vocal, on l'envoie, on recoit une
reponse vocale.

Il ne depend d'aucune API WhatsApp : l'interface imite l'ecran de WhatsApp
(bulles de chat, bouton micro, indicateur de saisie), mais le traitement est
entierement local. C'est la solution honnete pour la demonstration du 3
decembre : les delais d'approbation de Meta rendent l'integration reelle
impossible d'ici la.

Deux facons de l'utiliser :

  1. Sur le meme ordinateur : le membre du jury ouvre la page, clique sur le
     micro, parle, entend la reponse.

  2. Depuis son telephone : le serveur est accessible sur le reseau local
     (http://<ip-wifi>:8765). Sur un jury, on projette l'ecran, ou le jury
     scanne un QR code et utilise son telephone.

Endpoints :
    GET  /                 interface de chat
    POST /api/message      recoit un vocal, renvoie transcription + reponse
    GET  /api/sante        etat du service
    GET  /api/qr           QR code de l'URL reseau (pour le telephone du jury)

Usage :
    .venv\\Scripts\\python.exe serveur_whatsapp.py
    .venv\\Scripts\\python.exe serveur_whatsapp.py --port 8765 --mode auto
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import socket
import subprocess
import sys
import threading
import time
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

PROJET = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJET))

import fase_relais_demo as demo  # noqa: E402
import veille_client as veille  # noqa: E402

PORT_PAR_DEFAUT = 8765
DOSSIER_ENTREES = PROJET / "boite"
DOSSIER_REPONSES = PROJET / "reponses"

# etat partage entre les threads
ETAT = {
    "modeles_prets": False,
    "audio_local_dispo": False,
    "cle_api": "",
    "mode": "auto",
    "config": {},
    "journal": [],
}


# --------------------------------------------------------------------------
# initialisation : chargement des modeles (si disponibles) + synchro veille
# --------------------------------------------------------------------------
def preparer(mode: str) -> None:
    """Charge les modeles vocaux s'ils sont installes et synchronise le cache n8n."""
    ETAT["mode"] = mode
    ETAT["config"] = demo.charger_config()
    ETAT["cle_api"] = demo.lire_cle_api()

    if mode != "text":
        print("  Verification des modeles vocaux...")
        t0 = time.time()
        try:
            import torch  # noqa: F401
            from transformers import WhisperFeatureExtractor  # noqa: F401

            config = ETAT["config"]
            audio = config["audio"]
            charges = 0
            for cle in ("modele_asr_fr", "modele_asr_mos"):
                modele = audio.get(cle)
                if modele:
                    try:
                        demo._charger_asr(modele)
                        print(f"    ASR {cle:16s} {modele}")
                        charges += 1
                    except Exception as exc:
                        print(f"    ASR {cle:16s} ECHEC : {type(exc).__name__}")

            for cle in ("modele_tts_fr", "modele_tts_mos"):
                modele = audio.get(cle)
                if modele:
                    try:
                        demo._charger_tts(modele)
                        print(f"    TTS {cle:16s} {modele}")
                        charges += 1
                    except Exception as exc:
                        print(f"    TTS {cle:16s} ECHEC : {type(exc).__name__}")
            ETAT["audio_local_dispo"] = charges > 0
            print(f"  Modeles prets en {time.time() - t0:.1f}s")
        except ImportError:
            ETAT["audio_local_dispo"] = False
            print("  Mode texte/veille actif (torch/transformers absents : repli navigateur).")
    else:
        print("  Mode texte/veille actif (--mode text).")

    # Synchronisation initiale avec n8n (alimente aussi veille_cache.json)
    infos_init = veille.fetch_infos(limit=200)
    srv_init = veille.fetch_services()
    etat_n8n = "en ligne" if (infos_init["via_n8n"] or srv_init["via_n8n"]) else "cache local"
    print(f"  Veille ministeres ({etat_n8n}) : {infos_init['total']} actus, {srv_init['total']} services")

    if ETAT["cle_api"] and ETAT["mode"] not in ("local", "text"):
        print("  Prechauffage des workers API...")
        demo.prechauffer(ETAT["cle_api"])
    ETAT["modeles_prets"] = True


def resoudre_reponse(texte: str, config: dict, langue: str) -> dict:
    """Oriente une question vers les fiches etat civil ou la veille n8n."""
    decision, scores = demo.orienter(texte, config, langue)
    sources_veille = []
    via_n8n = False

    if decision not in ("incertain", "ambigu"):
        reponse, reponse_vocale, reponse_fr, etiquette = demo.reponse_pour(decision, config, langue)
        fiche = config["intentions"].get(decision, {})
        if langue != "mos" and fiche.get("pieces"):
            pieces_txt = "\n".join(f"• {p}" for p in fiche["pieces"])
            reponse = (
                f"{reponse}\n\n"
                f"Délai : {fiche.get('delai', 'Variable')} | Coût : {fiche.get('cout', 'Variable')}\n"
                f"Où : {fiche.get('ou', '')}\n"
                f"Pièces :\n{pieces_txt}"
            )
            sources_veille = [{
                "type": "fiche",
                "titre": fiche.get("libelle_fr", decision),
                "source": fiche.get("source", "service-public.gov.bf"),
                "domaine": "administration",
                "url": "https://www.service-public.gov.bf/",
            }]
    else:
        res_veille = veille.rechercher_reponse_veille(texte)
        if res_veille["trouve"]:
            decision = res_veille["demarche"]
            etiquette = res_veille["etiquette"]
            reponse = res_veille["reponse_texte"]
            reponse_vocale = res_veille["reponse_vocale"]
            reponse_fr = reponse
            sources_veille = res_veille["sources_veille"]
            via_n8n = res_veille["via_n8n"]
        else:
            reponse, reponse_vocale, reponse_fr, etiquette = demo.reponse_pour(decision, config, langue)

    return {
        "decision": decision,
        "scores": scores,
        "reponse": reponse,
        "reponse_vocale": reponse_vocale,
        "reponse_fr": reponse_fr,
        "etiquette": etiquette,
        "sources_veille": sources_veille,
        "via_n8n": via_n8n,
    }


def synthetiser_reponse(reponse_vocale: str, config: dict, langue: str) -> tuple[bytes, str, str]:
    """Synthetise la reponse vocale si les modeles serveur ou l'API sont disponibles."""
    if not reponse_vocale:
        return b"", "aucun", ""
    if langue == "mos" and ETAT["cle_api"] and ETAT["mode"] not in ("local", "text"):
        try:
            return demo.synthese_api(reponse_vocale, ETAT["cle_api"], config), "API BurkimbIA", ""
        except Exception as exc:
            return b"", "echec", f"{type(exc).__name__}: {exc}"
    if ETAT["audio_local_dispo"]:
        try:
            return demo.synthese_locale(reponse_vocale, config, langue), "modeles locaux", ""
        except Exception as exc:
            return b"", "echec", f"{type(exc).__name__}: {exc}"
    return b"", "synthese navigateur", ""


# --------------------------------------------------------------------------
# traitement d'un message vocal
# --------------------------------------------------------------------------
def traiter_vocal(contenu: bytes, nom_fichier: str) -> dict:
    """Recoit un audio, le transcrit, l'oriente, renvoie la reponse en voix."""
    if not ETAT["audio_local_dispo"] and not (ETAT["cle_api"] and ETAT["mode"] not in ("local", "text")):
        raise RuntimeError("Reconnaissance vocale serveur non installee : utilisez le micro navigateur ou le champ texte.")

    config = ETAT["config"]
    DOSSIER_ENTREES.mkdir(exist_ok=True)

    suffixe = Path(nom_fichier).suffix or ".webm"
    chemin = DOSSIER_ENTREES / f"{int(time.time() * 1000)}{suffixe}"
    chemin.write_bytes(contenu)

    t_transcription = time.time()
    try:
        texte, langue, origine = demo.transcrire_et_router(
            chemin, config, ETAT["mode"], ETAT["cle_api"])
    except Exception as exc:
        raise RuntimeError(f"transcription impossible : {type(exc).__name__}: {exc}") from exc
    duree_transcription = time.time() - t_transcription

    if langue == "inconnu":
        langue = config.get("langue_defaut", "fr")
    res = resoudre_reponse(texte, config, langue)

    t_synthese = time.time()
    audio, source_audio, erreur_audio = synthetiser_reponse(res["reponse_vocale"], config, langue)
    if audio:
        DOSSIER_REPONSES.mkdir(exist_ok=True)
        (DOSSIER_REPONSES / f"wa_{int(time.time() * 1000)}.wav").write_bytes(audio)

    duree_synthese = time.time() - t_synthese
    duree_totale = time.time() - t_transcription

    ETAT["journal"].append({
        "heure": time.strftime("%H:%M:%S"),
        "fichier": nom_fichier,
        "langue": langue,
        "transcription": texte,
        "demarche": res["decision"],
        "etiquette": res["etiquette"],
        "duree_transcription": round(duree_transcription, 1),
        "duree_synthese": round(duree_synthese, 1),
        "duree_totale": round(duree_totale, 1),
        "origine": origine,
    })
    del ETAT["journal"][:-20]
    print(f"  [{langue:3s}] {res['decision']:14s} transcription {duree_transcription:5.1f}s "
          f"+ synthese {duree_synthese:5.1f}s = {duree_totale:5.1f}s  ({origine})")

    return {
        "transcription": texte,
        "langue": langue,
        "demarche": res["decision"],
        "etiquette": res["etiquette"],
        "scores": {k: round(v, 2) for k, v in res["scores"].items()},
        "reponse_texte": res["reponse"],
        "reponse_vocale": res["reponse_vocale"],
        "reponse_fr": res["reponse_fr"],
        "sources_veille": res["sources_veille"],
        "via_n8n": res["via_n8n"],
        "audio_wav_base64": base64.b64encode(audio).decode() if audio else "",
        "audio_entrant_base64": base64.b64encode(audio_entrant(chemin)).decode(),
        "source_audio": source_audio if (audio or not erreur_audio) else erreur_audio,
    }


def audio_entrant(chemin: Path) -> bytes:
    """Convertit le vocal recu en WAV 16 kHz mono, pour le rejouer dans le chat.

    Le navigateur recoit ainsi un vrai message vocal, comme sur WhatsApp.
    """
    try:
        import imageio_ffmpeg

        sortie = subprocess.run(
            [imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-i", str(chemin),
             "-ac", "1", "-ar", "16000", "-f", "f32le", "pipe:1"],
            capture_output=True, check=True,
        ).stdout
        import numpy as np

        signal = np.frombuffer(sortie, dtype="<f4")
        tampon = io.BytesIO()
        with wave.open(tampon, "wb") as fichier:
            fichier.setnchannels(1)
            fichier.setsampwidth(2)
            fichier.setframerate(16000)
            fichier.writeframes((np.clip(signal, -1, 1) * 32767).astype("<i2").tobytes())
        return tampon.getvalue()
    except Exception:
        return b""


# --------------------------------------------------------------------------
# application mobile PWA (Chatbot + Veille ministerielle n8n + Annuaire)
# --------------------------------------------------------------------------
ICON_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">
<rect width="128" height="128" rx="28" fill="#075E54"/>
<circle cx="64" cy="54" r="30" fill="#25D366"/>
<path d="M48 54l11 11 22-22" stroke="#fff" stroke-width="8" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
<text x="64" y="108" text-anchor="middle" fill="#fff" font-family="system-ui,sans-serif" font-size="20" font-weight="700">FASO</text>
</svg>"""

MANIFEST_JSON = json.dumps({
    "name": "Faso Relais · Assistant & Veille Burkina",
    "short_name": "Faso Relais",
    "start_url": "/",
    "display": "standalone",
    "background_color": "#075E54",
    "theme_color": "#075E54",
    "icons": [{"src": "/icon.svg", "sizes": "any", "type": "image/svg+xml"}],
}, ensure_ascii=False)

PAGE = r"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no, viewport-fit=cover">
<meta name="theme-color" content="#075E54">
<meta name="apple-mobile-web-app-capable" content="yes">
<link rel="manifest" href="/manifest.webmanifest">
<link rel="icon" type="image/svg+xml" href="/icon.svg">
<title>Faso Relais · Mobile</title>
<style>
  * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
  html, body { margin:0; height:100%; font-family: "Segoe UI", system-ui, -apple-system, sans-serif; background:#0b141a; color:#111b21; }
  body { display:flex; align-items:center; justify-content:center; }
  #app { width:100%; max-width:440px; height:100dvh; max-height:940px; background:#efeae2;
         display:flex; flex-direction:column; overflow:hidden; position:relative; }
  @media (min-width: 520px) {
    body { padding:12px; }
    #app { border-radius:18px; box-shadow:0 16px 48px rgba(0,0,0,.45); }
  }
  header { background:#075E54; color:#fff; padding:10px 14px; display:flex; align-items:center; gap:10px; flex-shrink:0; }
  header .avatar { width:38px; height:38px; border-radius:50%; background:#25D366; color:#073b34;
                   display:flex; align-items:center; justify-content:center; font-weight:700; font-size:14px; flex-shrink:0; }
  header .t { flex:1; min-width:0; }
  header .t b { display:block; font-size:15px; font-weight:600; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
  header .t span { font-size:11.5px; opacity:.88; display:block; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
  .pill { font-size:11px; background:rgba(255,255,255,.16); color:#fff; padding:4px 9px; border-radius:12px; border:none; cursor:pointer; white-space:nowrap; }
  .pill.ok { background:#1fa855; }
  .vue { flex:1; display:none; flex-direction:column; min-height:0; overflow:hidden; }
  .vue.active { display:flex; }

  /* Chat */
  #messages { flex:1; overflow-y:auto; padding:12px 10px; background:#efeae2;
              background-image:radial-gradient(circle at 20px 20px, rgba(0,0,0,.025) 2px, transparent 2px);
              background-size:26px 26px; display:flex; flex-direction:column; gap:8px; }
  .bulle { max-width:86%; padding:8px 11px; border-radius:10px; font-size:14px; line-height:1.4;
           position:relative; box-shadow:0 1px 1px rgba(0,0,0,.13); word-wrap:break-word; white-space:pre-line; }
  .bulle.received { background:#fff; border-top-left-radius:2px; align-self:flex-start; }
  .bulle.sent { background:#d9fdd3; border-top-right-radius:2px; align-self:flex-end; }
  .bulle .transcrit { font-size:12px; color:#54656f; border-top:1px solid rgba(0,0,0,.08); margin-top:6px; padding-top:5px; }
  .bulle .etiq { font-size:11px; color:#075E54; margin-top:5px; font-weight:600; }
  .bulle audio { display:block; margin-top:6px; height:32px; max-width:230px; }
  .sources-box { margin-top:7px; display:flex; flex-direction:column; gap:4px; }
  .src-link { display:block; font-size:11.5px; color:#0b57d0; background:#f4f8ff; padding:5px 8px; border-radius:6px; text-decoration:none; border:1px solid #dbe7ff; }
  .src-link small { display:block; color:#54656f; font-size:10.5px; }
  .tts-btn { margin-top:5px; background:#eef7f2; color:#075E54; border:1px solid #cde7d8; border-radius:12px; padding:3px 9px; font-size:11px; cursor:pointer; }
  .horodatage { font-size:10px; color:#667781; margin-top:3px; text-align:right; }
  .vide { color:#54656f; background:rgba(255,255,255,.82); padding:14px; border-radius:12px; font-size:13px; text-align:center; margin:auto; max-width:90%; line-height:1.45; }

  #suggestions { display:flex; gap:6px; overflow-x:auto; padding:6px 10px; background:#f7f5f0; border-top:1px solid #e5e0d8; flex-shrink:0; scrollbar-width:none; }
  #suggestions::-webkit-scrollbar { display:none; }
  .chip { flex-shrink:0; background:#fff; border:1px solid #d5d0c8; color:#075E54; border-radius:16px; padding:5px 11px; font-size:12px; cursor:pointer; font-weight:500; }
  .chip.active { background:#075E54; color:#fff; border-color:#075E54; }

  #barre { display:flex; align-items:center; gap:8px; padding:8px 10px; background:#f0f0f0; border-top:1px solid #ddd; flex-shrink:0; }
  #zone { flex:1; background:#fff; border-radius:20px; padding:9px 13px; font-size:14px; border:1px solid #ddd; color:#111; resize:none; max-height:90px; }
  #micro, #envoyer { border:none; border-radius:50%; width:44px; height:44px; cursor:pointer; display:flex; align-items:center; justify-content:center; flex-shrink:0; }
  #micro { background:#25D366; color:#fff; }
  #micro.enr { background:#e53935; animation:pulse 1s infinite; }
  #envoyer { background:#075E54; color:#fff; display:none; }
  #micro svg, #envoyer svg { width:21px; height:21px; fill:currentColor; }
  @keyframes pulse { 0%,100%{transform:scale(1)} 50%{transform:scale(.92)} }
  #info { padding:7px 12px; background:#fff6d6; color:#4a4a1a; font-size:11.5px; border-top:1px solid #e8d9a0; display:none; }

  /* Veille & Services */
  .toolbar { padding:10px; background:#fff; border-bottom:1px solid #e2e2e2; display:flex; flex-direction:column; gap:8px; flex-shrink:0; }
  .search-row { display:flex; gap:6px; }
  .search-row input { flex:1; padding:8px 12px; border-radius:18px; border:1px solid #d5d5d5; font-size:13.5px; outline:none; }
  .btn-actu { background:#075E54; color:#fff; border:none; border-radius:18px; padding:0 12px; font-size:12px; font-weight:600; cursor:pointer; }
  .chips-scroll { display:flex; gap:6px; overflow-x:auto; scrollbar-width:none; }
  .chips-scroll::-webkit-scrollbar { display:none; }
  .liste-cartes { flex:1; overflow-y:auto; padding:10px; display:flex; flex-direction:column; gap:8px; background:#f4f2ed; }
  .carte { background:#fff; border-radius:10px; padding:11px 12px; box-shadow:0 1px 2px rgba(0,0,0,.08); display:flex; flex-direction:column; gap:5px; }
  .carte-top { display:flex; justify-content:space-between; align-items:center; gap:6px; font-size:11px; color:#54656f; }
  .badge { background:#e7f5ef; color:#075E54; padding:2px 7px; border-radius:8px; font-weight:600; font-size:10.5px; }
  .badge.canal { background:#eef2ff; color:#2b4acb; }
  .carte h4 { margin:0; font-size:14px; line-height:1.3; color:#111b21; }
  .carte p { margin:0; font-size:12.5px; color:#54656f; line-height:1.35; }
  .carte-actions { display:flex; gap:8px; align-items:center; margin-top:3px; flex-wrap:wrap; }
  .carte-actions a { font-size:12px; color:#0b57d0; text-decoration:none; font-weight:500; }
  .carte-actions button { font-size:11.5px; background:#f0f2f5; border:none; padding:4px 9px; border-radius:12px; color:#075E54; cursor:pointer; font-weight:600; }

  /* Bottom navigation */
  nav { display:flex; background:#fff; border-top:1px solid #dcdcdc; padding-bottom:env(safe-area-inset-bottom); flex-shrink:0; }
  nav button { flex:1; border:none; background:none; padding:8px 4px; font-size:11.5px; color:#667781; cursor:pointer; display:flex; flex-direction:column; align-items:center; gap:2px; font-weight:600; }
  nav button.active { color:#075E54; }
  nav button span.ic { font-size:17px; line-height:1; }
</style>
</head>
<body>
<div id="app">
  <header>
    <div class="avatar">FR</div>
    <div class="t">
      <b>Faso Relais</b>
      <span id="sous-titre">Assistant citoyen &amp; Veille ministères</span>
    </div>
    <button class="pill" id="n8n-pill" title="État de la veille n8n">veille...</button>
  </header>

  <!-- VUE 1 : CHATBOT -->
  <section class="vue active" id="vue-chat">
    <div id="messages">
      <div class="vide">
        <b>Bienvenue sur Faso Relais</b><br><br>
        Posez vos questions sur les démarches (acte de naissance, CNIB, passeport) ou sur l'actualité des ministères et universités du Burkina Faso.<br><br>
        Appuyez sur le micro ou tapez votre question ci-dessous.
      </div>
    </div>
    <div id="info"></div>
    <div id="suggestions">
      <button class="chip" data-q="Je veux déclarer la naissance de mon enfant">Déclarer naissance</button>
      <button class="chip" data-q="Comment obtenir une copie d'acte de naissance ?">Copie d'acte</button>
      <button class="chip" data-q="Quelles sont les dernières infos du journal télévisé ?">Journal Télévisé (RTB)</button>
      <button class="chip" data-q="Quelles sont les dernières actualités sur Sidwaya ?">Actus Sidwaya</button>
      <button class="chip" data-q="Quelles sont les dernières infos sur la santé ?">Actus Santé</button>
      <button class="chip" data-q="Comment candidater sur Campus Faso ?">Campus Faso</button>
      <button class="chip" data-q="Quoi de neuf au conseil des ministres ?">Conseil des ministres</button>
      <button class="chip" data-q="Où consulter les résultats du CEP ?">Résultats CEP</button>
    </div>
    <div id="barre">
      <textarea id="zone" rows="1" placeholder="Posez une question..."></textarea>
      <button id="micro" title="Parler">
        <svg viewBox="0 0 24 24"><path d="M12 15a3 3 0 0 0 3-3V6a3 3 0 0 0-6 0v6a3 3 0 0 0 3 3zm5-3a5 5 0 0 1-10 0H5a7 7 0 0 0 14 0h-2z"/></svg>
      </button>
      <button id="envoyer" title="Envoyer">
        <svg viewBox="0 0 24 24"><path d="M2 21l21-9L2 3v7l15 2-15 2v7z"/></svg>
      </button>
    </div>
  </section>

  <!-- VUE 2 : VEILLE MINISTERES -->
  <section class="vue" id="vue-veille">
    <div class="toolbar">
      <div class="search-row">
        <input id="veille-q" type="search" placeholder="Rechercher une actu (santé, concours, décret...)">
        <button class="btn-actu" id="btn-refresh">Actualiser n8n</button>
      </div>
      <div class="chips-scroll" id="veille-domaines">
        <button class="chip active" data-dom="" data-canal="">Tous</button>
        <button class="chip" data-dom="" data-canal="tv">📺 Journal TV</button>
        <button class="chip" data-dom="" data-canal="presse">📰 Presse</button>
        <button class="chip" data-dom="administration" data-canal="">Administration</button>
        <button class="chip" data-dom="sante" data-canal="">Santé</button>
        <button class="chip" data-dom="education" data-canal="">Éducation</button>
        <button class="chip" data-dom="economie" data-canal="">Économie</button>
        <button class="chip" data-dom="justice" data-canal="">Justice</button>
        <button class="chip" data-dom="numerique" data-canal="">Numérique</button>
        <button class="chip" data-dom="agriculture" data-canal="">Agriculture</button>
        <button class="chip" data-dom="securite" data-canal="">Sécurité</button>
      </div>
    </div>
    <div class="liste-cartes" id="liste-veille"></div>
  </section>

  <!-- VUE 3 : ANNUAIRE SERVICES -->
  <section class="vue" id="vue-services">
    <div class="toolbar">
      <div class="chips-scroll" id="services-cats">
        <button class="chip active" data-cat="">Tous</button>
        <button class="chip" data-cat="demarches">Démarches</button>
        <button class="chip" data-cat="enseignement_superieur">Ens. supérieur</button>
        <button class="chip" data-cat="universites">Universités</button>
        <button class="chip" data-cat="ecoles">Écoles</button>
      </div>
    </div>
    <div class="liste-cartes" id="liste-services"></div>
  </section>

  <nav>
    <button class="active" data-vue="vue-chat"><span class="ic">💬</span>Chatbot</button>
    <button data-vue="vue-veille"><span class="ic">📡</span>Veille n8n</button>
    <button data-vue="vue-services"><span class="ic">🏛️</span>Services</button>
  </nav>
</div>

<script>
const messages = document.getElementById('messages');
const micro = document.getElementById('micro');
const envoyer = document.getElementById('envoyer');
const zone = document.getElementById('zone');
const info = document.getElementById('info');
const n8nPill = document.getElementById('n8n-pill');
let audioServeurDispo = false;

function echapper(s) {
  return String(s || '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}
function maintenant() {
  return new Date().toLocaleTimeString('fr-FR', {hour:'2-digit', minute:'2-digit'});
}
function viderSiVide() {
  const v = messages.querySelector('.vide');
  if (v) v.remove();
}
function lireVoixNavigateur(texte) {
  if (!('speechSynthesis' in window) || !texte) return;
  window.speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(texte);
  u.lang = 'fr-FR';
  window.speechSynthesis.speak(u);
}

function ajouterBulle(cote, texte, options = {}) {
  viderSiVide();
  const b = document.createElement('div');
  b.className = 'bulle ' + cote;
  let html = '';
  if (texte) html += echapper(texte);
  if (options.audio) {
    html += '<div class="piece"><audio controls src="data:audio/wav;base64,' + options.audio + '"></audio></div>';
  }
  if (options.transcrit) html += '<div class="transcrit">' + echapper(options.transcrit) + '</div>';
  if (options.sources && options.sources.length) {
    html += '<div class="sources-box">';
    for (const s of options.sources.slice(0, 4)) {
      const href = s.url && /^https?:\/\//i.test(s.url) ? echapper(s.url) : '#';
      const target = href === '#' ? '' : ' target="_blank" rel="noopener"';
      html += `<a class="src-link" href="${href}"${target}>${echapper(s.titre)}<small>${echapper(s.source || s.domaine || '')}</small></a>`;
    }
    html += '</div>';
  }
  if (options.vocale && !options.audio && 'speechSynthesis' in window) {
    html += '<button class="tts-btn" type="button">🔊 Écouter la réponse</button>';
  }
  if (options.etiq) html += '<div class="etiq">' + echapper(options.etiq) + '</div>';
  html += '<div class="horodatage">' + maintenant() + '</div>';
  b.innerHTML = html;
  const ttsBtn = b.querySelector('.tts-btn');
  if (ttsBtn) ttsBtn.addEventListener('click', () => lireVoixNavigateur(options.vocale));
  messages.appendChild(b);
  messages.scrollTop = messages.scrollHeight;
  return b;
}

// ---------- Navigation mobile
document.querySelectorAll('nav button').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('nav button').forEach(x => x.classList.remove('active'));
    document.querySelectorAll('.vue').forEach(v => v.classList.remove('active'));
    btn.classList.add('active');
    const id = btn.dataset.vue;
    document.getElementById(id).classList.add('active');
    if (id === 'vue-veille') chargerVeille();
    if (id === 'vue-services') chargerServices();
  });
});

// ---------- Sante & statut n8n
async function chargerSante() {
  try {
    const d = await (await fetch('/api/sante')).json();
    audioServeurDispo = Boolean(d.audio_serveur);
    const n8n = d.veille || {};
    if (n8n.n8n_en_ligne) {
      n8nPill.textContent = `n8n · ${n8n.nb_infos_cache || 0} actus`;
      n8nPill.classList.add('ok');
    } else {
      n8nPill.textContent = `cache · ${n8n.nb_infos_cache || 0} actus`;
      n8nPill.classList.remove('ok');
    }
  } catch (e) {
    n8nPill.textContent = 'hors ligne';
  }
}
n8nPill.addEventListener('click', () => {
  document.querySelector('nav button[data-vue="vue-veille"]').click();
});
chargerSante();

// ---------- Suggestions rapides
document.querySelectorAll('#suggestions .chip').forEach(ch => {
  ch.addEventListener('click', () => envoyerQuestionTexte(ch.dataset.q));
});

// ---------- Micro (serveur Whisper si dispo, sinon Web Speech API navigateur)
let mediaRecorder = null, chunks = [], enregistrement = false, recoNav = null;
micro.addEventListener('click', async () => {
  if (!audioServeurDispo) {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) {
      info.style.display = 'block';
      info.textContent = "Reconnaissance vocale non disponible sur ce navigateur : utilisez le champ texte ou les suggestions.";
      return;
    }
    if (recoNav) { recoNav.stop(); return; }
    recoNav = new SR();
    recoNav.lang = 'fr-FR';
    recoNav.interimResults = false;
    micro.classList.add('enr');
    recoNav.onresult = ev => {
      const txt = ev.results[0][0].transcript;
      if (txt) envoyerQuestionTexte(txt);
    };
    recoNav.onerror = ev => {
      info.style.display = 'block';
      info.textContent = "Micro navigateur : " + ev.error;
    };
    recoNav.onend = () => { recoNav = null; micro.classList.remove('enr'); };
    recoNav.start();
    return;
  }

  if (!enregistrement) {
    try {
      const flux = await navigator.mediaDevices.getUserMedia({audio: true});
      mediaRecorder = new MediaRecorder(flux);
      chunks = [];
      mediaRecorder.ondataavailable = e => chunks.push(e.data);
      mediaRecorder.onstop = async () => {
        flux.getTracks().forEach(t => t.stop());
        const blob = new Blob(chunks, {type: mediaRecorder.mimeType || 'audio/webm'});
        await envoyerVocal(blob);
      };
      mediaRecorder.start();
      enregistrement = true;
      micro.classList.add('enr');
    } catch (err) {
      info.style.display = 'block';
      info.textContent = "Micro refusé : " + err.message;
    }
  } else {
    mediaRecorder.stop();
    enregistrement = false;
    micro.classList.remove('enr');
  }
});

// ---------- Envoi texte
zone.addEventListener('input', () => {
  zone.style.height = 'auto';
  zone.style.height = Math.min(zone.scrollHeight, 90) + 'px';
  envoyer.style.display = zone.value.trim() ? 'flex' : 'none';
  micro.style.display = zone.value.trim() ? 'none' : 'flex';
});
zone.addEventListener('keydown', e => {
  if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); envoyer.click(); }
});
envoyer.addEventListener('click', async () => {
  const texte = zone.value.trim();
  if (!texte) return;
  zone.value = ''; zone.style.height = 'auto';
  envoyer.style.display = 'none'; micro.style.display = 'flex';
  await envoyerQuestionTexte(texte);
});

async function envoyerQuestionTexte(texte) {
  const attente = ajouterBulle('sent', texte);
  attente.querySelector('.horodatage').textContent = 'analyse...';
  try {
    const r = await fetch('/api/message', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({texte})
    });
    const data = await r.json();
    attente.querySelector('.horodatage').textContent = maintenant();
    if (data.erreur) { ajouterBulle('received', "Erreur : " + data.erreur); return; }
    afficherReponse(data);
  } catch (err) {
    attente.querySelector('.horodatage').textContent = 'erreur';
    ajouterBulle('received', 'Erreur réseau : ' + err.message);
  }
}

async function envoyerVocal(blob) {
  const attente = ajouterBulle('sent', '');
  attente.querySelector('.horodatage').textContent = 'envoi...';
  const formulaire = new FormData();
  formulaire.append('fichier', blob, 'vocal.webm');
  try {
    const reponse = await fetch('/api/message', {method: 'POST', body: formulaire});
    const data = await reponse.json();
    attente.remove();
    if (data.erreur) { ajouterBulle('received', "Impossible de traiter ce vocal : " + data.erreur); return; }
    ajouterBulle('sent', '', {audio: data.audio_entrant_base64 || '', transcrit: data.transcription});
    afficherReponse(data);
  } catch (err) {
    attente.remove();
    ajouterBulle('received', 'Erreur de connexion : ' + err.message);
  }
}

function afficherReponse(data) {
  const detail = data.reponse_texte || data.reponse_fr || '';
  ajouterBulle('received', detail, {
    audio: data.audio_wav_base64 || '',
    vocale: data.reponse_vocale || detail,
    etiq: data.etiquette,
    sources: data.sources_veille || []
  });
}

// ---------- Veille ministeres
let domCourant = '';
let canalCourant = '';
const veilleQ = document.getElementById('veille-q');
const listeVeille = document.getElementById('liste-veille');

document.querySelectorAll('#veille-domaines .chip').forEach(ch => {
  ch.addEventListener('click', () => {
    document.querySelectorAll('#veille-domaines .chip').forEach(x => x.classList.remove('active'));
    ch.classList.add('active');
    domCourant = ch.dataset.dom || '';
    canalCourant = ch.dataset.canal || '';
    chargerVeille();
  });
});
let timerVeille = null;
veilleQ.addEventListener('input', () => {
  clearTimeout(timerVeille);
  timerVeille = setTimeout(chargerVeille, 250);
});

document.getElementById('btn-refresh').addEventListener('click', async function() {
  this.disabled = true;
  this.textContent = 'Collecte...';
  try {
    await fetch('/api/veille/refresh', {method: 'POST'});
    await chargerVeille();
    await chargerSante();
  } finally {
    this.disabled = false;
    this.textContent = 'Actualiser n8n';
  }
});

async function chargerVeille() {
  listeVeille.innerHTML = '<div class="vide">Chargement des actualités...</div>';
  const params = new URLSearchParams({limit: '60'});
  if (domCourant) params.set('domaine', domCourant);
  if (canalCourant) params.set('canal', canalCourant);
  if (veilleQ.value.trim()) params.set('q', veilleQ.value.trim());
  try {
    const data = await (await fetch('/api/infos?' + params.toString())).json();
    const items = data.items || [];
    if (!items.length) {
      listeVeille.innerHTML = '<div class="vide">Aucune publication pour ce filtre.</div>';
      return;
    }
    listeVeille.innerHTML = items.map(it => {
      const date = (it.date || '').slice(0, 10);
      const lien = it.url ? `<a href="${echapper(it.url)}" target="_blank" rel="noopener">Lire la source ↗</a>` : '';
      return `<div class="carte">
        <div class="carte-top">
          <span class="badge">${echapper(it.domaine || 'autre')}</span>
          <span class="badge canal">${echapper(it.canal || 'site')}</span>
          <span>${echapper(date)}</span>
        </div>
        <h4>${echapper(it.titre)}</h4>
        <p>${echapper(it.source || '')}</p>
        <div class="carte-actions">
          ${lien}
          <button type="button" onclick="demanderSurActu(${JSON.stringify(it.titre || '')})">Demander au bot</button>
        </div>
      </div>`;
    }).join('');
  } catch (e) {
    listeVeille.innerHTML = '<div class="vide">Erreur de chargement : ' + echapper(e.message) + '</div>';
  }
}

window.demanderSurActu = function(titre) {
  document.querySelector('nav button[data-vue="vue-chat"]').click();
  envoyerQuestionTexte(titre);
};

// ---------- Annuaire services
let catCourante = '';
const listeServices = document.getElementById('liste-services');
document.querySelectorAll('#services-cats .chip').forEach(ch => {
  ch.addEventListener('click', () => {
    document.querySelectorAll('#services-cats .chip').forEach(x => x.classList.remove('active'));
    ch.classList.add('active');
    catCourante = ch.dataset.cat;
    chargerServices();
  });
});

async function chargerServices() {
  listeServices.innerHTML = '<div class="vide">Chargement de l\'annuaire...</div>';
  const params = catCourante ? ('?' + new URLSearchParams({categorie: catCourante}).toString()) : '';
  try {
    const data = await (await fetch('/api/services' + params)).json();
    const items = data.items || [];
    listeServices.innerHTML = items.map(s => {
      const lien = s.url ? `<a href="${echapper(s.url)}" target="_blank" rel="noopener">Ouvrir le portail ↗</a>` : '';
      return `<div class="carte">
        <div class="carte-top">
          <span class="badge">${echapper(s.categorie || '')}</span>
          <span>${s.verifie === 'oui' ? '✓ Source officielle' : 'À confirmer'}</span>
        </div>
        <h4>${echapper(s.nom)}</h4>
        <p>${echapper(s.description || '')}</p>
        <div class="carte-actions">
          ${lien}
          <button type="button" onclick="demanderSurActu(${JSON.stringify(s.nom || '')})">Poser une question</button>
        </div>
      </div>`;
    }).join('');
  } catch (e) {
    listeServices.innerHTML = '<div class="vide">Erreur : ' + echapper(e.message) + '</div>';
  }
}
</script>
</body>
</html>
"""


def page_qr(ip: str, port: int) -> str:
    """Page simple affichant l'URL reseau, pour la projeter ou la dicter."""
    url = f"http://{ip}:{port}/"
    return f"""<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8">
<title>Faso Relais - acces reseau</title><style>
body{{font-family:system-ui;background:#075E54;color:#fff;display:flex;align-items:center;
justify-content:center;height:100vh;margin:0;text-align:center}}
div{{padding:40px}} code{{background:rgba(255,255,255,.15);padding:10px 18px;border-radius:8px;
font-size:20px;display:inline-block;margin:14px 0}}
p{{opacity:.9;font-size:15px;max-width:520px}}
</style></head><body><div>
<h1>Faso Relais</h1>
<p>Le jury peut utiliser son telephone : il ouvre cette adresse, appuie sur le micro,
pose sa question, et recoit une reponse vocale.</p>
<code>{url}</code>
<p>Adresse IP du poste : {ip}</p>
</div></body></html>"""


# --------------------------------------------------------------------------
# serveur
# --------------------------------------------------------------------------
class Gestionnaire(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _repondre(self, code: int, contenu: bytes, type_mime: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", type_mime)
        self.send_header("Content-Length", str(len(contenu)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(contenu)

    def _json(self, code: int, data: dict) -> None:
        self._repondre(code, json.dumps(data, ensure_ascii=False).encode("utf-8"),
                       "application/json; charset=utf-8")

    def do_OPTIONS(self) -> None:
        self._repondre(204, b"", "text/plain")

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        chemin = parsed.path
        qs = parse_qs(parsed.query)
        if chemin == "/":
            self._repondre(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")
        elif chemin == "/manifest.webmanifest":
            self._repondre(200, MANIFEST_JSON.encode("utf-8"), "application/manifest+json; charset=utf-8")
        elif chemin == "/icon.svg":
            self._repondre(200, ICON_SVG.encode("utf-8"), "image/svg+xml; charset=utf-8")
        elif chemin == "/api/sante":
            self._json(200, {
                "modeles_prets": ETAT["modeles_prets"],
                "audio_serveur": ETAT["audio_local_dispo"] or bool(ETAT["cle_api"] and ETAT["mode"] not in ("local", "text")),
                "mode": ETAT["mode"],
                "cle_api": bool(ETAT["cle_api"]),
                "veille": veille.statut_n8n(),
                "journal": ETAT["journal"][-5:],
            })
        elif chemin == "/api/infos":
            domaine = qs.get("domaine", [""])[0]
            canal = qs.get("canal", [""])[0]
            q = qs.get("q", [""])[0]
            try:
                limit = int(qs.get("limit", ["60"])[0])
            except ValueError:
                limit = 60
            self._json(200, veille.fetch_infos(domaine=domaine, canal=canal, q=q, limit=limit))
        elif chemin == "/api/services":
            cat = qs.get("categorie", [""])[0]
            self._json(200, veille.fetch_services(categorie=cat))
        elif chemin == "/api/contenu":
            self._json(200, veille.fetch_contenus_valides())
        elif chemin == "/api/qr":
            ip = self.server.ip_locale
            self._repondre(200, page_qr(ip, self.server.server_address[1]).encode("utf-8"),
                           "text/html; charset=utf-8")
        else:
            self._json(404, {})

    def do_POST(self) -> None:
        chemin = urlparse(self.path).path
        if chemin == "/api/veille/refresh":
            self._json(200, veille.refresh_veille())
            return
        if chemin == "/api/veille/proposer":
            longueur = int(self.headers.get("Content-Length", 0) or 0)
            corps = json.loads(self.rfile.read(longueur) or b"{}") if longueur else {}
            self._json(200, veille.generer_propositions_depuis_veille(pousser=bool(corps.get("pousser"))))
            return
        if chemin != "/api/message":
            self._json(404, {})
            return

        if not ETAT["modeles_prets"]:
            self._json(503, {"erreur": "modeles en cours de chargement"})
            return

        type_entete = self.headers.get("Content-Type", "")
        try:
            if "application/json" in type_entete:
                longueur = int(self.headers.get("Content-Length", 0))
                donnees = json.loads(self.rfile.read(longueur) or b"{}")
                texte = donnees.get("texte", "").strip()
                if not texte:
                    self._json(400, {"erreur": "message vide"})
                    return
                resultat = demo_texte(texte)
            else:
                longueur = int(self.headers.get("Content-Length", 0))
                corps = self.rfile.read(longueur)
                champs = analyser_multipart(corps, type_entete)
                if "fichier" not in champs:
                    self._json(400, {"erreur": "aucun fichier recu (multipart mal forme)"})
                    return
                nom_fichier, contenu = champs["fichier"]
                resultat = traiter_vocal(contenu, nom_fichier)
        except Exception as exc:
            self._json(500, {"erreur": f"{type(exc).__name__}: {exc}"})
            return

        self._json(200, resultat)

    def log_message(self, fmt, *args) -> None:
        pass


def demo_texte(texte: str) -> dict:
    """Traite un message tape au clavier (etat civil + veille n8n)."""
    config = ETAT["config"]
    langue = demo.detecter_langue(texte)
    if langue == "inconnu":
        langue = config.get("langue_defaut", "fr")
    res = resoudre_reponse(texte, config, langue)
    audio, source, _ = synthetiser_reponse(res["reponse_vocale"], config, langue)

    ETAT["journal"].append({"heure": time.strftime("%H:%M:%S"), "fichier": "(texte)",
                             "langue": langue, "transcription": texte, "demarche": res["decision"],
                             "etiquette": res["etiquette"]})
    del ETAT["journal"][:-20]

    return {"transcription": texte, "langue": langue, "demarche": res["decision"],
            "etiquette": res["etiquette"], "scores": {k: round(v, 2) for k, v in res["scores"].items()},
            "reponse_texte": res["reponse"], "reponse_vocale": res["reponse_vocale"],
            "reponse_fr": res["reponse_fr"], "sources_veille": res["sources_veille"],
            "via_n8n": res["via_n8n"],
            "audio_wav_base64": base64.b64encode(audio).decode() if audio else "",
            "source_audio": source}


def analyser_multipart(corps: bytes, content_type: str) -> dict:
    """Extrait les champs d'un envoi multipart/form-data.

    Le module 'cgi' a ete retire de Python 3.13, on ecrit donc l'analyseur.
    Renvoie un dictionnaire {nom_champ: (nom_fichier, contenu)}.
    """
    limite = None
    for partie in content_type.split(";"):
        partie = partie.strip()
        if partie.lower().startswith("boundary="):
            limite = partie[len("boundary="):].strip().strip('"')
    if not limite:
        return {}

    champs: dict = {}
    marqueur = b"--" + limite.encode()
    for bloc in corps.split(marqueur):
        if not bloc.strip() or bloc.strip() == b"--":
            continue
        bloc = bloc.lstrip(b"\r\n")
        separation = bloc.find(b"\r\n\r\n")
        if separation < 0:
            continue
        entetes = bloc[:separation].decode("utf-8", "replace")
        contenu = bloc[separation + 4:]
        if contenu.endswith(b"\r\n"):
            contenu = contenu[:-2]

        nom_champ = None
        nom_fichier = ""
        for ligne in entetes.splitlines():
            if ligne.lower().startswith("content-disposition:"):
                for element in ligne.split(";"):
                    element = element.strip()
                    if element.startswith("name="):
                        nom_champ = element[5:].strip('"')
                    elif element.startswith("filename="):
                        nom_fichier = element[9:].strip('"')
        if nom_champ:
            champs[nom_champ] = (nom_fichier or "fichier", contenu)
    return champs


def ip_locale() -> str:
    """Trouve l'adresse IP joignable depuis un autre appareil du reseau."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.settimeout(0.5)
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"


def main() -> int:
    analyseur = argparse.ArgumentParser(description="Pont WhatsApp local de Faso Relais")
    analyseur.add_argument("--port", type=int, default=PORT_PAR_DEFAUT)
    # "local" par defaut : la demonstration ne doit dependre d'aucun reseau,
    # et la version locale est plus rapide. "--mode api" branche la plateforme
    # BurkimbIA (a montrer au jury quand le reseau est sur).
    analyseur.add_argument("--mode", choices=["auto", "api", "local", "text"], default="auto")
    args = analyseur.parse_args()

    print("=" * 70)
    print("Faso Relais · Pont WhatsApp local")
    print("=" * 70)
    preparer(args.mode)

    ip = ip_locale()
    serveur = ThreadingHTTPServer(("0.0.0.0", args.port), Gestionnaire)
    serveur.ip_locale = ip

    print(f"\n  Sur cet ordinateur : http://localhost:{args.port}/")
    print(f"  Depuis un telephone du reseau : http://{ip}:{args.port}/")
    print(f"  Page reseau (pour projeter) : http://localhost:{args.port}/api/qr")
    print("\n  Ctrl+C pour arreter.\n")

    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        print("\n  Arret.")
    finally:
        serveur.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
