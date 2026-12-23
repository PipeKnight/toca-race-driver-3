from pathlib import Path
import runpy
import tempfile
import unittest

launcher = runpy.run_path(str(Path(__file__).with_name("Run-PreparedWindows.py")))
apply = launcher["retry_vulkan_copy"]


class VulkanCopyTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / "ps2run_2026-12-23_00-00-00.log"
        self.header = (b"[gpu] graphics API: Vulkan (asked for by PS2_GPU_BACKEND)\r\n"
                       b"[window] presenting through WebGPU\r\n")
        self.event = b"[present] submitting and presenting a picture took 6882 ms (slow 1)\r\n"
        self.file.write_bytes(self.header + self.event)
        self.env = {"PS2_GPU_BACKEND": "vulkan", "PS2_SCALE": "2"}

    def test_exact_backend_preserved(self):
        self.assertTrue(apply({self.file}, self.env))
        self.assertEqual(self.env, {"PS2_GPU_BACKEND": "vulkan", "PS2_SCALE": "2",
                                    "PS2_SDL_RENDERER": "1", "SDL_RENDER_DRIVER": "direct3d11"})

    def test_acquire_across_boundary(self):
        padding = b"." * (262144 - len(self.header) - 25)
        self.file.write_bytes(self.header + padding + b"\n[present] getting the next screen picture: "
                              b"status SuccessOptimal after 12001 ms (problem 1)\n" + padding)
        self.assertTrue(apply({self.file}, self.env))

    def test_latest_only(self):
        last = self.file.with_name("ps2run_2026-12-23_10-00-00.log")
        last.write_bytes(self.header.replace(b"WebGPU", b"SDL") + self.event)
        self.assertFalse(apply({self.file, last}, self.env))
        last.unlink()
        self.assertFalse(apply({self.file, last}, self.env))

    def test_guardrails(self):
        for key, value in (("PS2_SCALE", "4"), ("PS2_GPU_BACKEND", "dx12"), ("PS2_GPU_BACKEND", ""),
                           ("PS2_TOCA_SDL_PRESENT", "0"), ("PS2_TOCA_SDL_PRESENT", "1"),
                           ("PS2_TOCA_RETRY_VULKAN", "0"), ("PS2_LOW_SPEC_PROFILE", "low-spec"),
                           ("PS2_ONE_THREAD", "1"), ("SDL_RENDER_DRIVER", "opengl"), ("PS2_SDL_RENDERER", "1")):
            env = {**self.env, key: value}
            self.assertFalse(apply({self.file}, env))
            self.assertEqual(env, {**self.env, key: value})
        for row in (self.header + self.event.replace(b"6882", b"999"),
                    self.header.replace(b"Vulkan", b"Direct3D 12") + self.event,
                    self.header + b"x" + self.event, self.header + b"[hitch] frame 99 took 8900 ms\n"):
            self.file.write_bytes(row)
            self.assertFalse(apply({self.file}, self.env))
