"""Opt-in visual subtraction of a legacy sidewalk top and lip over mapped asphalt."""

import argparse
from math import dist, hypot
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Matrix

COLLECTION = "Review | isolated sidewalk surface clip"
ART = "Sidewalk review | retained original paving top"
MARKER = "Transit block south sidewalk"
BATCH = "Eighth Street | continuous sidewalk, cycle lane"
ROAD = "Mapped street network |"
EPS = 1e-7


def area(poly):
    return .5*sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(poly, poly[1:]+poly[:1]))


def make_clean(poly):
    # Consecutive duplicates can happen when a subject vertex lies on the cutter.
    out = []
    for p in poly:
        if not out or hypot(out[-1][0]-p[0],out[-1][1]-p[1]) > EPS:
            out.append(p)
    if len(out)>1 and hypot(out[0][0]-out[-1][0],out[0][1]-out[-1][1])<=EPS:
        out.pop()
    return out if len(out)>=3 and area(out)>EPS else []


def half(poly, measure):
    if not poly:
        return []
    result = []
    a = poly[-1]
    da = measure(a)
    for b in poly:
        db = measure(b)
        if (da >= 0) != (db >= 0):
            t = da/(da-db)
            result.append(tuple(u+t*(v-u) for u,v in zip(a,b,strict=True)))
        if db>=0:
            result.append(b)
        a,da = b,db
    return make_clean(result)


def split(poly, obstacle):
    """Difference of one convex UV-bearing face and one convex XY obstacle."""
    keep = []
    for a,b in zip(obstacle,obstacle[1:]+obstacle[:1]):
        measure = lambda p: (b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0])
        safe = half(poly, lambda p: -measure(p))
        if safe:
            keep.append(safe)
        poly = half(poly, measure)
        if not poly:
            break
    return keep,poly


def picks(prefix):
    found = [x for x in bpy.context.scene.objects if x.type=="MESH" and x.name.startswith(prefix)]
    if len(found)!=1 or found[0].matrix_world!=Matrix.Identity(4):
        raise ValueError(f"Expected unchanged authoring mesh {prefix}")
    return found[0]


def arch_bounds():
    marker = bpy.context.scene.objects.get(MARKER)
    if (marker is None or marker.type!="EMPTY" or not marker.get("vice_box") or marker.parent
            or not any(c.name=="Collision volumes" for c in marker.users_collection)
            or any(abs(v)>EPS for v in marker.rotation_euler)):
        raise ValueError("The original protected sidewalk box is required for visual ownership")
    expectation = (47.8, 3.5, .54)
    if any(abs(v-u)>1e-5 for v,u in zip(marker.scale,expectation,strict=True)):
        raise ValueError("Protected original sidewalk extent has changed")
    lo = tuple(v-n*.5 for v,n in zip(marker.location,marker.scale,strict=True))
    hi = tuple(v+n*.5 for v,n in zip(marker.location,marker.scale,strict=True))
    return lo,hi


def road_surfaces(paving):
    lo,hi = arch_bounds()
    occupancy = []
    for face in paving.data.polygons:
        mat = paving.data.materials[face.material_index]
        if not mat or mat.name!="asphalt":
            continue
        points=[paving.data.vertices[i].co for i in face.vertices]
        if any(max(v[a] for v in points)<=lo[a] or min(v[a] for v in points)>=hi[a]
               for a in (0,1)):
            continue
        if (len(points)!=4 or face.normal.z<.999
                or not .055<hi[2]-max(v.z for v in points)<.08):
            raise ValueError("Unexpected mapped asphalt elevation/shape at the isolated visual overlap")
        xy=[tuple(p[:2]) for p in points]
        if area(xy)<=EPS:
            raise ValueError("Mapped asphalt projection must wind upward")
        # Equivalent scene meshes need not store polygons in the same order.
        occupancy.append((xy,min(v.z for v in points)))
    return sorted(occupancy, key=lambda row: sorted(row[0]))


def plan_surface_clip():
    source,paving = picks(BATCH),picks(ROAD)
    mesh = source.data
    lo,hi = arch_bounds()
    target = []
    wanted = [(lo[0],lo[1]),(hi[0],lo[1]),(hi[0],hi[1]),(lo[0],hi[1])]
    for face in mesh.polygons:
        mat = mesh.materials[face.material_index]
        if not mat or mat.name!="transit concrete" or len(face.vertices)!=4 or face.normal.z<.999:
            continue
        vertices=[mesh.vertices[i].co for i in face.vertices]
        if (all(abs(v.z-hi[2])<2e-5 for v in vertices)
            and all(any(hypot(v.x-x,v.y-y)<2e-5 for v in vertices) for x,y in wanted)):
            target.append(face)
    if len(target)!=1 or len(mesh.uv_layers)!=1 or not mesh.uv_layers.active:
        raise ValueError("Could not isolate one exact original sidewalk top with its existing UV")
    face = target[0]
    uv = mesh.uv_layers.active
    seed = [(*mesh.vertices[mesh.loops[i].vertex_index].co[:2], *uv.data[i].uv)
            for i in face.loop_indices]
    masks = [xy for xy,z in road_surfaces(paving)]
    kept = [seed]
    removed = []
    for mask in masks:
        parts = []
        for piece in kept:
            remnant,under = split(piece,mask)
            if under:
                parts.extend(remnant)
                removed.append(under)
            else:
                parts.append(piece)
        kept = parts
    whole = area(seed)
    trimmed = sum(area(poly) for poly in removed)
    retained = sum(area(poly) for poly in kept)
    if (abs(whole-retained-trimmed)>1e-5 or not .08<trimmed/whole<.1
            or any(area(split(poly,mask)[1])>1e-5 for poly in kept for mask in masks)):
        raise ValueError("Could not prove asphalt-only trim or preserve more than 90% of the original top")
    return source,face,hi[2],seed,masks,kept,removed


def interval_inside(a,b,mask):
    lower,upper=0.,1.
    for p,q in zip(mask,mask[1:]+mask[:1]):
        def signed(v):
            return (q[0]-p[0])*(v[1]-p[1])-(q[1]-p[1])*(v[0]-p[0])
        x,y=signed(a),signed(b)
        if max(x,y)<0:
            return None
        if (x<0)!=(y<0):
            t=x/(x-y)
            if x<0:
                lower=max(lower,t)
            else:
                upper=min(upper,t)
    return (lower,upper) if upper-lower>EPS else None


def plan_side_clips(source):
    """Only the portions of the same slab's vertical faces above mapped asphalt."""
    lo,hi=arch_bounds()
    footprint=[(lo[0],lo[1]),(hi[0],lo[1]),(hi[0],hi[1]),(lo[0],hi[1])]
    mesh=source.data
    uv=mesh.uv_layers.active
    road=road_surfaces(picks(ROAD))
    clipped=[]
    for a,b in zip(footprint,footprint[1:]+footprint[:1]):
        coverage=[(*span,z) for xy,z in road if (span:=interval_inside(a,b,xy))]
        if not coverage:
            continue
        corners=[(*p,h) for p in (a,b) for h in (lo[2],hi[2])]
        found=[]
        for f in mesh.polygons:
            if (len(f.vertices)!=4 or abs(f.normal.z)>EPS
                    or mesh.materials[f.material_index].name!="transit concrete"):
                continue
            points=[tuple(mesh.vertices[i].co) for i in f.vertices]
            if all(any(dist(p,q)<2e-5 for q in points) for p in corners):
                found.append(f)
        if len(found)!=1:
            raise ValueError("Could not isolate the same authored slab side")
        face=found[0]
        length=dist(a,b)
        dx,dy=b[0]-a[0],b[1]-a[1]
        payload=[]
        for i in face.loop_indices:
            x,y,z=mesh.vertices[mesh.loops[i].vertex_index].co
            t=((x-a[0])*dx+(y-a[1])*dy)/length**2
            payload.append((t,z,*uv.data[i].uv))
        flipped=area(payload)<0
        if flipped:
            payload.reverse()
        parts=[]
        removed=[]
        cuts=sorted({0.,1.,*(p for x,y,z in coverage for p in (x,y))})

        def to_world(poly):
            if flipped:
                poly=list(reversed(poly))
            return [(a[0]+t*dx,a[1]+t*dy,z,u,v) for t,z,u,v in poly]

        for x,y in zip(cuts,cuts[1:]):
            raw=half(half(payload,lambda p:p[0]-x),lambda p:y-p[0])
            mid=(x+y)*.5
            street=[z for a0,b0,z in coverage if a0<mid<b0]
            if not street:
                if raw:
                    parts.append(raw)
                continue
            height=max(street)
            keep=half(raw,lambda p:height-p[1])
            lop=half(raw,lambda p:p[1]-height)
            if keep:
                parts.append(keep)
            if lop:
                removed.append(lop)
        delta=sum(area(p) for p in removed)*length
        remaining=sum(area(p) for p in parts)*length
        if abs(delta+remaining-area(payload)*length)>1e-5 or delta<=EPS:
            raise ValueError("Sidewalk lip clipping failed to conserve the original side")
        clipped.append((face, [to_world(poly) for poly in parts],delta,remaining))
    if len(clipped)!=2 or not .69<sum(row[2] for row in clipped)<.73:
        raise ValueError("Unexpected same-owner lip coverage")
    return clipped


def apply_surface_clip():
    if bpy.data.collections.get(COLLECTION) or bpy.data.objects.get(ART):
        raise ValueError("The isolated sidewalk appearance clip is already applied")
    source,face,grade,seed,masks,parts,removed = plan_surface_clip()
    sides=plan_side_clips(source)
    indices=[face.index,*(old.index for old,*_ in sides)]
    kept = source.data.copy()
    bm = bmesh.new()
    try:
        bm.from_mesh(kept)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm,geom=[bm.faces[i] for i in indices],context="FACES")
        bm.to_mesh(kept)
    finally:
        bm.free()
    kept.update()
    vertices = []
    faces = []
    pieces=[[(x,y,grade,u,v) for x,y,u,v in part] for part in parts]
    pieces.extend(poly for _,fragments,_,_ in sides for poly in fragments)
    for piece in pieces:
        start = len(vertices)
        vertices.extend(piece)
        faces.append(tuple(range(start,len(vertices))))
    surface = bpy.data.meshes.new(ART)
    surface.from_pydata([row[:3] for row in vertices],[],faces)
    surface.materials.append(source.data.materials[face.material_index])
    uv = surface.uv_layers.new(name=source.data.uv_layers.active.name)
    for loop in surface.loops:
        uv.data[loop.index].uv = vertices[loop.vertex_index][3:]
    surface.update()
    group = bpy.data.collections.new(COLLECTION)
    bpy.context.scene.collection.children.link(group)
    obj = bpy.data.objects.new(ART,surface)
    group.objects.link(obj)
    obj["vice_sidewalk_overlap_art_review"]=True
    obj.modifiers.new("Triangulated interchange","TRIANGULATE")
    source.data = kept
    bpy.context.view_layer.update()
    return obj, {"original_m2":area(seed), "retained_m2":sum(area(p) for p in parts),
                 "removed_asphalt_overlap_m2":sum(area(p) for p in removed),
                 "removed_above_asphalt_same_owner_side_m2":sum(row[2] for row in sides),
                 "retained_same_owner_side_m2":sum(row[3] for row in sides),
                 "collision_markers_changed":0}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    args = p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    path = args.output.resolve()
    if path.exists() or not path.parent.is_dir() or path.suffix!=".blend":
        raise ValueError("Use a new isolated .blend output")
    _,proof = apply_surface_clip()
    print(proof)
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)


if __name__=="__main__":
    main()
