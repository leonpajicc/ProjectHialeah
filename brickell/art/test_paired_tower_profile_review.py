"""Blender fixtures for the paired tower and limited podium-cap art review."""

from collections import Counter
from math import hypot
from pathlib import Path
import json
import sys
import unittest

import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
from paired_tower_profile_review import (FAMILIES, PODIUM, TRIANGLE_LIMIT, contour,
                                          outline,apply_paired_tower_profiles)


def mesh_faces(obj,skip=()):
    mesh=obj.data
    result=Counter()
    for p in mesh.polygons:
        if p.index in skip:
            continue
        vertices=[tuple(round(v,5) for v in mesh.vertices[i].co) for i in p.vertices]
        k=min(range(len(vertices)),key=vertices.__getitem__)
        result[tuple(vertices[k:]+vertices[:k]),mesh.materials[p.material_index].name]+=1
    return result


def snapshots(s):
    return {o.name:(o.data.name if o.data else None,
                    tuple(v for row in o.matrix_world for v in row),
                    o.hide_render,o.hide_get(),bool(o.get("vice_box")))
            for o in s.objects}


def camera_hits(scene,cam):
    bpy.context.view_layer.update()
    deps=bpy.context.evaluated_depsgraph_get()
    corners=cam.data.view_frame(scene=scene)
    x0,x1=min(v.x for v in corners),max(v.x for v in corners)
    y0,y1=min(v.y for v in corners),max(v.y for v in corners)
    q=cam.matrix_world.to_quaternion()
    result=[]
    for i in range(75):
        for j in range(42):
            x=(i+.5)/75; y=(j+.5)/42
            ray=q@Vector((x0+(x1-x0)*x,y0+(y1-y0)*y,corners[0].z)).normalized()
            ok,p,_,_,o,_=scene.ray_cast(deps,cam.matrix_world.translation,ray,distance=1200.)
            result.append((o.name,tuple(round(v,4) for v in p)) if ok else (None,()))
    return tuple(result)


class ProfileTest(unittest.TestCase):
    def test_contour_determinism_taper_and_all_height_curvature(self):
        for name,family in FAMILIES.items():
            ring=outline(PARTS[name])
            mid=contour(ring,family,.68)
            top=contour(ring,family,1.)
            self.assertEqual(mid,contour(ring,family,.68))
            self.assertTrue(2*len(ring)<len(mid)==len(top))
            def widths(points):
                x,y=zip(*points)
                return max(x)-min(x),max(y)-min(y)
            self.assertTrue(all(a>b for a,b in zip(widths(mid),widths(top))))
            self.assertTrue(all(hypot(a[0]-b[0],a[1]-b[1])>.04
                                for a,b in zip(mid,mid[1:]+mid[:1])))
        self.assertGreater(len({f.crown_start for f in FAMILIES.values()}),2)

    def test_selected_surface_retention_and_camera_evidence(self):
        scene=bpy.context.scene
        wide=scene.objects["Exterior QA open-sky"]
        opposite=scene.objects["Exterior QA canopy-facing"]
        data=bpy.data.cameras.new("test profile optics")
        cam=bpy.data.objects.new("test profile optics",data)
        scene.collection.objects.link(cam)
        cam.location=(72,-201,138)
        cam.rotation_euler=(Vector((51,-67,136))-cam.location).to_track_quat("-Z","Y").to_euler()
        data.lens=23
        bpy.context.view_layer.update()
        old=snapshots(scene)
        reverse0=camera_hits(scene,opposite)
        stage=bpy.data.collections["BCC | Paired exterior facade review"]
        cap=next(o for o in stage.objects if o.name.startswith("Paired exterior | SLS Lux podium | Charcoal podium"))
        silver_ids=[p.index for p in cap.data.polygons if
                    cap.data.materials[p.material_index].name=="Paired facade / silver"]
        intact=mesh_faces(cap,silver_ids)
        colored={o.name:mesh_faces(o) for o in stage.objects if any(m.name=="Paired facade / cyan" for m in o.data.materials)}
        group,hidden,edited,removed=apply_paired_tower_profiles(PLAN)
        self.assertEqual(edited,cap.name)
        self.assertEqual(len(colored),2)
        self.assertEqual(set(removed),set(silver_ids))
        self.assertEqual(intact,mesh_faces(cap))
        for name,polys in colored.items():
            self.assertEqual(polys,mesh_faces(scene.objects[name]))
        new=snapshots(scene)
        self.assertEqual({k for k in old if old[k]!=new[k]},set(hidden)|{edited})
        self.assertEqual(sum(v[-1] for v in old.values()),168)
        self.assertTrue(all(not o.rigid_body and not o.get("vice_box") and
                            len(o.data.uv_layers)==1 for o in group.objects))
        tri=sum(len(p.vertices)-2 for o in group.objects for p in o.data.polygons)
        self.assertLessEqual(tri,TRIANGLE_LIMIT)
        self.assertEqual(reverse0,camera_hits(scene,opposite))
        w=Counter(n for n,_ in camera_hits(scene,wide))
        a=camera_hits(scene,cam)
        high={}
        for part,fam in FAMILIES.items():
            name="Paired profiles | "+part
            o=scene.objects[name]
            z=[v.co.z for v in o.data.vertices]
            self.assertAlmostEqual(max(z),PARTS[part]["roof"]+fam.existing_preview_rise,places=4)
            self.assertAlmostEqual(min(z),PARTS[part]["base"],places=4)
            high[part]=sum(1 for item,p in a if item==name and p[2]>max(z)-20)
            self.assertGreater(high[part],15,high)
        self.assertGreater(w["Paired profiles | SLS Lux"],0)
        self.assertGreater(w["Paired profiles | Brickell Heights east"],0)
        self.assertGreater(w["Paired profiles | SLS Lux silver corner return"],0)
        with self.assertRaisesRegex(ValueError,"already staged"):
            apply_paired_tower_profiles(PLAN)
        print("PROFILE REVIEW",{"triangles":tri,"retired_trim_faces":len(removed),
                                "oblique crown hits":high,
                                "street profile hits":{n:k for n,k in w.items() if n and n.startswith("Paired profiles")}},
              flush=True)


if __name__=="__main__":
    path=Path(sys.argv[sys.argv.index("--")+1])
    PLAN=json.loads(path.read_text())
    PARTS={p["name"]:p for p in PLAN["parts"]}
    result=unittest.main(argv=[sys.argv[0]],verbosity=2,exit=False).result
    if not result.wasSuccessful():
        raise RuntimeError("Paired tower profile tests failed")
