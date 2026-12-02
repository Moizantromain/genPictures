"""Empêche de confondre une sortie réussie avec un démarrage GPU complet."""

import subprocess
import unittest

from scripts.probe_comfyui import startup_valid


class ComfyStartupTests(unittest.TestCase):
    def test_success_requires_version_and_gpu(self):
        for log in ("", "Device: cpu\nComfyUI version: 0.47.0",
                    "Device: mps\nComfyUI version: 0.46.0"):
            with self.subTest(log=log):
                self.assertFalse(startup_valid(subprocess.CompletedProcess([], 0, log, ""), "0.47.0"))

    def test_failed_builtin_import_is_not_success(self):
        log = "Device: mps\nComfyUI version: 0.47.0\nIMPORT FAILED"
        self.assertFalse(startup_valid(subprocess.CompletedProcess([], 0, log, ""), "0.47.0"))

    def test_native_error_is_not_success(self):
        log = "Device: mps\nComfyUI version: 0.47.0"
        self.assertFalse(startup_valid(subprocess.CompletedProcess([], 1, log, ""), "0.47.0"))

    def test_gpu_startup_on_stderr(self):
        log = "\x1b[32m[INFO]\x1b[0m Device: mps\nComfyUI version: 0.47.0"
        self.assertTrue(startup_valid(subprocess.CompletedProcess([], 0, "", log), "0.47.0"))
