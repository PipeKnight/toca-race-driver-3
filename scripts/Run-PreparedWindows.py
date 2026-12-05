"""Start a prepared TOCA runner using its installed Python toolchain."""

import argparse
import json
import os
import runpy
import subprocess
import sys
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
    for name in ('Fullscreen', 'Widescreen', 'NoSave', 'InspectDisc'):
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
        if not inspection_backend.is_dir():
            raise OSError(PREPARE_FIRST)

        with (setup / '.toca-setup.lock').open('ab'):
            if folder or disc.suffix.lower() == '.chd':
                build = 'dvd-reader-folder' if folder else 'dvd-reader'
                reader = inspection_backend / 'build' / build / 'ps2dvdread.exe'
                if not reader.is_file():
                    raise OSError(PREPARE_FIRST)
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
            directory = setup / f'backend-{key}' / 'build' / f'native-{game}'
            runner = directory / 'ps2run.exe'
            compiler = setup / 'tools' / 'llvm-mingw' / 'bin' / 'clang++.exe'
            if not all(path.is_file() for path in (runner, directory / 'SDL2.dll', directory / '.toca-ready', compiler)):
                raise OSError(PREPARE_FIRST)

        cache = args.DataDirectory / 'cache' / 'runtime' / key / game
        return start_runner(args, disc, compiler, runner, cache, identity['serial'], identity['video'] == 'PAL', reference)
    except (OSError, ImportError) as error:
        parser.exit(3, f'Windows direct launch failed. {error}\n')


if __name__ == '__main__':
    sys.exit(main())
