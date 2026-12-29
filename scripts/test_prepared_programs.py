"""After an update, setup has to notice when the new runner does not take what an older version prepared."""
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


class PreparedProgramsTests(unittest.TestCase):
    def setUp(self):
        with patch.dict(sys.modules, {} if os.name == "nt" else {"msvcrt": SimpleNamespace()}):
            self.module = runpy.run_path(str(Path(__file__).with_name("Run-PreparedWindows.py")))
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.cache = self.folder / "cache"
        (self.cache / "vu").mkdir(parents=True)
        self.runner = self.folder / "ps2run.exe"
        self.runner.write_bytes(b"runner")
        self.names = ["0a1b2c3d-one.dll", "0a1b2c3d-two.dll"]
        for name in self.names:
            (self.cache / "vu" / name).write_bytes(b"library")
        self.starts = 0

    def ask(self, keeps, fails=False):
        def run(command, **options):
            self.starts += 1
            if fails:
                raise subprocess.CalledProcessError(1, command[0])
            offered = Path(options["env"]["PS2_VU_LIVE"])
            self.assertNotEqual(offered, self.cache / "vu")  # copies: the prepared files themselves stay
            self.assertEqual(sorted(file.name for file in offered.iterdir()), self.names)
            if not keeps:
                for file in offered.iterdir():
                    file.unlink()
            return SimpleNamespace(returncode=0)
        with patch.object(subprocess, "run", run), patch.dict(os.environ, {"PS2_VU_LIVE": "elsewhere"}), \
                patch.object(subprocess, "CREATE_NO_WINDOW", 0, create=True):
            return self.module["still_loads"](self.folder / "game.iso", self.folder / "clang++.exe", self.runner, self.cache, self.names)

    def test_a_runner_that_keeps_them_is_asked_once(self):
        self.assertTrue(self.ask(keeps=True))
        self.assertTrue(self.ask(keeps=True))
        self.assertEqual(self.starts, 1)

    def test_a_runner_that_removes_them_needs_new_ones(self):
        self.assertFalse(self.ask(keeps=False))
        self.assertEqual(len(list((self.cache / "vu").iterdir())), 2)
        self.assertFalse(self.ask(keeps=False))

    def test_a_changed_runner_is_asked_again(self):
        self.assertTrue(self.ask(keeps=True))
        self.runner.write_bytes(b"another runner")
        self.assertFalse(self.ask(keeps=False))

    def test_a_runner_that_does_not_start_changes_nothing(self):
        self.assertTrue(self.ask(keeps=True, fails=True))
        self.assertFalse((self.cache / ".easy-setup-loads").exists())


if __name__ == "__main__":
    unittest.main()
