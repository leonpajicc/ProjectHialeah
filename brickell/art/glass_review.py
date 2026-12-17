"""Create an opt-in facade and storefront review from an editable Brickell scene."""

import argparse
import json
from pathlib import Path
import sys

import bmesh
import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from author import Site, camera
from geometry import Assembly
from reference_arcade import shade
from surfaces import image, to_srgb
from brickell.room_panorama import panorama
from brickell.window_rooms import (PANE_UV, STOREFRONT_FACE, STOREFRONT_GLASS, TOWER_FACE, match_quad,
                                   read_plan, review_cameras, tower_rooms)


REVIEW_GROUP = "Glass material review (opt-in)"
OLD_WINDOW_MATERIALS = {"ocean glass", "silver glass", "smoke glass", "transit window lit"}


def require_source_object(name):
    # Blender ID names are capped at 63 UTF-8 bytes. These authored names
    # use ASCII; the geometry checks below still guard against a collision.
    item = bpy.data.objects.get(name) or bpy.data.objects.get(name[:63])
    if item is None or item.type != "MESH":
        raise ValueError(f"Start with the matching editable Brickell scene: missing {name}")
    if any(abs(a-b) > .0001 for row, expected in zip(
            item.matrix_world, ((1,0,0,0),(0,1,0,0),(0,0,1,0),(0,0,0,1)), strict=True)
            for a, b in zip(row, expected, strict=True)):
        raise ValueError(f"Authored source transform changed on {name}; inspect before replacing faces")
    return item


def geometry_faces(item, material_names):
    names = [value.name if value else "" for value in item.data.materials]
    return [face for face in item.data.polygons if names[face.material_index] in material_names]


def tower_face_plan(item, rooms):
    panes = geometry_faces(item, OLD_WINDOW_MATERIALS)
    if not panes:
        raise ValueError("Transit source has no legacy window materials")
    found = set()
    vertices = {face.index: [item.data.vertices[index].co for index in face.vertices] for face in panes}
    for room in rooms:
        matches = [index for index, positions in vertices.items() if match_quad(room, positions)]
        if len(matches) != 1 or matches[0] in found:
            raise ValueError(f"Mapped pane does not match {room.name}; no faces replaced")
        found.add(matches[0])
    return found


def storefront_face_plan(item):
    panes = geometry_faces(item, {"store glass"})
    faces = {face.index for face in panes if face.normal.y < -.999}
    if len(panes) != 16 or len(faces) != 4:
        raise ValueError("Expected the two authored Side A display panes")
    return faces, {face.index for face in panes} - faces


def remove_faces(item, indices):
    if item.data.users != 1:
        item.data = item.data.copy()
    edit = bmesh.new()
    try:
        edit.from_mesh(item.data)
        edit.faces.ensure_lookup_table()
        bmesh.ops.delete(edit, geom=[edit.faces[index] for index in sorted(indices)], context="FACES")
        edit.to_mesh(item.data)
        item.data.update()
    finally:
        edit.free()


def material(room, night):
    name = room.material_name(night)
    record = room.material(night)
    mat = shade(name, record["base_factor"][:3], record["roughness"])
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Emission Color"].default_value = (*record["emissive_factor"], 1)
    texture = bpy.data.images.get(room.image_name)
    if texture is None:
        # Blender's raw image pixel grid is bottom-up; the VICE pano uses
        # a top-down north pole to match its environment mapping.
        pixels = np.asarray(panorama(room.style)[::-1], dtype=np.float32)
        texture = image(room.image_name.removesuffix(".png"), to_srgb(pixels))
    node = mat.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = texture
    mat.node_tree.links.new(node.outputs["Color"], shader.inputs["Emission Color"])
    # A linked emission image otherwise gets unit tint from the authoring
    # exporter. Keep this dedicated optic's calibrated day/night tint.
    mat["vice_room_emissive_factor"] = record["emissive_factor"]
    shader.inputs["Emission Strength"].default_value = record["emissive_intensity"]
    mat["vice_surface"] = record["surface"]
    mat["vice_blend_alpha"] = record["base_factor"][3]
    mat["vice_room_depth_ratio"] = record["room_depth_ratio"]
    mat["vice_room_seed"] = record["room_seed"]
    if night:
        mat["vice_night_fallback"] = room.material_name(False)
    return mat


def room_pane(collection, room):
    if room.name in bpy.data.objects:
        raise ValueError(f"Duplicate room object {room.name}")
    mesh = bpy.data.meshes.new(room.name)
    mesh.from_pydata(room.opening_vertices(), [], [(0, 1, 2), (0, 2, 3)])
    mesh.update()
    mesh.materials.append(material(room, True))
    # VICE's Blender inventory includes assigned slots. Keep the inactive
    # day material in slot 1 without adding extra geometry to the pane.
    mesh.materials.append(material(room, False))
    uv = mesh.uv_layers.new(name="UVMap")
    for loop in mesh.loops:
        uv.data[loop.index].uv = PANE_UV[loop.vertex_index]
    item = bpy.data.objects.new(room.name, mesh)
    item["vice_window_room"] = json.dumps(room.metadata(), sort_keys=True, allow_nan=False)
    collection.objects.link(item)


def storefront(site, item, faces, remove):
    glass = shade("Side A review clear glazing", STOREFRONT_GLASS["tint"], STOREFRONT_GLASS["roughness"])
    glass["vice_surface"] = "architectural_glass"
    glass["vice_blend_alpha"] = STOREFRONT_GLASS["extinction"]
    if item.data.users != 1:
        item.data = item.data.copy()
    item.data.materials.append(glass)
    index = len(item.data.materials) - 1
    for polygon in item.data.polygons:
        if polygon.index in faces:
            polygon.material_index = index
    remove_faces(item, remove)

    # Layer real, wall-mounted fittings behind the retained facade and
    # existing furniture. Do not alter the entrance, wall shell, or colliders.
    art = Assembly("Side A | layered glass display review")
    for y in (-.45, .78, 2.68):
        for z in (.89, 1.45, 2.01):
            art.box((32.75, y, z), (.28, .78, .051), "warm textured oak")
            art.box((32.91, y, z+.22), (.041, .76, .43), "promenade ink")
            for n, surface in enumerate(("promenade record blue", "promenade painted peach",
                                         "promenade printed ochre")):
                art.box((32.70, y + .19*(n-1), z+.19+.032*(n%2)),
                        (.026, .161, .27), surface)
    # Keep the original slim mullions only. No full-height display
    # uprights in the aperture: the visible depth is behind the glass.
    for y in (-.68, .80, 2.55):
        art.box((32.36, y, 2.87), (.43, .182, .046), "oxide bronze")
        art.box((32.36, y, 2.835), (.36, .122, .029), "transit milk glass")
    art.finish(site.collection(REVIEW_GROUP), site.materials)
    practicals = (("Side A front display review", (32.36,-.63,2.75), (1,.88,.76), 1.55,3.5),
                  ("Side A rear display review", (32.28,2.50,2.73), (.88,.94,1), 1.35,4.6))
    for name, position, color, power, reach in practicals:
        site.lamp(name, position, color, power, reach)
        bpy.data.objects[name]["vice_light_profile"] = "after_dark"


def build(plan=None):
    plan = read_plan() if plan is None else plan
    cameras = review_cameras(plan)
    if REVIEW_GROUP in bpy.data.collections:
        raise ValueError("Start from the unmodified Brickell scene")
    if any(name in bpy.data.objects for name in cameras):
        raise ValueError("A glass review camera already exists in the input")
    tower = require_source_object(TOWER_FACE)
    shop = require_source_object(STOREFRONT_FACE)
    rooms = tuple(tower_rooms(plan))
    tower_faces = tower_face_plan(tower, rooms)
    shop_faces, shop_removed = storefront_face_plan(shop)

    site = Site({mat.name: mat for mat in bpy.data.materials},
                {collection.name: collection for collection in bpy.data.collections})
    remove_faces(tower, tower_faces)
    group = site.collection(REVIEW_GROUP)
    for room in rooms:
        room_pane(group, room)
    storefront(site, shop, shop_faces, shop_removed)
    for name, (position, target) in cameras.items():
        camera(site, name, position, target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    output = args.output.resolve()
    if not bpy.data.filepath or output.suffix != ".blend" or output.exists():
        parser.error("Open the unmodified input .blend and give a new output .blend path")
    build()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True)


if __name__ == "__main__":
    main()
