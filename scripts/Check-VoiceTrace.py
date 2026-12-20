"""Find quiet dry-mix intervals in a known SPU2 voice group."""
import argparse
from pathlib import Path
import re


def windows(lines, core, first, last):
    expected = None
    for line in lines:
        if not line.startswith('[voice] '):
            continue
        _, stamp, *voices = line.split()
        stamp = int(stamp)
        if expected is not None and stamp != expected:
            raise ValueError(f'Incomplete voice trace at window {expected}')
        expected = stamp + 1
        peak = 0
        others = 0
        for token in voices:
            m = re.fullmatch(r'([01])\.(\d{1,2}):[0-9A-F]{5},\d+,\d+,\d+,(\d+)', token)
            if not m or int(m[2]) > 23:
                raise ValueError(f'Invalid voice entry at window {stamp}')
            if int(m[1]) == core and first <= int(m[2]) <= last:
                peak = max(peak, int(m[3]))
            else:
                others = max(others, int(m[3]))
        yield stamp, peak, others
    if expected is None:
        raise ValueError('No voice trace found. Use PS2_VOICE_TRACE=1 for the race.')


def intervals(samples, threshold=128):
    start = None
    for stamp, peak, other in samples:
        if peak < threshold and other >= threshold:
            if start is None:
                start = stamp
        elif start is not None:
            yield start, stamp - 1
            start = None
    if start is not None:
        yield start, stamp


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('log', type=Path)
    parser.add_argument('--core', type=int, choices=[0, 1], default=0)
    parser.add_argument('--first', type=int, default=0)
    parser.add_argument('--last', type=int, default=11)
    parser.add_argument('--threshold', type=int, default=128)
    args = parser.parse_args()
    if not 0 <= args.first <= args.last < 24 or args.threshold < 1:
        parser.error('Expected an ordered voice range from 0 to 23 and a positive threshold')
    with args.log.open(encoding='utf-8', errors='replace') as source:
        data = list(windows(source, args.core, args.first, args.last))
    gaps = list(intervals(data, args.threshold))
    print(len(data), 'windows of 100 ms, minimum group peak', min(x[1] for x in data))
    print(len(gaps), 'quiet intervals with another voice audible')
    for start, end in gaps:
        print(f'{(start - 1) / 10:.1f} to {end / 10:.1f} s')


if __name__ == '__main__':
    main()
