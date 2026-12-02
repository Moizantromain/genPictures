"""Tests des frontières du profil sans nécessiter l'exécution native macOS."""

import tempfile
import unittest
from pathlib import Path

from backend.app.security.macos_sandbox import build_profile


class MacOSProfileTests(unittest.TestCase):
    """Empêche l'élargissement accidentel des droits d'écriture du diagnostic."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.inputs = self.root / "inputs"
        self.output = self.root / "output"
        self.inputs.mkdir()
        self.output.mkdir()

    def test_overlap_refused(self):
        for output in (self.inputs, self.root):
            with self.subTest(output=output), self.assertRaises(ValueError):
                build_profile([self.inputs], output)

    def test_symbolic_read_root_refused(self):
        alias = self.root / "alias"
        alias.symlink_to(self.inputs)
        with self.assertRaises(ValueError):
            build_profile([alias], self.output)

    def test_broad_output_refused(self):
        with self.assertRaises(ValueError):
            build_profile([], Path.home().resolve())
        with self.assertRaises(ValueError):
            build_profile([], Path("/"))

    def test_paths_quoted_as_data(self):
        source = self.inputs / 'fixture"(allow network*)'
        source.write_text("fixture")
        profile = build_profile([source], self.output)
        self.assertIn('fixture\\"(allow network*)', profile)
        self.assertIn('(deny network*)', profile)

    def test_files_are_literal_and_directories_are_subpaths(self):
        source = self.inputs / "fixture"
        source.write_text("fixture")
        profile = build_profile([source], self.output)
        self.assertIn(f'(literal "{source}")', profile)
        self.assertIn(f'(allow file-read* file-write* (subpath "{self.output}"))', profile)

    def test_mach_access_limited_to_metal(self):
        profile = build_profile([self.inputs], self.output)
        self.assertIn("(deny mach-lookup)", profile)
        self.assertIn('(allow mach-lookup (global-name "com.apple.MTLCompilerService"))', profile)
        self.assertNotIn('(subpath "/private/etc")', profile)
