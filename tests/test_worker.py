"""Tests du lien entre signatures, exécution et états réels du worker."""

import subprocess
import unittest
from threading import Event
from unittest.mock import patch

from backend.app.jobs.worker import LocalWorker, WorkerBusy
from backend.app.models.manager import ModelError, ModelManager
from backend.app.security.macos_sandbox import ExecutionCancelled
from backend.app.security.preflight import ProtectionStatus
from tests import test_model_manager, test_signatures


class TestProbe:
    """Double réservé aux tests unitaires, sans déclaration de sécurité macOS."""

    def inspect(self):
        return ProtectionStatus(network="enforced", filesystem="enforced")


class WorkerTests(unittest.TestCase):
    def setUp(self):
        test_model_manager.ModelManagerTests.setUp(self)
        self.worker = LocalWorker(self.manager)
        self.cancel = Event()
        self.output = self.root / "output"
        self.output.mkdir()

    def run_worker(self):
        return self.worker.run("test-model", ["trusted-command"], [], [], self.output, self.cancel)

    def approve_fixture(self):
        key, signature = test_signatures.SignatureTests.make_signature(self)
        self.manager = ModelManager(self.root / "storage", trusted_key=key)
        self.manager.import_local(self.manifest, self.source)
        self.manager.verify("test-model", approve=True, signature=signature)
        self.worker = LocalWorker(self.manager, TestProbe())

    def test_unknown_protections_do_not_launch(self):
        with patch("backend.app.jobs.worker.run_diagnostic") as launch:
            with self.assertRaises(ModelError):
                self.run_worker()
            launch.assert_not_called()
        self.assertEqual(self.worker.state, "failed")

    def test_unapproved_model_does_not_launch(self):
        self.manager.import_local(self.manifest, self.source)
        self.worker.probe = TestProbe()
        with patch("backend.app.jobs.worker.run_diagnostic") as launch:
            with self.assertRaises(ModelError):
                self.run_worker()
            launch.assert_not_called()

    def test_cancel_before_start(self):
        self.cancel.set()
        with self.assertRaises(ExecutionCancelled):
            self.run_worker()
        self.assertEqual(self.worker.state, "cancelled")

    def test_busy_worker_refused(self):
        self.worker._active.acquire()
        self.addCleanup(self.worker._active.release)
        with self.assertRaises(WorkerBusy):
            self.run_worker()

    def test_signed_weights_passed_as_individual_read_paths(self):
        self.approve_fixture()
        result = subprocess.CompletedProcess([], 0, "", "")
        with patch("backend.app.jobs.worker.run_diagnostic", return_value=result) as launch:
            self.run_worker()
            allowed = launch.call_args.args[1]
            self.assertEqual(allowed, [self.root / "storage/approved/test-model/model.safetensors"])
        self.assertEqual(self.worker.state, "completed")

    def test_altered_approved_weights_do_not_launch(self):
        self.approve_fixture()
        path = self.root / "storage/approved/test-model/model.safetensors"
        path.chmod(0o600)
        path.write_bytes(b"corrupt")
        with patch("backend.app.jobs.worker.run_diagnostic") as launch:
            with self.assertRaises(ModelError):
                self.run_worker()
            launch.assert_not_called()

    def test_execution_failures_update_state(self):
        self.approve_fixture()
        for error, state in ((ExecutionCancelled(), "cancelled"),
                             (subprocess.TimeoutExpired("fixture", 1), "failed")):
            with self.subTest(state=state):
                with patch("backend.app.jobs.worker.run_diagnostic", side_effect=error):
                    with self.assertRaises(type(error)):
                        self.run_worker()
                self.assertEqual(self.worker.state, state)

    def test_loss_of_protections_aborts(self):
        self.approve_fixture()

        def lose_protections(*args, **kwargs):
            self.worker.probe = None
            kwargs["health_check"]()

        with patch("backend.app.jobs.worker.run_diagnostic", side_effect=lose_protections):
            with self.assertRaises(ModelError):
                self.run_worker()
        self.assertEqual(self.worker.state, "failed")
