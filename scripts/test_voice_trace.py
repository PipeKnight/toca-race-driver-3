from pathlib import Path
import runpy
import unittest


trace = runpy.run_path(str(Path(__file__).with_name('Check-VoiceTrace.py')))


class VoiceTrace(unittest.TestCase):
    def test_crossfade_then_missing_group(self):
        samples = []
        for n, pair in enumerate([(130, 0), (0, 128), (0, 0), (0, 1), (255, 0), (0, 0)], 1):
            samples.append(f'[voice] {n} 0.1:00020,2,150,0,{pair[0]} 0.9:00030,2,150,0,{pair[1]} 1.0:00001,2,150,0,500')
        self.assertEqual(list(trace['intervals'](trace['windows'](samples, 0, 0, 11))), [(3, 4), (6, 6)])

    def test_all_quiet_is_not_a_missing_engine(self):
        self.assertEqual(list(trace['intervals']([(1, 0, 0)])), [])

    def test_missing_data_is_not_a_pass(self):
        for lines in ([], ['[voice] 1', '[voice] 3'], ['[voice] 1 truncated']):
            with self.assertRaises(ValueError):
                list(trace['windows'](lines, 0, 0, 11))
