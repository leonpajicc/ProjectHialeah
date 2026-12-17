"""Opt-in physical reconciliation for exactly five authored decorative objects."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

import bpy
from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
from legacy_curb_reconciliation import (
    FACETS, FOLIAGE_PREFIX, GROUP, Member, PLANTERS, RAILS, RAIL_MAT, ROAD_PREFIX,
    foliage_bounds, foliage_in_bounds, mesh_by_prefix, near_face, original_box,
    overlaps, rail_members, road_polys, safe_spans, visual_planter,
)

REMOVE = PLANTERS[1:]
TRIM = RAILS[:3]
STUB_PREFIX = "Curb seam review | retained visual rail stubs"
DIGESTS = {
    TRIM[0]: "69a8f7712684d15c222e5e5bae5d9639588161ae62c669e8cea516e9060e5b75",
    TRIM[1]: "e9f4cf5b8a46cd8ea08de18c940559e83a91b5630a659c3bf86f87fe8dee9621",
    TRIM[2]: "2740454de9bf0333bd5a56c48d2261f61b70b7a1597aecf347c70b27aaa79c59",
    REMOVE[0]: "20ea31c64be69e76103b31ae0ab8f730827b4ee97af79fe6041925080fe83aa4",
    REMOVE[1]: "3319a9a29b23a56fd254d87516085f89f133195fb5cdc4954e0c45f3ced96620",
}


def checked_marker(name):
    mark = original_box(name)
    obj = bpy.context.scene.objects[name]
    values = tuple(round(v, 5) for v in (*mark.center, *mark.size, *obj.rotation_euler))
    h = sha256(json.dumps(values, separators=(",", ":")).encode()).hexdigest()
    if h != DIGESTS[name] or set(obj.keys()) != {"vice_box"}:
        raise ValueError(f"Unrecognized decorative collider marker {name}")
    return mark


def prove_stub_mesh(expected):
    group = bpy.data.collections.get(GROUP)
    if group is None or len(group.objects) != 1:
        raise ValueError("Apply the independently reviewed legacy visual seam before this fixture")
    obj = group.objects[0]
    if not (obj.type == "MESH" and obj.name.startswith(STUB_PREFIX)
            and obj.get("vice_curb_visual_review") is True
            and not obj.get("vice_box") and not obj.hide_get() and not obj.hide_render
            and obj.matrix_world == Matrix.Identity(4)):
        raise ValueError("Expected the exact visible reviewed rail stubs")
    faces = []
    for face in obj.data.polygons:
        mat = obj.data.materials[face.material_index]
        if mat is None or mat.name != RAIL_MAT:
            raise ValueError("Unrecognized visual stub material")
        faces.append(tuple(tuple(obj.data.vertices[i].co) for i in face.vertices))
    for stub in expected:
        points = stub.points()
        for face in FACETS:
            selected = [i for i, candidate in enumerate(faces)
                        if near_face(candidate, [points[j] for j in face])]
            if len(selected) != 1:
                raise ValueError(f"Cannot match retained visible rail stub to {stub.owner}")
            faces.pop(selected[0])
    if faces:
        raise ValueError("Unrecognized faces in the visual stub object")


def plan_scenery_colliders():
    """Fail before any writes unless marker ownership and optional art match exactly."""
    old = {name: checked_marker(name) for name in (*TRIM, *REMOVE)}
    roads = road_polys(mesh_by_prefix(ROAD_PREFIX))
    foliage = mesh_by_prefix(FOLIAGE_PREFIX)
    for name in REMOVE:
        marker = old[name]
        art = visual_planter(marker)
        mask = foliage_bounds(marker)
        if (not art.hide_get() or not art.hide_render or not tuple(overlaps(marker, roads))
                or any(foliage_in_bounds(v.co, mask) for v in foliage.data.vertices)):
            raise ValueError(f"Review must hide the exact decorative planting owned by {name}")
    preserved = original_box(PLANTERS[0])
    visible = visual_planter(preserved)
    if visible.hide_get() or visible.hide_render or tuple(overlaps(preserved, roads)):
        raise ValueError("Protected legacy sidewalk planting must remain visible")
    for name in RAILS[len(TRIM):]:
        if tuple(overlaps(original_box(name), roads)):
            raise ValueError(f"Unexpected overlap outside the reviewed rail set: {name}")

    expected = []
    trimmed = {}
    for name in TRIM:
        marker = old[name]
        axis = 0 if marker.size[0] > marker.size[1] else 1
        full = Member(marker.owner, marker.center, marker.size, axis)
        pieces = safe_spans(full, roads)
        if (len(pieces) != 1 or pieces[0] == full
                or pieces[0].size[axis] >= full.size[axis] or tuple(overlaps(pieces[0], roads))):
            raise ValueError(f"No unambiguous off-asphalt visual interval for {name}")
        keep = pieces[0]
        for i in (1-axis, 2):
            if (keep.size[i], keep.center[i]) != (full.size[i], full.center[i]):
                raise ValueError(f"Unexpected transverse or height change at {name}")
        retained_posts = 0
        for part in rail_members(marker):
            survivors = safe_spans(part, roads)
            if part.rail_axis is None:
                for post in survivors:
                    lo, hi = post.bounds()[axis]
                    a, b = keep.bounds()[axis]
                    if lo < a - 1e-6 or hi > b + 1e-6:
                        raise ValueError(f"A retained post is outside its proposed collider at {name}")
                    retained_posts += 1
            else:
                if len(survivors) != 1 or survivors[0].bounds()[axis] != keep.bounds()[axis]:
                    raise ValueError(f"Physical interval diverges from the visual rail at {name}")
                expected.extend(survivors)
        if not retained_posts:
            raise ValueError(f"No retained posts were found at {name}")
        trimmed[name] = keep
    prove_stub_mesh(expected)
    return old, trimmed


def apply_scenery_colliders():
    """Adjust only the three rail lengths and drop the two hidden bed markers."""
    _, trimmed = plan_scenery_colliders()
    scene = bpy.context.scene
    for name, item in trimmed.items():
        marker = scene.objects[name]
        # Keep the exact existing name/entity identity, box width, height and rotation.
        marker.location[item.rail_axis] = item.center[item.rail_axis]
        marker.scale[item.rail_axis] = item.size[item.rail_axis]
    for name in REMOVE:
        bpy.data.objects.remove(scene.objects[name], do_unlink=True)
    bpy.context.view_layer.update()
    return tuple(sorted(trimmed)), REMOVE


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    path = args.output.resolve()
    if (path.exists() or path == Path(bpy.data.filepath).resolve() or path.suffix != ".blend"
            or not path.parent.is_dir()):
        raise ValueError("Use a separate new .blend scratch output")
    trimmed, removed = apply_scenery_colliders()
    print(f"Opt-in scenery fixture: {len(trimmed)} rail markers shortened, {len(removed)} decorative beds removed")
    bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=True)


if __name__ == "__main__":
    main()
