"""Proof of exact asphalt subtraction and retained pavement UVs in actual Blender."""

from array import array
from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys
from unittest import TestCase, TextTestRunner, defaultTestLoader

import bpy

sys.path.insert(0,str(Path(__file__).resolve().parent))
from sidewalk_overlap_clip_review import (
    COLLECTION, apply_surface_clip, area, plan_side_clips, plan_surface_clip, split,
)


def snapshot(obj):
    key = (obj.type,tuple(tuple(r) for r in obj.matrix_world),obj.hide_get(),obj.hide_render,
           obj.hide_viewport,tuple(c.name for c in obj.users_collection),
           tuple((k,repr(obj[k])) for k in sorted(obj.keys())))
    if obj.type=="MESH":
        mesh=obj.data
        h=sha256()
        for elems,name,kind,width in ((mesh.vertices,"co","f",3),(mesh.loops,"vertex_index","i",1),
                                     (mesh.polygons,"material_index","i",1)):
            rows=array(kind,[0])*(len(elems)*width)
            elems.foreach_get(name,rows)
            h.update(rows)
        if uv:=mesh.uv_layers.active:
            values=array("f",[0])*(len(uv.data)*2)
            uv.data.foreach_get("uv",values)
            h.update(values)
        key += (h.hexdigest(),tuple(m.name if m else "" for m in mesh.materials))
    return key


def faces(mesh, drop=()):
    counts=Counter()
    uv=mesh.uv_layers.active
    for p in mesh.polygons:
        if p.index in drop:
            continue
        pts=[]
        for i in p.loop_indices:
            v=mesh.vertices[mesh.loops[i].vertex_index].co
            pts.append(tuple(round(n,6) for n in (*v,*uv.data[i].uv)))
        counts[(mesh.materials[p.material_index].name,tuple(sorted(pts)))]+=1
    return counts


def inside(point, polygon):
    x,y=point
    return all((b[0]-a[0])*(y-a[1])-(b[1]-a[1])*(x-a[0])>=0
               for a,b in zip(polygon,polygon[1:]+polygon[:1]))


class SidewalkOverlapReview(TestCase):
    def test_a_exact_clipped_projection_preserves_ninety_percent(self):
        _,_,_,orig,masks,kept,removed=plan_surface_clip()
        self.assertAlmostEqual(area(orig),167.30000,places=4)
        cut=sum(area(p) for p in removed)
        self.assertAlmostEqual(cut,15.46969,places=4)
        self.assertGreater(sum(area(p) for p in kept)/area(orig),.907)
        self.assertTrue(all(area(split(p,m)[1])<1e-5 for p in kept for m in masks))
        # Independent XY point-classification control over the entire original slab.
        x0,y0=min(p[0] for p in orig),min(p[1] for p in orig)
        x1,y1=max(p[0] for p in orig),max(p[1] for p in orig)
        selected=0
        for i in range(183):
            for j in range(41):
                p=(x0+(i+.5)/183*(x1-x0),y0+(j+.5)/41*(y1-y0))
                on_road=any(inside(p,poly) for poly in masks)
                self.assertEqual(any(inside(p,poly) for poly in kept),not on_road)
                selected+=on_road
        self.assertGreater(selected,600)
        print(f"Clip check: {selected} sampled points on asphalt, {183*41-selected} valid top samples kept")

    def test_b_original_geometry_uvs_apron_and_every_collider_preserved(self):
        source,face,grade,seed,masks,kept,removed=plan_surface_clip()
        material=source.data.materials[face.material_index]
        original = {o.name:snapshot(o) for o in bpy.context.scene.objects}
        side_parts=plan_side_clips(source)
        self.assertEqual(len(side_parts),2)
        self.assertAlmostEqual(sum(row[2] for row in side_parts),.709823,places=5)
        source_other=faces(source.data,{face.index,*(p.index for p,*_ in side_parts)})
        world_parts=[[(x,y,grade,u,v) for x,y,u,v in part] for part in kept]
        world_parts.extend(poly for _,part,_,_ in side_parts for poly in part)
        colliders={o.name for o in bpy.context.scene.objects if o.get("vice_box")}
        self.assertEqual(len(colliders),168)
        obj,result=apply_surface_clip()
        self.assertEqual(faces(source.data),source_other)
        after={o.name:snapshot(o) for o in bpy.context.scene.objects}
        self.assertEqual({n:after[n] for n in original if n!=source.name},
                         {n:original[n] for n in original if n!=source.name})
        self.assertEqual(set(after)-set(original),{obj.name})
        self.assertFalse(obj.get("vice_box"))
        self.assertEqual(obj.data.materials[0],material)
        self.assertEqual(len(bpy.data.collections[COLLECTION].objects),1)
        for polygon,points in zip(obj.data.polygons,world_parts,strict=True):
            for loop,ref in zip(polygon.loop_indices,points,strict=True):
                actual=obj.data.vertices[obj.data.loops[loop].vertex_index].co
                tex=obj.data.uv_layers.active.data[loop].uv
                for a,b in zip((*actual,*tex),ref,strict=True):
                    self.assertAlmostEqual(a,b,places=4)
        self.assertEqual(result["collision_markers_changed"],0)
        self.assertGreater(result["retained_same_owner_side_m2"],26)
        self.assertLess(result["removed_above_asphalt_same_owner_side_m2"],.71)
        with self.assertRaisesRegex(ValueError,"already applied"):
            apply_surface_clip()
        print(f"All {len(original)-1} unrelated objects, including {len(colliders)} collision markers, are unchanged")


if __name__=="__main__":
    tests=defaultTestLoader.loadTestsFromTestCase(SidewalkOverlapReview)
    if not TextTestRunner(verbosity=2).run(tests).wasSuccessful():
        raise RuntimeError("Actual sidewalk overlap visual fixture failed")
