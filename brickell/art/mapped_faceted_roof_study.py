"""Continuous faceted exterior glazing in the existing mapped canopy opening."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from math import cos,pi,sin
from pathlib import Path
import sys

BASE_SHA="fb99864319bb71ef08f3159a99b80da28933bb5636da61b5a60d29aeeb6b5b68"
NAME="Mapped review | continuous faceted canopy envelope"
GLAZED="Mapped shell | clear blue gray glazing"
FRAME="Mapped shell | pale curved optical ribs"
EDGE="Mapped shell | folded pale perimeter"
GRID="Mapped shell | thin dark secondary mullions"
NX,NY=12,8
DIAGONALS=(12874,12881,13004,13011)
TARGET="BCC | Climate Ribbon and elevated crossings"
FABRIC_ROOTS=(3902,4104,4306,4508,4710,4912)
GLASS_ROOTS=(12784,12792,12800,12808,12842,12850,12858,12866,
             12914,12922,12930,12938,12972,12980,12988,12996)
FRAME_ROOTS=(12816,12888,12946)
X=(63.34375,69.375,75.40625,81.4375,87.46875)
Y=(27.3,32.6115,38.6,44.589,49.9)


def locate(mesh,start,count,expected,num_verts):
    ids=set()
    for j in range(start,start+count):
        p=mesh.polygons[j]
        if mesh.materials[p.material_index].name!=expected:
            raise ValueError(f"Mapped canopy material provenance mismatch: {expected} face {j}")
        ids.update(p.vertices)
    if len(ids)!=num_verts:
        raise ValueError(f"Mapped canopy face topology provenance mismatch: {expected} at {start}")
    # Expected whole disconnected optical component, never a mixed connected
    # bridge face. Prove all vertices are confined to the semantic island.
    for p in mesh.polygons:
        if start<=p.index<start+count:
            continue
        if ids.intersection(p.vertices):
            raise ValueError(f"Mapped canopy visual island {start} touches retained topology")
    return ids



def digest_faces(mesh,ignore=()):
    """Count complete vertex/UV loops of every face, independent of reindexing."""
    uv=mesh.uv_layers.active.data
    out=Counter()
    for p in mesh.polygons:
        if p.index in ignore:
            continue
        m=mesh.materials[p.material_index].name
        vertices=tuple((tuple(round(v,5) for v in mesh.vertices[mesh.loops[j].vertex_index].co),
                        tuple(round(v,5) for v in uv[j].uv)) for j in p.loop_indices)
        cyclic=min(vertices[i:]+vertices[:i] for i in range(len(vertices)))
        out[(m,p.use_smooth,cyclic)]+=1
    return out



def fit(t,v,x0,x1,y0,y1,beam_cap):
    u=2*v-1
    x=x0+(x1-x0)*t
    # Taper only against the two exact west podium wings. The wider curved
    # bay stays continuous instead of intersecting the existing building.
    pinch=max(0.,1-t/.22)**1.22
    lo,hi=y0+3.05*pinch,y1-1.52*pinch
    y=lo+(hi-lo)*v + (.17*sin(pi*t)-.12*t)*(1-abs(u))
    fold=1.43*(1-abs(u)**1.63)+.31*u+.11*abs(u+.29)
    shoulder=.51*sin(pi*(t+.10))+.27*t
    z=beam_cap+.64+fold+shoulder
    return x,y,z


def roof_parts(x0,x1,y0,y1,beam_cap):
    from geometry import Assembly
    from mathutils import Vector

    clear=Assembly("Mapped shell | continuous faceted glazed cover")
    bones=Assembly("Mapped shell | pale ribs and folded eaves")
    ties=Assembly("Mapped shell | secondary lattice")
    T=[i/NX for i in range(NX+1)]
    V=[j/NY for j in range(NY+1)]
    p=lambda t,v:fit(t,v,x0,x1,y0,y1,beam_cap)
    top=[p(t,v) for t in T for v in V]
    low=[(x,y,z-.030) for x,y,z in top]
    n=len(top);pitch=NY+1
    faces=[]
    for i in range(NX):
        for j in range(NY):
            a=i*pitch+j
            b=a+pitch
            # Each glass cell is faceted, sharing edge vertices across the
            # entire bay. Neither strips nor gaps masquerade as apertures.
            fs=((a,b,b+1),(a,b+1,a+1))
            faces.extend(fs)
            faces.extend(tuple(n+k for k in reversed(q)) for q in fs)
    border=([i*pitch for i in range(NX+1)]+[NX*pitch+j for j in range(1,NY+1)]+
            [i*pitch+NY for i in range(NX-1,-1,-1)]+[j for j in range(NY-1,0,-1)])
    for a,b in zip(border,border[1:]+border[:1]):
        faces.append((b,a,a+n,b+n))
    clear.add(top+low,faces,GLAZED)

    def square_rail(art,along,axis,w,h,offset,surface):
        center=[Vector((x,y,z-offset)) for x,y,z in along]
        normal=Vector(axis)
        rings=[]
        for i,v in enumerate(center):
            direction=(center[min(len(center)-1,i+1)]-center[max(0,i-1)]).normalized()
            side=(normal-direction*normal.dot(direction)).normalized()
            up=direction.cross(side).normalized()
            rings.append([v+u*side*w+t*up*h for u,t in ((-1,-1),(1,-1),(1,1),(-1,1))])
        art.rings(rings,surface)

    # Curved pale ribs are continuous from side to side and are visibly
    # heavier than the slender perpendicular secondary mullions.
    for i,t in enumerate(T):
        cross=[p(t,v) for v in V]
        square_rail(bones,cross,(1,0,0),.081 if i%2 else .148,
                    .135 if i%2 else .219,.22,FRAME)
    for v in V[1:-1]:
        along=[p(t,v) for t in T]
        square_rail(ties,along,(0,1,0),.030,.040,.06,GRID)

    # One folded edge with both a sky-side chamfer and a tapered pale soffit.
    # Asymmetry belongs to the cover; no crossing guard or deck is removed.
    for v,side in ((0.,-1),(1.,1)):
        rings=[]
        for i in range(49):
            t=i/48
            x,y,z=p(t,v)
            lift=.20+.48*sin(pi*t)**1.23
            turn=.47+.14*sin(pi*t)
            rings.append([(x,y-side*.05,z+.08),(x,y+side*turn,z-.065),
                          (x,y+side*.43,z-lift),(x,y+side*.24,z-lift+.15),
                          (x,y-side*.15,z-.22)])
        if side<0:
            rings=[q[::-1] for q in rings]
        bones.rings(rings,EDGE)
    return clear,bones,ties


def apply(scene):
    import bpy,bmesh
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    folder=str(Path(__file__).resolve().parent)
    if folder not in sys.path:
        sys.path.insert(0,folder)

    if (bpy.context.scene!=scene or scene.objects.get(TARGET) is None
            or scene.collection.children.get(NAME) is not None):
        raise ValueError("Only the original mapped exterior can accept this isolated shell")
    o=scene.objects[TARGET]
    m=o.data
    if len(m.polygons)!=24808 or any(abs(c-(i==j))>1e-8 for i,row in enumerate(o.matrix_world) for j,c in enumerate(row)):
        raise ValueError("Unexpected canopy rooftop source or transform")
    deleted=set()
    groups=((FABRIC_ROOTS,202,204,"fabric"),(GLASS_ROOTS,8,8,"ribbon skylight review"),
            (FRAME_ROOTS,26,30,"ribbon frame review"),(DIAGONALS,7,10,"ribbon frame review"))
    for roots,count,verts,slot in groups:
        for start in roots:
            locate(m,start,count,slot,verts)
            deleted.update(range(start,start+count))
    if len(deleted)!=1446:
        raise ValueError("The original optical enclosure is not the audited roof patch")

    beams=[p for p in m.polygons if m.materials[p.material_index].name=="soffit"
           and any(X[0]-.45<m.vertices[j].co.x<X[-1]+.45 and Y[0]-.1<m.vertices[j].co.y<Y[-1]+.1
                   for j in p.vertices)]
    beam_cap=max(m.vertices[j].co.z for p in beams for j in p.vertices)
    if abs(beam_cap-19.5)>1e-5:
        raise ValueError("Missing retained exterior roof-beam ceiling datum")
    kits=roof_parts(X[0]+.13,X[-1]-.13,Y[0]+.15,Y[-1]-.15,beam_cap)
    def tree(parts):
        vertices,faces=[],[]
        for verts,polys in parts:
            offset=len(vertices)
            vertices.extend(verts)
            faces.extend(tuple(offset+j for j in q) for q in polys)
        return BVHTree.FromPolygons(vertices,faces)
    add=tree((q.vertices,q.faces) for q in kits)
    old=BVHTree.FromPolygons([v.co.copy() for v in m.vertices],
                         [tuple(p.vertices) for p in m.polygons if p.index not in deleted])
    if add.overlap(old):
        raise ValueError("New shell touches retained canopy structure or the original exterior at the bay boundary")
    d=bpy.context.evaluated_depsgraph_get()
    all_pts=[p for q in kits for p in q.vertices]
    bounds=[tuple(f(v[i] for v in all_pts) for i in range(3)) for f in (min,max)]
    for obj in scene.objects:
        if (obj==o or obj.type!="MESH" or obj.hide_render or obj.get("vice_box") or
            not obj.name.startswith(("BCC |","Eighth Street |","City Centre |",
                                     "Miami-Dade measured envelope"))):
            continue
        corners=[obj.matrix_world@Vector(q) for q in obj.bound_box]
        if any(max(v[i] for v in corners)<bounds[0][i] or min(v[i] for v in corners)>bounds[1][i] for i in range(3)):
            continue
        e=obj.evaluated_get(d)
        geom=BVHTree.FromPolygons([e.matrix_world@v.co for v in e.data.vertices],
                                 [tuple(p.vertices) for p in e.data.polygons])
        if add.overlap(geom):
            raise ValueError(f"New roof overlaps retained mapped exterior: {obj.name}")

    mats={}
    for name,rgb,rough,metal,alpha in (
        (GLAZED,(.47,.61,.69),.093,.055,.052),
        (FRAME,(.82,.824,.765),.52,.08,None),
        (EDGE,(.80,.819,.757),.47,.14,None),
        (GRID,(.113,.148,.174),.44,.34,None),
    ):
        mat=bpy.data.materials.new(name)
        mat.use_nodes=True
        mat.diffuse_color=(*rgb,alpha if alpha is not None else 1.)
        bsdf=mat.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value=(*rgb,1.)
        bsdf.inputs["Metallic"].default_value=metal
        bsdf.inputs["Roughness"].default_value=rough
        if alpha is not None:
            mat["vice_surface"]="architectural_glass"
            mat["vice_blend_alpha"]=alpha
            bsdf.inputs["Alpha"].default_value=alpha
        mats[name]=mat
    remaining=digest_faces(m,ignore=deleted)
    edited=m.copy()
    z=bmesh.new()
    z.from_mesh(edited)
    z.faces.ensure_lookup_table()
    bmesh.ops.delete(z,geom=[z.faces[i] for i in sorted(deleted)],context="FACES")
    z.to_mesh(edited)
    z.free()
    edited.update()
    if digest_faces(edited)!=remaining:
        raise ValueError("Retained mapped face/UV/material identity changed")
    c=bpy.data.collections.new(NAME)
    scene.collection.children.link(c)
    o.data=edited
    for kit in kits:
        n=kit.finish(c,mats)
        n["vice_exterior_study_only"]=True
    return {"glazed_contiguous_cells":NX*NY,"removed_only_optical_faces":len(deleted),
            "retained_source_faces":len(edited.polygons),
            "new_triangles":sum(len(f)-2 for q in kits for f in q.faces),
            "mapped_clearance_below":bounds[0][2]-beam_cap,"structural_pairs":0}


if __name__=="__main__":
    import bpy
    p=ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    if sha256(Path(bpy.data.filepath).read_bytes()).hexdigest()!=BASE_SHA:
        p.error("Only the verified mapped context is in scope")
    if a.output.exists() or a.output.suffix!=".blend" or not a.output.resolve().parent.is_dir():
        p.error("Use a new offline .blend, not an existing map")
    print(apply(bpy.context.scene),flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(a.output.resolve()))
