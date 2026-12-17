"""Stage one decorative public-facing frame in the fictional Brickell district."""

from argparse import ArgumentParser
from pathlib import Path
from sys import argv, path as sys_path

import bpy
from mathutils import Vector

sys_path.insert(0, str(Path(__file__).resolve().parent))
from geometry import Assembly


COLLECTION = "Review | decorative exterior diagonal frame"
FRAME = "Exterior review | pale diagonal frame"
MATERIAL = "Exterior review | warm white coated steel"
# Existing game coordinates, not a survey or a navigable crossover.
CENTRE = 76.45
PLANE = 25.0
BOTTOM = 6.88
TOP = 10.75
VIEWS = {
    "canopy": ((76.2, 1.5, 1.65), (76.8, 72.0, 26.0), 17.75),
    "striped": ((76.0, -12.0, 4.8), (79.0, -115.0, 32.0), 21.5),
}


def facade_contacts():
    """Use actual visible modeled faces, not the playable/collision geometry."""
    scene = bpy.context.scene
    if scene.objects.get("BCC | Climate Ribbon and elevated crossings") is None:
        raise ValueError("Open an existing mapped Brickell exterior scene")
    deps = bpy.context.evaluated_depsgraph_get()
    limits = []
    for direction, name in ((-1, "BCC | West podium"), (1, "BCC | East podium")):
        mounts = []
        for z in (BOTTOM, TOP):
            hit, point, _, _, obj, _ = scene.ray_cast(
                deps, Vector((CENTRE, PLANE, z)), Vector((direction, 0, 0)), distance=17.0)
            if not hit or obj is None or not obj.name.startswith(name) or obj.hide_render:
                raise ValueError(f"Missing visual frame contact: {name}")
            mounts.append(point.x)
        if abs(mounts[1]-mounts[0]) > .36:
            raise ValueError("Existing façade moved; re-check visual attachments")
        limits.append(max(mounts)+.13 if direction > 0 else min(mounts)-.13)
    if not 23.0 < limits[1]-limits[0] < 26.5:
        raise ValueError("Art bay no longer fits the existing visual opening")
    return tuple(limits)


def coated_beam(art, a, b, width, depth):
    """Beveled architectural member with no horizontal floor/deck geometry."""
    a, b = Vector(a), Vector(b)
    axis = (b-a).normalized()
    side = Vector((0, -1, 0))
    up = axis.cross(side)
    hw, hd = width*.5, depth*.5
    f = .058
    bevel = ((-hd+f,-hw), (hd-f,-hw), (hd,-hw+f), (hd,hw-f),
             (hd-f,hw), (-hd+f,hw), (-hd,hw-f), (-hd,-hw+f))
    art.rings([[(p+side*u+up*v) for u,v in bevel] for p in (a,b)], MATERIAL)


def diagonal_frame(low_x, high_x):
    art = Assembly(FRAME)
    for h in (BOTTOM, TOP):
        coated_beam(art, (low_x, PLANE, h), (high_x, PLANE, h), .46, .71)
    # Alternating diagonals read across the open bays from the road view.
    # Inset from the chord faces to avoid coincident visible surfaces at joints.
    joints = tuple((low_x + (high_x-low_x)*i/6, PLANE,
                    TOP if i%2 else BOTTOM) for i in range(7))
    for a,b in zip(joints, joints[1:]):
        coated_beam(art, a, b, .42, .58)
    return art


def apply_frame():
    if bpy.data.collections.get(COLLECTION) or bpy.data.materials.get(MATERIAL):
        raise ValueError("Exterior art review already staged; open a clean source")
    low_x, high_x = facade_contacts()
    assembly = diagonal_frame(low_x, high_x)
    group = bpy.data.collections.new(COLLECTION)
    bpy.context.scene.collection.children.link(group)
    material = bpy.data.materials.new(MATERIAL)
    material.diffuse_color = (.73, .72, .64, 1.0)
    material.use_nodes = True
    body = material.node_tree.nodes["Principled BSDF"]
    body.inputs["Base Color"].default_value = material.diffuse_color
    body.inputs["Roughness"].default_value = .37
    body.inputs["Metallic"].default_value = .16
    obj = assembly.finish(group, {MATERIAL: material})
    obj["vice_exterior_art_review"] = True
    bpy.context.view_layer.update()
    return obj


def add_review_camera(view):
    scene = bpy.context.scene
    pos, target, lens = VIEWS[view]
    data = bpy.data.cameras.new("Exterior frame review camera")
    cam = bpy.data.objects.new(data.name, data)
    scene.collection.objects.link(cam)
    cam.location = pos
    cam.rotation_euler = (Vector(target)-Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    data.lens = lens
    data.sensor_width = 36
    data.sensor_fit = "HORIZONTAL"
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = 768, 432
    scene.render.resolution_percentage = 100
    bpy.context.view_layer.update()
    return cam


def save_capture(path, view):
    scene = bpy.context.scene
    add_review_camera(view)
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.render.film_transparent = False
    scene.render.use_compositing = False
    scene.render.use_sequencer = False
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure, scene.view_settings.gamma = 0,1
    studio = scene.display.shading
    studio.light, studio.color_type = "STUDIO", "SINGLE"
    studio.single_color = (.74, .75, .77)
    # An offline shape check, not a new sun/shadow setup for the project.
    studio.show_shadows, studio.show_cavity = False, True
    studio.cavity_type = "BOTH"
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def new_file(path, suffix, parser):
    if path is None:
        return None
    path = path.resolve()
    if path.exists() or path.suffix != suffix or not path.parent.is_dir():
        parser.error(f"Use a new {suffix} output in an existing directory")
    return path


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--save-preview", type=Path)
    parser.add_argument("--capture", type=Path)
    parser.add_argument("--view", default="canopy", choices=tuple(VIEWS))
    args = parser.parse_args(argv[argv.index("--")+1:] if "--" in argv else [])
    save = new_file(args.save_preview, ".blend", parser)
    capture = new_file(args.capture, ".png", parser)
    if not (capture or (save and args.apply)) or (save and not args.apply):
        parser.error("Provide --capture or both --apply and --save-preview")
    if args.apply:
        apply_frame()
    # Preview files don't include the temporary render camera or display settings.
    if save:
        bpy.ops.wm.save_as_mainfile(filepath=str(save), compress=True)
    if capture:
        save_capture(capture, args.view)


if __name__ == "__main__":
    main()
