"""Optional art-only two-sided treatment of the fixed foreground grade transition."""

import argparse
from math import cos, sin, tau
from pathlib import Path
from random import Random
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
from geometry import Assembly
from legacy_curb_reconciliation import (
    BATCH_PREFIX, FACETS, Member, RAIL_MAT, ROAD_PREFIX, area, copy_without,
    mesh_by_prefix, near_face, original_box, overlaps, rail_members, road_polys, safe_spans,
)

COLLECTION="Review | two-sided foreground grade"
LEFT="Transit block far east rail"
RIGHT="Transit block south rail"
STUB="Curb seam review | retained visual rail stubs"
RIGHT_CUT=68.32


def top_hit(dg,x,y):
    origin=Vector((x,y,.159))
    ok,pt,n,j,ob,_=bpy.context.scene.ray_cast(dg,origin,Vector((0,0,-1)),distance=.75)
    if not ok or n.z<.98 or j<0:
        raise ValueError("A decorative edge lacks horizontal visual support")
    mesh=ob.evaluated_get(dg).data
    return pt.z,mesh.materials[mesh.polygons[j].material_index].name


def get_faces(mesh,piece):
    faces=[]
    points=piece.points()
    for corners in FACETS:
        expected=[points[i] for i in corners]
        center=tuple(sum(v)/4 for v in zip(*expected))
        found=[]
        for p in mesh.polygons:
            mat=mesh.materials[p.material_index]
            if (mat is None or mat.name!=RAIL_MAT or len(p.vertices)!=4
                    or any(abs(a-b)>4e-5 for a,b in zip(p.center,center))):
                continue
            if near_face([tuple(mesh.vertices[i].co) for i in p.vertices],expected):
                found.append(p.index)
        if len(found)!=1:
            raise ValueError(f"Could not identify exact decorative metal at {piece.owner}")
        faces.append(found[0])
    return faces


def bounds_for(art):
    lo=[min(p[i] for p in art.vertices) for i in range(3)]
    hi=[max(p[i] for p in art.vertices) for i in range(3)]
    return lo,hi


def supported(dg,art,expected_z,material,asphalt):
    lo,hi=bounds_for(art)
    dims=tuple(b-a for a,b in zip(lo,hi))
    subject=Member(art.name,tuple((a+b)*.5 for a,b in zip(lo,hi)),dims)
    if tuple(overlaps(subject,asphalt)):
        raise ValueError(f"Decorative art must not project over asphalt: {art.name}")
    for i in range(11):
        for j in range(13):
            z,matched=top_hit(dg,lo[0]+i/10*dims[0],lo[1]+j/12*dims[1])
            if abs(z-expected_z)>.008 or matched!=material:
                raise ValueError(f"Unverified support around {art.name}")


def bed(art, outline, grade, rise, centers, seed):
    # Local authored garden art, not a reconstruction of access or street plans.
    base=[(x,y,grade) for x,y in outline]
    top=[(x,y,grade+rise) for x,y in outline]
    for i in range(len(outline)):
        j=(i+1)%len(outline)
        art.add([base[i],base[j],top[j],top[i]],[(0,1,2,3)],"salt limestone edge")
    cx=sum(x for x,y in outline)/len(outline)
    cy=sum(y for x,y in outline)/len(outline)
    rim=[(x*.91+cx*.09,y*.88+cy*.12,grade+rise-.006) for x,y in outline]
    for i in range(len(outline)):
        j=(i+1)%len(outline)
        art.add([top[i],top[j],rim[j],rim[i]],[(0,1,2,3)],"salt limestone edge")
    if area(outline)<.01:
        raise ValueError("Degenerate decorative garden edge")
    art.add(rim,[(0,i,i+1) for i in range(1,len(rim)-1)],"edge soil")
    rng=Random(seed)
    for x,y,height,width in centers:
        theta=rng.uniform(0,tau)
        for k in range(11):
            phi=theta+k*tau/11+rng.uniform(-.2,.2)
            span=width*rng.uniform(.58,1.05)
            tall=height*rng.uniform(.56,1.05)
            w=span*rng.uniform(.10,.19)
            u,v=cos(phi),sin(phi)
            p=(x,y,grade+rise-.012)
            tip=(x+u*span,y+v*span,p[2]+tall*.76)
            fold=(x+u*span*.59,y+v*span*.59,p[2]+tall)
            a=(fold[0]-v*w,fold[1]+u*w,fold[2]-.012)
            b=(fold[0]+v*w,fold[1]-u*w,fold[2]-.014)
            art.add([p,a,fold,b,tip],[(0,1,2),(0,2,3),(1,4,2),(2,4,3)],
                    ("edge shaded green","edge canopy green","edge new green")[k%3])


def plan_foreground_edge():
    street=mesh_by_prefix(ROAD_PREFIX)
    batch=mesh_by_prefix(BATCH_PREFIX)
    stub=mesh_by_prefix(STUB)
    protected=bpy.data.objects.get("Sidewalk review | retained original paving top")
    if (not stub.get("vice_curb_visual_review") or not protected
            or not protected.get("vice_sidewalk_overlap_art_review")):
        raise ValueError("Requires the exact visually reconciled foreground scene")
    dg=bpy.context.evaluated_depsgraph_get()
    masks=road_polys(street)
    old_asphalt=[]
    for p in batch.data.polygons:
        m=batch.data.materials[p.material_index]
        if m and m.name=="asphalt" and p.normal.z>.9:
            old_asphalt.append(tuple(tuple(batch.data.vertices[i].co[:2]) for i in p.vertices))
    if not old_asphalt:
        raise ValueError("The original fictional pavement layer is absent")
    marker=original_box(RIGHT)
    right_bars=[]
    post_drop=[]
    for part in rail_members(marker):
        keep=safe_spans(part,masks)
        if part.rail_axis is not None:
            if len(keep)!=1:
                raise ValueError("Unexpected right rail shape")
            piece=keep[0]
            (lo,hi),_,_=piece.bounds()
            if not (lo+1<RIGHT_CUT<hi-.5 and abs(hi-70.5735)<.002):
                raise ValueError("Right guard does not own the audited decorative endpoint")
            centre=(RIGHT_CUT+lo)*.5
            right_bars.append((get_faces(stub.data,piece),
                Member(RIGHT,(centre,*piece.center[1:]),(RIGHT_CUT-lo,*piece.size[1:]),0)))
        elif keep and part.bounds()[0][0]>=RIGHT_CUT:
            post_drop.extend(get_faces(batch.data,part))
    if len(right_bars)!=2 or len(post_drop)!=6:
        raise ValueError("Expected just two right terminal bars and one post")
    for i in range(19):
        x=RIGHT_CUT+i/18*(70.5735-RIGHT_CUT)
        a,ma=top_hit(dg,x,marker.center[1]-.44); b,mb=top_hit(dg,x,marker.center[1]+.44)
        if (ma,mb)!=("salt limestone edge","transit concrete") or not .035<abs(a-b)<.045:
            raise ValueError("Do not shorten rails where the real model has a grade break")
    left=original_box(LEFT)
    near=left.center[0]
    heights=[top_hit(dg,near+u,-23.05)[0] for u in (.45,1.02)]
    if abs(heights[0]-heights[1])<.35:
        raise ValueError("Left legacy grade break should remain protected by its original guard")
    left_art=Assembly("Foreground grade review | left planted drop")
    bed(left_art,((78.96,-23.64),(80.56,-23.64),(81.35,-23.31),(81.34,-21.91),
                  (80.22,-21.87),(79.01,-21.93)),-.371,.35,
        ((79.39,-23.17,.59,.36),(80.13,-23.2,.47,.31),(80.77,-22.54,.51,.37),
         (79.57,-22.42,.69,.45),(80.24,-22.21,.34,.25)),61)
    right_art=Assembly("Foreground grade review | right low curb pocket")
    bed(right_art,((68.43,-26.81),(69.45,-26.84),(69.71,-26.60),(69.64,-25.91),
                   (68.82,-25.87),(68.43,-26.14)),-.041,.125,
        ((68.8,-26.47,.37,.28),(69.22,-26.44,.44,.35),(69.41,-26.20,.29,.21)),83)
    for art,z,mat in ((left_art,-.37,"survey ground"),(right_art,-.04,"salt limestone edge")):
        supported(dg,art,z,mat,[*masks,*old_asphalt])
    end=Assembly("Foreground grade review | shortened right rail away from camera")
    for _,item in right_bars:
        end.box(item.center,item.size,RAIL_MAT)
    return stub,batch,[i for old,_ in right_bars for i in old],post_drop,(left_art,right_art,end)


def apply_foreground_edge():
    if bpy.data.collections.get(COLLECTION):
        raise ValueError("Foreground grade review is already applied")
    stub,batch,remove_bars,remove_post,art=plan_foreground_edge()
    cover=copy_without(stub.data,remove_bars)
    skin=copy_without(batch.data,remove_post)
    group=bpy.data.collections.new(COLLECTION)
    bpy.context.scene.collection.children.link(group)
    mats={m.name:m for m in bpy.data.materials}
    for visual in art:
        visual.finish(group,mats)["vice_foreground_grade_review"]=True
    stub.data=cover
    batch.data=skin
    bpy.context.view_layer.update()
    return group


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    path=args.output.resolve()
    if path.exists() or path.suffix!=".blend":
        raise ValueError("Use a fresh scratch .blend output")
    result=apply_foreground_edge()
    print(f"Foreground review adds {len(result.objects)} authored art meshes, collision untouched")
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)


if __name__=="__main__":
    main()
