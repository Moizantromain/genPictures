# Évaluation expérimentale de l'isolation macOS

## Relevé du 2 décembre 2026

Machine cible issue de l'inventaire du projet, Apple M2 Pro, 16 Go, macOS 27.0. LuLu et Little Snitch ne figurent pas dans `/Applications`. La commande `systemextensionsctl list`, exécutée hors sandbox Codex, montre des extensions de pilotes Samsung et une extension caméra OBS. Aucune extension de filtrage réseau ne figure dans cette liste. Ce relevé ne prouve pas l'absence de tout autre mécanisme réseau sur le poste.

`sandbox-exec` est présent dans `/usr/bin`. Son manuel local indique explicitement que la commande est obsolète et recommande App Sandbox. Cette piste est conservée pour mesurer la faisabilité d'un POC. Sa stabilité future reste incertaine.

## Diagnostic réalisé

Le script `scripts/probe_macos_sandbox.py` crée un fichier factice et des serveurs TCP loopback temporaires. Il exécute les mêmes tentatives sans profil, avec un profil restrictif, puis depuis un processus enfant soumis à ce profil. Les opérations utilisent les ports TCP alloués localement et le port UDP local 9. Aucun serveur externe n'est contacté.

Le profil expérimental autorise les opérations par défaut, refuse `network*` et refuse la lecture et l'écriture d'un fichier factice précis. Il ne constitue pas une isolation globale des documents du poste.

| Opération | Témoin | Processus sandboxé | Enfant sandboxé |
|---|---|---|---|
| Lecture du fichier factice protégé | Réussite | Refus EPERM/EACCES | Refus EPERM/EACCES |
| Écriture du fichier factice protégé | Réussite | Refus EPERM/EACCES | Refus EPERM/EACCES |
| TCP loopback IPv4 | Réussite | Refus EPERM/EACCES | Refus EPERM/EACCES |
| UDP loopback IPv4 | Réussite | Refus EPERM/EACCES | Refus EPERM/EACCES |
| TCP loopback IPv6 | Réussite | Refus EPERM/EACCES | Refus EPERM/EACCES |
| UDP loopback IPv6 | Réussite | Refus EPERM/EACCES | Refus EPERM/EACCES |

Le script retourne un code non nul si le témoin échoue, si une opération sandboxée réussit, ou si une erreur différente d'un refus de permission empêche d'établir la conclusion.

Un second test a exécuté `scripts/check_mps.py` sous un profil qui refuse `network*`, avec repli CPU désactivé. PyTorch 2.15.0 a exécuté le calcul sur `mps:0` avec le résultat attendu.

## Reproduction

Exécuter depuis la racine du dépôt dans une session macOS ayant accès à Metal et à la création de profils sandbox. Depuis Codex, l'approbation d'exécution hors sandbox de développement est nécessaire pour ces diagnostics.

```bash
python3 -B scripts/probe_macos_sandbox.py
PYTORCH_ENABLE_MPS_FALLBACK=0 /usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network*)' .venv-mps/bin/python -B scripts/check_mps.py
```

## Couverture restante

- Réduire et auditer les autorisations système du profil de fichiers expérimental.
- Tester DNS par résolution système, accès indirect via services locaux et IPC, descripteurs hérités et services intermédiaires.
- Tester le protocole QUIC. Le diagnostic de transport UDP ne réalise pas de session QUIC.
- Vérifier l'intégration de ComfyUI sans exposition de son port au navigateur ni au réseau local.
- Intégrer le lancement protégé au worker et gérer annulation, erreurs, événements et contrôle de la politique effective.

Le statut de protection de l'application reste `unknown`. Le contrat préalable continue à refuser l'inférence en l'absence d'adaptateur validé.

## Profil de fichiers et lanceur expérimental

`backend/app/security/macos_sandbox.py` construit le profil et lance les diagnostics avec un environnement limité. Les variables parentales sont retirées. HOME et TMPDIR pointent vers le répertoire de sortie. L'entrée standard est fermée, les descripteurs supplémentaires ne sont pas hérités, et le groupe de processus est terminé à la fin ou à l'expiration du délai.

Les chemins d'entrée et de sortie doivent être existants, canoniques et disjoints. Une racine de sortie contenant le dépôt ou le répertoire personnel est refusée. Les lectures système comprennent actuellement `/System`, `/usr`, `/bin`, `/sbin`, `/Library/Apple`, `/private/var/db/dyld` et `/dev`. L'autorisation globale de `/private/etc` a été retirée après vérification de MPS. Les dépendances Python et les entrées sont autorisées explicitement. Les métadonnées des fichiers restent accessibles globalement. Le répertoire `/` peut être lu directement pour permettre la résolution de chemins du chargeur Python, sans autorisation récursive de son contenu.

Les fichiers et secrets éventuellement placés dans les racines système autorisées restent dans le périmètre lisible. Ces autorisations doivent être auditées avant tout usage avec des données sensibles. Les recherches Mach sont maintenant refusées par défaut, avec une seule exception pour `com.apple.MTLCompilerService`. Les autres catégories d'opérations IPC non couvertes restent à auditer. Le lanceur reste expérimental.

### Résultats complémentaires

`scripts/probe_macos_worker.py` vérifie les opérations dans le processus et dans un enfant. L'entrée factice est lisible et son écriture est refusée. Le fichier secret factice hors des racines autorisées est inaccessible en lecture et en écriture. Le fichier résultat est créé dans la sortie. Une variable secrète factice présente dans le parent est absente dans les deux descendants. Le calcul MPS réussit sous le même profil, avec un résultat exact et repli CPU désactivé.

`scripts/probe_macos_network.py` démarre des serveurs HTTP, HTTPS et DNS UDP sur loopback. Le certificat TLS est éphémère et vérifié par le client pour l'adresse IP 127.0.0.1. Sa clé privée reste hors des entrées du diagnostic. Le serveur DNS répond localement sans transmettre de requête. Les trois opérations réussissent sans profil et sont refusées avec EPERM/EACCES sous le profil, dans le processus et son enfant.

Le test DNS envoie une question brute au serveur local. Il ne valide pas l'absence de requêtes indirectes émises par le résolveur système macOS. Le test HTTPS valide la pile TLS locale et le refus de sa connexion sous le profil. Ces diagnostics ne mesurent pas les octets sortants sur les interfaces physiques.

```bash
python3 -B -m scripts.probe_macos_worker
python3 -B -m scripts.probe_macos_network
```

## Audit Mach et cycle de vie du worker

Le refus global de `mach-lookup` a initialement provoqué l'échec du calcul MPS. Le journal macOS a identifié le refus de `com.apple.MTLCompilerService`. Une exception portant exactement sur ce nom permet de nouveau le calcul MPS. Le service Metal reste donc un canal IPC autorisé dont les capacités indirectes doivent être évaluées.

Le premier nom testé pour le résolveur, `com.apple.mDNSResponder`, était absent du témoin et a produit un état inconnu. La configuration locale `/System/Library/LaunchDaemons/com.apple.mDNSResponder.plist` déclare `com.apple.dnssd.service`. Le diagnostic a été corrigé pour interroger ce nom.

`scripts/probe_macos_ipc.py` compare les recherches de `com.apple.dnssd.service` et de `com.apple.cfprefsd.agent`. Les deux réussissent dans le témoin et sont refusées avec le code Mach 1100 sous le profil. Le socket Unix local contrôlé réussit dans le témoin et est refusé avec EPERM/EACCES sous le profil. Ces résultats sont reproduits dans l'enfant. Le test porte sur l'accès aux ports de service, sans envoyer de message DNS au résolveur système.

`scripts/probe_macos_lifecycle.py` confirme sur le Mac trois scénarios distincts : annulation demandée après démarrage d'un descendant, expiration du délai et perte de protection simulée. Dans chaque cas, une exception explicite est levée et l'activité du fichier de battement du descendant cesse après l'arrêt du groupe de processus. Ce test ne couvre pas un descendant hostile qui sortirait de son groupe avec une nouvelle session.

```bash
python3 -B -m scripts.probe_macos_ipc
python3 -B -m scripts.probe_macos_lifecycle
```

Les autres services hérités, les droits Mach déjà ouverts, les communications IOKit, les possibilités indirectes du service Metal et les mécanismes de sortie du groupe de processus restent à évaluer. Les tests ne justifient pas de déclarer une protection globale validée. Le contrôle préalable conserve son refus par défaut.

## Alternatives étudiées

LuLu documente des règles sortantes par programme ainsi que des exemptions pour les programmes Apple, les applications installées et le trafic UDP port 53. Leur configuration et la couverture des descendants doivent être vérifiées sur le poste avant de retenir cette solution. [Documentation LuLu](https://objective-see.org/products/lulu.html)

Little Snitch documente l'identification des processus et les règles de connexion, ainsi qu'un outil en ligne de commande. Une intégration doit vérifier les commandes disponibles, les droits requis et le suivi de la politique active. [Règles Little Snitch](https://help.obdev.at/littlesnitch7/rules-edit), [outil en ligne de commande](https://help.obdev.at/littlesnitch7/admin-command-line)
