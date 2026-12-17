"""Check the actual mapped scene, including its unrelated visual and physical objects."""

from array import array
from collections import Counter
from hashlib import sha256
from pathlib import Path
from sys import argv, path as sys_path
from unittest import TestCase, TextTestRunner, defaultTestLoader

import bpy
from mathutils import Vector

sys_path.insert(0,str(Path(__file__).resolve().parent))
from ground_corner_review import (
    GROUP,TARGET, add_camera, apply_review, corners, on_old_cladding,
    recessed_frontage,target_plan,
)


PLAN = Path(argv[argv.index("--")+1]) if "--" in argv else Path(__file__).with_name("centre-plan.json")


def base_state():
    out={}
    for obj in bpy.context.scene.objects:
        if obj.type == "CAMERA" and obj.name.startswith("Ground corner review camera"):
            continue
        key=(obj.type,tuple(tuple(r) for r in obj.matrix_world),obj.hide_render,obj.hide_viewport,
             tuple(c.name for c in obj.users_collection),tuple(sorted(obj.keys())))
        if obj.type=="MESH":
            m=obj.data
            a=array("f",[0.] )*(len(m.vertices)*3)
            b=array("i",[0]) * len(m.loops)
            m.vertices.foreach_get("co",a)
            m.loops.foreach_get("vertex_index",b)
            h=sha256(a)
            h.update(b)
            key+=(h.hexdigest(),len(m.polygons),tuple(x.name if x else "" for x in m.materials))
        out[obj.name]=key
    return out


def face_set(mesh, edges=None):
    result=Counter()
    uv=mesh.uv_layers.active.data
    for poly in mesh.polygons:
        name=mesh.materials[poly.material_index].name
        coords=[mesh.vertices[vi].co for vi in poly.vertices]
        if edges and on_old_cladding(coords,name,edges):
            continue
        loops=[]
        for v,i in zip(coords,poly.loop_indices,strict=True):
            loops.append(tuple(round(p,5) for p in (*v,*uv[i].uv)))
        result[(name,tuple(sorted(loops)))]+=1
    return result


def samples(view, nx=52, ny=31):
    scene=bpy.context.scene
    cam=add_camera(view)
    deps=bpy.context.evaluated_depsgraph_get()
    frame=cam.data.view_frame(scene=scene)
    x0,x1=min(p.x for p in frame), max(p.x for p in frame)
    y0,y1=min(p.y for p in frame), max(p.y for p in frame)
    right=cam.matrix_world.to_3x3()
    hits={}
    for ix in range(nx):
        for iy in range(ny):
            x,y=(ix+.5)/nx,(iy+.5)/ny
            v=Vector((x0+(x1-x0)*x,y0+(y1-y0)*y,frame[0].z))
            hit,p,_,_,obj,_ = scene.ray_cast(deps,cam.location,(right@v).normalized(),distance=175)
            hits[x,y]=(obj.name if hit and obj else None,
                       round((p-cam.location).length,4) if hit else None)
    data=cam.data
    scene.camera=None
    bpy.data.objects.remove(cam,do_unlink=True)
    bpy.data.cameras.remove(data)
    return hits


class GroundCornerTests(TestCase):
    def test_local_geometry_stays_within_its_shell(self):
        e = corners(target_plan(PLAN))
        for edge in e:
            body=recessed_frontage(edge)
            self.assertEqual(body.faces,recessed_frontage(edge).faces)
            self.assertEqual(body.vertices,recessed_frontage(edge).vertices)
            self.assertLess(len(body.faces),2000)
            self.assertTrue(all(-.006<=t<=edge.length+.006 and d<=.031
                                for t,d in (edge.local(x,y) for x,y,_ in body.vertices)))

    def test_only_selected_visual_faces_change_and_corridor_is_preserved(self):
        edges=corners(target_plan(PLAN))
        obj=bpy.context.scene.objects[TARGET]
        original_camera=bpy.context.scene.camera
        original=base_state()
        self.assertTrue(any("Collision volumes" in row[4] for row in original.values()))
        safe_faces=face_set(obj.data,edges)
        full=face_set(obj.data)
        before={name:samples(name) for name in ("wide","near","reverse")}
        group,removed=apply_review(PLAN)
        self.assertGreater(removed,46)
        self.assertEqual(sum(full.values())-sum(safe_faces.values()),removed)
        self.assertEqual(face_set(obj.data),safe_faces)
        after=base_state()
        self.assertEqual({k:after[k] for k in original if k!=TARGET},
                         {k:original[k] for k in original if k!=TARGET})
        self.assertEqual(original[TARGET][:6],after[TARGET][:6])
        added={o.name for o in group.objects}
        self.assertEqual(set(after)-set(original),added)
        self.assertEqual(len(added),2)
        for new in group.objects:
            self.assertFalse(new.data.validate())
        after_rays={name:samples(name) for name in ("wide","near","reverse")}
        bpy.context.scene.camera=original_camera
        self.assertEqual(after_rays["reverse"],before["reverse"])
        for xy in before["wide"]:
            x,y=xy
            if .38 < x < .60 and y<.45:
                self.assertEqual(after_rays["wide"][xy],before["wide"][xy])
        wide_hits=sum(1 for obj_name,_ in after_rays["wide"].values() if obj_name in added)
        near_hits=sum(1 for obj_name,_ in after_rays["near"].values() if obj_name in added)
        self.assertGreater(wide_hits,12)
        self.assertGreater(near_hits,90)
        with self.assertRaisesRegex(ValueError,"already staged"):
            apply_review(PLAN)
        print(f"Scoped source cladding faces removed {removed}; visible ray hits wide {wide_hits}, near {near_hits}.")
        print(f"All other {len(original)-1} original objects and the central/reverse samples match.")


if __name__ == "__main__":
    suite=defaultTestLoader.loadTestsFromTestCase(GroundCornerTests)
    if not TextTestRunner(verbosity=2).run(suite).wasSuccessful():
        raise RuntimeError("Ground corner fixture failed")
