"""Actual combined mapped-scene scope and visibility checks for tropical edge art."""

from array import array
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from sys import argv,path as sys_path
from unittest import TestCase,TextTestRunner,defaultTestLoader

import bpy
from mathutils import Vector

sys_path.insert(0,str(Path(__file__).resolve().parent))
from tropical_street_edge_review import (
    COLLECTION,STRIPES_PREFIX,add_camera,apply_framing,block_edges,display_recess,
    face_patch,find_shell,
)


PLAN=Path(argv[argv.index("--")+1]) if "--" in argv else Path(__file__).with_name("centre-plan.json")


def fingerprint():
    result={}
    for o in bpy.context.scene.objects:
        if o.type=="CAMERA" and o.name.startswith("Tropical edge review optic"):
            continue
        f=(o.type,tuple(tuple(r) for r in o.matrix_world),o.hide_render,o.hide_viewport,
           tuple(c.name for c in o.users_collection),tuple(sorted(o.keys())))
        if o.type=="MESH":
            p=array("f",[0])*(3*len(o.data.vertices))
            q=array("i",[0])*len(o.data.loops)
            o.data.vertices.foreach_get("co",p)
            o.data.loops.foreach_get("vertex_index",q)
            h=sha256(p)
            h.update(q)
            f+=(h.hexdigest(),len(o.data.polygons),tuple(m.name if m else "" for m in o.data.materials))
        result[o.name]=f
    return result


def polygons(mesh,skip=()):
    result=Counter()
    for poly in mesh.polygons:
        points=tuple(mesh.vertices[i].co for i in poly.vertices)
        if skip and face_patch(points,skip):
            continue
        key=tuple(sorted(tuple(round(x,4) for x in p) for p in points))
        result[(mesh.materials[poly.material_index].name,key)] += 1
    return result


def rays(view,width=77,height=44):
    s=bpy.context.scene
    old=s.camera
    cam=add_camera(view)
    d=bpy.context.evaluated_depsgraph_get()
    f=cam.data.view_frame(scene=s)
    x0,x1=min(v.x for v in f),max(v.x for v in f)
    y0,y1=min(v.y for v in f),max(v.y for v in f)
    m=cam.matrix_world.to_3x3()
    values={}
    for ix in range(width):
        for iy in range(height):
            x,y=(ix+.5)/width,(iy+.5)/height
            q=m@Vector((x0+(x1-x0)*x,y0+(y1-y0)*y,f[0].z))
            hit,p,_,_,o,_=s.ray_cast(d,cam.location,q.normalized(),distance=220)
            values[x,y]=(o.name if hit else "",round((p-cam.location).length,3) if hit else None)
    s.camera=old
    optic=cam.data
    bpy.data.objects.remove(cam,do_unlink=True)
    bpy.data.cameras.remove(optic)
    return values


class ExpeditionTests(TestCase):
    def test_deterministic_recess_geometry(self):
        e=block_edges(json.loads(PLAN.read_text()))
        self.assertEqual(len(e),2)
        for edge in e:
            a,b=display_recess(edge),display_recess(edge)
            self.assertEqual(a.faces,b.faces)
            self.assertEqual(a.vertices,b.vertices)
            self.assertTrue(all(edge.local(p)[1] <= .025 for p in a.vertices))

    def test_integrated_scope_and_original_view(self):
        shell=find_shell()
        old=fingerprint()
        self.assertTrue(any("Collision volumes" in p[4] for p in old.values()))
        edges=block_edges(json.loads(PLAN.read_text()))
        kept=polygons(shell.data,edges)
        self.assertEqual(sum(polygons(shell.data).values())-sum(kept.values()),4)
        before={v:rays(v) for v in ("anchor","oblique","reverse")}
        group=apply_framing(PLAN)
        new=fingerprint()
        self.assertEqual({k:new[k] for k in old if k!=shell.name},
                         {k:old[k] for k in old if k!=shell.name})
        self.assertEqual(new[shell.name][:6],old[shell.name][:6])
        self.assertEqual(kept-polygons(shell.data),Counter())
        added={o.name for o in group.objects}
        self.assertEqual(set(new)-set(old),added)
        self.assertEqual(len(added),7)
        for obj in group.objects:
            if not obj.name.startswith("Tropical edge | linked mature palm"):
                self.assertFalse(obj.data.validate())
        after={v:rays(v) for v in before}
        self.assertEqual(before["reverse"],after["reverse"])
        a0,a1=before["anchor"],after["anchor"]
        self.assertEqual({k:v for k,v in a0.items() if .39<k[0]<.64},
                         {k:v for k,v in a1.items() if .39<k[0]<.64})
        near=Counter(o for o,_ in after["oblique"].values() if o in added)
        wide=Counter(o for o,_ in after["anchor"].values() if o in added)
        self.assertGreater(sum(near.values()),100)
        self.assertGreater(sum(wide.values()),140)
        self.assertEqual(sum(k.startswith("Tropical edge | linked mature palm") for k in wide),3)
        self.assertTrue(any(k.startswith("Tropical edge | recessed visual display") for k in wide))
        original_color=sum(o.startswith(STRIPES_PREFIX) for o,_ in a0.values())
        assert original_color>0
        blocked_color=sum(o.startswith(STRIPES_PREFIX) and a1[key]!=a0[key]
                          for key,(o,d) in a0.items())
        self.assertLessEqual(blocked_color/max(original_color,1),.12)
        with self.assertRaisesRegex(ValueError,"already present"):
            apply_framing(PLAN)
        print(f"Original objects preserved except the bounded visual shell: {len(old)-1}")
        print(f"Visible new groups at matched anchor: {dict(wide)}; oblique total {sum(near.values())}.")
        print(f"Stripe sample occlusion: {blocked_color}/{original_color}; center and reverse identical.")


if __name__=="__main__":
    suite=defaultTestLoader.loadTestsFromTestCase(ExpeditionTests)
    if not TextTestRunner(verbosity=2).run(suite).wasSuccessful():
        raise RuntimeError("Tropical street edge fixture failed")
