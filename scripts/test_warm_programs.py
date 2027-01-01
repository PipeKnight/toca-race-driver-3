"""The setup compiles every vector program of the player's disc (Warm-Programs.py), without a game and without a compiler."""
import contextlib
import importlib.util
import io
import os
import signal
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

spec = importlib.util.spec_from_file_location("programs", Path(__file__).with_name("Warm-Programs.py"))
programs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(programs)


def boot_program():
    """Made-up vector code in the form of a boot program: one module in two upload commands, and data that only looks like a command."""
    idle, end, jump, call, back, branch, stop = (struct.pack("<II", low, 0x2FF | up) for low, up in (
        (0x8000033C, 0), (0x8000033C, 1 << 30), (0x20 << 25, 0), (0x21 << 25, 0), (0x24 << 25, 0), (0x28 << 25, 0), (0x8000033C, 1 << 28)))
    number = struct.pack("<II", 0x21 << 25, 0x2FF | 1 << 31)  # the lower half is a number, not a call
    code = bytearray(idle * 300)
    for place, one in ((2, end), (10, jump), (20, call), (30, back), (40, branch), (50, number), (60, stop), (299, end)):
        code[place * 8:place * 8 + 8] = one
    first = struct.pack("<I", 0x4A000000) + code[:2048] + bytes(4)  # 256 instructions at most in one command
    second = struct.pack("<I", 0x4A000000 | 44 << 16 | 256) + code[2048:]
    noise = struct.pack("<I", 0x4A000000 | 4 << 16) + bytes(range(1, 33))  # looks like a command, but holds no code
    return b"\x7fELF" + first + second + bytes(4) + noise + bytes(64), bytes(code)


class ProgramsTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        runner = root / "backend/build/native-game-1/ps2run"
        disc = root / "backend/games/game-1/disc"
        for path in (runner.parent, disc):
            path.mkdir(parents=True)
        runner.write_bytes(b"runner")
        (disc / "SYSTEM.CNF").write_text("BOOT2 = cdrom0:\\GAME_000.01;1\n")
        (disc / "GAME_000.01").write_bytes(boot_program()[0])
        self.disc = disc
        self.args = SimpleNamespace(disc=root / "disc.iso", runner=runner, compiler=Path("clang++"), cache=root / "cache", program=None, minutes=20, progress=True)
        self.calls = []

    def simulate(self, loaded):
        def run(args, work, log, settings, look):
            self.calls.append(settings)
            self.assertEqual(log.parent, args.cache)
            if "PS2_VU_PREPARE" not in settings:
                return f"[vu-live +0.1s] loaded {loaded} compiled vector programs from 2 files in vu\nstopped after 2 frames\n"
            names = sorted(file.name for file in Path(settings["PS2_VU_PREPARE"]).iterdir())
            self.assertEqual(names, ["0_0000.bin", "1_0020.bin", "2_0060.bin", "3_00B0.bin", "4_0100.bin", "5_01E8.bin"])
            (args.cache / "vu" / "0123abcd-one.so").write_bytes(b"library")
            text = ("[vu-live +0.1s] loaded 1 compiled vector programs from 1 files in vu\n[vu] 5 vector programs to prepare from there, 1 known already\n"
                    "[vu-live +9.0s] 5 new vector programs compiled in 8.0 s (4 with jump targets; generate 0.1, compile 7.0, link 0.9), switched in\n")
            look(text)
            return text + "stopped after 2 frames\n"
        return mock.patch.object(programs, "run", side_effect=run)

    def warm(self):
        with contextlib.redirect_stdout(io.StringIO()) as said:
            programs.warm(self.args)
        return said.getvalue()

    @unittest.skipIf(os.name == "nt", "Windows ends the whole setup at once")
    def test_the_runner_ends_with_the_setup(self):
        self.args.runner.write_text("#!/bin/sh\necho $$ > pid\nsleep 60\n")
        self.args.runner.chmod(0o755)
        step = [sys.executable, "-B", str(Path(programs.__file__).resolve()), "--disc", str(self.args.disc), "--runner", str(self.args.runner),
                "--compiler", "clang++", "--cache", str(self.args.cache), "--progress"]
        for how in ("the step is ended", "the setup above it is killed"):
            with self.subTest(how):
                command = step if how == "the step is ended" else ["/bin/sh", "-c", '"$@"; true', "setup", *step]
                setup = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                end = time.monotonic() + 30
                files = []
                while time.monotonic() < end and not (files and files[0].read_text().strip()):
                    time.sleep(0.05)
                    files = list(self.args.cache.glob("programs-*/pid"))
                runner = int(files[0].read_text())
                setup.terminate() if how == "the step is ended" else setup.kill()
                setup.wait(30)
                end = time.monotonic() + 15
                while time.monotonic() < end and self.alive(runner):
                    time.sleep(0.05)
                gone = not self.alive(runner)
                if not gone:
                    os.killpg(runner, signal.SIGKILL)
                self.assertTrue(gone)

    def alive(self, process):
        try:
            os.killpg(process, 0)
        except ProcessLookupError:
            return False
        return True

    def test_programs_are_found_in_the_boot_program(self):
        program, code = boot_program()
        self.assertEqual(list(programs.modules(program)), [(0, code)])
        found = dict(programs.images(program, 7))
        self.assertEqual(sorted(found), ["10_00B0.bin", "11_0100.bin", "12_01E8.bin", "7_0000.bin", "8_0020.bin", "9_0060.bin"])
        self.assertEqual(set(found.values()), {code.ljust(16384, b"\0")})
        self.assertEqual(list(programs.images(b"")), [])
        for tail in range(1, 9):  # a file of any length
            self.assertEqual(list(programs.modules(program + bytes(tail))), [(0, code)])

    def test_places_behind_a_kick_and_in_registers_are_found(self):
        def module(*changes):
            pairs = [(0x8000033C, 0x2FF)] * 40
            for place, low, *up in changes:
                pairs[place] = (low, up[0] if up else 0x2FF)
            return b"".join(struct.pack("<II", *one) for one in pairs)

        kick, back = 0x800006FC, 0x24 << 25 | 15 << 11
        self.assertEqual(programs.starts(0x400, module((3, kick | 5 << 11), (9, kick, 0x2FF | 1 << 31), (39, kick))), [0x400, 0x420])
        # IADDIU vi15, vi00, place: 0x88 * 8 = 0x440; the second one lies outside, the third goes into a register that no jump uses
        put = [8 << 25 | register << 16 | (place // 8 & 0x7FF) for register, place in ((15, 0x440), (15, 0x800), (14, 0x448))]
        self.assertEqual(programs.starts(0x400, module(*enumerate(put), (38, back))), [0x400, 0x440])
        # BAL vi15 to place 20, which adds 3 to where it returns: 2 + 2 + 3
        call, number, add = 0x21 << 25 | 15 << 16 | 20 - 2 - 1, 0x80000032 | 9 << 16 | 3 << 6, 0x80000030 | 15 << 6 | 15 << 11 | 9 << 16
        self.assertEqual(programs.starts(0, module((0, number), (2, call), (20, add), (38, back))), [0, 4 * 8, 7 * 8])

    def test_a_place_behind_an_empty_pair_is_found(self):
        pairs = [(0x8000033C, 0x2FF)] * 20
        pairs[4] = pairs[5] = pairs[19] = (0, 0)
        self.assertEqual(programs.starts(0x400, b"".join(struct.pack("<II", *one) for one in pairs)), [0x400, 0x430])

    def test_small_modules_are_put_beside_the_large_one(self):
        def pair(low=0x8000033C, up=0x2FF):
            return struct.pack("<II", low, up)

        def jump(kind, here, there):
            return pair(kind << 25 | (there - here - 8) // 8 & 0x7FF)

        end, back = pair(up=0x2FF | 1 << 30), pair(0x24 << 25)
        tables = [jump(0x20, 0, 0x800) + pair(up=up) + end + pair() for up in (0x2FF, 0x2FE)]
        routines = [back + pair(up=up) for up in (0x2FF, 0x2FD)]
        large = jump(0x21, 0x800, 0x100) + pair() + end + pair() * 195 + end + pair()
        lost = jump(0x20, 0x200, 0x3000) + pair() * 3  # jumps to where nothing is ever loaded
        parts = [(0, tables[0]), (0, tables[1]), (0x100, routines[0]), (0x100, routines[1]), (0x200, lost), (0x800, large)]
        program = b"\x7fELF" + b"".join(bytes(4 * (i > 0)) + struct.pack("<I", 0x4A000000 | len(code) // 8 << 16 | start // 8) + code
                                       for i, (start, code) in enumerate(parts))
        self.assertEqual(list(programs.modules(program)), parts)
        found = list(programs.together(parts))
        self.assertEqual(len(found), 6)
        seen = {(place, memory[:32] if place == 0 else b"", memory[0x100:0x110]) for place, memory in found}
        self.assertEqual(seen, {(0x800, b"", one) for one in routines} | {(0, table, one) for table in tables for one in routines})
        self.assertTrue(all(memory[0x800:0x800 + len(large)] == large for _, memory in found))
        names = [name for name, _ in programs.images(program)]
        self.assertEqual([int(name.split("_")[0]) for name in names], list(range(len(names))))
        self.assertEqual(len(names), sum(len(programs.starts(start, code)) for start, code in parts) + 6)

    def test_a_disc_is_prepared_once_and_again_for_another_runner(self):
        with self.simulate(loaded=5):
            said = self.warm()
            self.assertIn("progress 0.98 Preparing the vector programs, 0 of 6, 0 s\n", said)
            self.assertIn("progress 0.98 Preparing the vector programs, 6 of 6, 0 s\n", said)
            self.assertIn("5 vector programs ready, 1 places without a program\n", said)
            self.assertEqual(len(self.calls), 2)
            self.assertEqual(self.warm(), "")
            self.args.runner.write_bytes(b"another runner")
            self.warm()
            self.assertEqual(len(self.calls), 4)
            (self.args.cache / "vu/0123abcd-one.so").unlink()
            self.warm()
            self.assertEqual(len(self.calls), 6)

    def test_a_start_that_loads_less_is_not_called_ready(self):
        with self.simulate(loaded=4), self.assertRaisesRegex(OSError, "loaded 4"):
            self.warm()
        self.assertFalse((self.args.cache / programs.MARKER).exists())
        self.assertTrue((self.args.cache / "vu/0123abcd-one.so").is_file())  # what was finished stays

    def test_a_failed_attempt_does_not_hold_up_the_next_start(self):
        with self.simulate(loaded=4), self.assertRaises(OSError):
            self.warm()
        self.args.progress = False  # an ordinary start of the game
        with self.simulate(loaded=5):
            self.calls.clear()
            self.assertIn("Running the setup again prepares them", self.warm())
            self.assertEqual(self.calls, [])
            self.args.progress = True
            self.assertIn("5 vector programs ready", self.warm())
            self.args.progress = False
            self.assertEqual(self.warm(), "")
        self.assertFalse((self.args.cache / programs.TRIED).exists())

    def test_an_attempt_that_was_cut_off_does_not_hold_up_the_next_start(self):
        self.args.progress = False
        with mock.patch.object(programs, "run", side_effect=SystemExit(143)), self.assertRaises(SystemExit):
            self.warm()
        with self.simulate(loaded=5):
            for start in ("first", "second"):
                with self.subTest(start):
                    self.assertIn("Running the setup again prepares them", self.warm())
                    self.assertEqual(self.calls, [])
            self.args.runner.write_bytes(b"another runner")  # an update tries again by itself
            self.assertIn("5 vector programs ready", self.warm())

    def test_the_program_that_the_runner_was_built_from_is_read(self):
        self.assertEqual(programs.boot_programs(self.args.runner), [self.disc / "GAME_000.01"])
        core = self.disc.parent / "core.elf"  # unpacked from the disc, or chosen by its language selector
        core.write_bytes(b"\x7fELF")
        self.assertEqual(programs.boot_programs(self.args.runner), [core])
        self.assertEqual(programs.boot_programs(self.args.runner, Path("chosen.elf")), [Path("chosen.elf")])

    def test_a_boot_program_without_vector_code_is_no_failure(self):
        (self.disc / "GAME_000.01").write_bytes(b"\x7fELF" + bytes(4096))
        with self.simulate(loaded=0):
            self.assertIn("no vector programs", self.warm())
        self.assertEqual(self.calls, [])

    @unittest.skipUnless(os.name == "posix", "the runner is a shell script here")
    def test_a_runner_that_fails_does_not_pass(self):
        runner = self.args.runner
        self.args.cache.mkdir()
        with tempfile.TemporaryDirectory() as folder:
            for body, fine in (("echo stopped after 2 frames", True), ("echo stopped after 2 frames; exit 1", False), ("echo nothing", False),
                               ("echo '[vu-live] setup did not finish compiling'; echo stopped after 2 frames", False)):
                runner.write_text(f"#!/bin/sh\n{body}\n")
                runner.chmod(0o755)
                with self.subTest(body=body):
                    try:
                        programs.run(self.args, Path(folder), self.args.cache / "log", {}, lambda text: None)
                        passed = True
                    except OSError:
                        passed = False
                    self.assertEqual(passed, fine)

    def test_every_start_script_and_package_has_the_step(self):
        folder = Path(__file__).parent
        names = [name for name in ("AppRun", "Run-Windows.ps1", "Launch-Windows.ps1", "Package-Linux.sh", "New-LinuxAppDir.ps1", "New-WindowsRelease.ps1", "New-WindowsPreview.ps1")
                 if (folder / name).is_file()]
        if not (folder / "Run-Windows.ps1").is_file() and not (folder / "Launch-Windows.ps1").is_file():
            names.append("Run-PreparedWindows.py")
        self.assertGreaterEqual(len(names), 4)
        for name in names:
            self.assertIn("Warm-Programs.py", (folder / name).read_text(encoding="utf-8-sig"), name)


class MessageTests(unittest.TestCase):
    """Programs that are left are no fault of the player and stop nothing."""

    def test_a_step_that_does_not_finish_sounds_calm_and_ends_well(self):
        with tempfile.TemporaryDirectory() as folder:
            cache = Path(folder)
            command = ["Warm-Programs.py", "--disc", "disc.iso", "--runner", str(cache / "gone"), "--compiler", "clang++", "--cache", folder, "--progress"]
            out, err = io.StringIO(), io.StringIO()
            with mock.patch.object(sys, "argv", command), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = programs.main()
            self.assertEqual((code, err.getvalue()), (0, ""))
            self.assertEqual(out.getvalue(), "Some vector programs are left. The game compiles them while it runs.\n")
            self.assertIn("[setup] FileNotFoundError", (cache / "easy-setup-programs.log").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
