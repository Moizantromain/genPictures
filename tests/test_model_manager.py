"""Tests d'intégrité sur des SafeTensors minimaux construits localement."""

import hashlib
import json
import struct
import tempfile
import unittest
from pathlib import Path

from backend.app.models.manager import ModelError, ModelManager, manifest_files


class ModelManagerTests(unittest.TestCase):
    """Couvre le cycle persistant et les refus avant approbation."""

    def setUp(self):
        """Crée un tenseur F32 de quatre octets sans dépendance d'inférence."""
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.source = self.root / "source"
        self.source.mkdir()
        header = json.dumps({"x": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]}}).encode()
        header += b" " * (-len(header) % 8)
        self.data = struct.pack("<Q", len(header)) + header + struct.pack("<f", 1.0)
        self.file = self.source / "model.safetensors"
        self.file.write_bytes(self.data)
        self.manifest = {"schema_version": 1, "id": "test-model", "files": [
            {"path": self.file.name, "format": "safetensors",
             "sha256": hashlib.sha256(self.data).hexdigest(), "hash_source": "fixture locale autorisée"}
        ]}
        self.manager = ModelManager(self.root / "storage")

    def test_import_verify_approve_and_reopen(self):
        self.manager.import_local(self.manifest, self.source)
        self.assertEqual(self.manager.list_models()[0]["status"], "quarantined")
        self.manager.verify("test-model")
        self.assertEqual(self.manager.list_models()[0]["status"], "verified")
        reopened = ModelManager(self.root / "storage")
        self.assertEqual(reopened.list_models()[0]["status"], "verified")
        reopened.verify("test-model")

    def test_unsigned_approval_rejected(self):
        self.manager.import_local(self.manifest, self.source)
        with self.assertRaises(ModelError):
            self.manager.verify("test-model", approve=True)
        self.assertFalse((self.root / "storage/approved/test-model").exists())

    def test_modified_file_rejected(self):
        self.manager.import_local(self.manifest, self.source)
        stored = self.root / "storage/quarantine/test-model/model.safetensors"
        stored.write_bytes(b"corrupt")
        with self.assertRaises(ModelError):
            self.manager.verify("test-model")
        self.assertEqual(self.manager.list_models()[0]["status"], "rejected")

    def test_invalid_format_with_matching_hash_rejected(self):
        self.file.write_bytes(b"not a tensor")
        self.manifest["files"][0]["sha256"] = hashlib.sha256(self.file.read_bytes()).hexdigest()
        self.manager.import_local(self.manifest, self.source)
        with self.assertRaises(ModelError):
            self.manager.verify("test-model")

    def test_unsafe_paths_rejected(self):
        for path in ("../model.safetensors", "/model.safetensors", "a/../model.safetensors", "a\\model.safetensors", "./model.safetensors"):
            with self.subTest(path=path), self.assertRaises(ModelError):
                self.manifest["files"][0]["path"] = path
                manifest_files(self.manifest)

    def test_source_symlink_rejected(self):
        self.file.unlink()
        target = self.root / "other.safetensors"
        target.write_bytes(self.data)
        self.file.symlink_to(target)
        with self.assertRaises(ModelError):
            self.manager.import_local(self.manifest, self.source)
        self.assertEqual(self.manager.list_models(), [])

    def test_duplicate_import_does_not_overwrite(self):
        self.manager.import_local(self.manifest, self.source)
        with self.assertRaises(ModelError):
            self.manager.import_local(self.manifest, self.source)

    def test_missing_and_additional_file_rejected(self):
        self.manager.import_local(self.manifest, self.source)
        stored = self.root / "storage/quarantine/test-model/model.safetensors"
        stored.unlink()
        with self.assertRaises(ModelError):
            self.manager.verify("test-model")
        stored.write_bytes(self.data)
        (stored.parent / "extra.txt").write_text("unexpected")
        with self.assertRaises(ModelError):
            self.manager.verify("test-model")

    def test_forbidden_extension_rejected(self):
        self.manifest["files"][0]["path"] = "model.ckpt"
        with self.assertRaises(ModelError):
            manifest_files(self.manifest)

    def test_project_storage_rejected(self):
        with self.assertRaises(ModelError):
            ModelManager(Path(__file__).resolve().parents[1] / "runtime")

    def test_invalid_id_and_hash_rejected(self):
        self.manifest["id"] = "../escape"
        with self.assertRaises(ModelError):
            manifest_files(self.manifest)
        self.manifest["id"] = "valid"
        self.manifest["files"][0]["sha256"] = "unknown"
        with self.assertRaises(ModelError):
            manifest_files(self.manifest)
