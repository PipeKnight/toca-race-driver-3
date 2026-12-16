"""Exercise the prepared launcher without a disc, compiler or controller."""

import contextlib
import io
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


runner = runpy.run_path(str(Path(__file__).with_name("Run-PreparedWindows.py")))


class CameraLauncherTests(unittest.TestCase):
    def invoke(self, wide, legacy):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            compiler = root / "clang++.exe"
            exe = root / "ps2run.exe"
            args = SimpleNamespace(Replay=None, RoadAmericaDirectory=None, DtmModDirectory=None,
                                   SetupDirectory=root, DataDirectory=root / "player",
                                   WindowSize="3440x1440", Widescreen=legacy, WideCamera=wide,
                                   Fullscreen=False, Headless=False, NoSave=True, FrameLimit=0,
                                   RenderScale="2", ControllerLayout=None, VSync="auto")
            identity = dict(serial="TEST", version="1", video="NTSC")
            with patch.dict(os.environ, {"PS2_SCALE": "2", "PS2_WINDOW_SIZE": "3440x1440"}, clear=True), patch.object(subprocess, "run") as process, \
                    patch.object(subprocess, "CREATE_NO_WINDOW", 0, create=True), \
                    contextlib.redirect_stdout(io.StringIO()):
                process.return_value.returncode = 0
                runner["start_runner"](args, root / "local.iso", compiler, exe,
                                       root / "cache", "TEST", False, False)
            return process.call_args.args[0], process.call_args.kwargs["env"]

    def test_expanded_camera_keeps_render_scale_independent(self):
        command, env = self.invoke(True, False)
        self.assertIn("--widescreen", command)
        self.assertEqual(env["PS2_WIDE_CAMERA"], "1")
        self.assertEqual(env["PS2_SCALE"], "2")
        self.assertEqual(env["PS2_WINDOW_SIZE"], "3440x1440")

    def test_output_size_and_legacy_flag_do_not_opt_in(self):
        for legacy in (False, True):
            with self.subTest(legacy=legacy):
                command, env = self.invoke(False, legacy)
                self.assertEqual("--widescreen" in command, legacy)
                self.assertNotIn("PS2_WIDE_CAMERA", env)
