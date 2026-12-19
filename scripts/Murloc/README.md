# Murloc Windows

Ce serveur MCP donne à un assistant distant les droits du compte Windows connecté. Il démarre à l’ouverture de session et écoute sur `127.0.0.1:8787`. Tailscale Funnel transmet les requêtes HTTPS du port 443. Aucun port entrant à ouvrir sur le routeur. Le client distant n’a pas besoin de rejoindre le réseau Tailscale.

**Toute personne qui connaît l’URL complète peut exécuter des commandes et lire les fichiers du compte.** Le chemin contient un secret aléatoire de 256 bits. Il n’y a ni OAuth ni identification individuelle. Réserver ce connecteur à un compte personnel de confiance. Ne jamais le publier dans un espace partagé. Les logiciels qui tournent sous le même compte peuvent aussi lire le secret. L’URL reste privée même si le nom DNS de la machine est public.

## Refaire l’installation sur un nouveau PC

1. Installer les prérequis sous Windows 11 x64. Utiliser le compte qui hébergera le serveur.

```powershell
winget install -e --id Microsoft.PowerShell
winget install -e --id astral-sh.uv
winget install -e --id Tailscale.Tailscale
winget install -e --id Gyan.FFmpeg --scope user
```

2. Ouvrir Tailscale, se connecter et autoriser [Funnel](https://tailscale.com/kb/1223/funnel) sur le réseau. Vérifier les droits HTTPS et Funnel de la machine. Réserver le port HTTPS 443 de Funnel et le port local 8787 à ce service. Ne pas lancer un ancien serveur comme desktop-bridge en parallèle.
3. Fermer puis rouvrir **PowerShell 7** en utilisateur normal. Depuis la racine du dépôt, lancer une première installation.

```powershell
pwsh -NoProfile -ExecutionPolicy Bypass -File .\scripts\Murloc\install.ps1
```

Le script refuse de remplacer une installation existante. Il crée `$HOME\Tools\Murloc`, limite ses permissions au compte et à SYSTEM, installe Python 3.15 et les dépendances épinglées avec uv, enregistre la tâche planifiée MurlocWindows et génère un secret local. L’accès distant reste désactivé jusqu’au démarrage manuel. Il n’y a rien à ajouter au fichier partagé `mcp.json`.

4. Ouvrir l’accès après avoir vérifié que cette session peut être contrôlée à distance. Attendre le démarrage du serveur, puis tester.

```powershell
Set-Location "$HOME\Tools\Murloc"
& '.\Start Murloc.cmd'
Start-Sleep -Seconds 20
& .\.venv\Scripts\python.exe .\check.py
```

Le test contacte l’URL HTTPS, vérifie les outils attendus et demande la liste des tâches sans afficher les résultats privés. La version actuelle fournit 28 outils. Si le test échoue, vérifier la connexion Tailscale, les autorisations Funnel, `Get-ScheduledTaskInfo MurlocWindows` et `Get-NetTCPConnection -LocalPort 8787 -State Listen`. Le serveur doit écouter uniquement sur la boucle locale. Ne pas lancer un autre service sur ce port si le serveur est arrêté.

## Connecter les applications

Dans le dossier d’installation, lancer **Copy Murloc.cmd**. Coller l’URL uniquement dans les paramètres du connecteur. Donner le nom **Murloc Windows**, sélectionner le transport HTTP Streamable si demandé et choisir **Aucune authentification**. Vider le presse-papiers après configuration.

- [ChatGPT sur le Web](https://developers.openai.com/api/docs/guides/custom-mcp-server) → Plugins → + → Ajouter un serveur MCP personnalisé, selon les permissions du compte.
- [Claude](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp) → Paramètres → Connecteurs → Ajouter un connecteur personnalisé.

Après une mise à jour, actualiser la liste des outils dans chaque client. Pour tester, demander « Utilise MurlocTools et indique quels outils vidéo sont disponibles sur Murloc Windows. »

## Utilisation

- **MurlocTools** donne les chemins des programmes disponibles. Python inclut Pillow et OpenCV. FFmpeg et ffprobe traitent les médias. PowerShell exécute les commandes courtes. Git, Node.js, Forge, LLVM-MinGW, Godot, WSL et Docker dépendent du reste de l’installation du PC. Vérifier les SDK de la cible avant compilation.
- **Screenshot** capture rapidement l’écran ou une région. **Snapshot** identifie les éléments avant Click, Type ou Shortcut. Le contrôle visuel exige une session déverrouillée et un écran actif. Fermer le capot peut désactiver la dalle. Sur ce Dell, la fermeture sur secteur laisse tourner les calculs, sur batterie elle déclenche l’hibernation. Voir les [réglages Windows](../../README.md).
- **MurlocUpload** crée un lien à usage unique pour un fichier de 2 Gio maximum. Ouvrir le lien dans le navigateur ou envoyer les octets par PUT. Le fichier arrive dans `$HOME\Downloads\Murloc` sans écrasement. **MurlocDownload** crée un lien pour un fichier local. Toute personne ayant le lien peut l’utiliser avant expiration. Durée par défaut de 15 minutes, réglable de 1 à 60 minutes. Un redémarrage invalide les liens.

### Travaux longs

Pour un rendu, un téléchargement ou une compilation qui risque de durer plus de 20 secondes, demander à l’assistant de procéder ainsi.

1. **MurlocJobStart** reçoit une commande PowerShell 7, un libellé et éventuellement un dossier de travail. Il renvoie immédiatement un `job_id`. Exemple de test dans le champ `command` : `Write-Output 'début'; Start-Sleep 40; Write-Output 'fin'`.
2. Fermer la conversation est possible. Dans une autre conversation ou application, **MurlocJobList** retrouve le libellé et l’identifiant. Vérifier cette liste avant de relancer une commande en cas de coupure.
3. **MurlocJobStatus** reçoit l’identifiant et retourne l’état, la durée, la fin des sorties standard et d’erreur et le code de sortie si disponible. Contrôler les fichiers produits avant de les partager.
4. **MurlocJobStop** demande l’arrêt de la tâche et de ses processus enfants Windows. Vérifier l’état final. Les fichiers partiels restent sur disque. Un service indépendant ou un conteneur Docker peut continuer.

Quatre tâches simultanées maximum. Le serveur conserve localement environ 50 résultats récents et les derniers 64 Kio de sortie par tâche. Les journaux sont en clair dans le dossier privé `jobs`. Éviter les secrets dans les commandes, les sorties et les libellés. Rediriger les longs journaux vers un fichier dédié si nécessaire. Une déconnexion du client laisse le travail se poursuivre. Ne pas compter sur une reprise après redémarrage, fermeture de session ou arrêt du serveur.

## Maintenance

- **Stop Murloc.cmd** désactive la tâche et coupe Funnel sur le port 443. **Start Murloc.cmd** réactive les deux.
- **Rotate Murloc.cmd** remplace le secret. En cas de fuite, arrêter d’abord le serveur, remplacer le secret, vérifier la machine, redémarrer puis recopier la nouvelle URL dans les deux applications. Un changement de nom DNS exige aussi de renouveler l’URL.
- **Mise à jour** : terminer les travaux actifs, arrêter Murloc, puis exécuter les commandes suivantes depuis la racine du dépôt dans PowerShell 7. Le secret et les résultats restent en place.

```powershell
$dest = "$HOME\Tools\Murloc"
Copy-Item .\scripts\Murloc\*.py, .\scripts\Murloc\*.cmd, .\scripts\Murloc\Control.ps1, .\scripts\Murloc\register.ps1 -Destination $dest
uv pip install --python "$dest\.venv\Scripts\python.exe" -r .\scripts\Murloc\requirements.txt
if ($LASTEXITCODE) { throw 'Installation incomplète' }
& "$dest\Start Murloc.cmd"
Start-Sleep 20
& "$dest\.venv\Scripts\python.exe" "$dest\check.py"
```

Pour désinstaller, lancer **Stop Murloc.cmd**, retirer les connecteurs des applications, puis exécuter `Unregister-ScheduledTask -TaskName MurlocWindows`. Après avoir récupéré les données utiles, supprimer le dossier d’installation local. Les fichiers reçus dans Téléchargements sont séparés.

## Administrator access and lid lock

See [maintenance notes](maintenance-2026-12-19.md) for the opt-in administrator setup, lid lock scripts, verification and Docker diagnostics. On this machine the remote connector grants administrator access; keep its URL strictly private. Fresh installs remain limited by default.

## Routeur multi-IA

Voir [Murloc AI Router](AI-ROUTER.md) et [instructions Claude mobile](CLAUDE-FRONT.md).
