"""Render two matched neutral architecture views in Blender, not VICE."""

import argparse
from math import radians
from pathlib import Path
import sys

import _cycles
import bpy
from mathutils import Vector


VIEWS = {
    "approach": ((-13,36.2,33.5),(39,38.8,17.5),35),
    "under-canopy": ((7,35,6.9),(42,39,17.3),25),
}


def apply_neutral_materials():
    for material in tuple(bpy.data.materials):
        name = material.name.lower()
        fabric = name == "fabric"
        frame = any(key in name for key in ("anodized", "steel", "ribbon frame"))
        pane = material.get("vice_surface") in ("blend", "architectural_glass") and (
            "glass" in name or "skylight" in name or "railing" in name)
        value = (.85,.83,.76) if fabric else (.31,.34,.37) if frame else (.67,.67,.65)
        material.use_nodes = True
        tree = material.node_tree
        tree.nodes.clear()
        out = tree.nodes.new("ShaderNodeOutputMaterial")
        body = tree.nodes.new("ShaderNodeBsdfPrincipled")
        body.inputs["Base Color"].default_value = (*value,1.0)
        body.inputs["Roughness"].default_value = .67
        if pane:
            body.inputs["Base Color"].default_value = (.74,.82,.89,1)
            transparent = tree.nodes.new("ShaderNodeBsdfTransparent")
            mix = tree.nodes.new("ShaderNodeMixShader")
            mix.inputs[0].default_value = .91
            tree.links.new(body.outputs[0],mix.inputs[1])
            tree.links.new(transparent.outputs[0],mix.inputs[2])
            tree.links.new(mix.outputs[0],out.inputs["Surface"])
        else:
            tree.links.new(body.outputs[0],out.inputs["Surface"])


def render(output):
    if output.exists() or not output.parent.is_dir():
        raise ValueError("Use a new capture directory with a parent that already exists")
    output.mkdir()
    scene = bpy.context.scene
    apply_neutral_materials()
    for obj in scene.objects:
        if obj.type == "LIGHT":
            obj.hide_render = True
    world = bpy.data.worlds.new("Neutral ribbon review sky")
    world.use_nodes = True
    background = world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = (.81,.87,1.0,1)
    background.inputs["Strength"].default_value = .66
    scene.world = world
    sun = bpy.data.lights.new("Ribbon review key","SUN")
    sun.energy, sun.angle = 2.45, radians(12)
    light = bpy.data.objects.new("Ribbon review key",sun)
    scene.collection.objects.link(light)
    light.rotation_euler = (radians(24),radians(-28),radians(-34))
    camera_data = bpy.data.cameras.new("Ribbon review camera")
    camera = bpy.data.objects.new("Ribbon review camera",camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.seed = 0
    # Some packaged builds ship Cycles without the optional CPU denoiser.
    can_denoise = bool(getattr(_cycles, "with_openimagedenoise", False))
    scene.cycles.samples = 10 if can_denoise else 36
    scene.cycles.use_denoising = can_denoise
    scene.render.resolution_x, scene.render.resolution_y = 704,396
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure, scene.view_settings.gamma = 0.0,1.0
    for name,(point,target,lens) in VIEWS.items():
        camera.location = point
        camera.rotation_euler = (Vector(target)-Vector(point)).to_track_quat("-Z","Y").to_euler()
        camera.data.lens = lens
        scene.render.filepath = str(output / f"{name}.png")
        bpy.ops.render.render(write_still=True)
    # Do not save the original or neutralized scene.


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    render(parser.parse_args(sys.argv[sys.argv.index("--")+1:]).output.resolve())
