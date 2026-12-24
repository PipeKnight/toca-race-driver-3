"""Verify standalone startup with a temporary disc and a recording helper."""
import hashlib
import os
import re
from pathlib import Path
import subprocess
import tempfile
import unittest


@unittest.skipUnless(os.name == "nt", "Windows launcher")
class StandaloneTest(unittest.TestCase):
    def test_reopen_after_success_and_keep_selection_after_failure(self):
        compiler = Path(os.environ["SystemRoot"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
        if not compiler.is_file():
            self.skipTest("Requires the Windows .NET Framework compiler")
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            exe = root / "TocaRecomp-Windows-x64.exe"
            helper = root / "setup/tools/python/python.exe"
            helper.parent.mkdir(parents=True)
            stub = root / "Probe.cs"
            stub.write_text("""
using System;
class Probe {
    static int Main(string[] args) {
        Console.WriteLine(args[Array.IndexOf(args, "-Disc") + 1]);
        return Environment.GetEnvironmentVariable("PROBE_FAIL") == "1" ? 3 : 0;
    }
}
""", encoding="utf-8")
            subprocess.run([compiler, "/nologo", f"/out:{helper}", stub], check=True)
            # Pin the recording helper in this test build only. A changed
            # helper must be rejected before the launcher can execute it.
            integrity = root / "ToolIntegrity.cs"
            source = Path(__file__).with_name("ToolIntegrity.cs").read_text(encoding="utf-8")
            pin = hashlib.sha256(b"python.exe\0" + hashlib.sha256(helper.read_bytes()).digest()).hexdigest()
            integrity.write_text(re.sub(r'"python", "[a-f0-9]{64}"', f'"python", "{pin}"', source), encoding="utf-8")
            subprocess.run([compiler, "/nologo", f"/out:{exe}", "/reference:System.Windows.Forms.dll",
                            "/reference:System.IO.Compression.dll", "/reference:System.IO.Compression.FileSystem.dll",
                            integrity, Path(__file__).with_name("TocaRecomp.cs")], check=True)
            first = root / "first [disc].iso"
            second = root / "second.chd"
            first.touch()
            second.touch()
            remembered = root / "disc-path.txt"

            def launch(*args, fail=False, launcher=False):
                env = dict(os.environ, PROBE_FAIL=str(int(fail)), RECOMPLAUNCHER=str(int(launcher)),
                           RECOMPLAUNCHER_DATA=str(root))
                return subprocess.run([exe, *args], env=env, cwd=root, stdin=subprocess.DEVNULL,
                                      capture_output=True, timeout=15)

            self.assertEqual(launch().returncode, 2)
            self.assertEqual(launch("--help").returncode, 0)
            self.assertEqual(launch("--disc", first, "--setup-only").returncode, 0)
            self.assertEqual(remembered.read_text(encoding="utf-8-sig"), str(first))
            self.assertEqual(launch().returncode, 0)
            self.assertEqual(launch("--disc", second, fail=True).returncode, 3)
            self.assertEqual(launch("--disc", second, launcher=True).returncode, 0)
            self.assertEqual(launch("--disc", second, "--inspect-disc").returncode, 0)
            self.assertEqual(remembered.read_text(encoding="utf-8-sig"), str(first))
            with helper.open("ab") as stream:
                stream.write(b"changed")
            self.assertEqual(launch("--direct", "--disc", first).returncode, 3)
            first.unlink()
            self.assertEqual(launch().returncode, 2)
