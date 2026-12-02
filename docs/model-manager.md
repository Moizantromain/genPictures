# Gestionnaire local de modèles

## État actuel

Ce composant de phase 1 importe des fichiers locaux en quarantaine et conserve leurs manifestes dans SQLite. Il vérifie les empreintes SHA-256 en streaming et la structure d'un sous-ensemble SafeTensors. Une approbation locale explicite exige une signature Minisign du manifeste pour une clé publique épinglée, déplace le répertoire vers le stockage approuvé et place les poids en lecture seule.

Les types supportés sont F64, F32, F16, BF16, I64, I32, I16, I8, U8 et BOOL. Les types supplémentaires et GGUF restent à implémenter. L'en-tête est limité à 1 Mio, chaque import à 100 fichiers et 20 Gio au total. Ces limites sont des choix initiaux du POC.

## Préparation

Depuis la racine du dépôt, lancer les contrôles avec Python 3.12 :

```bash
python3 -m unittest discover -s tests -v
python3 -m scripts.models --help
```

Le stockage doit être un chemin absolu hors du dépôt, sans lien symbolique. Utiliser uniquement des fichiers factices et des données autorisées tant que l'isolation du worker et les signatures restent à valider.

## Manifeste d'import

Le fichier JSON déclare un identifiant unique et une empreinte attendue pour chaque fichier. Remplacer la valeur illustrative par une empreinte issue d'une source approuvée. Le gestionnaire enregistre la source déclarée sans pouvoir en établir la confiance automatiquement.

```json
{
  "schema_version": 1,
  "id": "modele-test",
  "files": [
    {
      "path": "model.safetensors",
      "format": "safetensors",
      "sha256": "EMPREINTE_ATTENDUE_DE_64_CARACTERES_HEXADECIMAUX",
      "hash_source": "Référence approuvée à documenter"
    }
  ]
}
```

Importer copie uniquement les fichiers déclarés du dossier source. Vérifier refuse les fichiers manquants, supplémentaires, symboliques, altérés ou structurellement invalides dans la copie stockée.

## Utilisation

Les chemins ci-dessous sont des exemples à remplacer par des emplacements locaux choisis.

```bash
python3 -m scripts.models --storage /chemin/hors-depot/studio import /chemin/manifest.json /chemin/source
python3 -m scripts.models --storage /chemin/hors-depot/studio list
python3 -m scripts.models --storage /chemin/hors-depot/studio verify modele-test
python3 -m scripts.models --storage /chemin/hors-depot/studio export-manifest modele-test > /chemin/manifest-a-signer.json
minisign -S -s /chemin/prive/local.key -m /chemin/manifest-a-signer.json
python3 -m scripts.models --storage /chemin/hors-depot/studio --trusted-key 'CLE_PUBLIQUE_BASE64' approve modele-test --signature /chemin/manifest-a-signer.json.minisig
python3 -m scripts.models --storage /chemin/hors-depot/studio --trusted-key 'CLE_PUBLIQUE_BASE64' verify modele-test
```

Les états disponibles sont `quarantined`, `verified`, `approved` et `rejected`. Chaque approbation refait la vérification. Un identifiant déjà importé est refusé pour préserver son manifeste. En cas d'échec, la commande retourne un code non nul.

## Limites et suites

- La signature atteste une approbation locale liée à la clé configurée. La provenance cryptographique de l'éditeur reste à intégrer.
- Les permissions protègent contre une écriture accidentelle. Un processus exécuté avec le même compte peut les modifier. L'isolation effective du worker reste à implémenter.
- Les tests couvrent les entrées hostiles et l'intégrité de fichiers locaux. Les courses contre un processus hostile partageant le stockage restent hors des garanties de cette étape.
- Le verrou sérialise les mutations des processus du gestionnaire. Le déplacement de quarantaine est atomique sur le même volume.
- Une interruption entre déplacement et transaction SQLite peut laisser un répertoire orphelin. Le système refuse son écrasement et toute approbation ambiguë. La récupération automatique reste à développer.
- La suppression, les composants partagés, les migrations de schéma, les routes API, GGUF et les contrôles réseau restent à intégrer.
- Aucun chemin de chargement ou d'inférence n'est encore fourni. Le futur worker devra revérifier les fichiers avant chaque chargement.

## Gestion de la clé de signature

Minisign 0.12 a été installé avec Homebrew. Homebrew a également mis à jour sa dépendance libsodium vers 1.0.22. Les tests génèrent des clés éphémères dans un répertoire temporaire supprimé à la fin de chaque test.

Pour une utilisation réelle, créer une clé dédiée dans un répertoire privé hors dépôt et hors stockage du worker. La commande suivante demande un mot de passe de protection. Conserver la clé privée et son mot de passe dans un emplacement inaccessible au worker.

```bash
minisign -G -s /chemin/prive/local.key -p /chemin/prive/local.pub
```

La seconde ligne de `local.pub` contient la valeur base64 à épingler dans `--trusted-key`. La clé de confiance doit être choisie indépendamment du modèle importé. Le gestionnaire n'accepte aucune clé provenant du manifeste et ne reçoit jamais la clé privée. La signature porte sur les octets exportés par `export-manifest`. Toute modification de ces octets après signature invalide leur vérification.

Les options utilisées suivent la [documentation officielle Minisign](https://github.com/jedisct1/minisign).

## Contrôle préalable à l'inférence

`backend/app/security/preflight.py` exige un modèle approuvé, sa revérification cryptographique et deux contrôles OS effectifs pour le réseau et les fichiers. En l'absence d'adaptateur OS, les états sont `unknown` et l'exécution est refusée. Le contrat de contrôle est interne au backend. Il ne doit pas recevoir un statut envoyé par le navigateur.

L'intégration à un worker, la surveillance pendant la génération et l'adaptateur macOS restent à réaliser. Le contrôle préalable actuel ne bloque aucune connexion réseau par lui-même.
