"""Exercise the failure path with a private test directory and no disc."""

import importlib.util
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


@unittest.skipUnless(os.name == "nt", "Windows setup")
class CacheTest(unittest.TestCase):
    def test_interrupted_repair(self):
        source = Path(__file__).with_name("Run-PreparedWindows.py")
        spec = importlib.util.spec_from_file_location("prepare", source)
        stage = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(stage)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            vu = root / "vu"
            vu.mkdir()
            marker = vu / ".intro-vu1-v1"
            filename = "12345678-unit.dll"
            marker.write_text(filename, encoding="ascii")
            (vu / filename).touch()
            with patch.dict(os.environ, PS2_GPU_BACKEND="vulkan"):
                with patch.object(stage.subprocess, "run", side_effect=OSError("test failure")) as start:
                    stage.warm_intro_vu("disc", "compiler", "runner", root, False)
                    env = start.call_args.kwargs["env"]
            self.assertEqual(env["PS2_GPU_BACKEND"], "vulkan")
            self.assertFalse(marker.exists())
            self.assertFalse(list(root.rglob("*.ps2")))
