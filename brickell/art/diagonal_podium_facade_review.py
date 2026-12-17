"""Opt-in replacement for two repeated exterior podium skins, not the structure."""

from argparse import ArgumentParser
from dataclasses import dataclass
from math import isclose
from pathlib import Path
import sys

COLLECTION = "Review | diagonal podium silhouettes"
GLAZING = {"ocean glass", "smoke glass", "transit window lit", "silver glass"}
TRIANGLE_LIMIT = 4_800
PALETTE = {
    "satin silver": ((.524,.579,.608), .37, .62, None),
    "light silver": ((.655,.684,.682), .42, .50, None),
    "soft aluminum": ((.349,.389,.408), .46, .52, None),
    "reveals": ((.135,.158,.172), .53, .27, None),
    "panel seams": ((.066,.086,.102), .48, .22, None),
    "sealed blue shade": ((.028,.057,.078), .52, .10, None),
    "sealed blue neutral": ((.033,.053,.069), .56, .12, None),
    "reflective pane": ((.20,.32,.36), .16, .03, .092),
}


@dataclass(frozen=True)
class FaceSpec:
    old: str
    look: str
    sign: int
    x: float
    y0: float
    y1: float
    floors: int


SPECS = (
    FaceSpec("BCC | West podium.002", "left silver and glass", 1, 64.00, 9.00,26.88,9),
    FaceSpec("BCC | East podium", "right silver and glass", -1, 88.40,-.67,26.96,8),
)


@dataclass(frozen=True)
class FinishBand:
    y0: float
    y1: float
    x0: float
    x1: float
    z: float
    next_z: float

    def outline(self,x_offset,y,z):
        u=(y-self.y0)/(self.y1-self.y0)
        return ((1-u)*self.x0+u*self.x1+x_offset,y,z)


@dataclass(frozen=True)
class Skin:
    bands: tuple
    removed: tuple
    silver_edges: tuple
    fin_slots: tuple


def recognize(old,spec):
    mesh=old.data
    if mesh.users != 1 or old.type!="MESH" or old.hide_render or old.hide_get() or old.rigid_body:
        raise ValueError(f"{spec.old}: expected one visible static exterior mesh")
    front=[]
    for poly in mesh.polygons:
        # Source assemblies are exported in metre-space without objects moving.
        if any(abs(old.matrix_world[i][j] - (i==j))>1e-6 for i in range(4) for j in range(4)):
            raise ValueError(f"{spec.old}: unsupported moved facade")
        if spec.sign*poly.normal.x < .97 or abs(poly.normal.z) > .001:
            continue
        points=[mesh.vertices[i].co for i in poly.vertices]
        x,y,z=zip(*points)
        if (abs(sum(x)/len(x)-spec.x)>.66 or min(y)<spec.y0-.12 or max(y)>spec.y1+.12):
            continue
        mat=mesh.materials[poly.material_index].name
        front.append((poly.index,mat,min(y),max(y),min(z),max(z),points))
    fins=[]
    old_bands=[]
    metal_edges=[]
    for index,mat,y0,y1,z0,z1,points in front:
        span=y1-y0
        full=isclose(y0,spec.y0,abs_tol=.035) and isclose(y1,spec.y1,abs_tol=.035)
        if mat=="sand fin" and full and isclose(z1-z0,1.25,abs_tol=.004):
            a,b=min(points,key=lambda p:p.y),max(points,key=lambda p:p.y)
            old_bands.append((z0,index,a.x,b.x,y0,y1))
        elif mat=="pearl slab" and full and isclose(z1-z0,.28,abs_tol=.004):
            metal_edges.append(index)
        elif mat=="sand fin" and z1-z0>29 and .31<span<.37:
            fins.append(index)
    old_bands.sort()
    if len(old_bands)!=spec.floors or len(metal_edges)!=spec.floors or not fins:
        raise ValueError(f"{spec.old}: unfamiliar facade assembly, refuse skin replacement")
    pitch=old_bands[1][0]-old_bands[0][0]
    if pitch<3.85 or pitch>4.01 or any(abs((b[0]-a[0])-pitch)>.005
                                     for a,b in zip(old_bands,old_bands[1:])):
        raise ValueError(f"{spec.old}: unexpected existing storey cadence")
    remove={i for _,i,*_ in old_bands}
    for i,mat,a,b,z0,z1,_ in front:
        # Legacy direct-skin pane quads and narrow screen-face grille strips
        # only. Horizontal surfaces and structural hulls are never selected.
        if (mat in GLAZING or (mat=="soffit" and .067<b-a<.079)) and 3.5<z1-z0<3.78:
            if any(row[0]-.002<z0<row[0]+.016 and abs(z1-(row[0]+pitch-.28))<.018
                   for row in old_bands):
                remove.add(i)
    if not spec.floors*12 <= len(remove) <= spec.floors*28:
        raise ValueError(f"{spec.old}: old storefront skin did not match recipe")
    bands=tuple(FinishBand(y0,y1,x0,x1,z0,z0+pitch-.28)
                for z0,_,x0,x1,y0,y1 in old_bands)
    return Skin(bands,tuple(sorted(remove)),tuple(sorted(metal_edges)),tuple(sorted(fins)))


def dress(art,skin,spec):
    s=spec.sign
    for floor,band in enumerate(skin.bands):
        base,top=band.z,band.next_z
        gap=.024
        y0,y1=band.y0+.009,band.y1-.009

        def face(a,b,z0,z1,offset,mat,depth=0):
            ring=[band.outline(s*offset,y,z) for y,z in
                  ((a,z0),(b,z0),(b,z1),(a,z1))]
            if s<0:
                ring.reverse()
            if depth:
                art.panel(ring,depth,mat)
            else:
                art.quad(ring,mat)

        # Rainscreen is a shallow edge with a narrow real seam. Its top follows
        # the old decorative volume; all original structural slabs stay intact.
        segment_count=5 if spec.sign==1 else 7
        for i in range(segment_count):
            a=y0+(y1-y0)*i/segment_count
            b=y0+(y1-y0)*(i+1)/segment_count-gap
            face(a,b,base+.010,base+.238,.006,
                 ("satin silver","light silver","satin silver","soft aluminum")[(i+floor)%4],.038)
        face(y0,y1,base+.242,base+.279,-.008,"panel seams",.012)
        face(y0,y1,top-.063,top-.012,-.081,"reveals",.019)
        # Broad smoked panes stand in front of a closed matte exterior backing.
        # They show changing specular reflections, never a traversable interior.
        groups=4 if s==1 else 6
        edges=[y0]+[y0+(y1-y0)*(i+.12*((i+floor)%2))/groups
                    for i in range(1,groups)]+[y1]
        for bay,(a,b) in enumerate(zip(edges,edges[1:])):
            face(a,b,base+.276,top-.01,-.382,
                 "sealed blue shade" if (bay+floor)%3 else "sealed blue neutral")
            face(a+.043,b-.043,base+.289,top-.067,-.341,"reflective pane",.021)
            # Vertical jamb has a visible return into shadow, not a painted grid.
            face(a,a+.037,base+.275,top-.014,-.299,"reveals",.103)
        face(y1-.04,y1,base+.275,top-.014,-.299,"reveals",.103)
        for y in (y0,y1):
            art.quad([band.outline(s*d,y,z) for d,z in
                     ((-.387,base+.007),(.01,base+.007),(.01,base+.23),(-.387,base+.23))],
                     "soft aluminum")
    return art


def material_set(bpy):
    mats={}
    for label,(rgb,roughness,metallic,alpha) in PALETTE.items():
        m=bpy.data.materials.new("Diagonal podium | "+label)
        m.use_nodes=True
        m.diffuse_color=(*rgb,alpha if alpha is not None else 1)
        p=m.node_tree.nodes.get("Principled BSDF")
        p.inputs["Base Color"].default_value=(*rgb,1)
        p.inputs["Roughness"].default_value=roughness
        p.inputs["Metallic"].default_value=metallic
        if alpha is not None:
            p.inputs["Alpha"].default_value=alpha
            m["vice_surface"]="architectural_glass"
            m["vice_blend_alpha"]=alpha
        mats[label]=m
    return mats


def apply_diagonal_podium():
    import bmesh
    import bpy
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from geometry import Assembly

    if bpy.data.collections.get(COLLECTION):
        raise ValueError("Diagonal podium review already staged")
    scene=bpy.context.scene
    targets=[]
    for spec in SPECS:
        old=scene.objects.get(spec.old)
        if old is None:
            raise ValueError("Missing mapped exterior podium")
        skin=recognize(old,spec)
        art=dress(Assembly("Diagonal podium review | "+spec.look),skin,spec)
        targets.append((old,skin,art,spec.look))
    triangles=sum(len(face)-2 for _,_,art,_ in targets for face in art.faces)
    if triangles>TRIANGLE_LIMIT:
        raise ValueError("Exceeded bounded podium preview triangle budget")
    materials=material_set(bpy)
    group=bpy.data.collections.new(COLLECTION)
    scene.collection.children.link(group)
    for obj,skin,art,label in targets:
        # Keep all original positions/UVs of the surviving faces. Slots are
        # private to the copied mesh so materials on any other scene are intact.
        data=obj.data.copy()
        data.materials.append(materials["soft aluminum"])
        data.materials.append(materials["reveals"])
        bm=bmesh.new()
        bm.from_mesh(data)
        bm.faces.ensure_lookup_table()
        for i in skin.silver_edges:
            bm.faces[i].material_index=len(data.materials)-2
        for i in skin.fin_slots:
            bm.faces[i].material_index=len(data.materials)-1
        bmesh.ops.delete(bm,geom=[bm.faces[i] for i in skin.removed],context="FACES_ONLY")
        bm.to_mesh(data)
        bm.free()
        obj.data=data
        art.finish(group,materials)["vice_diagonal_podium_review"]=label
    return group,tuple((obj.name,len(skin.removed),len(skin.silver_edges),len(skin.fin_slots))
                       for obj,skin,_,_ in targets)


def main():
    import bpy

    parser=ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    path=args.output.resolve()
    if path.suffix!=".blend" or path.exists() or not path.parent.is_dir():
        parser.error("Use a new .blend in an existing directory")
    group,record=apply_diagonal_podium()
    bpy.ops.wm.save_as_mainfile(filepath=str(path))
    print(f"Staged {len(group.objects)} sealed podium skins; exact edits {record}")


if __name__=="__main__":
    main()
