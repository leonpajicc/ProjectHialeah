"""Only the mapped legacy optical preview values should change."""
from pathlib import Path
from hashlib import sha256
import sys,unittest,bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mapped_old_skylight_preview_parity import ALPHA,BASE_SHA,LEGACY,TARGET,apply


class OpticalParity(unittest.TestCase):
    def test_preview_change_only(self):
        s=bpy.context.scene
        self.assertEqual(sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),BASE_SHA)
        owner=s.objects[TARGET]
        before={o.name:(o.as_pointer(),o.data.as_pointer() if o.data else None,
                         tuple(tuple(v) for v in o.matrix_world),o.hide_render)
                for o in s.objects}
        mat=bpy.data.materials[LEGACY]
        nodes=mat.node_tree.nodes["Principled BSDF"].inputs
        old=(mat.name,mat.get("vice_surface"),mat.get("vice_blend_alpha"),tuple(nodes["Base Color"].default_value),
             nodes["Roughness"].default_value,nodes["Metallic"].default_value)
        frozen_camera=s.camera
        kept_glass=bpy.data.materials["Mapped shell | clear blue gray glazing"]
        fitted=(kept_glass.get("vice_blend_alpha"),kept_glass.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value)
        w=apply(s)
        self.assertEqual(w["skylight_faces"],1536)
        self.assertEqual(s.camera,frozen_camera)
        self.assertEqual(owner.data.as_pointer(),before[TARGET][1])
        self.assertEqual(len(s.objects),len(before))
        for o in s.objects:
            self.assertEqual((o.as_pointer(),o.data.as_pointer() if o.data else None,
                              tuple(tuple(v) for v in o.matrix_world),o.hide_render),before[o.name])
        self.assertEqual((mat.name,mat.get("vice_surface"),mat.get("vice_blend_alpha"),
                          tuple(nodes["Base Color"].default_value),nodes["Roughness"].default_value,
                          nodes["Metallic"].default_value),old)
        self.assertEqual((kept_glass.get("vice_blend_alpha"),
                          kept_glass.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value),fitted)
        self.assertAlmostEqual(nodes["Alpha"].default_value,ALPHA,places=6)
        self.assertAlmostEqual(mat.diffuse_color[3],ALPHA,places=6)
        with self.assertRaisesRegex(ValueError,"opaque-in-preview"):
            apply(s)


if __name__=="__main__":
    tests=unittest.main(argv=[sys.argv[0]],verbosity=2,exit=False).result
    if not tests.wasSuccessful():
        raise RuntimeError("Preview-only skylight fixture failed")
