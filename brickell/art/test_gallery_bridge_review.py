"""Exact mapped Blender-source invariance checks for the optional gallery art."""

from array import array
from hashlib import sha256
from pathlib import Path
import sys
from unittest import TestCase, TextTestRunner, defaultTestLoader

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gallery_bridge_review import (
    BED, BED_INTERIOR, BRIDGE, COLLECTION, DECK_BOTTOM, apply_gallery,
    bed_foliage, bridge_skin, require_anchors,
)


def mesh_snapshot(mesh):
    points = array("f", [0.0])*(len(mesh.vertices)*3)
    ids = array("i", [0])*len(mesh.loops)
    face_materials = array("i", [0])*len(mesh.polygons)
    mesh.vertices.foreach_get("co", points)
    mesh.loops.foreach_get("vertex_index", ids)
    mesh.polygons.foreach_get("material_index", face_materials)
    h = sha256(points)
    h.update(ids)
    h.update(face_materials)
    return (h.hexdigest(), len(mesh.polygons), tuple(m.name if m else "" for m in mesh.materials))


def scene_snapshot():
    return {
        o.name: (o.type, tuple(tuple(row) for row in o.matrix_world),
                 o.hide_render, o.hide_viewport, tuple(c.name for c in o.users_collection),
                 mesh_snapshot(o.data) if o.type == "MESH" else o.data.name if o.data else None,
                 tuple(sorted(o.keys())))
        for o in bpy.context.scene.objects
    }


class GalleryReviewTests(TestCase):
    def test_shape_is_small_bounded_repeatable(self):
        fascia, planting = bridge_skin(), bed_foliage()
        self.assertEqual(fascia.vertices, bridge_skin().vertices)
        self.assertEqual(fascia.faces, bridge_skin().faces)
        self.assertEqual(planting.vertices, bed_foliage().vertices)
        self.assertEqual(planting.faces, bed_foliage().faces)
        self.assertTrue(all(DECK_BOTTOM-.055 <= z < 4.2 for _,_,z in fascia.vertices))
        self.assertLess(len(fascia.faces)+len(planting.faces), 1700)
        self.assertGreater(len(set(fascia.surfaces)), 4)
        x0,x1,y0,y1 = BED_INTERIOR
        self.assertTrue(all(x0 < x < x1 and y0 < y < y1 and .56 < z < 1.65
                            for x,y,z in planting.vertices))

    def test_verify_anchor_and_preserve_authored_scene(self):
        bed = bpy.context.scene.objects[BED]
        bed.location.x += .5
        bpy.context.view_layer.update()
        try:
            with self.assertRaisesRegex(ValueError, "Unexpected art bounds"):
                require_anchors()
        finally:
            bed.location.x -= .5
            bpy.context.view_layer.update()
        original = scene_snapshot()
        self.assertIn(BRIDGE, original)
        self.assertIn(BED, original)
        self.assertTrue(any("Collision volumes" in row[4] for row in original.values()))
        collection = apply_gallery()
        modified = scene_snapshot()
        self.assertEqual({name: modified[name] for name in original}, original)
        additions = set(modified) - set(original)
        self.assertEqual(additions, {o.name for o in collection.objects})
        self.assertEqual(len(additions), 2)
        for obj in collection.objects:
            self.assertTrue(obj["gallery_art_review"])
            self.assertEqual(modified[obj.name][4], (COLLECTION,))
            self.assertFalse(obj.data.validate())
        with self.assertRaisesRegex(ValueError, "Review already present|review already present"):
            apply_gallery()
        print(f"Gallery did not modify any of {len(original)} existing objects.")


if __name__ == "__main__":
    suite = defaultTestLoader.loadTestsFromTestCase(GalleryReviewTests)
    if not TextTestRunner(verbosity=2).run(suite).wasSuccessful():
        raise RuntimeError("Gallery review Blender fixture failed")
