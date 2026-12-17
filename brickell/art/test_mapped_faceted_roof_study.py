"""Verify continuous fitted glazing, preserved structure and both exterior stills."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from mathutils import Vector
import bpy,sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mapped_faceted_roof_captures import GALLERY,STREET
from mapped_faceted_roof_study import (BASE_SHA,DIAGONALS,FABRIC_ROOTS,FRAME_ROOTS,
                                     GLAZED,GLASS_ROOTS,NAME,NX,NY,TARGET,apply,digest_faces)


def rays(scene,look):
    pos,aim,lens=STREET if look=="street" else GALLERY
    eye=Vector(pos)
    rotation=(Vector(aim)-eye).to_track_quat("-Z","Y")
    if look=="street":
        eye+=Vector((76.2,24.1,0.))
    d=bpy.context.evaluated_depsgraph_get()
    old=scene.objects[TARGET]
    materials={}
    def material_at(obj,i):
        if obj.name not in materials: materials[obj.name]=obj.evaluated_get(d).data
        m=materials[obj.name]
        return m.materials[m.polygons[i].material_index].name if 0<=i<len(m.polygons) else ""
    glass,through,floor,guard,roof_frames=set(),set(),set(),set(),set()
    for j in range(54):
        for i in range(96):
            u=(2*(i+.5)/96-1)*20.25/(2*lens)*16/9
            v=(2*(j+.5)/54-1)*20.25/(2*lens)
            dr=rotation@Vector((u,v,-1)).normalized()
            hit,p,n,face,o,_=scene.ray_cast(d,eye,dr,distance=580.)
            if not hit:
                continue
            k=(i,j)
            if o==old:
                m=material_at(o,face)
                if m=="pearl slab" and n.z>.95 and abs(p.z-10.675)<.002:
                    floor.add(k)
                if m=="railing":
                    guard.add(k)
                continue
            if o.name.startswith("Mapped shell |"):
                m=material_at(o,face)
                if m!=GLAZED:
                    roof_frames.add(k)
                    continue
                glass.add(k)
                for _ in range(6):
                    h,p,_,q,behind,_=scene.ray_cast(d,p+dr*.002,dr,distance=580.)
                    if not h:
                        through.add(k)
                        break
                    if material_at(behind,q)!=GLAZED:
                        break
    return floor,guard,glass,through,roof_frames


class FacetedMappedShell(unittest.TestCase):
    def test_shared_glazing_and_known_public_floor(self):
        self.assertEqual(sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),BASE_SHA)
        s=bpy.context.scene
        bpy.context.view_layer.update()
        original={o.name:(o.as_pointer(),o.data.as_pointer() if o.data else None,
                          tuple(tuple(r) for r in o.matrix_world)) for o in s.objects}
        before={v:rays(s,v) for v in ("street","gallery")}
        o=s.objects[TARGET]
        removed=set()
        for starts,count in ((FABRIC_ROOTS,202),(GLASS_ROOTS,8),(FRAME_ROOTS,26),(DIAGONALS,7)):
            for n in starts: removed.update(range(n,n+count))
        old=digest_faces(o.data,ignore=removed)
        receipt=apply(s)
        self.assertEqual(receipt["glazed_contiguous_cells"],NX*NY)
        self.assertEqual(receipt["structural_pairs"],0)
        self.assertGreater(receipt["mapped_clearance_below"],.05)
        self.assertEqual(digest_faces(o.data),old)
        bpy.context.view_layer.update()
        roof=s.collection.children[NAME]
        self.assertEqual(len(roof.objects),3)
        pane=next(z for z in roof.objects if "glazed cover" in z.name)
        self.assertEqual(len(pane.data.vertices),2*(NX+1)*(NY+1))
        edges=Counter()
        for p in pane.data.polygons:
            ids=list(p.vertices)
            edges.update(tuple(sorted((a,b))) for a,b in zip(ids,ids[1:]+ids[:1]))
        self.assertEqual(set(edges.values()),{2})
        m=pane.data.materials[GLAZED]
        self.assertEqual(m["vice_surface"],"architectural_glass")
        self.assertAlmostEqual(m["vice_blend_alpha"],.052,places=6)
        self.assertAlmostEqual(m.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value,.052,places=6)
        for name,(uid,data,matrix) in original.items():
            saved=s.objects[name]
            self.assertEqual(saved.as_pointer(),uid)
            self.assertEqual(tuple(tuple(q) for q in saved.matrix_world),matrix)
            if name!=TARGET:
                self.assertEqual(saved.data.as_pointer() if saved.data else None,data)
        for view in ("street","gallery"):
            after=rays(s,view)
            self.assertEqual(before[view][:2],after[:2])
            counts=[len(x) for x in after]
            print(view,"actual floor/guard/new glass/sky through glass/frame:",counts,flush=True)
            self.assertGreater(counts[2],220 if view=="street" else 390)
            self.assertGreater(counts[4],95 if view=="street" else 200)
            self.assertGreater(counts[2]/(counts[2]+counts[4]),.54,
                               "Glazing must remain the dominant visual canopy material")
            self.assertGreater(counts[3]/counts[2],.48 if view=="street" else .34,
                               "A significant part of the glass must still show real sky")
        with self.assertRaises(ValueError):
            apply(s)


if __name__=="__main__":
    run=unittest.main(argv=[sys.argv[0]],verbosity=2,exit=False).result
    if not run.wasSuccessful():
        raise RuntimeError("Mapped faceted roof verification failed")
