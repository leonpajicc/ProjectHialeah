"""Continuous exterior contours over the existing paired-facade art variant."""

from argparse import ArgumentParser
from dataclasses import dataclass
import json
from math import hypot, isfinite
from pathlib import Path
import sys

COLLECTION = "Review | paired continuous tower profiles"
TRIANGLE_LIMIT = 54_000
PODIUM = "SLS Lux podium"


@dataclass(frozen=True)
class Family:
    floors: int
    existing_preview_rise: float
    corner: float
    crown_inset: float
    crown_start: float
    sweep_x: float
    sweep_y: float
    lip: float
    white: str


# These are three stylized treatments inside the already-authored scene. The
# count and preview height match the previous review, not an as-built survey.
FAMILIES = {
    "SLS Lux": Family(51,0,3.48,.132,.864,.024,-.016,1.28,"porcelain"),
    "Brickell Heights east": Family(43,5.6,4.44,.101,.881,-.010,.018,1.43,"ivory"),
    "Brickell Heights west": Family(41,0,3.42,.075,.912,.018,.013,1.34,"ivory"),
}


def unit(v):
    n=hypot(*v)
    if n < 1e-7:
        raise ValueError("Collapsed exterior profile edge")
    return tuple(x/n for x in v)


def outline(part):
    if len(part.get("rings",()))!=1:
        raise ValueError("Expected a complete simple tower plan")
    ring=tuple(tuple(p) for p in part["rings"][0])
    if len(ring)<6 or not all(isfinite(x) for p in ring for x in p):
        raise ValueError("Invalid mapped plan ring")
    twice_area=sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(ring,ring[1:]+ring[:1]))
    if abs(twice_area)<2:
        raise ValueError("Missing mapped plan area")
    return ring if twice_area>0 else ring[::-1]


def blend(a,b,t):
    return tuple(v+(w-v)*t for v,w in zip(a,b,strict=True))


def curved_loop(ring,radius,corner_radii=None):
    result=[]
    for i,p in enumerate(ring):
        prev,nxt=ring[i-1],ring[(i+1)%len(ring)]
        left=hypot(p[0]-prev[0],p[1]-prev[1])
        right=hypot(p[0]-nxt[0],p[1]-nxt[1])
        strength=radius if corner_radii is None else corner_radii[i]
        if strength==0:
            result.append(p)
            continue
        a=blend(p,prev,min(strength/left,.42))
        b=blend(p,nxt,min(strength/right,.42))
        result.extend((a,blend(blend(a,p,.5),blend(p,b,.5),.5),b))
    return tuple(result)


def smooth(v):
    t=min(max(v,0),1)
    return t*t*(3-2*t)


def contour(ring,family,level):
    if level<0 or level>1:
        raise ValueError("Level outside existing preview extent")
    cx=sum(x for x,y in ring)/len(ring)
    cy=sum(y for x,y in ring)/len(ring)
    q=smooth((level-family.crown_start)/(1-family.crown_start))
    profile=curved_loop(ring,family.corner*(1+.36*q))
    return tuple((cx+(x-cx)*(1-family.crown_inset*q)+
                  family.sweep_x*q*abs(x-cx),
                  cy+(y-cy)*(1-family.crown_inset*q)+
                  family.sweep_y*q*abs(y-cy))
                 for x,y in profile)


def raised_loop(ring,z,outer):
    result=[]
    for i,p in enumerate(ring):
        a,b=ring[i-1],ring[(i+1)%len(ring)]
        nx,ny=unit((p[1]-a[1],a[0]-p[0]))
        mx,my=unit((b[1]-p[1],p[0]-b[0]))
        u,v=unit((nx+mx,ny+my))
        k=outer/max(.77,nx*u+ny*v)
        result.append((p[0]+k*u,p[1]+k*v,z))
    return tuple(result)


def band(art, sections, names):
    for a,b,name in zip(sections,sections[1:],names):
        for i in range(len(a)):
            j=(i+1)%len(a)
            art.quad((a[i],a[j],b[j],b[i]),"Paired facade / "+name)


def tower(art,part,family):
    ring=outline(part)
    base,roof=part["base"],part["roof"]+family.existing_preview_rise
    high=roof-base
    if high<130 or high>180:
        raise ValueError("Different tower preview extent; recheck profile treatment")
    pitch=high/family.floors

    # Continuous original loft behind the narrower slab caps, with no room
    # geometry. The outline change follows separate crown schedules upward.
    steps=(0,.23,.48,.70,family.crown_start,
           family.crown_start+(1-family.crown_start)*.27,
           family.crown_start+(1-family.crown_start)*.55,
           family.crown_start+(1-family.crown_start)*.78,1)
    core=[raised_loop(contour(ring,family,t),base+(high-.27)*t,.014) for t in steps]
    band(art,core,["smoked-blue"]*(len(core)-1))
    for i in range(family.floors):
        t=i/family.floors
        z=base+t*high+.13
        shape=contour(ring,family,t)
        crown=smooth((t-family.crown_start)/(1-family.crown_start))
        # Different band widths maintain separate tower profiles without
        # changing aggregate slab count or adding individual rail posts.
        stagger=(.0,.035,-.043,.01,.0)[(i+int(family.lip*100))%5]
        lip=family.lip*(1-.225*crown)+stagger
        brow=.22 if family.white=="porcelain" else .24
        cross=(raised_loop(shape,z,.082),
               raised_loop(shape,z+.072,lip),
               raised_loop(shape,z+brow,lip),
               raised_loop(shape,z+brow+.57,lip-.17))
        band(art,cross,("soffit",family.white,"rail-blue"))
    # Keep the roof at exactly the previous stage's authored highest point.
    cap=contour(ring,family,1)
    crown=(raised_loop(cap,roof-.47,.017),
           raised_loop(cap,roof-.30,family.lip*.68),
           raised_loop(cap,roof-.110,family.lip*.68),
           raised_loop(cap,roof,.43))
    band(art,crown,("soffit",family.white,"slate"))
    art.add(crown[-1],[tuple(range(len(crown[-1])))],"Paired facade / slate")
    return art


def lux_metal_return(art, part):
    ring=outline(part)
    cx=sum(x for x,y in ring)/len(ring)
    cy=sum(y for x,y in ring)/len(ring)
    # Only the existing broad near-side LUX corner. Independently composed
    # colored slats and previously cut display shells are not remade.
    local=tuple(.81 if x < cx-13 and y > cy+24 else 0 for x,y in ring)
    if not 2 <= sum(v>0 for v in local) <= 5:
        raise ValueError("Expected one recognized curved podium corner")
    profile=curved_loop(ring,.81,local)
    roof=part["roof"]
    levels=(raised_loop(profile,roof-.365,.012),
            raised_loop(profile,roof-.226,.206),
            raised_loop(profile,roof-.058,.206),
            raised_loop(profile,roof-.004,.041))
    band(art,levels,("silver","silver","slate"))
    return art


def apply_paired_tower_profiles(plan):
    import bmesh
    import bpy
    here=Path(__file__).resolve().parent
    if str(here) not in sys.path:
        sys.path.insert(0,str(here))
    from geometry import Assembly

    if bpy.data.collections.get(COLLECTION):
        raise ValueError("Paired tower profiles are already staged")
    stage=bpy.data.collections.get("BCC | Paired exterior facade review")
    if stage is None:
        raise ValueError("Stage the paired exterior facades review first")
    targets={p["name"]:p for p in plan.get("parts",()) if p["name"] in (set(FAMILIES)|{PODIUM})}
    if set(targets)!=set(FAMILIES)|{PODIUM}:
        raise ValueError("Missing paired facade plans")
    materials={m.name:m for m in bpy.data.materials if m.name.startswith("Paired facade / ")}
    jobs=[]
    for name,family in FAMILIES.items():
        old=[o for o in stage.objects if
             o.name.startswith("Paired exterior | "+name+" | Continuous rounded")]
        if len(old)!=1 or old[0].hide_render or old[0].get("vice_box"):
            raise ValueError(f"Expected exactly one visible facade-only tower mesh: {name}")
        batch=tower(Assembly("Paired profiles | "+name),targets[name],family)
        jobs.append((old[0],batch,name))
    cap_owners=[o for o in stage.objects if
                o.name.startswith("Paired exterior | SLS Lux podium | Charcoal podium")]
    if len(cap_owners)!=1 or cap_owners[0].data.users!=1 or cap_owners[0].get("vice_box"):
        raise ValueError("Missing original SLS silver upper-cap render skin")
    cap=cap_owners[0]
    top=targets[PODIUM]["roof"]
    cap_ids=[poly.index for poly in cap.data.polygons if
        cap.data.materials[poly.material_index].name=="Paired facade / silver" and
        min(cap.data.vertices[i].co.z for i in poly.vertices)>top-.4]
    if len(cap_ids)!=2*len(outline(targets[PODIUM])):
        raise ValueError("Unexpected metallic cap polygon cardinality")
    trim=lux_metal_return(Assembly("Paired profiles | SLS Lux silver corner return"),targets[PODIUM])
    triangles=sum(len(f)-2 for art in [t[1] for t in jobs]+[trim] for f in art.faces)
    if triangles>TRIANGLE_LIMIT:
        raise ValueError("Exceeded opt-in profile triangle budget")
    # All new slots come from exact already-reviewed paired materials.
    required={n for art in [t[1] for t in jobs]+[trim] for n in art.surfaces}
    if not required <= set(materials):
        raise ValueError("The matched paired art material kit is missing")
    group=bpy.data.collections.new(COLLECTION)
    bpy.context.scene.collection.children.link(group)
    for old,batch,name in jobs:
        new=batch.finish(group,materials)
        new["vice_paired_profile_review"]=name
        old.hide_render=True
        old.hide_set(True)
    new_trim=trim.finish(group,materials)
    new_trim["vice_paired_profile_review"]="silver cap return"
    copied=cap.data.copy()
    bm=bmesh.new()
    bm.from_mesh(copied)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm,geom=[bm.faces[i] for i in cap_ids],context="FACES_ONLY")
    bm.to_mesh(copied)
    bm.free()
    cap.data=copied
    return group,tuple(o.name for o,_,_ in jobs),cap.name,tuple(cap_ids)


def main():
    import bpy

    parser=ArgumentParser(description=__doc__)
    parser.add_argument("--plan",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    output=args.output.resolve()
    if output.suffix!=".blend" or output.exists() or not output.parent.is_dir():
        parser.error("Use a new .blend in an existing directory")
    group,old,cap,trim=apply_paired_tower_profiles(json.loads(args.plan.read_text()))
    bpy.ops.wm.save_as_mainfile(filepath=str(output))
    print({"new":len(group.objects),"hidden":old,"cap":cap,"retired_cap_faces":len(trim)})


if __name__=="__main__":
    main()
