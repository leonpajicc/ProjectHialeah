"""Replace the compressed context at export, retaining arcade interaction geometry."""

import argparse, json, math, sys
from pathlib import Path
import bpy, bmesh
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from geometry import Assembly
from reference_arcade import shade
from survey_context import envelope

sys.path.insert(0, str(HERE.parent.parent))
from brickell.ribbon_form import SPANS, blade_mesh, divisions, roof_point, station_centers


def facade(art, b, near):
    name = b.get("name", "")
    high = b.get("roof", b.get("roof_m"))
    base = b.get("base", b.get("base_m"))
    residential = name in (
        "Rise",
        "Reach",
        "Brickell Heights east",
        "Brickell Heights west",
        "Solitair",
        "SLS Lux",
    )
    stories = max(1, round((high - base) / (3.35 if residential else 3.85)))
    step = (high - base) / stories
    for ring in b["rings"]:
        for j, (p, q) in enumerate(zip(ring, ring[1:] + ring[:1])):
            x, y = p
            length = math.dist(p, q)
            if length < 1:
                continue
            u, v = (q[0] - x) / length, (q[1] - y) / length

            def pt(t, d, h):
                return (x + u * t + v * d, y + v * t - u * d, h)

            def band(z, h, d, s, l=0, r=length):
                art.quad(
                    [pt(l, d, z), pt(r, d, z), pt(r, d, z + h), pt(l, d, z + h)], s
                )

            if not near:
                if length > 4 and high > 10:
                    for k in range(stories):
                        band(
                            base + k * step,
                            0.46,
                            0.035,
                            "pearl slab" if high > 50 else "sand fin",
                        )
                continue
            bays = max(1, round(length / (2.95 if residential else 2.25)))
            for k in range(stories):
                z = base + k * step
                depth = 1.42 if residential else (0.52 if "podium" in name else 0.22)
                band(z, 0.28, depth, "pearl slab")
                art.quad(
                    [
                        pt(0, 0, z),
                        pt(length, 0, z),
                        pt(length, depth, z),
                        pt(0, depth, z),
                    ],
                    "soffit",
                )
                art.quad(
                    [
                        pt(0, depth, z + 0.28),
                        pt(length, depth, z + 0.28),
                        pt(length, 0, z + 0.28),
                        pt(0, 0, z + 0.28),
                    ],
                    "sand fin",
                )
                if residential:
                    band(z + 0.28, 0.94, depth - 0.07, "railing")
                    band(z + 1.22, 0.055, depth, "pearl slab")
                elif "podium" in name:
                    band(z + 0.28, 1.25, depth - 0.05, "sand fin")
                else:
                    band(z + 0.28, 0.48, 0.09, "ocean glass")
                for i in range(bays):
                    l, r = length * i / bays, length * (i + 1) / bays
                    key = (i * 37 + j * 17 + k * 73 + i * k * 3) % 29
                    mat = (
                        "transit window lit"
                        if key < 3
                        else (
                            "ocean glass"
                            if key < 14
                            else "smoke glass" if key < 24 else "silver glass"
                        )
                    )
                    band(z + 0.29, step - 0.3, 0.045, mat, l, r)
                    if k < 10 or residential:
                        band(
                            z + 0.28, step - 0.28, 0.08, "soffit", l, min(l + 0.073, r)
                        )
            if name == "EAST Miami" or "podium" in name:
                for i in range(0, bays, 2):
                    l = length * i / bays
                    band(base, high - base, 0.62, "sand fin", l, l + 0.34)
                    art.quad(
                        [
                            pt(l, 0, base),
                            pt(l, 0.62, base),
                            pt(l, 0.62, high),
                            pt(l, 0, high),
                        ],
                        "soffit",
                    )


def ribbon_review_surfaces(art, span):
    """One curved structural cage, with continuous textile between."""
    for station in station_centers(span):
        vertices, faces = blade_mesh(span, station)
        art.add(vertices, faces, "fabric")

    spine = divisions(span, 4.4)
    for across in (-1.0, -.37, .24, 1.0):
        art.line([roof_point(span,t,across) for t in spine],
                 .115 if abs(across) == 1 else .048, "ribbon frame review", 6)
    ribs = divisions(span, 6.2)
    for index, along in enumerate(ribs):
        section = [roof_point(span,along,w) for w in (-1,-.53,0,.53,1)]
        art.line(section,.076,"ribbon frame review",6)
        if index+1 == len(ribs):
            continue
        next_rib = ribs[index+1]
        # Angular overhead glass separated from the rounded textile sweep.
        for w0,w1 in ((-1,-.53),(-.53,0),(0,.53),(.53,1)):
            a,b,c,d = (roof_point(span,t,w) for t,w in
                       ((along,w0),(next_rib,w0),(next_rib,w1),(along,w1)))
            art.panel((a,b,c,d),.018,"ribbon skylight review")
        if index % 2 == 0:
            art.line((section[1],roof_point(span,next_rib,0)),.021,"ribbon frame review",5)
            art.line((section[3],roof_point(span,next_rib,0)),.021,"ribbon frame review",5)


def canopy(b, collection, mats, *, ribbon_review=False):
    art = Assembly("BCC | Climate Ribbon and elevated crossings")
    if not ribbon_review:
        for tri in b["roof_faces"]:
            art.add([(x, y, 19.6) for x, y in tri], [(0, 1, 2)], "railing")
    else:
        frame = shade("ribbon frame review", (.23,.28,.31), .37, .49)
        skylight = shade("ribbon skylight review", (.91,.95,.97), .064)
        skylight["vice_surface"] = "architectural_glass"
        skylight["vice_blend_alpha"] = .032
        mats[frame.name], mats[skylight.name] = frame, skylight
    for span in SPANS:
        vertical, start, end = span.vertical, int(span.start), int(span.end)
        centre, width = span.centre, span.width

        def p(t, w, z):
            return (centre - w, t, z) if vertical else (t, centre + w, z)

        for side in (-1, 1):
            for h in (5.3, 10.4):

                def deck(t, w, z):
                    return p(t, side * (width * 0.5 - w), z)

                art.panel(
                    [
                        deck(start, 0, h),
                        deck(end, 0, h),
                        deck(end, 5, h),
                        deck(start, 5, h),
                    ],
                    0.55,
                    "pearl slab",
                )
                art.panel(
                    [
                        deck(start, 5, h),
                        deck(end, 5, h),
                        deck(end, 5, h + 1.2),
                        deck(start, 5, h + 1.2),
                    ],
                    0.05,
                    "railing",
                )
        if ribbon_review:
            ribbon_review_surfaces(art, span)
        for i in range(end - start):
            t = start + i
            if not ribbon_review:

                def blade(w, d):
                    z = (
                        17.4
                        + 0.76 * math.sin(t * 0.112 + w * 2.4)
                        + 0.94 * w * w
                        + 0.37 * math.sin(t * 0.34)
                    )
                    return p(
                        t + d + 0.55 * math.sin(w * 3 + 0.08 * t),
                        w * width / 2,
                        z + d * (0.72 + 0.42 * w),
                    )

                for j in range(10):
                    a = j / 5 - 1
                    art.panel(
                        [
                            blade(a, 0),
                            blade(a + 0.2, 0),
                            blade(a + 0.2, 0.78),
                            blade(a, 0.78),
                        ],
                        0.035,
                        "fabric",
                    )
            if i % 6 == 0:
                art.panel(
                    [
                        p(t, -width / 2, 19.5),
                        p(t, width / 2, 19.5),
                        p(t, width / 2, 19.15),
                        p(t, -width / 2, 19.15),
                    ],
                    0.15,
                    "soffit",
                )
                for side in (-1, 1):
                    x, y, _ = p(t, side * (width / 2 - 0.45), 0)
                    art.cylinder((x, y, 12.3), 0.18, 14.4, "pearl slab", 10)
    item = art.finish(collection, mats)
    if ribbon_review:
        for polygon in item.data.polygons:
            if item.data.materials[polygon.material_index].name == "fabric":
                polygon.use_smooth = True
        item["vice_ribbon_review"] = True
    return item


def at_grade(collection, mats):
    from random import Random
    from realism import leaf_mesh

    rng = Random(723)
    art = Assembly("SW 8th | pedestrian frontage, portico and planters")
    art.box((8, -32, -0.26), (128, 20, 0.44), "salt limestone edge")
    art.box((12, -59, -0.31), (45, 28, 0.46), "asphalt")
    # Solitair street edge follows the surveyed long side. Recess the glazing
    # behind a stone colonnade. These details are inferred, not tenant surveys.
    for i in range(10):
        x = -9.75 - i * 5.5
        y = -29.4 + 0.016 * (x + 7)
        art.box((x, y + 0.76, 4.1), (5.5, 2.82, 0.31), "lobby travertine")
        art.box((x, y + 0.77, 3.93), (5.46, 2.65, 0.045), "warm textured oak")
        art.box((x, y + 2.11, 4.01), (5.49, 0.115, 0.33), "shadow bronze")
        art.box((x, y + 0.06, 1.85), (5.49, 0.2, 3.7), "transit window shadow")
        art.box((x, y + 0.75, 0.15), (5.49, 1.69, 0.27), "granite")
        for dx in (-2.58, 2.58):
            art.box((x + dx, y + 1.26, 1.95), (0.33, 0.66, 3.96), "lobby travertine")
        for dx in (-1.72, 0, 1.72):
            art.box((x + dx, y + 0.83, 3.89), (0.86, 0.06, 0.025), "transit milk glass")
            art.box(
                (x + dx - 0.82, y + 1.12, 1.99), (0.058, 0.09, 3.46), "shadow bronze"
            )
            art.quad(
                [
                    (x + dx + 0.82, y + 1.11, 0.29),
                    (x + dx - 0.82, y + 1.11, 0.29),
                    (x + dx - 0.82, y + 1.11, 3.74),
                    (x + dx + 0.82, y + 1.11, 3.74),
                ],
                "store glass",
            )
            if dx:
                art.box((x + dx, y + 0.7, 0.54), (1.27, 0.6, 0.59), "espresso oak")
                for j in range(3):
                    art.cylinder(
                        (x + dx + 0.36 * (j - 1), y + 0.65, 1.03),
                        0.125,
                        0.42,
                        "glazed sea green" if j else "linen paper",
                        12,
                        top=0.08,
                    )
            else:
                for delta in (-0.1, 0.1):
                    art.box(
                        (x + delta, y + 1.18, 1.38),
                        (0.035, 0.09, 0.67),
                        "brushed nickel",
                    )
    # Continue the gallery through the opening to the rear court.
    art.box((0, 65, -0.26), (38, 61, 0.50), "stone")
    for x in (-12, 12):
        for h in (5.25, 10.3):
            art.box((x, 64, h), (12, 36, 0.43), "pearl slab")
            art.box((x, 64, h - 0.24), (11.95, 36, 0.064), "warm textured oak")
            art.box((x / 2, 64, h + 0.85), (0.065, 36, 1.28), "railing")
        for j in range(7):
            art.cylinder((x, 46 + 6 * j, 5), 0.46, 10.55, "lobby travertine", 12)
    palms = sorted(
        [
            obj
            for obj in bpy.context.scene.objects
            if obj.name.startswith("Eighth Street solitaire palm")
        ],
        key=lambda o: o.name,
    )
    for i, (x, y) in enumerate(
        [(x, -24.9) for x in (-39, -31, -22, -8, 6, 19, 30, 43, 55)]
        + [(x, -6.6) for x in (-28, -23)]
        + [(x, y) for x in (-7.8, 7.8) for y in (39, 51, 67, 79)]
    ):
        palm = palms[i % len(palms)].copy()
        palm.location = (x, y, 0.46)
        palm.rotation_euler.z = i * 2.4
        palm.scale = (rng.uniform(1.15, 1.49),) * 3
        collection.objects.link(palm)
        art.round_box((x, y, 0.21), (4.4, 1.63, 0.49), 0.16, "transit boardform")
        art.round_box((x, y, 0.46), (4.48, 1.75, 0.12), 0.18, "salt limestone edge")
        art.round_box((x, y, 0.53), (4.14, 1.4, 0.05), 0.16, "soil")
        for j in range(11):
            root = Vector((x + (j - 5) * 0.35, y + rng.uniform(-0.4, 0.4), 0.56))
            for k in range(8):
                a = k * 2.4 + j
                along = Vector(
                    (math.sin(a), math.cos(a), rng.uniform(0.39, 1.47))
                ).normalized()
                leaf_mesh(
                    art,
                    root,
                    along,
                    rng.uniform(0.46, 0.96),
                    0.23,
                    "sea grape new" if k % 3 else "coontie mature",
                )
    for x in (-25, -5, 11, 32):
        art.cylinder(
            (x, -22.5, 2.79), 0.085, 5.6, "powder coated street steel", 10, top=0.055
        )
        art.line(
            [(x, -22.5, 5.25), (x, -22.3, 5.68), (x, -20.5, 5.83)],
            0.049,
            "powder coated street steel",
        )
        art.round_box(
            (x, -20.34, 5.81), (0.39, 0.77, 0.12), 0.12, "powder coated street steel"
        )
        art.box((x, -20.34, 5.74), (0.32, 0.62, 0.04), "transit milk glass")
    art.finish(collection, mats)


def routes(plan, col, mats):
    roads = Assembly(
        "Mapped street network | Miami Avenue, Brickell Plaza, 6th, 7th and 8th"
    )
    rail = Assembly("Metromover | paired tracks along Brickell Plaza")
    for link in plan["paths"]:
        distance = 0
        for p, q in zip(link["path"], link["path"][1:]):
            length = math.dist(p, q)
            if length < 0.02:
                continue
            x, y = p
            dx, dy = (q[0] - x) / length, (q[1] - y) / length

            def point(t, u, z):
                return (x + dx * t - dy * u, y + dy * t + dx * u, z)

            def strip(left, right, height, mat, start=0, end=length):
                roads.quad(
                    [
                        point(start, left, height),
                        point(end, left, height),
                        point(end, right, height),
                        point(start, right, height),
                    ],
                    mat,
                )

            if link["rail"]:
                for u in (-0.81, 0.81):
                    rail.line(
                        [point(0, u, 7.04), point(length, u, 7.04)],
                        0.105,
                        "transit aluminum",
                        6,
                    )
                rail.panel(
                    [
                        point(0, -1.6, 6.56),
                        point(length, -1.6, 6.56),
                        point(length, 1.6, 6.56),
                        point(0, 1.6, 6.56),
                    ],
                    0.83,
                    "transit concrete",
                )
                t = (8 - distance) % 17
                while t < length:
                    a, b, _ = point(t, 0, 0)
                    if min(abs(b - cross) for cross in (-17, 87, 193)) > 6:
                        rail.box((a, b, 2.93), (1.18, 1.18, 6.55), "transit boardform")
                        rail.box((a, b, 5.96), (3.1, 1.49, 0.45), "transit concrete")
                    t += 17
            else:
                lanes = link["lanes"]
                w = 1.66 * lanes + 0.5
                # Use nominal lane widths where the OSM way has no surveyed edge.
                grade = -0.07 + 0.002 * (link["way"] % 5)
                strip(-w, w, grade, "asphalt", -0.15, length + 0.15)
                for side in (-1, 1):
                    strip(
                        w * side - 0.08,
                        w * side + 0.08,
                        grade + 0.025,
                        "salt limestone edge",
                    )
                for lane in range(1, lanes):
                    offset = (lane - lanes * 0.5) * 3.32
                    t = (-distance) % 8
                    while t < length - 0.1:
                        strip(
                            offset - 0.052,
                            offset + 0.052,
                            grade + 0.016,
                            "road paint",
                            t,
                            min(length, t + 2.6),
                        )
                        t += 8
            distance += length
    roads.finish(col, mats)
    rail.finish(col, mats)


def roof_detail(art, part):
    from mathutils.geometry import intersect_point_tri_2d

    name = part["name"]
    if part["roof"] < 16:
        return
    z = part["roof"]
    ring = part["rings"][0]
    for p, q in zip(ring, ring[1:] + ring[:1]):
        if math.dist(p, q) > 0.2:
            art.line([(*p, z + 0.19), (*q, z + 0.19)], 0.23, "pearl slab", 4)
    tris = [[Vector(p) for p in tri] for tri in part["roof_faces"]]
    x, y = zip(*ring)

    def inside(u, v):
        return any(intersect_point_tri_2d(Vector((u, v)), *tri) for tri in tris)

    for u in range(math.ceil(min(x)) + 6, int(max(x)), 14):
        for v in range(math.ceil(min(y)) + 6, int(max(y)), 18):
            if not all(inside(u + i, v + j) for i in (-4, 4) for j in (-4, 4)):
                continue
            if "podium" in name:
                art.box((u, v, z + 0.23), (7.9, 7.9, 0.44), "salt limestone edge")
                art.box((u, v, z + 0.46), (7.5, 7.5, 0.045), "coontie mature")
                continue
            art.box((u, v, z + 0.47), (7.8, 4.1, 0.91), "soffit")
            for i in (-2.55, 0, 2.55):
                art.box((u + i, v, z + 1.36), (2.4, 3.9, 1.03), "transit aluminum")
                for j in (-0.92, 0.92):
                    art.cylinder(
                        (u + i, v + j, z + 1.94), 0.76, 0.16, "transit dark paint", 12
                    )
                    art.cylinder(
                        (u + i, v + j, z + 2.04), 0.22, 0.10, "transit aluminum", 8
                    )


def rebuild(*, ribbon_review=False):
    plan = json.loads((HERE / "centre-plan.json").read_text())
    data = json.loads((HERE / "brickell-context.json").read_text())
    col = bpy.data.collections["Miami-Dade surveyed district context"]
    col["centre_attribution"] = plan["attribution"]
    a, b, c, d, tx, ty = plan["utm_offset_to_site"]
    col["utm_offset_to_site"] = plan["utm_offset_to_site"]
    for o in list(bpy.context.scene.objects):
        if o.name.startswith(
            (
                "Across-street office podium",
                "Eighth Street | south-side offices",
                "Residential frontages | occupied rooms",
                "North street frontage",
                "Rear public viaduct",
                "Metromover pier ",
                "Guideway underlight",
                "Miami-Dade measured envelope",
            )
        ):
            bpy.data.objects.remove(o, do_unlink=True)
        elif o.name.startswith("Metromover | elevated guideway"):
            bm = bmesh.new()
            bm.from_mesh(o.data)
            bmesh.ops.delete(
                bm,
                geom=[v for v in bm.verts if 58.35 < v.co.x < 61.85],
                context="VERTS",
            )
            bm.to_mesh(o.data)
            bm.free()
        elif o.name.startswith("Eighth Street | limestone plinth"):
            bm = bmesh.new()
            bm.from_mesh(o.data)
            bmesh.ops.delete(
                bm, geom=[v for v in bm.verts if v.co.z > 5.1], context="VERTS"
            )
            bm.to_mesh(o.data)
            bm.free()
        elif o.name.startswith(
            ("Miami-Dade bare-earth", "Miami-Dade road centerlines")
        ):
            o.location = (tx, ty, -0.85)
            o.rotation_euler.z = math.atan2(c, a)
    mats = {m.name: m for m in bpy.data.materials}
    for key, rgb, r, m in [
        ("ocean glass", (0.056, 0.169, 0.198), 0.16, 0.54),
        ("silver glass", (0.234, 0.32, 0.354), 0.22, 0.52),
        ("smoke glass", (0.065, 0.113, 0.144), 0.21, 0.43),
        ("pearl slab", (0.76, 0.73, 0.66), 0.41, 0.03),
        ("sand fin", (0.47, 0.392, 0.285), 0.47, 0.12),
        ("soffit", (0.145, 0.124, 0.107), 0.54, 0.16),
        ("fabric", (0.84, 0.81, 0.73), 0.68, 0),
        ("railing", (0.19, 0.35, 0.39), 0.14, 0.22),
    ]:
        mats[key] = shade(key, rgb, r, m)
    mats["railing"].node_tree.nodes["Principled BSDF"].inputs[
        "Alpha"
    ].default_value = 0.39
    mats["railing"]["vice_surface"] = "blend"
    mats["railing"]["vice_blend_alpha"] = 0.39
    for item in data["buildings"]:
        if item["county_id"] in (862242, 862246, 862249, 862250):
            continue
        item["rings"] = [
            [(a * x + b * y + tx, c * x + d * y + ty) for x, y in ring]
            for ring in item["rings"]
        ]
        art = envelope(item)
        facade(art, item, False)
        obj = art.finish(col, mats)
        obj["county_footprint_id"] = item["county_id"]
        obj["lidar_roof_sample_count"] = item["roof_sample_count"]
    for part in plan["parts"]:
        if part["name"] == "Climate Ribbon":
            canopy(part, col, mats, ribbon_review=ribbon_review)
            continue
        art = Assembly("BCC | " + part["name"])
        for tri in part["roof_faces"]:
            points = [(x, y, part["roof"]) for x, y in tri]
            art.add(
                points,
                [
                    (
                        (0, 1, 2)
                        if (Vector(points[1]) - Vector(points[0]))
                        .cross(Vector(points[2]) - Vector(points[0]))
                        .z
                        > 0
                        else (2, 1, 0)
                    )
                ],
                "survey roof",
            )
        roof_detail(art, part)
        facade(art, part, True)
        obj = art.finish(col, mats)
        obj["osm_way"] = part["way"]
    routes(plan, col, mats)
    at_grade(col, mats)
    ground = Assembly("BCC | lower pavement and gallery apron")
    ground.box((48, 34, -0.87), (315, 347, 1.0), "survey ground")
    ground.box((20, 34, -0.19), (84, 12, 0.30), "survey podium")
    ground.finish(col, mats)
    bpy.context.view_layer.update()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ribbon-review", action="store_true",
                        help="Opt into continuous folded canopy art; do not change gameplay")
    parser.add_argument("output", type=Path)
    argv = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else sys.argv[-1:]
    args = parser.parse_args(argv)
    output = args.output.resolve()
    if args.ribbon_review and (output.exists() or output.suffix != ".blend"):
        parser.error("Use a new review-only .blend output file")
    rebuild(ribbon_review=args.ribbon_review)
    bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True)
