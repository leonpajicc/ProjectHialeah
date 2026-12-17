"""Actual input fixture: retain the left structural guard and all existing floors."""
from array import array
from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys
from unittest import TestCase,TextTestRunner,defaultTestLoader

import bpy

sys.path.insert(0,str(Path(__file__).resolve().parent))
from foreground_edge_review import COLLECTION,LEFT,apply_foreground_edge,plan_foreground_edge
from legacy_curb_reconciliation import RAIL_MAT,original_box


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


class ForegroundGrade(TestCase):
    def test_a_verified_both_edges_and_wrong_scene_fails_closed(self):
        stub,batch,bars,post,art=plan_foreground_edge()
        self.assertEqual((len(bars),len(post),len(art)),(12,6,3))
        self.assertTrue(all(stub.data.materials[stub.data.polygons[i].material_index].name==RAIL_MAT for i in bars))
        self.assertTrue(all(batch.data.materials[batch.data.polygons[i].material_index].name==RAIL_MAT for i in post))
        self.assertTrue(all(len(asset.vertices)>100 for asset in art[:2]))
        obj=bpy.data.objects["Sidewalk review | retained original paving top"]
        obj["vice_sidewalk_overlap_art_review"]=False
        try:
            with self.assertRaisesRegex(ValueError,"visually reconciled foreground"):
                apply_foreground_edge()
            self.assertNotIn(COLLECTION,bpy.data.collections)
        finally:
            obj["vice_sidewalk_overlap_art_review"]=True

    def test_b_exact_metal_only_all_other_meshes_and_colliders_preserved(self):
        stub,batch,bars,post,art=plan_foreground_edge()
        scene=bpy.context.scene
        baseline={ob.name:snapshot(ob) for ob in scene.objects}
        colliders={ob.name for ob in scene.objects if ob.get("vice_box")}
        self.assertEqual(len(colliders),168)
        expected={stub.name:mesh_faces(stub.data,bars),batch.name:mesh_faces(batch.data,post)}
        left=original_box(LEFT); x0,x1=left.bounds()[0]
        self.assertTrue(all(not x0-.00004 <= stub.data.vertices[j].co.x <= x1+.00004
                            for i in bars for j in stub.data.polygons[i].vertices))
        group=apply_foreground_edge()
        self.assertEqual(len(group.objects),3)
        self.assertTrue(all(not ob.get("vice_box") for ob in group.objects))
        self.assertEqual(mesh_faces(stub.data),expected[stub.name])
        self.assertEqual(mesh_faces(batch.data),expected[batch.name])
        now={ob.name:snapshot(ob) for ob in scene.objects}
        self.assertEqual({n:now[n] for n in baseline if n not in expected},
                         {n:baseline[n] for n in baseline if n not in expected})
        self.assertEqual(set(now)-set(baseline),{ob.name for ob in group.objects})
        self.assertEqual({ob.name for ob in scene.objects if ob.get("vice_box")},colliders)
        with self.assertRaisesRegex(ValueError,"already applied"):
            apply_foreground_edge()
        print(f"All {len(baseline)-2} unrelated objects, including {len(colliders)} collision markers and the original left guard, preserved.")


if __name__=="__main__":
    suite=defaultTestLoader.loadTestsFromTestCase(ForegroundGrade)
    if not TextTestRunner(verbosity=2).run(suite).wasSuccessful():
        raise RuntimeError("Actual fixed foreground art fixture failed")
