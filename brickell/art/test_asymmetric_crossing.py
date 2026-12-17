"""Ensure art-only W replacement cannot modify a structural source item."""
from pathlib import Path
from hashlib import sha256
import bpy,sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mapped_crossing_silhouette_study import (BASE_SHA,OLD,OLD_FACE_SHA,SUPPORT,COLLECTION,
                                             FLOOR,GUARD,apply,old_match,JOINTS,CLEAR)


class PureExteriorCrossing(unittest.TestCase):
    def test_preserve_existing_structure_plants_and_scene(self):
        self.assertEqual(sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),BASE_SHA)
        s=bpy.context.scene
        dyn={o.name:(o.as_pointer(),o.data.as_pointer() if o.data else None,
                     tuple(tuple(r) for r in o.matrix_world)) for o in s.objects}
        source=s.objects[SUPPORT]
        old=s.objects[OLD]
        old_match(old)
        data_before=old.data
        camera=s.camera
        old_count=len(s.objects)
        r=apply(s)
        self.assertEqual(r["checked_original_overlaps"],0)
        self.assertEqual(r["verified_replaced_old_face_count"],80)
        self.assertEqual(r["upper_floor_supports"],13)
        self.assertEqual(r["new_triangles"],608)
        self.assertEqual(len(s.objects),old_count+2)
        self.assertEqual(s.camera,camera)
        self.assertIsNot(old.data,data_before)
        self.assertEqual(s.objects[SUPPORT].data.as_pointer(),dyn[SUPPORT][1])
        for n,(pointer,dat,matrix) in dyn.items():
            o=s.objects[n]
            self.assertEqual(o.as_pointer(),pointer)
            self.assertEqual(tuple(tuple(row) for row in o.matrix_world),matrix)
            if n!=OLD:
                self.assertEqual(o.data.as_pointer() if o.data else None,dat)
        layer=s.collection.children[COLLECTION]
        self.assertEqual(len(layer.objects),2)
        underside=[o for o in layer.objects if "underside" in o.name]
        self.assertEqual(len(underside),1)
        points=[v.co for v in underside[0].data.vertices]
        self.assertGreaterEqual(round(max(v.z for v in points)-min(v.z for v in points),4),.75)
        self.assertGreater(max(v.y for v in points)-min(v.y for v in points),1.2)
        for o in layer.objects:
            self.assertTrue(o.get("vice_exterior_study_only") and o.type=="MESH")
            self.assertFalse(o.rigid_body or o.get("vice_box"))
        clear=next(m for o in layer.objects for m in o.data.materials if m.name==CLEAR)
        self.assertAlmostEqual(clear["vice_blend_alpha"],.086,places=6)
        self.assertAlmostEqual(clear.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value,.086,places=6)
        self.assertEqual(clear["vice_surface"],"architectural_glass")
        a,b,c=(JOINTS[i][0] for i in (2,3,4))
        self.assertLess((b-a)/(c-a),.34)


if __name__=="__main__":
    result=unittest.main(argv=[sys.argv[0]],verbosity=2,exit=False).result
    if not result.wasSuccessful():
        raise RuntimeError("Independent public silhouette fixture failed")
