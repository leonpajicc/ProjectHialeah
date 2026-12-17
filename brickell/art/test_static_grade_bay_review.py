"""Actual input fixture: retain the left structural guard and all existing floors."""
from array import array
from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys
from unittest import TestCase,TextTestRunner,defaultTestLoader

import bpy

sys.path.insert(0,str(Path(__file__).resolve().parent))
from static_grade_bay_review import (
    COLLECTION, GRADE, LOW, apply_static_grade_bay, area, difference,
    grade_regions, plan_bay, support_masks,
)
from legacy_curb_reconciliation import RAIL_MAT


def mesh_faces(mesh,skip=()):
    result=Counter()
    uv=mesh.uv_layers.active
    for p in mesh.polygons:
        if p.index in skip: continue
        points=[]
        for lid in p.loop_indices:
            v=mesh.vertices[mesh.loops[lid].vertex_index].co
            points.append(tuple(round(k,6) for k in (*v,*uv.data[lid].uv)))
        result[(mesh.materials[p.material_index].name,tuple(sorted(points)))]+=1
    return result


def snapshot(ob):
    items=(ob.type,tuple(tuple(r) for r in ob.matrix_world),
           ob.hide_get(),ob.hide_render,ob.hide_viewport,
           tuple((k,repr(ob[k])) for k in sorted(ob.keys())),
           tuple(c.name for c in ob.users_collection))
    if ob.type=="MESH":
        data=ob.data
        h=sha256()
        for collection,prop,kind,w in ((data.vertices,"co","f",3),
                                       (data.loops,"vertex_index","i",1),
                                       (data.polygons,"material_index","i",1)):
            rows=array(kind,[0])*(len(collection)*w)
            collection.foreach_get(prop,rows)
            h.update(rows)
        if uv:=data.uv_layers.active:
            rows=array("f",[0])*(len(uv.data)*2)
            uv.data.foreach_get("uv",rows)
            h.update(rows)
        items+=(h.hexdigest(),tuple(m.name if m else None for m in data.materials))
    return items


class StaticGradeBay(TestCase):
    def test_a_support_road_partition_has_no_projected_overlap(self):
        scene=bpy.context.scene
        dg=bpy.context.evaluated_depsgraph_get()
        pieces,metrics=grade_regions(scene,dg)
        masks,_=support_masks(scene,dg)
        self.assertAlmostEqual(metrics["area"],21.671528,places=5)
        self.assertGreater(metrics["ground_samples"],45)
        self.assertEqual(sum(area(p) for p in pieces),metrics["area"])
        self.assertFalse(any(area(difference(piece,mask)[1])>2e-6
                             for mask in masks for piece in pieces))
        self.assertFalse(any(area(difference(p,q)[1])>2e-6 for i,p in enumerate(pieces)
                             for q in pieces[i+1:]))
        stub,batch,bars,posts,apron,rest,metrics=plan_bay()
        self.assertEqual((len(bars),len(posts)),(24,12))
        self.assertEqual(len(rest.faces),24)
        self.assertTrue(all(apron.vertices[j][2] in (GRADE,LOW) for f in apron.faces for j in f))

    def test_b_only_exact_visual_foreground_ends_change(self):
        stub,batch,bars,posts,_,_,_=plan_bay()
        scene=bpy.context.scene
        baseline={ob.name:snapshot(ob) for ob in scene.objects}
        colliders={ob.name for ob in scene.objects if ob.get("vice_box")}
        self.assertEqual(len(colliders),168)
        expected={stub.name:mesh_faces(stub.data,bars),batch.name:mesh_faces(batch.data,posts)}
        group,metrics=apply_static_grade_bay()
        self.assertEqual(len(group.objects),2)
        self.assertTrue(all(not ob.get("vice_box") for ob in group.objects))
        self.assertEqual(mesh_faces(stub.data),expected[stub.name])
        self.assertEqual(mesh_faces(batch.data),expected[batch.name])
        now={ob.name:snapshot(ob) for ob in scene.objects}
        self.assertEqual({n:now[n] for n in baseline if n not in expected},
                         {n:baseline[n] for n in baseline if n not in expected})
        self.assertEqual(set(now)-set(baseline),{ob.name for ob in group.objects})
        self.assertEqual({ob.name for ob in scene.objects if ob.get("vice_box")},colliders)
        self.assertTrue(all(now[n]==baseline[n] for n in colliders))
        with self.assertRaisesRegex(ValueError,"already applied"):
            apply_static_grade_bay()
        print(f"Protected {len(baseline)-2} existing objects including {len(colliders)} original collision markers and all original road/paint.")


if __name__=="__main__":
    suite=defaultTestLoader.loadTestsFromTestCase(StaticGradeBay)
    if not TextTestRunner(verbosity=2).run(suite).wasSuccessful():
        raise RuntimeError("Actual small static grade bay fixture failed")
