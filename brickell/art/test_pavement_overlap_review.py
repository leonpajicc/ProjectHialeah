"""Blender tests against the exact authored mapped district or #44 review scene."""

from array import array
from hashlib import sha256
from pathlib import Path
import sys
from unittest import TestCase, TextTestRunner, defaultTestLoader

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pavement_overlap_review import (
    COLLECTION, LIFT, apply_pavement_overlap, plan_caps, signed_area,
)


def digest(obj):
    result = (obj.type, tuple(tuple(row) for row in obj.matrix_world),
              obj.hide_get(), obj.hide_render, obj.hide_viewport,
              tuple(c.name for c in obj.users_collection),
              tuple((key, repr(obj[key])) for key in sorted(obj.keys())))
    if obj.type == "MESH":
        data = obj.data
        h = sha256()
        for owner, property_name, dtype, size in (
            (data.vertices, "co", "f", 3),
            (data.loops, "vertex_index", "i", 1),
            (data.polygons, "material_index", "i", 1),
        ):
            rows = array(dtype, [0])*(len(owner)*size)
            owner.foreach_get(property_name, rows)
            h.update(rows)
        uv = data.uv_layers.active
        if uv is not None:
            rows = array("f", [0])*(len(uv.data)*2)
            uv.data.foreach_get("uv", rows)
            h.update(rows)
        result += (len(data.polygons), h.hexdigest(),
                   tuple(m.name if m else None for m in data.materials))
    return result


class PavementReview(TestCase):
    def test_a_overlaps_only_and_wrong_art_fails_closed(self):
        source, center, grade, patches = plan_caps()
        self.assertEqual(len(patches), 2)
        self.assertLess(sum(signed_area(patch) for patch in patches), 8)
        self.assertAlmostEqual(grade, -.07, places=6)
        point = source.data.vertices[center.vertices[0]]
        original = point.co.copy()
        try:
            point.co.z += .012
            source.data.update()
            with self.assertRaisesRegex(ValueError, "Missing audited"):
                plan_caps()
            self.assertNotIn(COLLECTION, bpy.data.collections)
        finally:
            point.co = original
            source.data.update()

    def test_b_added_surface_preserves_every_scene_and_collision_object(self):
        source, face, grade, caps = plan_caps()
        material = source.data.materials[face.material_index]
        scene = bpy.context.scene
        settings = (scene.camera, scene.render.engine, scene.world)
        original = {o.name: digest(o) for o in scene.objects}
        colliders = {o.name for o in scene.objects if o.get("vice_box")}
        self.assertEqual(len(colliders), 168)
        obj = apply_pavement_overlap()
        after = {o.name: digest(o) for o in scene.objects}
        self.assertEqual(set(after)-set(original), {obj.name})
        self.assertEqual({name: after[name] for name in original}, original)
        self.assertEqual({o.name for o in scene.objects if o.get("vice_box")}, colliders)
        self.assertEqual(settings, (scene.camera, scene.render.engine, scene.world))
        self.assertEqual(len(obj.data.polygons), 2)
        self.assertEqual(len(obj.data.materials), 1)
        self.assertEqual(obj.data.materials[0], material)
        for polygon, cap in zip(obj.data.polygons, caps, strict=True):
            for j, row in zip(polygon.loop_indices, cap, strict=True):
                p = obj.data.vertices[obj.data.loops[j].vertex_index].co
                uv = obj.data.uv_layers.active.data[j].uv
                for a, b in zip((*p, *uv), (row[0], row[1], grade+LIFT, *row[2:]), strict=True):
                    self.assertAlmostEqual(a, b, places=4)
        self.assertFalse(obj.get("vice_box"))
        with self.assertRaisesRegex(ValueError, "already applied"):
            apply_pavement_overlap()
        print(f"Invariant: {len(original)} existing objects and {len(colliders)} collision markers unchanged.")


if __name__ == "__main__":
    tests = defaultTestLoader.loadTestsFromTestCase(PavementReview)
    if not TextTestRunner(verbosity=2).run(tests).wasSuccessful():
        raise RuntimeError("Actual pavement overlap review tests failed")
