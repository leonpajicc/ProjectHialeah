"""Check the actual exact #41 preview plus the independent sidewalk-density stage."""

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
from street_density_review import (
    BEDS,GROUP,STRIPE_FRAGMENT,add_camera,apply_density,is_old_fragment,
    planter,primary_shell,secondary_edge,shop_front,
)


PLAN=Path(argv[argv.index("--")+1]) if "--" in argv else Path(__file__).with_name("centre-plan.json")


def fingerprint():
    out={}
    for obj in bpy.context.scene.objects:
        if obj.type=="CAMERA" and obj.name.startswith("Sidewalk density review optic"):
            continue
        q=(obj.type,tuple(tuple(row) for row in obj.matrix_world),obj.hide_render,
           obj.hide_viewport,tuple(c.name for c in obj.users_collection),tuple(sorted(obj.keys())))
        if obj.type=="MESH":
            m=obj.data
            p,v=array("f",[0.])*(3*len(m.vertices)),array("i",[0])*len(m.loops)
            m.vertices.foreach_get("co",p)
            m.loops.foreach_get("vertex_index",v)
            h=sha256(p)
            h.update(v)
            q+=(h.hexdigest(),len(m.polygons),tuple(x.name if x else "" for x in m.materials))
        out[obj.name]=q
    return out


def polygons(mesh,skip=None):
    out=Counter()
    for poly in mesh.polygons:
        points=tuple(mesh.vertices[i].co for i in poly.vertices)
        if skip and is_old_fragment(points,skip):
            continue
        out[(mesh.materials[poly.material_index].name,
             tuple(sorted(tuple(round(value,4) for value in p) for p in points)))]+=1
    return out


def rays(phase,n=91,h=52):
    s=bpy.context.scene
    old=s.camera
    ob=add_camera(phase)
    d=bpy.context.evaluated_depsgraph_get()
    f=ob.data.view_frame(scene=s)
    xmin,xmax=min(v.x for v in f),max(v.x for v in f)
    ymin,ymax=min(v.y for v in f),max(v.y for v in f)
    rot=ob.matrix_world.to_3x3()
    results={}
    for i in range(n):
        for j in range(h):
            x,y=(i+.5)/n,(j+.5)/h
            v=rot@Vector((xmin+(xmax-xmin)*x,ymin+(ymax-ymin)*y,f[0].z))
            hit,point,_,_,obj,_=s.ray_cast(d,ob.location,v.normalized(),distance=230)
            results[x,y]=(obj.name if hit else "",round((point-ob.location).length,3) if hit else None)
    s.camera=old
    own=ob.data
    bpy.data.objects.remove(ob,do_unlink=True)
    bpy.data.cameras.remove(own)
    return results


class StreetDensityTests(TestCase):
    def test_bounded_repeatable_artist_geometry(self):
        e=secondary_edge(json.loads(PLAN.read_text()))
        a,b=shop_front(e),shop_front(e)
        self.assertEqual(a.vertices,b.vertices)
        self.assertEqual(a.faces,b.faces)
        self.assertTrue(all(e.coords(p)[1]<=.025 for p in a.vertices))
        self.assertEqual(len({len(bed.outline) for bed in BEDS}),2)
        for i,bed in enumerate(BEDS):
            a,z=planter(bed,i)
            b,w=planter(bed,i)
            self.assertEqual(z,w)
            self.assertEqual(a.vertices,b.vertices)
            self.assertEqual(a.faces,b.faces)
            self.assertLess(len(a.faces),3900)

    def test_integrated_world_and_matched_side_layers(self):
        shell=primary_shell()
        edge=secondary_edge(json.loads(PLAN.read_text()))
        state=fingerprint()
        self.assertTrue(any("Collision volumes" in v[4] for v in state.values()))
        original=polygons(shell.data)
        kept=polygons(shell.data,edge)
        self.assertEqual(sum(original.values())-sum(kept.values()),2)
        base={name:rays(name) for name in ("anchor","eye","reverse")}
        collection=apply_density(PLAN)
        changed=fingerprint()
        self.assertEqual({k:changed[k] for k in state if k!=shell.name},
                         {k:state[k] for k in state if k!=shell.name})
        self.assertEqual(changed[shell.name][:6],state[shell.name][:6])
        self.assertEqual(kept-polygons(shell.data),Counter())
        sides={o.name:o["vice_sidewalk_density_review"] for o in collection.objects}
        self.assertEqual(set(changed)-set(state),set(sides))
        self.assertEqual(len(sides),13)
        for o in collection.objects:
            if "linked palm" not in o.name:
                self.assertFalse(o.data.validate())
        later={name:rays(name) for name in base}
        a,b=base["anchor"],later["anchor"]
        drift=[(k,a[k],b[k]) for k in a if .41<k[0]<.61 and a[k]!=b[k]]
        print(f"Reserved center first-hit differences: {len(drift)}")
        self.assertFalse(drift,drift[:5])
        self.assertEqual(base["reverse"],later["reverse"])
        coverage=Counter(sides[name] for name,_ in later["anchor"].values() if name in sides)
        eye=Counter(sides[name] for name,_ in later["eye"].values() if name in sides)
        letters=sum(STRIPE_FRAGMENT in o for o,_ in a.values())
        obstruction=sum(STRIPE_FRAGMENT in o and a[k]!=b[k] for k,(o,_) in a.items())
        print(f"New layers in fixed 91x52 samples: anchor {dict(coverage)}, eye {dict(eye)}; "
              f"stripe occlusion {obstruction}/{letters}; original objects unchanged={len(state)-1}.")
        self.assertGreater(coverage["left"],70)
        self.assertGreater(coverage["right"],125)
        self.assertGreater(eye["left"],95)
        self.assertGreater(eye["right"],140)
        self.assertGreater(letters,100)
        self.assertLessEqual(obstruction/letters,.18)
        with self.assertRaisesRegex(ValueError,"already present"):
            apply_density(PLAN)


if __name__=="__main__":
    t=defaultTestLoader.loadTestsFromTestCase(StreetDensityTests)
    if not TextTestRunner(verbosity=2).run(t).wasSuccessful():
        raise RuntimeError("Street density review tests failed")
