"""Deterministic room cells for a fictional Brickell facade review."""

from dataclasses import dataclass
import json
import math
from pathlib import Path
from uuid import UUID, uuid5


NAMESPACE = UUID("d030d2f8-2ad8-4b66-8dfe-c851f7f19758")
FACADE = "centre-west-tower-south-review"
FLOORS = range(1, 5)
BAYS = range(3, 7)
ROOM_COUNT = len(FLOORS) * len(BAYS)
TOWER_FACE = "BCC | Rise"
STOREFRONT_FACE = "Side A | masonry, punched shopfront and canopy"
PANE_UV = ((0, 0), (1, 0), (1, 1), (0, 1))


@dataclass(frozen=True)
class Room:
    floor: int
    bay: int
    id: str
    seed: int
    corners: tuple
    width: float
    height: float
    depth_ratio: float

    @property
    def name(self):
        return f"Centre west room {self.floor + 1:02d}/{self.bay + 1:02d}"

    def material_name(self, night):
        return f"{self.name} {'night' if night else 'day'}"

    def material(self, night):
        occupied = (self.seed % 11) in (1, 3, 6, 9)
        warm = bool(self.seed & 1)
        return {
            "surface": "window_room",
            "room_seed": self.seed,
            "room_depth_ratio": self.depth_ratio,
            "base_factor": (.77, .88, .91, .22 + (self.seed % 7) * .012),
            "roughness": .075 + (self.seed % 9) * .005,
            "emissive_factor": (.98, .86, .72) if warm else (.75, .86, .98),
            "emissive_intensity": (.42 + (self.seed % 7) * .055 if occupied else
                                   .033 + (self.seed % 5) * .01) if night else
                                  .13 + (self.seed % 5) * .012,
        }

    def opening_vertices(self):
        return self.corners

    def metadata(self):
        return {
            "id": self.id,
            "facade": FACADE,
            "floor": self.floor,
            "bay": self.bay,
            "seed": self.seed,
            "width_m": self.width,
            "height_m": self.height,
            "depth_ratio": self.depth_ratio,
            "day_material": self.material_name(False),
            "night_material": self.material_name(True),
        }


def read_plan():
    return json.loads((Path(__file__).with_name("art") / "centre-plan.json").read_text(encoding="utf-8"))


def wall_frame(plan):
    part, = [item for item in plan["parts"] if item["name"] == "Rise"]
    ring = part["rings"][0]
    if len(ring) != 4 or part.get("way") != 813418717:
        raise ValueError("Mapped review tower source no longer matches the reviewed wall")
    x, y = ring[1]
    q = ring[2]
    length = math.dist((x, y), q)
    ux, uy = (q[0]-x) / length, (q[1]-y) / length
    if ux < .99 or abs(uy) > .04 or not 25 <= length <= 33:
        raise ValueError("Mapped wall orientation changed; regenerate comparison anchors")
    roof, base = part["roof"], part["base"]
    stories = round((roof-base) / 3.35)
    bays = max(1, round(length / 2.95))
    if max(FLOORS) >= stories or max(BAYS) >= bays:
        raise ValueError("Mapped tower no longer has the selected floor and bay range")
    return x, y, ux, uy, base, (roof-base) / stories, length / bays


def tower_rooms(plan):
    x, y, ux, uy, base, step, width = wall_frame(plan)

    def point(along, height):
        # Match the authored facade plane from city_centre.facade.
        return (x + ux * along + uy * .045, y + uy * along - ux * .045, height)

    for floor in FLOORS:
        for bay in BAYS:
            ident = uuid5(NAMESPACE, f"glass-review/{FACADE}/{floor}/{bay}")
            seed = ident.int & 0xffff
            bottom = base + floor * step + .29
            height = step - .3
            left, right = width * bay, width * (bay + 1)
            yield Room(floor, bay, str(ident), seed,
                       (point(left,bottom), point(right,bottom),
                        point(right,bottom+height), point(left,bottom+height)),
                       width, height, 1.18 + (seed % 10) * .13)


def match_quad(room, vertices, tolerance=.0008):
    """Match precisely the four old corners without relying on mesh face order."""
    unmatched = list(room.corners)
    if len(vertices) != len(unmatched):
        return False
    for point in vertices:
        index = next((i for i, corner in enumerate(unmatched)
                      if math.dist(point, corner) <= tolerance), None)
        if index is None:
            return False
        unmatched.pop(index)
    return not unmatched


def review_cameras(plan):
    rooms = tuple(tower_rooms(plan))
    x, y, z = (sum(room.corners[0][axis] + room.corners[2][axis] for room in rooms) / (len(rooms)*2)
               for axis in range(3))
    return {
        "Glass tower frontal": ((x, y-42, 8.0), (x,y,z)),
        "Glass tower grazing": ((x+33, y-21, 8.0), (x,y,z)),
        "Side A glass frontal": ((31.05, -4.6, 1.60), (31.52, -1.55, 1.70)),
        "Side A glass grazing": ((33.84, -3.04, 1.60), (31.42, -1.55, 1.73)),
    }


def validate_room_fields(depth, seed):
    if type(depth) not in (int, float) or not math.isfinite(depth) or not .25 <= depth <= 4:
        raise ValueError("window_room depth ratio must be .25 to 4")
    if type(seed) is not int or not 0 <= seed <= 65535:
        raise ValueError("window_room seed must be an unsigned 16-bit integer")
    return {"room_depth_ratio": depth, "room_seed": seed}


def validate_review(rooms, mapping, cameras, plan):
    expected = {room.name: room.metadata() for room in tower_rooms(plan)}
    if set(rooms) != set(expected) or set(review_cameras(plan)) - set(cameras):
        raise ValueError(f"Glass review requires all {ROOM_COUNT} tower rooms and four matched review cameras")
    for name, reference in expected.items():
        if rooms[name] != reference:
            raise ValueError(f"Unexpected authored room identity or dimensions: {name}")
        day, night = (mapping.get(reference[key], {}) for key in ("day_material", "night_material"))
        variants = (day, night)
        if any(material.get("surface") != "window_room" or "metallic" in material
               or "metallic" in material.get("channels", {})
               or validate_room_fields(material.get("room_depth_ratio"), material.get("room_seed")) !=
               {"room_depth_ratio": reference["depth_ratio"], "room_seed": reference["seed"]}
               for material in variants):
            raise ValueError(f"Day/night mapping differs from authored room: {name}")
        if not day.get("id") or not night.get("id") or day["id"] == night["id"] or (
                night.get("daytime_fallback") != reference["day_material"]):
            raise ValueError(f"Missing fixed-frame day/night variant: {name}")
    return True
