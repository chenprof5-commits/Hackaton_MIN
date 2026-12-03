"""Lanceur tout-en-un pour Faso Relais (veille n8n + back-end contenu + chatbot mobile).

Permet a n'importe quel membre de l'equipe de demarrer toute la chaine
d'automatisation et l'application mobile en une seule commande :

    python lancer_tout.py
    python lancer_tout.py --mode text
    python lancer_tout.py --sans-n8n

Etapes executees automatiquement :
  1. Verifie/demarre n8n dans Docker (port 5678), importe et active
     ``veille_infos_burkina.n8n (1).json`` si le webhook n'est pas encore actif,
     puis declenche une collecte initiale (/webhook/veille-refresh).
  2. Demarre le back-end de contenu ``backend/api_contenu.py`` (port 8080).
  3. Demarre le serveur chatbot & PWA mobile ``serveur_whatsapp.py`` (port 8765).
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import requests

PROJET = Path(__file__).resolve().parent
WORKFLOW_JSON = PROJET / "veille_infos_burkina.n8n (1).json"
WORKFLOW_ID = "VeilleInfosBF001"
N8N_URL = os.environ.get("N8N_BASE_URL", "http://127.0.0.1:5678").rstrip("/")


def _n8n_sain() -> bool:
    try:
        return requests.get(f"{N8N_URL}/healthz", timeout=2).status_code == 200
    except Exception:
        return False


def _webhook_services_actif() -> bool:
    try:
        return requests.get(f"{N8N_URL}/webhook/services", timeout=2).status_code == 200
    except Exception:
        return False


def _attendre(fn, timeout_s: int = 45) -> bool:
    fin = time.time() + timeout_s
    while time.time() < fin:
        if fn():
            return True
        time.sleep(1)
    return False


def _docker(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["docker", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def preparer_n8n(nom_conteneur: str) -> bool:
    """Demarre n8n via Docker et importe/active le workflow de veille si besoin."""
    if not _n8n_sain():
        if not shutil.which("docker"):
            print("  [n8n] Docker absent : utilisation du cache local veille_cache.json.")
            return False

        chk = _docker("ps", "-a", "--filter", f"name=^{nom_conteneur}$", "--format", "{{.Names}}")
        if nom_conteneur in (chk.stdout or "").splitlines():
            print(f"  [n8n] Demarrage du conteneur Docker '{nom_conteneur}'...")
            res = _docker("start", nom_conteneur)
        else:
            print(f"  [n8n] Creation du conteneur Docker '{nom_conteneur}' (port 5678)...")
            res = _docker(
                "run", "-d", "--name", nom_conteneur,
                "-p", "5678:5678",
                "-v", "n8n_data:/home/node/.n8n",
                "docker.n8n.io/n8nio/n8n",
            )
        if res.returncode != 0:
            print(f"  [n8n] Echec Docker ({res.stderr.strip()[:120]}) : repli sur cache local.")
            return False
        if not _attendre(_n8n_sain, 45):
            print("  [n8n] Timeout au demarrage de n8n : repli sur cache local.")
            return False

    if not _webhook_services_actif():
        if not shutil.which("docker"):
            print("  [n8n] n8n tourne mais le workflow veille n'est pas actif (importez veille_infos_burkina.n8n (1).json dans l'UI).")
            return False
        if not WORKFLOW_JSON.exists():
            print(f"  [n8n] Fichier workflow introuvable : {WORKFLOW_JSON}")
            return False

        print("  [n8n] Import et activation du workflow de veille...")
        _docker("cp", str(WORKFLOW_JSON), f"{nom_conteneur}:/tmp/veille.json")
        imp = _docker("exec", nom_conteneur, "n8n", "import:workflow", "--input=/tmp/veille.json")
        pub = _docker("exec", nom_conteneur, "n8n", "publish:workflow", f"--id={WORKFLOW_ID}")
        if imp.returncode != 0 or pub.returncode != 0:
            print("  [n8n] Import CLI incomplet :", (imp.stderr or pub.stderr).strip()[:160])
        _docker("restart", nom_conteneur)
        if not _attendre(_webhook_services_actif, 45):
            print("  [n8n] Webhooks non encore prets ; le serveur utilisera le cache en attendant.")
            return False

    try:
        r = requests.post(f"{N8N_URL}/webhook/veille-refresh", timeout=5)
        if r.status_code in (200, 201, 202):
            print("  [n8n] Collecte des canaux ministeriels lancee (/webhook/veille-refresh).")
    except Exception:
        pass
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Lanceur complet Faso Relais (n8n + back-end + mobile)")
    parser.add_argument("--port-mobile", type=int, default=8765)
    parser.add_argument("--port-contenu", type=int, default=8080)
    parser.add_argument("--mode", choices=["auto", "api", "local", "text"], default="auto")
    parser.add_argument("--conteneur-n8n", default="n8n")
    parser.add_argument("--sans-n8n", action="store_true", help="Ne pas demarrer/configurer n8n")
    args = parser.parse_args()

    print("=" * 70)
    print("Faso Relais · Lancement automatisation (n8n + back-end + mobile)")
    print("=" * 70)

    env = os.environ.copy()
    env.setdefault("CLE_API_IA", "faso-dev-ia-key")
    env.setdefault("N8N_BASE_URL", N8N_URL)
    env.setdefault("BACKEND_CONTENU_URL", f"http://127.0.0.1:{args.port_contenu}")

    if not args.sans_n8n:
        preparer_n8n(args.conteneur_n8n)

    proc_backend = subprocess.Popen(
        [sys.executable, str(PROJET / "backend" / "api_contenu.py"),
         "--hote", "0.0.0.0", "--port", str(args.port_contenu)],
        cwd=str(PROJET),
        env=env,
    )
    print(f"  [back-end] API contenu demarree sur http://127.0.0.1:{args.port_contenu}/api/sante")

    proc_mobile = subprocess.Popen(
        [sys.executable, str(PROJET / "serveur_whatsapp.py"),
         "--port", str(args.port_mobile), "--mode", args.mode],
        cwd=str(PROJET),
        env=env,
    )
    print(f"  [mobile]   Chatbot & Veille en cours de demarrage sur http://127.0.0.1:{args.port_mobile}/")
    print("\n  Appuyez sur Ctrl+C pour tout arreter.\n")

    try:
        while True:
            if proc_mobile.poll() is not None:
                return proc_mobile.returncode or 0
            if proc_backend.poll() is not None:
                print("  [back-end] Arret inattendu du serveur contenu.")
                return proc_backend.returncode or 1
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n  Arret des services...")
    finally:
        for p in (proc_mobile, proc_backend):
            if p.poll() is None:
                p.terminate()
        for p in (proc_mobile, proc_backend):
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()
    return 0


if __name__ == "__main__":
    sys.exit(main())
