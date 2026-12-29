"""Windows only: whoever ends only the EXE ends the setup or the game with it. A game that ends by itself leaves the player's editor open.

The real launcher is compiled with made-up support files and a made-up python.exe. No game data. After tests/windows_launcher.py of Battle Gear 3
Recomp (cef1aaa)."""
import ctypes
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
import unittest

SCRIPTS = Path(__file__).resolve().parent
DIRECT = ("Run-PreparedWindows.py", "Inspect-GameDisc.py", "WindowsBackend.json", "recomplauncher.json")  # the files a direct start unpacks
# Started as the setup or the game it starts a second program and waits, or it opens an editor as the game does with keys.ini and ends.
HELPER = r"""
using System; using System.Diagnostics; using System.IO; using System.Reflection; using System.Threading;
static class Helper {
    static void Main(string[] args) {
        string report = Environment.GetEnvironmentVariable("HOLD_REPORT");
        bool second = args.Length == 1 && args[0] == "second", editor = Environment.GetEnvironmentVariable("HOLD_EDITOR") != null;
        if (!second) Process.Start(new ProcessStartInfo(Assembly.GetExecutingAssembly().Location, "second") {UseShellExecute = editor});
        File.WriteAllText(report + (second ? ".2" : ".1"), Process.GetCurrentProcess().Id + "\n");
        if (second || !editor) Thread.Sleep(60000);
        for (int i = 0; i < 200 && !File.Exists(report + ".2"); i++) Thread.Sleep(50);
    }
}"""

# In place of ToolIntegrity.cs, which knows the real tools by their checksums: the made-up python.exe counts as right, and no other tool is asked for.
NO_PINS = r"""
using System.Collections.Generic;
public static class ToolIntegrity {
    public static IEnumerable<string> ToolNames { get { return new[] { "python" }; } }
    public static void CheckRoot(string portable) {}
    public static bool Matches(string root, string name) { return true; }
}"""


@unittest.skipUnless(os.name == "nt", "Windows .NET Framework launcher")
class WindowsEndTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.addClassCleanup(cls.folder.cleanup)
        root = cls.root = Path(cls.folder.name)
        build = (SCRIPTS / "New-WindowsPreview.ps1").read_text(encoding="utf-8")
        sources = [SCRIPTS / name for name in re.findall(r"\$PSScriptRoot '(\w+\.cs)'", build) if name != "ToolIntegrity.cs"]
        (root / "NoPins.cs").write_text(NO_PINS)
        (root / "Helper.cs").write_text(HELPER)
        (root / "Launch-Windows.ps1").write_text(f"& '{root / 'helper.exe'}'\n", encoding="utf-8-sig")
        for name in DIRECT:
            (root / name).write_bytes(b"")
        (root / "disc.iso").write_bytes(b"")
        python = root / "data/setup/tools/python/python.exe"
        python.parent.mkdir(parents=True)
        compiler = Path(os.environ["SystemRoot"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
        for command in (["/out:helper.exe", "Helper.cs"], [f"/out:{python}", "Helper.cs"],
                        [*re.findall(r"/reference:[\w.]+", build), "/reference:System.Drawing.dll", *(f"/resource:{name},support/{name},private" for name in ("Launch-Windows.ps1", *DIRECT)),
                         "/out:launcher.exe", *sources, "NoPins.cs"]):
            subprocess.run([compiler, "/nologo", "/platform:x64", *command], cwd=root, check=True)
        kernel = cls.kernel = ctypes.WinDLL("kernel32")
        kernel.OpenProcess.restype = ctypes.c_void_p
        kernel.WaitForSingleObject.argtypes = kernel.TerminateProcess.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        kernel.CloseHandle.argtypes = [ctypes.c_void_p]

    def start(self, mode, **more):
        """Starts the launcher and waits until both programs behind it have reported. Returns the launcher and the two."""
        report = self.root / f"report-{self.id().rsplit('.', 1)[1]}{mode}"
        program = subprocess.Popen([self.root / "launcher.exe", "--disc", self.root / "disc.iso", "--data-dir", self.root / "data", mode], stdin=subprocess.DEVNULL,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW,
                                   env={**os.environ, "RECOMPLAUNCHER": "1", "HOLD_REPORT": str(report), **more})
        self.addCleanup(program.wait)
        self.addCleanup(program.kill)
        others, end = {}, time.monotonic() + 60
        while len(others) < 2:
            for n in {1, 2} - set(others):
                file = Path(f"{report}.{n}")
                if file.is_file() and file.read_text().endswith("\n"):
                    others[n] = self.kernel.OpenProcess(0x100001, False, int(file.read_text()))  # to wait for it and to end it
                    self.addCleanup(self.kernel.CloseHandle, others[n])
                    self.addCleanup(self.kernel.TerminateProcess, others[n], 1)
            self.assertLess(time.monotonic(), end, f"{len(others)} of 2 programs were started")
            time.sleep(0.05)
        return program, others[1], others[2]

    def gone(self, process, seconds=5):
        return not process or self.kernel.WaitForSingleObject(process, int(1000 * seconds)) == 0

    def test_nothing_outlives_an_ended_exe(self):
        for mode, what in ("--prepare", "setup"), ("--direct", "game"):
            with self.subTest(what=what):
                program, first, second = self.start(mode)
                program.kill()
                program.wait()
                self.assertEqual([self.gone(first), self.gone(second)], [True, True])

    def test_an_editor_stays_open_after_the_game(self):
        program, game, editor = self.start("--direct", HOLD_EDITOR="1")
        self.assertEqual(program.wait(60), 0)
        self.assertTrue(self.gone(game))
        self.assertFalse(self.gone(editor, 2))


if __name__ == "__main__":
    unittest.main()
