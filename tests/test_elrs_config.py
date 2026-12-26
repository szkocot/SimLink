"""Local configuration regression tests; never use a real binding phrase."""
import contextlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import elrs_config

PHRASE = 'Synthetic Test Phrase 42 '


class LocalConfiguration(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        self.path = self.home / '.config' / 'simlink' / 'elrs-binding.json'

    def test_exact_value_and_permissions(self):
        elrs_config.save_binding(self.path, PHRASE)
        self.assertEqual(elrs_config.load_binding(self.path), PHRASE)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.path.parent.stat().st_mode & 0o777, 0o700)
        elrs_config.save_binding(self.path, 'Different Synthetic Phrase')
        self.assertEqual(elrs_config.load_binding(self.path), 'Different Synthetic Phrase')
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_invalid_missing_and_no_fallback(self):
        with self.assertRaises(elrs_config.ConfigError):
            elrs_config.load_binding(self.path)
        for value in ('', ' ', 'invalid\nphrase', 'invalid\x00phrase'):
            with self.subTest(value=repr(value)), self.assertRaises(elrs_config.ConfigError):
                elrs_config.save_binding(self.path, value)
        self.assertFalse(self.path.exists())
        elrs_config.save_binding(self.path, PHRASE)
        self.path.write_text('{"schema_version": 1, "elrs_binding_phrase":')
        with self.assertRaises(elrs_config.ConfigError) as err:
            elrs_config.load_binding(self.path)
        self.assertNotIn(PHRASE, str(err.exception))

    def test_no_repository_or_insecure_config(self):
        repo = self.home / 'checkout'
        repo.mkdir()
        (repo / '.git').mkdir()
        with self.assertRaises(elrs_config.ConfigError):
            elrs_config.save_binding(repo / 'elrs-binding.json', PHRASE)
        elrs_config.save_binding(self.path, PHRASE)
        self.path.chmod(0o644)
        with self.assertRaises(elrs_config.ConfigError):
            elrs_config.load_binding(self.path)
        self.path.unlink()
        target = self.home / 'other.json'
        target.write_text(PHRASE)
        self.path.symlink_to(target)
        for op in (lambda: elrs_config.load_binding(self.path),
                   lambda: elrs_config.save_binding(self.path, 'new synthetic phrase')):
            with self.assertRaises(elrs_config.ConfigError):
                op()
        self.assertEqual(target.read_text(), PHRASE)

    def test_interactive_confirmation_and_redaction(self):
        out, err = io.StringIO(), io.StringIO()
        with patch.object(elrs_config, 'default_path', return_value=self.path), \
             patch.object(elrs_config, 'hidden_prompt', side_effect=[PHRASE, 'mismatch']), \
             contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(elrs_config.main(['set']), 1)
        self.assertFalse(self.path.exists())
        self.assertNotIn(PHRASE, out.getvalue() + err.getvalue())
        with patch.object(elrs_config, 'default_path', return_value=self.path), \
             patch.object(elrs_config, 'hidden_prompt', side_effect=[PHRASE, PHRASE]), \
             contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(elrs_config.main(['set']), 0)
        self.assertEqual(elrs_config.load_binding(self.path), PHRASE)
        self.assertNotIn(PHRASE, out.getvalue() + err.getvalue())

    def test_cli_check_redaction_and_noninteractive_set(self):
        env = dict(os.environ, HOME=str(self.home))
        command = [sys.executable, str(ROOT / 'tools' / 'elrs_config.py')]
        missing = subprocess.run(command + ['check'], env=env, capture_output=True, text=True)
        self.assertEqual(missing.returncode, 1)
        self.assertIn('not configured', missing.stderr)
        elrs_config.save_binding(self.path, PHRASE)
        result = subprocess.run(command + ['check'], env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertNotIn(PHRASE, result.stdout + result.stderr)
        self.assertIn('not implemented', result.stdout)
        rejected = subprocess.run(command + ['set'], env=env, input='new phrase\nnew phrase\n',
                                  capture_output=True, text=True)
        self.assertEqual(rejected.returncode, 1)
        self.assertEqual(elrs_config.load_binding(self.path), PHRASE)
        self.assertNotIn('new phrase', rejected.stdout + rejected.stderr)
        accidental = subprocess.run(command + ['set', PHRASE], env=env, capture_output=True, text=True)
        self.assertNotEqual(accidental.returncode, 0)
        self.assertNotIn(PHRASE, accidental.stdout + accidental.stderr)


if __name__ == '__main__':
    unittest.main()
