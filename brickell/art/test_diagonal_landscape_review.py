"""Blender-only geometric and matched-view fixtures for the optional landscape."""
import math
from pathlib import Path
import sys
import unittest

import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
from diagonal_landscape_review import (
    BEDS, BRIDGE, GROUND, POLES, RIGHT_LEDGE, TRIANGLE_LIMIT,
    apply_diagonal_landscape, cloth_point, model_bed, support_height, support_points,
)
from geometry import Assembly


def previous_state(scene):
    return {o.name:(o.data.name if o.data else None, tuple(v for row in o.matrix_world for v in row),
                   o.hide_render, o.hide_get(), bool(o.get("vice_box")),
                   tuple(m.name for m in o.data.materials) if o.type=="MESH" else ())
            for o in scene.objects}


def sample(scene, slot):
    camera=scene.objects[slot]
    bpy.context.view_layer.update()
    deps=bpy.context.evaluated_depsgraph_get()
    corners=camera.data.view_frame(scene=scene)
    x0,x1=min(v.x for v in corners),max(v.x for v in corners)
    y0,y1=min(v.y for v in corners),max(v.y for v in corners)
    orientation=camera.matrix_world.to_quaternion()
    result={}
    for i in range(93):
        for j in range(52):
            a,b=(i+.5)/93,(j+.5)/52
            vector=Vector(((1-a)*x0+a*x1,(1-b)*y0+b*y1,corners[0].z))
            hit,p,_,_,o,_=scene.ray_cast(deps,camera.matrix_world.translation,
                orientation@vector.normalized(),distance=1000.)
            result[i,j]=(o.name if hit else None,tuple(round(k,4) for k in p) if hit else ())
    return result


class DiagonalLandscapeTests(unittest.TestCase):
    def test_authored_layout_bounded_and_reproducible(self):
        self.assertEqual(sum(b.support==GROUND for b in BEDS),4)
        self.assertEqual(sum(b.support==BRIDGE for b in BEDS),2)
        self.assertEqual(sum(b.support==RIGHT_LEDGE for b in BEDS),1)
        self.assertTrue(all(len(set(support_points(b)))==30 for b in BEDS))
        self.assertLess(POLES[0][2],POLES[1][2])
        self.assertGreater(POLES[0][3],POLES[1][3])
        self.assertTrue(POLES[0][-1])
        self.assertFalse(POLES[1][-1])
        for v in (0,.5,1):
            self.assertEqual(cloth_point(0,v,2,1),(0,0,-v))
        for k,b in enumerate(BEDS):
            a,z=Assembly("one"),Assembly("two")
            for assembly in (a,z):
                model_bed(assembly,b,b.surface_z,k)
            self.assertEqual((a.vertices,a.faces,a.surfaces),(z.vertices,z.faces,z.surfaces))
            self.assertTrue(all(math.isfinite(v) for p in a.vertices for v in p))

    def test_staged_surfaces_visibility_and_unchanged_reverse(self):
        scene=bpy.context.scene
        bpy.context.view_layer.update()
        deps=bpy.context.evaluated_depsgraph_get()
        # A centre asphalt hit cannot be mistaken for placement permission.
        with self.assertRaisesRegex(ValueError,"Unsuitable visual support"):
            support_height(scene,deps,[(76.0,22.0)],GROUND,-.37)
        old=previous_state(scene)
        front="Exterior QA canopy-facing"
        back="Exterior QA open-sky"
        a,b=sample(scene,front),sample(scene,back)
        group=apply_diagonal_landscape()
        bpy.context.view_layer.update()
        now=previous_state(scene)
        self.assertEqual(old,{k:now[k] for k in old})
        self.assertEqual(sum(v[-2] for v in old.values()),168)
        labels={o.name:o["vice_diagonal_landscape_review"] for o in group.objects}
        self.assertEqual(len(labels),9)
        self.assertTrue(all(not o.rigid_body and not o.get("vice_box") and
                            len(o.data.uv_layers)==1 for o in group.objects))
        triangles=sum(len(p.vertices)-2 for o in group.objects for p in o.data.polygons)
        self.assertLessEqual(triangles,TRIANGLE_LIMIT)
        n=sample(scene,front)
        counts={label:sum(name==key for name,_ in n.values()) for key,label in labels.items()}
        self.assertTrue(all(v>0 for v in counts.values()),counts)
        self.assertEqual([idx for idx in a if 40<=idx[0]<=53 and idx[1]<=12 and a[idx]!=n[idx]],[])
        self.assertEqual(b,sample(scene,back))
        with self.assertRaisesRegex(ValueError,"already staged"):
            apply_diagonal_landscape()
        print("DIAGONAL DESIGN:", {"triangles":triangles,"support_samples":244,
                                 "named_visible_cells":counts,
                                 "other_objects_unchanged":len(old),"collision_markers":168},
              flush=True)


if __name__=="__main__":
    result=unittest.main(argv=[sys.argv[0]],verbosity=2,exit=False).result
    if not result.wasSuccessful():
        raise RuntimeError("Diagonal landscape tests failed")
