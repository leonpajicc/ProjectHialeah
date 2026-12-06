"""Generate the Redland traversal input tape for vice_render_reference."""
import argparse
from pathlib import Path

# Numeric values match vice::platform::Key in the pinned VICE revision.
W, CLEAR, RAIN = 38, 43, 44


def events():
    inputs = []

    def key(tick, action, down):
        inputs.append((tick, f'key {action} {int(down)}'))

    def turn(tick, duration, yaw, pitch=0):
        # The first-person module converts mouse deltas at .002 radians per pixel.
        mouse = f'mouse {-yaw / .002 / duration:.8f} {-pitch / .002 / duration:.8f}'
        inputs.extend((tick + offset, mouse) for offset in range(duration))

    key(0, W, True)
    turn(540, 24, .64)
    key(2745, W, False)
    turn(2752, 124, 1.32, -.12)
    key(2910, RAIN, True)
    key(2911, RAIN, False)
    turn(3340, 124, -1.32, .12)
    key(3480, W, True)
    key(4070, W, False)
    turn(4076, 124, -1.26, -.10)
    key(4272, CLEAR, True)
    key(4273, CLEAR, False)
    turn(4510, 124, 1.26, .1)
    key(4635, W, True)
    key(5600, W, False)
    turn(5610, 124, -1.1)
    return sorted(inputs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    path = parser.parse_args().output
    path.write_text('# 120 Hz. Key enums and relative mouse deltas.\n'
                    + ''.join(f'{tick} {event}\n' for tick, event in events()))


if __name__ == '__main__':
    main()
