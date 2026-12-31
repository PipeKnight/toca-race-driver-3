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
        real = subprocess.Popen

        def curl(command, **options):
            calls.append((command, options))
            return real([sys.executable, "-c", "import sys; open(sys.argv[1], 'wb').write(b'tool')", command[command.index("--output") + 1]], **options)

        spec = {"File": "tool.zip", "Url": "https://example.org/tool.zip", "Size": 4,
                "SHA256": "f08e597f66da6fbc5b14aac6e35aa75ddb93cbb9dbb0f27a7e2ad3ad8e9ef6d6"}
        with tempfile.TemporaryDirectory(prefix=FOLDER) as folder, mock.patch.object(PrepareWindows.subprocess, "Popen", curl), \
                mock.patch.object(PrepareWindows, "verify_archive"), mock.patch.dict(os.environ, SystemRoot="C:/Windows"):
            archive, downloaded = PrepareWindows.verified_tool_archive(Path(folder), "tool", spec, PrepareWindows.Reporter())
            self.assertEqual((archive, downloaded), (Path(folder) / "downloads/tool.zip", True))
            self.assertEqual(archive.read_bytes(), b"tool")
        (command, options), = calls
        self.assertTrue(all(str(part).isascii() for part in command), command)
        self.assertEqual(options["cwd"], archive.parent)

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
