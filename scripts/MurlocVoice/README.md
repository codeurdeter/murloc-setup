# Murloc Voice — Windows

État actuel : 19 décembre 2026. Assistant vocal local pour Windows, installé dans
%USERPROFILE%\projects\MurlocVoice. Cette copie contient les sources reproductibles,
pas les comptes, historiques, modèles binaires ni enregistrements.

## Installation et mise à jour

1. Installer uv, PowerShell 7 et les trois CLI Claude Code, Codex et Antigravity (agy).
   Se connecter séparément à chaque CLI avec son compte habituel. Aucun nouveau
   jeton API n'est nécessaire.
2. Copier ce dossier dans %USERPROFILE%\projects\MurlocVoice.
3. Depuis ce dossier : .\install.ps1 -Startup -Launch.
   Le script installe Python 3.12, les dépendances épinglées, whisper.cpp CPU x64
   v1.9.6, les modèles Base, Large V3, Turbo (comparaison), Sherpa, Vosk et Tom.
   Les téléchargements interrompus sont conservés en .part et repris.
   Les tailles attendues sont vérifiées ; relancer après une erreur réseau.
4. start.cmd lance l'instance minimisée ; install-startup.ps1 crée le raccourci de
   connexion. Quitter dans la fenêtre arrête l'assistant ; fermer la fenêtre la minimise.
   Pour une mise à jour, quitter l'instance après la fin des tâches, puis relancer.
   Micro ON/OFF désactive la capture et vide le tampon.

## Utilisation

- **Bonjour ordinateur, raconte-moi une blague.** Réveil silencieux, envoi automatique
  après la fin de parole, sans confirmation générale.
- Bonjour ordinateur seul : écoute la demande suivante sans réponse vocale de réveil.
- Stop ordinateur : interrompt la voix, annule la demande et les événements associés,
  remet en veille. Détecté également pendant la transcription et le travail de l'IA.
  Les opérations déjà réalisées ne sont pas annulées rétroactivement ; une transcription
  locale en cours peut terminer son calcul, mais son résultat doit être écarté.
- Bonjour ordinateur pendant une réponse : ignoré, ne coupe rien.
- Demande à Claude Opus en effort max de ... ; demande à ChatGPT en effort max de ... ;
  demande à Google modèle gemini-... en effort high de ... : sélection locale, sans
  passer par un LLM routeur. Claude max 2 est normalisé en max, Codex max en xhigh.
  Le modèle/effort exact doit être accepté par la CLI installée.
- Sélection sans demande : conserve le choix pour la prochaine phrase.
- Nouvelle conversation : Claude Sonnet neuf. Reprends la conversation : dernier ID
  natif enregistré. Une demande normale reprend la dernière session si elle a moins
  de cinq minutes, sinon démarre une session Sonnet neuve.
- Quels sont mes quotas ? / Combien de quota il reste à Claude ? / Quelle IA ? :
  lecture locale des quotas, toutes les IA ou une seule. Le bouton Quotas fait pareil.
- Parle plus fort / parle moins fort : volume de la synthèse +/-25 points, borné 0–100.
- Mode dictée : accumulation de segments jusqu'à Fin Murloc, annule/en veille ou
  expiration. Fin Murloc est retiré du texte : il nécessite encore segmentation et
  transcription, ce n'est pas un déclencheur phonétique instantané. Le mode normal
  ne nécessite aucun marqueur de fin.
- Les états affichés distinguent veille, écoute active, transcription, réflexion,
  lecture des quotas et réponse vocale.

## Architecture audio

- Toutes les entrées WASAPI disponibles (hors mixage stéréo) sont ouvertes. Chaque
  entrée a son tampon circulaire de dix minutes en RAM et ses propres flux KWS.
  Le tampon ne constitue pas un historique envoyé aux IA. Aucun audio persistant.
- Sherpa-ONNX français quantifié (environ 3,3 M paramètres, un thread) et Vosk français
  à grammaire restreinte écoutent les deux mots-clés. Whisper Base Q5 (deux threads)
  sert de secours en veille, toutes les trois secondes au plus si de la parole est
  détectée. Les demandes ne sont jamais transcrites avec Base.
- Les deux détecteurs légers restent actifs pendant la réflexion et la synthèse ;
  seul Stop ordinateur interrompt. Les transitions ne réinitialisent pas
  systématiquement les flux de détection. Le rescan WASAPI peut brièvement suspendre
  les flux ; la détection d'un périphérique ajouté peut être retardée.
- Après réveil, capture sur le microphone gagnant. WebRTC VAD mode 3 et niveau
  adaptatif au bruit de fond : fin après environ 700 ms sans parole, limite de 30 s
  par segment. Réveil seul : retour en veille après 12–15 s sans demande ; dictée
  et sélection explicite ont une fenêtre de 60 s. Une seule transcription à la fois.
- Vosk transmet lorsque disponible le timestamp du début de la formule (marge
  conservatrice 350 ms), plutôt qu'un pré-roll arbitraire de 3,5 s. Le secours
  exige que Large V3 retrouve la formule pour écarter les mots précédents.
- Whisper Large V3 Q5 complet : serveur local préchargé, huit threads, contexte
  encodeur proportionnel à l'audio, best_of=1, CPU. Turbo est conservé sur disque,
  pas de mode rapide accessible. Le texte de la demande est accompagné d'un
  pré-prompt signalant la dictée locale et ses erreurs possibles. Il demande de
  reconstruire la demande la plus plausible même en cas de doute, plutôt que
  demander systématiquement une précision. Une hypothèse ne vaut pas autorisation
  pour une action risquée.
- Piper Tom français masculin, modèle préchargé et première synthèse silencieuse
  au démarrage. Claude stream-json : lecture des phrases/clause initiale dès
  disponibilité, pas de répétition volontaire du résultat final. Codex/AGY :
  lecture du résultat complet. Arrêt de la lecture par blocs d'environ 50 ms
  après détection du mot-clé.
- Appairage sortie WASAPI par nom : Realtek vers haut-parleurs Realtek, Jabra vers
  Jabra, téléphone/USB vers périphérique correspondant si entrée ET sortie sont
  exposées par Windows. En cas d'ambiguïté, texte seulement, pas de fuite vers
  une sortie arbitraire. Clavier : sortie Windows par défaut. Override local
  audio-routes.json, par exemple {"Jabra Evolve":"Headset (Jabra Evolve 75 SE)"}.
  Aucun changement de sortie Windows globale. Niveau micro Realtek réglé à 100 %
  sur Murloc (30 dB) ; ce réglage système n'est pas imposé par l'installateur.

## Quotas et routeur

Chaque compte est indépendant. Aucune lecture des jetons OAuth par Murloc Voice.

- Claude : commande native claude -p /usage --output-format json
  --no-session-persistence. Parse Current session / Current week (all models),
  convertit pourcentage utilisé en pourcentage restant. Test du 19 décembre :
  35 % court, 12 % semaine lors de la dernière lecture ; résultat local, zéro jeton d'inférence.
- Codex : account/rateLimits/read via app-server JSON-RPC, bucket codex si présent ;
  401 / token_revoked donne « reconnexion nécessaire ». Reconnecter avec codex login si nécessaire. Après le premier 401 observé, la lecture réelle a réussi : 80 % court, 20 % semaine.
- AGY : agy usage, bucket Gemini Models uniquement. Fenêtre désactivée distincte
  de 0 %. Au test : courte désactivée, semaine 0 %. Le bucket Claude and GPT models
  d'AGY n'est pas le quota des CLI Claude Code/Codex indépendantes.
- Rafraîchissement parallèle en arrière-plan environ toutes les trois minutes en
  veille ; cache mémoire utilisable dix minutes. Consultation explicite force la
  lecture fraîche. Pas de requête quota bloquante sur le chemin d'envoi normal.
- Auto : fournisseur de la conversation récente ou Claude Sonnet par défaut ;
  si quota court <10 %, semaine <5 % ou authentification révoquée connue, essayer
  Claude/Codex/AGY restants. Une bascule commence une nouvelle session. Un quota
  inconnu n'est pas interprété comme 0 % ; une sélection explicite reste prioritaire.
  Si tous les fournisseurs sont connus comme indisponibles, erreur locale.
  Pas de relance automatique d'une demande échouée pour éviter de répéter des actions.
  Les valeurs peuvent devenir périmées entre deux actualisations.

## Performances et limites

i5-8365U, 4 cœurs physiques, 8 processeurs logiques ; Intel UHD 620.
Benchmark Large V3 Q5 sur deux extraits synthétiques identiques (1,51 s et 4,14 s) :
4 threads 20,83 s cumulés ; 6 threads 17,48 s ; 8 threads 15,22 s.
Huit threads conservés (~27 % de temps en moins vs quatre), mêmes transcriptions
sur ces extraits, charge de fond non contrôlée. Dernier essai réel précédent :
5,4 s d'audio -> 10 s de STT, 7,59 s jusqu'au premier texte Claude et 0,51 s
jusqu'au premier son TTS. La latence varie fortement selon la charge et la demande.
Le cache quota, la réduction du pré-roll et le démarrage anticipé du TTS réduisent
du travail inutile ; le gain de bout en bout n'est pas encore mesuré.
Ne pas lancer quatre instances de Whisper sur les quatre cœurs : contention et
perte de contexte possibles. Pistes à benchmarker séparément : moteur INT8/OpenVINO
ou Vulkan compatible Intel UHD 620 ; transcription progressive sur frontières
de parole. Pas d'accélération GPU validée ; voir la transcription anticipée ci-dessous.
L'annulation d'écho ne supprime pas tous les sons du système ; validation physique nécessaire. Si bruit constant, le VAD peut encore se tromper.

## Sécurité, état et validation

L'utilisateur demande l'envoi automatique en mode YOLO. N'importe quelle voix à
portée peut activer l'assistant : aucune authentification du locuteur. Le pré-prompt
demande une confirmation pour actions destructives/irréversibles ou transfert privé ;
ce n'est pas un contrôle technique. Nouveau lancement YOLO refusé si Windows est
verrouillé ; une réponse déjà lancée peut être audible, selon la session/audio.
Les tâches externes déjà lancées ou opérations effectuées ne sont pas toutes
annulables par la terminaison du CLI. Stop ordinateur tue le processus CLI suivi
et tente de terminer ses descendants Windows ; aucun autre processus arbitraire.
Aucun audio n'est envoyé aux CLI : seulement la demande transcrite après réveil.

Validation : tests unitaires routeur, quotas, appairage, marqueurs, stop, VAD,
stream Claude, pré-prompt et première clause ; compilation Python et syntaxe
PowerShell. Synthèse Tom locale vérifiée. Plusieurs demandes Claude réelles
ont réussi avant la dernière mise à jour. L'utilisateur a confirmé que la triple
détection fonctionne bien. Le routage casque/téléphone, réponse verrouillée,
reprise distante Codex/AGY, dictée longue et interruption de tous les CLI restent
à confirmer en utilisation réelle. Installation vierge non rejouée.
Dernière lecture réelle : Claude 35 % / 12 %, Codex 80 % / 20 %, Gemini AGY court désactivé / semaine 0 %. Quotas variables ; ces valeurs ne sont pas des constantes.

Tests : .venv\Scripts\python.exe -m unittest -v test_voice (18 tests). Le diagnostic smoke_local.py effectue des transcriptions synthétiques sans IA distante.
Journal voice.log : étapes, timings, erreurs et périphériques, pas de dictée brute.
La fenêtre peut afficher les échanges ; last.json stocke le dernier ID natif et la
date. Modèles, binaires, environnement Python, workspace, last.json, journaux et
audio-routes.json sont exclus du dépôt. Ne pas versionner de données privées.

### Microphones en écoute
La fenêtre liste chaque microphone transmettant réellement des blocs audio. Actualisation toutes les 500 ms ; une entrée silencieuse reste listée si ses blocs arrivent, tandis qu’une entrée sans bloc depuis plus de deux secondes disparaît. La liste reste visible durant la transcription, la réflexion et la lecture. Micro OFF affiche « Microphones coupés ». Les périphériques nouvellement branchés apparaissent après le rescan WASAPI existant (en veille, toutes les 45 s au plus lorsque les conditions le permettent).

## Optimisations de latence : transcription anticipée, processus persistants et AEC

- Transcription Large V3 adaptative : premier calcul dès deux secondes de son
  capturé et 1,2 seconde de parole après le réveil, sans attendre une pause.
  Le micro continue à enregistrer pendant le calcul. Un seul calcul partiel
  en vol ; dès qu'il finit, la prochaine fenêtre s'adapte au ratio mesuré
  de temps de calcul sur durée audio, avec 2 à 6 s de nouveau son (moins
  lors d'une pause). Deux secondes de recouvrement lors des coupures sans
  pause ; fusion uniquement sur un raccord lexical unique d'au moins deux
  mots, sinon transcription du clip intégral conservé. Si la dernière
  transcription couvre déjà la demande, réutilisation sans second calcul.
  Aucun texte partiel envoyé à l'IA. CPU Large V3 à huit threads, pas de
  multiplication d'instances. Le gain réel reste à mesurer en conditions
  d'utilisation ; une mauvaise fusion peut nécessiter un recalcul.
- Claude : processus natif persistant en stream-json pour la même session,
  modèle et effort ; fermeture après cinq minutes d'inactivité, changement de
  session/modèle ou erreur. Test distant réel sur deux demandes courtes :
  5,55 s puis 4,62 s, même ID et même processus. Codex et AGY gardent leur
  lancement par demande. Stop ordinateur conserve l'annulation du processus ;
  aucun renvoi automatique après erreur.
- Annulation d'écho : pywebrtc-audio 0.2.0, référence PCM de la propre sortie
  vocale, alignement estimé par les horodatages audio, filtre par micro.
  Le tampon brut de dix minutes reste indépendant. Désactiver au démarrage
  avec MURLOC_AEC=0 si le signal réel est dégradé. Test synthétique de
  suppression d'écho réussi ; pas encore de mesure acoustique sur le PC.
- GPU : test annule sur demande. OpenVINO et Vulkan reconnaissaient Intel UHD 620, mais aucun gain de transcription valide. Large V3 Q5 reste sur CPU, huit threads. Aucun changement de routeur intelligent.

### Correctif du blocage IA
Le protocole Claude persistant a réussi deux tests isolés, mais deux demandes réelles sont restées sans réponse visible (dont une pendant plus de six minutes). Retour au processus Claude ponctuel avec stream-json et reprise native par ID, sans relance automatique. Délai de démarrage silencieux limité à 60 s pour Claude ; le délai normal des tâches longues reste inchangé après réception d’événements. Le fournisseur choisi, le PID Claude et le délai du premier événement sont journalisés sans contenu des demandes. Le statut affiche le fournisseur et le temps écoulé ; bouton Stop disponible. Le code persistant reste expérimental, non utilisé par défaut. Les autres optimisations audio et le CPU huit threads sont conservés.

### Instance unique Windows
Le démarrage est réservé aux sessions interactives : la session 0 (services/MCP non interactif) est refusée avant la capture. Un mutex global complète le mutex local historique pour empêcher deux instances entre sessions. Le raccourci de démarrage Windows reste le mode normal de lancement. Ne pas lancer pythonw directement depuis un service en session 0. Un doublon session 0/session 1 a été constaté et arrêté ; les deux processus Python parent/enfant et les deux serveurs Whisper Base/Large V3 d’une seule instance sont normaux.

### Retour à une transcription fiable
Le journal du dernier essai montre 7,08 + 8,36 + 11,45 s de calcul pour une demande de 4,6 s à cause du raccord adaptatif. Le mode anticipé est retiré du chemin actif ; une seule transcription Large V3 par segment complet. Les blocs de parole arrivant pendant la transcription sont conservés jusqu’à 30 s et récupérés lorsque la transcription ne donne pas de demande distante (par exemple réveil seul). Pas de renvoi après une demande distante déjà lancée. L’état indique explicitement que le réveil attend une demande. Les trois détecteurs, huit threads, AEC et voix Tom sont conservés. Les fonctions expérimentales restent disponibles pour les tests, pas en production. Validation physique à confirmer.

## Fenêtre unifiée Murloc AI / Voice

- Le raccourci de démarrage ouvre `murloc_ai.py` en session interactive. Les deux interrupteurs sont mémorisés. Voice dépend de AI. Désactiver Voice termine son processus enfant et les deux serveurs Whisper : microphones fermés, modèles et synthèse déchargés. Désactiver AI arrête aussi Voice et les moteurs gérés par cette fenêtre.
- `install-gateway.ps1` compile les clients Windows dans `~/.local/bin`. Les exécutables d’origine restent accessibles via `claude-native`, `codex-native`, `agy-native`. Lorsqu'AI est désactivé, les commandes habituelles reviennent au natif (AGY utilise le mode sans serveur partagé).
- Codex : serveur natif WebSocket sur loopback, authentification par jeton aléatoire du profil utilisateur. Le mode distant est limité au répertoire de la passerelle, car le protocole distant testé ne conserve pas correctement le répertoire courant. Les autres projets et options incompatibles restent natifs : aucun changement silencieux du dossier de travail. Le serveur utilise les permissions YOLO demandées ; ne pas exposer son port.
- Claude : passerelle locale authentifiée pour les commandes print prises en charge ; streaming stdout/stderr, processus par demande, annulation et aucun rejeu automatique. La CLI interactive reste native. Il ne s'agit pas encore d'un moteur Claude permanent mutualisé.
- AGY : serveur natif géré lorsque disponible ; une connexion CLI enregistrée est nécessaire. Le premier test retournait « not signed in ». Le dernier redémarrage confirme un serveur AGY actif, authentifié, sans tour en cours. Si la connexion expire, utiliser `agy-native login`.
- Test réel de cycle de vie : avant arrêt de Voice, environ 1 924 Mo de working set cumulé pour ses processus. Après arrêt, aucun processus audio de cette instance ; après arrêt AI, aucun processus de serveur géré. Les allocations et la RAM disponible varient. Les CLI natifs lancés indépendamment ne sont pas arrêtés.
- Les chemins absolus, jetons de connexion, préférences et journaux locaux restent hors Git.

## Français, anglais et portugais

Whisper Large V3 reconnaît automatiquement la langue de la demande, le petit modèle Base reste français pour le réveil. Pas de traduction forcée. Le préprompt demande une réponse dans la langue souhaitée et du portugais du Portugal lorsqu'il répond en portugais.
Piper : Tom (fr-FR), Ryan (en-US), Tugão (pt-PT). Sélection locale par Langid et indices grammaticaux, regroupement des phrases successives de même langue. Les emprunts techniques ne déclenchent pas systématiquement un changement de voix ; leur prononciation reste celle de la voix principale. Une seule voix est mise en cache. Les trois voix ont produit de l'audio aux tests ; la fluidité acoustique et les changements de langue au milieu d'un mot ne sont pas garantis. Pas d'appel distant ajouté pour la synthèse.
Le test expérimental `bench_streaming.py` utilise Nemotron 3.5 streaming INT8, 560 ms, depuis les modèles Sherpa-ONNX. Sur trois clips synthétiques, français et anglais plus rapides que le temps réel (2,75 s pour 3,78 s en français, 1,80 s pour 2,04 s en anglais) ; transcription portugaise trop erronée même en langue imposée. Nemotron reste hors du chemin actif. Archive et modèles téléchargés exclus de Git. Whisper multilingue a correctement reconnu l'anglais et presque correctement le portugais sur clips synthétiques, mais le benchmark anglais était perturbé par la charge CPU. Aucun gain global de latence garanti.

### Correction de latence multilingue
Le passage de Large V3 en langue auto a coïncidé avec 53,12 s de transcription pour 5,4 s de parole. Sur le même clip synthétique de 3,72 s, Base auto a détecté le français en 1,76 s et Large V3 à langue fixée a transcrit en 16,03 s. Le serveur Large V3 revient au réglage français, avec langue explicite par requête (fr/en/pt) déterminée par le modèle Base déjà chargé. Seul le texte Large V3 est utilisé. En cas d’échec de la détection Base, repli français. Les trois voix Piper restent inchangées. La latence réelle varie ; reconnaissance de la langue mixte et précision en situation réelle à confirmer.

### Choix du moteur de transcription
La fenêtre Murloc contient deux boutons radio : Whisper Large V3 et Nemotron 3.5 (streaming). Le choix est mémorisé. Si Voice est actif, le changement termine son arbre de processus, vérifie que les anciens PID ont disparu, puis lance uniquement le moteur choisi. Si Voice est désactivé, le choix ne charge rien. Les serveurs IA restent actifs lors du changement de transcription. Whisper Base, Sherpa KWS et Vosk sont les détecteurs communs ; Base reste chargé dans les deux modes pour le réveil. Nemotron INT8, 4 threads CPU, traite des préfixes audio pendant la parole puis finalise le même flux sans retranscrire le début. Les préfixes ne sont jamais envoyés à l'IA. Les modèles Nemotron sont optionnels dans l'installation reproductible (install.ps1 -Nemotron). Test réel Whisper -> Nemotron -> Whisper réussi, aucun ancien PID restant, mêmes PID Codex/AGY, 25 tests unitaires réussis. La précision vocale réelle de Nemotron, notamment en portugais, reste à valider. Le choix final de ce test est Whisper.

### Quotas : correction du cache à froid
Avant une sélection automatique, les quotas absents ou périmés sont actualisés via les CLI natifs, avec une seule actualisation partagée par le thread de fond et le routeur. Un quota inconnu ou en erreur ne vaut plus 100 %. Les seuils restent 10 % sur la fenêtre courte OU 5 % sur la semaine ; une conversation récente ne contourne pas les seuils. Une sélection explicite conserve la priorité. Si aucun fournisseur ne présente de quota connu suffisant, le routeur avertit au lieu de choisir à l’aveugle. Les décisions et résultats de lecture sont journalisés sans identifiants secrets. En cas de cache froid, une demande peut attendre la lecture des quotas ; le cache chaud évite ce coût.

### Nemotron : transcriptions vides et réveil
Un segment sans texte ne doit pas être présenté comme un nouveau réveil. Un véritable réveil seul, un échec de transcription et un réveil de secours non confirmé sont distingués. En mode Nemotron, un segment d’au moins 1,2 s sans texte exploitable peut être récupéré par Whisper Base déjà chargé. Les mots précédant un réveil de secours ne sont jamais transmis si le réveil n’est pas confirmé. Retour en veille si confirmation impossible ou après deux échecs consécutifs ; délai de nouvelle tentative réduit. La qualité du secours Base est inférieure à Large V3 et doit être vérifiée en conditions réelles.
