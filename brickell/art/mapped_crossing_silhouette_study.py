"""Independent public-facing crossing art in the existing mapped review."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from struct import pack
import sys

BASE_SHA="9c3edac73b8e47a77aa5f427b11760c004615d027bb896727ba6a7ef58eecec5"
OLD="Exterior review | pale diagonal frame"
SUPPORT="BCC | Climate Ribbon and elevated crossings"
OLD_FACE_SHA="c7197b7d5b822d062e03e6a18a5ba91252be369ebab2d1ee8153b1ef21bb916e"
COLLECTION="Exterior review | asymmetric crossing silhouette"
PALE="Mapped crossing | pale coated steel"
SOFFIT="Mapped crossing | graphite folded underside"
SEAM="Mapped crossing | narrow brushed line"
CLEAR="Mapped crossing | clean upper guard glass"
LOW,HIGH=64.52,87.63
BOTTOM,TOP=5.76,10.73
PLANE=25.82
GUARD=27.39
FLOOR=10.675
JOINTS=((.0,BOTTOM),(.152,BOTTOM),(.365,TOP),(.475,BOTTOM),
        (.728,TOP),(.938,BOTTOM),(1.,TOP))


def old_match(o):
    if o is None or o.type!="MESH" or o.hide_render or not o.get("vice_exterior_art_review") or o.get("vice_box"):
        raise ValueError("Existing item is not the known provisional decorative W")
    m=o.data
    f=sha256()
    for v in m.vertices:
        f.update(pack("<3f",*v.co))
    for p in m.polygons:
        f.update(pack("<HH",len(p.vertices),p.material_index))
        f.update(pack("<"+"I"*len(p.vertices),*p.vertices))
    if f.hexdigest()!=OLD_FACE_SHA or len(m.materials)!=1 or m.materials[0].name!="Exterior review | warm white coated steel":
        raise ValueError("Old decorative W surface provenance changed")
    if any(abs(v-(i==j))>1e-8 for i,row in enumerate(o.matrix_world) for j,v in enumerate(row)):
        raise ValueError("Existing decorative frame has a different transform")


def verify_upper_floor(scene,source):
    import bpy
    d=bpy.context.evaluated_depsgraph_get()
    data=source.evaluated_get(d).data
    samples=[]
    for i in range(13):
        x=LOW+.16+(HIGH-LOW-.32)*i/12
        hit,p,n,j,o,_=scene.ray_cast(d,(x,GUARD,11.27),(0,0,-1),distance=.78)
        if (not hit or o!=source or not .99<n.z or abs(p.z-FLOOR)>.002
            or data.materials[data.polygons[j].material_index].name!="pearl slab"):
            raise ValueError("Proposed upper glass line not on the existing mapped exterior slab")
        samples.append(p.z)
    return len(samples)


def geometry():
    from geometry import Assembly
    from mathutils import Vector
    main=Assembly("Mapped crossing | large asymmetric pale W")
    shadow=Assembly("Mapped crossing | one deep exterior underside")
    rail=Assembly("Mapped crossing | clear line on existing upper floor")

    def beam(b,a,c,w,depth,material):
        a,c=Vector(a),Vector(c)
        e=(c-a).normalized()
        side=Vector((0,-1,0))
        up=e.cross(side).normalized()
        x,z=depth*.5,w*.5
        u=min(.063,x*.48,z*.48)
        profile=((-x+u,-z),(x-u,-z),(x,-z+u),(x,z-u),
                 (x-u,z),(-x+u,z),(-x,z-u),(-x,-z+u))
        b.rings([[(p+side*h+up*k) for h,k in profile] for p in (a,c)],material)

    stations=[(LOW+(HIGH-LOW)*t,PLANE,z) for t,z in JOINTS]
    for i in range(1,len(stations)-1):
        # Actual image silhouette calls for one short, steep center web
        # followed by a longer oblique web, not a repeating truss.
        beam(main,stations[i],stations[i+1],
             (.81,.84,.94,.77,.63)[i-1],.64,PALE)
    beam(main,(LOW,PLANE,TOP),(HIGH,PLANE,TOP),.55,.73,PALE)
    beam(main,(LOW,PLANE,BOTTOM),(HIGH,PLANE,BOTTOM),.52,.80,PALE)

    # Cladding sits on the street-facing side of the actual slab. Existing
    # plate/crossing elements behind it are neither moved nor made invisible.
    footprint=((25.34,5.53),(25.49,4.91),(25.92,4.78),(26.39,5.03),(26.62,5.34),(26.62,5.52))
    shadow.rings([[(x,y,z) for y,z in footprint] for x in (LOW+.045,HIGH-.045)],SOFFIT)
    beam(shadow,(LOW+.07,25.36,5.45),(HIGH-.07,25.36,5.45),.078,.076,SEAM)

    # One narrow surface line with genuine, small breaks in ordinary clear
    # glass. The actual slab is verified below these plates, not fabricated.
    for i in range(14):
        a=LOW+.11+(HIGH-LOW-.22)*i/14
        b=LOW+.11+(HIGH-LOW-.22)*(i+1)/14
        rail.panel(((a+.035,GUARD,FLOOR+.044),(b-.035,GUARD,FLOOR+.044),
                    (b-.035,GUARD,FLOOR+1.095),(a+.035,GUARD,FLOOR+1.095)),.025,CLEAR)
        rail.box((a,GUARD,FLOOR+.56),(.035,.045,1.095),SEAM)
    beam(rail,(LOW+.11,GUARD,FLOOR+1.105),(HIGH-.11,GUARD,FLOOR+1.105),.048,.055,SEAM)
    return main,shadow,rail


def apply(scene):
    import bpy
    from mathutils.bvhtree import BVHTree
    from mathutils import Vector

    here=str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0,here)
    if bpy.context.scene!=scene or scene.collection.children.get(COLLECTION) is not None:
        raise ValueError("Only an untouched mapped exterior review can accept this layer")
    original=scene.objects.get(OLD)
    old_match(original)
    preserved=scene.objects.get(SUPPORT)
    if preserved is None or preserved.type!="MESH":
        raise ValueError("Exact retained mapped crossing missing")
    bpy.context.view_layer.update()
    samples=verify_upper_floor(scene,preserved)
    d=bpy.context.evaluated_depsgraph_get()
    kits=geometry()
    def tree(q):
        v,f=[],[]
        for pv,pf in q:
            n=len(v)
            v.extend(pv)
            f.extend(tuple(n+i for i in face) for face in pf)
        return BVHTree.FromPolygons(v,f)
    proposed=tree((p.vertices,p.faces) for p in kits)
    lo,hi=[[fn(v[i] for p in kits for v in p.vertices) for i in range(3)]
           for fn in (min,max)]
    for obj in scene.objects:
        if (obj==original or obj.hide_render or obj.type!="MESH" or obj.get("vice_box")
            or not obj.name.startswith(("BCC |","Eighth Street |","City Centre |",
                                        "Miami-Dade measured envelope","Diagonal landscape |",
                                        "Diagonal podium review |"))):
            continue
        box=[obj.matrix_world@Vector(v) for v in obj.bound_box]
        if any(max(v[i] for v in box)<lo[i] or min(v[i] for v in box)>hi[i] for i in range(3)):
            continue
        ev=obj.evaluated_get(d)
        existing=tree((([ev.matrix_world@v.co for v in ev.data.vertices],
                        [tuple(p.vertices) for p in ev.data.polygons]),))
        if proposed.overlap(existing):
            raise ValueError(f"New visual silhouette overlaps original mapped exterior: {obj.name}")

    mats={}
    for key,rgb,rough,metal,alpha in (
        (PALE,(.763,.773,.721),.49,.13,None),
        (SOFFIT,(.050,.064,.077),.67,.12,None),
        (SEAM,(.42,.48,.49),.47,.33,None),
        (CLEAR,(.45,.61,.67),.12,.04,.086),
    ):
        m=bpy.data.materials.new(key)
        m.use_nodes=True
        m.diffuse_color=(*rgb,alpha if alpha is not None else 1.)
        b=m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value=(*rgb,1.)
        b.inputs["Roughness"].default_value=rough
        b.inputs["Metallic"].default_value=metal
        if alpha is not None:
            m["vice_surface"]="architectural_glass"
            m["vice_blend_alpha"]=alpha
            b.inputs["Alpha"].default_value=alpha
        mats[key]=m

    # Replace only the verified decorative mesh; keep the old object and its
    # identity. Every actual bridge/support/guard donor stays untouched.
    coll=bpy.data.collections.new(COLLECTION)
    scene.collection.children.link(coll)
    tmp=kits[0].finish(coll,mats)
    original.data=tmp.data
    bpy.data.objects.remove(tmp,do_unlink=True)
    for part in kits[1:]:
        obj=part.finish(coll,mats)
        obj["vice_exterior_study_only"]=True
    return {"upper_floor_supports":samples,"verified_replaced_old_face_count":80,
            "new_triangles":sum(len(p)-2 for k in kits for p in k.faces),
            "checked_original_overlaps":0}


if __name__=="__main__":
    import bpy
    import json
    p=ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    if a.output.suffix!=".blend" or a.output.exists() or not a.output.resolve().parent.is_dir():
        p.error("Use a new offline review .blend, not an existing map")
    if sha256(Path(bpy.data.filepath).read_bytes()).hexdigest()!=BASE_SHA:
        p.error("Expected exact mapped study baseline")
    print(json.dumps(apply(bpy.context.scene)),flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(a.output.resolve()))
