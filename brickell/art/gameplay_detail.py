"""Author eye-level finishes and retail displays for the Brickell gameplay route."""
import argparse
from math import cos, pi
from pathlib import Path
import sys

import bmesh
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from author import Site
from geometry import Assembly
from reference_arcade import shade


def refine_glass(materials):
    for name, alpha, roughness in (
        ("store glass", .055, .055),
        ("balustrade", .040, .075),
        ("canopy glass", .028, .092),
    ):
        material = materials[name]
        material["vice_blend_alpha"] = alpha
        material.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = roughness
    for name, strength in (("stone", .13), ("plaster", .15), ("terrazzo", .12), ("granite", .16)):
        for node in materials[name].node_tree.nodes:
            if node.type == "NORMAL_MAP":
                node.inputs["Strength"].default_value = strength


def retail(materials):
    front = bpy.data.objects["Deep boutique entries and lit display niches"]
    collection = front.users_collection[0]
    mesh = bmesh.new()
    mesh.from_mesh(front.data)
    repeated = {"bronze", "walnut", "terracotta ceramic", "painted ivory"}
    faces = [
        face for face in mesh.faces
        if front.data.materials[face.material_index].name in repeated
        and -13.23 < face.calc_center_median().x < -12.30
        and .34 < face.calc_center_median().z < 1.36
    ]
    bmesh.ops.delete(mesh, geom=faces, context="FACES")
    mesh.to_mesh(front.data)
    mesh.free()

    shade("espresso oak", (.10, .053, .030), .54)
    shade("woven coral", (.30, .073, .051), .94)
    shade("glazed sea green", (.026, .19, .157), .31)
    shade("brushed nickel", (.28, .30, .32), .34, .78)
    shade("frame gasket", (.022, .023, .019), .90)
    materials.update({mat.name: mat for mat in bpy.data.materials})
    display = Assembly("Paloma textiles, Marée ceramics and Forme shelving")
    for x, y, width in ((-12.30, -3.12, 5.10), (-12.05, 4.55, 7.40),
                        (-12.30, 13.03, 6.20), (-12.05, 23.02, 8.00)):
        for z in (.218, 3.19):
            display.box((x + .019, y, z), (.049, width - .23, .027), "frame gasket")
        for side in (-1, 1):
            display.box((x + .02, y + side * (width / 2 - .13), 1.70),
                        (.05, .039, 2.99), "frame gasket")
        for offset in (-.34, .34):
            display.box((x - .10, y + width * offset, .208), (.09, .039, .014), "brushed nickel")

    for y, z, surface in ((3.11, 1.65, "woven coral"), (4.55, 1.88, "ivory display linen"),
                            (5.82, 1.54, "honed green")):
        display.line(((-12.72, y - .46, 2.46), (-12.72, y + .46, 2.46)), .012, "brushed nickel")
        display.quad([(-12.72 + .023*cos(i*pi), y+(i%2-.5)*.75, height)
                      for i,height in ((0, z), (1, z-.15), (1, 2.45), (0, 2.45))], surface)
        display.round_box((-12.72, y, .49), (.52, .82, .14), .055, "espresso oak")
        for layer in range(3):
            display.round_box((-12.71, y+.024*layer, .59+.044*layer),
                              (.26, .40, .052), .03, surface)
    for level in range(3):
        z = .60 + .62 * level
        display.box((-12.99, 13.03, z), (.45, 4.55, .042), "warm textured oak")
        for n in range(5 - level):
            y = 11.19 + .81*n + .17*(level % 2)
            radius = .090 + .021*((n + 2*level) % 4)
            material = ("glazed sea green", "painted ivory", "terracotta ceramic")[(n+level)%3]
            display.cylinder((-12.88, y, z + .112), radius, .19, material, 24, radius * .68)
            display.cylinder((-12.88, y, z + .226), radius*.61, .045, material, 24)
    for y in (20.76, 22.94, 25.12):
        for z in (.41, 1.20, 1.94, 2.58):
            display.box((-12.75, y, z), (.53, 1.90, .060), "espresso oak")
        for side in (-1, 1):
            display.box((-12.62, y + side*.91, 1.50), (.052, .052, 2.28), "brushed nickel")
        for i in range(8):
            display.box((-12.73, y - .74 + i*.123, 1.35+(i%3)*.016),
                        (.29, .082, .23 + (i%3)*.032),
                        ("woven coral", "ivory display linen", "honed green")[i%3])
    display.finish(collection, materials)

    # Add local pools behind the panes. The surrounding arcade keeps its local probes.
    lights = bpy.data.collections["Lighting"]
    site = Site(materials, {lights.name: lights})
    for name, x, y, tint, power in (
        ("Paloma display", -12.64, 4.55, (1, .86, .70), 1.25),
        ("Marée shelving", -12.94, 13.03, (.82, .91, 1), 1.35),
        ("Forme shelving", -12.67, 23.02, (1, .76, .55), 1.4),
    ):
        site.lamp(name, (x, y, 2.96), tint, power, 3.6)


def street_detail(materials):
    art = Assembly("Arrival drains, access covers and furniture wear surfaces")
    for x in (-5.08, 4.83):
        for y in (-8.4, -4.5, .80, 4.20):
            art.box((x, y, .013), (.19, .70, .020), "brushed nickel")
            for blade in range(16):
                art.box((x, y-.325+blade*.042, .024), (.143, .018, .004), "frame gasket")
    for x, y in ((-3.9,-6.2),(3.68,-1.5),(-4.1,3.4)):
        art.round_box((x,y,.013), (.43,.49,.026), .04, "brushed nickel", .006)
        for side in (-1,1):
            art.box((x,y+side*.20,.029), (.28,.018,.004), "frame gasket")
    art.finish(bpy.data.collections["Lighting"], materials)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    materials = {mat.name: mat for mat in bpy.data.materials}
    refine_glass(materials)
    retail(materials)
    street_detail(materials)
    scene = bpy.context.scene
    scene.world["vice_daylight_strength"] = .94
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = .94
    sun = bpy.data.objects["Florida sun"]
    sun["vice_intensity"] = 2.45
    sun.data.energy *= .74
    bpy.ops.wm.save_as_mainfile(filepath=str(args.output.resolve()), compress=True)


if __name__ == "__main__":
    main()
