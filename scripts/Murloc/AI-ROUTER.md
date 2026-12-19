# Murloc AI Router

Pilotage depuis le connecteur Murloc Windows dans Claude mobile. Les huit outils MCP AIAsk, AIRun, AIStatus, AIHistory, AIContinue, AIStop, AIQuota et AIDashboard sont exposés par le serveur existant. Voir [instructions Claude](CLAUDE-FRONT.md).

## Installation / mise à jour
Le routeur est opt-in. Copier ai_router.py, install-ai-router.ps1, server.py et check.py dans le dossier privé ~/Tools/Murloc (sauvegarder les versions précédentes). Terminer les jobs actifs avant une mise à jour. Exécuter install-ai-router.ps1 sous le compte interactif pour créer MurlocAIRouter (Limited), puis redémarrer MurlocWindows. Après la relance, exécuter check.py dans le venv. Si le worker est déjà en cours, arrêter sa tâche seulement après ses missions. L'installation fraîche copie les fichiers mais n'active pas le worker automatiquement.

## Fonctionnement
SQLite dans ai-data/router.sqlite3 ; sorties par mission dans ai-data/<id>, worktrees détachés dans ai-data/worktrees. Ces données ne vont jamais dans Git. Deux CLI simultanément, file de 20 missions, délai d'exécution de 30 min par tentative. Un arrêt met fin au groupe de processus Windows, les modifications partielles restent. Les missions en cours interrompues ne reprennent pas automatiquement après arrêt du worker ; les missions en attente persistent. AIContinue transmet le résumé et réutilise le worktree ; ce n'est pas la reprise native d'une conversation CLI.

AUTO/ECO évitent Claude Code (quota partagé avec le front) ; EXPERT ajoute une revue en lecture seule si un autre agent est disponible. TURBO envoie 2–4 missions indépendantes, 2 simultanées ; les écritures sont séparées, pas de fusion automatique. Les choix sont heuristiques, pas une IA supplémentaire. En cas de quota explicite le routeur peut choisir un autre fournisseur. AGY usage --json est consulté périodiquement ; les groupes bloqués ne sont pas utilisés, le modèle est sélectionné selon le groupe disponible. Quotas Codex/Claude : observations et usage par mission, pas de pourcentage inventé. Gemini Apps et Gemini API ne sont pas intégrés ; pas d'API key ajoutée. Les modèles Gemini sont accessibles via AGY quand son quota le permet. Vérifier les réglages de facturation/crédits des fournisseurs : les CLI utilisent leurs profils existants.

Les agents sont lancés par une tâche non élevée, pas par le MCP administrateur. Codex utilise le sandbox read-only/workspace-write et désactive les MCP globaux connus, Claude utilise safe-mode/strict-mcp-config et permissions non interactives, AGY sandbox avec mode plan/accept-edits. Ce ne sont pas des garanties d'isolation forte : le même compte Windows possède ses fichiers, et les paramètres des fournisseurs évoluent. Pas de secret dans les tâches, pas de code/projet non fiable. Le connecteur principal reste administrateur. Pour les projets sensibles, utiliser un compte ou VM dédié.

Le dashboard est en lecture seule, auto-actualisé toutes les 10 s, lien bearer indépendant expirant (1–60 min). Toute personne ayant le lien voit les résumés jusqu'à expiration ; ne pas le publier. Pas de nouveau port ou route publique non authentifiée. Les jobs et sorties restent privés. Pas de notification automatique sur le téléphone après fermeture du chat.

## Intégration de code
Une mission write crée un worktree basé sur le HEAD du projet. Les changements non committés du checkout principal ne sont pas inclus. Après review, le front peut utiliser Git/PowerShell pour inspecter les modifications et intégrer explicitement les changements demandés ; ne pas écraser un checkout sale. Aucune fusion ou publication automatique. Nettoyer les worktrees manuellement après vérification. La rétention de la base et des logs est manuelle dans cette version.

## Utilisation
Dans Claude, activer le connecteur Murloc et ajouter les instructions du fichier CLAUDE-FRONT.md dans un projet. Exemples : « Fais une revue de forge avec Codex », « Corrige le bug en éco », « Statut de mes missions », « Quotas », « Tableau de bord ». Les résultats courts évitent de retransmettre tous les logs au front.

## Validation sur Murloc
Tests unitaires : 5/5 (file, annulation/reprise, routage quota, entrées, HTML et isolation Git). Tests CLI réels : Codex et Claude Code ont répondu ROUTER_OK ; AGY a signalé un quota épuisé. Le MCP expose 36 outils, AIQuota fonctionne, et le dashboard a répondu HTTP 200. Le test Gemini Apps/API reste hors périmètre.
