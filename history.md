# Historique

## 2026-12-02

- Installation séparée de ComfyUI v0.47.0, commit `4ff9e8438fef74e5953a852e9ce22b738f0c837a`.
- Verrouillage de 76 dépendances avec empreintes SHA-256 pour Python 3.12 et macOS arm64.
- Exclusion explicite de la galerie de workflows et de la documentation embarquée du diagnostic initial.
- Ajout du test de démarrage CI sous le profil expérimental, avant écoute HTTP, et vérification de la détection MPS.
- Autorisation ciblée du catalogue système MIME requis par Python.
- Documentation de l'installation, des téléchargements en cache et des limites dans `docs/comfyui-setup.md`.

- Restriction des recherches Mach au seul service Metal nécessaire au calcul MPS observé.
- Suppression de l'autorisation de lecture globale de `/private/etc`.
- Validation expérimentale des refus d'accès aux services DNS et de préférences, ainsi qu'à un socket Unix contrôlé, avec témoins.
- Ajout du worker synchrone, de l'accès verrouillé aux modèles signés et de la surveillance des protections.
- Ajout de l'annulation, de l'expiration et du nettoyage du groupe de processus, validés par diagnostics natifs.
- Documentation de l'intégration et des limites dans `docs/worker.md`.

- Ajout du lanceur de diagnostic macOS avec racines de fichiers déclarées, environnement minimal, délai borné et nettoyage des descendants.
- Validation expérimentale MPS avec restrictions de fichiers et réseau simultanées.
- Validation des refus HTTP, HTTPS local et DNS UDP brut avec témoins et processus enfants.
- Ajout de tests des racines, liens symboliques et chemins cités dans les profils.

- Évaluation de sandbox-exec avec fichiers factices et témoins loopback TCP/UDP IPv4/IPv6.
- Confirmation des refus réseau et fichiers dans un processus enfant de test.
- Validation d'un calcul MPS avec réseau interdit sous le profil expérimental.
- Documentation des limites et tests restants dans `docs/macos-isolation-evaluation.md`.

- Installation de Minisign 0.12 et mise à jour Homebrew de libsodium vers 1.0.22.
- Approbation conditionnée à une signature locale du manifeste avec clé publique explicitement épinglée.
- Conservation des signatures dans SQLite et revérification lors du contrôle d'un modèle approuvé.
- Ajout du contrôle préalable qui refuse l'inférence lorsque les protections OS sont inconnues.
- Tests cryptographiques réels avec clés éphémères, manifeste altéré, mauvaise clé et signature invalide.

- Ajout du premier gestionnaire local de modèles avec quarantaine, registre SQLite, empreintes SHA-256 et approbation explicite.
- Ajout d'une validation structurelle SafeTensors limitée à des types déclarés.
- Ajout de commandes d'import, liste, vérification et approbation.
- Correction de l'exclusion Git des poids pour conserver le code `backend/app/models`.
- Ajout des tests de fichiers altérés, formats interdits, chemins dangereux et liens symboliques.
- Documentation des limites restantes de phase 1 dans `docs/model-manager.md`.

## 2026-12-01

- Création du squelette du dépôt pour la phase 0.
- Ajout de l'inventaire matériel et logiciel du Mac cible.
- Validation de PyTorch 2.15.0 avec le backend MPS sur le GPU Apple M2 Pro.
- Ajout du modèle de menace initial et de la décision d'architecture macOS.
- Ajout du plan des tests de sécurité et de contrôles automatisés du socle.

