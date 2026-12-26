"""Profile discovery uses disposable paths and never inspects a user's Codex home."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import recovery_home as locator


class Discovery(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.user = Path(folder.name).resolve() / "A B 中文"
        self.default = self.user / ".codex"
        self.override = self.user / "custom profile #1"
        for home in (self.default, self.override):
            home.mkdir(parents=True)
            for name in (locator.DESKTOP, locator.SERVER):
                (home / name).touch()
        env = mock.patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        for key in ("CODEX_HOME", "CODEX_SQLITE_HOME"):
            os.environ.pop(key, None)
        user = mock.patch.object(Path, "home", return_value=self.user)
        user.start()
        self.addCleanup(user.stop)

    def test_default_no_scan_or_content_read(self):
        with mock.patch.object(Path, "open", side_effect=AssertionError), \
                mock.patch.object(Path, "iterdir", side_effect=AssertionError), \
                mock.patch("sqlite3.connect", side_effect=AssertionError):
            self.assertEqual(locator.detect_home(), self.default)

    def test_explicit_home_and_matching_sqlite_override(self):
        os.environ["CODEX_HOME"] = str(self.override)
        self.assertEqual(locator.detect_home(), self.override)
        os.environ["CODEX_SQLITE_HOME"] = str(self.override) + os.sep
        self.assertEqual(locator.detect_home(), self.override)

    def test_never_guess_when_databases_may_be_split(self):
        os.environ["CODEX_SQLITE_HOME"] = str(self.override)
        self.assertIsNone(locator.detect_home())
        os.environ["CODEX_HOME"] = str(self.default)
        self.assertIsNone(locator.detect_home())

    def test_invalid_override_never_falls_back_to_default(self):
        for path in ("", "relative", str(self.user / "missing"), str(self.default / ".." / ".codex")):
            with self.subTest(path=path):
                os.environ["CODEX_HOME"] = path
                self.assertIsNone(locator.detect_home())

    def test_missing_file_directory_and_hard_link(self):
        file = self.default / locator.SERVER
        file.unlink()
        self.assertIsNone(locator.detect_home())
        file.mkdir()
        self.assertIsNone(locator.detect_home())
        file.rmdir()
        os.link(self.override / locator.SERVER, file)
        self.assertIsNone(locator.detect_home())

    def test_unsafe_sidecar_and_access_failure(self):
        sidecar = self.default / (locator.DESKTOP + "-wal")
        sidecar.touch()
        self.assertEqual(locator.detect_home(), self.default)
        os.link(sidecar, self.user / "other")
        self.assertIsNone(locator.detect_home())
        with mock.patch.object(Path, "lstat", side_effect=PermissionError):
            self.assertIsNone(locator.detect_home())

    def test_linked_ancestor_or_database(self):
        alias = self.user.parent / "alias"
        try:
            alias.symlink_to(self.user, target_is_directory=True)
        except OSError as exc:
            self.skipTest(str(exc))
        os.environ["CODEX_HOME"] = str(alias / ".codex")
        self.assertIsNone(locator.detect_home())
        os.environ["CODEX_HOME"] = str(self.default)
        file = self.default / locator.SERVER
        file.unlink()
        file.symlink_to(self.override / locator.SERVER)
        self.assertIsNone(locator.detect_home())

    @unittest.skipUnless(os.name == "nt", "Windows paths")
    def test_windows_unc_and_device_names_are_rejected_before_probe(self):
        with mock.patch.object(Path, "lstat", side_effect=AssertionError):
            for raw in (r"\\server\share\profile", r"\\?\C:\Users\Example\.codex", r"C:relative"):
                os.environ["CODEX_HOME"] = raw
                self.assertIsNone(locator.detect_home())


if __name__ == "__main__":
    unittest.main()
