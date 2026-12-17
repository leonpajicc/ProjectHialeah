"""Project-owned, deterministic equirectangular art for fictional window rooms.

These are miniature staged rooms, not photographs or recorded occupancy.
Each pixel is shaded from the first surface in a small modeled interior.
"""

from math import cos, pi, sin


STYLES = ("living", "study", "lounge", "curtained")
WIDTH, HEIGHT = 192, 96
SHELL = (.50, .53, .84)

# Initial bounds and linear albedo of furniture within the virtual room.
# Y is height, +Z faces the back wall; the pano ray origin is its centre.
FURNISHINGS = {
    "living": (
        ((-.36,-.53,.33), (.26,-.32,.61), (.36,.43,.48)),  # couch seat
        ((-.36,-.33,.57), (.26,-.15,.65), (.39,.47,.53)),  # couch back
        ((-.39,-.37,.34), (-.30,-.25,.61), (.36,.43,.48)),
        ((.16,-.37,.34), (.27,-.25,.61), (.36,.43,.48)),
        ((-.17,-.44,.13), (.13,-.40,.35), (.40,.30,.21)), # coffee table
        ((-.10,-.40,.20), (-.01,-.38,.27), (.65,.55,.39)), # book
        ((.07,-.03,.801), (.29,.20,.822), (.52,.58,.64)), # wall art
    ),
    "study": (
        ((.09,-.33,.22), (.43,-.29,.73), (.45,.35,.25)),  # desk
        ((.32,-.53,.60), (.40,-.29,.67), (.29,.30,.31)), # desk support
        ((.18,-.28,.57), (.36,-.10,.605), (.19,.26,.30)),# monitor
        ((.11,-.43,.36), (.28,-.38,.49), (.31,.40,.31)), # chair seat
        ((.11,-.39,.33), (.28,-.17,.36), (.33,.44,.33)),
        ((-.43,-.49,.65), (-.20,.24,.79), (.51,.42,.31)),# bookshelves
        ((-.424,-.36,.63), (-.21,-.33,.652), (.25,.35,.39)),
        ((-.424,-.13,.63), (-.21,-.10,.652), (.57,.38,.31)),
        ((-.424,.095,.63), (-.21,.12,.652), (.46,.54,.39)),
    ),
    "lounge": (
        ((-.37,-.53,.41), (-.11,-.31,.63), (.43,.48,.31)),
        ((-.37,-.33,.57), (-.11,-.13,.66), (.44,.50,.33)),
        ((.16,-.53,.48), (.34,-.44,.66), (.44,.36,.29)), # planter
        ((.19,-.44,.52), (.31,-.18,.63), (.26,.38,.29)),
        ((.11,-.27,.54), (.30,-.21,.62), (.37,.51,.38)),
        ((-.02,-.41,.32), (.16,-.37,.49), (.46,.36,.30)),
        ((.17,-.07,.798), (.31,.11,.821), (.59,.49,.38)),
    ),
    "curtained": (
        ((-.45,-.45,.75), (-.29,.49,.80), (.59,.56,.50)),
        ((-.33,-.45,.76), (-.18,.49,.805), (.63,.59,.53)),
        ((-.22,-.45,.755), (-.08,.49,.801), (.58,.55,.49)),
        ((.11,-.52,.51), (.40,-.24,.68), (.44,.36,.27)), # sideboard
        ((.16,-.24,.57), (.37,-.222,.63), (.60,.49,.35)),
        ((.225,-.21,.58), (.31,-.09,.633), (.48,.55,.47)),
    ),
}

PALETTES = {
    "living": ((.64,.60,.54), (.76,.73,.66), (.37,.32,.27)),
    "study": ((.54,.61,.63), (.70,.75,.75), (.32,.33,.32)),
    "lounge": ((.58,.62,.54), (.74,.74,.65), (.41,.35,.27)),
    "curtained": ((.60,.57,.54), (.71,.68,.63), (.35,.32,.31)),
}


def box_entry(ray, low, high):
    """First positive entry for a furniture box, plus entry-axis index."""
    lo, hi, face = 0.0, float("inf"), -1
    for i, direction in enumerate(ray):
        if abs(direction) < 1e-9:
            if not low[i] <= 0 <= high[i]:
                return None
            continue
        enter, exit = sorted((low[i] / direction, high[i] / direction))
        if enter > lo:
            lo, face = enter, i
        hi = min(hi, exit)
        if hi < lo:
            return None
    return (lo, face) if lo > 0 and face >= 0 else None


def shade_ray(style, ray):
    wall, ceiling, floor = PALETTES[style]
    axis = min(range(3), key=lambda i: SHELL[i] / abs(ray[i]) if abs(ray[i]) > 1e-9 else float("inf"))
    nearest = SHELL[axis] / abs(ray[axis])
    face = axis
    base = (ceiling if ray[1] > 0 else floor) if axis == 1 else wall
    for a, b, albedo in FURNISHINGS[style]:
        box = box_entry(ray, a, b)
        if box is not None and box[0] < nearest:
            nearest, face = box
            base = albedo
    x, y, z = (value*nearest for value in ray)
    # Restrained practical light spread. The shader separately controls day/
    # night radiance and the glass transfer, so don't put bloom in the pano.
    distance_sq = (x-.17)**2 + (y-.38)**2 + (z-.47)**2
    lamp = 0.30 / (0.62+distance_sq)
    direction_shade = 1.03 if face == 1 else .90 if face == 2 else .82
    corner = 1.0 - .13*max(abs(x)/SHELL[0], abs(z)/SHELL[2])
    factor = (.52+lamp)*direction_shade*corner
    return tuple(min(.86, max(.04, channel*factor+.055)) for channel in base)


def panorama(style, width=WIDTH, height=HEIGHT):
    """Linear RGB, row zero at the north pole; 2:1 VICE pano convention."""
    if style not in STYLES or height < 4 or width != 2*height:
        raise ValueError("Expected a named room and a 2:1 panorama")
    rows = []
    for y in range(height):
        latitude = pi*(y+.5)/height
        sine, up = sin(latitude), cos(latitude)
        row = []
        for x in range(width):
            longitude = 2*pi*((x+.5)/width-.5)
            ray = (sine*cos(longitude), up, sine*sin(longitude))
            row.append(shade_ray(style, ray))
        rows.append(row)
    return rows
