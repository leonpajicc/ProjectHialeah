"""Fixture to run inside the audited immutable mapped review source file."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys,unittest

import bpy

sys.path.insert(0,str(Path(__file__).resolve().parent))
from mapped_canopy_optical_review import (BASE_SHA,TARGET,COLLECTION,FABRIC_ROOTS,
                                         GLASS,PALE,apply,digest_faces)


class MappedCanopyOpticalReviewTests(unittest.TestCase):
    def test_exact_source_optical_window_and_preserved_supports(self):
        self.assertEqual(sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),BASE_SHA)
        s=bpy.context.scene
        original={o.name:(o.as_pointer(),o.data.as_pointer() if o.data else None,
                  tuple(tuple(row) for row in o.matrix_world)) for o in s.objects}
        target=s.objects[TARGET]
        original_mesh=target.data
        initial_alpha=original_mesh.materials["ribbon skylight review"].node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value
        before=digest_faces(original_mesh,ignore={i for n in FABRIC_ROOTS for i in range(n,n+202)})
        cam=s.camera
        r=apply(s)
        self.assertEqual(r["structural_overlap_pairs"],0)
        self.assertEqual((r["fabric_islands"],r["fabric_faces"]), (6,1212))
        self.assertEqual(r["retained_original_faces"],23596)
        self.assertEqual(r["new_static_triangles"],3280)
        self.assertEqual(s.camera,cam)
        self.assertEqual(digest_faces(target.data),before)
        self.assertEqual(original_mesh.materials["ribbon skylight review"].node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value,initial_alpha)
        count=Counter(target.data.materials[p.material_index].name for p in target.data.polygons)
        self.assertEqual(count[GLASS],r["optical_glass_faces"])
        self.assertEqual(count[PALE],r["optical_rib_faces"])
        glazing=target.data.materials[GLASS]
        self.assertEqual(glazing["vice_surface"],"architectural_glass")
        self.assertAlmostEqual(glazing["vice_blend_alpha"],.032,places=6)
        self.assertAlmostEqual(glazing.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value,.032,places=6)
        added=s.collection.children[COLLECTION]
        self.assertEqual(len(added.objects),2)
        for o in added.objects:
            self.assertTrue(o.type=="MESH" and o.get("vice_exterior_study_only"))
            self.assertFalse(o.rigid_body or o.get("vice_box"))
        bpy.context.view_layer.update()
        for name,(ref,data,m) in original.items():
            o=s.objects[name]
            self.assertEqual(o.as_pointer(),ref)
            self.assertEqual(tuple(tuple(row) for row in o.matrix_world),m)
            if name!=TARGET:
                self.assertEqual(o.data.as_pointer() if o.data else None,data)
        d=bpy.context.evaluated_depsgraph_get()
        evaluation=target.evaluated_get(d).data
        for dx,dy in ((0,0),(-.21,0),(.21,0),(0,-.21),(0,.21)):
            hit,p,normal,i,ob,_=s.ray_cast(d,(68.6+dx,28.53+dy,12.31),(0,0,-1),distance=2.1)
            self.assertTrue(hit and ob==target and normal.z>.95)
            self.assertAlmostEqual(p.z,10.675,places=3)
            self.assertEqual(evaluation.materials[evaluation.polygons[i].material_index].name,
                             "pearl slab")
        with self.assertRaisesRegex(ValueError,"intact mapped source"):
            apply(s)


if __name__=="__main__":
    run=unittest.main(argv=[sys.argv[0]],verbosity=2,exit=False).result
    if not run.wasSuccessful():
        raise RuntimeError("Optical mapped review fixture failed")
