# Murloc Voice — Windows

Projet actif : %USERPROFILE%\projects\MurlocVoice. Python 3.12, uv, Whisper.cpp 1.9.6 CPU x64, Piper SIWIS français. Pas de LLM local, ni de clé API supplémentaire. Les CLI Claude Code, Codex et Antigravity utilisent leurs comptes habituels.

## Installation
PowerShell 7 : .\install.ps1 -Startup -Launch. Reprise des téléchargements .part, tailles vérifiées, dépendances épinglées. Relancer en cas de coupure. start.cmd lance une instance minimisée ; install-startup.ps1 installe le raccourci de connexion. Micro ON/OFF et Quitter dans la fenêtre. Le modèle Turbo (574041195 octets) a fini de télécharger le 19 décembre 2026.

## Commandes
- Hey Murloc + demande : envoi automatique après 600 ms de silence et transcription. Plus de confirmation générale.
- Fin Murloc : marqueur retiré du texte ; nécessite encore la segmentation et la transcription, pas un mot de fin phonétique temps réel.
- Hey Murloc, mode dictée : accumule des segments avec pauses ; fin Murloc envoie ; annule/en veille ou 60 s d'inactivité abandonnent le texte.
- Hey Murloc seul : attend la demande sans parler par-dessus l'utilisateur. Reprise du dernier chat pendant 5 min, sinon Claude Sonnet neuf. Reprends la conversation force le dernier ID ; nouvelle conversation force un chat neuf.
- Demande à Claude Opus en effort max de ..., demande à ChatGPT en effort max de ..., demande à Google modèle gemini-4-neon-high en effort high de ... : sélection explicite, nouveau chat. Sans prompt, attend la demande. Codex max -> xhigh. Modèles selon disponibilité.
- Quelle IA utiliser, quotas, usage de Claude/ChatGPT/Gemini : statuts sans prompt. Claude quota inconnu ; Codex app-server account/rateLimits/read ; AGY usage. Choix automatique Claude -> Codex -> AGY, sauf reprise récente ; bascule si quota connu sous 10 % court ou 5 % semaine. Choix explicite prioritaire. Aucun renvoi automatique après erreur.
- Parle plus fort / parle moins fort : gain logiciel +/-25 points, initialement 75 %, borné à 0–100 %. Large V3 Turbo seul pour le réveil et les demandes ; Base non utilisé par le service. Les anciens noms de modes affichent le mode unique.

## Audio
Entrées WASAPI mono 16 kHz, RMS adaptatif, meilleur rapport signal/bruit, un micro propriétaire. Rescan toutes les 45 s au repos. Capture écartée pendant traitement/synthèse. Turbo détecte le mot de réveil (variantes Murlock, Mur loc, Merloc, Mureloc, Murlok) et transcrit dans la même passe. Segments de 45 s max. Pas d'enregistrement permanent. Piper génère un WAV temporaire, SAPI en secours.
Réponse sur sortie WASAPI correspondant au micro : Realtek -> Realtek, Jabra -> Jabra, téléphone -> même appareil si Windows expose entrée ET sortie. Appariement par nom, sans changer la sortie système. Si ambigu/inconnu, affichage uniquement. Commandes tapées : sortie par défaut. Override audio-routes.json (ignoré) : {"Jabra Evolve":"Headset (Jabra Evolve 75 SE)"}. Inventaire : .venv\Scripts\python.exe -m sounddevice.

## Performance
Whisper localhost, 4 threads Base / 6 Turbo, AboveNormal. XMRig reste Idle et n'a pas été arrêté. Contexte audio adapté à la longueur + marge 2 s, best_of=1, Turbo préchargé après ouverture du micro. Mesures sur une phrase synthétique de ~3,7 s, minage actif : avant optimisation Base 10 s et Turbo 68,47 s chargement inclus ; après optimisation Base chargement 2,78 s puis transcription 0,88 s ; Turbo chargement 21,27 s puis transcription 9,03 s. Mesures ponctuelles, non garanties. Le mode rapide a été supprimé à la demande de l'utilisateur. Minage suspendu pour les essais suivants : Turbo 8,48 s puis 4,7–5,62 s lors de mesures ponctuelles sur phrases synthétiques. Ne pas comparer ces mesures comme un benchmark contrôlé. Claude utilise stream-json et les textes visibles sont lus par phrases au fil de la génération ; Piper préchargé produit son premier segment synthétique en environ 0,2 s. Codex et AGY restent en réponse complète. Le temps de réponse de Claude dépend de la connexion, du modèle et des outils utilisés. Le journal enregistre les durées STT, premier texte Claude et premier audio sans transcrire les demandes.

## Sécurité
Envoi automatique en mode YOLO demandé : toute personne à portée du micro peut déclencher une IA si Windows est déverrouillé. Pas d'authentification du locuteur. Le prompt demande à la CLI une confirmation spécifique pour opérations destructives, irréversibles ou transfert privé ; ce n'est pas un contrôle technique. Nouveau lancement YOLO refusé si verrouillé. Réponse à une tâche déjà lancée possible selon audio Windows. Capot fermé sur secteur : verrouillé et éveillé ; batterie : hibernation. Ne pas contourner ces protections.

## Validation
19 décembre 2026 : imports, compilation, tests unitaires routeur/marqueur/appairage, syntaxe install.ps1, Piper WAV français, reconnaissance Base et Turbo, capture Realtek 9600 octets sans overflow, ouverture silencieuse sortie Realtek : OK. Casque Jabra et téléphone testés par simulation de noms seulement (non exposés en WASAPI au moment du test). Tests physiques, session verrouillée, CLI distante et reprise native non validés. Installation vierge non rejouée. Tests : .venv\Scripts\python.exe -m unittest -v test_voice ; .venv\Scripts\python.exe smoke_local.py (ne consomme aucun quota). voice.log local contient diagnostics de démarrage, non versionné. Modèles, binaires, venv, workspace, last.json et configurations privées exclus de Git.

### Correctif déclenchement
Le filtre Base accepte les variantes phonétiques en début de phrase ; Turbo confirme toujours le réveil et transcrit la demande, y compris sans marqueur de fin. Silence de segmentation : 800 ms. Le journal indique les étapes de détection sans enregistrer le contenu des paroles. Six tests unitaires, dont la phrase sans Fin Murloc, validés.

### Correctif après essai réel
Le filtre Base rejetait les tentatives avant Turbo. Il est supprimé du service : Turbo seul traite chaque segment localement et exige toujours un mot de réveil en début de phrase. Pré-enregistrement circulaire en RAM de 1 s, seuil RMS plus sensible, conservation des blocs en attente jusqu’à 12 s. Aucun texte n’est envoyé au CLI sans activation. Ce changement augmente la charge CPU si la pièce est bruyante. Aucun fichier audio conservé.

### Capture continue silencieuse
Le micro alimente un tampon circulaire RAM de 600 secondes par périphérique, y compris pendant une réponse. Le bouton Micro OFF vide le tampon. La segmentation audio et la reconnaissance Turbo ont des threads distincts : la capture ne s’arrête pas pendant une transcription. Aucun fichier audio persistant. Le réveil seul ne produit aucun son. Les segments de parole sont analysés localement pour détecter le mot de réveil ; rien n’est transmis à une IA distante avant activation. La parole captée pendant la lecture de la réponse n’est pas soumise au modèle, pour éviter l’auto-déclenchement. La file de reconnaissance est bornée et peut écarter des segments anciens si le calcul est durablement saturé. Un rescan périodique des périphériques peut brièvement interrompre la capture.

### Dictée imparfaite et modèle complet
Le pré-prompt commun aux trois CLI précise que la demande vocale est une transcription locale potentiellement imparfaite. Corriger les erreurs évidentes selon le contexte, demander une clarification si une ambiguïté importante subsiste ; aucune autorisation extrapolée. Les messages saisis au clavier n’utilisent pas ce préfixe. Le modèle Large V3 Q5 complet est sélectionné lorsqu’un fichier final vérifié est disponible ; sinon Turbo reste utilisé. Expérimentation KWS français Sherpa-ONNX locale dans kws.py, non activée automatiquement : tests synthétiques positifs pour « Bonjour ordinateur », insuffisants pour « Murloc » seul. Le tampon circulaire de dix minutes reste en RAM, aucun historique audio disque, et aucun envoi de ce tampon aux CLI.

### Réveil dédié Bonjour ordinateur
Sherpa-ONNX KWS français, une seule phrase configurée : « Bonjour ordinateur ». Traitement des blocs de 100 ms en continu sur un thread CPU ; Whisper n’intervient qu’après activation. Les timestamps du KWS et un historique court préservent la phrase suivante. Le réveil reste silencieux ; aucune phrase n’est envoyée avant activation. Le tampon audio RAM de 10 minutes est maintenu. Tests voix synthétique et tests unitaires ; validation de la voix réelle nécessaire.

### Réduction de latence et sensibilité
Retour à Large V3 Turbo pour les demandes (le modèle complet reste installé), contexte audio plus court, silence de fin 600 ms, une seule transcription de la demande après le mot de réveil. Sherpa-ONNX : variantes proches de « Bonjour ordinateur », seuil 0,14 et score 2,0 ; le mot seul n’est pas un déclencheur. Répéter le réveil avant envoi invalide les segments précédents. Les mesures de contexte sur V3 donnaient 4,89 s au lieu de 11,48 s pour un extrait de 1,5 s, mais les conditions n’étaient pas parfaitement contrôlées. Validation réelle de la sensibilité encore nécessaire.

### Fin de parole robuste
Le niveau RMS seul pouvait garder la capture active 30 secondes dans le bruit ambiant, notamment après augmentation du gain Windows. WebRTC VAD (mode 3) remplace le seuil RMS pour distinguer la parole du bruit et clôturer après 700 ms sans parole. Le KWS continue à recevoir tous les blocs audio tant que le service n’est pas occupé, sans filtre VAD préalable. Transcription unique du segment depuis le réveil, puis retrait de la formule. Capture RAM 10 min indépendante ; aucun envoi de cet historique. Limite de sécurité de 30 s par segment maintenue. Aucun signal sonore de réveil. Validation sur voix réelle à confirmer.

### Détection de secours
Mesure réelle Realtek : 56 blocs classés parole sur 60 et aucun réveil Sherpa, sans saturation. Un Whisper Base local à deux threads vérifie désormais en parallèle les fenêtres de parole de 3,2 s uniquement pour la formule explicite « Bonjour ordinateur ». Il ne transcrit pas les demandes envoyées : Turbo doit confirmer la formule dans le segment du secours et retire tout ce qui la précède. Sherpa reste le chemin principal. Aucun son ni texte n’est transmis à distance avant le réveil. Charge CPU supplémentaire et faux négatifs possibles ; voix réelle à valider.

### États et troisième détecteur de réveil
L’interface affiche la capture, la transcription, la réflexion distante et la lecture vocale séparément. Vosk français léger (vosk-model-small-fr-0.22) est optionnel : reconnaissance continue locale avec grammaire limitée à « Bonjour ordinateur », variante avec article et [unk]. Une détection Vosk passe par la même validation Turbo que le secours Base. Installer via uv pip install vosk==0.3.45 et décompresser https://alphacephei.com/vosk/models/vosk-model-small-fr-0.22.zip dans models/. Pas de modèle Vosk chargé si absent. Aucun texte de veille transmis aux CLI. La charge CPU et la fiabilité des trois voies sur voix réelle restent à mesurer.

Test synthétique Vosk : deux phrases contenant le réveil reconnues, deux témoins non déclenchés. 0,438 s de CPU cumulé pour 2,71 s audio, soit environ 2 % des 8 processeurs logiques à débit réel pour cette mesure isolée. Avec Vosk, le secours Base est espacé de 3 s. Les erreurs Vosk désactivent cette voie sans interrompre les autres. Le gain total et les faux déclenchements en environnement réel ne sont pas encore mesurés.

### Essai Large V3 complet
Le modèle de transcription est désormais Large V3 Q5 complet, 6 threads CPU, contexte audio court conservé. Les trois détecteurs de réveil et le VAD ne changent pas. Le modèle Turbo reste disponible sur disque pour comparaison. Ne pas lancer deux transcriptions lourdes simultanément sur les quatre cœurs physiques sans benchmark : la contention peut augmenter la latence.

### Fin de parole adaptative
Le VAD est complété après réveil par un seuil de niveau relatif au 20e percentile des dix dernières secondes, plafonné pour ne pas écarter systématiquement les voix faibles. Les détecteurs de réveil reçoivent toujours le signal brut. Une seule demande est transcrite à la fois ; le tampon continue pendant la transcription mais les segments parasites ne sont pas mis en file. Sans demande après le réveil, retour en veille après 12–15 s. Le comportement en environnement réel reste à valider.

### Interrompre la lecture
Dire « Bonjour ordinateur » pendant la réponse arrête la lecture et vide les phrases en attente ; Sherpa et Vosk restent actifs durant la lecture, sans lancer Base en parallèle. Le lecteur vérifie l’annulation par blocs de 50 ms, hors temps de détection et latence du périphérique. La demande suivante est capturée immédiatement ; si le CLI précédent travaille encore, elle attend sa fin, sans annuler une opération potentiellement en cours. Aucun signal vocal de réveil. Pas d’annulation d’écho acoustique : risque de faux réveil si les haut-parleurs prononcent le mot-clé. Test unitaire du signal d’arrêt, validation physique à réaliser.

### Commandes de réveil et arrêt
Large V3 complet utilise maintenant huit threads. « Bonjour ordinateur » déclenche uniquement en veille ; il est ignoré pendant une réponse. « Stop ordinateur » arrête la lecture, invalide les segments audio et les événements de la demande, et demande la terminaison du processus CLI et de ses descendants Windows. Sherpa et Vosk restent actifs durant le calcul distant et la lecture. Les opérations déjà réalisées ne sont pas annulées rétroactivement. Le contrôle de fin de parole adaptatif reste actif.

### Surveillance multi-micro
Chaque entrée WASAPI disponible (hors mixage stéréo) dispose de ses propres flux Sherpa et Vosk. Ils reçoivent les blocs pendant le calcul distant, la transcription et la lecture. Les transitions de la demande ne réinitialisent plus ces décodeurs. « Bonjour ordinateur » reste sans effet lorsqu’une demande est occupée ; « Stop ordinateur » peut agir depuis tout micro actif. Le secours Base reste réservé à la veille. Le rescan des périphériques peut brièvement interrompre les flux ; un micro débranché ne peut pas être écouté.

Benchmark Large V3 Q5, 2 extraits synthétiques identiques de 1,51 et 4,14 s : 4 threads 20,83 s cumulés ; 6 threads 17,48 s ; 8 threads 15,22 s. Huit threads conservés, meilleur résultat observé, sous charge ambiante non contrôlée. Les trois configurations ont donné les mêmes transcriptions sur ces extraits.
