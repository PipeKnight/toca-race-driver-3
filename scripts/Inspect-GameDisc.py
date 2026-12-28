"""Identify a player's PS2 DVD without reading or hashing the whole disc."""

import argparse
import hashlib
import json
import re
import sys
from contextlib import closing
from pathlib import Path


def inspect(image, serials, archive):
    entries = {}
    for entry in image.files():
        name, _, sector, length = entry
        name = name.upper()
        # A cut image still starts, and the game waits for ever for what lies behind its end. A copy may lack the padding there.
        if length and sector * 2048 + length > image.size and not name.rpartition('/')[2].startswith('DUMMY'):
            raise ValueError(f'This disc image is incomplete: the DVD ends before {name}. Copy the disc or the image again.')
        if '/' in name:
            continue
        if name in entries:
            raise ValueError(f'More than one root entry is named {name}.')
        entries[name] = (sector * 2048, length)

    def read(name, limit):
        offset, length = entries.get(name, (0, 0))
        if not 0 < length <= limit:
            raise ValueError(f'Missing {name} or unexpected file size.')
        image.file.seek(offset)
        data = image.file.read(length)
        if len(data) != length:
            raise ValueError(f'Could not read all of {name}.')
        return data

    config = bytes(read('SYSTEM.CNF', 16384)).decode('utf-8-sig', errors='replace')
    fields = {}
    for line in config.splitlines():
        key, sep, value = line.partition('=')
        if sep:
            fields.setdefault(key.strip().upper(), []).append(value.strip())
    boots = fields.get('BOOT2', [])
    boot = re.fullmatch(r'cdrom0:[\\/]([A-Z]{4})_(\d{3})\.(\d{2})(?:;1)?', boots[0], re.I) if len(boots) == 1 else None
    if boot is None:
        raise ValueError('SYSTEM.CNF must name one PS2 boot executable in the DVD root.')
    prefix, high, low = boot.groups()
    serial = f'{prefix.upper()}-{high}{low}'
    if serial not in serials:
        raise ValueError(f'{serial} is not a recognized retail PS2 disc for this game.')

    index = read(f'{archive}.DIR', 8 * 1024 * 1024)
    if not any(length and re.fullmatch(fr'{archive}_\d+\.HUG', name)
               for name, (_, length) in entries.items()):
        raise ValueError(f'Missing the {archive} game archives.')
    program = f'{prefix.upper()}_{high}.{low}'
    elf = read(program, 64 * 1024 * 1024)
    if (len(elf) < 52 or elf[:7] != b'\x7fELF\x01\x01\x01'
            or elf[16:20] != b'\x02\x00\x08\x00'):
        raise ValueError(f'{program} is not a 32-bit little-endian MIPS executable.')

    video = fields.get('VMODE', ['PAL' if prefix.upper() == 'SLES' else 'NTSC'])[0].upper()
    if video not in ('PAL', 'NTSC'):
        raise ValueError(f'Unrecognized PS2 video mode {video}.')
    return {
        'serial': serial,
        'version': fields.get('VER', ['unknown'])[0],
        'video': video,
        'program': program,
        'elf': hashlib.blake2b(elf, digest_size=16).hexdigest(),
        'layout': hashlib.blake2b(index, digest_size=16).hexdigest(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('backend', type=Path)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('archive', choices=('RD2', 'RDH'))
    parser.add_argument('disc', type=Path)
    args = parser.parse_args()
    sys.path.insert(0, str(args.backend / 'scripts'))
    from disc import Image

    serials = json.loads(args.manifest.read_text(encoding='utf-8'))['inputs'][0]['check']['ids']
    try:
        image = Image(str(args.disc))
        with closing(image.file):
            print(json.dumps(inspect(image, serials, args.archive)))
    except (OSError, ValueError) as error:
        parser.exit(2, f'Unable to use this disc. {error}\n')


if __name__ == '__main__':
    main()
