# Installation et diagnostic ComfyUI

## Installation retenue

ComfyUI v0.47.0 est installé dans `vendor/ComfyUI`, au commit `4ff9e8438fef74e5953a852e9ce22b738f0c837a`. Le code tiers et l'environnement `.venv-comfy` sont exclus de Git. La révision attendue est consignée dans `inference/comfyui.lock.json`.

Les 76 paquets Python nécessaires au diagnostic ont été installés depuis PyPI dans cet environnement séparé. Les versions et empreintes des wheels macOS arm64 pour Python 3.12 figurent dans `requirements-comfy.lock`. PyTorch reste à 2.15.0 et NumPy à 2.5.5. `pip check` ne détecte aucune dépendance installée incohérente.

La sélection conserve les dépendances du fichier officiel, avec deux exclusions explicites pour ce POC : la galerie `comfyui-workflow-templates` et la documentation `comfyui-embedded-docs`. Le fichier `requirements-comfy.in` consigne cette sélection. La résolution initiale de toutes les exigences officielles a été interrompue après téléchargement d'une partie des médias de démonstration. Ces fichiers restent dans le cache local ignoré par Git.

Au relevé, le cache pip occupe environ 872 Mio, le nouvel environnement environ 1,4 Gio et le code tiers environ 64 Mio. Ces tailles évolueront après les prochains tests.

## Reproduction

Depuis la racine du projet, après installation des prérequis, utiliser les commandes suivantes. Le clone nécessite une destination absente. La commande de diagnostic refuse une révision différente de celle attendue.

```bash
git clone --depth 1 --branch v0.47.0 --single-branch https://github.com/Comfy-Org/ComfyUI.git vendor/ComfyUI
python3 -m venv .venv-comfy
.venv-comfy/bin/python -m pip --isolated install --require-hashes --only-binary=:all: --index-url https://pypi.org/simple -r requirements-comfy.lock
.venv-comfy/bin/python -m pip check
python3 -B -m scripts.probe_comfyui
```

L'installation nécessite un accès réseau. Le diagnostic macOS doit être lancé dans une session ayant accès à Metal et à sandbox-exec. Le verrou de wheels est spécifique à Python 3.12 sur macOS Apple Silicon.

## Portée du diagnostic

Le script vérifie la révision Git et l'absence de modifications suivies du code ComfyUI. Il exécute le mode officiel `--quick-test-for-ci` avec les options `--offline`, `--disable-all-custom-nodes`, `--disable-assets` et `--disable-auto-launch`.

Le test CI s'arrête après initialisation des modules et avant `start_all`, qui ouvre le serveur HTTP. Le réseau est également interdit par le profil macOS. Le mode `--offline` de ComfyUI configure notamment la politique frontend et désactive les nœuds partenaires. Il ne remplace pas le refus réseau au niveau OS.

Toutes les écritures sont dirigées vers un répertoire temporaire dédié et supprimé après le diagnostic. Les lectures comprennent les sources, l'environnement Python et les chemins système du profil. Le catalogue système `/private/etc/apache2/mime.types` a été ajouté comme fichier individuel, car Python le lit pour initialiser les types MIME.

Le contrôle de résultat exige un code de sortie nul, la version attendue, `Device: mps` et l'absence d'erreur d'import des modules intégrés. Un second processus effectue le calcul déterministe de `scripts/check_mps.py` dans `.venv-comfy`, sous le même profil et avec repli CPU désactivé.

## Résultats et limites

Le démarrage CI a détecté le GPU MPS sur le M2 Pro avec PyTorch 2.15.0. Les nœuds personnalisés ont été ignorés comme demandé. La galerie absente produit un message `ERROR` de ComfyUI et la documentation absente un message informatif. Ces fonctionnalités restent indisponibles dans cette installation.

Le composant comfy-aimdo signale que macOS n'est pas supporté pour son mécanisme spécifique de mémoire dynamique. Le diagnostic se poursuit avec MPS. Les accélérateurs CUDA, HIP et Triton sont également indisponibles dans cette configuration.

Ce test valide l'initialisation du moteur et la détection du GPU. Il n'importe aucun poids et ne génère aucune image. Les fichiers sources et wheels sont identifiés, mais l'audit complet des vulnérabilités et licences de toutes les dépendances reste à effectuer. Le contrôle préalable du worker conserve son refus par défaut tant que l'adaptateur OS complet reste non validé.

## Références

La procédure est fondée sur le [guide officiel d'installation](https://github.com/Comfy-Org/ComfyUI/blob/4ff9e8438fef74e5953a852e9ce22b738f0c837a/docs/installation.md), les [options CLI de la révision retenue](https://github.com/Comfy-Org/ComfyUI/blob/4ff9e8438fef74e5953a852e9ce22b738f0c837a/comfy/cli_args.py) et le [point d'entrée officiel](https://github.com/Comfy-Org/ComfyUI/blob/4ff9e8438fef74e5953a852e9ce22b738f0c837a/main.py).
