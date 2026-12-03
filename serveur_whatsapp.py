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
from urllib.parse import urlparse

PROJET = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJET))

import fase_relais_demo as demo  # noqa: E402

PORT_PAR_DEFAUT = 8765
DOSSIER_ENTREES = PROJET / "boite"
DOSSIER_REPONSES = PROJET / "reponses"

# etat partage entre les threads
ETAT = {"modeles_prets": False, "cle_api": "", "mode": "auto", "config": {}, "journal": []}


# --------------------------------------------------------------------------
# initialisation lourde : chargement des modeles une seule fois
# --------------------------------------------------------------------------
def preparer(mode: str) -> None:
    """Charge les modeles avant d'ouvrir le serveur.

    Sans ca, la premiere requete du jury paie le chargement des modeles
    (plusieurs secondes) et il croit que le systeme est casse.
    """
    ETAT["mode"] = mode
    ETAT["config"] = demo.charger_config()
    ETAT["cle_api"] = demo.lire_cle_api()
    print("  Chargement des modeles (une seule fois)...")
    t0 = time.time()

    import torch  # noqa: F401
    from transformers import WhisperFeatureExtractor  # noqa: F401

    config = ETAT["config"]
    audio = config["audio"]

    # On charge par les fonctions a cache : sinon le premier message du jury
    # recharge les modeles (une dizaine de secondes) et il croit que le
    # systeme est casse.
    for cle in ("modele_asr_fr", "modele_asr_mos"):
        modele = audio.get(cle)
        if modele:
            try:
                demo._charger_asr(modele)
                print(f"    ASR {cle:16s} {modele}")
            except Exception as exc:
                print(f"    ASR {cle:16s} ECHEC : {type(exc).__name__}")

    for cle in ("modele_tts_fr", "modele_tts_mos"):
        modele = audio.get(cle)
        if modele:
            try:
                demo._charger_tts(modele)
                print(f"    TTS {cle:16s} {modele}")
            except Exception as exc:
                print(f"    TTS {cle:16s} ECHEC : {type(exc).__name__}")
    ETAT["modeles_prets"] = True
    print(f"  Pret en {time.time() - t0:.1f}s")

    # On demarre aussi les workers GPU de l'API. Sans ca, la premiere
    # question en moore paie le demarrage a froid du worker : le jury attend
    # 40 secondes sans rien comprendre. Le warmup ne consomme pas de quota.
    if ETAT["cle_api"] and ETAT["mode"] != "local":
        print("  Prechauffage des workers API...")
        demo.prechauffer(ETAT["cle_api"])


# --------------------------------------------------------------------------
# traitement d'un message vocal
# --------------------------------------------------------------------------
def traiter_vocal(contenu: bytes, nom_fichier: str) -> dict:
    """Recoit un audio, le transcrit, l'oriente, renvoie la reponse en voix.

    Retourne un dictionnaire pret pour le JSON.
    """
    config = ETAT["config"]
    DOSSIER_ENTREES.mkdir(exist_ok=True)

    # 1. on ecrit le fichier recu
    suffixe = Path(nom_fichier).suffix or ".webm"
    chemin = DOSSIER_ENTREES / f"{int(time.time() * 1000)}{suffixe}"
    chemin.write_bytes(contenu)

    # 2. transcription avec routage automatique de la langue :
    #    on transcrit en francais, et si la question n'est pas reconnue on
    #    retente en moore (via l'API si elle est disponible).
    t_transcription = time.time()
    try:
        texte, langue, origine = demo.transcrire_et_router(
            chemin, config, ETAT["mode"], ETAT["cle_api"])
    except Exception as exc:
        raise RuntimeError(f"transcription impossible : {type(exc).__name__}: {exc}") from exc
    duree_transcription = time.time() - t_transcription

    # 3. orientation vers la demarche
    if langue == "inconnu":
        langue = config.get("langue_defaut", "fr")
    decision, scores = demo.orienter(texte, config, langue)

    # 4. reponse
    reponse, reponse_vocale, reponse_fr, etiquette = demo.reponse_pour(decision, config, langue)

    # 5. synthese vocale
    t_synthese = time.time()
    audio = b""
    erreur_audio = ""
    if reponse:
        try:
            if langue == "mos" and ETAT["cle_api"] and ETAT["mode"] != "local":
                audio = demo.synthese_api(reponse_vocale, ETAT["cle_api"], config)
                source_audio = "API BurkimbIA"
            else:
                audio = demo.synthese_locale(reponse_vocale, config, langue)
                source_audio = "modeles locaux"
        except Exception as exc:
            erreur_audio = f"{type(exc).__name__}: {exc}"
            source_audio = "echec"

    # 6. on garde une trace de l'audio genere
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
        "demarche": decision,
        "etiquette": etiquette,
        "duree_transcription": round(duree_transcription, 1),
        "duree_synthese": round(duree_synthese, 1),
        "duree_totale": round(duree_totale, 1),
        "origine": origine,
    })
    del ETAT["journal"][:-20]
    print(f"  [{langue:3s}] {decision:12s} transcription {duree_transcription:5.1f}s "
          f"+ synthese {duree_synthese:5.1f}s = {duree_totale:5.1f}s  ({origine})")

    return {
        "transcription": texte,
        "langue": langue,
        "demarche": decision,
        "etiquette": etiquette,
        "scores": {k: round(v, 2) for k, v in scores.items()},
        "reponse_texte": reponse,
        "reponse_vocale": reponse_vocale,
        "reponse_fr": reponse_fr,
        "audio_wav_base64": base64.b64encode(audio).decode() if audio else "",
        "audio_entrant_base64": base64.b64encode(audio_entrant(chemin)).decode(),
        "source_audio": source_audio if audio else erreur_audio,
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
# interface web (imitation de WhatsApp)
# --------------------------------------------------------------------------
PAGE = """<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no">
<title>Faso Relais</title>
<style>
  * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
  html, body { margin:0; height:100%; font-family: "Segoe UI", system-ui, -apple-system, sans-serif; }
  body { background:#0b141a; display:flex; align-items:center; justify-content:center; padding:12px; }
  #app { width:100%; max-width:430px; height:100vh; max-height:920px; background:#efeae2;
         border-radius:14px; overflow:hidden; display:flex; flex-direction:column;
         box-shadow:0 12px 40px rgba(0,0,0,.4); }
  header { background:#075E54; color:#fff; padding:10px 14px; display:flex; align-items:center; gap:12px; }
  header .avatar { width:38px; height:38px; border-radius:50%; background:#1fa855;
                   display:flex; align-items:center; justify-content:center; font-weight:600; font-size:15px; }
  header .t { flex:1; } header .t b { display:block; font-size:15px; font-weight:600; }
  header .t span { font-size:12px; opacity:.85; }
  header .statut { font-size:11px; background:#1fa855; padding:2px 8px; border-radius:10px; }
  #messages { flex:1; overflow-y:auto; padding:14px 10px; background:#efeae2;
              background-image:radial-gradient(circle at 20px 20px, rgba(0,0,0,.025) 2px, transparent 2px);
              background-size:26px 26px; display:flex; flex-direction:column; gap:8px; }
  .bulle { max-width:82%; padding:7px 11px; border-radius:8px; font-size:14.5px; line-height:1.35;
           position:relative; box-shadow:0 1px 1px rgba(0,0,0,.13); word-wrap:break-word; }
  .bulle.received { background:#fff; border-top-left-radius:0; align-self:flex-start; }
  .bulle.sent { background:#d9fdd3; border-top-right-radius:0; align-self:flex-end; }
  .bulle .transcrit { font-size:12px; color:#667781; border-top:1px solid rgba(0,0,0,.08);
                       margin-top:6px; padding-top:5px; }
  .bulle .etiq { font-size:11px; color:#667781; margin-top:4px; font-style:italic; }
  .bulle audio { display:block; margin-top:6px; height:32px; max-width:230px; }
  .bulle .piece { margin-top:6px; }
  .bulle .piece .point { display:inline-block; width:8px; height:8px; border-radius:50%;
                         background:#25D366; margin-right:8px; vertical-align:middle; }
  .bulle.sans-audio .point { display:inline-block; width:8px; height:8px; border-radius:50%;
                              background:#25D366; margin-right:8px; vertical-align:middle; }
  .horodatage { font-size:10px; color:#667781; margin-top:3px; text-align:right; }
  #barre { display:flex; align-items:center; gap:8px; padding:8px 10px; background:#f0f0f0;
           border-top:1px solid #ddd; }
  #zone { flex:1; background:#fff; border-radius:20px; padding:10px 12px; font-size:14px;
          border:1px solid #ddd; color:#111; }
  #micro, #envoyer { border:none; border-radius:50%; width:46px; height:46px; cursor:pointer;
                     display:flex; align-items:center; justify-content:center; flex-shrink:0; }
  #micro { background:#25D366; color:#fff; }
  #micro.enr { background:#e53935; animation:pulse 1s infinite; }
  #envoyer { background:#075E54; color:#fff; display:none; }
  #micro svg, #envoyer svg { width:22px; height:22px; fill:currentColor; }
  @keyframes pulse { 0%,100%{transform:scale(1)} 50%{transform:scale(.92)} }
  #info { padding:8px 12px; background:#fff6d6; color:#4a4a1a; font-size:11.5px;
          border-top:1px solid #e8d9a0; display:none; }
  #aide { padding:6px 12px; background:#f6f6f6; color:#555; font-size:11px; text-align:center; }
  .vide { color:#8696a0; font-size:13px; text-align:center; margin:auto; max-width:80%; }
</style>
</head>
<body>
<div id="app">
  <header>
    <div class="avatar">FR</div>
    <div class="t"><b>Faso Relais</b><span>assistante d'etat civil</span></div>
    <div class="statut" id="statut">en ligne</div>
  </header>
  <div id="messages">
    <div class="vide">Bonjour ! Posez votre question a voix haute.<br><br>
      Appuyez sur le micro, parlez, puis relachez.<br>
      Votre question sera transcrite et comprise, et vous repondrez par la voix.</div>
  </div>
  <div id="info"></div>
  <div id="barre">
    <textarea id="zone" rows="1" placeholder="Tapez un message"></textarea>
    <button id="micro" title="Enregistrer un vocal">
      <svg viewBox="0 0 24 24"><path d="M12 15a3 3 0 0 0 3-3V6a3 3 0 0 0-6 0v6a3 3 0 0 0 3 3zm5-3a5 5 0 0 1-10 0H5a7 7 0 0 0 14 0h-2z"/></svg>
    </button>
    <button id="envoyer" title="Envoyer">
      <svg viewBox="0 0 24 24"><path d="M2 21l21-9L2 3v7l15 2-15 2v7z"/></svg>
    </button>
  </div>
  <div id="aide">Prototype local - la connexion a WhatsApp arrive apres le hackathon</div>
</div>

<script>
const messages = document.getElementById('messages');
const micro = document.getElementById('micro');
const envoyer = document.getElementById('envoyer');
const zone = document.getElementById('zone');
const info = document.getElementById('info');

function maintenant() {
  return new Date().toLocaleTimeString('fr-FR', {hour:'2-digit', minute:'2-digit'});
}
function viderSiVide() {
  const v = messages.querySelector('.vide');
  if (v) v.remove();
}
function ajouterBulle(cote, texte, options = {}) {
  viderSiVide();
  const b = document.createElement('div');
  b.className = 'bulle ' + cote;
  let html = '';
  if (texte) html += texte;
  if (options.audio) {
    html += '<div class="piece"><span class="point"></span><audio controls src="data:audio/wav;base64,'
         + options.audio + '"></audio></div>';
  }
  if (options.transcrit) html += '<div class="transcrit">' + options.transcrit + '</div>';
  if (options.etiq) html += '<div class="etiq">' + options.etiq + '</div>';
  html += '<div class="horodatage">' + maintenant() + '</div>';
  b.innerHTML = html;
  messages.appendChild(b);
  messages.scrollTop = messages.scrollHeight;
  return b;
}

// ---------- enregistrement vocal
let mediaRecorder = null, chunks = [], enregistrement = false;

micro.addEventListener('click', async () => {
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
      info.textContent = "Micro refuse : " + err.message +
        ". Autorisez l'acces au micro dans ce navigateur, ou utilisez un fichier audio.";
    }
  } else {
    mediaRecorder.stop();
    enregistrement = false;
    micro.classList.remove('enr');
  }
});

// ---------- envoi de texte depuis le champ de saisie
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
  await envoyerVocal(null, texte);
});

async function envoyerVocal(blob, texte) {
  if (texte) {
    const attente = ajouterBulle('sent', texte);
    attente.querySelector('.horodatage').textContent = 'envoi...';
    try {
      const reponse = await fetch('/api/message', {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({texte: texte})
      });
      const data = await reponse.json();
      attente.querySelector('.horodatage').textContent = maintenant();
      if (data.erreur) { ajouterBulle('received', "Erreur : " + data.erreur); return; }
      afficherReponse(data);
    } catch (err) {
      attente.remove();
      ajouterBulle('received', 'Erreur : ' + err.message);
    }
    return;
  }
  const attente = ajouterBulle('sent', '');
  attente.querySelector('.horodatage').textContent = 'envoi...';
  const formulaire = new FormData();
  formulaire.append('fichier', blob, 'vocal.webm');
  try {
    const reponse = await fetch('/api/message', {method: 'POST', body: formulaire});
    const data = await reponse.json();
    attente.remove();
    if (data.erreur) { ajouterBulle('received', "Je n'ai pas reussi a traiter ce vocal. " + data.erreur); return; }
    ajouterBulle('sent', '', {audio: data.audio_entrant_base64 || '', transcrit: data.transcription});
    afficherReponse(data);
  } catch (err) {
    attente.remove();
    ajouterBulle('received', 'Erreur de connexion : ' + err.message);
  }
}

// La reponse du service : le texte a l'ecran ET la voix.
// C'est ce que fait WhatsApp quand on a la transcription et l'audio.
function afficherReponse(data) {
  const detail = data.reponse_texte || data.reponse_fr || '';
  ajouterBulle('received', detail, {
    audio: data.audio_wav_base64 || '',
    etiq: data.etiquette
  });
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
        self.end_headers()
        self.wfile.write(contenu)

    def do_GET(self) -> None:
        chemin = urlparse(self.path).path
        if chemin == "/":
            self._repondre(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")
        elif chemin == "/api/sante":
            corps = json.dumps({
                "modeles_prets": ETAT["modeles_prets"],
                "mode": ETAT["mode"],
                "cle_api": bool(ETAT["cle_api"]),
                "journal": ETAT["journal"][-5:],
            }).encode("utf-8")
            self._repondre(200, corps, "application/json; charset=utf-8")
        elif chemin == "/api/qr":
            ip = self.server.ip_locale
            self._repondre(200, page_qr(ip, self.server.server_address[1]).encode("utf-8"),
                           "text/html; charset=utf-8")
        else:
            self._repondre(404, b"{}", "application/json")

    def do_POST(self) -> None:
        if urlparse(self.path).path != "/api/message":
            self._repondre(404, b"{}", "application/json")
            return

        if not ETAT["modeles_prets"]:
            self._repondre(503, json.dumps({"erreur": "modeles en cours de chargement"}).encode("utf-8"),
                           "application/json; charset=utf-8")
            return

        type_entete = self.headers.get("Content-Type", "")
        try:
            if "application/json" in type_entete:
                longueur = int(self.headers.get("Content-Length", 0))
                donnees = json.loads(self.rfile.read(longueur) or b"{}")
                texte = donnees.get("texte", "").strip()
                if not texte:
                    self._repondre(400, json.dumps({"erreur": "message vide"}).encode("utf-8"),
                                   "application/json; charset=utf-8")
                    return
                resultat = demo_texte(texte)
            else:
                longueur = int(self.headers.get("Content-Length", 0))
                corps = self.rfile.read(longueur)
                champs = analyser_multipart(corps, type_entete)
                if "fichier" not in champs:
                    self._repondre(400, json.dumps(
                        {"erreur": "aucun fichier recu (multipart mal forme)"}
                    ).encode("utf-8"), "application/json; charset=utf-8")
                    return
                nom_fichier, contenu = champs["fichier"]
                resultat = traiter_vocal(contenu, nom_fichier)
        except Exception as exc:
            self._repondre(500, json.dumps({"erreur": f"{type(exc).__name__}: {exc}"}).encode("utf-8"),
                           "application/json; charset=utf-8")
            return

        self._repondre(200, json.dumps(resultat, ensure_ascii=False).encode("utf-8"),
                       "application/json; charset=utf-8")

    def log_message(self, fmt, *args) -> None:
        pass


def demo_texte(texte: str) -> dict:
    """Traite un message tape au clavier (pas de vocal)."""
    config = ETAT["config"]
    langue = demo.detecter_langue(texte)
    if langue == "inconnu":
        langue = config.get("langue_defaut", "fr")
    decision, scores = demo.orienter(texte, config, langue)
    reponse, reponse_vocale, reponse_fr, etiquette = demo.reponse_pour(decision, config, langue)

    audio = b""
    source = "echec"
    if reponse:
        try:
            if langue == "mos" and ETAT["cle_api"] and ETAT["mode"] != "local":
                audio = demo.synthese_api(reponse_vocale, ETAT["cle_api"], config)
                source = "API BurkimbIA"
            else:
                audio = demo.synthese_locale(reponse_vocale, config, langue)
                source = "modeles locaux"
        except Exception:
            pass

    ETAT["journal"].append({"heure": time.strftime("%H:%M:%S"), "fichier": "(texte)",
                             "langue": langue, "transcription": texte, "demarche": decision,
                             "etiquette": etiquette})
    del ETAT["journal"][:-20]

    return {"transcription": texte, "langue": langue, "demarche": decision,
            "etiquette": etiquette, "scores": {k: round(v, 2) for k, v in scores.items()},
            "reponse_texte": reponse, "reponse_vocale": reponse_vocale, "reponse_fr": reponse_fr,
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
    analyseur.add_argument("--mode", choices=["auto", "api", "local"], default="local")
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
