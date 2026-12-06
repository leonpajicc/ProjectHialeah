"""Authored clear and rainy weather for the same Redland World."""
from __future__ import annotations

from dataclasses import dataclass
from random import Random


@dataclass(frozen=True)
class Weather:
    panorama: str
    sky_intensity: float
    rotation: float
    sun_uv: tuple[float, float] | None = None
    sun_rgb: tuple[float, float, float] | None = None


WEATHER = {
    'day': Weather('midday-sky.hdr', 1.16, -121.91, (.59978, .085945), (7.0305, 6.5635, 6.0266)),
    'rain': Weather('rain-sky.hdr', .55, 25),
}
# The canal study's packed Kloofendal HDR, rotated into Redland's world axes.
# The direct-light split is calibrated against the native Blender-camera control.
SITE_DAYLIGHT = Weather(
    'site-clear.hdr', .93, -180.527334, (.5950927734, .2341308594),
    tuple(2.9 * channel / .93 for channel in (1.0, .92, .81)),
)
RAIN_BANDS = (
    'a9ea1ea0-4b51-4dbd-91c8-000000000031',
    'a9ea1ea0-4b51-4dbd-91c8-000000000032',
    'a9ea1ea0-4b51-4dbd-91c8-000000000033',
)


def rain_mesh(geometry):
    rng = Random(3436)
    for _ in range(1150):
        x, z = rng.uniform(-14,14), rng.uniform(-14,14)
        if x*x + z*z < 2.5:
            continue
        y = rng.uniform(0,4)
        length = rng.uniform(.20,.53)
        width = rng.uniform(.003,.009)
        brightness = rng.uniform(.46,.94)
        for dx,dz in ((width,0),(0,width)):
            geometry.face('rain_streaks', [(x-dx,y,z-dz),(x+dx,y,z+dz),
                                           (x-.15*length,y+length,z+.08*length)],
                          (brightness,brightness,brightness),double=True)
