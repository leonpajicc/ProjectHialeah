"""Opt-in exterior study layered on the mapped Blender scene, never on gameplay."""

import argparse
from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PLAN_PATH = HERE / "centre-plan.json"
REVIEW_COLLECTION = "BCC | Exterior silhouette review"
MAX_CROWN_RISE = 8.5
MAX_BAND_OFFSET = .615  # Below the original facade's .62 m exterior fins.
MAX_PIECES = 320
MAX_TRIANGLES = 6000

PALE = "pearl slab"
DARK = "soffit"
RETURN = "sand fin"


@dataclass(frozen=True)
class Piece:
    batch: str
    part: str
    label: str
    material: str
    vertices: tuple
    faces: tuple

    @property
    def triangles(self):
        return sum(len(face) - 2 for face in self.faces)


def prism(batch, part, label, material, ends):
    # Extrude one closed section. Blender orients the isolated solids outward.
    a, b = map(tuple, ends)
    n = len(a)
    if n != len(b) or n < 3:
        raise ValueError("Invalid review section")
    faces = [(i, (i+1) % n, (i+1) % n+n, i+n) for i in range(n)]
    faces += [tuple(reversed(range(n))), tuple(range(n, 2*n))]
    return Piece(batch, part, label, material, a+b, tuple(faces))


def pairs(ring):
    return zip(ring, ring[1:] + ring[:1])


def cross(a, b, c):
    return (b[0]-a[0])*(c[1]-b[1]) - (b[1]-a[1])*(c[0]-b[0])


def roof_frame(part):
    if len(part["rings"]) != 1 or len(ring := part["rings"][0]) != 4:
        raise ValueError(f"Expected one four-sided crown support for {part['name']}")
    turns = [cross(ring[i], ring[(i+1)%4], ring[(i+2)%4]) for i in range(4)]
    if not (min(turns) > 0 or max(turns) < 0):
        raise ValueError("A crown support is no longer a convex outline")
    longest = max(range(4), key=lambda i: math.dist(ring[i], ring[(i+1)%4]))
    a, b, c, d = ring[longest:] + ring[:longest]
    # Keep the profiles horizontal along the longest edge, in a stable world
    # direction. Bilinear interpolation guarantees every new point stays inside.
    if tuple(a) > tuple(b):
        a, b, c, d = b, a, d, c

    def point(u, v, z):
        return tuple((1-v)*((1-u)*a[i]+u*b[i]) + v*((1-u)*d[i]+u*c[i]) for i in range(2)) + (part["roof"]+z,)
    return point


def crowns(part):
    name = part["name"]
    p = roof_frame(part)
    batch = {
        "EAST Miami": "Notched central crown",
        "Rise": "Raked residential cap",
        "Reach": "Stepped residential cap",
    }[name]

    def shape(label, material, profile, v0, v1):
        return prism(batch, name, label, material,
                     (tuple(p(u, v, z) for u, z in profile) for v in (v0, v1)))

    if name == "EAST Miami":
        yield shape("folded high shoulder", DARK,
                    ((.055,-.02),(.47,-.02),(.47,4.1),(.30,5.75),(.055,8.2)), .12, .88)
        yield shape("high shoulder pale hem", PALE,
                    ((.05,7.99),(.49,3.99),(.49,4.26),(.05,8.26)), .10, .90)
        yield shape("lifted open crown frame", PALE,
                    ((.51,6.74),(.945,7.74),(.945,8.12),(.51,7.12)), .14, .86)
        for u0, u1 in ((.52,.554),(.905,.945)):
            for v0, v1 in ((.14,.22),(.78,.86)):
                yield shape("recessed crown support", DARK,
                            ((u0,-.02),(u1,-.02),(u1,7.90 if u0>.8 else 6.95),
                             (u0,7.90 if u0>.8 else 6.95)), v0, v1)
    elif name == "Rise":
        yield shape("raked cap body", DARK,
                    ((.06,-.02),(.94,-.02),(.94,1.8),(.62,2.75),(.34,5.2),(.06,6.0)), .09, .91)
        yield shape("raked cap brow", PALE,
                    ((.04,5.80),(.34,5.00),(.62,2.55),(.95,1.60),(.95,1.94),
                     (.62,2.89),(.34,5.34),(.04,6.14)), .07, .93)
    else:
        yield shape("two-level cap body", DARK,
                    ((.055,-.02),(.945,-.02),(.945,5.2),(.57,5.2),(.57,3.3),(.055,3.3)), .10, .90)
        for label, u0, u1, height in (("low pale slab",.045,.59,3.3),("high pale slab",.555,.955,5.2)):
            yield shape(label, PALE,
                        ((u0,height-.15),(u1,height-.15),(u1,height+.18),(u0,height+.18)), .075, .925)


def on_segment(point, a, b, tolerance=.04):
    dx, dy = b[0]-a[0], b[1]-a[1]
    length = math.hypot(dx, dy)
    if length < 1e-5:
        return False
    x, y = point[0]-a[0], point[1]-a[1]
    along, across = (x*dx+y*dy)/length, abs(x*dy-y*dx)/length
    return -tolerance <= along <= length+tolerance and across <= tolerance


def exposed_runs(part):
    """Only dress existing long convex perimeter runs, not the atrium cuts."""
    outer = tuple(pairs(part["outline"]))
    for ring in part["rings"]:
        area = sum(p[0]*q[1]-q[0]*p[1] for p, q in pairs(ring))
        if abs(area) < 1.0:
            raise ValueError("Invalid podium loop")
        for a, b in pairs(ring):
            if math.dist(a, b) < 7:
                continue
            if any(on_segment(a, c, d) and on_segment(b, c, d) for c, d in outer):
                yield a, b, 1 if area > 0 else -1


def podium_bands(part):
    name = part["name"]
    batch = f"{name} | stepped facade bands"
    for a, b, winding in exposed_runs(part):
        length = math.dist(a, b)
        tx, ty = (b[0]-a[0])/length, (b[1]-a[1])/length
        nx, ny = ty*winding, -tx*winding

        def point(t, outward, z):
            return a[0]+tx*t+nx*outward, a[1]+ty*t+ny*outward, part["roof"]+z

        def strip(label, material, section, margin):
            return prism(batch, name, label, material,
                         (tuple(point(t, outward, z) for outward, z in section)
                          for t in (margin, length-margin)))

        # Widely spaced pale courses with dark shadow cuts. Offset the courses
        # slightly to avoid a single featureless full-height panel and preserve
        # the existing vertical fins near corners.
        for k, (z, face, margin) in enumerate(((-12.2,.57,.30),(-9.1,.609,.18),(-5.9,.588,.40))):
            yield strip(f"broad pale course {k+1}", PALE,
                        ((.073,z),(.34,z), (face,z+.24),(face,z+1.4),(.073,z+1.4)), margin)
            yield strip(f"deep shadow seam {k+1}", DARK,
                        ((.072,z-.14),(.29,z-.14),(.29,z+.09),(.072,z+.09)), margin+.06)
            yield strip(f"warm soffit return {k+1}", RETURN,
                        ((.076,z-.04),(.339,z-.04),(.339,z+.012),(.076,z+.012)), margin+.04)


def pieces_for(plan):
    """Pure deterministic authoring geometry. The survey input is never edited."""
    result = []
    for part in plan["parts"]:
        if part["name"] in {"Rise", "Reach", "EAST Miami"}:
            result.extend(crowns(part))
        elif part["name"] in {"East podium", "West podium", "North podium"}:
            result.extend(podium_bands(part))
    if (not result or len(result) > MAX_PIECES or
            sum(p.triangles for p in result) > MAX_TRIANGLES):
        raise ValueError("Silhouette review geometry is empty or exceeds its budget")
    names = {item.part for item in result}
    if names != {"Rise", "Reach", "EAST Miami", "East podium", "West podium", "North podium"}:
        raise ValueError("Missing a required crown or podium silhouette")
    return tuple(result)


def apply_silhouette(plan):
    """Call after the normal mapped rebuild, or after another review variant."""
    import bpy
    import bmesh

    if bpy.data.collections.get(REVIEW_COLLECTION) or not bpy.data.objects.get("BCC | Rise"):
        raise ValueError("Apply once to a scene already using the mapped centre rebuild")
    batches = defaultdict(list)
    for piece in pieces_for(plan):
        batches[piece.batch].append(piece)
    if not all(bpy.data.materials.get(name) for name in (PALE, DARK, RETURN)):
        raise ValueError("Missing the stock mapped palette")

    collection = bpy.data.collections.new(REVIEW_COLLECTION)
    bpy.context.scene.collection.children.link(collection)
    for batch, items in batches.items():
        vertices, faces, surfaces = [], [], []
        mats = sorted({item.material for item in items})
        for item in items:
            offset = len(vertices)
            vertices.extend(item.vertices)
            faces.extend(tuple(offset+i for i in face) for face in item.faces)
            surfaces.extend([mats.index(item.material)]*len(item.faces))
        mesh = bpy.data.meshes.new(batch)
        mesh.from_pydata(vertices, [], faces)
        for name in mats:
            mesh.materials.append(bpy.data.materials[name])
        for face, slot in zip(mesh.polygons, surfaces, strict=True):
            face.material_index = slot
        bm = bmesh.new()
        try:
            bm.from_mesh(mesh)
            bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
            bm.to_mesh(mesh)
        finally:
            bm.free()
        mesh.update()
        obj = bpy.data.objects.new("Silhouette review | " + batch, mesh)
        obj["vice_review_only"] = True
        collection.objects.link(obj)
    bpy.context.view_layer.update()
    return collection


def instance_signature(obj):
    source = obj.data.name if obj.data else None
    return (obj.type, source, tuple(tuple(row) for row in obj.matrix_world),
            bool(obj.get("vice_box")), bool(obj.get("vice_escalator")),
            tuple(tuple(v) for v in obj.bound_box), tuple(c.name for c in obj.users_collection))


def main():
    import bpy

    argv = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="new .blend file; never overwrites input")
    parser.add_argument("--report", type=Path, help="new optional JSON validation receipt")
    parser.add_argument("--use-rebuilt", action="store_true", help="layer on a separately generated mapped review scene")
    args = parser.parse_args(argv)
    out = args.output.resolve()
    report = args.report.resolve() if args.report else None
    if (out.suffix != ".blend" or out.exists() or
            report and (report.exists() or report.suffix != ".json")):
        parser.error("Use a new .blend and optional new .json receipt in scratch")

    if not args.use_rebuilt:
        sys.path.insert(0, str(HERE))
        from city_centre import rebuild
        rebuild()

    raw = PLAN_PATH.read_bytes()
    plan = json.loads(raw)
    before = {obj.name: instance_signature(obj) for obj in bpy.context.scene.objects}
    colliders = sum(value[3] for value in before.values())
    if not colliders:
        raise ValueError("The mapped baseline unexpectedly has no authored collision markers")
    review = apply_silhouette(plan)
    after = {obj.name: instance_signature(obj) for obj in bpy.context.scene.objects}
    if any(after.get(name) != item for name, item in before.items()):
        raise ValueError("Silhouette review changed an existing instance")
    if any(obj.get("vice_box") or obj.animation_data for obj in review.objects):
        raise ValueError("A review object is not visual-only")
    if set(after)-set(before) != {obj.name for obj in review.objects}:
        raise ValueError("Silhouette review unexpectedly changed unrelated objects")
    count = 0
    digest = sha256()
    for obj in sorted(review.objects, key=lambda item: item.name):
        mesh = obj.data
        if mesh.validate(verbose=False) or any(face.area < 1e-9 for face in mesh.polygons):
            raise ValueError(f"Invalid decoration topology: {obj.name}")
        mesh.calc_loop_triangles()
        count += len(mesh.loop_triangles)
        digest.update(json.dumps([obj.name, [tuple(v.co) for v in mesh.vertices],
                                  [tuple(p.vertices) for p in mesh.polygons]],
                                 separators=(",",":")).encode())

    if count > MAX_TRIANGLES:
        raise ValueError("Cooked decoration exceeded the review triangle budget")
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True)
    data = {"plan_sha256": sha256(raw).hexdigest(), "review_mesh_sha256": digest.hexdigest(),
            "preserved_scene_instances": len(before), "preserved_collision_markers": colliders,
            "added_meshes": len(review.objects), "added_triangles": count,
            "review_only": True}
    if report:
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(json.dumps(data, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(data))


if __name__ == "__main__":
    main()
