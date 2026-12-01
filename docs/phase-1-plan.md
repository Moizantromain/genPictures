# Plan proposé pour la phase 1

## Objectif

Construire le socle sécurisé de gestion des modèles avec des fichiers factices. Aucun modèle réel ni code de dépôt externe ne sera exécuté pendant cette phase.

## Ordre de réalisation

1. Définir les schémas Pydantic du manifeste, des fichiers et des états de modèle.
2. Créer la configuration des racines de stockage avec des permissions restrictives.
3. Implémenter la validation canonique des chemins et des formats.
4. Calculer SHA-256 en streaming et comparer l'empreinte à une valeur attendue.
5. Enregistrer la quarantaine et le registre dans SQLite avec migrations.
6. Promouvoir atomiquement un modèle validé vers le stockage approuvé.
7. Ajouter la signature locale du manifeste après sélection et installation de Minisign.
8. Exposer les premières routes FastAPI de consultation, import, vérification et approbation.
9. Mesurer les permissions du worker et évaluer le contrôle réseau macOS avec des processus inoffensifs.

## Choix techniques proposés

| Sujet | Proposition initiale | Raison |
|---|---|---|
| Version Python | 3.12 | Déjà installée et validée avec PyTorch MPS |
| Gestion de projet Python | `pyproject.toml` avec dépendances épinglées | Configuration centralisée et reproductible |
| API | FastAPI et Pydantic 2 | Contrats typés et validation des entrées |
| Base locale | SQLite avec SQLAlchemy 2 et Alembic | Transactions, migrations et portabilité locale |
| Tests | pytest | Fixtures, cas paramétrés et tests d'intégration |
| Empreinte | `hashlib.sha256` en streaming | Bibliothèque standard et mémoire bornée |
| Signature | Binaire Minisign appelé sans shell | Clé privée séparée du worker |
| Stockage | Racine hors dépôt, configurable par variable dédiée | Séparation du code et des données sensibles |

## Conditions de passage à la phase 2

- Tous les tests de manifeste, empreinte, format et chemin réussissent.
- Un fichier factice altéré après approbation est refusé avant chargement.
- Les permissions du worker sont vérifiées avec des fichiers de test inoffensifs.
- Le mécanisme réseau retenu bloque les protocoles exigés ou ses limites sont documentées avec un état non vérifié.
- La quarantaine, la promotion atomique et la suppression sont testées avec des données factices.

