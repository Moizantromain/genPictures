# Worker local

`backend/app/jobs/worker.py` relie le registre des modèles signés au lanceur macOS expérimental. Cette interface est réservée à de futurs adaptateurs de workflows approuvés. Elle n'est pas exposée au navigateur.

## Comportement

`LocalWorker.run` reçoit l'identifiant du modèle, la commande interne, les dépendances, les fichiers d'entrée, la sortie dédiée, un `threading.Event` d'annulation et le délai maximal.

Avant le lancement, le worker exige des protections effectives, puis ouvre un accès verrouillé au modèle approuvé. Le gestionnaire revérifie la signature, les empreintes et les formats. Le verrou de registre reste détenu pendant toute l'exécution pour sérialiser les mutations du gestionnaire. Seuls les fichiers de poids déclarés sont ajoutés aux lectures autorisées. Le worker n'obtient aucun accès général au registre ou à ses clés.

Les états sont `idle`, `validating`, `running`, `completed`, `failed` et `cancelled`. Un code de processus non nul produit `failed`. Une annulation produit `cancelled`. Une expiration ou un refus de protection produit `failed` et remonte une exception. Une nouvelle tâche sur une instance déjà occupée est refusée.

Pendant l'exécution, le lanceur vérifie l'annulation, le délai et la politique via le contrôle interne environ toutes les 100 ms. Le même contrôle est réévalué avant de rendre un résultat réussi. Une erreur entraîne la terminaison du groupe de processus et la fermeture des flux. L'annulation pendant la vérification initiale des poids reste à rendre interruptible.

## Vérification

```bash
python3 -m unittest discover -s tests -v
python3 -B -m scripts.probe_macos_lifecycle
```

Les tests unitaires utilisent des signatures réelles sur des fichiers factices et un double de contrôle OS réservé aux tests. L'appel natif est simulé dans ces tests pour isoler les décisions du worker. Les diagnostics macOS exécutent réellement le lanceur avec des processus inoffensifs pour mesurer les permissions, le calcul MPS et les interruptions.

## Limites d'intégration

Aucun adaptateur OS complet n'a encore été validé. `LocalWorker` refuse donc toute tâche avec sa configuration par défaut. Les essais ponctuels ne sont pas automatiquement convertis en statut `enforced`.

Le composant est synchrone. La file persistante, l'intégration ComfyUI, la progression, les événements de sécurité et les sorties volumineuses bornées restent à développer. Les flux du processus restent actuellement en mémoire jusqu'à sa fin. Les processus hostiles changeant de session, les modifications de fichiers par un tiers de même compte et les canaux IPC restants ne sont pas couverts par les garanties actuelles.
