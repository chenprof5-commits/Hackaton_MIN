# Faso Relais · Point d'étape au 2 décembre 2026

**Porteur** · Alpha Yaya Ouattara, Burkina Faso
**Échéance** · Démonstration le **3 décembre 2026**, Simplon Burkina Faso, Ouagadougou
**Écart de contexte critique** · Les candidatures ont **fermé le 27 novembre 2026**. L'appel est annoncé « closed ». Il faut donc confirmer aujourd'hui que la candidature d'Alpha a bien été retenue et à quelle équipe il est affecté. Tout ce qui suit suppose que le slot est acquis.

---

## 1. Où en est le projet

Le travail réel s'est arrêté le **26 novembre vers 22h37**. Aucun fichier n'a été modifié depuis : six jours de silence avant la démo. L'état n'est pas « presque fini », il est **au stade du prototype de laboratoire**, avec un écart important entre ce qui est écrit dans les carnets et ce qui tourne.

| Brique | État réel | Preuve |
|---|---|---|
| Reconnaissance vocale (ASR) | ✅ Fonctionne en local | `Rekin226/whisper-small-moore-v0` chargé en 3,6 s, transcrit un vocal réel de 12,5 s en **2,2 s sur CPU** |
| Synthèse vocale (TTS) | ✅ Fonctionne en local | `facebook/mms-tts-mos` synthétise 5,6 s d'audio en **2,2 s sur CPU** |
| Boucle complète ASR→TTS→ASR | ✅ Bouclée | Texte mooré re-reconnu après resynthèse : « Mam sã n da torgem sebre, yaa na kae n doogo… » |
| Reconnaissance d'intention | ⚠️ Inutilisable en l'état | `MOTS_CLES` est en **français** (« declarer », « copie »). Sur du mooré transcrit, le score plafonne à 0,48 → **incertain** sur 100 % des cas |
| Contenu métier (fiches) | ❌ Absent | Aucune fiche vérifiée, aucune réponse en mooré pour les deux démarches. La note le dit : « Les deux intentions administratives et les formulations locales restent à ajouter et à valider » |
| Intégration WhatsApp | ❌ Absent | Aucun webhook, aucun serveur, aucun appel API dans le dépôt. Le carnet charge un fichier manuellement |
| Test terrain | ❌ 1 vocal sur 13 | `vocaux/` ne contient que `dev_L6_copie.ogg` (série réglage). **Série test : 0 vocal sur 10** |
| Connexion internet | ❌ Non requise | Tout tourne hors ligne grâce au cache HuggingFace local (`openai/whisper-small`, `Rekin226/...`) |

**Conclusion en une phrase** : la chaîne technique est saine et prouvée, mais le produit — comprendre une demande, savoir quoi répondre, l'échanger sur WhatsApp — n'existe pas encore. Ce qui manque n'est pas du code, ce sont des locuteurs et un contenu vérifié.

---

## 2. Trois découvertes qui changent le plan

### 2.1 L'API BurkimbIA existe et est documentée

C'est la réponse à la question « une API burkinabè est-elle utilisable ? » posée dans la note. Elle est **publique, gratuite, et documentée**, avec une base de code FastAPI :

- Base : `https://api.burkimbia.com/api/v1`
- Authentification : inscription → vérification e-mail → `/auth/token` → `/auth/key` → en-tête `X-API-Key`
- Endpoints : `/transcribe` (JSON base64/URL), `/transcribe/file` (multipart), `/tts`, `/translate`, `/warmup`, `/history`
- Langues : `french` et `moore` uniquement
- Compatible **OpenAI SDK** (`/openai-compat`) — l'adaptation est triviale

⚠️ **Contrainte à connaître avant de planifier** : une clé API porte un **quota à vie de 100 appels par défaut**, qui ne se réinitialise jamais. Passé le quota, la clé est morte et il faut en créer une nouvelle. Pour une démo de quelques dizaines d'appels c'est large, mais ce n'est pas une API à quota journalier. Les sessions connectées (JWT) ont, elles, un plafond quotidien et hebdomadaire.

Points d'attention : `/tts` limite le texte à **250 caractères** (≈ 15 s de parole). Le `/warmup` précharge un worker GPU sans consommer de quota — utile pour éviter une latence de démarrage pendant la démo.

Contact identifié : **contact@burkimbia.com**, et l'équipe a publié sur LinkedIn un poste décrivant exactement cette pile FastAPI (authentification, gestion des clés API, suivi d'usage).

### 2.2 Des modèles mooré bien meilleurs existent — mais sont sous gate

| Modèle | Rôle | Licence | Accès |
|---|---|---|---|
| `burkimbia/BIA-WHISPER-LARGE-SACHI_V3` | ASR mooré (base `whisper-large-v3`) | **Apache-2.0** | ❌ gated — 401 sans token HF |
| `burkimbia/BIA-WHISPER-LARGE-SACHI_V2` | ASR mooré | Apache-2.0 | ❌ gated |
| `burkimbia/BIA-XTTSv2-moore-v1` | TTS mooré + clonage vocal | Apache-2.0 | ❌ gated |
| `burkimbia/BIA-SPARKTTS-V4` | TTS mooré + clonage vocal | Apache-2.0 | non vérifié |
| `burkimbia/wav2vec-mos` | ASR mooré (131 h de corpus) | CC BY-NC-4.0 | ❌ gated (401) |

C'est la bonne nouvelle **et** le piège : les modèles de qualité sont Apache-2.0 (donc utilisables commercialement, contrairement au CC BY-NC 4.0 des deux modèles actuels), mais l'accès demande un compte HuggingFace et l'acceptation des conditions. **Vérifié ce jour** : sans token HF, tous les modèles BurkimbIA renvoient 401. Il faut donc créer un compte HF et accepter les conditions avant de pouvoir les utiliser — impossible de faire ce soir.

Conséquence concrète : **les deux modèles CC BY-NC déjà en cache restent les seuls utilisables demain.** C'est acceptable pour une démo (usage non commercial), mais il faut le dire au jury si la question de licence vient.

Les deux Spaces de démo publics (`sawadogosalif/demo-asr`, `demo-sachi`) sont actuellement en **RUNTIME_ERROR** — ne pas compter dessus pour la démo.

### 2.3 WhatsApp réel n'est pas jouable d'ici demain

C'est le point le plus important du plan, et il est à trancher honnêtement :

- L'API WhatsApp Cloud exige un portfolio Meta, un numéro dédié, un nom d'affichage **approuvé par Meta**, des gabarits approuvés et un moyen de paiement.
- Les délais publiés : approbation du nom d'affichage **quelques jours**, vérification d'entreprise **jusqu'à 14 jours ouvrés**, gabarits **jusqu'à 24 h**.
- Le quota gratuit : **1 000 messages de service par mois et par numéro** depuis le 1er octobre 2026.

**Aucun de ces délais ne tient d'ici demain.** Construire sur l'API Cloud officielle est un projet de plusieurs semaines, pas une démo.

Il existe un tunnel de test : le numéro de test fourni par Meta, qui permet d'envoyer des messages via l'API sans numéro réel. Cela montre le branchement technique mais ne permet pas au jury d'écrire depuis son téléphone. C'est un complément possible, pas le cœur de la démo.

**Décision recommandée : la démo de demain se fait sur le cœur vocal, pas sur le transport WhatsApp.** WhatsApp reste le cadre du projet et le jury le sait ; l'interface peut être simulée devant eux sans mentir, à condition de le dire.

---

## 3. Ce qui est réellement faisable d'ici demain 9h

### Le parcours de repli n'est pas un pis-aller, c'est le bon choix

La note prévoit déjà le repli : « Messages préenregistrés par un locuteur du mooré et boutons de réponse numérotés. WhatsApp prend en charge l'audio et les boutons. » Avec les délais réels, **ce repli est plus réaliste que la reconnaissance libre**. Le carnet `Faso_Relais_Test_Terrain_v2.ipynb` contient d'ailleurs déjà la fonction `verdict()` qui tranche automatiquement entre « PARCOURS GUIDÉ », « PARCOURS MIXTE » et « VOCAL LIBRE » selon les résultats du test terrain.

État actuel du test : 1 vocal de réglage, 0 vocal de test. Il est impossible de déclencher `verdict()` de façon honnête. Deux options :

- **A — Faire les 10 vocaux de test cette nuit** (5 personnes × 2 questions). irréaliste sans temps.
- **B — Ramener à 3 ou 4 locuteurs** et adapter le seuil du verdict. Faisable, mais cela change la méthode décrite dans la note et il faut le dire.

### Ce qu'il faut produire, par ordre de priorité

**P0 — La fiche métier.** Sans elle, le système ne sait pas répondre. Il faut une fiche par démarche (déclaration / copie), en français pour le jury, en mooré pour la synthèse vocale. Le contenu doit venir d'un agent d'état civil, pas de l'imagination. **Si ce n'est pas validé, la démo ne peut pas être une réponse vocale en mooré** — il faut alors le dire et montrer la reconnaissance seule.

**P1 — Les mots-clés en mooré.** `MOTS_CLES` est aujourd'hui en français, donc le scoreur ne peut rien reconnaître en mooré. Il faut 3 à 5 formulations réelles par démarche, tirées des transcriptions de la série réglage et validées par un locuteur. En attendant, le carnet affiche `incertain` partout — comportement **honnête**, il demande une précision, il ne se trompe pas.

**P2 — La boucle vocale.** Si le scoreur ne reconnaît rien, montrer quand même la boucle : le membre du jury parle en mooré → le système transcrit → il reformule → il pose une question de clarification. C'est déjà un produit réel et cela ne dépend d'aucun contenu métier.

**P3 — L'interface.** Deux options réalistes, dans cet ordre :
- Un **carnet déjà rodé** (`Faso_Relais_Moore.ipynb` fonctionne, mais il est en Colab et demande un fichier uploaded manuellement) ;
- Un **script local unique** qui enchaîne transcription → reformulation → réponse vocale sur un seul clic, avec le `vocaux/` déjà en place. C'est le plus fiable, et l'environnement local est déjà prêt (venv Python 3.13, torch 2.15, transformers 4.49, ffmpeg via imageio-ffmpeg).

**P4 — Brancher l'API BurkimbIA.** Excellent pour le jury (« nous nous appuyons sur une plateforme nationale ») et ça prend 20 minutes : compte, vérification e-mail, clé, deux appels `curl`. **Mais cela dépend d'une vérification e-mail** : il faut lancer l'inscription ce soir, sinon ce n'est pas prêt demain. Le quota de 100 appels à vie ne gêne pas une démo.

---

## 4. Répartition conseillée pour quatre personnes

| Rôle | Personne | Ce qu'il livre avant 9h |
|---|---|---|
| **Contenu** | 1 | Fiche des deux démarches, validée par un agent d'état civil ; formulations mooré validées par un locuteur |
| **Terrain** | 1 | 5 locuteurs × 2 questions = 10 vocaux de test + 2 à 3 vocaux de réglage. Sans cela, aucun chiffre à annoncer |
| **Technique** | 1 | Script local unique, bout en bout, avec repli clavier ; branchement API BurkimbIA si la clé arrive |
| **Démonstration** | 1 | Scénario minuté, plan B sur laptop (vidéos de secours, captures), réponse aux questions probables du jury |

Le rôle **Terrain** est le plus critique et le plus ignoré : sans voix réelles, l'équipe ne peut annoncer aucun résultat. Il faut donc le lancer **ce soir**, pas demain matin.

---

## 5. Ce que le jury peut entendre honnêtement

Trois formulations, par ordre de préférence selon les résultats obtenus :

- **Si le test terrain est fait et bon** : « Sur 10 questions de 5 personnes, le système a orienté correctement X fois, demandé une précision Y fois, et s'est trompé Z fois. » Un chiffre sourcé, avec son dénominateur.
- **Si le test terrain est partiel** : « Nous avons testé avec N personnes ; le système a surtout bien détecté quand il ne comprenait pas. Nous montrerons le parcours guidé en attendant la version en vocal libre. »
- **Si aucun test n'est possible** : présenter la boucle technique et l'interface, et annoncer le test terrain comme la première étape du jour même. Ne pas annoncer de chiffre.

Dans tous les cas, **mentionner la limite connue** : le modèle ASR a été entraîné majoritairement sur de la **parole lue** (signalé par son auteur), alors que la démo demande de la **parole spontanée**. C'est le point faible que le jurya's le plus de chances de trouver.

---

## 6. Actions de la soirée, dans l'ordre

1. **Confirmer l'admission** d'Alpha et l'équipe de rattachement — l'appel est clos, c'est la condition de tout le reste.
2. **Lancer l'inscription à l'API BurkimbIA** (validation e-mail à faire avant la nuit) — `POST /api/v1/auth/register` puis `POST /api/v1/auth/key`.
3. **Contacter un agent d'état civil** pour la fiche des deux démarches — c'est le contenu, il ne s'improvise pas.
4. **Appeler 5 locuteurs** pour les 10 vocaux de test, en plus de 2 à 3 vocaux de réglage pour les mots-clés.
5. **Remplir `MOTS_CLES`** avec les formulations mooré réelles, puis relancer le carnet et vérifier que la série réglage s'améliore.
6. **Préparer le script local** de la boucle vocale, avec un mode « démo » qui ne dépend d'aucun réseau.
7. **Préparer le plan B** : laptop, vidéo de la démo, captures d'écran, batterie et_en charge.

---

## Sources vérifiées ce jour

- [Documentation API BurkimbIA](https://developers.burkimbia.com/api) — schémas `/transcribe`, `/tts`, `/warmup`
- [Quickstart et authentification](https://developers.burkimbia.com/quickstart)
- [Quotas et limites](https://developers.burkimbia.com/rate-limits) — quota à vie de 100 appels par clé
- [Modèle Sachi V3 (Apache-2.0, gated)](https://huggingface.co/burkimbia/BIA-WHISPER-LARGE-SACHI_V3)
- [Corpus mooré de 131 h](https://huggingface.co/burkimbia/wav2vec-mos-corpus)
- [Appel à candidatures Hackathon MIN 2026](https://yop.l-frii.com/burkina-faso-appel-a-candidatures-pour-le-hackathon-min-2026/) — 3 déc. 2026, candidature close le 27 nov.
- [Délais d'approbation WhatsApp Cloud API](https://www.sendiee.com/blog/how-to-get-whatsapp-business-api) — nom d'affichage et gabarits en jours, vérification jusqu'à 14 jours ouvrés
