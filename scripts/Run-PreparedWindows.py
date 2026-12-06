"""Prepare or start the native Windows runner for TOCA."""

import argparse
import json
import msvcrt
import os
import runpy
import subprocess
import sys
import tarfile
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
    if args.Widescreen:
        command.append('--widescreen')
    if args.FrameLimit:
        command.extend(('--frames', str(args.FrameLimit)))

    env = os.environ.copy()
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
    for name in ('Fullscreen', 'Widescreen', 'NoSave', 'InspectDisc', 'Direct', 'SetupOnly'):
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
            if not all(path.is_file() for path in (runner, sdl, marker, compiler)):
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

        if args.SetupOnly:
            print('progress 1 Ready to play')
            return 0

        cache = args.DataDirectory / 'cache' / 'runtime' / key / game
        return start_runner(args, disc, compiler, runner, cache, identity['serial'], identity['video'] == 'PAL', reference)
    except (OSError, ImportError, subprocess.SubprocessError, tarfile.TarError, zipfile.BadZipFile) as error:
        parser.exit(3, f'Windows launch failed. {error}\n')


if __name__ == '__main__':
    sys.exit(main())
