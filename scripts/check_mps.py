"""Vérifie que PyTorch exécute réellement un calcul déterministe avec MPS."""

import sys

import torch


def main() -> int:
    """Retourne un code non nul lorsque le backend MPS est indisponible ou incorrect."""
    if not torch.backends.mps.is_built():
        print("Le PyTorch installé ne contient pas le backend MPS.")
        return 1

    if not torch.backends.mps.is_available():
        print("Le backend MPS est compilé mais inaccessible dans cette session.")
        return 1

    left = torch.tensor([[1.0, 2.0], [3.0, 4.0]], device="mps")
    result = left @ left
    expected = [[7.0, 10.0], [15.0, 22.0]]

    if result.cpu().tolist() != expected:
        print("Le calcul MPS a produit un résultat inattendu.")
        return 1

    print(f"PyTorch {torch.__version__} utilise {result.device} avec succès.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

