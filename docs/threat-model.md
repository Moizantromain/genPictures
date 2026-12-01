# Modèle de menace initial

## Périmètre

Le système importe des modèles et des configurations provenant de sources externes, traite des médias locaux et exécute des calculs avec un worker natif. Les actifs à protéger sont les médias, les prompts, les résultats, les identifiants du poste, les clés de signature, le registre des modèles approuvés et l'intégrité de la machine.

## Frontières de confiance

- Le downloader possède un accès réseau limité aux sources explicitement autorisées.
- La quarantaine reçoit tous les fichiers importés avant leur validation.
- Le registre approuvé contient uniquement des fichiers validés et doit être en lecture seule pour le worker.
- Le worker reçoit les poids approuvés, les entrées nécessaires et un répertoire de sortie dédié.
- L'API locale est liée à l'interface loopback et reste la seule interface du frontend vers les services natifs.

## Menaces principales

| Menace | Mesure prévue | Preuve attendue |
|---|---|---|
| Modèle ou dépôt compromis | Révision immuable, empreinte attendue et provenance enregistrée | Manifeste et journal de vérification |
| Désérialisation de code | SafeTensors et GGUF autorisés après validation, formats Pickle refusés | Tests de formats et inspection avant chargement |
| Script ou custom node hostile | Aucun code distant automatique, allowlist versionnée | Inventaire des composants exécutables |
| Modification après validation | Revérification avant chargement et stockage approuvé non modifiable par le worker | Test de fichier altéré et contrôle des permissions |
| Exfiltration de médias ou prompts | Mode offline, environnement nettoyé et accès fichiers minimal | Tests réseau et tests de permissions |
| Contournement par processus enfant | Politique appliquée au processus et à ses descendants | Tests HTTP, DNS, TCP, UDP et IPv6 |
| Traversée de chemin | Résolution canonique et racines de stockage imposées | Tests de chemins absolus, relatifs et liens symboliques |
| Épuisement de ressources | Limites d'import, une génération à la fois et surveillance mémoire | Tests de limites et mesures d'exécution |
| Fuite dans les journaux | Métadonnées minimales et absence de contenu sensible | Tests des sorties et revue des journaux |

## Hypothèses à valider

- Le mécanisme macOS retenu peut bloquer les connexions sortantes du worker et de ses descendants.
- Le worker peut utiliser MPS avec un compte et des permissions de fichiers restreints.
- Les poids approuvés peuvent être exposés en lecture seule sans empêcher leur chargement efficace.
- La couverture du moniteur réseau peut être mesurée et affichée sans produire un statut trompeur.

## Risques résiduels

Une empreinte confirme l'identité d'un fichier par rapport à une valeur attendue. Une signature confirme une provenance liée à une clé de confiance. Ces contrôles ne permettent pas d'établir à eux seuls l'innocuité d'un modèle. Un code ou un modèle malveillant peut également rester inactif pendant les tests. L'isolation effective et la limitation des accès restent nécessaires.

