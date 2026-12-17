"""Exercise real Blender edit APIs on a minimal authored-layout fixture (no art downloads)."""

from pathlib import Path
import sys

import bpy
from mathutils import Quaternion, Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from brickell.window_rooms import (ROOM_COUNT, STOREFRONT_FACE, STOREFRONT_GLASS, TOWER_FACE, read_plan,
                                   review_cameras, tower_rooms)
from city_centre import facade
from geometry import Assembly
from glass_review import build
from handoff import pose, surface
from reference_arcade import shade


def run(plan=None):
    plan = read_plan() if plan is None else plan
    bpy.ops.wm.read_factory_settings(use_empty=True)
    collection = bpy.data.collections.new("Representative original fixtures")
    bpy.context.scene.collection.children.link(collection)
    materials = {name: shade(name, (.30, .36, .39), .50) for name in (
        "transit window", "transit window lit", "warm textured oak", "promenade ink",
        "promenade record blue", "promenade painted peach", "promenade printed ochre",
        "oxide bronze", "store glass", "transit milk glass", "ocean glass", "smoke glass",
        "silver glass", "pearl slab", "soffit", "sand fin", "railing")}

    tower = Assembly(TOWER_FACE)
    rooms = tuple(tower_rooms(plan))
    part, = [item for item in plan["parts"] if item["name"] == "Rise"]
    facade(tower, part, True)
    original = tower.finish(collection, materials)
    original_face_count = len(original.data.polygons)

    shop = Assembly(STOREFRONT_FACE)
    for a, b in ((25.46, 28.25), (29.95, 32.91)):
        shop.panel(((a,-1.55,.68),(b,-1.55,.68),(b,-1.55,2.84),(a,-1.55,2.84)), .014, "store glass")
    shop.box((30.72, 4.38, 1.94), (7.73, .22, 3.88), "warm textured oak")
    original_shop = shop.finish(collection, materials)
    bpy.context.view_layer.update()

    build(plan)
    bpy.context.view_layer.update()
    assert len(original.data.polygons) == original_face_count - ROOM_COUNT, "unrelated exterior geometry must survive"
    assert len(original_shop.data.polygons) == 10, "keep only four optical triangles plus the rear wall"
    assert len(bpy.data.collections["Collision volumes"].objects) == 0, "do not add gameplay collision"
    fittings = bpy.data.objects["Side A | layered glass display review"]
    assert all(vertex.co.y > -1.2 for vertex in fittings.data.vertices), "no newly modeled glazing uprights"
    storefront = surface("Side A review clear glazing", lambda _: None)
    assert storefront["surface"] == "architectural_glass"
    assert abs(storefront["base_factor"][3] - STOREFRONT_GLASS["extinction"]) < 1e-6
    for room in rooms:
        item = bpy.data.objects[room.name]
        assert len(item.data.polygons) == 2
        assert all(face.normal.y < -.999 for face in item.data.polygons)
        assert {tuple(data.uv) for data in item.data.uv_layers["UVMap"].data} == {
            (0, 0), (1, 0), (1, 1), (0, 1)}
        night, day = item.data.materials
        night_record = surface(night.name, lambda _: None)
        day_record = surface(day.name, lambda _: None)
        assert "metallic" not in night_record and "metallic" not in day_record
        assert night_record["room_seed"] == day_record["room_seed"] == room.seed
        assert night_record["daytime_fallback"] == day.name
        assert night_record["surface"] == day_record["surface"] == "window_room"
        assert night_record["channels"]["emissive"]["image"] == day_record["channels"]["emissive"]["image"] == room.image_name
        assert night_record["emissive_factor"] == list(room.material(True)["emissive_factor"])
        assert day_record["emissive_factor"] == list(room.material(False)["emissive_factor"])
        assert tuple(bpy.data.images[room.image_name].size) == (192, 96)
    for name, (position, target) in review_cameras(plan).items():
        item = bpy.data.objects[name]
        expected = (position[0], position[2], -position[1])
        exported = pose(item, optical=True)
        assert all(abs(a-b) < .00002 for a, b in zip(expected, exported["position"], strict=True))
        x, y, z, w = exported["rotation"]
        forward = Quaternion((w, x, y, z)) @ Vector((0, 0, -1))
        expected_target = Vector((target[0], target[2], -target[1]))
        assert forward.dot((expected_target - Vector(expected)).normalized()) > .99999
    print(f"Blender glass source fixture passed: {ROOM_COUNT} mapped planes, one optical storefront layer, four cameras")


if __name__ == "__main__":
    run()
