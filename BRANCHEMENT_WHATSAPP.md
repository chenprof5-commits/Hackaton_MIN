# Fase Relais · Brancher la vraie API WhatsApp

Ce document répond à une seule question : **que faut-il pour que le projet soit réellement accessible via WhatsApp ?**

Deux réponses, parce qu'il y a deux échéances :

- **Pour la démonstration du 3 décembre** → le pont local fonctionne déjà, rien à attendre de Meta. C'est ce que tu utilises demain.
- **Pour la production** → l'API WhatsApp Cloud, avec des délais d'approbation que personne ne peut raccourcir.

---

## 1. Pour demain : le pont local (déjà prêt)

Ce qui tourne sur ta machine :

```
.venv\Scripts\python.exe serveur_whatsapp.py
```

Puis, dans le navigateur :

| Où | Adresse |
|---|---|
| Sur l'ordinateur | `http://localhost:8765/` |
| Depuis un téléphone du même réseau | `http://192.168.11.104:8765/` |
| Page à projeter (affiche l'adresse réseau) | `http://localhost:8765/api/qr` |

L'interface imite l'écran de WhatsApp : en-tête vert, bulles de chat, bouton micro, fond à motifs. Le membre du jury appuie sur le micro, parle, et reçoit une **bulle audio** avec la réponse — plus le texte affiché.

**Ce que ce n'est pas** : ce n'est pas WhatsApp. Dis-le au jury. Le transport arrive après le hackathon ; ce que tu montres, c'est le service et l'expérience.

### Les deux modes

| Mode | Commande | Quand l'utiliser |
|---|---|---|
| **Local** (par défaut) | `serveur_whatsapp.py` | Le choix par défaut. Aucune dépendance réseau, réponse en **4 à 7 secondes**. |
| **API** | `serveur_whatsapp.py --mode api` | Quand tu veux montrer la plateforme BurkimbIA. Réponse en **~35 secondes** (le GPU distant). |

Mesures réelles, sur ce poste :

| Étape | Local | API |
|---|---|---|
| Transcription | 2,2 s | 8,9 s |
| Synthèse vocale | 2,1 s | 3,6 s |
| **Total mesuré (français)** | **4,4 s** | 12 s |
| **Total mesuré (mooré)** | **6,7 s** | 35 s |

> **Le mode local est plus rapide *et* plus précis en mooré.** Sur le vocal de test, le modèle local a transcrit « Mam sãanda torog m sebre, yaa na-kẽndbogo… » là où l'API a rendu « mam sã da tm sebre yaa nao kẽnd bogo… ». Le modèle affiné sur le corpus mooré est meilleur que le modèle CTC généraliste de l'API, **sur ce vocal**.
>
> Ne généralise pas : un seul échantillon. Avec 10 vocaux, on saura.

### Ce qu'il faut préparer avant le jury

- [ ] Le serveur lancé et la page affichée en plein écran
- [ ] Le Wi-Fi de la salle fonctionne et l'adresse réseau est affichée (`/api/qr`)
- [ ] `demo_fr/` contient les 4 questions françaises (elles sont là)
- [ ] `vocaux/dev_L6_declaration.ogg` est le vocal mooré (il est là)
- [ ] Les réponses audio déjà générées dans `reponses/` — en cas de panne réseau, tu les joues
- [ ] Batterie chargée, chargeur branché
- [ ] Une copie du projet sur clé USB

### Si le Wi-Fi de la salle tombe

Le mode local n'a besoin d'aucun réseau **une fois les modèles en cache**. Le serveur fonctionne en autonome. C'est ton filet.

Si le micro du navigateur est refusé (le jury n'accepte pas l'autorisation), tu as un second chemin : le membre du jury écrit sa question dans le champ texte, ou tu joues un vocal de `demo_fr/` sur l'ordinateur.

---

## 2. Pour la production : l'API WhatsApp Cloud

C'est ce que Meta documentation appelle la **Cloud API**. Voici la liste exacte de ce qu'il faut, vérifiée aujourd'hui.

### Ce que tu dois avoir

| # | Élément | Précision |
|---|---|---|
| 1 | **Compte développeur Meta** | Un compte Facebook ou Meta managed. C'est gratuit. |
| 2 | **Portfolio professionnel Meta** | Porte l'application. Au nom légal de l'organisation, avec adresse, site web, e-mail professionnel. |
| 3 | **Compte WhatsApp Business (WABA)** | Créé dans le portfolio. |
| 4 | **Un numéro dédié** | Un numéro que tu possèdes, qui reçoit un SMS ou un appel vocal. **Il ne doit pas être actif sur l'application WhatsApp normale** — sauf si tu utilises la « coexistence », qui permet de garder l'application et l'API en parallèle. Un numéro 555 (numéro de test Meta) ne peut pas recevoir de code. |
| 5 | **PIN de vérification en deux étapes** | 6 chiffres, à définir et à conserver. |
| 6 | **Nom d'affichage** | Le nom que les gens voient. Soumis à relecture par Meta. |
| 7 | **Un moyen de paiement** | Carte sur le compte de facturation. |
| 8 | **Gabarits de messages** | Obligatoires pour-initier la conversation. Modèles approuvés par Meta. |
| 9 | **Un serveur web HTTPS public** | Pour le webhook : certificat SSL valide, réponse HTTP 200 immédiate, vérification de signature. |
| 10 | **Jeton d'accès permanent** | Un jeton d'utilisateur système, pas le jeton temporaire de test. |

### Les délais annoncés par Meta

| Étape | Délai publié |
|---|---|
| Inscription + enregistrement du numéro | Une seule séance (code par SMS, ~2 min entre deux tentatives) |
| Libérer un numéro de l'application WhatsApp | Jusqu'à 3 minutes après suppression du compte |
| Relecture du nom d'affichage | **Aucun délai fixe** — c'est là que ça bloque |
| Vérification d'entreprise (auto-service) | **Aucun délai publié** |
| Vérification d'entreprise (via un partenaire) | ~5 minutes en moyenne, parfois plusieurs heures |
| Validation d'un gabarit | Jusqu'à 24 h |
| Limite de messages portée à 2 000 | Dans les 6 h une fois le critère atteint |
| Badge de compte officiel | Pas de délai, décision notifiée, 30 jours avant de réessayer |

**Conclusion honnête : l'approbation du nom d'affichage et la vérification d'entreprise se comptent en jours, pas en heures.** Une intégration complète est un projet de **2 à 4 semaines**, pas un projet de nuit.

### Ce que ça coûte

- L'accès à la Cloud API est **gratuit** (application, numéro de test, clé d'API).
- Les **1 000 premiers messages de service** par mois et par numéro sont gratuits depuis le 1er octobre 2026.
- Au-delà : facturation par message délivré, selon la catégorie et le pays du destinataire.
- Les réponses dans la fenêtre de service (24 h après un message du client) sont moins chères que les campagnes.
- Si tu passes par un prestataire (BSP) : ~10 $ par numéro et par mois, sans commission.

### Les quotas

| Niveau | Clients uniques / 24 h | Comment on y arrive |
|---|---|---|
| Initial | 250 | Tout nouveau portfolio |
| Niveau 1 | 2 000 | Vérification d'entreprise, ou 2 000 livraisons de qualité en 30 jours |
| Niveau 2 | 10 000 | Automatique, si la qualité est bonne |
| Niveau 3 | 100 000 | Idem |
| Niveau 4 | Illimité | Idem |

Pour une démonstration, 250 suffisent largement.

### Le plan de branchement, quand tu seras prêt

Le code est déjà à moitié fait. Il manque :

1. **Un endpoint webhook** dans ton serveur :
   `GET /webhook` → retourne `200` avec le token de vérification pour valider le domaine.
   `POST /webhook` → reçoit le JSON du message, qui contient l'identifiant du média ; on le télécharge via l'API Graph, on le transcrit, on répond.

2. **L'envoi de la réponse** : `POST https://graph.facebook.com/v27.0/<PHONE_NUMBER_ID>/messages` avec un message de type `audio` (le fichier WAV) — WhatsApp accepte le WAV, donc notre sortie de synthèse vocale passe **directement**, sans conversion.

3. **La vérification de signature** : Meta signe les requêtes avec `X-Hub-Signature-256`. Il faut calculer le HMAC-SHA256 du corps brut avec le secret de l'application et le comparer. **Sans ça, n'importe qui peut injecter de faux messages dans ton service.**

4. **Le gabarit de relance** : si plus de 24 h passent après le message du client, tu ne peux plus répondre librement — il faut un gabarit approuvé par Meta.

### Une alternative à considérer

Si le numéro dédié pose problème, il existe des prestataires qui fournissent un numéro WhatsApp déjà configuré (un BSP). Tu branches leur API, tu as un numéro en quelques minutes, et tu paies ~10 $/mois. Pour un hackathon ou un pilote, c'est souvent plus rapide. Le contrepartie : tes messages transitent par le prestataire.

---

## 3. Ce que tu dis au jury

**Si tu montres le pont local :**

> « Voici le service. L'interface reproduit WhatsApp parce que c'est là que nos utilisateurs sont. Nous avons implémenté le cœur : la question vocale en mooré, la compréhension, et la réponse vocale avec les pièces à préparer. Le branchement sur l'API WhatsApp Cloud demande une approbation de numéro par Meta, qui prend plusieurs jours — c'est la première étape du plan après le hackathon. »

**Si le jury demande pourquoi WhatsApp :**

> « Parce que c'est l'outil que les gens ont déjà. On ne demande pas d'installer une application. Et les messages vocaux se réécoutent et se transfèrent : un parent peut envoyer sa question à un proche, ou la faire écouter au guichetier. »

**Si le jury demande pourquoi le mooré :**

> « Le mooré est parlé par plus de dix millions de personnes ici, mais les services publics sont en ligne en français. Quelqu'un qui lit mal le français perd de l'argent en se déplaçant pour rien. Nous avons construit le prototype en français d'abord, pour pouvoir le tester nous-mêmes, et nous l'étendons au mooré avec les modèles de BurkimbIA, entraînés sur un corpus de 131 heures de mooré. »

---

## 4. L'état chiffré du projet

| Élément | État |
|---|---|
| Transcription (français) | ✅ locale, 2,2 s |
| Transcription (mooré) | ✅ locale 2,7 s / API 8,9 s |
| Synthèse vocale (français) | ✅ locale, 2,1 s |
| Synthèse vocale (mooré) | ✅ locale 3,6 s / API (plateforme) |
| Reconnaissance de la démarche | ✅ **5 questions sur 5, 0 erreur** |
| Routage automatique de la langue | ✅ sans configuration |
| Contenu métier sourcé | ✅ service-public.gov.bf + DGMEC |
| Interface type WhatsApp | ✅ validée dans le navigateur |
| Accès depuis un téléphone | ✅ sur le réseau local |
| API WhatsApp Cloud | ❌ en attente des approbations Meta |
| Test terrain avec de vraies voix | ⚠️ 1 vocal sur 13 |
| Validation du mooré par un locuteur | ⚠️ à faire |
