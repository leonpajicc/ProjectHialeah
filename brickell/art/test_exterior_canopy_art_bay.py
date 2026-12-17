"""Standalone art geometry, ordinary glass and two-view opening fixtures."""

from pathlib import Path
import sys
import unittest

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
from exterior_canopy_art_bay import (PALETTE, TRIANGLE_LIMIT, bridge_edges,
                                     generate, grid_fractions, options, roof_point)


class CanopyArtBayTests(unittest.TestCase):
    def test_glazed_roof_is_shallow_and_sits_above_one_deck(self):
        xs,ys=grid_fractions()
        heights=[roof_point(x,y)[2] for x in xs for y in ys]
        self.assertLess(max(heights)-min(heights),3.5)
        self.assertGreater(len(xs),10)
        self.assertGreater(len(ys),5)
        self.assertGreater(ys[-1]-ys[0],8)
        info=bridge_edges()
        self.assertGreater(min(heights)-info["truss_top"],6)
        self.assertLess(info["deck_top"]-info["soffit_bottom"],.42)
        self.assertGreater(info["depth"],4.7)

    def test_no_existing_scene_edits_and_ordinary_alpha_materials(self):
        before=bpy.context.scene
        existing={o.name for o in before.objects}
        scene=bpy.data.scenes.new("Fixture scene exterior only")
        bpy.context.window.scene=scene
        try:
            group,tri=generate(scene)
            self.assertLessEqual(tri,TRIANGLE_LIMIT)
            self.assertEqual({o.name for o in before.objects},existing)
            self.assertTrue(all(o.type=="MESH" and o.get("vice_exterior_study_only") and
                not o.rigid_body and not o.get("vice_box") and len(o.data.uv_layers)==1
                for o in group.objects))
            self.assertEqual(sum("single bridge shell" in o.name for o in group.objects),1)
            self.assertFalse(any("rail" in o.name.lower() and "guard" not in o.name.lower()
                                 for o in group.objects))
            for slot in ("subtle clear roof","bridge guard glass"):
                m=bpy.data.materials["Standalone canopy | "+slot]
                expected=PALETTE[slot][-1]
                self.assertEqual(m.get("vice_surface"),"architectural_glass")
                self.assertAlmostEqual(m.get("vice_blend_alpha"),expected,places=6)
                self.assertAlmostEqual(m.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value,
                                       expected,places=6)
            for name in ("wide","close"):
                cam=options(scene,name,"day")
                bpy.context.view_layer.update()
                cfg=bridge_edges()
                xs,ys=grid_fractions()
                def project(pts):
                    return [world_to_camera_view(scene,cam,Vector(p)) for p in pts]
                top_bridge=max(v.y for v in project(
                    [(x,cfg["north_near"]+.13,cfg["truss_top"]+.175)
                     for x in range(-8,9)]))
                low_canopy=min(v.y for v in project(
                    [roof_point(x,y) for x in range(-8,9) for y in ys]))
                separation=low_canopy-top_bridge
                self.assertGreater(separation,.015,
                                   f"{name}: projected bridge/roof separation {separation:.3f}")
                self.assertLess(low_canopy,.92)
                d=bpy.context.evaluated_depsgraph_get()
                corners=cam.data.view_frame(scene=scene)
                xb=[v.x for v in corners]
                yb=[v.y for v in corners]
                rotation=cam.matrix_world.to_quaternion()
                hits=[]
                for u in (.39,.44,.49,.54,.59):
                    for offset in (.23,.41,.62):
                        v=top_bridge+separation*offset
                        crossing=rotation@Vector((min(xb)+u*(max(xb)-min(xb)),
                            min(yb)+v*(max(yb)-min(yb)),corners[0].z)).normalized()
                        result=scene.ray_cast(d,cam.matrix_world.translation,crossing,distance=140)
                        hits.append(result[4].name if result[0] else None)
                self.assertGreaterEqual(hits.count(None),12,(name,hits))
                print(name,"genuine open samples",hits.count(None),"/",len(hits),
                      "vertical screen separation",round(separation,4),flush=True)
            print("Standalone study art triangle count",tri,flush=True)
        finally:
            bpy.context.window.scene=before


if __name__=="__main__":
    result=unittest.main(argv=[sys.argv[0]],verbosity=2,exit=False).result
    if not result.wasSuccessful():
        raise RuntimeError("Standalone canopy art fixture failed")
