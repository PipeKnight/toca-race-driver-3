"""Check Clio highlights against an identical unmodified run at 1x or 4x."""
import argparse
from pathlib import Path


def load(path):
    with path.open('rb') as f:
        if f.readline().strip() != b'P6':
            raise ValueError(f'Expected a binary PPM at {path}')
        w, h = map(int, f.readline().split())
        if (w, h) not in ((511, 447), (2044, 1788)) or f.readline().strip() != b'255':
            raise ValueError(f'Unexpected frame size or channel depth at {path}')
        pixels = f.read()
        if len(pixels) != w*h*3:
            raise ValueError(f'Invalid raster length at {path}')
        return w, pixels


def region(image, box):
    w, data = image
    x, y, right, bottom = [n * (w // 511) for n in box]
    return b''.join(data[3*(row*w+x):3*(row*w+right)] for row in range(y, bottom))


def white(rgb):
    return sum(r == g == b == 255 for r, g, b in zip(rgb[0::3], rgb[1::3], rgb[2::3])) * 300 / len(rgb)


def check(before, after):
    width = None
    for frame in (7095, 7168, 7280):
        name = f'frame_{frame:05}.ppm'
        a, b = load(before/name), load(after/name)
        if a[0] != b[0] or width not in (None, a[0]):
            raise ValueError('Compare the same scale throughout each run')
        width = a[0]
        for label, box in [('glass', (215, 284, 292, 303)), ('road', (100, 276, 150, 360)),
                           ('sky', (0, 0, 510, 139)), ('gauges', (387, 287, 493, 415))]:
            if region(a, box) != region(b, box):
                raise ValueError(f'{name} changed {label}')
        for label, box in [('hatch', (203, 321, 304, 340)), ('roof', (216, 246, 294, 262))]:
            original, candidate = region(a, box), region(b, box)
            pre, post = white(original), white(candidate)
            print(f'{name} {label} fully white {pre:.2f}% -> {post:.2f}%')
            # Reject incorrect fixtures and blunt darkening of the whole material.
            if pre < 70 or post > pre - 20 or not 0.9*sum(original) <= sum(candidate) <= sum(original):
                raise ValueError(f'{name} unexpected {label} brightness')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before', type=Path)
    parser.add_argument('after', type=Path)
    args = parser.parse_args()
    check(args.before, args.after)
