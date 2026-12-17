"""Tests for the decorative terrace and independent exterior still cameras."""
from collections import Counter
from pathlib import Path
import sys
import unittest

import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
from exterior_canopy_art_bay import BAY_NAME, bridge_edges, generate, options
from standalone_gallery_terrace_review import (COLLECTION, KEY, LIMITS,
                                               apply_gallery_terrace, choose_gallery_camera)


def frame_hits(scene, camera, w=64, h=36):
    bpy.context.view_layer.update()
    d=bpy.context.evaluated_depsgraph_get()
    corners=camera.data.view_frame(scene=scene)
    mn=(min(f.x for f in corners),min(f.y for f in corners))
    mx=(max(f.x for f in corners),max(f.y for f in corners))
    hits=Counter()
    for j in range(h):
        for i in range(w):
            u,v=(i+.5)/w,(j+.5)/h
            local=Vector((mn[0]+u*(mx[0]-mn[0]),mn[1]+v*(mx[1]-mn[1]),corners[0].z))
            ray=camera.matrix_world.to_quaternion() @ local.normalized()
            did_hit,_,_,_,ob,_=scene.ray_cast(d,camera.location,ray,distance=140)
            hits[ob.name if did_hit else "genuine sky"]+=1
    return hits


class GalleryTerraceTests(unittest.TestCase):
    def test_reject_unassociated_scenes(self):
        s=bpy.data.scenes.new("Not a standalone review")
        try:
            with self.assertRaisesRegex(ValueError,"standalone canopy"):
                apply_gallery_terrace(s)
            self.assertEqual(len(s.objects),0)
        finally:
            bpy.data.scenes.remove(s)

    def test_ground_band_unchanged_and_two_legible_angles(self):
        old=bpy.context.scene
        s=bpy.data.scenes.new(BAY_NAME)
        bpy.context.window.scene=s
        try:
            kit,tri=generate(s)
            self.assertGreater(tri,20_000)
            street=options(s,"wide","day")
            saved={o.name:(o.as_pointer(),tuple(tuple(r) for r in o.matrix_world))
                   for o in kit.objects}
            self.assertIn(KEY,saved)
            x0,x1,y0,y1,z=LIMITS
            self.assertLess(x1,-9.6)
            self.assertLess(y1,bridge_edges()["north_near"])
            layer=apply_gallery_terrace(s)
            self.assertEqual(layer.name,COLLECTION)
            self.assertIs(s.camera,street)
            self.assertEqual(len(layer.objects),2)
            for name,(pointer,matrix) in saved.items():
                self.assertEqual(s.objects[name].as_pointer(),pointer)
                self.assertEqual(tuple(tuple(r) for r in s.objects[name].matrix_world),matrix)
            for o in layer.objects:
                self.assertEqual(o.type,"MESH")
                self.assertTrue(o.get("vice_exterior_study_only"))
                self.assertFalse(o.get("vice_box") or o.rigid_body)
                self.assertEqual(len(o.data.uv_layers),1)
            with self.assertRaises(ValueError):
                apply_gallery_terrace(s)
            m=bpy.data.materials["Exterior terrace | clear terrace glass"]
            self.assertEqual(m["vice_surface"],"architectural_glass")
            self.assertAlmostEqual(m["vice_blend_alpha"],.104,places=6)
            self.assertAlmostEqual(m.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value,.104,places=6)
            hits=frame_hits(s,street)
            outer="Gallery review | anchored floor and edge"
            rail="Gallery review | outward clear guard"
            bridge="Canopy study | single bridge shell and unified diagonals"
            self.assertGreater(hits[outer],0)
            self.assertGreater(hits[bridge],55)
            gallery=choose_gallery_camera(s)
            hits=frame_hits(s,gallery)
            self.assertGreater(hits[outer],170)
            self.assertGreater(hits[rail],350)
            self.assertGreater(hits["genuine sky"],350)
            self.assertGreater(hits["Canopy study | pale bowed transverse ribs and rim"],100)
            self.assertGreater(hits[bridge],15)
            print("Gallery camera stable first-hit coverage",hits,flush=True)
        finally:
            bpy.context.window.scene=old
            bpy.data.scenes.remove(s)


if __name__=="__main__":
    result=unittest.main(argv=[sys.argv[0]],verbosity=2,exit=False).result
    if not result.wasSuccessful():
        raise RuntimeError("Standalone terrace framing test failed")
