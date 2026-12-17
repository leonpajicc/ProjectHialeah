"""Guard the transition from existing scenery to the optical-only backdrop."""
from pathlib import Path
import sys
import unittest

import bpy

sys.path.insert(0,str(Path(__file__).resolve().parent))
from exterior_canopy_art_bay import generate, options
from standalone_gallery_terrace_review import apply_gallery_terrace, choose_gallery_camera
from standalone_far_street_depth_review import (apply_far_street_depth, ROAD_EDGE,
                                               JOINT, FAR_EDGE, SCENE_NAME)


class StaticFarStreetTests(unittest.TestCase):
    def test_optical_grade_is_add_only_and_joins_existing_asphalt(self):
        old=bpy.context.scene
        scene=bpy.data.scenes.new(SCENE_NAME)
        bpy.context.window.scene=scene
        try:
            group,_=generate(scene)
            street=options(scene,"wide","day")
            apply_gallery_terrace(scene)
            cam=choose_gallery_camera(scene)
            bpy.context.view_layer.update()
            before={o.name:(o.as_pointer(),tuple(tuple(row) for row in o.matrix_world))
                    for o in scene.objects}
            layer=apply_far_street_depth(scene)
            self.assertEqual(len(layer.objects),2)
            self.assertEqual(cam,scene.camera)
            self.assertNotEqual(cam,street)
            for name,(pointer,matrix) in before.items():
                self.assertEqual(scene.objects[name].as_pointer(),pointer)
                self.assertEqual(tuple(tuple(r) for r in scene.objects[name].matrix_world),matrix)
            for o in layer.objects:
                self.assertTrue(o.get("vice_exterior_study_only"))
                self.assertFalse(o.get("vice_box") or o.rigid_body)
                self.assertTrue(all(v.co.y>=JOINT and v.co.y<=FAR_EDGE for v in o.data.vertices))
            with self.assertRaises(ValueError):
                apply_far_street_depth(scene)
            bpy.context.view_layer.update()
            d=bpy.context.evaluated_depsgraph_get()
            for y in (JOINT-.023,JOINT+.023,80.4,115.4,162.27):
                left=-ROAD_EDGE+.45 if y<59 else -4.43
                for x in (left,.49,ROAD_EDGE-.45):
                    hit,loc,_,index,obj,_=scene.ray_cast(d,(x,y,.51),(0,0,-1),distance=.56)
                    self.assertTrue(hit)
                    self.assertAlmostEqual(loc.z,0.,places=5)
                    m=obj.evaluated_get(d).data
                    self.assertEqual(m.materials[m.polygons[index].material_index].name,
                                     "Standalone canopy | asphalt stage")
            clear,_loc,*_=scene.ray_cast(d,(-3.4,96.0,22.),(0,1,0),distance=34.0)
            self.assertFalse(clear,msg="Ground-only tool cannot close a skyline with fake planes")
            print("Exact clean joint and asphalt identity: 15/15",flush=True)
        finally:
            bpy.context.window.scene=old
            bpy.data.scenes.remove(scene)


if __name__=="__main__":
    run=unittest.main(argv=[sys.argv[0]],verbosity=2,exit=False).result
    if not run.wasSuccessful():
        raise RuntimeError("Standalone ground extension checks failed")
