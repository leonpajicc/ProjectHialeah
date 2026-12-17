"""Optional non-playable exterior viewport over the old foreground survey drop."""

import argparse
from math import hypot
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
from geometry import Assembly
from legacy_curb_reconciliation import (
    BATCH_PREFIX, FACETS, Member, RAIL_MAT, ROAD_PREFIX, copy_without, half_clip, mesh_by_prefix,
    near_face, original_box, rail_members, road_polys, safe_spans,
)

COLLECTION="Review | isolated exterior static grade"
STUB="Curb seam review | retained visual rail stubs"
GROUND="BCC | lower pavement and gallery apron"
GRADE=-.04
LOW=-.37
EPS=1e-7
# Local artist bay in the old fictional block only; not surveyed positions.
RECT=((78.78,-27.57),(84.31,-27.57),(84.31,-20.43),(78.78,-20.43))
BOUNDS=(78.78,84.31,-27.57,-20.43)
RAIL_CUTS={"Transit block far east rail":(1,-20.30,-1),
           "Transit block south rail":(0,68.32,1)}


def area(p):
    return sum(x*v-y*u for (x,y),(u,v) in zip(p,p[1:]+p[:1]))*.5


def ccw(points):
    if area(points)<0:
        return list(reversed(points))
    return points


def cleanup(p):
    q=[]
    for x,y in p:
        if not q or hypot(x-q[-1][0],y-q[-1][1])>EPS:
            q.append((x,y))
    if len(q)>1 and hypot(q[0][0]-q[-1][0],q[0][1]-q[-1][1])<EPS:
        q.pop()
    return q if len(q)>=3 and area(q)>EPS else []


def scalar(a,b,p):
    return (b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0])


def difference(poly,mask):
    pieces=[]
    for a,b in zip(mask,mask[1:]+mask[:1]):
        border=lambda p:scalar(a,b,p)
        out=cleanup(half_clip(poly,lambda p:-border(p)))
        if out:
            pieces.append(out)
        poly=cleanup(half_clip(poly,border))
        if not poly:
            return [*pieces],[]
    return pieces,poly


def inside(p,poly,tol=1e-8):
    return all(scalar(a,b,p)>=-tol for a,b in zip(poly,poly[1:]+poly[:1]))


def bbox_hits(points):
    x0,x1,y0,y1=BOUNDS
    return not (max(p[0] for p in points)<=x0 or min(p[0] for p in points)>=x1
                or max(p[1] for p in points)<=y0 or min(p[1] for p in points)>=y1)


def support_masks(scene,dg):
    """Non-road grade never replaces pre-existing paving, markings or curbs."""
    masks=[]
    sources=set()
    for original in scene.objects:
        if original.type!="MESH" or original.hide_get() or original.hide_render:
            continue
        if original.name.startswith(GROUND):
            continue
        obj=original.evaluated_get(dg)
        box=[obj.matrix_world@Vector(v) for v in obj.bound_box]
        if not bbox_hits(box) or min(p.z for p in box)>.17 or max(p.z for p in box)<LOW+.015:
            continue
        mesh=obj.data
        mesh.calc_loop_triangles()
        for triangle in mesh.loop_triangles:
            normal=(obj.matrix_world.to_3x3()@triangle.normal).normalized()
            if normal.z<.70:
                continue
            span=[obj.matrix_world@mesh.vertices[j].co for j in triangle.vertices]
            # Intentionally preserve any existing distinct finish above the
            # survey placeholder, even when it happens to be buried at grade.
            if (max(p.z for p in span)>.15 or min(p.z for p in span)<LOW+.012
                    or not bbox_hits(span)):
                continue
            xy=ccw([tuple(v[:2]) for v in span])
            if area(xy)<=EPS:
                continue
            if difference(list(RECT),xy)[1]:
                masks.append(xy)
                sources.add(original.name)
    asphalt=road_polys(mesh_by_prefix(ROAD_PREFIX))
    for polygon in asphalt:
        if bbox_hits(polygon):
            masks.append(ccw(list(polygon)))
    if not 8<len(masks)<1600:
        raise ValueError("Unexpected original support/road mask count")
    return masks,sources


def grade_regions(scene,dg):
    masks,sources=support_masks(scene,dg)
    pieces=[list(RECT)]
    for mask in masks:
        remainder=[]
        for piece in pieces:
            outside,overlap=difference(piece,mask)
            remainder.extend(outside if overlap else [piece])
        pieces=remainder
        if len(pieces)>420:
            raise ValueError("A small exterior grade bay cannot be safely isolated")
    retained=sum(area(p) for p in pieces)
    if not 3<retained<29:
        raise ValueError(f"Exterior surface proof exceeded its bounded area: {retained}")
    if any(area(difference(p,mask)[1])>2e-6 for p in pieces for mask in masks):
        raise ValueError("Proposed grade would cover protected road or existing support")
    ground_samples=0
    for poly in pieces:
        if area(poly)<1e-5:
            continue
        center=tuple(sum(p[i] for p in poly)/len(poly) for i in (0,1))
        for p in (center,*((a[0]*.6+center[0]*.4,a[1]*.6+center[1]*.4) for a in poly)):
            ok,pt,n,j,obj,_=scene.ray_cast(dg,Vector((*p,GRADE+.17)),Vector((0,0,-1)),distance=.72)
            if (not ok or n.z<.98 or not obj.name.startswith(GROUND) or abs(pt.z-LOW)>.0001):
                raise ValueError(f"Proposed grade is not backed by the legacy survey surface: {obj.name if obj else '-'}")
            ground_samples+=1
    return pieces,{"area":retained,"ground_samples":ground_samples,"mask_count":len(masks),
                   "protected_meshes":len(sources)}


def art_surface(pieces):
    result=Assembly("Static grade bay | paved over old low survey support")
    vertices=[p for poly in pieces for p in poly]
    for poly in pieces:
        result.add([(*p,GRADE) for p in poly], [tuple(range(len(poly)))],"salt limestone edge")
        for a,b in zip(poly,poly[1:]+poly[:1]):
            dx,dy=b[0]-a[0],b[1]-a[1]
            length=hypot(dx,dy)
            if length<1e-5:
                continue
            cuts=[0.,1.]
            for v in vertices:
                f=((v[0]-a[0])*dx+(v[1]-a[1])*dy)/length**2
                if 1e-6<f<1-1e-6 and abs(scalar(a,b,v))<1e-5*length:
                    cuts.append(f)
            cuts=sorted(cuts)
            for i,j in zip(cuts,cuts[1:]):
                if (j-i)*length<1e-5:
                    continue
                t=(i+j)*.5
                outside=(a[0]+t*dx+.0001*dy/length,a[1]+t*dy-.0001*dx/length)
                if any(inside(outside,q) for q in pieces):
                    continue
                u=(a[0]+i*dx,a[1]+i*dy)
                v=(a[0]+j*dx,a[1]+j*dy)
                result.add([(*u,LOW),(*v,LOW),(*v,GRADE),(*u,GRADE)],
                           [(0,1,2,3)],"salt limestone edge")
    return result


def exactly_faces(mesh,member):
    ids=[]
    pts=member.points()
    for corners in FACETS:
        v=[pts[j] for j in corners]
        c=[sum(dim)/4 for dim in zip(*v)]
        match=[]
        for p in mesh.polygons:
            mat=mesh.materials[p.material_index]
            if (mat is None or mat.name!=RAIL_MAT or len(p.vertices)!=4
                    or any(abs(i-j)>4e-5 for i,j in zip(p.center,c))):
                continue
            if near_face([tuple(mesh.vertices[i].co) for i in p.vertices],v):
                match.append(p.index)
        if len(match)!=1:
            raise ValueError(f"The exact old decorative guard is absent: {member.owner}")
        ids.append(match[0])
    return ids


def guard_plan(stub,batch,masks):
    stub_faces=[]; post_faces=[]
    rest=Assembly("Static grade bay | original rail outside the two foreground ends")
    for name,(axis,cut,toward) in RAIL_CUTS.items():
        owner=original_box(name)
        rails=posts=0
        for member in rail_members(owner):
            safe=safe_spans(member,masks)
            if not safe:
                continue
            if member.rail_axis is None:
                lo,hi=member.bounds()[axis]
                if (toward==1 and lo>cut) or (toward==-1 and hi<cut):
                    post_faces.extend(exactly_faces(batch.data,member))
                    posts+=1
            else:
                if len(safe)!=1:
                    raise ValueError("Ambiguous rail survivor")
                piece=safe[0]; a,b=piece.bounds()[axis]
                if not a+.20<cut<b-.20:
                    raise ValueError("Guard end is outside the exact fictional preview bay")
                stub_faces.extend(exactly_faces(stub.data,piece))
                lo,hi=(cut,b) if toward==-1 else (a,cut)
                center=list(piece.center); size=list(piece.size)
                center[axis]=(lo+hi)*.5; size[axis]=hi-lo
                rest.box(tuple(center),tuple(size),RAIL_MAT)
                rails+=1
        if rails!=2 or posts!=1:
            raise ValueError("Expected two decorative bar ends and one matching post per side")
    if len(stub_faces)!=24 or len(post_faces)!=12:
        raise ValueError("Legacy decorative membership mismatch")
    return stub_faces,post_faces,rest


def plan_bay():
    scene=bpy.context.scene
    stub=mesh_by_prefix(STUB)
    side=scene.objects.get("Sidewalk review | retained original paving top")
    if (not stub.get("vice_curb_visual_review") or not side
            or not side.get("vice_sidewalk_overlap_art_review")):
        raise ValueError("The exact visual #44/#47 art fixture is required")
    if scene.objects.get("Foreground grade review | left planted drop"):
        raise ValueError("This independent take must begin from #47, not the rejected earlier treatment")
    batch=mesh_by_prefix(BATCH_PREFIX)
    masks=road_polys(mesh_by_prefix(ROAD_PREFIX))
    pieces,metrics=grade_regions(scene,bpy.context.evaluated_depsgraph_get())
    bars,posts,rest=guard_plan(stub,batch,masks)
    return stub,batch,bars,posts,art_surface(pieces),rest,metrics


def apply_static_grade_bay():
    if bpy.data.collections.get(COLLECTION):
        raise ValueError("Static grade bay is already applied")
    stub,batch,bars,posts,grade,rest,metrics=plan_bay()
    mats={m.name:m for m in bpy.data.materials}
    for material in ("salt limestone edge",RAIL_MAT):
        if material not in mats:
            raise ValueError("Missing original visual materials")
    clipped=copy_without(stub.data,bars); clean=copy_without(batch.data,posts)
    group=bpy.data.collections.new(COLLECTION)
    bpy.context.scene.collection.children.link(group)
    for assembly in (grade,rest):
        assembly.finish(group,mats)["vice_exterior_static_grade_review"]=True
    stub.data=clipped; batch.data=clean
    bpy.context.view_layer.update()
    return group,metrics


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    out=args.output.resolve()
    if out.exists() or out.suffix!=".blend" or not out.parent.is_dir():
        raise ValueError("Use a new local preview file")
    _,metrics=apply_static_grade_bay()
    print(metrics)
    bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True)


if __name__=="__main__":
    main()
