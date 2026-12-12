"""Refine the existing arcade's planted approaches and visible construction details."""

import argparse
from math import cos, pi, sin, tau
from pathlib import Path
from random import Random
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from author import Site
from escalators import BOTTOM, CENTERS, EXIT, INCLINE, TOP, architecture, camera, height
from geometry import Assembly
from reference_arcade import bake_probes, shade


PALM_BLADES = ("solitaire mature leaf", "solitaire shaded leaf", "solitaire new leaf")
UP = Vector((0, 0, 1))


def leaflet(art, root, direction, length, width, drop, surface, rng):
    across = UP.cross(direction)
    curl = rng.uniform(-.4, .4)
    # A folded pinna, with a wedge-shaped, uneven end and an arcing midrib.
    # Keep the silhouette in geometry so the leaves write depth and cast rays.
    points = []
    for station, spread in ((0, .08), (.24, .64), (.56, 1), (.84, .90), (1, .64)):
        center = root + direction * (station * length) + UP * (length * (.18 * sin(pi * station) - drop * station**2))
        for blade in (-1, 0, 1):
            tip = direction * (width * rng.uniform(-.22, .07)) if station == 1 else Vector()
            fold = width * spread * (curl * blade - .34 * blade**2)
            points.append(center + across * (blade * width * spread) + UP * fold + tip)
    faces = [(i, i + 3, i + 4, i + 1) for i in range(12) if i % 3 != 2]
    art.add(points, faces, surface)


def palm(art, rng):
    lean = Vector((rng.uniform(.07, .29), rng.uniform(-.23, .19), 0))
    crown = rng.uniform(4.85, 5.25)

    def trunk_point(z):
        return lean * ((z / crown) ** 2) + UP * z

    levels = [(0, .123), (.11, .122)]
    z = .22
    while z < crown - .63:
        radius = .104 - .022 * z / crown + rng.uniform(-.003, .003)
        levels.extend(((z, radius), (z + .012, radius + .003)))
        z += rng.uniform(.14, .26)
    levels.append((crown - .63, .085))

    def ring(z, radius):
        return [trunk_point(z) + Vector((radius * cos(j * tau / 14), radius * sin(j * tau / 14), 0))
                for j in range(14)]

    art.rings([ring(z, radius) for z, radius in levels], "palm bark", cap=False)
    art.rings([ring(crown + z, radius) for z, radius in
               ((-.63, .085), (-.58, .12), (-.31, .142), (-.08, .119), (.07, .068))],
              "solitaire crownshaft")

    for index in range(13):
        angle = index * 2.399963 + rng.uniform(-.24, .24)
        radial = Vector((cos(angle), sin(angle), 0))
        lateral = UP.cross(radial)
        root = trunk_point(crown - .13 + index * .017) + radial * .073
        length = rng.uniform(1.84, 2.55) * (1 - .028 * index)
        lift = .38 + .087 * index + rng.uniform(-.12, .12)
        droop = rng.uniform(.60, 1.0) * (1 - .053 * index)
        sway = rng.uniform(-.27, .27)

        def axis(t):
            return root + radial * (length * t) + lateral * (sway * t * t) + UP * (lift * sin(t * 1.83) - droop * t**2)

        art.line([axis(i / 12) for i in range(13)], .009, "solitaire crownshaft", 5)
        for pinna in range(17):
            for side in (-1, 1):
                t = .16 + .046 * pinna + rng.uniform(-.014, .014)
                taper = sin(pi * (t - .10) / .95) ** .64 * (1.13 - .45 * t)
                direction = (side * lateral + (.26 + .51 * t) * radial).normalized()
                surface = PALM_BLADES[2] if index > 10 else PALM_BLADES[(index + pinna // 6) % 2]
                leaflet(art, axis(t), direction, taper * rng.uniform(.46, .64),
                        taper * rng.uniform(.026, .034), rng.uniform(.22, .69), surface, rng)


def replace_palms(materials):
    palms = sorted((obj for obj in bpy.context.scene.objects
                    if obj.type == "MESH" and obj.name.startswith("Pinnate palm")), key=lambda obj: obj.name)
    if not palms:
        raise ValueError("The arcade source must contain its authored palm placements")
    variants = []
    for index in range(3):
        art = Assembly(f"Solitaire palm geometry {index + 1}")
        palm(art, Random(2173 + index))
        model = art.finish(palms[0].users_collection[0], materials)
        for polygon in model.data.polygons:
            polygon.use_smooth = True
        variants.append(model)
    for index, obj in enumerate(palms):
        variant = variants[index % len(variants)]
        obj.data = variant.data
        for modifier in list(obj.modifiers):
            obj.modifiers.remove(modifier)
        obj.modifiers.new("Triangulated interchange", "TRIANGULATE")
    for variant in variants:
        bpy.data.objects.remove(variant, do_unlink=True)


def escalator_trim(materials):
    collection = bpy.data.collections["Escalators"]
    site = Site(materials, {collection.name: collection, "Collision volumes": bpy.data.collections["Collision volumes"]})
    body_names = []
    for name, center in zip(("Gallery up", "Gallery down"), CENTERS, strict=True):
        body = name + " steel truss, glass guards and comb plates"
        bpy.data.objects.remove(bpy.data.objects[body], do_unlink=True)
        body_names.append(body)
        architecture(site, name, center, include_collision=False)
    site.finish()
    for body in body_names:
        mesh = bpy.data.objects[body].data
        for polygon in mesh.polygons:
            if mesh.materials[polygon.material_index].name == "rubber handrail":
                polygon.use_smooth = True
    trim = Assembly("Escalator landing service covers, seams and skirt brushes")
    for x in CENTERS:
        for y, outward in ((BOTTOM, -1), (EXIT, 1)):
            z = height(y)
            trim.round_box((x, y + outward * .23, z + .008), (1.18, .34, .022),
                           .025, "brushed landing steel", .005)
            for dx in (-.49, .49):
                for offset in (.11, .35):
                    trim.cylinder((x + dx, y + outward * offset, z + .021), .010, .004,
                                  "satin stainless", 10)
            for side in (-1, 1):
                xx = x + side * .487
                trim.box((xx, y + outward * .055, z + .024), (.027, .048, .004), "escalator comb")
        for side in (-1, 1):
            xx = x + side * .531
            trim.line([(xx, y, height(y) + .073) for y in (BOTTOM, INCLINE, TOP, EXIT)],
                      .016, "rubber handrail", 6)
    trim.finish(collection, materials)


def cafe_service(materials):
    station = Assembly("Caliza espresso service and window-side place settings")
    # These sit on existing furniture. Keep the threshold and circulation clear.
    for x, y in ((9.11, -2.63), (12.11, -2.42), (8.36, 8.22), (12.0, 8.22)):
        station.round_box((x - .12, y + .05, .785), (.18, .10, .018), .024, "warm textured oak", .005)
        station.cylinder((x - .12, y + .05, .805), .031, .021, "painted ivory", 16)
        station.cylinder((x - .12, y + .05, .822), .027, .012, "espresso", 16)
        station.round_box((x + .04, y - .14, .784), (.175, .108, .010), .012, "ivory display linen", .003)
    for y, top in ((1.19, 1.30), (1.36, 1.26), (1.51, 1.35)):
        station.cylinder((16.29, y, (1.025 + top) / 2), .052, top - 1.025, "painted ivory", 14, .045)
        station.cylinder((16.29, y, top), .046, .012, "brushed landing steel", 14)
    station.finish(bpy.data.collections["Café"], materials)


def lighting_boutique(materials):
    collection = bpy.data.objects["Deep boutique entries and lit display niches"].users_collection[0]
    display = Assembly("Lumen pendant collection and ceramic table lamps")
    for y, z, radius, surface in (
        (-4.62, 2.37, .21, "ivory display linen"),
        (-4.10, 2.16, .24, "brushed landing steel"),
        (-2.43, 2.63, .19, "ivory display linen"),
        (-1.62, 2.24, .27, "brushed landing steel"),
    ):
        x = -12.83
        display.line(((x, y, 3.19), (x, y, z + .13)), .007, "shadow bronze", 6)
        display.rings([
            [(x + r * cos(i * tau / 24), y + r * sin(i * tau / 24), z + dz)
             for i in range(24)]
            for r, dz in ((radius, -.14), (radius * .95, -.093), (radius * .51, .085), (radius * .41, .13))
        ], surface, cap=False)
        display.cylinder((x, y, z - .102), radius * .79, .012, "linen diffuser", 24)
    for y, z, radius in ((-5.04, .98, .15), (-3.73, .91, .19), (-1.26, 1.12, .13)):
        x = -12.71
        table_height = z - .22
        display.cylinder((x, y, .233), .145, .043, "shadow bronze", 24)
        display.cylinder((x, y, (.254 + table_height) / 2), .029, table_height - .254,
                         "warm textured oak", 14)
        display.cylinder((x, y, table_height), .15, .027, "warm textured oak", 24)
        display.cylinder((x, y, z - .115), .068, .21, "terracotta ceramic", 18, .042)
        display.cylinder((x, y, z + .068), radius, .16, "ivory display linen", 24, radius * .65)
        display.cylinder((x, y, z - .017), radius * .73, .013, "linen diffuser", 24)
        display.box((x + .17, y, z - .205), (.22, .27, .024), "warm textured oak")
    display.finish(collection, materials)
    lights = bpy.data.collections["Lighting"]
    model = Site(materials, {lights.name: lights, "Collision volumes": bpy.data.collections["Collision volumes"]})
    for index, (y, z) in enumerate(((-4.10, 2.16), (-1.62, 2.24)), 1):
        model.lamp(f"Lumen pendant pool {index}", (-12.83, y, z - .16), (1, .82, .59), .52, 1.4)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine-source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if bpy.data.objects.get("Escalator landing service covers, seams and skirt brushes"):
        raise ValueError("Use the arcade source before the detail pass")
    for name, color, roughness, metal in (
        ("solitaire mature leaf", (.043, .158, .023), .54, 0),
        ("solitaire shaded leaf", (.027, .105, .018), .65, 0),
        ("solitaire new leaf", (.09, .235, .033), .51, 0),
        ("solitaire crownshaft", (.113, .186, .044), .63, 0),
        ("brushed landing steel", (.43, .44, .425), .42, .95),
        ("espresso", (.052, .023, .009), .29, 0),
        ("linen diffuser", (.64, .52, .35), .81, 0),
    ):
        shade(name, color, roughness, metal)
    materials = {material.name: material for material in bpy.data.materials}
    diffuser = materials["linen diffuser"].node_tree.nodes["Principled BSDF"]
    diffuser.inputs["Emission Color"].default_value = (.93, .68, .36, 1)
    diffuser.inputs["Emission Strength"].default_value = .63
    replace_palms(materials)
    escalator_trim(materials)
    cafe_service(materials)
    lighting_boutique(materials)
    cameras = bpy.data.collections["Review cameras"]
    camera(cameras, "Arrival planting detail", (-2.34, -5.92, 1.60), (-5.07, -2.47, 3.14))
    camera(cameras, "Escalator landing detail", (2.37, 5.60, 1.60), (.43, 8.33, .46))
    camera(cameras, "Lumen window detail", (-9.38, -5.46, 1.60), (-12.60, -3.10, 1.69))
    scene = bpy.context.scene
    for obj in list(scene.objects):
        if "vice_probe_image" in obj:
            image = bpy.data.images[obj["vice_probe_image"]]
            bpy.data.objects.remove(obj, do_unlink=True)
            bpy.data.images.remove(image)
    bake_probes(scene, args.engine_source.resolve())
    bpy.ops.wm.save_as_mainfile(filepath=str(args.output.resolve()), compress=True)


if __name__ == "__main__":
    main()
