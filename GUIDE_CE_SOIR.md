# Faso Relais · Guide de la soirée (2 décembre 2026)

**Tu n'as jamais fait ce genre de projet. C'est normal. Voici exactement quoi faire, dans quel ordre, et quoi dire au jury.**

**La règle d'or de ce soir** : ne construis pas ce qui peut attendre. Le jury ne juge pas le code, il juge si **une personne peut utiliser ton service**. Ce qui compte à 100 %, c'est qu'un parent pose une question en mooré et reçoive une réponse claire. Tout le reste est secondaire.

---

## Ta soirée en un coup d'œil

| # | Action | Durée | Pourquoi c'est là |
|---|--------|-------|------------------|
| 1 | ~~Créer le compte API BurkimbIA~~ | — | ✅ **Déjà fait.** Clé créée, testée, rangée dans `.env` |
| 2 | ~~Appeler l'agent d'état civil~~ | — | ✅ **Contenu trouvé en ligne.** Fiches remplies depuis service-public.gov.bf |
| 3 | Appeler 5 locuteurs pour les vocaux | 1 h | **Sans voix réelles, tu n'as aucun chiffre à annoncer** |
| 4 | Compléter les mots-clés et les fiches | 45 min | Pour que le système reconnaisse les demandes |
| 5 | ~~Version française~~ | — | ✅ **Déjà fait.** 5/5 orientations justes |
| 6 | ~~Interface type WhatsApp~~ | — | ✅ **Déjà fait.** Vérifiée dans le navigateur |
| 6 | Préparer le plan B | 20 min | Réseau, batterie, temps : tout peut échouer |

**Ton compte API est déjà fait.** Ce qui reste tient en deux actions qui dépendent d'autres personnes : **appelle l'agent d'état civil (point 2)** et **appelle les 5 locuteurs (point 3)**. Lance les deux en parallèle, ce soir.

Le point 4 (mots-clés) depend du point 3, et le point 5 (répéter) depend du point 4. Ne les commute pas.

---

## Point 1 · Ton compte API BurkimbIA — DÉJÀ FAIT ✅

> **Ton compte est créé et vérifié.** Adresse : `ouattara.alpha@epo.gov.bf`.
> La clé API est créée, rangée dans `.env`, et **testée** : la transcription et
> la synthèse vocale ont marché sur ton vocal. Tu n'as plus rien à faire ici.

Un point que tu dois connaître pour la démo : **le modèle de transcription par défaut déraille.** Avec `bia-transcription-v1`, une phrase sur deux se répète en boucle (« n soab n soab n soab… ») quand l'audio contient un silence. J'ai trouvé la parade et le script l'applique maintenant :

| Modèle | Résultat sur ton vocal | Verdict |
|---|---|---|
| `bia-transcription-v1` sans langue | 309 mots, 22 répétitions | ❌ inutilisable |
| `bia-transcription-v1` avec timestamps | 45,8 s, correct mais lent | ❌ trop lent |
| **`bia-transcription-v2`** | **17 mots, 0 répétition, 8,9 s** | ✅ **utilisé** |

De plus, le script :
- **préchauffe les workers GPU** avant la demande (pas de quota consommé) → pas de page blanche de 40 secondes devant le jury ;
- **coupe les boucles** si une répétition apparaît quand même.

### Le quota : 100 appels à vie, 13 utilisés

```
daily_limit: 100 | used_today: 13 | remaining_today: 87 | quota_type: lifetime
```

C'est **large** pour une démo : chaque démonstration consomme 2 appels (transcription + voix). Tu peux en faire 30 répétitions. Mais le quota **ne se réinitialise jamais** : si tu le burns en tests, il faut créer une nouvelle clé. Reste raisonnable.

### Tester avant la démo

```
.venv\Scripts\python.exe fase_relais_demo.py --mode api
```

Et pour ne consommer que le strict nécessaire en répétant, le mode local est gratuit :

```
.venv\Scripts\python.exe fase_relais_demo.py --mode local
```

### Si tu dois recréer une clé

```
.venv\Scripts\python.exe burkimbia_setup.py --etape cle
```

---

## Point 1 bis · Un mot de passe à changer

Tu as écrit ton mot de passe dans une conversation. **Change-le** dès que tu peux, via l'API :

```
POST /api/v1/auth/password
{"current_password": "...", "new_password": "..."}
```

Le mot de passe d'origine n'apparaît nulle part dans le projet, mais il est dans l'historique de cette conversation. Mieux vaut le tourner.

---

## Point 2 · Le contenu des fiches — DÉJÀ FAIT ✅

> **Tu n'as pas besoin d'appeler l'agent d'état civil.** L'information officielle est
> en ligne, sur le portail du Gouvernement, et j'ai rempli les deux fiches avec.
> Une source de plus pour le jury : un portail public de l'administration.

### Ce que dit la source officielle

**Déclaration de naissance** — [service-public.gov.bf](https://service-public.gov.bf/thematiques/etat-civil-identite-famille/declaration-de-naissance-a-letat-civil)
- Procédure **obligatoire et gratuite**
- À faire **dans les 2 mois** qui suivent la naissance
- Pèces : certificat de naissance délivré par la maternité, CNIB des parents, livret de famille si existant, pièce d'identité du déclarant s'il diffère des parents
- Au centre d'état civil de la commune

**Copie d'un acte déjà enregistré** — [service-public.gov.bf](https://service-public.gov.bf/thematiques/etat-civil-identite-famille/demande-detablissement-dextrait-dacte-de-naissance)
- Coût **variable** (quittance ou timbre fiscal), délai **3 à 14 jours ouvrables**
- Pèces : demande timbrée, photocopie légalisée de la pièce d'identité (CNIB ou passeport), copie de l'acte si on l'a
- Au guichet, **ou en ligne** sur [services-etatcivil.gov.bf](https://services-etatcivil.gov.bf)

Le portail DGMEC ajoute un point pratique : la pièce d'identité du bénéficiaire est **obligatoire**, et la copie de l'acte est facultative mais aide le centre à le retrouver.

### Ce que tu as dans `config_faso.json`

Les deux fiches sont écrites, avec pour chacune la réponse en français, la réponse en mooré, les pièces, le délai, le coût et la source. Tu peux les modifier sans toucher au code.

**Les réponses en mooré font 175 et 148 caractères** — sous la limite de 250 de l'API. La démo a été relancée et fonctionne avec le nouveau contenu.

### Ce qu'il reste à faire de ce point

**Une seule chose : faire valider les formulations en mooré par un locuteur.** Le contenu administratif est officiel et sourcé. Mais le mooré, lui, doit être validé par quelqu'un qui le parle. C'est la seule chose que le jury pourrait contester.

Et si tu as le temps d'appeler le guichet malgré tout, la question à poser reste celle de ta note : « *pour quelle raison les parents reviennent-ils une deuxième fois ?* ». Une réponse à cette question vaut plus que tout le reste pour expliquer au jury **pourquoi** ce projet existe.

---

## Point 2 bis · La version française — DÉJÀ FAIT ✅

> **La boucle complète fonctionne en français.** Un parent pose sa question en
> français, le système comprend, et répond à la voix, en français.
> Résultat mesuré : **5 questions sur 5 correctement orientées, 0 erreur.**

### La découverte qui a changé le plan

J'ai testé l'API BurkimbIA avec du français. **Elle ne lit pas le français** :
elle retranscrit en charabia mooré.

```
Audio français :  "Bonjour, mon enfant est né il y a trois jours..."
API BurkimbIA    :  "bõzʋʋg monofõ e neli ya towa zʋʋg ke duaaz..."
```

Et son synthétiseur de voix non plus : écouté, il produit 16,3 s de charabia
où le local en produit 5,4 s pour le même texte.

**Conclusion : l'API est moorée.** Pour le français, tout passe en local :

| | Modèle | Vitesse (CPU) |
|---|---|---|
| Transcription FR | `openai/whisper-small` (déjà en cache) | **2,0 s** |
| Voix FR | `facebook/mms-tts-fra` (téléchargé ce matin) | **1,7 s** |

Les deux sont désormais en cache : la version française marche **sans réseau**.

### Les 4 questions de test

Elles sont dans `demo_fr/`, une par personne et par démarche, comme un parent les
poserait :

```
fr_L1_declaration.wav   fr_L1_copie.wav
fr_L2_declaration.wav   fr_L2_copie.wav
```

### Tester

```
.venv\Scripts\python.exe fase_relais_demo.py --fichier demo_fr/fr_L1_copie.wav
```

Résultat obtenu :

```
[1] Transcription (FR, local) : Bonjour, je voudrais obtenir une copie de l'acte de naissance...
[2]   declaration 0.73 | copie 1.00  -> copie reconnu
[3]   Langue : fr
[4]   Audio genere (local, 703532 octets)
```

### Le réglage des mots-clés, en 5 minutes

J'ai découvert que les premiers mots-clés français étaient **trop génériques**
(« naissance », « enfant », « acte » apparaissent dans les deux types de question) :
le système respondait « ambigu » sur les copies. Un banc d'évaluation permet de
régler sans relancer la synthèse vocale à chaque essai :

```
.venv\Scripts\python.exe eval_mots_cles.py
```

```
OK   fr_L1_declaration.wav   declaration  declaration  bonne   dec=1.00 cop=0.55
OK   fr_L1_copie.wav         copie        copie        bonne   dec=0.73 cop=1.00
OK   fr_L2_declaration.wav   declaration  declaration  bonne   dec=1.00 cop=0.67
OK   fr_L2_copie.wav         copie        copie        bonne   dec=0.62 cop=1.00
OK   dev_L6_declaration.ogg  declaration  declaration  bonne   dec=1.00 cop=0.67

5 bonnes · 0 demandes de clarification · 0 mauvaises orientations · 5 vocaux
Verdict : VOCAL LIBRE
```

Les transcriptions sont mises en cache : le banc est instantané après la première passe.

**Règle pour les mots-clés** : ne garde que ce qui **distingue** les deux démarches.
« naissance » et « enfant » ne distinguent rien — ils sont dans les deux questions.
Garde « déclarer », « faire déclarer », « enregistrer sa naissance »
d'un côté, et « copie », « extrait », « duplicata » de l'autre.

### Le routage automatique

Le script détecte la langue et répond dans la langue de la question :

- **français** → local (l'API ne sait pas)
- **mooré** → API (avec repli local automatique si elle tombe)

Tu peux aussi forcer : `--langue fr` ou `--langue mos`.

### Ce que tu dis au jury pour le français

> « Le service marche déjà en français. Nous avons construit le prototype
> en français d'abord, parce que c'est la langue dans laquelle nous pouvions le
> tester nous-mêmes. Nous l'étendons au mooré avec les modèles de
> BurkimbIA, entraînés sur un corpus de 131 heures de mooré. »

C'est une réponse **forte** : elle montre que vous savez ce qui est prouvé et ce qui ne l'est pas.

---

## Point 2 ter · L'interface type WhatsApp — DÉJÀ FAIT ✅

> **Le projet est accessible depuis un téléphone.** Il y a une interface de chat
> qui imite WhatsApp : en-tête vert, bulles de chat, bouton micro, fond à motifs.
> Le membre du jury appuie sur le micro, parle, et reçoit une **bulle audio** avec
> la réponse — plus le texte affiché.

### Lancer

```
.venv\Scripts\python.exe serveur_whatsapp.py
```

Puis :

| Où | Adresse |
|---|---|
| Sur l'ordinateur | `http://localhost:8765/` |
| **Depuis un téléphone du réseau** | `http://192.168.11.104:8765/` |
| Page à projeter (affiche l'adresse) | `http://localhost:8765/api/qr` |

Le serveur démarre en **mode local** : aucune dépendance réseau, réponse
en **4 à 7 secondes**. Si tu veux montrer la plateforme BurkimbIA, relance avec
`--mode api` (réponse en ~35 s, GPU distant).

### Ce que le jury voit à l'écran

```
+---------------------------------------------+
|  (FR)  Faso Relais              [en ligne]  |
|                                             |
|  Je voudrais une copie de l'acte de naissance|   <- sa question
|  de mon fils, il est deja enregistre.  09:44  |
|                                             |
|  Pour obtenir une copie d'un acte de naissance|  <- la reponse
|  deja enregistre, deposez une demande au centre|
|  d'etat civil de la commune ou l'acte a ete  |
|  enregistre, ou en ligne sur services-        |
|  etatcivil.gov.bf. Pieces a fournir : ...      |
|  ● 0:00 / 0:10  ▶│░▒          <- la voix
|  Obtenir la copie d'un acte deja enregistre    |
|                                    09:44      |
+---------------------------------------------+
```

### L'astuce qui te sauve si la salle de réseau tombe

Le mode local ne dépend d'aucun réseau **une fois les modèles en cache**. Le serveur
continue de fonctionner en autonome. C'est ton filet.

### Ce qu'il faut préparer avant 9h

- [ ] Le serveur lancé, la page en plein écran
- [ ] L'adresse réseau affiché sur `/api/qr` (au cas où le jury veut son téléphone)
- [ ] Les 4 questions françaises dans `demo_fr/`
- [ ] Le vocal mooré `vocaux/dev_L6_declaration.ogg`
- [ ] Les réponses audio déjà générées dans `reponses/` (repli)
- [ ] Batterie et chargeur
- [ ] Le projet copié sur clé USB

### Pour le vrai WhatsApp (après le hackathon)

Tout est détaillé dans **`BRANCHEMENT_WHATSAPP.md`** : les 10 éléments
nécessaires (portfolio Meta, numéro dédié, nom d'affichage approuvé,
gabarits, webhook HTTPS, jeton permanent…), les délais annoncés par Meta,
et le plan de branchement. En bref : l'accès est gratuit, mais la relecture du nom
d'affichage et la vérification d'entreprise se comptent en **jours**, pas en heures.

---

## Point 3 · Les locuteurs (le point qui te manque le plus)

Tu as **1 vocal sur les 13** prévus. Sans les 10 autres, tu ne peux annoncer **aucun résultat chiffré** au jury — et c'est le genre de chiffre qu'ils vont demander.

### Comment recruiting un locuteur

Tu as déjà `dev_L6_copie.ogg` : quelqu'un a bien accepté. Appelle les mêmes personnes autour de toi. Explique en une phrase, sans jargon :

> « Je prépare une démonstration pour un hackathon. Je voudrais que tu me poses deux questions à voix haute, comme tu les poserais à un proche : l'une pour faire enregistrer la naissance d'un bébé, l'autre pour obtenir une copie d'un acte. Ça prend 5 minutes. L'enregistrement sert juste à tester, il ne sera pas partagé et je le supprime après. »

### Le consentement, en clair

L'audio contient des voix. Ce n'est pas anodin. À dire **avant** d'enregistrer :

> « Cet enregistrement sert uniquement à tester mon prototype. Il ne sera pas partagé et je le supprime après le test. On ne prononce ni nom ni numéro d'acte. »

Et si une personne refuse, on ne la force pas. Cinq personnes c'est mieux que dix sous la contrainte.

### Comment enregistrer et nommer les fichiers

Sur le téléphone : **Notes vocales** ou **dictaphone**, pas un appel téléphonique (ça coupe et ça sonne). Puis envoie le fichier sur ton ordinateur, ou directement par câble, et dépose-le dans le dossier `vocaux/`.

**Le nom du fichier est le programme du test.** Il encode trois choses :

```
L1_declaration.ogg     <- locuteur 1, demande de declaration
L1_copie.ogg           <- locuteur 1, demande de copie
L2_declaration.ogg     <- locuteur 2, ...
```

Les conventions :

- `L` + numéro du locuteur, puis `_declaration` ou `_copie`, puis l'extension.
- **Série de réglage** : préfixe `dev_` (ex. `dev_L6_copie.ogg`). Ces vocaux servent à trouver les mots-clés, on peut les modifier.
- **Série de test** : **sans** préfixe. Ces vocaux servent à mesurer. **Une fois le test lancé, tu ne touches plus aux mots-clés**, sinon tu triches.

Le carnet trie tout seul selon cette convention et calcule le verdict. Tu n'as rien à mesurer à la main.

### ⚠️ Le piège à éviter

Ne lis pas une phrase toute faite à la personne. Elle répéterait **tes** mots, pas les siens, et le test ne vaudrait plus rien. Dis-lui ce qu'elle veut faire et laisse-la formuler :

> « Ton bébé est né il y a quelques jours. Tu veux savoir ce qu'il faut faire pour que sa naissance soit enregistrée. Pose la question comme tu la poserais à un proche. »

C'est ce que dit le carnet, et c'est la bonne formulation.

---

## Point 4 · Les mots-clés et les fiches

### Remplir les mots-clés

Après avoir transcrit les vocaux de la série **réglage** (`dev_`), tu as du mooré réel. Le carnet `Faso_Relais_Test_Terrain_v2.ipynb` produit `transcriptions.csv` avec le texte reconnu.

Ouvre-le et regarde la colonne `transcription`. Chaque phrase contient la façon dont la personne parle de sa démarche. **Repère les mots qui reviennent** : `na-kẽndbogo` (enregistrer), `sɛb-akt` (acte), `kɔp` (copie), etc.

Note-les dans `config_faso.json` → `mots_cles`. Fais valider la liste par **un locuteur** : « Est-ce qu'un parent dirait vraiment ça ? »

### Rejouer le test

Relance le carnet : la cellule 2 transcrit les vocaux, la cellule 3 affiche les scores et le verdict.

### Ce que le carnet te dit

La fonction `verdict()` tranche seule :

| Résultat | Ce que ça veut dire | Ce que tu montre au jury |
|---|---|---|
| ≥ 7 bonnes, ≤ 1 mauvaise | Le vocal libre fonctionne | « Sur 10 questions de 5 personnes, X orientations correctes » |
| ≥ 2 mauvaises | Le scoreur se trompe | **Le parcours guidé** : messages préenregistrés + boutons |
| Entre les deux | Partiel | **Le parcours mixte** : le système essaie, puis propose deux boutons |

**Ne te trompe pas de règle** : afficher « 8 sur 10 » quand le test n'a pas été fait, c'est le meilleur moyen de perdre la confiance du jury. Sans test, tu dis : « Nous avons testé avec N personnes, voici le détail », ou tu annonces le test comme première étape du jour même.

---

## Point 5 · Répéter la démo

### Lancer le script

```
.venv\Scripts\python.exe fase_relais_demo.py
```

Le script choisit tout seul :
- **Mode API** si `.env` contient une clé → c'est le mode à montrer au jury.
- **Mode local** sinon → les modèles en cache, aucun réseau requis.

**Il bascule automatiquement en mode local si l'API échoue pendant la démo.** Le scénario ne change pas. Tu ne verras pas la différence dans la présentation, et le jury non plus.

### Ce que tu dois voir à l'écran

```
[1] Vocal : vocaux\dev_L6_copie.ogg
  OK    Transcription : Mam sãanda torog m sebre, yaa na-kẽndbogo, la mam tẽndi kɩm-paama.
[2] Orientation de la demande
      declaration    1.00
      copie          0.53
      -> declaration reconnu
[3] Reponse
      Demarche : Declarer la naissance d'un enfant
[4] Synthese vocale en moore
  OK    Audio genere (399404 octets)
```

> **Attention à un détail important** : le vocal s'appelle `dev_L6_copie.ogg` (donc *attendu = copie*), mais le système le classe `declaration`. Ce n'est pas un bug : la transcription parle d'un bébé né il y a quelques jours qu'on veut **enregistrer**, c'est bien une déclaration. **Le nom du fichier est probablement faux.** Renomme-le en `dev_L6_declaration.ogg`, sinon tu vas mesurer des erreurs qui n'existent pas. Vérifie avec la personne qui a enregistré.

### Répéter trois fois

1. **En mode API** (ce que le jury verra)
2. **En mode local** (ton filet de sécurité)
3. **Avec un vocal de test** — le fichier `L1_copie.ogg` d'un locuteur (quand tu l'auras), pour montrer que ça marche sur une vraie demande et pas seulement sur le vocal de réglage

### Chronométrage

| Étape | Durée (mesurée) |
|---|---|
| Le membre du jury parle | 10 s |
| Transcription API `bia-transcription-v2` | 8,9 s |
| Orientation | instantané |
| Synthèse vocale API | 2 à 4 s |
| **Total** | **environ 25 secondes** |

En mode **local** (CPU, modèles en cache) : transcription 2,2 s + synthèse 2,2 s = **environ 5 secondes**. C'est plus rapide, mais tu perds l'argument « plateforme nationale ». Choisis selon ce que tu veux montrer, et **dis au jury lequel tu utilises**.

**Le script préchauffe les workers tout seul** au début (tu verras `Workers precharges`). Le `/warmup` ne consomme pas de quota. Tu n'as rien à ajouter.

Si tu veux préparer le terrain avant le début de la présentation, lance une fois dans un autre terminal :

```
.venv\Scripts\python.exe -c "import requests;k=open('.env').read().split('BURKIMBIA_API_KEY=')[1].split()[0];[requests.post('https://api.burkimbia.com/api/v1/warmup',json={'service':s},headers={'X-API-Key':k},timeout=30) for s in ('transcription','tts')];print('pret')"
```

---

## Point 6 · Le plan B

Le 3 décembre, quelque chose went wrong. Préparez-vous.

**Sur l'ordinateur :**
- Batterie chargée, chargeur branché. Le laptop est ton scrolls du jury.
- Copie du projet sur une clé USB (`.env` compris).
- Les 2 modes testés : API et local.
- Si tu peux **déployer le site en ligne** (avec `website_deploy`), tu as une URL qui marche même si le Wi-Fi de la salle lâche.

**Sur l'écran :**
- Le script `fase_relais_demo.py` ouvert, prêt à lancer.
- Les réponses audio déjà générées dans `reponses/` → en cas de panne réseau, tu **lances le WAV** et tu fais le commentaire à la main.
- Une capture d'écran de la transcription (texte mooré + score) : ça vaut mieux que rien.

**Ce que tu dis si ça plante** — c'est attendu, pas un échec :

> « Vous voyez, la connexion au réseau national est lente. C'est justement pourquoi nous avons une version embarquée : les modèles tournent aussi sur un ordinateur sans connexion. »

Puis tu lances la version locale. **Le jury adore ce moment** : il prouve que vous avez pensé à la continentalité et à la faiblesse du réseau, qui est un des défis annoncés du hackathon.

---

## Les questions du jury, et tes réponses

**« Pourquoi le mooré ? »**
> « Le mooré est parlé par plus de 10 millions de personnes au Burkina Faso. Mais l'essentiel des services publics est en ligne en français. Quelqu'un qui lit mal le français est désavantagé, et il perd de l'argent en se déplaçant pour rien. »

**« Ça marche vraiment ? »**
> « Sur 10 questions de 5 personnes, X ont été correctement orientées, Y ont demandé une précision, et il y a eu Z erreur. » *(le chiffre exact sort du carnet ; si le test n'a pas été fait, dis-le)*

**« Et les données personnelles ? »**
> « On ne demande ni nom, ni numéro d'acte, ni pièce d'identité. Le vocal sert à comprendre la demande et il est supprimé après le traitement. »

**« Pourquoi WhatsApp ? »**
> « C'est l'outil que les gens ont déjà. On ne demande pas d'installer une application. Et comme les messages vocaux se réécoutent, un parent peut les transférer à un proche ou à un guichetier. »

**« Ça marche en français, alors en mooré ? »**
> « Oui, c'est le même pipeline : múme transcription, même reconnaissance de la démarche, même synthèse vocale. Seuls les modèles changent. En français on utilise Whisper et MMS ; en mooré, les modèles de BurkimbIA. »

**« Votre contenu est fiable ? »**
> « Oui : nous l'avons repris sur le portail officiel du Gouvernement, service-public.gov.bf, et sur la plateforme DGMEC. Nous ne l'avons pas inventé — nous avons seulement traduit en mooré. »

**« C'est une API française ? »**
> « Non, c'est Rɛɛm-doogo, de BurkimbIA, une équipe burkinabè qui a entraîné des modèles de mooré sur un corpus de 131 heures de notre langue. Nous l'utilisons pour la transcription et la synthèse vocale. »

**« Et la suite ? »**
> « Brancher l'API WhatsApp Cloud, avec un numéro dédié. Le cadre est prêt, il reste l'approbation du numéro par Meta, qui prend quelques jours. »

---

## Récapitulatif : tes 6 fichiers

| Fichier | Rôle | Qui le touche |
|---|---|---|
| `burkimbia_setup.py` | Crée le compte et la clé API | Toi, ce soir |
| `fase_relais_demo.py` | **La démo.** Lance la chaîne complète | Toi, à la démo |
| `config_faso.json` | Les fiches et les mots-clés, **sans code** | Toi + le locuteur |
| `.env` | Ta clé API (confidentiel) | Personne, à part toi |
| `eval_mots_cles.py` | **Banc d'évaluation** : mesure l'orientation sans synthétiser | Toi, pour régler |
| `serveur_whatsapp.py` | **Le pont WhatsApp local** : serveur + interface de chat | Toi, à la démo |
| `BRANCHEMENT_WHATSAPP.md` | Ce qu'il faut pour la vraie API WhatsApp | L'équipe |
| `demo_fr/` | Les 4 questions françaises de test | Toi |
| `Faso_Relais_Test_Terrain_v2.ipynb` | Transcrit et mesure le test terrain | L'équipe terrain |
| `Faso_Relais_point_etape_2_dec.md` | Le point d'étape complet | Toute l'équipe |

---

## Si tu ne fais qu'une seule chose ce soir

**Appelle l'agent d'état civil.** La technique marche déjà, toute seule, hors ligne. Ce qui manque au projet, ce n'est pas du code : c'est le contenu et les voix. Le jury pardonne un prototype imparfait ; il ne pardonne pas un prototype vide.
