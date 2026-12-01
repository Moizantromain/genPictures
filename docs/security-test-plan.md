# Plan initial des tests de sécurité

## Tests automatisés de phase 1

- Accepter un fichier dont l'empreinte SHA-256 correspond au manifeste.
- Refuser un fichier modifié, manquant ou ajouté sans déclaration.
- Refuser les chemins absolus, les traversées de répertoire et les liens symboliques sortants.
- Refuser les extensions et contenus associés aux formats Pickle.
- Valider SafeTensors et GGUF avant leur promotion.
- Refuser une signature invalide et distinguer l'absence de signature.
- Garantir une promotion atomique sans écrasement silencieux.
- Refuser le chargement d'un modèle non approuvé ou modifié après approbation.
- Empêcher la suppression d'un composant utilisé par une tâche active.
- Vérifier que les journaux ne contiennent ni prompt, ni média, ni secret.

## Tests d'intégration macOS

- Vérifier les permissions en lecture seule des poids approuvés depuis le worker.
- Vérifier le refus d'accès à un fichier personnel factice placé hors des racines autorisées.
- Tester le blocage de HTTP, HTTPS, DNS, TCP, UDP, QUIC et IPv6.
- Répéter les tests depuis un processus enfant du worker.
- Interrompre une tâche lorsque le contrôle réseau obligatoire devient indisponible.
- Vérifier que le tableau de bord distingue connexion tentée, bloquée, établie et couverture inconnue.

## Tests de faisabilité

- Exécuter un calcul MPS sans repli CPU.
- Mesurer la mémoire, le swap et la durée d'une première génération 512 par 512.
- Vérifier l'annulation et la libération des ressources du worker.
- Confirmer que le fonctionnement hors ligne ne provoque aucune installation ou résolution de dépendance.

