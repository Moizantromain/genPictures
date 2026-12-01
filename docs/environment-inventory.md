# Inventaire de l'environnement cible

Date du relevé : 1 décembre 2026.

## Matériel

| Élément | Valeur vérifiée |
|---|---|
| Machine | Mac mini Apple Silicon |
| Puce | Apple M2 Pro |
| Mémoire unifiée | 16 Go |
| Architecture | arm64 |
| Espace disponible au relevé | 68 Gio sur le volume de données |

## Logiciels

| Élément | Version vérifiée |
|---|---|
| macOS | 27.0, build 26A428 |
| Python | 3.12.8 |
| Git | 2.50.0 |
| Node.js | 22.22.0 |
| npm | 10.9.4 |
| RTK | 1.3.0 |
| NumPy | 2.5.5 |
| PyTorch | 2.15.0 |

## Validation MPS

PyTorch est installé dans l'environnement local `.venv-mps`. Le backend MPS est compilé et disponible. Une multiplication de matrices a été exécutée sur `mps:0` avec le repli CPU désactivé. Le résultat obtenu correspondait au résultat attendu.

Le test MPS doit être exécuté hors de la sandbox Codex, car celle-ci ne donne pas accès au GPU Metal. Ce comportement décrit la sandbox de développement et ne préjuge pas du futur processus d'inférence natif.

## Limites du relevé

- L'espace disque varie avec l'utilisation du poste.
- ComfyUI n'est pas encore installé ni validé.
- Aucun modèle de génération n'a encore été téléchargé ou exécuté.
- La pression mémoire, le swap et la durée d'une génération réelle restent à mesurer.
- Minisign et le mécanisme de contrôle réseau restent à sélectionner et valider.

