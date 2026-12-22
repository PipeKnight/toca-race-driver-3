from pathlib import Path
import runpy
import tempfile
import unittest

retry = runpy.run_path(str(Path(__file__).with_name("Run-PreparedWindows.py")))["retry_vulkan"]


class RetryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.log = Path(tmp.name) / "ps2run_2026-12-20_00-00-00.log"
        self.header = (b"[gpu] graphics API: Direct3D 12 (the default on Windows; PS2_GPU_BACKEND=vulkan or dx12 picks)\n"
                       b"[window] presenting through WebGPU\n")
        self.stall = b"[present] submitting and presenting a picture took 4603 ms (slow 1)\n"
        self.log.write_bytes(self.header + self.stall)

    def test_submit_and_acquisition(self):
        self.assertTrue(retry({self.log}, {}))
        self.log.write_bytes(self.header + b"x\n" * 300000 +
                             b"[present] getting the next screen picture: status Success after 1100 ms (problem 1)\n")
        self.assertTrue(retry({self.log}, {}))

    def test_manual_choices_and_short_stalls(self):
        for env in ({"PS2_GPU_BACKEND": "dx12"}, {"PS2_TOCA_SDL_PRESENT": "1"},
                    {"PS2_GPU_BACKEND": "vulkan"}, {"PS2_TOCA_RETRY_VULKAN": "0"}):
            self.assertFalse(retry({self.log}, env))
        for head in (self.header.replace(b"Direct3D 12", b"Vulkan"),
                     self.header.replace(b"the default on Windows", b"asked for by PS2_GPU_BACKEND"),
                     self.header + b"[env] PS2_TOCA_RETRY_VULKAN=1\n"):
            self.log.write_bytes(head + self.stall)
            self.assertFalse(retry({self.log}, {}))
        self.log.write_bytes(self.header + self.stall.replace(b"4603", b"999"))
        self.assertFalse(retry({self.log}, {}))

    def test_newest_session_wins(self):
        latest = self.log.with_name("ps2run_2026-12-21_00-00-00.log")
        latest.write_bytes(self.header)
        self.assertFalse(retry({self.log, latest}, {}))
        latest.unlink()
        self.assertFalse(retry({self.log, latest}, {}))
        self.assertFalse(retry(set(), {}))
