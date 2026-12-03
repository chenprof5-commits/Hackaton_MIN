# Faso Relais — Note de travail pour Claude

**Porteur du projet** · Alpha Yaya Ouattara, Burkina Faso  
**Contexte** · Candidature au Hackathon MIN 2026 de Simplon Burkina Faso  
**État au 26 novembre 2026** · Idée définie, premier essai vocal réalisé. La conversation ne confirme ni l’envoi de la candidature ni la constitution d’une équipe.

## 1. Ce qu’Alpha veut construire

Un parent a besoin d’une copie de l’acte de naissance de son enfant. Avant de payer le transport, il envoie un vocal WhatsApp en mooré pour demander comment s’y prendre. Faso Relais lui répond dans la même langue, vérifie qu’il a bien compris sa demande, puis explique la prochaine étape et les pièces à préparer. L’ambition est de lui éviter un aller-retour faute d’information.

Alpha souhaite une **interaction vocale dans les deux sens**. Le français est aussi envisagé, mais sa principale question technique porte sur le mooré. Il veut savoir s’il existe une API utilisable ou si son équipe peut assembler un prototype avec des modèles existants. L’idée initiale de guide Android hors connexion a évolué vers WhatsApp pour rejoindre les utilisateurs sur un outil familier. L’échange WhatsApp nécessite une connexion. Des vocaux courts, réécoutables après téléchargement, restent utiles lorsque celle-ci est intermittente.

## 2. Pourquoi ce projet a été retenu

Le hackathon porte sur l’accès de tous aux services essentiels. L’annonce cite notamment la distance, le coût du trajet, le manque d’information et la faiblesse de la connexion. Le défi retenu est **« Accès à l’information et aux services publics »**.

D’après le compte rendu officiel de son discours du 24 novembre 2026, le Premier ministre Rimtalba Jean Emmanuel Ouédraogo a demandé de simplifier les formalités, de réduire les délais et déplacements des usagers et d’intégrer la protection des données dès la conception. Il a aussi insisté sur la capacité des équipes nationales à exploiter et faire évoluer leurs solutions. Cela explique le choix d’un problème administratif précis et l’intérêt pour les acteurs burkinabè de l’IA. C’est un argument de pertinence, sans information sur le barème du jury.

Un portail officiel permet déjà de demander la copie d’un acte enregistré. Faso Relais intervient en amont, pour comprendre la démarche et préparer son dossier, puis orienter vers le bon service. Le guide peut fonctionner sans demander de nom, de numéro d’acte ou de photo de pièce d’identité. L’utilisation de WhatsApp implique néanmoins un numéro de téléphone et le traitement du vocal.

## 3. Démonstration visée pour le 3 décembre

1. Depuis son téléphone, un membre du jury ouvre la conversation WhatsApp et pose une question en mooré, dans ses propres mots.
2. Le système transcrit la demande et essaie de distinguer deux cas : **déclarer une naissance** ou **obtenir la copie d’un acte déjà enregistré**.
3. Il reformule la demande pour confirmation. En cas d’ambiguïté, il demande une précision ou propose deux choix simples.
4. Il renvoie une réponse vocale préparée à partir d’une fiche vérifiée, ainsi qu’un lien officiel lorsqu’il est pertinent. Le parent peut réécouter le message ou le transférer à un proche.

**Solution de repli envisagée** · Messages préenregistrés par un locuteur du mooré et boutons de réponse numérotés. WhatsApp prend en charge l’audio et les boutons. Ce parcours peut rester accessible à ceux dont le vocal est mal compris. Alpha préfère démontrer la reconnaissance d’une demande spontanée si les essais sont concluants.

## 4. Ce qui existe et ce qui a été testé

| Élément | Résultat ou état |
|---|---|
| BurkimbIA, plateforme Rɛɛm-doogo | La plateforme burkinabè présente des outils de transcription, de traduction et de synthèse vocale en mooré. À confirmer auprès de l’équipe : accès développeur, documentation, coût, disponibilité et traitement des enregistrements pour une intégration WhatsApp. |
| Reconnaissance vocale du prototype | Le modèle Rekin226/whisper-small-moore-v0 transcrit un court audio en texte mooré. Son auteur signale une prédominance de parole lue dans l’entraînement. |
| Synthèse vocale du prototype | Le modèle facebook/mms-tts-mos produit un signal audio à partir d’un texte en mooré. Les deux modèles indiquent une licence CC BY-NC 4.0. Les conditions d’un usage commercial ultérieur restent à examiner. |
| Essai exécuté | Le synthétiseur a prononcé « Ne y yibeoogo », une salutation du matin. Le modèle de transcription a renvoyé « ne-yɩɩbeogo. ». Les deux étapes ont fonctionné sur cet exemple synthétique. Un locuteur doit encore juger la prononciation et un test sur voix humaines doit mesurer la compréhension réelle. |
| Reconnaissance de la demande | Le carnet compare le texte transcrit à des exemples et contient une seule intention de démonstration, la salutation. Les deux intentions administratives et les formulations locales restent à ajouter et à valider. |
| WhatsApp | Le carnet accepte l’import d’un fichier audio de 30 secondes maximum. La réception automatique des vocaux et l’envoi des réponses dans une conversation WhatsApp restent à intégrer. |

**Fichier existant à transmettre avec cette note si Claude doit examiner le code** · [Faso_Relais_Moore.ipynb](https://chatgpt.com/library?file_id=libfile_22fae08584748191adcf4666822010b2&account_id=personal). Télécharger le carnet et le joindre directement à la conversation Claude.

## 5. Candidature Simplon

La participation est gratuite. L’appel annonce **20 participants**, répartis en équipes de quatre, pour le **3 décembre 2026 à Simplon Burkina Faso, Ouagadougou**. La candidature individuelle est possible. Pour une équipe déjà constituée, chaque membre remplit son formulaire. La date limite à retenir est le **27 novembre 2026**, indiquée sur l’affiche et dans l’annonce publiée. L’en-tête du formulaire mentionne 2027, en contradiction avec le calendrier de l’événement.

Le formulaire demande les coordonnées, la ville, la situation, le profil, le niveau numérique, la motivation, le défi choisi, un problème concret observé, la composition éventuelle de l’équipe, la disponibilité d’un ordinateur et les engagements du participant. Aucun dépôt de CV, de diplôme ou de prototype n’y a été relevé. [Formulaire de candidature](https://docs.google.com/forms/d/e/1FAIpQLSd6NQFiqeQNbkzxuoxMXHcFhwN0CBMZNvQuveR7PyyPBjiAjw/viewform)

### Motivation rédigée pour Alpha — 150 mots maximum

> Je souhaite participer à ce hackathon pour mettre mes compétences en développement au service d’un problème concret au Burkina Faso. J’aimerais qu’un parent qui s’exprime plus facilement en mooré puisse envoyer un message vocal sur WhatsApp et savoir quelles pièces préparer avant de se déplacer pour demander un acte de naissance.
>
> C’est l’idée que je souhaite apporter à l’équipe. Je peux contribuer à la réalisation d’un premier prototype, et je tiens aussi à écouter les personnes qui connaissent ces démarches sur le terrain. Ce qui me motive particulièrement, c’est de tester notre solution avec des usagers et de leur poser une question simple : après avoir écouté la réponse, savent-ils quoi faire ? Leurs retours nous aideront à améliorer le projet.

### Problème observé — proposition à adapter au vécu réel d’Alpha

> Une difficulté que j’ai remarquée autour de moi concerne les démarches d’état civil. Lorsqu’un parent a besoin d’une copie de l’acte de naissance de son enfant, il ne sait pas toujours à quel guichet s’adresser ni quelles pièces apporter. Pour quelqu’un qui s’exprime plus facilement en mooré, une liste rédigée en français peut être difficile à comprendre sans aide. Il arrive alors que la personne paie le transport et attende au guichet avant d’apprendre qu’il lui manque un document. Elle doit revenir un autre jour, avec de nouveaux frais. Pouvoir poser sa question dans sa langue avant de partir lui permettrait de mieux préparer sa démarche.

## 6. Test terrain et questions à trancher avec Claude

Le premier test proposé consiste à demander à **cinq locuteurs de poser chacun deux questions**, une par démarche, avec leurs propres mots. Garder ces dix vocaux à part des exemples utilisés pour régler le prototype. Compter séparément les bonnes orientations, les demandes de clarification et les mauvaises orientations. Faire aussi écouter la réponse à chaque personne et lui demander ce qu’elle ferait ensuite. Aucun résultat terrain n’est encore disponible.

Avant de préparer les réponses, une question à poser à un agent d’état civil : « Pour quelle raison les parents doivent-ils le plus souvent revenir une deuxième fois ? » Faire vérifier les consignes administratives par cet agent et les formulations en mooré par un locuteur.

**Demande à adresser à Claude**

> Je suis Alpha. Aide-moi à décider comment passer du carnet à une démonstration WhatsApp pour le 3 décembre. Compare l’accès à une API burkinabè, si son existence et ses conditions peuvent être confirmées, avec l’hébergement des deux modèles déjà testés. Propose l’architecture la plus simple pour recevoir un vocal, reconnaître l’une des deux démarches, la faire confirmer et renvoyer une réponse en mooré. Précise comment gérer un vocal ambigu et comment répartir le travail entre quatre personnes. Tiens compte des délais, du coût, de la connexion, des licences et de la confidentialité. Aide-moi surtout à décider, à partir des essais avec des locuteurs, ce que je pourrai honnêtement montrer au jury.

## Sources techniques et institutionnelles

- [Compte rendu officiel du discours d’ouverture de la 21ᵉ Semaine du numérique](https://primature.gov.bf/21%E1%B5%89-semaine-du-numerique-le-burkina-faso-reaffirme-son-ambition-de-souverainete-technologique/)
- [Portail burkinabè de l’état civil et assistance aux usagers](https://services-etatcivil.gov.bf/aide)
- [Rɛɛm-doogo, plateforme de BurkimbIA](https://platform.burkimbia.com/)
- [Fiche du modèle de transcription en mooré](https://huggingface.co/Rekin226/whisper-small-moore-v0)
- [Fiche du modèle de synthèse vocale en mooré](https://huggingface.co/facebook/mms-tts-mos)
- [Collection officielle WhatsApp Business Platform de Meta](https://www.postman.com/meta/whatsapp-business-platform/overview)
