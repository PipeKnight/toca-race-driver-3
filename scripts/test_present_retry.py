from pathlib import Path
import runpy
import tempfile
import unittest

launcher = runpy.run_path(str(Path(__file__).with_name("Run-PreparedWindows.py")))
retry = launcher["display_recovery"]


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
        self.assertEqual(retry({self.log}, {}), "vulkan")
        self.log.write_bytes(self.header + b"x\n" * 300000 +
                             b"[present] getting the next screen picture: status Success after 1100 ms (problem 1)\n")
        self.assertTrue(retry({self.log}, {}))

    def test_mid_session_stall_spanning_a_buffer(self):
        padding = b"x" * (262144 - len(self.header) - 13)
        self.log.write_bytes(self.header + padding + b"\n" + self.stall + b"x\n" * 300000)
        self.assertEqual(retry({self.log}, {}), "vulkan")
        self.log.write_bytes(self.header + padding + self.stall)
        self.assertFalse(retry({self.log}, {}))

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

    def test_second_blocked_backend_uses_sdl_only_once(self):
        configure = launcher["configure_display"]
        env = {}
        self.assertEqual(configure({self.log}, env), "vulkan")
        self.assertNotIn("PS2_SDL_RENDERER", env)
        vk = b"[env] PS2_ variables set: PS2_TOCA_RETRY_VULKAN=1\n" + self.header.replace(b"Direct3D 12", b"Vulkan")
        self.log.write_bytes(vk + self.stall)
        env = {"PS2_SCALE": "4", "PS2_GPU_SUBMIT_THREAD": "0"}
        self.assertEqual(configure({self.log}, env), "sdl")
        self.assertEqual(env["PS2_SDL_RENDERER"], "1")
        self.assertEqual(env["PS2_GPU_SUBMIT_THREAD"], "0")
        self.assertEqual(env["SDL_RENDER_DRIVER"], "direct3d11")
        for override in ({"PS2_TOCA_SDL_PRESENT":"0"}, {"PS2_TOCA_SDL_PRESENT":"1"},
                         {"PS2_GPU_BACKEND":"vulkan"}, {"PS2_SCALE":"8"},
                         {"PS2_LOW_SPEC_PROFILE":"low-spec"}, {"SDL_RENDER_DRIVER":"opengl"},
                         {"PS2_TOCA_RETRY_VULKAN":"0"}, {"PS2_ONE_THREAD":"1"}):
            before = override.copy()
            self.assertFalse(configure({self.log}, override))
            self.assertEqual(before, override)
        for data in (vk, vk.replace(b"WebGPU", b"SDL") + self.stall,
                     vk.replace(b"the default on Windows", b"asked for by PS2_GPU_BACKEND") + self.stall):
            self.log.write_bytes(data)
            self.assertFalse(configure({self.log}, {}))
