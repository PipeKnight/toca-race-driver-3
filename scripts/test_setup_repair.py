"""Exercise the failure path with a private test directory and no disc."""

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
import zipfile
from unittest.mock import patch


@unittest.skipUnless(os.name == "nt", "Windows setup")
class CacheTest(unittest.TestCase):
    def setUp(self):
        source = Path(__file__).with_name("Run-PreparedWindows.py")
        spec = importlib.util.spec_from_file_location("prepare", source)
        self.stage = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.stage)

    def test_optional_shader_compiler_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            backend = Path(tmp)
            runner = backend / 'build/native-[EU]/ps2run.exe'
            runner.parent.mkdir(parents=True)
            source = backend / 'third_party/dxc'
            source.mkdir(parents=True)
            repair = self.stage.repair_shader_compiler
            (source / 'dxcompiler.dll').write_bytes(b'compiler')
            self.assertFalse(repair(backend, runner))
            self.assertFalse(runner.with_name('dxcompiler.dll').exists())
            (source / 'dxil.dll').write_bytes(b'validator')
            runner.with_name('dxil.dll').write_bytes(b'')
            with patch.dict(os.environ, PATH=''):
                self.assertTrue(repair(backend, runner))
            self.assertEqual(runner.with_name('dxil.dll').read_bytes(), b'validator')
            self.assertEqual(runner.with_name('dxcompiler.dll').read_bytes(), b'compiler')
            runner.with_name('dxcompiler.dll').unlink()
            runner.with_name('dxil.dll').write_bytes(b'different')
            os.utime(runner.with_name('dxil.dll'), (1100000000, 1100000000))
            self.assertFalse(repair(backend, runner))
            self.assertFalse(runner.with_name('dxcompiler.dll').exists())
            self.assertEqual(runner.with_name('dxil.dll').read_bytes(), b'different')
            runner.with_name('dxil.dll').write_bytes(b'validator')
            os.utime(runner.with_name('dxil.dll'), (1100000000, 1100000000))
            with patch.object(self.stage.shutil, 'copyfile', side_effect=PermissionError()):
                self.assertFalse(repair(backend, runner))
            self.assertTrue(repair(backend, runner))

    def test_cached_runner_can_repair_missing_or_empty_pthread_without_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            compiler = root / 'bin/clang++.exe'
            compiler.parent.mkdir()
            source = compiler.with_name('libwinpthread-1.dll')
            source.write_bytes(b'pinned')
            runner = root / 'SLES [EU]/ps2run.exe'
            runner.parent.mkdir()
            target = runner.with_name(source.name)
            with patch.dict(os.environ, PATH=''):
                for empty in (False, True):
                    if empty:
                        target.write_bytes(b'')
                    self.stage.ensure_pthread_runtime(compiler, runner)
                    self.assertEqual(target.read_bytes(), source.read_bytes())
                source.unlink()
                self.stage.ensure_pthread_runtime(compiler, runner)
                target.unlink()
                with self.assertRaisesRegex(OSError, 'libwinpthread'):
                    self.stage.ensure_pthread_runtime(compiler, runner)

    def test_regional_reflection_policy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            args = SimpleNamespace(DataDirectory=root, NoSave=True, FrameLimit=0,
                                   Fullscreen=False, Widescreen=False,
                                   RoadAmericaDirectory=None, DtmModDirectory=None)
            for serial, pal, setting in [('SLES-53087', True, ''), ('SLUS-21182', False, ''),
                                         ('SLES-53087', True, '0')]:
                with patch.dict(os.environ, PS2_TOCA_EFU_TIMING=setting), \
                        patch.object(self.stage.subprocess, 'run', return_value=SimpleNamespace(returncode=0)) as run:
                    self.stage.start_runner(args, root / 'test.iso', root / 'clang++.exe',
                                            root / 'ps2run.exe', root, serial, pal, not pal)
                self.assertEqual('--pal' in run.call_args.args[0], pal)
                self.assertEqual(run.call_args.kwargs['env']['PS2_TOCA_EFU_TIMING'], setting or '1')

    def test_pinned_archive_can_restore_incomplete_toolchain_offline(self):
        source = Path(__file__).with_name("PrepareWindows.py")
        spec = importlib.util.spec_from_file_location("tools", source)
        tools = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tools)
        with tempfile.TemporaryDirectory() as tmp:
            root = tools.SUPPORT = Path(tmp)
            archive = root / 'downloads/llvm.zip'
            archive.parent.mkdir()
            with zipfile.ZipFile(archive, 'w') as package:
                package.writestr('bin/clang++.exe', b'compiler')
                package.writestr('bin/libwinpthread-1.dll', b'pinned')
            digest = hashlib.sha256(archive.read_bytes()).hexdigest()
            tool = dict(File=archive.name, SHA256=digest, Probe='bin/clang++.exe')
            tree = hashlib.sha256()
            for filename, payload in [('bin/clang++.exe', b'compiler'), ('bin/libwinpthread-1.dll', b'pinned')]:
                tree.update(filename.encode() + b'\0' + hashlib.sha256(payload).digest())
            tool['TreeSHA256'] = tree.hexdigest()
            (root / 'WindowsTools.json').write_text(json.dumps({'python': {}, 'llvm-mingw': tool}))
            target = root / 'tools/llvm-mingw'
            (target / 'bin').mkdir(parents=True)
            (target / tool['Probe']).write_bytes(b'compiler')
            (target / '.installed').write_text(digest)
            with patch.object(tools.subprocess, 'Popen', side_effect=AssertionError('unexpected download')):
                tools.install_tools(root)
                (target / 'bin/libwinpthread-1.dll').write_bytes(b'broken')
                tools.install_tools(root)
            self.assertEqual((target / 'bin/libwinpthread-1.dll').read_bytes(), b'pinned')

    def test_interrupted_repair(self):
        stage = self.stage
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            vu = root / "vu"
            vu.mkdir()
            marker = vu / ".intro-vu1-v1"
            filename = "12345678-unit.dll"
            marker.write_text(filename, encoding="ascii")
            (vu / filename).touch()
            runner = root / "ps2run.exe"
            runner.write_bytes(b"program")
            with patch.dict(os.environ, PS2_GPU_BACKEND="vulkan"):
                with patch.object(stage.subprocess, "run", side_effect=OSError("test failure")) as start:
                    self.assertFalse(stage.warm_intro_vu("disc", "compiler", runner, root, False))
                    env = start.call_args.kwargs["env"]
            self.assertEqual(env["PS2_GPU_BACKEND"], "vulkan")
            self.assertFalse(marker.exists())
            self.assertFalse(list(root.rglob("*.ps2")))
