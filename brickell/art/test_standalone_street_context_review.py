"""Actual standalone #53 fixture, original roadway and canopy remain unchanged."""

from array import array
from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys
from unittest import TestCase, TextTestRunner, defaultTestLoader

import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
from standalone_street_context_review import (
    COLLECTION, FRONT, GROUND, PANEL, apply_street_context, plan_street_context,
)


def faces(mesh, ignored=()):
    uv=mesh.uv_layers.active
    out=Counter()
    for p in mesh.polygons:
        if p.index in ignored: continue
        key=[]
        for i in p.loop_indices:
            v=mesh.vertices[mesh.loops[i].vertex_index].co
            key.append(tuple(round(n,6) for n in (*v,*uv.data[i].uv)))
        name=mesh.materials[p.material_index].name
        out[name,tuple(sorted(key))]+=1
    return out


def state(ob):
    sig=(ob.type,tuple(tuple(r) for r in ob.matrix_world),
         tuple(c.name for c in ob.users_collection),
         tuple((k,repr(ob[k])) for k in sorted(ob.keys())),
         ob.hide_get(),ob.hide_render,ob.hide_viewport)
    if ob.type=="MESH":
        mesh=ob.data
        h=sha256()
        for owner,name,kind,length in (
            (mesh.vertices,"co","f",3),(mesh.loops,"vertex_index","i",1),
            (mesh.polygons,"material_index","i",1),
        ):
            vals=array(kind,[0])*(len(owner)*length)
            owner.foreach_get(name,vals)
            h.update(vals)
        uv=mesh.uv_layers.active
        if uv is not None:
            vals=array("f",[0])*(len(uv.data)*2)
            uv.data.foreach_get("uv",vals)
            h.update(vals)
        sig+=(h.hexdigest(),tuple(m.name for m in mesh.materials))
    if ob.type=="CAMERA":
        sig+=(ob.data.lens,ob.data.sensor_width,ob.data.sensor_height,ob.data.sensor_fit)
    if ob.type=="LIGHT":
        sig+=(ob.data.type,ob.data.energy,tuple(ob.data.color))
    return sig


def grid(s):
    dg=bpy.context.evaluated_depsgraph_get()
    cam=s.camera; transform=cam.matrix_world.to_quaternion()
    vertical=cam.data.sensor_height/cam.data.lens
    horizontal=vertical*s.render.resolution_x/s.render.resolution_y
    seen=Counter()
    control={}
    for i in range(133):
        x=(i+.5)/133
        for j in range(71):
            y=(j+.5)/71
            d=transform@Vector(((x-.5)*horizontal,(y-.5)*vertical,-1))
            ok,pt,n,k,obj,_=s.ray_cast(dg,cam.location,d.normalized(),distance=180)
            if not ok:
                continue
            seen[obj.name]+=1
            if .42<x<.58 and .014<y<.15:
                control[i,j]=(obj.name,tuple(round(v,5) for v in pt))
    return seen,control


class StandaloneStreet(TestCase):
    def test_a_exact_authored_inputs_and_support(self):
        obj,chosen,pieces,record=plan_street_context()
        self.assertEqual(obj.name,FRONT)
        self.assertEqual(record,{"removed_placeholders":10,"plant_roots":162,
                                 "fixture_support_points":11,"triangles":7248})
        self.assertEqual(len(set(chosen)),60)
        self.assertTrue(all(obj.data.materials[obj.data.polygons[i].material_index].name==PANEL
                            for i in chosen))
        self.assertTrue(all(abs(v[0])>9.08 for p in pieces for v in p.vertices))
        marker=obj["vice_exterior_study_only"]
        obj["vice_exterior_study_only"]=False
        try:
            with self.assertRaisesRegex(ValueError,"known standalone"):
                apply_street_context()
        finally:
            obj["vice_exterior_study_only"]=marker
        self.assertNotIn(COLLECTION,bpy.data.collections)

    def test_b_exact_upper_architecture_and_road_control(self):
        s=bpy.context.scene
        obj,removed,_,_=plan_street_context()
        expected=faces(obj.data,removed)
        before={o.name:state(o) for o in s.objects}
        camera,world=s.camera,s.world
        _,control=grid(s)
        group,record=apply_street_context()
        after={o.name:state(o) for o in s.objects}
        self.assertEqual(faces(obj.data),expected)
        self.assertEqual({name:after[name] for name in before if name!=obj.name},
                         {name:before[name] for name in before if name!=obj.name})
        self.assertEqual(set(after)-set(before),{o.name for o in group.objects})
        self.assertEqual(len(group.objects),4)
        self.assertTrue(all(o.type=="MESH" and not o.get("vice_box") and not o.rigid_body for o in group.objects))
        self.assertEqual((s.camera,s.world),(camera,world))
        seen,end=grid(s)
        self.assertEqual(control,end)
        self.assertGreater(len(control),125)
        self.assertTrue(all(name==GROUND for name,p in control.values()))
        self.assertTrue(all(seen[o.name]>0 for o in group.objects))
        self.assertGreater(seen["Standalone street context | left closed display recesses"],30)
        self.assertGreater(seen["Standalone street context | right closed display recesses"],30)
        print("Frozen camera individual first-hit samples:",{o.name:seen[o.name] for o in group.objects})
        print(f"Control: {len(control)} identical road rays; whole canopy, bridge, light rigs and fascia preserved.")
        with self.assertRaisesRegex(ValueError,"already applied"):
            apply_street_context()


if __name__=="__main__":
    cases=defaultTestLoader.loadTestsFromTestCase(StandaloneStreet)
    if not TextTestRunner(verbosity=2).run(cases).wasSuccessful():
        raise RuntimeError("Actual standalone street fixtures failed")
