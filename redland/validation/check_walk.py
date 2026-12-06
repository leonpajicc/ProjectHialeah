"""Validate a native Redland traversal capture."""
import argparse
import csv
import math
from pathlib import Path


def validate(path):
    with path.open() as stream:
        frames = list(csv.DictReader(stream))
    if len(frames) < 2:
        raise ValueError('Capture contains too few frames')
    ticks = [int(frame['world_ticks']) for frame in frames]
    poses = [tuple(float(frame[f'camera_{axis}']) for axis in 'xyz') for frame in frames]
    if any(right <= left for left, right in zip(ticks, ticks[1:])):
        raise ValueError('The World clock stopped or went backward')
    if any(not math.isfinite(value) for pose in poses for value in pose):
        raise ValueError('The camera left the finite coordinate space')
    if not (-9 < poses[0][0] < -6 and 0 < poses[0][2] < 3):
        raise ValueError('Traversal must start at the nursery')
    if not any(-74 < z < -68 and abs(x) < 1.3 and 1.35 < y < 2.1 for x,y,z in poses):
        raise ValueError('The player did not cross the bridge deck')
    if poses[-1][2] >= -99:
        raise ValueError('The player did not reach the field road')
    if any(math.dist(left, right) > 1.0 for left,right in zip(poses,poses[1:])):
        raise ValueError('The camera jumped during traversal')
    if any(int(frame['texture_bytes']) > 1024**3 for frame in frames):
        raise ValueError('The map exceeded VICE’s texture residency limit')
    return poses[0], poses[-1], ticks[-1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('frames_csv', type=Path)
    args = parser.parse_args()
    start, end, ticks = validate(args.frames_csv)
    print(f'Redland native walk passed from {start} to {end} at World tick {ticks}')


if __name__ == '__main__':
    main()
