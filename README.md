# Local AI Studio

> Cahier des charges technique et instructions de développement pour Codex.
> Statut : conception / POC. Aucun modèle ni mécanisme de sécurité n'a encore été validé sur la machine cible.

## 1. Vision

Construire un laboratoire IA personnel, local et indépendant des fournisseurs, pour expérimenter des modèles de génération et de modification d'images et de vidéos. L'expérience recherchée se rapproche de Nano Banana pour l'édition par instruction, sans dépendre de son API propriétaire.

L'utilisateur doit pouvoir télécharger un modèle, vérifier son intégrité, l'importer, sélectionner un workflow compatible, tester un prompt ou un média source, comparer le résultat, conserver ou supprimer le modèle et recommencer avec un autre. Les modèles communautaires, checkpoints personnalisés et encodeurs dits abliterated/uncensored doivent pouvoir être évalués comme les autres modèles compatibles. Ces appellations ne garantissent ni la qualité, ni la sécurité, ni l'absence de limitations. Prévoir des protections contre les usages abusifs, notamment les montages intimes non consentis.

## 2. Environnement et contraintes

- Machine initiale : Mac Apple Silicon M2, 16 Go de mémoire unifiée, macOS, VS Code et Codex.
- Inférence native via PyTorch MPS/Metal ; CPU en secours explicite. Ne pas placer le worker GPU Apple dans Docker.
- Une génération à la fois, résolution initiale 512 × 512 pour les images, ajustable selon les résultats. Vidéo : séquences courtes et basse résolution selon les capacités réelles.
- Mesurer la pression mémoire, le swap, la durée et les erreurs OOM. Ne pas promettre une qualité ou une vitesse équivalente à Nano Banana.
- Fonctionnement hors ligne après installation des dépendances et des modèles.
- Extension ultérieure vers Linux/NVIDIA CUDA, GPU distant ou serveur personnel ; aucune infrastructure cloud obligatoire au MVP.

## 3. Architecture proposée

```mermaid
flowchart TD
  UI[Next.js - Studio et Security Center] --> API[FastAPI - API locale]
  API --> DB[(SQLite)]
  API --> MM[Model Manager]
  MM --> DL[Downloader - réseau contrôlé]
  DL --> Q[Quarantaine]
  Q --> V[Integrity Manager - SHA-256 et signatures]
  V --> R[Registre approuvé]
  API --> J[File de tâches locale]
  J --> G[Network Guard et contrôle préalable]
  R --> G
  G --> W[Worker ComfyUI isolé - MPS ou CUDA]
  W --> S[Stockage local des résultats]
  N[Network Monitor - contrôle OS] --> API
  W -. événements .-> N
```

| Composant | Choix initial |
|---|---|
| Frontend | Next.js App Router, TypeScript |
| Backend | FastAPI, Python, Pydantic |
| Inférence | ComfyUI natif, workflows approuvés, adaptateurs |
| Persistance | SQLite, migrations, stockage local |
| Téléchargement | Hugging Face Hub et import manuel |
| Intégrité | SHA-256 en streaming, manifeste signé Minisign |
| Progression | WebSocket ou SSE, file persistante mono-worker |
| Réseau | Contrôles OS, LuLu ou Little Snitch, tcpdump pour audit |
| Tests | pytest, tests frontend et intégration |

Pas de Redis, Kubernetes ou Terraform au départ. Ne pas exposer ComfyUI directement au navigateur ou au réseau local. API et services liés à loopback par défaut, authentification locale, contrôle Origin/CSRF selon le mécanisme retenu, aucune télémétrie, police ou ressource web externe.

## 4. Modules fonctionnels

### Model Manager

- Import depuis un dépôt Hugging Face avec révision commit immuable, ou depuis des fichiers locaux.
- Afficher taille, licence, architecture, quantification, provenance, dépendances, capacités et état de validation.
- Téléchargement explicite avec progression, annulation, reprise et contrôle d'espace disque.
- Vérifier chaque fichier requis : checkpoint, encodeur, tokenizer/configuration, VAE, LoRA et autres composants.
- Quarantaine avant validation ; promotion atomique vers le stockage approuvé ; pas d'écrasement silencieux.
- Suppression avec confirmation, contrôle des tâches actives et des composants partagés ; conserver l'historique des empreintes.

### Image & Video Studio

- Text-to-Image, édition d'image par instruction, Image-to-Image.
- Text-to-Video, Image-to-Video, Video-to-Video uniquement si l'adaptateur le supporte.
- Import de médias, aperçu local, prompt, seed, résolution, steps, paramètres spécifiques, durée/FPS pour vidéo.
- Génération unitaire, progression, annulation, historique et export local.
- Édition successive à partir d'un résultat précédent, références multiples si compatibles.
- Désactiver les options non supportées ; ne pas simuler un résultat ou une capacité.
- Valider les fichiers importés, limites de taille/dimensions, noms de fichiers et chemins ; traiter les médias comme des données non fiables.

### Benchmark Center

Comparer plusieurs modèles sur les mêmes médias de test et instructions. Conserver les paramètres réellement utilisés, versions, hashes, workflow, seed, durée, résolution, mémoire et erreurs. Les seeds ne garantissent pas la reproductibilité entre architectures.

Tests image : changement de vêtement, remplacement du décor, suppression d'objet, stylisation, composition multi-références, conservation de l'identité et des éléments non ciblés. Tests vidéo : animation d'une image, cohérence temporelle, respect du mouvement demandé, artefacts et durée. Utiliser des médias de test autorisés et non sensibles. Évaluer manuellement fidélité, qualité, stabilité et intérêt du modèle. Comparaison facultative avec Nano Banana sur des données non sensibles, hors mode offline.

### Security Center

Afficher les états réels : intégrité, signature, provenance, politique réseau effective, couverture du moniteur, processus surveillés, octets sortants observés, connexions autorisées/bloquées, horodatage et erreurs. Export JSON local des événements. Ne jamais afficher « 0 octet » ou « sécurisé » si le capteur est indisponible : afficher « inconnu / non vérifié ».

### Inference Engine

Contrat d'adaptateur : détecter/valider le manifeste, déclarer les capacités et paramètres, préparer le workflow approuvé, exécuter, suivre la progression, annuler, libérer les ressources. Aucun workflow ou script distant exécuté automatiquement. Les checkpoints compatibles d'une même famille doivent être interchangeables sans modification du frontend.

## 5. Sécurité de la chaîne d'approvisionnement

### Menaces

Modèle ou dépendance malveillante, dépôt compromis, désérialisation dangereuse, custom node exécutant du code, modification locale après validation, fuite de prompts/médias/identifiants, accès réseau indirect, épuisement des ressources.

### Politique d'intégrité

SHA-256 vérifie l'intégrité par rapport à une empreinte attendue ; une signature vérifiée avec une clé publique de confiance établit une provenance cryptographique. Aucun des deux ne démontre l'innocuité d'un modèle. Un hash calculé après téléchargement sans référence indépendante n'est pas une preuve d'authenticité.

- Exiger une empreinte attendue provenant d'une source approuvée ; distinguer signature éditeur, empreinte publiée et approbation locale.
- En l'absence de signature éditeur, signaler cette limite. L'approbation locale explicite ne doit jamais être présentée comme une signature de l'éditeur.
- Épingler la révision du dépôt ; vérifier les fichiers en streaming à l'import et avant chargement.
- Signer le manifeste local avec Minisign ; clé privée hors dépôt et inaccessible au worker. Épingler la clé publique de confiance.
- Bloquer les fichiers manquants, modifiés, non approuvés, signatures invalides et chemins hors stockage. Protéger les fichiers approuvés contre l'écriture du worker pour limiter les courses entre vérification et chargement.
- Autoriser GGUF et SafeTensors après validation de format et compatibilité ; refuser Pickle, .pt/.pth/.ckpt et code distant non approuvé au MVP. L'extension seule ne suffit pas.
- `trust_remote_code=False` lorsque applicable ; aucun script fourni par un modèle ; custom nodes uniquement sur allowlist après revue et version épinglée.
- Verrouiller les dépendances Python/JS, auditer les vulnérabilités et licences, documenter les mises à jour. Pas d'installation automatique pendant l'inférence.

Exemple de `models.lock.json` (valeurs fictives, non chargeables) :

```json
{
  "schema_version": 1,
  "models": [{
    "id": "example-flux",
    "repository": "owner/repository",
    "revision": "COMMIT_SHA_TO_VERIFY",
    "adapter": "flux",
    "capabilities": ["text-to-image", "image-editing"],
    "license": "unverified",
    "status": "quarantined",
    "files": [{
      "path": "model.gguf",
      "format": "gguf",
      "sha256": "EXPECTED_SHA256",
      "hash_source": "TO_VERIFY"
    }]
  }]
}
```

## 6. Isolation et contrôle réseau

### Modes

| Mode | Politique |
|---|---|
| Download | Seul le downloader accède aux destinations approuvées, y compris les redirections/CDN explicitement autorisés ; worker arrêté ou isolé |
| Audit | Tests non sensibles ; connexions observées et journalisées ; accès externe exceptionnel et explicite |
| Offline (défaut) | Refus des connexions externes pour tous les composants concernés ; IPC/loopback strictement nécessaire uniquement |

Surveiller HTTP, HTTPS, WebSocket, DNS, TCP, UDP/QUIC, IPv4/IPv6 et processus enfants. Ne pas se limiter à un proxy HTTP. Empêcher également l'usage de proxies locaux ou services intermédiaires non autorisés. Le downloader ne doit pas avoir accès aux médias privés.

### Implémentation macOS

1. Évaluer LuLu ou Little Snitch pour le contrôle sortant au niveau OS. Vérifier leurs capacités réelles de règles, événements et intégration ; ne pas inventer d'API.
2. Utiliser tcpdump/nettop/lsof comme outils complémentaires, pas comme mécanismes de blocage. Capturer sur les interfaces pertinentes, VPN compris ; les métadonnées HTTPS ne révèlent pas nécessairement le contenu.
3. Étudier une isolation native compatible MPS : compte dédié sans privilèges, permissions de fichiers, éventuellement Network Extension avec autorisations/entitlements nécessaires. Ne pas supposer qu'un simple compte dédié ou environnement virtuel Python constitue une sandbox complète.
4. Worker sans accès aux clés SSH, identifiants GCP, trousseau, documents personnels ou secrets de signature ; accès minimal aux entrées, poids en lecture seule et sorties dédiées. Environnement nettoyé, aucun sudo.
5. Vérifier la politique effective avant chaque tâche et refuser l'exécution si le contrôle obligatoire est indisponible. Arrêter la tâche si la protection est perdue. Tant que l'isolation native n'est pas démontrée, tester uniquement avec données non sensibles, machine physiquement hors réseau si nécessaire.
6. Étendre ultérieurement à Linux avec conteneur non privilégié, GPU NVIDIA, réseau désactivé et montages minimaux ; vérifier également les limites de cette isolation.

Commandes de diagnostic manuel (ne bloquent rien) :

```bash
sudo nettop -P
sudo lsof -nP -iTCP -sTCP:ESTABLISHED
sudo tcpdump -D
shasum -a 256 /path/to/model.gguf
```

Le dashboard doit distinguer tentative bloquée, connexion établie, octets observés et couverture inconnue. Ne pas prétendre prouver l'absence de backdoor : une charge malveillante peut rester dormante. La prévention et l'isolation priment sur la surveillance. Aucun secret ni contenu des médias dans les logs par défaut.

## 7. Modèles candidats (à vérifier, pas une liste approuvée)

| Famille | Usage | Priorité |
|---|---|---|
| FLUX.2 Klein 4B | Génération et édition, variantes quantifiées/encodeurs compatibles | Premier candidat image |
| SDXL | Génération, img2img/inpainting selon workflow | Référence légère |
| FLUX.1 Dev / Kontext | Génération ou édition selon variante | Après benchmark mémoire |
| Qwen-Image / Edit | Génération ou édition selon variante | GPU plus puissant si nécessaire |
| Wan 2.1 1.3B | Vidéo selon checkpoint | POC vidéo expérimental |
| LTX-Video | Vidéo selon variante | POC vidéo expérimental |

Vérifier les model cards, licences, fichiers, révisions, hashes, compatibilité ComfyUI/MPS et dépendances avant toute importation. Les variantes communautaires d'encodeurs ne sont pas forcément des modèles complets. Aucun dépôt tiers n'est préapprouvé. Sur 16 Go, les gros modèles et la vidéo HD peuvent être impraticables ; mesurer avant de décider. Une RTX 3090 24 Go ou un GPU distant peut constituer une étape ultérieure, sans garantie de qualité.

## 8. Organisation du dépôt

```text
local-ai-studio/
├── README.md
├── frontend/
├── backend/
│   ├── app/api/
│   ├── app/models/
│   ├── app/jobs/
│   ├── app/security/
│   └── app/benchmark/
├── inference/
│   ├── adapters/
│   └── workflows/
├── registry/
│   ├── models.lock.json
│   └── trusted_keys/
├── scripts/
├── tests/
├── docs/
│   ├── threat-model.md
│   ├── macos-security.md
│   └── benchmark.md
└── .gitignore
```

Stockage runtime hors Git : quarantaine, poids, médias, résultats, base SQLite, logs et caches. Ne jamais committer clés privées, tokens, .env, poids ou médias personnels. Définir un répertoire configurable avec permissions restrictives.

## 9. Contrats API proposés

| Méthode | Route | Fonction |
|---|---|---|
| GET | /api/models | Liste et capacités |
| POST | /api/models/import | Import asynchrone |
| POST | /api/models/{id}/verify | Vérification |
| POST | /api/models/{id}/approve | Approbation explicite autorisée |
| DELETE | /api/models/{id} | Suppression |
| POST | /api/media | Import local |
| POST | /api/jobs | Créer une génération |
| GET | /api/jobs/{id} | État et résultat |
| POST | /api/jobs/{id}/cancel | Annuler |
| GET | /api/security/status | État réel des protections |
| GET | /api/security/events | Journal paginé |
| GET | /api/benchmarks | Comparaisons |
| WS | /api/events | Progression et événements |

États modèle : downloading, quarantined, verified, approved, rejected, missing. États tâche : queued, validating, running, completed, failed, cancelled. Seuls les modèles approuvés et revérifiés sont chargeables. Ne jamais accepter de chemin arbitraire ou workflow exécutable fourni par le client.

## 10. Roadmap Codex

### Phase 0 — Faisabilité et sécurité

Inventorier macOS, architecture, RAM, disque, Python et MPS. Documenter les versions compatibles. Définir le modèle de menace et le mécanisme réseau/isolation réel. Ne pas télécharger de poids ou installer de logiciel privilégié sans accord. Créer le dépôt, les conventions et les tests.

### Phase 1 — Socle sécurisé

Implémenter manifeste, vérification SHA-256, signatures, quarantaine, registre SQLite, stockage protégé et contrôles réseau préalables. Tests sur petits fichiers factices et processus de test inoffensifs. Aucun modèle non vérifié exécuté.

### Phase 2 — POC image réel

Installer ComfyUI natif à version épinglée après validation. Intégrer un premier adaptateur image et un modèle approuvé. Tester génération et édition par instruction sur médias non sensibles. Mesurer RAM, durée, qualité. Valider que le modèle peut être remplacé par un autre compatible.

### Phase 3 — Application

API, file de tâches, interface Next.js avec Studio, Model Manager, Benchmark Center et Security Center. Historique, export, annulation et suppression. Les statuts doivent être alimentés par les composants réels, pas par des mocks en production.

### Phase 4 — Vidéo

Ajouter un adaptateur vidéo, tester des clips courts, mesurer la faisabilité M2. Si insuffisante, documenter les limites et préparer un worker CUDA distinct sans transférer automatiquement de médias vers un tiers.

### Phase 5 — Industrialisation facultative

CI, audits, tests de régression, packaging, Linux/CUDA, serveur distant, Terraform/Ansible si le besoin se confirme.

## 11. Critères d'acceptation

- [ ] Un modèle valide est importé, vérifié et approuvé ; un fichier altéré est refusé.
- [ ] Signature invalide, fichier manquant, format interdit et traversée de chemin sont refusés.
- [ ] Le worker ne peut pas modifier les poids approuvés ni lire les fichiers personnels de test protégés.
- [ ] Les tentatives de connexion contrôlées HTTP(S), DNS, TCP/UDP et IPv6, y compris via processus enfant, sont bloquées en mode offline ; événements vérifiables et couverture documentée.
- [ ] Le système refuse une génération lorsque le contrôle réseau obligatoire est indisponible.
- [ ] Génération et édition d'une image réelle, sans connexion externe, sur un modèle compatible.
- [ ] Remplacement d'un modèle compatible sans modification du frontend.
- [ ] Historique avec hash, révision, paramètres et mesures réelles ; suppression sans casser les composants partagés.
- [ ] Test vidéo réel ou rapport explicite d'impossibilité matérielle ; aucune simulation présentée comme réussite.
- [ ] Aucun secret ou média privé dans Git, logs ou requêtes externes.

## 12. Instructions de travail pour Codex

Commencer uniquement par la phase 0, puis proposer un plan de phase 1 et les choix techniques à valider. Procéder par petits commits, tests automatisés et documentation des décisions. Ne pas inventer de résultats de benchmark, hashes, signatures, capacités d'intégration OS ou compatibilité matérielle. Ne pas désactiver les protections pour faire passer un test. Ne pas exécuter de code provenant d'un dépôt de modèles. Demander validation avant installation privilégiée, téléchargement volumineux, changement de pare-feu, dépense ou transfert de données. Préserver les règles de sécurité existantes du poste et prévoir un retour arrière.

Livrer en premier : inventaire matériel/logiciel, modèle de menace, décision d'architecture macOS avec limites explicites, squelette du dépôt et plan de tests de sécurité. L'objectif est un POC réellement fonctionnel et mesurable, pas une simple maquette.

## 13. État de la phase 0

Le diagnostic de démarrage ComfyUI épinglé est disponible. L'installation séparée, ses limites et sa reproduction sont décrites dans [docs/comfyui-setup.md](docs/comfyui-setup.md).

Le premier composant de phase 1 est également disponible. Son utilisation et ses limites sont documentées dans [le guide du gestionnaire local](docs/model-manager.md). Il couvre l'import en quarantaine, la vérification et l'approbation locale de fichiers SafeTensors.

Le socle de la phase 0 est disponible dans `docs/` :

- `environment-inventory.md` consigne l'environnement réellement vérifié ;
- `threat-model.md` définit les actifs, frontières de confiance et menaces initiales ;
- `macos-architecture.md` consigne la décision d'exécuter le worker nativement avec MPS ;
- `security-test-plan.md` décrit les contrôles attendus avant toute inférence réelle.

PyTorch 2.15.0 est installé dans l'environnement local `.venv-mps` et le calcul MPS a été validé sur le GPU Apple M2 Pro. Pour répéter le contrôle depuis un terminal ayant accès à Metal :

```bash
PYTORCH_ENABLE_MPS_FALLBACK=0 .venv-mps/bin/python scripts/check_mps.py
```

Les contrôles du dépôt utilisent la bibliothèque standard de Python :

```bash
python3 -m unittest discover -s tests -v
```
