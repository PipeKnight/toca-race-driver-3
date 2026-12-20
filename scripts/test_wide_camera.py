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
    def invoke(self, wide, legacy, video="NTSC", scale="2"):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            compiler = root / "clang++.exe"
            exe = root / "ps2run.exe"
            args = SimpleNamespace(Replay=None, RoadAmericaDirectory=None, DtmModDirectory=None,
                                   SetupDirectory=root, DataDirectory=root / "player",
                                   WindowSize="3440x1440", Widescreen=legacy, WideCamera=wide,
                                   Fullscreen=False, Headless=False, NoSave=True, FrameLimit=0,
                                   RenderScale=scale, ControllerLayout=None, VSync="auto")
            identity = dict(serial="TEST", version="1", video=video)
            with patch.dict(os.environ, {
                    "PS2_SCALE": "2" if scale == "auto" else scale,
                    "PS2_AUTO_SCALE": "1" if scale == "auto" else "0",
                    "PS2_WINDOW_SIZE": "3440x1440"}, clear=True), patch.object(subprocess, "run") as process, \
                    patch.object(subprocess, "CREATE_NO_WINDOW", 0, create=True), \
                    contextlib.redirect_stdout(io.StringIO()):
                process.return_value.returncode = 0
                runner["start_runner"](args, root / "local.iso", compiler, exe,
                                       root / "cache", "TEST", video == "PAL", False)
            return process.call_args.args[0], process.call_args.kwargs["env"]

    def test_report_uses_only_an_unambiguous_new_session(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            logs = root / "logs"
            logs.mkdir()
            (logs / "ps2run_old.log").write_bytes(b"[video] render 1x 512x448")
            before = runner["runner_logs"](root)
            env = {"PS2_AUTO_SCALE": "1", "PS2_SCALE": "2"}
            with contextlib.redirect_stdout(io.StringIO()) as output:
                runner["report_new_session"](root, before, env)
                (logs / "ps2run_new.log").write_bytes(b"[video] cadence 60Hz 2x 1024x896 59.9")
                runner["report_new_session"](root, before, env)
                (logs / "ps2run_other.log").touch()
                runner["report_new_session"](root, before, env)
            self.assertEqual(output.getvalue(), "[report] requested-scale=auto "
                             "refresh-2x=1024x896/59.9of60Hz/n=1\n")

    def test_scale_does_not_change_guest_clock(self):
        for video in ("NTSC", "PAL"):
            for option in ("1", "2", "auto"):
                with self.subTest(video=video, option=option):
                    cmd, env = self.invoke(True, False, video, option)
                    self.assertEqual("--pal" in cmd, video == "PAL")
                    self.assertEqual(env["PS2_SCALE"], "2" if option == "auto" else option)
                    self.assertEqual(env["PS2_AUTO_SCALE"], "1" if option == "auto" else "0")

    def test_measure_separate_presentation_peaks(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "video.log"
            log.write_bytes(b"[present] submitting and presenting a picture took 951 ms (slow 2)\n"
                            b"[present] submit 750.2 ms, present 0.1 ms\n"
                            b"[present] submit 1.0 ms, present 950.0 ms\r\n"
                            b"[present] submit 850.0 ms, present 1400.0 ms private\n")
            with contextlib.redirect_stdout(io.StringIO()) as output:
                runner["report_video"](log, None)
            self.assertEqual(output.getvalue(), "[report] sampled-submit-present-ms=951 "
                             "sampled-submit-ms=750.2 sampled-present-ms=950.0\n")

    def test_optional_poll_and_tempo_diagnostics(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "video.log"
            log.write_bytes(b"[hitch] SDL_PollEvent took 120.2 ms (it returned nothing, event type 0x0)\n"
                            b"[hitch] SDL_PollEvent took 555.0 ms (it returned nothing, event type 0x0) private\n"
                            b"[audio] stretching: 29.93 s of game sound played as 30.70 s, 5.06 s of that stretched "
                            b"(slowest tempo x5.00; 0.00 s at the limit of x8.0, where it runs dry like without stretching)\n")
            with contextlib.redirect_stdout(io.StringIO()) as output:
                runner["report_video"](log, None)
            self.assertEqual(output.getvalue(), "[report] sampled-poll-ms=120.2 audio-stretched-s=5.06\n")

    def test_refresh_samples_by_observed_scale(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "video.log"
            log.write_bytes(b"[video] cadence 50Hz 2x 1024x1024 32.0\n"
                            b"[video] cadence 50Hz 2x 1024x1024 30.0\n"
                            b"[video] cadence 50Hz 2x 1024x1024 12.0\n"
                            b"[video] cadence 50Hz 1x 512x448 11.0\n"
                            b"[video] cadence 50Hz 1x 512x512 49.9\r\n"
                            b"[video] cadence 50Hz 1x 512x512 0.1 private\n"
                            b"[video] cadence 90Hz 4x 2048x2048 60.0\n")
            with contextlib.redirect_stdout(io.StringIO()) as output:
                runner["report_video"](log, "auto")
            self.assertEqual(output.getvalue(), "[report] requested-scale=auto "
                             "refresh-1x=512x512/49.9of50Hz/n=1 "
                             "refresh-2x=1024x1024/30.0of50Hz/n=3 sampled-low-2x=12.0\n")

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
