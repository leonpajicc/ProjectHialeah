"""Opt-in surface-only A/B for one imported asphalt overlap; no road edits."""

import argparse
from hashlib import sha256
import json
from math import hypot, isfinite
from pathlib import Path
import sys

import bpy
from mathutils import Matrix

COLLECTION = "Review | asphalt overlap"
OBJECT = "Pavement review | two asphalt overlap caps"
SUPPORT_PREFIX = "Mapped street network |"
# Exact art-face identities from the audited fictional block. These are not
# array indices and cannot accidentally select a different road after re-export.
MAIN = "196a56aab8d73c6a93619504868b92193a845fdb30b07cf19bb22e60f3eeac70"
NEIGHBORS = (
    "09ec5395f629d132294719b5c4e7ad6f026aa7b47bdd8f0c5a50488e18b09f2f",
    "8e65509cfd29d7adffe5975921a41390f8296ffcb0ec6a1f6e4654b8e4ac3a7f",
)
LIFT = .003
BLEED = .025


def fingerprint(mesh, face):
    rows = sorted(tuple(round(v, 5) for v in mesh.vertices[i].co) for i in face.vertices)
    return sha256(json.dumps(rows, separators=(",", ":")).encode()).hexdigest()


def signed_area(poly):
    return .5 * sum(a[0]*b[1] - a[1]*b[0] for a, b in zip(poly, poly[1:]+poly[:1]))


def clip(poly, mask, bleed):
    """Clip in XY, interpolating the source asphalt's original planar UV."""
    for a, b in zip(mask, mask[1:]+mask[:1]):
        dx, dy = b[0]-a[0], b[1]-a[1]
        length = hypot(dx, dy)
        if length <= 1e-7:
            raise ValueError("Degenerate asphalt boundary")
        p = poly[-1]
        dp = dx*(p[1]-a[1]) - dy*(p[0]-a[0]) + bleed*length
        cut = []
        for q in poly:
            dq = dx*(q[1]-a[1]) - dy*(q[0]-a[0]) + bleed*length
            if (dp >= 0) != (dq >= 0):
                t = dp/(dp-dq)
                cut.append(tuple(u+t*(v-u) for u, v in zip(p, q, strict=True)))
            if dq >= 0:
                cut.append(q)
            p, dp = q, dq
        if len(cut) < 3:
            return []
        poly = cut
    return poly


def plan_caps():
    matches = [obj for obj in bpy.context.scene.objects
               if obj.type == "MESH" and obj.name.startswith(SUPPORT_PREFIX)]
    if len(matches) != 1 or matches[0].matrix_world != Matrix.Identity(4):
        raise ValueError("The exact unmoved mapped pavement is required")
    source = matches[0]
    mesh = source.data
    faces = {}
    by_material = {}
    for face in mesh.polygons:
        material = mesh.materials[face.material_index]
        if material is None:
            continue
        by_material.setdefault(material.name, []).append(face)
        if material.name != "asphalt":
            continue
        key = fingerprint(mesh, face)
        if key in (MAIN, *NEIGHBORS):
            if key in faces:
                raise ValueError("Duplicate audited asphalt identity")
            faces[key] = face
    uv = mesh.uv_layers.active
    if len(faces) != 3 or uv is None:
        raise ValueError("Missing audited asphalt faces or their authored UV mapping")
    center = faces[MAIN]
    grade = mesh.vertices[center.vertices[0]].co.z

    def points(face):
        return [tuple(mesh.vertices[i].co[:2]) for i in face.vertices]

    for face in faces.values():
        if (len(face.vertices) != 4 or face.normal.z < .999
                or signed_area(points(face)) < .1
                or any(abs(mesh.vertices[i].co.z-grade) > 1e-6 for i in face.vertices)):
            raise ValueError("The audited pavement join is not an upward coplanar overlap")
    payload = [(*mesh.vertices[mesh.loops[i].vertex_index].co[:2], *uv.data[i].uv)
               for i in center.loop_indices]
    if not all(isfinite(n) for row in payload for n in row):
        raise ValueError("Invalid original asphalt UV")
    caps = []
    for key in NEIGHBORS:
        mask = points(faces[key])
        exact = signed_area(clip(payload, mask, 0))
        patch = clip(payload, mask, BLEED)
        if not 3.15 < exact < 3.45 or not exact < signed_area(patch) < 4:
            raise ValueError("Selection is outside the two bounded surface overlaps")
        caps.append(patch)
    if signed_area(clip(caps[0], caps[1], 0)) > 1e-7:
        raise ValueError("Proposed caps overlap one another")
    # Original paint and curb heights must remain above the cap.
    for name in ("road paint", "salt limestone edge"):
        if not by_material.get(name):
            raise ValueError("Missing original mapped curb or stripe material")
        for face in by_material[name]:
            mask = points(face)
            if signed_area(mask) <= 1e-7:
                continue
            if any(signed_area(clip(cap, mask, 0)) > 1e-7 for cap in caps):
                if min(mesh.vertices[i].co.z for i in face.vertices) <= grade+LIFT+1e-4:
                    raise ValueError("An authored curb or paint surface would be obscured")
    return source, center, grade, caps


def apply_pavement_overlap():
    """Add one static render mesh without mutating any baseline object or world data."""
    if bpy.data.collections.get(COLLECTION) or bpy.data.objects.get(OBJECT):
        raise ValueError("Pavement overlap review is already applied")
    source, face, grade, patches = plan_caps()
    vertices, polygons = [], []
    for patch in patches:
        begin = len(vertices)
        vertices.extend((x, y, grade+LIFT) for x, y, _, _ in patch)
        polygons.append(tuple(range(begin, len(vertices))))
    mesh = bpy.data.meshes.new(OBJECT)
    mesh.from_pydata(vertices, [], polygons)
    mesh.materials.append(source.data.materials[face.material_index])
    uv = mesh.uv_layers.new(name=source.data.uv_layers.active.name)
    for polygon, patch in zip(mesh.polygons, patches, strict=True):
        for i, row in zip(polygon.loop_indices, patch, strict=True):
            uv.data[i].uv = row[2:]
    mesh.update()
    collection = bpy.data.collections.new(COLLECTION)
    bpy.context.scene.collection.children.link(collection)
    obj = bpy.data.objects.new(OBJECT, mesh)
    collection.objects.link(obj)
    obj["vice_pavement_overlap_review"] = True
    obj.modifiers.new("Triangulated interchange", "TRIANGULATE")
    bpy.context.view_layer.update()
    return obj


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    output = args.output.resolve()
    if output.exists() or output == Path(bpy.data.filepath).resolve() or output.suffix != ".blend":
        raise ValueError("This isolated review requires a new .blend output path")
    result = apply_pavement_overlap()
    print(f"Isolated review added {len(result.data.polygons)} asphalt cap faces; road and collision unchanged")
    bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True)


if __name__ == "__main__":
    main()
