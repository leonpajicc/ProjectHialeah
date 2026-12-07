"""Render the Island Tree 02 LOD0 source through the benchmark lens."""
from pathlib import Path
import sys

import bpy
from mathutils import Vector


def main():
    output = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
    output.mkdir(parents=True, exist_ok=True)
    for image in bpy.data.images:
        if image.source == "FILE" and not image.packed_file:
            path = Path(bpy.path.abspath(image.filepath))
            if not path.is_file():
                raise FileNotFoundError(path)
    tree = bpy.data.objects["island_tree_02_LOD0"]
    scene = bpy.context.scene
    for obj in scene.objects:
        obj.hide_render = obj != tree
    tree.hide_render = False
    for collection in tree.users_collection:
        collection.hide_render = False

    bpy.ops.object.camera_add()
    camera = bpy.context.object
    scene.camera = camera
    camera.data.sensor_fit = "VERTICAL"
    camera.data.angle_y = 47 * 3.141592653589793 / 180
    camera.data.clip_start = 0.05
    camera.data.clip_end = 440

    bpy.ops.object.light_add(type="SUN")
    sun = bpy.context.object
    sun.rotation_euler = Vector((0.45, -0.28, -0.85)).to_track_quat("-Z", "Y").to_euler()
    sun.data.energy = 2.4
    sun.data.angle = 0.018
    if scene.world is None:
        scene.world = bpy.data.worlds.new("Benchmark daylight")
    scene.world.use_nodes = False
    scene.world.color = (0.32, 0.38, 0.48)

    scene.render.engine = "CYCLES"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.render.film_transparent = True
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    for distance in (2, 10, 25, 50, 100):
        camera.location = (0, -distance, 1.65)
        target = Vector((0, 0, 2.1 if distance == 2 else 1.7))
        camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(output / f"blender-tree-{distance:03}m.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
