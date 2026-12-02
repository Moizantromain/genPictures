# Décision d'architecture macOS

## Décision actuelle

Le worker d'inférence sera un processus macOS natif afin d'utiliser PyTorch MPS et Metal. L'API FastAPI lancera les tâches par une file locale persistante avec un seul worker. ComfyUI sera épinglé à une révision revue et ne sera accessible ni au navigateur ni au réseau local.

Les données d'exécution seront conservées hors du dépôt dans une racine configurable. Cette racine contiendra des répertoires séparés pour la quarantaine, les modèles approuvés, les médias importés, les résultats, les journaux et SQLite.

## Flux d'un modèle

1. Le downloader récupère une révision immuable ou l'utilisateur fournit un fichier local.
2. Les fichiers arrivent en quarantaine.
3. Le gestionnaire vérifie les chemins, formats, tailles, empreintes et signatures disponibles.
4. Une approbation explicite autorise la promotion atomique vers le registre approuvé.
5. Le worker revérifie le manifeste avant chaque chargement.

## Politique réseau

Le mode offline sera le mode d'inférence par défaut. La phase 1 devra évaluer une solution de blocage macOS au niveau du processus et de ses descendants. `tcpdump`, `nettop` et `lsof` serviront à l'observation et à l'audit. Le système signalera un état inconnu lorsque le contrôle ou le capteur requis est indisponible.

## Permissions prévues

- Le worker lit les modèles approuvés et ses entrées de tâche.
- Le worker écrit uniquement dans son répertoire de sortie dédié.
- Les clés de signature, identifiants, fichiers personnels et répertoires de téléchargement lui sont inaccessibles.
- Les variables d'environnement sont construites à partir d'une liste minimale.
- Le service écoute uniquement sur loopback.

## Limites ouvertes

L'évaluation du 2 décembre 2026 est disponible dans [macos-isolation-evaluation.md](macos-isolation-evaluation.md). Le profil expérimental sandbox-exec refuse les tentatives locales testées et permet un calcul MPS avec réseau interdit. Le profil de fichiers complet et l'adaptateur du worker restent à valider.

- Le choix entre LuLu, Little Snitch ou une intégration native doit être confirmé par des essais réels.
- Un compte macOS séparé et un environnement Python ne constituent pas une isolation complète.
- Les autorisations nécessaires à une Network Extension peuvent rendre cette voie inadaptée au POC.
- La compatibilité MPS doit être mesurée pour chaque famille de modèle et chaque workflow.
- Les 16 Go de mémoire unifiée imposent de commencer avec une image 512 par 512 et une génération simultanée.

