"""Prepare or start the native Windows runner for TOCA."""

import argparse
import json
import msvcrt
import os
import runpy
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from contextlib import closing
from pathlib import Path


SUPPORT = Path(__file__).resolve().parent
PREPARE_FIRST = 'Run --prepare with this disc before using --direct.'


def read_identity(disc, backend, config):
    sys.path.insert(0, str(backend / 'scripts'))
    from disc import Image

    inspect = runpy.run_path(str(SUPPORT / 'Inspect-GameDisc.py'))['inspect']
    manifest = json.loads((SUPPORT / 'recomplauncher.json').read_text(encoding='utf-8-sig'))
    serials = manifest['inputs'][0]['check']['ids']
    image = Image(str(disc))
    with closing(image.file):
        return inspect(image, serials, config['archive'])


def warm_intro_vu(disc, compiler, runner, cache, report_progress):
    vu = cache / 'vu'
    marker = vu / '.intro-vu1-v1'
    libraries = {path.name for path in vu.glob('????????-*.dll') if path.is_file() and path.stat().st_size > 0}
    try:
        if marker.is_file():
            try:
                previous = set(marker.read_text(encoding='ascii').split())
            except UnicodeError:
                previous = set()
            if previous and previous <= libraries:
                return
            marker.unlink(missing_ok=True)

        if report_progress:
            print('progress 0.90 Preparing the introductory race', flush=True)
        cache.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='intro-', dir=cache) as stage:
            work = Path(stage)
            built = work / 'vu'
            # Keep diagnostics and player-specific rendering and input overrides out of this run.
            env = {key: value for key, value in os.environ.items()
                   if not key.upper().startswith(('PS2_', 'SDL_')) or key.upper() in ('PS2_DVD_READER', 'PS2_GPU_BACKEND')}
            env.update(PS2_VU_CXX=str(compiler), PS2_VU_LIVE=str(built),
                       PS2_VU_LIVE_DRAIN='1', PS2_TOCA_EFU_TIMING='1',
                       TEMP=str(work), TMP=str(work))
            # The stock NTSC intro starts on the last lap, with the player already on track.
            command = [str(runner), '--disc', str(disc), '--game-dir', stage,
                       '--no-record', '--frames', '4100',
                       '--press', '300:start:15', '--press', '600:start:15',
                       '--press', '900:start:15', '--press', '1200:start:15',
                       '--axis', '1440:lx:255:18', '--press', '1590:cross:20',
                       '--press', '1750:cross:12', '--axis', '1920:lx:0:12',
                       '--press', '2070:cross:12', '--press', '2320:cross:12',
                       '--press', '2560:cross:12', '--press', '2800:cross:12',
                       '--press', '3060:cross:12', '--press', '3240:cross:360',
                       '--axis', '3370:lx:104:25', '--axis', '3470:lx:151:25']
            log = cache / 'intro-vu1.log'
            with log.open('wb') as output:
                subprocess.run(command, cwd=work, env=env, stdout=output,
                               stderr=subprocess.STDOUT, timeout=180, check=True,
                               creationflags=subprocess.CREATE_NO_WINDOW)
            compiled = sorted(built.glob('????????-*.dll'))
            if not compiled or any(not item.stat().st_size for item in compiled) or 'stopped after 4100 frames' not in log.read_text(encoding='utf-8', errors='replace'):
                raise OSError('The warm-up did not reach the race and produce a VU1 cache.')

            vu.mkdir(exist_ok=True)
            for library in compiled:
                library.replace(vu / library.name)
            committed = work / marker.name
            committed.write_text(''.join(f'{library.name}\n' for library in compiled), encoding='ascii')
            committed.replace(marker)
    except (OSError, UnicodeError, subprocess.SubprocessError) as error:
        print(f'Introductory race warm-up could not finish. Live compilation remains available. {error}',
              file=sys.stderr)


def start_runner(args, disc, compiler, runner, cache, serial, pal, reference):
    data = args.DataDirectory
    temp = data / 'temp'
    temp.mkdir(parents=True, exist_ok=True)
    command = [str(runner), '--disc', str(disc), '--game-dir', str(data),
               '--fullscreen' if args.Fullscreen else '--window']
    if pal:
        command.append('--pal')
    if args.RoadAmericaDirectory:
        command.extend(('--road-america', str(args.RoadAmericaDirectory.resolve(strict=True))))
    if args.DtmModDirectory:
        command.extend(('--dtm-mod', str(args.DtmModDirectory.resolve(strict=True))))
    if not args.NoSave:
        if args.DtmModDirectory:
            card = 'road-america-dtm.ps2' if args.RoadAmericaDirectory else 'dtm-mod.ps2'
        else:
            card = 'road-america.ps2' if args.RoadAmericaDirectory else f'toca-{serial.lower()}.ps2'
        command.extend(('--memcard', str(data / card)))
    if args.Widescreen or getattr(args, "WideCamera", False):
        command.append('--widescreen')
    if args.FrameLimit:
        command.extend(('--frames', str(args.FrameLimit)))

    env = os.environ.copy()
    if getattr(args, "WideCamera", False):
        env["PS2_WIDE_CAMERA"] = "1"
    env.pop("PS2_AUTO_SCALE_MARKER", None)
    if env.get("PS2_AUTO_SCALE") == "1":
        cache.mkdir(parents=True, exist_ok=True)
        marker = cache / ".auto-native"
        env["PS2_SCALE"] = "1" if marker.is_file() else "2"
        if env["PS2_SCALE"] == "2":
            env["PS2_AUTO_SCALE_MARKER"] = str(marker)
    env.update(PS2_VU_CXX=str(compiler), TEMP=str(temp), TMP=str(temp))
    for engine in ('EE', 'VU'):
        name = f'PS2_{engine}_LIVE'
        if not env.get(name):
            env[name] = str(cache / engine.lower())
    if reference and not env.get('PS2_TOCA_EFU_TIMING'):
        env['PS2_TOCA_EFU_TIMING'] = '1'
    if env.get('RECOMPLAUNCHER') == '1' and not env.get('PS2_RECORD'):
        env['PS2_RECORD'] = '0'
    return subprocess.run(command, cwd=data, env=env, check=False).returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('Disc', 'DataDirectory', 'SetupDirectory'):
        parser.add_argument(f'-{name}', type=Path, required=True)
    for name in ('RoadAmericaDirectory', 'DtmModDirectory'):
        parser.add_argument(f'-{name}', type=Path)
    for name in ('Fullscreen', 'Widescreen', 'WideCamera', 'NoSave', 'InspectDisc', 'Direct', 'SetupOnly'):
        parser.add_argument(f'-{name}', action='store_true')
    parser.add_argument('-FrameLimit', type=int, default=0)
    args = parser.parse_args()
    setup = args.SetupDirectory

    try:
        disc = args.Disc.resolve(strict=True)
        folder = disc.is_dir()
        if not folder and disc.suffix.lower() not in ('.iso', '.chd'):
            parser.exit(2, 'Use an ISO, DVD CHD, or folder containing the extracted disc files.\n')
        config = json.loads((SUPPORT / 'WindowsBackend.json').read_text(encoding='utf-8'))
        inspection_backend = setup / f"backend-{config['reference_key']}"
        prepare = None if args.Direct else runpy.run_path(str(SUPPORT / 'PrepareWindows.py'))
        if args.SetupOnly:
            print('progress 0.05 Preparing the local tools', flush=True)
        with (setup / '.toca-setup.lock').open('a+b') as lock:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            if not inspection_backend.is_dir():
                if args.Direct:
                    raise OSError(PREPARE_FIRST)
                prepare['install_tools'](setup)
                prepare['prepare_backend'](setup, inspection_backend, config, reference=True)
            if folder or disc.suffix.lower() == '.chd':
                build = 'dvd-reader-folder' if folder else 'dvd-reader'
                reader = inspection_backend / 'build' / build / 'ps2dvdread.exe'
                if not reader.is_file():
                    if args.Direct:
                        raise OSError(PREPARE_FIRST)
                    prepare['install_tools'](setup)
                    if prepare['build'](setup, inspection_backend, disc, 'disc-inspection', config, reader_only=True):
                        raise OSError('Could not build the local DVD reader.')
                os.environ['PS2_DVD_READER'] = str(reader)
            try:
                identity = read_identity(disc, inspection_backend, config)
            except (OSError, ValueError) as error:
                parser.exit(2, f'Unable to use this disc. {error}\n')

            reference = all(identity[key] == config[f'reference_{key}'] for key in ('serial', 'elf', 'layout'))
            if not reference and (folder or args.RoadAmericaDirectory or args.DtmModDirectory):
                parser.exit(2, 'Extracted folders and overlays require the SLUS-21182 reference layout.\n')
            if args.InspectDisc:
                print(json.dumps(identity))
                return 0

            key = config['reference_key' if reference else 'generic_key']
            game = f"{config['prefix']}-{identity['serial'].lower()}-{identity['elf']}"
            backend = setup / f'backend-{key}'
            directory = backend / 'build' / f'native-{game}'
            runner = directory / 'ps2run.exe'
            compiler = setup / 'tools' / 'llvm-mingw' / 'bin' / 'clang++.exe'
            sdl = directory / 'SDL2.dll'
            marker = directory / '.toca-ready'
            needs_build = not all(path.is_file() for path in (runner, sdl, marker, compiler))
            if needs_build:
                if args.Direct:
                    raise OSError(PREPARE_FIRST)
                prepare['install_tools'](setup)
                prepare['prepare_backend'](setup, backend, config, reference)
                if args.SetupOnly:
                    print(f"progress 0.25 Recompiling {identity['serial']} {identity['version']}", flush=True)
                status = prepare['build'](setup, backend, disc, game, config)
                if status == 2:
                    return 2
                if status:
                    raise OSError(f'The recompilation build exited with code {status}.')
                if not runner.is_file() or not sdl.is_file():
                    raise OSError('The build did not produce the Windows runner and its SDL dependency.')
                marker.write_text(game, encoding='ascii')

            cache = args.DataDirectory / 'cache' / 'runtime' / key / game
            if reference and not args.Direct and (args.SetupOnly or needs_build):
                warm_intro_vu(disc, compiler, runner, cache, args.SetupOnly)

        if args.SetupOnly:
            print('progress 1 Ready to play')
            return 0

        return start_runner(args, disc, compiler, runner, cache, identity['serial'], identity['video'] == 'PAL', reference)
    except (OSError, ImportError, subprocess.SubprocessError, tarfile.TarError, zipfile.BadZipFile) as error:
        parser.exit(3, f'Windows launch failed. {error}\n')


if __name__ == '__main__':
    sys.exit(main())
