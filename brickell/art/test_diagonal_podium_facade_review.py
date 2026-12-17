"""Blender fixtures for the bounded visible podium skins."""

from collections import Counter
from pathlib import Path
import sys
import unittest

import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
from diagonal_podium_facade_review import (SPECS, TRIANGLE_LIMIT,
                                          apply_diagonal_podium, recognize)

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



def faces(mesh, exclude=(), retain_material=True):
    result=Counter()
    for p in mesh.polygons:
        if p.index in exclude:
            continue
        uv=mesh.uv_layers.active.data
        vertices=[(tuple(round(v,5) for v in mesh.vertices[mesh.loops[i].vertex_index].co),
                   tuple(round(v,5) for v in uv[i].uv)) for i in p.loop_indices]
        # Normalize the starting loop index without changing winding.
        k=min(range(len(vertices)),key=vertices.__getitem__)
        key=tuple(vertices[k:]+vertices[:k])
        result[key,mesh.materials[p.material_index].name if retain_material else None]+=1
    return result


class TestDiagonalPodium(unittest.TestCase):
    def test_recognizes_only_vertical_applied_skins(self):
        expected=((153,9,4),(200,8,6))
        for spec,sizes in zip(SPECS,expected,strict=True):
            o=bpy.context.scene.objects[spec.old]
            skin=recognize(o,spec)
            self.assertEqual((len(skin.removed),len(skin.silver_edges),len(skin.fin_slots)),sizes)
            self.assertTrue(all(abs(o.data.polygons[i].normal.z)<.001
                                for i in skin.removed+skin.silver_edges+skin.fin_slots))
            self.assertEqual(len(set(skin.removed) & set(skin.silver_edges+skin.fin_slots)),0)
            self.assertTrue(all(b.y0<b.y1 and b.z<b.next_z for b in skin.bands))

    def test_supported_meshes_unchanged_and_only_north_skin_visible(self):
        scene=bpy.context.scene
        bpy.context.view_layer.update()
        old=previous_state(scene)
        preserved={}
        for spec in SPECS:
            o=scene.objects[spec.old]
            skin=recognize(o,spec)
            preserved[spec.old]=faces(o.data,set(skin.removed),False)
        front="Exterior QA canopy-facing"
        back="Exterior QA open-sky"
        a,b=sample(scene,front),sample(scene,back)
        group,edits=apply_diagonal_podium()
        bpy.context.view_layer.update()
        after=previous_state(scene)
        assert len(group.objects)==2
        changed={k for k in old if old[k]!=after[k]}
        self.assertEqual(changed,{spec.old for spec in SPECS})
        self.assertEqual(sum(v[-2] for v in old.values()),168)
        for spec in SPECS:
            self.assertEqual(preserved[spec.old],faces(scene.objects[spec.old].data,retain_material=False))
        for o in group.objects:
            self.assertFalse(o.get("vice_box"))
            self.assertIsNone(o.rigid_body)
        materials={m.name:m for o in group.objects for m in o.data.materials}
        glass=materials["Diagonal podium | reflective pane"]
        self.assertEqual(glass.get("vice_surface"),"architectural_glass")
        self.assertAlmostEqual(glass.get("vice_blend_alpha"),.092,places=5)
        self.assertAlmostEqual(glass.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value,
                               .092,places=5)
        triangles=sum(len(p.vertices)-2 for o in group.objects for p in o.data.polygons)
        self.assertLessEqual(triangles,TRIANGLE_LIMIT)
        self.assertEqual(b,sample(scene,back))
        n=sample(scene,front)
        hits={o.name:sum(key==o.name for key,_ in n.values()) for o in group.objects}
        self.assertTrue(all(v>0 for v in hits.values()),hits)
        # Bridge opening and roadway are not the treatment. Preserve every
        # existing Crossing / pale frame sample and the central road sightline.
        for k,(name,pos) in a.items():
            if name and name.startswith(("BCC | Climate Ribbon and elevated crossings",
                                         "Exterior review | pale diagonal frame")):
                self.assertEqual((name,pos),n[k],k)
            if 40<=k[0]<=53 and k[1]<=12:
                self.assertEqual((name,pos),n[k],k)
        with self.assertRaisesRegex(ValueError,"already staged"):
            apply_diagonal_podium()
        print("PODIUM REVIEW", {"edits":edits,"visible_cells":hits,"triangles":triangles,
                                 "same_collision_markers":168},flush=True)


if __name__=="__main__":
    result=unittest.main(argv=[sys.argv[0]],verbosity=2,exit=False).result
    if not result.wasSuccessful():
        raise RuntimeError("Diagonal podium facade tests failed")
