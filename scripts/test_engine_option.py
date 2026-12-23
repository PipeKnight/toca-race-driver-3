"""Verify the direct launcher contract and the runner's inherited mixer setting."""
from argparse import Namespace
import json
import os
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class EngineOptionTests(unittest.TestCase):
    def test_launcher_choices(self):
        manifest = json.loads((ROOT / "recomplauncher.json").read_text(encoding="utf-8-sig"))
        option, = [s for s in manifest["settings"] if s["id"] == "engine-cutouts"]
        self.assertEqual(option["in"], "args")
        self.assertEqual([x["args"] for x in option["choices"]], [[], ["--soften-engine-cutouts"]])
        self.assertNotIn("--soften-engine-cutouts", manifest["start"]["args"])
        self.assertNotIn("--soften-engine-cutouts", manifest["prepare"]["args"])

    @unittest.skipUnless(os.name == "nt", "Windows child invocation")
    def test_pal_child(self):
        play = runpy.run_path(str(ROOT / "scripts/Run-PreparedWindows.py"))["start_runner"]
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp)
            args = Namespace(DataDirectory=data, Fullscreen=False, RoadAmericaDirectory=None,
                             DtmModDirectory=None, NoSave=True, Widescreen=False, FrameLimit=0)
            for value in (None, "0", "1"):
                env = {"RECOMPLAUNCHER": "1"}
                if value is not None:
                    env["PS2_TOCA_ENGINE_BLEND"] = value
                with self.subTest(value=value), patch.dict(os.environ, env, clear=True), patch("subprocess.run") as run:
                    run.return_value.returncode = 0
                    play(args, data / "test.iso", "compiler", "runner", data, "SLES-53087", True, False)
                    self.assertIn("--pal", run.call_args.args[0])
                    self.assertEqual(run.call_args.kwargs["env"].get("PS2_TOCA_ENGINE_BLEND"), value)
