"""Actual Blender authoring tests plus isolated queries on emitted box poses."""

import argparse
from array import array
from hashlib import sha256
from pathlib import Path
import sys
from unittest import TestCase, TextTestRunner, defaultTestLoader
from uuid import uuid5

import bpy
from mathutils import Quaternion, Vector
from mathutils.bvhtree import BVHTree

FILE = Path(__file__).resolve()
p = argparse.ArgumentParser()
p.add_argument("--hialeah-source", type=Path, default=FILE.parents[2])
args = p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
sys.path[:0] = [str(FILE.parent), str(args.hialeah_source), str(args.hialeah_source/"brickell/art")]
from brickell.package import boxes
from handoff import AXIS, DISTRICT, pose
from legacy_scenery_collision_review import REMOVE, TRIM, apply_scenery_colliders, plan_scenery_colliders
from legacy_curb_reconciliation import (FACETS, PLANTERS, RAILS, mesh_by_prefix, near_face,
                                         original_box, visual_planter)

EXACT_IDS = {
    TRIM[0]: "b2a132c3-e87b-5f9d-8262-c9ef3ae14f6a",
    TRIM[1]: "f3a1b8c0-0fb8-5409-a9eb-eb256ff70228",
    TRIM[2]: "a917c374-5ecf-5fce-886e-3db916a1052f",
    REMOVE[0]: "38e9da7a-d6ca-546d-ab44-3d96fb005bb8",
    REMOVE[1]: "3b8a4d7d-4320-55f7-90a7-b353bd18f055",
}
FLOORS = ("Transit block main footway", "Transit block south sidewalk")
PRESERVED_PIER = "Transit podium end pier 75.9"
PIER_ID = "2e27f19e-2ad6-52e4-9bcc-0ded95dfed77"


def has_visible_structural_pier():
    marker = original_box(PRESERVED_PIER)
    point = marker.points()
    art = mesh_by_prefix("Eighth Street | limestone plinth")
    wanted = [[point[i] for i in f] for f in FACETS]
    available=[]
    for p in art.data.polygons:
        if art.data.materials[p.material_index].name == "salt limestone edge":
            available.append([tuple(art.data.vertices[i].co) for i in p.vertices])
    return (not art.hide_get() and not art.hide_render
            and all(sum(near_face(f, original) for f in available)==1 for original in wanted))


def record_id(name):
    return str(uuid5(DISTRICT, "collision/"+name))


def exported_rows():
    authored = {obj.name: pose(obj) for obj in bpy.context.scene.objects if obj.get("vice_box")}
    lines = boxes(authored, lambda name: uuid5(DISTRICT, name), 1)
    return {line.split()[1]: line for line in lines}


class BoxQueries:
    """Independent nearest ray queries on the actual staged VICE box transforms."""
    def __init__(self, rows):
        vertices, faces = [], []
        self.owners = []
        for entity, row in rows.items():
            tokens = row.split()
            if tokens[2] != "spatial" or tokens[7] != "transform" or tokens[15:17] != ["rigid_box", "static"]:
                raise ValueError("Expected the portable static scenery box ABI")
            origin = Vector(tuple(map(float, tokens[3:6])))
            qx, qy, qz, qw, sx, sy, sz = map(float, tokens[8:15])
            hx, hy, hz = map(float, tokens[17:20])
            rotation = Quaternion((qw, qx, qy, qz)).normalized()
            start = len(vertices)
            vertices.extend(origin+rotation@Vector((x*sx*hx, y*sy*hy, z*sz*hz))
                            for z in (-1, 1) for x, y in ((-1,-1),(1,-1),(1,1),(-1,1)))
            faces.extend(tuple(start+v for v in face) for face in FACETS)
            self.owners.extend([entity]*len(FACETS))
        self.bvh = BVHTree.FromPolygons(vertices, faces, all_triangles=False)

    def nearest(self, a, vector, distance):
        point, _, i, travel = self.bvh.ray_cast(AXIS @ Vector(a), AXIS @ Vector(vector), distance)
        return self.owners[i] if point is not None else None, travel


def scene_signature(obj):
    sig = (obj.type, tuple(tuple(r) for r in obj.matrix_world), obj.hide_render, obj.hide_get(),
           obj.hide_viewport, tuple(c.name for c in obj.users_collection),
           tuple((k, repr(obj[k])) for k in sorted(obj.keys())))
    if obj.type == "MESH":
        mesh = obj.data
        h = sha256()
        for items, name, dtype, width in ((mesh.vertices, "co", "f", 3),
                                           (mesh.loops, "vertex_index", "i", 1),
                                           (mesh.polygons, "material_index", "i", 1)):
            rows = array(dtype, [0])*(len(items)*width)
            items.foreach_get(name, rows)
            h.update(rows)
        if uv := mesh.uv_layers.active:
            rows = array("f", [0])*(len(uv.data)*2)
            uv.data.foreach_get("uv", rows)
            h.update(rows)
        sig += (h.hexdigest(), tuple(m.name if m else None for m in mesh.materials))
    return sig


def cross_probe(mark, axis, along):
    other = 1-axis
    origin = list(mark.center)
    origin[axis] = along
    origin[other] -= mark.size[other]*.5 + .04
    ray = [0., 0., 0.]
    ray[other] = 1.
    return origin, ray, mark.size[other]+.08


def bed_probes(old):
    for dx in (-.31, 0., .31):
        for dy in (-.31, 0., .31):
            top = old.center[2]+old.size[2]*.5
            yield ((old.center[0]+dx*old.size[0], old.center[1]+dy*old.size[1], top+.04),
                   (0, 0, -1), .09)


class LegacySceneryCollisionReview(TestCase):
    def same_hit(self, before, after, probe):
        old_id, old_distance = before.nearest(*probe)
        new_id, new_distance = after.nearest(*probe)
        self.assertEqual(old_id, new_id)
        self.assertIsNotNone(old_id)
        # The BVH uses float32 vertices and may choose a different triangle.
        self.assertAlmostEqual(old_distance, new_distance, delta=2e-5)

    def test_a_wrong_original_marker_or_unreviewed_visual_fail_closed(self):
        original_rows = exported_rows()
        collider = bpy.context.scene.objects[TRIM[0]]
        position = collider.location.x
        try:
            collider.location.x += .02
            with self.assertRaisesRegex(ValueError, "Unrecognized decorative collider"):
                apply_scenery_colliders()
        finally:
            collider.location.x = position
            bpy.context.view_layer.update()
        marker = original_box(REMOVE[0])
        art = visual_planter(marker)
        try:
            art.hide_render = False
            with self.assertRaisesRegex(ValueError, "exact decorative planting"):
                apply_scenery_colliders()
        finally:
            art.hide_render = True
        self.assertEqual(original_rows, exported_rows())

    def test_b_only_owned_scattered_scenery_shapes_change_and_queries_verify_identity(self):
        self.assertEqual({name: record_id(name) for name in EXACT_IDS}, EXACT_IDS)
        scene = bpy.context.scene
        old, trimmed = plan_scenery_colliders()
        before = {o.name: scene_signature(o) for o in scene.objects}
        original = exported_rows()
        self.assertEqual(len(original), 168)
        baseline = BoxQueries(original)
        apply_scenery_colliders()
        out = exported_rows()
        after = {o.name: scene_signature(o) for o in scene.objects}
        self.assertEqual(len(out), 166)
        self.assertEqual(set(before)-set(after), set(REMOVE))
        self.assertEqual({n for n in after if before[n] != after[n]}, set(TRIM))
        self.assertEqual(set(original)-set(out), {EXACT_IDS[n] for n in REMOVE})
        self.assertEqual({i for i in out if original[i] != out[i]}, {EXACT_IDS[n] for n in TRIM})
        self.assertEqual(set(out)-set(original), set())
        result = BoxQueries(out)
        self.assertEqual(record_id(PRESERVED_PIER), PIER_ID)
        self.assertEqual(original[PIER_ID], out[PIER_ID])
        self.assertTrue(has_visible_structural_pier())
        empty = kept = visible_structure = 0
        for name in TRIM:
            owner = old[name]
            cap = trimmed[name]
            axis = cap.rail_axis
            outside = (owner.bounds()[axis][0], cap.bounds()[axis][0],
                       cap.bounds()[axis][1], owner.bounds()[axis][1])
            for a, b in ((outside[0], outside[1]), (outside[2], outside[3])):
                if b-a < .02:
                    continue
                for frac in (.10, .30, .50, .70, .90):
                    probe = cross_probe(owner, axis, a+(b-a)*frac)
                    self.assertEqual(baseline.nearest(*probe)[0], EXACT_IDS[name])
                    nearest = result.nearest(*probe)[0]
                    if nearest is None:
                        empty += 1
                    else:
                        self.assertEqual((name,nearest),(TRIM[1],PIER_ID),
                                         "Unexpected leftover in a reviewed decorative rail cut")
                        visible_structure += 1
            a, b = cap.bounds()[axis]
            for frac in (.10, .30, .50, .70, .90):
                probe = cross_probe(cap, axis, a+(b-a)*frac)
                self.assertEqual(baseline.nearest(*probe)[0], EXACT_IDS[name])
                self.same_hit(baseline, result, probe)
                kept += 1
        for name in REMOVE:
            for probe in bed_probes(old[name]):
                self.assertEqual(baseline.nearest(*probe)[0], EXACT_IDS[name])
                self.assertIsNone(result.nearest(*probe)[0],
                                  f"Another collider remains inside a removed decorative bed: {name}")
                empty += 1

        for name in (*FLOORS, PLANTERS[0]):
            marker = original_box(name)
            for ox in (-.21, 0., .21):
                p = (marker.center[0]+ox*marker.size[0], marker.center[1],
                     marker.center[2]+marker.size[2]*.5+.05)
                probe = (p, (0,0,-1), .09)
                self.assertEqual(baseline.nearest(*probe)[0], record_id(name))
                self.same_hit(baseline, result, probe)
                kept += 1
        for name in RAILS[len(TRIM):]:
            marker = original_box(name)
            axis = 0 if marker.size[0] > marker.size[1] else 1
            probe = cross_probe(marker, axis, marker.center[axis])
            self.assertEqual(baseline.nearest(*probe)[0], record_id(name))
            self.same_hit(baseline, result, probe)
            kept += 1
        self.assertEqual(empty,37)
        self.assertEqual(visible_structure,1)
        print(f"Fixture: {empty} removed-volume rays now clear; one still hits the verified visible pier. "
              f"{kept} retained rail, planter and floor rays preserve ID and distance. 163 other boxes unchanged.")
        with self.assertRaises(ValueError):
            apply_scenery_colliders()


if __name__ == "__main__":
    tests = defaultTestLoader.loadTestsFromTestCase(LegacySceneryCollisionReview)
    if not TextTestRunner(verbosity=2).run(tests).wasSuccessful():
        raise RuntimeError("Actual scenery collider fixture failed")
