import io
import json
import runpy
import unittest
from pathlib import Path


HERE = Path(__file__).parent
inspect_disc = runpy.run_path(str(HERE / 'Inspect-GameDisc.py'))['inspect']
SERIALS = json.loads((HERE.parent / 'recomplauncher.json').read_text(encoding='utf-8'))['inputs'][0]['check']['ids']
ARCHIVE = 'RD2' if 'SLES-52638' in SERIALS else 'RDH'
ELF = b'\x7fELF\x01\x01\x01' + bytes(9) + b'\x02\x00\x08\x00' + bytes(48)


class FixtureDvd:
    def __init__(self, serial, *, elf=ELF, first_sector=0, video=None, archive=ARCHIVE):
        boot = serial.replace('-', '_')
        boot = f'{boot[:-2]}.{boot[-2:]}'
        config = f'BOOT2 = cdrom0:\\{boot};1\r\nVER = 9.99\r\n'
        if video:
            config += f'VMODE = {video}\r\n'
        files = {
            'SYSTEM.CNF': config.encode(),
            boot: elf,
            f'{archive}.DIR': b'game directory',
            f'{archive}_0.HUG': b'archive',
        }
        self.file = io.BytesIO()
        self.entries = []
        for sector, (name, data) in enumerate(files.items(), start=first_sector):
            self.file.seek(sector * 2048)
            self.file.write(data)
            self.entries.append((name, None, sector, len(data)))
        self.size = self.file.tell()

    def files(self):
        return iter(self.entries)


class ProfileTests(unittest.TestCase):
    def test_play_opens_the_game(self):
        # --direct skips our disc picker. RecompLauncher counts this as Straight to Game.
        start = json.loads((HERE.parent / 'recomplauncher.json').read_text(encoding='utf-8'))['start']
        self.assertEqual('game', start['opens'])
        self.assertIn('--direct', start['args'])


class DiscIdentityTests(unittest.TestCase):
    def test_each_listed_serial_can_select_its_own_executable(self):
        for serial in SERIALS:
            with self.subTest(serial=serial):
                result = inspect_disc(FixtureDvd(serial), SERIALS, ARCHIVE)
                self.assertEqual(serial, result['serial'])
                self.assertEqual('9.99', result['version'])
                self.assertEqual('PAL' if serial.startswith('SLES') else 'NTSC', result['video'])

    def test_layout_and_executable_provide_independent_cache_identity(self):
        serial = SERIALS[0]
        original = inspect_disc(FixtureDvd(serial), SERIALS, ARCHIVE)
        relocated = inspect_disc(FixtureDvd(serial, first_sector=17), SERIALS, ARCHIVE)
        revised = inspect_disc(FixtureDvd(serial, elf=ELF + b'changed', video='NTSC'), SERIALS, ARCHIVE)
        self.assertEqual(original, relocated)
        self.assertNotEqual(original['elf'], revised['elf'])
        self.assertEqual(original['layout'], revised['layout'])
        self.assertEqual('NTSC', revised['video'])

    def test_a_cut_image_is_refused_and_one_without_its_padding_is_not(self):
        disc = FixtureDvd(SERIALS[0])
        disc.entries += [('NETGUI/BG.RGB', None, 40, 5000)]
        disc.size = 40 * 2048 + 5000
        inspect_disc(disc, SERIALS, ARCHIVE)
        disc.size -= 1
        with self.assertRaisesRegex(ValueError, 'incomplete.*NETGUI/BG.RGB'):
            inspect_disc(disc, SERIALS, ARCHIVE)
        disc.entries[-1] = ('DUMMY.BIN', None, 40, 5000)
        inspect_disc(disc, SERIALS, ARCHIVE)

    def test_other_titles_and_damaged_discs_are_refused(self):
        with self.assertRaisesRegex(ValueError, 'not a recognized retail'):
            inspect_disc(FixtureDvd('SLUS-00000'), SERIALS, ARCHIVE)
        with self.assertRaisesRegex(ValueError, 'Missing .*DIR'):
            inspect_disc(FixtureDvd(SERIALS[0], archive='OTHER'), SERIALS, ARCHIVE)
        with self.assertRaisesRegex(ValueError, 'not a 32-bit'):
            inspect_disc(FixtureDvd(SERIALS[0], elf=bytes(len(ELF))), SERIALS, ARCHIVE)
        truncated = FixtureDvd(SERIALS[0])
        truncated.size -= 1
        with self.assertRaisesRegex(ValueError, 'DVD ends before'):
            inspect_disc(truncated, SERIALS, ARCHIVE)


if __name__ == '__main__':
    unittest.main()
