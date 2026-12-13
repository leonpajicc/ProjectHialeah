"""Place locked production furniture in the playable Brickell street frontage."""
import argparse
import hashlib
import json
from math import radians
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Matrix


COLLECTION = "Biscayne residence lobby | Poly Haven"
PROPS = {
    "mid_century_lounge_chair": (
        (65.0, 0.94, -65), (67.0, 0.95, 67),
        (68.45, 0.94, -65), (70.45, 0.95, 67),
        (72.1, 0.94, -60), (74.1, 0.95, 65),
    ),
    "modern_coffee_table_01": (
        (66.0, 0.63, 90), (69.45, 0.63, 90), (73.1, 0.63, 90),
    ),
}


def read_manifest(cache):
    manifest = Path(__file__).resolve().parents[1] / "lobby-library.json"
    sources = json.loads(manifest.read_text(encoding="utf-8"))
    for path, entry in sources.items():
        with (cache / path).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != entry["sha256"]:
                raise ValueError(f"Library asset checksum mismatch: {path}")
    return sources


def remove_blockout():
    lobby, = (obj for obj in bpy.context.scene.objects
              if obj.name.startswith("Biscayne residence lobby | storefront and individually"))
    mesh = bmesh.new()
    mesh.from_mesh(lobby.data)
    placeholders = {"navy linen", "glazed sea green", "honed green"}
    faces = [face for face in mesh.faces
             if lobby.data.materials[face.material_index].name in placeholders
             and not (71.0 < face.calc_center_median().x < 71.92
                      and face.calc_center_median().z > 0.99)]
    if not faces:
        raise ValueError("Expected the furnished lobby blockout before placing library assets")
    bmesh.ops.delete(mesh, geom=faces, context="FACES")
    mesh.to_mesh(lobby.data)
    mesh.free()


def place_library(cache):
    if COLLECTION in bpy.data.collections:
        raise ValueError("Biscayne library furniture is already placed")
    sources = read_manifest(cache)
    remove_blockout()
    collection = bpy.data.collections.new(COLLECTION)
    bpy.context.scene.collection.children.link(collection)

    for name, placements in PROPS.items():
        relative = f"{name}/{name}.gltf"
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(cache / relative))
        original, = set(bpy.data.objects) - before
        if original.type != "MESH" or original.parent:
            raise ValueError(f"{name}: expected a single unparented furniture mesh")
        transform = original.matrix_world.copy()
        for owner in list(original.users_collection):
            owner.objects.unlink(original)
        for index, (x, y, yaw) in enumerate(placements, start=1):
            obj = original if index == 1 else original.copy()
            obj.name = f"Biscayne lobby | {name} | {index:02d}"
            collection.objects.link(obj)
            obj.matrix_world = (Matrix.Translation((x, y, 0.026))
                                @ Matrix.Rotation(radians(yaw), 4, "Z")
                                @ transform)
            obj["vice_library_asset"] = name
            obj["vice_library_license"] = sources[relative]["license"]
            obj["vice_library_source"] = sources[relative]["source"]
            obj["vice_library_sha256"] = sources[relative]["sha256"]

    for image in bpy.data.images:
        if image.source == "FILE" and not image.packed_file:
            image.pack()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    place_library(args.library.resolve())
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(args.output.resolve()), compress=True)


if __name__ == "__main__":
    main()
