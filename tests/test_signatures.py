"""Intégration cryptographique réelle avec des clés éphémères de test."""

import json
import shutil
import subprocess
import unittest
from unittest.mock import patch

from backend.app.models.manager import ModelError, ModelManager
from backend.app.models.signatures import manifest_bytes, verify_signature
from backend.app.security.preflight import require_ready
from tests import test_model_manager


class SignatureTests(unittest.TestCase):
    """Vérifie les signatures réelles et le refus préalable à l'inférence."""

    def setUp(self):
        test_model_manager.ModelManagerTests.setUp(self)

    def make_signature(self):
        """Génère une clé sans mot de passe exclusivement dans le dossier temporaire."""
        if shutil.which("minisign") is None:
            self.skipTest("Minisign requis pour les tests cryptographiques réels")
        secret = self.root / "test.key"
        public = self.root / "test.pub"
        message = self.root / "manifest.json"
        subprocess.run(["minisign", "-G", "-W", "-s", str(secret), "-p", str(public)],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        message.write_bytes(manifest_bytes(self.manifest))
        subprocess.run(["minisign", "-S", "-s", str(secret), "-m", str(message)],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return public.read_text().splitlines()[1], message.with_suffix(".json.minisig").read_bytes()

    def test_signed_approval_and_reverification(self):
        key, signature = self.make_signature()
        manager = ModelManager(self.root / "storage", trusted_key=key)
        manager.import_local(self.manifest, self.source)
        self.assertEqual(manager.export_manifest("test-model"), manifest_bytes(self.manifest))
        manager.verify("test-model", approve=True, signature=signature)
        reopened = ModelManager(self.root / "storage", trusted_key=key)
        reopened.verify("test-model")
        self.assertEqual(reopened.list_models()[0]["status"], "approved")
        # La signature du manifeste ne remplace jamais le contrôle des poids.
        stored = self.root / "storage/approved/test-model/model.safetensors"
        stored.chmod(0o600)
        stored.write_bytes(b"altered")
        with self.assertRaises(ModelError):
            reopened.verify("test-model")

    def test_changed_manifest_or_signature_rejected(self):
        key, signature = self.make_signature()
        changed = json.loads(json.dumps(self.manifest))
        changed["id"] = "different"
        with self.assertRaises(ModelError):
            verify_signature(changed, signature, key)
        with self.assertRaises(ModelError):
            verify_signature(self.manifest, b"invalid", key)

    def test_wrong_trusted_key_rejected(self):
        key, signature = self.make_signature()
        other = self.root / "other.pub"
        subprocess.run(["minisign", "-G", "-W", "-s", str(self.root / "other.key"), "-p", str(other)],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        with self.assertRaises(ModelError):
            verify_signature(self.manifest, signature, other.read_text().splitlines()[1])

    def test_missing_minisign_refuses_verification(self):
        key, signature = self.make_signature()
        with patch("backend.app.models.signatures.shutil.which", return_value=None):
            with self.assertRaises(ModelError):
                verify_signature(self.manifest, signature, key)

    def test_preflight_refuses_unavailable_protections(self):
        with self.assertRaises(ModelError):
            require_ready(self.manager, "test-model")
