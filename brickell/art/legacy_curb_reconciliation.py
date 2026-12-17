"""Optional visual seam cleanup; all roads and legacy collision boxes stay intact."""

import argparse
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from sys import argv, path as sys_path

import bmesh
import bpy
from mathutils import Matrix, Vector

sys_path.insert(0,str(Path(__file__).resolve().parent))
from geometry import Assembly


GROUP="Review | mapped curb visual seam"
ROAD_PREFIX="Mapped street network"
BATCH_PREFIX="Eighth Street | continuous sidewalk, cycle lane"
FOLIAGE_PREFIX="Coastal planting | silver buttonwood"
RAIL_MAT="transit dark paint"
RAILS=(
    "Transit block far east rail",
    "Transit block rear rail",
    "Transit block south rail",
    "Transit block south tie-in",
    "Transit block north tie-in",
    "Transit block old road south edge",
)
PLANTERS=("Opposite sidewalk planted edge 63.8",
          "Opposite sidewalk planted edge 70.6",
          "Opposite sidewalk planted edge 75.9")
EPS=1e-6
FACETS=((3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7))


@dataclass(frozen=True)
class Member:
    owner: str
    center: tuple
    size: tuple
    rail_axis: int | None = None

    def bounds(self):
        return tuple((p-s*.5,p+s*.5) for p,s in zip(self.center,self.size,strict=True))

    def points(self):
        (a,b),(c,d),(e,f)=self.bounds()
        return ((a,c,e),(b,c,e),(b,d,e),(a,d,e),
                (a,c,f),(b,c,f),(b,d,f),(a,d,f))


def near_face(actual, expected):
    if len(actual)!=len(expected):
        return False
    eps=.000034
    return all(any(all(abs(a-b)<=eps for a,b in zip(p,q,strict=True))
                       for q in actual) for p in expected)


def mesh_by_prefix(prefix):
    found=[o for o in bpy.context.scene.objects if o.type=="MESH" and o.name.startswith(prefix)]
    if len(found)!=1 or found[0].matrix_world!=Matrix.Identity(4):
        raise ValueError(f"Expected the original unmoved scene art for {prefix}")
    return found[0]


def original_box(name):
    o=bpy.context.scene.objects.get(name)
    if (o is None or o.type!="EMPTY" or not o.get("vice_box")
        or not any(c.name=="Collision volumes" for c in o.users_collection)
        or any(abs(v)>.0001 for v in o.rotation_euler) or o.parent is not None):
        raise ValueError(f"Unexpected authoring marker: {name}")
    return Member(name,tuple(o.location),tuple(o.scale))


def rail_members(owner):
    """Same disconnected box construction as the original authored rail, not guessed selection."""
    x,y,z=owner.center
    length=owner.size
    axis=0 if length[0]>length[1] else 1
    for level in (.25,1.04):
        yield Member(owner.owner,(x,y,level),(length[0],length[1],.055),axis)
    steps=max(1,round(length[axis]/2))
    for i in range(steps+1):
        offset=(i/steps-.5)*(length[axis]-.08)
        yield Member(owner.owner,(x+offset*(axis==0),y+offset*(axis==1),z),(.08,.08,1.10))


def area(points):
    return .5*abs(sum(x*v-y*u for (x,y),(u,v) in zip(points,points[1:]+points[:1])))


def half_clip(points, signed):
    if not points:
        return []
    a=points[-1]
    da=signed(a)
    out=[]
    for b in points:
        db=signed(b)
        if (da>=0)!=(db>=0):
            k=da/(da-db)
            out.append((a[0]+k*(b[0]-a[0]),a[1]+k*(b[1]-a[1])))
        if db>=0:
            out.append(b)
        a,da=b,db
    return out


def road_polys(obj):
    result=[]
    for p in obj.data.polygons:
        mat=obj.data.materials[p.material_index]
        if mat is None or mat.name!="asphalt":
            continue
        vertices=tuple(tuple(obj.data.vertices[i].co[:2]) for i in p.vertices)
        if area(vertices)>EPS:
            result.append(vertices)
    if len(result)<40:
        raise ValueError("Mapped asphalt is absent; do not assume a named sidewalk is safe")
    return result


def overlaps(member, roads):
    (x0,x1),(y0,y1),_=member.bounds()
    for r in roads:
        if (max(p[0] for p in r)<=x0 or min(p[0] for p in r)>=x1
            or max(p[1] for p in r)<=y0 or min(p[1] for p in r)>=y1):
            continue
        poly=list(r)
        for d in (lambda q:q[0]-x0,lambda q:x1-q[0],lambda q:q[1]-y0,lambda q:y1-q[1]):
            poly=half_clip(poly,d)
        if area(poly)>EPS:
            yield poly


def safe_spans(member,roads):
    until=list(overlaps(member,roads))
    if not until:
        return (member,)
    if member.rail_axis is None:
        return ()
    axis=member.rail_axis
    lo,hi=member.bounds()[axis]
    spans=sorted((max(lo,min(p[axis] for p in poly)-.003),
                  min(hi,max(p[axis] for p in poly)+.003)) for poly in until)
    at=lo
    keep=[]
    for a,b in (*spans,(hi,hi)):
        if a-at>.041:
            centre=list(member.center)
            size=list(member.size)
            centre[axis]=(at+a)/2
            size[axis]=a-at
            keep.append(Member(member.owner,tuple(centre),tuple(size),axis))
        at=max(at,b)
    return tuple(keep)


def visual_planter(mark):
    x,y,_=mark.center
    expected=mark.bounds()
    found=[]
    for o in bpy.context.scene.objects:
        if o.type!="MESH" or not o.name.startswith("Opposite sidewalk planted edge"):
            continue
        if o.matrix_world!=Matrix.Identity(4):
            raise ValueError("Expected unmoved legacy planter art")
        pts=o.bound_box
        bx=(min(p[0] for p in pts),max(p[0] for p in pts))
        by=(min(p[1] for p in pts),max(p[1] for p in pts))
        if all(abs(a-b)<.025 for a,b in zip((*bx,*by),(*expected[0],*expected[1]),strict=True)):
            found.append(o)
    if len(found)!=1:
        raise ValueError(f"Could not isolate exactly one visual instance for {mark.owner}")
    return found[0]


def foliage_bounds(mark):
    x,y,_=mark.center
    return (x-1.98,x+1.98,y-1.48,y+1.48)


def foliage_in_bounds(point,bounds):
    x,y,z=point
    a,b,c,d=bounds
    return a<x<b and c<y<d and .42<z<1.80


def foliage_partition(obj,marks):
    boxes={m.owner:foliage_bounds(m) for m in marks}
    selected=defaultdict(list)
    for p in obj.data.polygons:
        pts=[obj.data.vertices[i].co for i in p.vertices]
        for name,box in boxes.items():
            inside=[foliage_in_bounds(v,box) for v in pts]
            if not any(inside):
                continue
            if not all(inside):
                raise ValueError("A legacy foliage component crosses a selection boundary")
            selected[name].append(p.index)
    if any(len(selected[name]) != 9765 for name in boxes):
        raise ValueError("Legacy planting is not separable at its original art group boundaries")
    return selected


def build_plan():
    rail_art=mesh_by_prefix(BATCH_PREFIX)
    road=mesh_by_prefix(ROAD_PREFIX)
    foliage=mesh_by_prefix(FOLIAGE_PREFIX)
    masks=road_polys(road)
    marks=[original_box(name) for name in PLANTERS]
    visuals={m.owner:visual_planter(m) for m in marks}
    keep_plants=tuple(m.owner for m in marks if not tuple(overlaps(m,masks)))
    drop_plants=tuple(m.owner for m in marks if m.owner not in keep_plants)
    leaves=foliage_partition(foliage,marks)
    member_faces=[]
    for p in rail_art.data.polygons:
        mat=rail_art.data.materials[p.material_index]
        if mat and mat.name==RAIL_MAT:
            points=tuple(tuple(rail_art.data.vertices[j].co) for j in p.vertices)
            centre=tuple(sum(v[i] for v in points)/len(points) for i in range(3))
            member_faces.append((p.index,centre,points))
    removal=[]
    stubs=[]
    tally=defaultdict(int)
    for name in RAILS:
        for member in rail_members(original_box(name)):
            pieces=safe_spans(member,masks)
            if pieces==(member,):
                continue
            ids=[]
            points=member.points()
            for face in FACETS:
                expected=[points[i] for i in face]
                centre=tuple(sum(v[i] for v in expected)/4 for i in range(3))
                found=[j for j,c,q in member_faces
                       if all(abs(x-y)<.00004 for x,y in zip(c,centre,strict=True))
                       and near_face(q,expected)]
                if len(found)!=1:
                    raise ValueError(f"Could not isolate an exact legacy rail piece: {name}")
                ids.extend(found)
            if len(set(ids))!=6:
                raise ValueError("Non-box visual rail selection")
            tally[name]+=1
            removal.extend(ids)
            stubs.extend(pieces)
    if len(set(removal))!=len(removal):
        raise ValueError("Two legacy rail pieces share their visual selection")
    if any(tuple(overlaps(piece,masks)) for piece in stubs):
        raise ValueError("A retained visual rail piece would still be on asphalt")
    if not removal or not drop_plants:
        raise ValueError("Expected a narrowly identified curb seam, not a no-op edit")
    return rail_art,foliage,visuals,keep_plants,drop_plants,leaves,tally,removal,stubs


def copy_without(mesh,indices):
    new=mesh.copy()
    bm=bmesh.new()
    try:
        bm.from_mesh(new)
        bm.faces.ensure_lookup_table()
        chosen=[bm.faces[i] for i in indices]
        bmesh.ops.delete(bm,geom=chosen,context="FACES")
        bm.to_mesh(new)
        new.update()
        return new
    except Exception:
        bpy.data.meshes.remove(new)
        raise
    finally:
        bm.free()


def apply_visual_seam():
    if bpy.data.collections.get(GROUP):
        raise ValueError("Visual curb seam review is already applied")
    batch,foliage,visuals,keep,drop,leaves,rails,remove,stubs=build_plan()
    clipped=copy_without(batch.data,remove)
    plants=copy_without(foliage.data,[i for name in drop for i in leaves[name]])
    group=bpy.data.collections.new(GROUP)
    bpy.context.scene.collection.children.link(group)
    if stubs:
        art=Assembly("Curb seam review | retained visual rail stubs")
        for member in stubs:
            art.box(member.center,member.size,RAIL_MAT)
        obj=art.finish(group,{RAIL_MAT:bpy.data.materials[RAIL_MAT]})
        obj["vice_curb_visual_review"]=True
    batch.data=clipped
    foliage.data=plants
    for name in drop:
        o=visuals[name]
        o.hide_render=True
        o.hide_set(True)
    bpy.context.view_layer.update()
    return {"legacy_overlap_collision_families":tuple((*rails,*drop)),
            "legacy_collision_objects_changed":0,"removed_rail_faces":len(remove),
            "retained_stub_count":len(stubs),"rail_members_by_owner":dict(rails),
            "planters_visually_hidden":drop,"preserved_legacy_planters":keep}


def new_output(path,suffix,p):
    if path:
        path=path.resolve()
        if path.exists() or path.suffix!=suffix or not path.parent.is_dir():
            p.error(f"Use a new {suffix} in an existing directory")
    return path


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--apply",action="store_true")
    p.add_argument("--save-preview",type=Path)
    p.add_argument("--capture",type=Path)
    args=p.parse_args(argv[argv.index("--")+1:] if "--" in argv else [])
    save=new_output(args.save_preview,".blend",p)
    capture=new_output(args.capture,".png",p)
    if not(capture or (args.apply and save)) or (save and not args.apply):
        p.error("Use --capture or --apply with --save-preview")
    if args.apply:
        print(apply_visual_seam())
    if save:
        bpy.ops.wm.save_as_mainfile(filepath=str(save),compress=True)
    if capture:
        import street_density_review as previous
        previous.capture(capture,"eye","shaded")


if __name__=="__main__":
    main()
