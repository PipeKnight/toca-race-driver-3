"""Setup in a folder with letters that no single code page of Windows has, such as a user's name on a Windows of another language."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
import PrepareWindows  # noqa: E402

FOLDER = "José Ł Ж"


class LettersTests(unittest.TestCase):
    def test_curl_gets_only_plain_arguments(self):
        """Windows' curl may read its arguments in the old code page. It runs inside the folder and gets a plain file name."""
        calls = []

        def curl(command, **options):
            calls.append((command, options))
            (Path(options.get("cwd") or ".") / command[command.index("--output") + 1]).write_bytes(b"tool")

        spec = {"File": "tool.zip", "Url": "https://example.org/tool.zip", "SHA256": "f08e597f66da6fbc5b14aac6e35aa75ddb93cbb9dbb0f27a7e2ad3ad8e9ef6d6"}
        with tempfile.TemporaryDirectory(prefix=FOLDER) as folder, mock.patch.object(PrepareWindows.subprocess, "run", curl), \
                mock.patch.object(PrepareWindows, "verify_archive"), mock.patch.dict(os.environ, SystemRoot="C:/Windows"):
            stage = Path(folder) / "stage"
            stage.mkdir()
            self.assertEqual(PrepareWindows.verified_tool_archive(Path(folder), stage, spec), stage / "tool.zip")
            self.assertEqual((stage / "tool.zip").read_bytes(), b"tool")
        (command, options), = calls
        self.assertTrue(all(str(part).isascii() for part in command), command)
        self.assertEqual(options["cwd"], stage)

    @unittest.skipUnless(os.name == "nt", "Windows' own curl")
    def test_a_tool_is_downloaded_and_unpacked_there(self):
        spec = json.loads((SCRIPTS / "WindowsTools.json").read_text(encoding="utf-8"))["ninja"]
        with tempfile.TemporaryDirectory(prefix=FOLDER) as folder:
            setup = Path(folder)
            (setup / "tools").mkdir()
            # The way up to v1.1.3, only to show what this curl does with the whole path.
            old = subprocess.run([Path(os.environ["SystemRoot"]) / "System32/curl.exe", "--disable", "--fail", "--location", "--silent", "--show-error",
                                  "--output", setup / "old.zip", spec["Url"]], capture_output=True)
            print(f"\nthe whole path as an argument: exit code {old.returncode}, file there: {(setup / 'old.zip').is_file()}, "
                  f"{ascii(old.stderr.decode(errors='replace').strip()[:200])}", flush=True)
            PrepareWindows.install_tools(setup, repair={"ninja"})
            self.assertTrue(PrepareWindows.verified_tree(setup / "tools/ninja", spec))


if __name__ == "__main__":
    unittest.main()
