# Faso Relais

**Un parent pose sa question à voix haute, en français ou en mooré. Il reçoit la réponse à la voix, avec les pièces à préparer.**

Prototype présenté au Hackathon MIN 2026 — Simplon Burkina Faso, Ouagadougou, 3 décembre 2026.

---

## Le problème

Un parent qui a besoin de la copie d'un acte de naissance doit se déplacer, payer le transport, attendre au guichet — et parfois repartir sans avoir la bonne pièce, pour revenir un autre jour.

Quand on lit mal le français, une liste de pièces rédigée en français devient un obstacle. **Le service existe, l'information n'arrive pas.**

Faso Relais répond à cette question **avant le déplacement** : le parent envoie un vocal sur WhatsApp, dans sa langue, et reçoit la marche à suivre.

## Ce que fait le prototype

| Étape | Technologie |
|---|---|
| Recevoir un vocal | Interface web (type WhatsApp) ou API WhatsApp Cloud |
| Le transcrire | `openai/whisper-small` (français) · `Rekin226/whisper-small-moore-v0` (mooré) |
| Comprendre la demande | Mots-clés par démarche, avec score de ressemblance |
| Répondre à la voix | `facebook/mms-tts-fra` (français) · `facebook/mms-tts-mos` (mooré) |

Le contenu métier est repris du **portail officiel du Gouvernement** (`service-public.gov.bf`) et de la plateforme DGMEC (`services-etatcivil.gov.bf`). Il n'est pas inventé.

## Démarrage

```bash
# 1. Environnement
python -m venv .venv
.venv\Scripts\pip install torch transformers accelerate numpy scipy pandas imageio-ffmpeg requests

# 2. Lancement complet (veille n8n + back-end contenu + application mobile chatbot)
python lancer_tout.py
#    puis ouvrir http://localhost:8765/ (interface mobile PWA)
#    n8n : http://localhost:5678/ | back-end contenu : http://localhost:8080/api/sante

# 2 bis. Interface de chat seule (avec modeles vocaux locaux)
.venv\Scripts\python.exe serveur_whatsapp.py
#    puis ouvrir http://localhost:8765/

# 3. Démonstration en ligne de commande
.venv\Scripts\python.exe fase_relais_demo.py --fichier demo_fr/fr_L1_declaration.wav

# 4. Mesurer la reconnaissance des demandes
.venv\Scripts\python.exe eval_mots_cles.py
```

## Fichiers

| Fichier | Rôle |
|---|---|
| `serveur_whatsapp.py` | Pont WhatsApp local : serveur + interface de chat |
| `fase_relais_demo.py` | Chaîne vocale complète, en ligne de commande |
| `config_faso.json` | Fiches des démarches et mots-clés — **modifiable sans toucher au code** |
| `eval_mots_cles.py` | Banc d'évaluation : mesure la reconnaissance sans synthétiser |
| `burkimbia_setup.py` | Création du compte et de la clé API BurkimbIA |
| `demo_fr/` | Les 4 questions françaises de test |
| `vocaux/` | Les vocaux du test terrain (série `dev_` = réglage, sans préfixe = test) |
| `GUIDE_CE_SOIR.md` | Guide de démonstration, étape par étape |
| `BRANCHEMENT_WHATSAPP.md` | Ce qu'il faut pour la vraie API WhatsApp Cloud |
| `Faso_Relais_point_etape_2_dec.md` | Point d'étape et plan de travail |
| `Faso_Relais_resume.md` | Note de travail d'origine |

## Configuration

Tout se règle dans `config_faso.json`, sans toucher au code :

- `mots_cles_fr` / `mots_cles_mos` — les formulations que les gens utilisent vraiment pour parler de chaque démarche
- `reponse_fr` / `reponse_moore` — la réponse complète, affichée à l'écran
- `reponse_courte_fr` / `reponse_courte_mos` — la version lue à voix haute
- `pieces`, `delai`, `cout`, `source` — le contenu administratif, avec sa référence

> **Règle pour les mots-clés** : ne garder que ce qui **distingue** les deux démarches. « naissance » et « enfant » apparaissent dans les deux types de question, ils ne distinguent rien.

## API BurkimbIA

Le projet utilise la plateforme **Rɛɛm-doogo** de BurkimbIA (`api.burkimbia.com`), une équipe burkinabè qui a entraîné des modèles de mooré.

```bash
.venv\Scripts\python.exe burkimbia_setup.py
```

- Transcription : `/api/v1/transcribe` (modèles `bia-transcription-v1`, `bia-transcription-v2`)
- Synthèse vocale : `/api/v1/tts` (modèle `bia-tts-v1`)
- Clé API : `X-API-Key`, **quota à vie de 100 appels** par clé

> **Limite mesurée** : l'API ne lit pas le français — elle le retranscrit en charabia mooré. Le français passe donc par les modèles locaux, ce qui rend aussi la démonstration **indépendante du réseau**.

## Confidentialité

Aucune donnée personnelle n'est demandée : ni nom, ni numéro d'acte, ni pièce d'identité. Le vocal sert à comprendre la demande, et il est supprimé après traitement. Les enregistrements du test terrain ont été faits avec le consentement explicite des personnes.

## Licence et crédits

Les modèles utilisés portent les licences suivantes :

- `openai/whisper-small` — MIT
- `Rekin226/whisper-small-moore-v0` — CC BY-NC 4.0
- `facebook/mms-tts-fra`, `facebook/mms-tts-mos` — CC BY-NC 4.0
- Modèles BurkimbIA (`bia-transcription-*`, `bia-tts-v1`) — Apache-2.0

Les licences CC BY-NC interdisent l'usage commercial. Les conditions d'un usage commercial ultérieur restent à examiner.

## Suite

1. Branchement sur l'API WhatsApp Cloud (approbation de numéro par Meta : plusieurs jours)
2. Validation des formulations en mooré avec des locuteurs
3. Test terrain sur 10 questions de 5 personnes
4. Extension à d'autres démarches (mariage, décès) et à d'autres langues (dioula)
