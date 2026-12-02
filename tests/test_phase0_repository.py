"""Contrôles du socle documentaire et des exclusions sensibles de la phase 0."""

import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class PhaseZeroRepositoryTests(unittest.TestCase):
    """Vérifie les garanties minimales du dépôt avant la phase 1."""

    def test_required_documents_exist(self) -> None:
        """Les décisions de phase 0 doivent rester versionnées avec le projet."""
        required_documents = (
            "README.md",
            "history.md",
            "docs/environment-inventory.md",
            "docs/threat-model.md",
            "docs/macos-architecture.md",
            "docs/security-test-plan.md",
            "docs/phase-1-plan.md",
            "registry/models.lock.json",
        )

        for relative_path in required_documents:
            with self.subTest(path=relative_path):
                self.assertTrue((PROJECT_ROOT / relative_path).is_file())

    def test_gitignore_excludes_sensitive_runtime_data(self) -> None:
        """Les catégories de données sensibles doivent être exclues de Git."""
        patterns = set((PROJECT_ROOT / ".gitignore").read_text().splitlines())
        required_patterns = {
            ".venv-*/",
            "runtime/",
            "quarantine/",
            "/models/",
            "media/",
            "results/",
            "logs/",
            ".env",
            "*.key",
            "*.safetensors",
            "*.gguf",
            "*.ckpt",
        }

        self.assertTrue(required_patterns.issubset(patterns))


if __name__ == "__main__":
    unittest.main()

