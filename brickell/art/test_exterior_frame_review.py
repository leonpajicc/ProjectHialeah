"""Run on an exact mapped Blender scene to check an opt-in visual frame."""

from array import array
from hashlib import sha256
from pathlib import Path
from sys import path as sys_path
from unittest import TestCase, TextTestRunner, defaultTestLoader

import bpy
from mathutils import Vector

sys_path.insert(0, str(Path(__file__).resolve().parent))
from exterior_frame_review import (
    COLLECTION, MATERIAL, add_review_camera, apply_frame, diagonal_frame, facade_contacts,
)


def baseline_objects():
    result = {}
    for obj in bpy.context.scene.objects:
        props = (obj.type, tuple(tuple(row) for row in obj.matrix_world),
                 obj.hide_render, obj.hide_viewport, tuple(c.name for c in obj.users_collection),
                 tuple(sorted(obj.keys())))
        if obj.type == "MESH":
            points = array("f", [0.0])*(len(obj.data.vertices)*3)
            indices = array("i", [0])*len(obj.data.loops)
            obj.data.vertices.foreach_get("co", points)
            obj.data.loops.foreach_get("vertex_index", indices)
            mesh_hash = sha256(points)
            mesh_hash.update(indices)
            props += (mesh_hash.hexdigest(), len(obj.data.polygons),
                      tuple(m.name if m else "" for m in obj.data.materials))
        result[obj.name] = props
    return result


def visible_frame_samples(view, expected, width=78, height=44):
    scene = bpy.context.scene
    cam = add_review_camera(view)
    frame = cam.data.view_frame(scene=scene)
    x0,x1 = min(v.x for v in frame),max(v.x for v in frame)
    y0,y1 = min(v.y for v in frame),max(v.y for v in frame)
    basis = cam.matrix_world.to_3x3()
    deps = bpy.context.evaluated_depsgraph_get()
    seen = 0
    in_base = 0
    for y in range(height):
        j = (y+.5)/height
        for x in range(width):
            i = (x+.5)/width
            plane = Vector((x0+(x1-x0)*i, y0+(y1-y0)*j, frame[0].z))
            ray = (basis @ plane).normalized()
            hit, _, _, _, obj, _ = scene.ray_cast(deps, cam.location, ray, distance=185)
            if hit and obj.name == expected:
                seen += 1
                if j < .33:
                    in_base += 1
    return seen, in_base


class ExteriorFrameTests(TestCase):
    def setUp(self):
        scene = bpy.context.scene
        self.original = set(scene.objects)
        self.camera = scene.camera
        self.resolution = (scene.render.resolution_x, scene.render.resolution_y,
                           scene.render.resolution_percentage)

    def tearDown(self):
        scene = bpy.context.scene
        scene.camera = self.camera
        (scene.render.resolution_x, scene.render.resolution_y,
         scene.render.resolution_percentage) = self.resolution
        for obj in set(scene.objects)-self.original:
            bpy.data.objects.remove(obj, do_unlink=True)
        group = bpy.data.collections.get(COLLECTION)
        if group is not None:
            bpy.data.collections.remove(group)
        material = bpy.data.materials.get(MATERIAL)
        if material is not None:
            bpy.data.materials.remove(material)
        bpy.context.view_layer.update()

    def test_topology_mounts_and_no_ground_additions(self):
        a,b = facade_contacts()
        shape = diagonal_frame(a,b)
        self.assertEqual(shape.faces, diagonal_frame(a,b).faces)
        self.assertEqual(shape.vertices, diagonal_frame(a,b).vertices)
        self.assertEqual(len(shape.faces), 80)
        self.assertTrue(all(a - .28 <= p.x <= b + .28 and 6.64 < p.z < 11
                            for p in shape.vertices))
        self.assertLess(max(p.y for p in shape.vertices)-min(p.y for p in shape.vertices), .72)

    def test_scope_and_separate_compositions(self):
        before = baseline_objects()
        self.assertTrue(any("Collision volumes" in p[4] for p in before.values()))
        obj = apply_frame()
        after = baseline_objects()
        self.assertEqual({key: after[key] for key in before}, before)
        self.assertEqual(set(after)-set(before), {obj.name})
        self.assertEqual(after[obj.name][4], (COLLECTION,))
        self.assertFalse(obj.data.validate())
        with self.assertRaisesRegex(ValueError, "already staged"):
            apply_frame()
        north = visible_frame_samples("canopy", obj.name)
        south = visible_frame_samples("striped", obj.name)
        print(f"Screen samples (frame, lower opening): canopy={north}; striped={south}")
        self.assertGreater(north[0], 25)
        self.assertEqual(north[1], 0)
        self.assertEqual(south, (0,0))
        print(f"Preserved all {len(before)} original objects.")


if __name__ == "__main__":
    suite = defaultTestLoader.loadTestsFromTestCase(ExteriorFrameTests)
    if not TextTestRunner(verbosity=2).run(suite).wasSuccessful():
        raise RuntimeError("Exterior frame Blender fixture failed")
