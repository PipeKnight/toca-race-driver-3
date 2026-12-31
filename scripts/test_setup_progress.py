"""The tools step of the Windows setup says what it does and survives bad connections and virus scanners."""

import contextlib
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import types
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import PrepareWindows  # noqa: E402

# Stands in for curl: it adds the next bytes of a file to the kept part and ends with a given code.
CURL = """import sys
source, begin, end, code, part = sys.argv[1:]
data = open(source, 'rb').read()[int(begin):int(end)]
open(part, 'ab').write(data)
sys.stderr.write('curl: a test' if int(code) else '')
sys.exit(int(code))"""


class SetupProgressTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.setup = self.root / "setup"
        (self.setup / "tools").mkdir(parents=True)
        self.zip = self.root / "source.zip"
        files = {f"bin/{number:03}.txt": bytes([number]) * 100 for number in range(50)}
        with zipfile.ZipFile(self.zip, "w") as archive:
            for name, contents in files.items():
                archive.writestr(name, contents)
        tree = hashlib.sha256()
        for name, contents in sorted(files.items()):
            tree.update(name.encode() + b"\0" + hashlib.sha256(contents).digest())
        self.size = self.zip.stat().st_size
        self.spec = {"File": "tool.zip", "Url": "https://example.org/tool.zip", "Size": self.size, "Probe": "bin/001.txt",
                     "SHA256": hashlib.sha256(self.zip.read_bytes()).hexdigest(), "TreeSHA256": tree.hexdigest()}
        (self.root / "WindowsTools.json").write_text(json.dumps({"python": {}, "tool": self.spec}), encoding="utf-8")
        self.commands = []

    def install(self, steps, proxies=None, **options):
        """Run the step with the given answers of curl: begin, end, exit code and, where needed, another source."""
        real, steps = subprocess.Popen, iter(steps)

        def curl(command, **kwargs):
            self.commands.append(command)
            begin, end, code, *source = next(steps)
            return real([sys.executable, "-c", CURL, *map(str, (*(source or [self.zip]), begin, end, code)), command[command.index("--output") + 1]], **kwargs)

        clock = types.SimpleNamespace(monotonic=time.monotonic, sleep=lambda seconds: None)
        output = io.StringIO()
        with mock.patch.object(PrepareWindows, "SUPPORT", self.root), mock.patch.object(PrepareWindows, "time", clock), \
                mock.patch.object(PrepareWindows.subprocess, "Popen", curl), mock.patch.dict(os.environ, SystemRoot="C:/Windows"), \
                mock.patch.object(PrepareWindows.urllib.request, "getproxies", lambda: proxies or {}), contextlib.redirect_stdout(output):
            try:
                PrepareWindows.install_tools(self.setup, ["tool"], **options)
            finally:
                self.output = output.getvalue()
        self.assertTrue(PrepareWindows.verified_tree(self.setup / "tools/tool", self.spec))
        self.assertEqual(list((self.setup / "downloads").iterdir()), [])
        self.assertEqual([path.name for path in (self.setup / "tools").iterdir()], ["tool"])

    def test_every_part_is_announced(self):
        self.install([(0, self.size, 0)])
        for text in ("Preparing build tool 1 of 1: tool", "downloading tool, 0.0 of", "unpacking tool, 0 of 50 files", "checking tool, 0 of"):
            self.assertIn(text, self.output)
        self.assertNotIn("progress", self.output)

    def test_a_launcher_gets_rising_progress(self):
        self.install([(0, self.size, 0)], progress=True)
        values = [float(re.match(r"progress (\d\.\d\d) \S", line)[1]) for line in self.output.splitlines()]
        self.assertGreater(len(values), 3)
        self.assertEqual(values, sorted(values))
        self.assertTrue(0.05 <= values[0] and values[-1] <= 0.15, values)

    def test_an_interrupted_download_continues(self):
        self.install([(0, 1000, 28), (1000, 3000, 18), (3000, self.size, 0)])
        self.assertIn("curl: a test", self.output)
        self.assertIn("try 3 of 5", self.output)
        self.assertTrue(all("--continue-at" in command for command in self.commands))

    def test_the_next_start_continues_too(self):
        with self.assertRaises(OSError) as failure:
            self.install([(0, 1000, 28), *[(0, 0, 28)] * 4])
        for text in (self.spec["Url"], "tool.zip", str(self.setup / "downloads")):
            self.assertIn(text, str(failure.exception))
        self.assertEqual((self.setup / "downloads/tool.zip.part").stat().st_size, 1000)
        self.install([(1000, self.size, 0)])

    def test_a_damaged_download_is_repeated_once(self):
        wrong = self.root / "wrong"
        wrong.write_bytes(bytes(self.size))
        self.install([(0, self.size, 0, wrong), (0, self.size, 0)])
        self.assertIn("damaged", self.output)

    def test_a_server_that_cannot_continue(self):
        self.install([(0, 1000, 28), (0, 0, 33), (0, self.size, 0)])

    def test_the_proxy_of_windows(self):
        self.install([(0, 0, 7), (0, self.size, 0)], proxies={"https": "http://proxy.example:8080"})
        self.assertEqual(self.commands[0][1:4], ["--disable", "--proxy", "http://proxy.example:8080"])
        self.assertNotIn("--proxy", self.commands[1])

    def test_a_scanner_that_holds_the_folder(self):
        real, held = Path.rename, []

        def rename(path, target):
            if len(held) < 3:
                held.append(path)
                raise PermissionError(13, "held by a scanner")
            return real(path, target)

        with mock.patch.object(Path, "rename", rename):
            self.install([(0, self.size, 0)])
        self.assertEqual(len(held), 3)


if __name__ == "__main__":
    unittest.main()
