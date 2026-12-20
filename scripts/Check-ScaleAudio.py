"""Verify two matching 4x, 2x, 1x, 2x race probes with GPU and PCM logging."""
from pathlib import Path
import argparse
import re
import wave


def track(folder, name):
    with wave.open(str(folder / name), 'rb') as audio:
        assert (audio.getframerate(), audio.getsampwidth(), audio.getnchannels()) == (48000, 2, 2)
        return audio.readframes(audio.getnframes())


def silent_blocks(folder):
    pcm = track(folder, 'device.wav')
    step = 48000 * 4 // 20
    assert len(pcm) >= step * 150
    return sum(not any(pcm[i:i+step]) for i in range(step * 2, len(pcm)-2*step, step))


def verify(before, after):
    for folder in (before, after):
        log = (folder / 'runner.log').read_text(errors='replace')
        assert re.findall(r'\[video\] render (\d+)x', log) == ['4', '2', '1', '2']
        assert 'frame limit reached' in log
        if folder == after:
            race = log.split('[video] render 4x', 1)[1]
            assert 'shaders compiled in' not in race
            assert race.count('reused 2x programs') == 2
            assert 'queue ran dry 0 times' in race and ' 0 samples dropped' in race
    source = track(before, 'chip.wav')
    assert len(source) >= 8 * 48000 * 4 and source == track(after, 'chip.wav')
    assert silent_blocks(before) > 0, 'Use a cold baseline that exhibits the issue'
    assert silent_blocks(after) == 0
    print('Same guest PCM. Silent 50 ms blocks before and after:', silent_blocks(before), 0)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before', type=Path)
    parser.add_argument('after', type=Path)
    verify(**vars(parser.parse_args()))
