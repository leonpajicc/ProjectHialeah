"""Verify exact legacy art selection, protected anchors and read-only collisions."""

from array import array
from collections import Counter
from hashlib import sha256
from pathlib import Path
from sys import path as sys_path
from unittest import TestCase,TextTestRunner,defaultTestLoader

import bpy

sys_path.insert(0,str(Path(__file__).resolve().parent))
from legacy_curb_reconciliation import (
    GROUP,PLANTERS,ROAD_PREFIX,apply_visual_seam,build_plan,mesh_by_prefix,overlaps,
    original_box,road_polys,
)


def snapshot(obj):
    key=(obj.type,tuple(tuple(r) for r in obj.matrix_world),obj.hide_get(),obj.hide_render,
         obj.hide_viewport,tuple(c.name for c in obj.users_collection),
         tuple((k,repr(obj[k])) for k in sorted(obj.keys())))
    if obj.type=="MESH":
        d=obj.data
        pts=array("f",[0.] )*(len(d.vertices)*3)
        idx=array("i",[0])*len(d.loops)
        d.vertices.foreach_get("co",pts)
        d.loops.foreach_get("vertex_index",idx)
        h=sha256(pts)
        h.update(idx)
        key+=(h.hexdigest(),len(d.polygons),tuple(m.name if m else "" for m in d.materials))
    return key


def faces(mesh,removed=()):
    kept=Counter()
    uv=mesh.uv_layers.active
    for p in mesh.polygons:
        if p.index in removed:
            continue
        material=mesh.materials[p.material_index].name
        rows=[]
        for v,i in zip(p.vertices,p.loop_indices,strict=True):
            pts=tuple(mesh.vertices[v].co)
            if uv:
                pts+=tuple(uv.data[i].uv)
            rows.append(tuple(round(n,5) for n in pts))
        kept[(material,tuple(sorted(rows)))]+=1
    return kept


class CurbSeamTests(TestCase):
    def test_imported_overlap_and_exact_visual_selection(self):
        b,f,p,keep,drop,leaves,rails,remove,stubs=build_plan()
        self.assertEqual(keep,(PLANTERS[0],))
        self.assertEqual(drop,PLANTERS[1:])
        self.assertEqual(set(p),set(PLANTERS))
        self.assertTrue(all(len(leaves[name])==9765 for name in PLANTERS))
        self.assertTrue({"Transit block far east rail","Transit block south rail"}<=set(rails))
        masks=road_polys(mesh_by_prefix(ROAD_PREFIX))
        self.assertFalse(tuple(overlaps(original_box(keep[0]),masks)))
        self.assertTrue(all(tuple(overlaps(original_box(n),masks)) for n in drop))
        self.assertTrue(stubs)
        self.assertFalse(any(tuple(overlaps(stub,masks)) for stub in stubs))
        self.assertEqual(len(remove),len(set(remove)))
        print(f"Rail member changes {dict(rails)}; protected planter {keep}; "
              f"hidden visual planter candidates {drop}; supported stub pieces {len(stubs)}.")

    def test_visual_commit_preserves_scene_and_physics(self):
        b,f,p,keep,drop,leaves,rails,remove,stubs=build_plan()
        before={o.name:snapshot(o) for o in bpy.context.scene.objects}
        b_faces=faces(b.data,set(remove))
        f_faces=faces(f.data,{i for n in drop for i in leaves[n]})
        ids={p[n].name for n in drop}
        collision={o.name for o in bpy.context.scene.objects if o.get("vice_box")}
        self.assertGreater(len(collision),50)
        result=apply_visual_seam()
        after={o.name:snapshot(o) for o in bpy.context.scene.objects}
        allow={b.name,f.name,*ids}
        self.assertEqual({n:after[n] for n in before if n not in allow},
                         {n:before[n] for n in before if n not in allow})
        self.assertEqual({n:after[n] for n in collision},{n:before[n] for n in collision})
        self.assertEqual(faces(b.data),b_faces)
        self.assertEqual(faces(f.data),f_faces)
        self.assertEqual(len(set(after)-set(before)),1)
        self.assertEqual(len(bpy.data.collections[GROUP].objects),1)
        self.assertTrue(all(p[n].hide_render and p[n].hide_get() for n in drop))
        self.assertTrue(all(not p[n].hide_render and not p[n].hide_get() for n in keep))
        self.assertEqual(result["legacy_collision_objects_changed"],0)
        self.assertEqual(set(result["legacy_overlap_collision_families"]),set(rails)|set(drop))
        with self.assertRaisesRegex(ValueError,"already applied"):
            apply_visual_seam()
        print(f"Clipped original visual rail faces: {len(remove)}; "
              f"old marker objects preserved: {len(collision)}; "
              f"owned marker review candidates: {len(result['legacy_overlap_collision_families'])}.")


if __name__=="__main__":
    suite=defaultTestLoader.loadTestsFromTestCase(CurbSeamTests)
    if not TextTestRunner(verbosity=2).run(suite).wasSuccessful():
        raise RuntimeError("Actual legacy curb seam tests failed")
