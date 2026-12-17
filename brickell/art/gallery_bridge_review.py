"""Opt-in art study of one fictional atrium bridge; leave the source blend untouched."""

import argparse
from math import cos, pi, sin, tau
from pathlib import Path
from random import Random
from sys import argv, path as sys_path

import bpy
from mathutils import Vector

sys_path.insert(0, str(Path(__file__).resolve().parent))
from geometry import Assembly


COLLECTION = "Review | fictional gallery bridge"
BRIDGE = "Open stair and link bridge"
BED = "Atrium planting island.001"
# Coordinates belong to the existing fictional game model, not a site survey.
HALF_LENGTH = 5.225
BRIDGE_X = -.1
BRIDGE_Y = 20.05
DECK_BOTTOM = 3.85
EDGE = 2.1
BED_INTERIOR = (-.88, 4.48, 22.87, 25.13)
VIEW = ((-2.05, 29.0, 1.68), (.75, 20.2, 3.35), 30.0)

PALETTE = {
    "gallery pearl fascia": ((.69, .65, .56), .32, .26),
    "gallery bronze reveal": ((.135, .089, .05), .36, .47),
    "gallery oak honey": ((.46, .264, .105), .49, 0.0),
    "gallery oak dune": ((.375, .21, .093), .52, 0.0),
    "gallery oak straw": ((.52, .32, .15), .48, 0.0),
    "gallery warm diffuser": ((.78, .53, .30), .38, 0.0),
    "gallery leaf deep": ((.065, .215, .132), .53, 0.0),
    "gallery leaf bright": ((.152, .342, .132), .46, 0.0),
    "gallery leaf stem": ((.174, .253, .075), .62, 0.0),
}


def anchor_bounds(obj):
    return tuple(tuple(fn((obj.matrix_world @ Vector(p))[i] for p in obj.bound_box)
                       for i in range(3)) for fn in (min, max))


def require_anchors():
    """Fail before adding anything if the modeled scene has moved or was already staged."""
    if bpy.data.collections.get(COLLECTION) is not None:
        raise ValueError("Gallery review already present; reopen a clean source")
    for name, expected in (
        (BRIDGE, ((-5.47, 7.973, -.102), (5.33, 22.185, 5.369))),
        (BED, ((-1.1, 22.65, 0.0), (4.7, 25.35, .62))),
    ):
        obj = bpy.context.scene.objects.get(name)
        if obj is None or obj.type != "MESH" or obj.hide_render:
            raise ValueError(f"Expected a visible game-art anchor: {name}")
        if any(abs(v - w) > .035 for a, b in zip(anchor_bounds(obj), expected, strict=True)
               for v, w in zip(a, b, strict=True)):
            raise ValueError(f"Unexpected art bounds: {name}")
    if any(bpy.data.materials.get(name) is not None for name in PALETTE):
        raise ValueError("Review material names are reserved; use a clean source")


def make_materials():
    values = {}
    for name, (color, roughness, metallic) in PALETTE.items():
        material = bpy.data.materials.new(name)
        material.diffuse_color = (*color, 1.0)
        material.use_nodes = True
        body = material.node_tree.nodes.get("Principled BSDF")
        body.inputs["Base Color"].default_value = material.diffuse_color
        body.inputs["Roughness"].default_value = roughness
        body.inputs["Metallic"].default_value = metallic
        # A visible low-level insert only; no light objects or environment changes.
        if name == "gallery warm diffuser":
            body.inputs["Emission Color"].default_value = (1.0, .59, .27, 1.0)
            body.inputs["Emission Strength"].default_value = .12
        values[name] = material
    return values


def bridge_skin():
    art = Assembly("Gallery review | chamfered fascia and warm soffit")
    # Slim chamfered faces remain below and outside visible rail glazing. Exposed
    # width is under 6 cm. Panel joints expose a continuous bronze backer.
    profile = [(-.112, 4.19), (-.006, 4.19), (.043, 4.146), (.056, 4.045),
               (.049, 3.967), (-.016, 3.894), (-.113, 3.894)]
    panel_count = 7
    pitch = 2 * HALF_LENGTH / panel_count
    for side in (-1, 1):
        edge_y = BRIDGE_Y + side * EDGE
        art.box((BRIDGE_X, edge_y-side*.022, 4.04),
                (2*HALF_LENGTH, .092, .278), "gallery bronze reveal")
        for panel in range(panel_count):
            x0 = BRIDGE_X - HALF_LENGTH + panel*pitch + .008
            x1 = x0 + pitch - .016
            shape = tuple(reversed(profile)) if side == 1 else profile
            art.rings([[(x, edge_y+side*d, z) for d, z in shape] for x in (x0, x1)],
                      "gallery pearl fascia")
        art.box((BRIDGE_X, edge_y-side*.128, DECK_BOTTOM-.014),
                (2*HALF_LENGTH-.054, .114, .035), "gallery bronze reveal")
        art.box((BRIDGE_X, edge_y-side*.124, DECK_BOTTOM-.035),
                (2*HALF_LENGTH-.082, .029, .010), "gallery warm diffuser")
    # Narrow, gently staggered tonal contrast for the wood; not a texture repeat.
    width = 2 * (EDGE - .237)
    count = 26
    step = width / count
    rng = Random(94671)
    woods = ("gallery oak honey", "gallery oak dune", "gallery oak straw")
    for n in range(count):
        y = BRIDGE_Y - width/2 + (n+.5)*step
        art.box((BRIDGE_X, y, DECK_BOTTOM-.027),
                (2 * HALF_LENGTH - .12, step - .016, .053), rng.choices(woods, (6, 2, 2))[0])
    return art


def leaf(art, root, angle, stem_height, reach, blade_width, material):
    forward = Vector((cos(angle), sin(angle), 0))
    side = Vector((-sin(angle), cos(angle), 0))
    base = Vector(root) + forward * (reach * .32) + Vector((0, 0, stem_height))
    art.line((root, tuple(base)), .014, "gallery leaf stem", 5)
    steps = 7
    vertices = []
    for i in range(steps+1):
        t = i/steps
        mid = base + forward * (reach*.68*t) + Vector((0, 0, .22*sin(pi*t)-.21*t))
        width = blade_width * max(.012, sin(pi*t))**.74
        vertices.extend(tuple(mid + side*(q*width) + Vector((0, 0, -.09*abs(q)*sin(pi*t))))
                        for q in (-1, 0, 1))
    faces = []
    for i in range(steps):
        j = i*3
        faces.extend(((j, j+3, j+4, j+1), (j+1, j+4, j+5, j+2)))
    art.add(vertices, faces, material)


def bed_foliage():
    art = Assembly("Gallery review | grouped understory inside existing bed")
    rng = Random(921)
    for i, (x, y, height, radial) in enumerate(((.65, 24.11, .71, .48),
                                                (1.65, 24.22, .36, .37),
                                                (2.66, 24.08, .60, .47))):
        phase = rng.uniform(0,tau)
        for n in range(7):
            angle = phase + n*2.399963 + rng.uniform(-.12, .12)
            leaf(art, (x, y, .601), angle, height*rng.uniform(.81,1.14),
                 radial*rng.uniform(.66,1.07), rng.uniform(.105,.165),
                 "gallery leaf deep" if (i+n)%3 == 0 else "gallery leaf bright")
    x0,x1,y0,y1 = BED_INTERIOR
    if any(not (x0 < x < x1 and y0 < y < y1 and .56 < z < 1.65)
           for x,y,z in art.vertices):
        raise ValueError("Review vegetation must remain inside the original soil footprint")
    return art


def apply_gallery():
    require_anchors()
    assemblies = (bridge_skin(), bed_foliage())
    collection = bpy.data.collections.new(COLLECTION)
    bpy.context.scene.collection.children.link(collection)
    materials = make_materials()
    for assembly in assemblies:
        obj = assembly.finish(collection, materials)
        obj["gallery_art_review"] = True
    bpy.context.view_layer.update()
    return collection


def capture_review(path, treatment):
    """Change display settings only in-process; never save these in the staged blend."""
    import _cycles

    scene = bpy.context.scene
    data = bpy.data.cameras.new("Gallery review camera")
    camera = bpy.data.objects.new("Gallery review camera", data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    position, target, lens = VIEW
    camera.location = position
    camera.rotation_euler = (Vector(target)-Vector(position)).to_track_quat("-Z", "Y").to_euler()
    data.lens = lens
    scene.render.resolution_x, scene.render.resolution_y = 720, 405
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.render.film_transparent = False
    scene.render.use_compositing = False
    scene.render.use_sequencer = False
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure, scene.view_settings.gamma = 0.0, 1.0
    if treatment == "neutral":
        scene.render.engine = "BLENDER_WORKBENCH"
        studio = scene.display.shading
        studio.light, studio.color_type = "STUDIO", "SINGLE"
        studio.single_color = (.72, .73, .75)
        studio.show_shadows, studio.show_cavity = True, True
        studio.cavity_type = "BOTH"
        studio.show_specular_highlight = False
    else:
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.seed = 0
        scene.cycles.use_denoising = bool(getattr(_cycles, "with_openimagedenoise", False))
        scene.cycles.samples = 16 if scene.cycles.use_denoising else 48
        for obj in scene.objects:
            if obj.type == "LIGHT":
                obj.hide_render = True
        world = bpy.data.worlds.new("Gallery review matched sky")
        world.use_nodes = True
        sky = world.node_tree.nodes["Background"]
        sky.inputs["Color"].default_value = (.85, .90, 1.0, 1.0)
        sky.inputs["Strength"].default_value = .73
        scene.world = world
        sun = bpy.data.lights.new("Gallery review sun", "SUN")
        sun.energy, sun.angle = 2.2, .16
        key = bpy.data.objects.new(sun.name, sun)
        scene.collection.objects.link(key)
        key.rotation_euler = (.55, -.58, .35)
        # Matching photographic bounce keeps the underside readable in both images.
        area = bpy.data.lights.new("Gallery review neutral bounce", "AREA")
        area.energy, area.shape, area.size = 380, "DISK", 6.1
        fill = bpy.data.objects.new(area.name, area)
        scene.collection.objects.link(fill)
        fill.location = (-2.0, 25.5, 1.6)
        fill.rotation_euler = (Vector((0.8, 20.1, 3.85))-fill.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def new_output(name, suffix, parser):
    if name is None:
        return None
    path = name.resolve()
    if path.exists() or path.suffix != suffix or not path.parent.is_dir():
        parser.error(f"Use a new {suffix} output in an existing directory")
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Add art to an in-memory scene copy")
    parser.add_argument("--save-preview", type=Path, help="Write a new opt-in .blend, not the source")
    parser.add_argument("--capture", type=Path, help="Write one new .png to an existing directory")
    parser.add_argument("--treatment", choices=("neutral","shaded"), default="shaded")
    args = parser.parse_args(argv[argv.index("--")+1:] if "--" in argv else [])
    save = new_output(args.save_preview, ".blend", parser)
    capture = new_output(args.capture, ".png", parser)
    if not (capture or (args.apply and save)) or (save and not args.apply):
        parser.error("Specify --capture or --apply with a new --save-preview")
    if args.apply:
        apply_gallery()
    # Save before any temporary capture-only lights, view settings or camera are created.
    if save:
        bpy.ops.wm.save_as_mainfile(filepath=str(save), compress=True)
    if capture:
        capture_review(capture, args.treatment)


if __name__ == "__main__":
    main()
