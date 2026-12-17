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
        self.assertGreater(info["deck_top"]-info["soffit_bottom"],1.0)
        self.assertLess(info["deck_top"]-info["soffit_bottom"],1.25)
        self.assertGreater(info["truss_top"]-info["deck_top"],3.2)
        self.assertGreater(info["guard_top"],info["truss_top"])
        self.assertGreater(info["truss_top"]-info["gallery_cap"],.35)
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
            for slot in ("subtle clear roof","bridge guard glass","shadowed blue glazing"):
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
                y=cfg["north_near"]
                top_bridge=max(v.y for v in project(
                    [(x,yy,h) for x in range(-8,9) for yy,h in
                     ((y+.14,cfg["truss_top"]+.136),(y+.72,cfg["guard_top"]+.028))]))
                underside=min(v.y for v in project(
                    [(x,y+.63,cfg["soffit_bottom"]) for x in range(-8,9)]))
                self.assertGreater(top_bridge-underside,.17,
                                   f"{name}: bridge vertical coverage too shallow")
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


    def test_bridge_has_a_closed_bounded_cross_section_and_localized_lenses(self):
        old=bpy.context.scene
        scene=bpy.data.scenes.new("Deep scenic shell only")
        bpy.context.window.scene=scene
        try:
            group,_=generate(scene)
            bpy.context.view_layer.update()
            d=bpy.context.evaluated_depsgraph_get()
            info=bridge_edges()
            near=info["north_near"]
            bottom,deck=info["soffit_bottom"],info["deck_top"]
            truss,upper=info["truss_top"],info["guard_top"]
            def material_from_ray(at,direction):
                did_hit,loc,_,index,obj,_=scene.ray_cast(d,at,direction,distance=7)
                if not did_hit:
                    return None,None
                mesh=obj.evaluated_get(d).data
                return mesh.materials[mesh.polygons[index].material_index].name,loc
            matte,point=material_from_ray((0,near+.95,bottom-.50),(0,0,1))
            self.assertIn("broad graphite soffit",matte)
            self.assertAlmostEqual(point.z,bottom,places=4)
            angled,_=material_from_ray((0,near-.75,bottom+.36),(0,1,0))
            self.assertIn("broad graphite soffit",angled)
            lens,_=material_from_ray((9.53,near+.82,bottom-.25),(0,0,1))
            self.assertIn("diffuse honey lens",lens)
            # Vertically deep glazing is behind the structural W. An unshown
            # backing closes the artwork just beyond that separate recess.
            rain_screen,front=material_from_ray((-.83,near+1.05,deck+2.35),(0,1,0))
            self.assertIn("shadowed blue glazing",rain_screen)
            backing,back=material_from_ray((-.83,near+3.22,deck+2.35),(0,1,0))
            self.assertIn("gallery backing",backing)
            self.assertGreater(front.y-near,2.7)
            self.assertLess(back.y-front.y,1.0)
            transparent,_=material_from_ray((-.83,near+.39,(truss+upper+.07)/2),(0,1,0))
            self.assertIn("bridge guard glass",transparent)
            warm=bpy.data.materials.get("Standalone canopy | muted gallery glow")
            self.assertLessEqual(warm.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value,.65)
            self.assertEqual(len([o for o in group.objects if "closed fictional gallery" in o.name]),1)
        finally:
            bpy.context.window.scene=old
            bpy.data.scenes.remove(scene)


if __name__=="__main__":
    result=unittest.main(argv=[sys.argv[0]],verbosity=2,exit=False).result
    if not result.wasSuccessful():
        raise RuntimeError("Standalone canopy art fixture failed")
