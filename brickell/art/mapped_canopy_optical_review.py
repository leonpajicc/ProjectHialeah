"""An isolated optical canopy window on the verified mapped exterior only."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys

BASE_SHA="1bc1e0264af262cc7bf995c808719fa6879976415a4067cd50f66601c053e85b"
TARGET="BCC | Climate Ribbon and elevated crossings"
COLLECTION="Mapped canopy review | optical roof window only"
FABRIC_ROOTS=(3902,4104,4306,4508,4710,4912)
GLASS_ROOTS=(12784,12792,12800,12808,12842,12850,12858,12866,
             12914,12922,12930,12938,12972,12980,12988,12996)
FRAME_ROOTS=(12816,12888,12946)
GLASS="Mapped canopy review | localized clear glass"
PALE="Mapped canopy review | pale fitted ribs"
DARK="Mapped canopy review | fine secondary grid"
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


def component_bounds(mesh,ids):
    return tuple(tuple(minmax(mesh.vertices[i].co[k] for i in ids) for k in range(3))
                 for minmax in (min,max))


def bracket(series,q):
    for i,(a,b) in enumerate(zip(series,series[1:])):
        if a-.001<=q<=b+.001:
            return i,min(1.,max(0.,(q-a)/(b-a)))
    raise ValueError("Proposed optical point left the verified skylight window")


def digest_faces(mesh,ignore=()):
    """Count complete vertex/UV loops of every face, independent of reindexing."""
    uv=mesh.uv_layers.active.data
    out=Counter()
    for p in mesh.polygons:
        if p.index in ignore:
            continue
        m=mesh.materials[p.material_index].name
        if m==GLASS:
            m="ribbon skylight review"
        elif m==PALE:
            m="ribbon frame review"
        vertices=tuple((tuple(round(v,5) for v in mesh.vertices[mesh.loops[j].vertex_index].co),
                        tuple(round(v,5) for v in uv[j].uv)) for j in p.loop_indices)
        cyclic=min(vertices[i:]+vertices[:i] for i in range(len(vertices)))
        out[(m,p.use_smooth,cyclic)]+=1
    return out


def apply(scene):
    import bpy
    import bmesh
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    path=str(Path(__file__).resolve().parent)
    if path not in sys.path:
        sys.path.insert(0,path)
    from geometry import Assembly

    if (bpy.context.scene!=scene or scene.objects.get(TARGET) is None
        or scene.collection.children.get(COLLECTION) is not None):
        raise ValueError("Use a new optical review copy of the intact mapped source")
    obj=scene.objects[TARGET]
    if obj.hide_render or obj.type!="MESH" or obj.rigid_body:
        raise ValueError("Mapped canopy art must be a visible standalone render mesh")
    if any(abs(c-(i==j))>1e-7 for i,row in enumerate(obj.matrix_world)
           for j,c in enumerate(row)):
        raise ValueError("Already mapped into a different coordinate transform")

    mesh=obj.data
    if len(mesh.polygons)<15400 or len(mesh.uv_layers)!=1:
        raise ValueError("Unexpected mapped canopy mesh topology")
    deleted=set()
    for r in FABRIC_ROOTS:
        ids=locate(mesh,r,202,"fabric",204)
        lo,hi=component_bounds(mesh,ids)
        if hi[2]>=19.15 or lo[2]<=16.2 or lo[0]<X[0] or hi[0]>X[-1]:
            raise ValueError("Selected textile island not inside the proven optical opening")
        deleted.update(range(r,r+202))

    glass_polys=set()
    pane_arrays=[]
    for r in GLASS_ROOTS:
        ids=locate(mesh,r,8,"ribbon skylight review",8)
        pane_arrays.append([mesh.vertices[i].co.copy() for i in ids])
        glass_polys.update(range(r,r+8))
    frame_polys=set()
    for r in FRAME_ROOTS:
        locate(mesh,r,26,"ribbon frame review",30)
        frame_polys.update(range(r,r+26))

    def surface(x,y):
        i,u=bracket(X,x)
        j,v=bracket(Y,y)
        pane=pane_arrays[4*i+j]
        def z(ix,iy):
            px,py=X[i+ix],Y[j+iy]
            section=[c.z for c in pane if abs(c.x-px)<.01 and abs(c.y-py)<.01]
            if len(section)!=2:
                raise ValueError("Mapped glass corners not independently verified")
            return sum(section)/2
        return ((1-u)*(1-v)*z(0,0)+u*(1-v)*z(1,0)+
                u*v*z(1,1)+(1-u)*v*z(0,1))

    bow=Assembly("Mapped canopy review | restrained pale fitted ribs")
    grid=Assembly("Mapped canopy review | thin fitted secondary grid")
    # Stays below the actual four glass chords and inside the optical budget.
    # Structural island faces remain completely separate.
    for x in (66.36,72.39,78.42,84.45):
        ys=[Y[0]+.18]+[Y[0]+(Y[-1]-Y[0])*i/22 for i in range(1,22)]+[Y[-1]-.18]
        rings=[]
        for y in ys:
            w=2*(y-Y[0])/(Y[-1]-Y[0])-1
            mid=surface(x,y)-.33+.047*(1-w*w)
            rings.append([(x+s*.095,y,mid+t*.101) for s,t in ((-1,1),(1,1),(1,-1),(-1,-1))])
        bow.rings(rings,PALE)
    for y in (30.16,34.14,36.65,40.53,43.25,47.12):
        points=[]
        for i in range(25):
            x=X[0]+.12+(X[-1]-X[0]-.24)*i/24
            points.append((x,y,surface(x,y)-.156))
        grid.line(points,.027,DARK,6,frame_axis=(0,0,1))
    # The existing podium wings cross the left trim start. End at the measured
    # clear shoulder rather than inserting the artwork into either podium.
    # Short perimeter rather than a second decorative deck/fascia band.
    for y in (Y[0]+.145,Y[-1]-.145):
        points=[]
        for i in range(33):
            x=64.57+(X[-1]-64.57-.115)*i/32
            points.append((x,y,surface(x,y)-.205))
        bow.line(points,.069,PALE,6,frame_axis=(0,0,1))

    def triangle_tree(parts):
        v,f=[],[]
        for points,faces in parts:
            k=len(v)
            v.extend(points)
            f.extend(tuple(k+j for j in face) for face in faces)
        return BVHTree.FromPolygons(v,f)

    bpy.context.view_layer.update()
    dg=bpy.context.evaluated_depsgraph_get()
    tree=triangle_tree((kit.vertices,kit.faces) for kit in (bow,grid))
    # Compare against the existing deck, guard and support faces, and every
    # other renderable building mesh with bounds in the local optical window.
    carried=mesh.vertices
    solids=[tuple(p.vertices) for p in mesh.polygons if
                mesh.materials[p.material_index].name in ("pearl slab","railing","soffit")]
    retained_tree=BVHTree.FromPolygons([v.co.copy() for v in carried],solids)
    if tree.overlap(retained_tree):
        raise ValueError("Any new optical member touching mapped floors/supports blocks review")
    for candidate in scene.objects:
        if (candidate==obj or candidate.type!="MESH" or candidate.hide_render
            or not candidate.name.startswith(("BCC |","Eighth Street |","City Centre |",
                                              "Miami-Dade measured envelope")) or candidate.get("vice_box")):
            continue
        b=[candidate.matrix_world @ Vector(v) for v in candidate.bound_box]
        target_lo=(X[0]-.2,Y[0]-.2,17.8)
        target_hi=(X[-1]+.2,Y[-1]+.2,20.1)
        if any(max(p[i] for p in b)<target_lo[i] or min(p[i] for p in b)>target_hi[i] for i in range(3)):
            continue
        ev=candidate.evaluated_get(dg)
        geom=BVHTree.FromPolygons([ev.matrix_world@v.co for v in ev.data.vertices],
                                 [tuple(f.vertices) for f in ev.data.polygons])
        if tree.overlap(geom):
            raise ValueError(f"Proposed optical window intersects retained visible shell: {candidate.name}")

    # Only after all provenance and overlap checks do we prepare a new local
    # material/mesh. Original materials and source file remain unchanged.
    old_glass=mesh.materials["ribbon skylight review"]
    new_glass=old_glass.copy()
    new_glass.name=GLASS
    new_glass["vice_surface"]="architectural_glass"
    new_glass["vice_blend_alpha"]=.032
    new_glass.diffuse_color=(*new_glass.diffuse_color[:3],.032)
    new_glass.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value=.032
    def make(name,base,rough,metal):
        mat=bpy.data.materials.new(name)
        mat.use_nodes=True
        mat.diffuse_color=(*base,1)
        node=mat.node_tree.nodes["Principled BSDF"]
        node.inputs["Base Color"].default_value=(*base,1)
        node.inputs["Roughness"].default_value=rough
        node.inputs["Metallic"].default_value=metal
        return mat
    pale=make(PALE,(.72,.73,.685),.42,.29)
    dark=make(DARK,(.095,.140,.161),.52,.40)
    expected=digest_faces(mesh,ignore=deleted)

    copy=mesh.copy()
    copy.materials.append(new_glass)
    copy.materials.append(pale)
    z=bmesh.new()
    z.from_mesh(copy)
    z.faces.ensure_lookup_table()
    for i in glass_polys:
        z.faces[i].material_index=len(copy.materials)-2
    for i in frame_polys:
        z.faces[i].material_index=len(copy.materials)-1
    bmesh.ops.delete(z,geom=[z.faces[i] for i in sorted(deleted)],context="FACES")
    z.to_mesh(copy)
    z.free()
    copy.update()
    if digest_faces(copy)!=expected:
        raise ValueError("Retained source position, UV, smoothing, face winding or material changed")

    layer=bpy.data.collections.new(COLLECTION)
    scene.collection.children.link(layer)
    obj.data=copy
    for kit in (bow,grid):
        ob=kit.finish(layer,{PALE:pale,DARK:dark})
        ob["vice_exterior_study_only"]=True
    return {"fabric_islands":len(FABRIC_ROOTS),"fabric_faces":len(deleted),
            "optical_glass_faces":len(glass_polys),"optical_rib_faces":len(frame_polys),
            "retained_original_faces":len(copy.polygons),"structural_overlap_pairs":0,
            "new_static_triangles":sum(len(f)-2 for kit in (bow,grid) for f in kit.faces)}


def main():
    import bpy

    p=ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    if (args.output.exists() or args.output.suffix!=".blend"
        or not args.output.resolve().parent.is_dir()):
        p.error("Use a new private .blend output; never overwrite an original")
    source=Path(bpy.data.filepath)
    if source.suffix!=".blend" or sha256(source.read_bytes()).hexdigest()!=BASE_SHA:
        raise ValueError("This optical study requires the exact audited mapped source file")
    receipt=apply(bpy.context.scene)
    print("Mapped optical-only canopy receipt",receipt,flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(args.output.resolve()))


if __name__=="__main__":
    main()
