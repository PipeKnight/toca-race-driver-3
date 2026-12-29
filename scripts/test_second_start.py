"""A second start while the game runs is refused. The runtime would open it without a memory card."""
from importlib import util
from pathlib import Path
import os
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

SCRIPTS = Path(__file__).resolve().parent
MESSAGE = "The game is already running. Close it before you start it again."


class SecondStartTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)
        self.lock = self.data / "toca-sles-52638.ps2.lock"

    @unittest.skipIf(os.name == "nt", "the start script of Linux and macOS")
    def test_linux(self):
        import fcntl
        text = (SCRIPTS / "AppRun").read_text(encoding="utf-8")
        block = text[text.index("if ((save && !prepare)); then"):]
        block = block[:block.index("\nfi\n") + 4]
        self.assertLess(text.index(block), text.index('exec "$runner"'))

        def start(save=1, prepare=0):
            script = f"set -euo pipefail; die() {{ echo \"$2\"; exit $1; }}; data=$1 serial=sles-52638 save={save} prepare={prepare}\n{block}\necho plays"
            run = subprocess.run(["bash", "-c", script, "bash", str(self.data)], capture_output=True, text=True)
            return run.returncode, run.stdout.strip(), run.stderr

        self.assertEqual(start(), (0, "plays", ""))
        self.assertEqual(start(), (0, "plays", ""))  # the file stays behind, the lock does not
        with self.lock.open("w") as game:
            fcntl.flock(game, fcntl.LOCK_EX)
            self.assertEqual(start(), (3, MESSAGE, ""))
            self.assertEqual(start(save=0), (0, "plays", ""))  # such a start needs no card
            self.assertEqual(start(prepare=1), (0, "plays", ""))
        self.assertEqual(start(), (0, "plays", ""))

    def windows(self):
        spec = util.spec_from_file_location("runner", SCRIPTS / "Run-PreparedWindows.py")
        module = util.module_from_spec(spec)
        with patch.dict(sys.modules, {} if os.name == "nt" else {"msvcrt": MagicMock()}):
            spec.loader.exec_module(module)
        return module

    def test_windows(self):
        module = self.windows()
        args = SimpleNamespace(DataDirectory=self.data, Fullscreen=False, Widescreen=False, NoSave=False, FrameLimit=0,
                               Replay=None, RoadAmericaDirectory=None, DtmModDirectory=None)

        def start():
            with patch.object(module.subprocess, "run", return_value=SimpleNamespace(returncode=0)) as run:
                module.start_runner(args, 'disc.iso', 'cc', 'ps2run.exe', self.data / 'cache', 'SLES-52638', True, False)
            return run.call_args.args[0]

        self.assertIn("--memcard", start())
        self.lock.touch()  # a crash left it behind
        self.assertIn("--memcard", start())
        opened = open

        def held(file, *rest, **more):  # what Windows says while the game holds the file
            if str(file) == str(self.lock):
                raise PermissionError(13, "Permission denied")
            return opened(file, *rest, **more)

        with patch("builtins.open", held):
            with self.assertRaisesRegex(OSError, MESSAGE):
                start()
            args.NoSave = True
            self.assertNotIn("--memcard", start())


if __name__ == "__main__":
    unittest.main()
