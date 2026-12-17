"""Bake isolated clear/night tower radiance from the exact room-only .blend."""

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from brickell.tower_probe import LOOKS, QA_ENGINE, SCHEMA, digest, room_bundle


def engine_bake(engine, exact):
    if not re.fullmatch(r"[0-9a-f]{40}", exact):
        raise ValueError("Expected an exact VICE baker commit")
    git = ["git", "-C", str(engine)]
    revision = subprocess.check_output([*git, "rev-parse", "--verify", "HEAD"], text=True).strip()
    if revision != exact or subprocess.check_output([*git, "status", "--porcelain"], text=True).strip():
        raise ValueError("Use a clean checkout of the exact specified VICE baker")
    sys.path.insert(0, str(engine / "tools/render_reference"))
    from bake_probe import bake
    return bake


def bake_pair(room_stage, engine_source, engine_revision, output, size):
    _, source = room_bundle(room_stage)
    if not bpy.data.filepath or digest(Path(bpy.data.filepath)) != source["source_blend_sha256"]:
        raise ValueError("Open the exact .blend exported into the room-only bundle")
    if output.exists() or not output.parent.is_dir():
        raise ValueError("Use a new output directory with an existing parent")
    bake = engine_bake(engine_source, engine_revision)
    bpy.context.view_layer.update()
    scene = bpy.context.scene
    env, = (item for item in scene.world.node_tree.nodes if item.type == "TEX_ENVIRONMENT")
    background, = (item for item in scene.world.node_tree.nodes if item.type == "BACKGROUND")
    sun = bpy.data.objects["Florida sun"]
    original_camera = scene.camera
    camera = bpy.data.objects.new("Tower probe review camera", original_camera.data.copy())
    scene.collection.objects.link(camera)
    camera.rotation_mode = "QUATERNION"
    scene.camera = camera

    scene.render.engine = "CYCLES"
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "OPEN_EXR"
    scene.render.image_settings.color_depth = "32"
    scene.render.image_settings.color_mode = "RGBA"
    scene.cycles.device = "CPU"
    scene.cycles.seed = 0
    scene.cycles.samples = 24
    scene.cycles.use_denoising = False
    original_sun = sun.data.energy
    after_dark = {obj: obj["vice_intensity"]*45 for obj in scene.objects
                  if obj.type == "LIGHT" and obj.get("vice_light_profile") == "after_dark"}
    material_slots = [slot for obj in scene.objects if obj.type == "MESH"
                      for slot in obj.material_slots if slot.material and slot.material.get("vice_night_fallback")]
    # A Blender material slot may refer to shared mesh data. Snapshot each
    # slot's original material before making any clear/night substitutions.
    assignments = [(slot, slot.material, bpy.data.materials[slot.material["vice_night_fallback"]])
                   for slot in material_slots]
    outputs = {}
    with TemporaryDirectory(prefix=".tower-probe-bake-", dir=output.parent) as directory:
        scratch = Path(directory)
        result = scratch / "result"
        result.mkdir()
        for look in LOOKS:
            input_hdr = room_stage / "runtime-assets" / "environment" / f"{look}.hdr"
            if digest(input_hdr) != source["skies"][look]["hdr_sha256"]:
                raise ValueError(f"{look} sky changed during capture setup")
            env.image = bpy.data.images.load(str(input_hdr), check_existing=False)
            background.inputs["Strength"].default_value = source["skies"][look]["intensity"]
            sun.data.energy = original_sun if look == "clear" else 0
            for light, power in after_dark.items():
                light.data.energy = power * (.18 if look == "clear" else 1.0)
            for slot, night, day in assignments:
                slot.material = day if look == "clear" else night
            bpy.context.view_layer.update()
            capture = scratch / look
            capture.mkdir()
            hdr = result / f"{look}.hdr"
            bake(scene, source["placement"]["position"], capture, hdr, size)
            outputs[look] = digest(hdr)
        receipt = {"schema": SCHEMA, "version": 1, "engine": engine_revision,
                   "source": source, "cube_face_pixels": size, "images": outputs}
        (result / "tower-probe.json").write_text(
            json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
        result.rename(output)
    # Do not save the Blender session. The room-only .blend and all source
    # lighting stay untouched; only the external probe pixels/receipt changed.


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("room-bundle", "engine-source", "output"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    parser.add_argument("--engine-revision", default=QA_ENGINE, help="Exact approved QA baker commit")
    parser.add_argument("--size", type=int, choices=(72, 96, 128, 192), default=128)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    bake_pair(args.room_bundle.resolve(), args.engine_source.resolve(), args.engine_revision,
              args.output.resolve(), args.size)


if __name__ == "__main__":
    main()
