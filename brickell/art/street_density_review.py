"""Stage a coordinated frontage and planting layer on the paired visual block."""

import argparse
from dataclasses import dataclass
import json
from math import cos, dist, pi, sin
from pathlib import Path
from random import Random
from sys import argv, path as sys_path

import bmesh
import bpy
from mathutils import Matrix, Vector

sys_path.insert(0,str(Path(__file__).resolve().parent))
from geometry import Assembly


GROUP = "Review | paired sidewalk density"
SHELL_PREFIX = "Paired exterior | SLS Lux podium | Charcoal podium"
STRIPE_FRAGMENT = "Independently composed color"
CUT_BOUNDS = (-.37,3.97)
VIEWS = {
    "anchor": ((76., -12., 4.8), (79., -115., 32.), 21.5),
    "eye": ((75.1,-17.8,1.72), (79.1,-88.,10.7), 20.6),
    "reverse": ((76.2,8.,1.65), (76.8,72.,24.), 17.75),
}
MATERIALS = {
    "street limestone": ((.59,.553,.478),.56,.04),
    "street shell stone": ((.53,.484,.395),.66,0.),
    "street ash satin": ((.52,.539,.522),.39,.39),
    "street bronze": ((.075,.061,.047),.50,.30),
    "street dark stone": ((.13,.145,.108),.68,.04),
    "street warm oak": ((.315,.163,.08),.56,0.),
    "street display backing": ((.31,.22,.132),.62,0.),
    "street soft shop pane": ((.62,.729,.732),.128,.016),
    "street earth": ((.079,.052,.027),.96,0.),
    "street deep leaf": ((.048,.176,.083),.57,0.),
    "street mid leaf": ((.08,.264,.108),.51,0.),
    "street new leaf": ((.18,.34,.101),.49,0.),
    "street fern tips": ((.15,.242,.067),.53,0.),
}


@dataclass(frozen=True)
class Bed:
    name: str
    sides: str
    outline: tuple
    centres: tuple
    trees: tuple
    height: float
    stone: str
    seat: tuple | None = None


# These are artist-local apron shapes, not a surveyed landscape or a pedestrian plan.
BEDS = (
    Bed("near canopy group","right",
        ((63.82,-29.38),(65.14,-27.48),(67.72,-28.22),(69.06,-30.45),
         (67.97,-33.19),(64.19,-33.53)),
        ((65.2,-29.4),(66.8,-29.55),(67.93,-30.47),(66.54,-31.52),(64.89,-31.92)),
        ((65.65,-29.83,2.07,.78,.41),(66.96,-31.71,1.31,.89,-1.24)),
        .31,"street limestone",(65.37,-32.40,1.98,.44)),
    Bed("second mixed cluster","right",
        ((67.6,-48.69),(68.92,-48.87),(69.78,-50.9),(69.36,-53.18),
         (67.53,-53.9)), ((68.21,-49.8),(68.98,-50.88),(68.33,-52.45)),
        ((68.37,-51.18,1.18,.64,2.53),),.407,"street dark stone"),
    Bed("quiet far understory","right",
        ((64.93,-67.65),(66.74,-67.57),(67.16,-69.72),(66.36,-71.04),(64.72,-70.74)),
        ((65.52,-68.59),(66.39,-69.21),(65.52,-70.03)),(),.43,"street limestone"),
    Bed("left near shaded pocket","left",
        ((86.1,-36.58),(87.36,-35.86),(88.53,-36.82),(88.43,-39.92),
         (87.44,-40.38),(86.15,-39.12)),
        ((87.03,-36.82),(87.67,-37.53),(87.54,-38.67),(86.73,-38.87)),
        ((87.18,-37.94,1.43,.77,-.84),),.27,"street limestone"),
    Bed("left storefront grove","left",
        ((86.11,-50.2),(87.41,-49.05),(88.72,-50.21),(88.76,-53.94),
         (87.24,-54.62),(85.85,-52.81)),
        ((87.09,-50.64),(88.14,-51.13),(87.94,-52.54),(86.82,-52.53),(87.41,-53.62)),
        ((87.39,-52.02,1.91,.57,1.3),(88.05,-53.36,1.06,.72,-1.08)),
        .23,"street dark stone",(87.58,-53.64,1.53,.33)),
    Bed("left far leafy bed","left",
        ((87.0,-68.0),(88.37,-67.82),(88.98,-69.9),(88.67,-72.07),(87.24,-71.89)),
        ((87.79,-68.86),(88.12,-69.93),(88.1,-71.03)),(),.36,"street limestone"),
)


@dataclass(frozen=True)
class Edge:
    p: tuple
    tangent: tuple
    length: float
    start: float
    stop: float

    def coords(self,point):
        x,y=point[0]-self.p[0],point[1]-self.p[1]
        u,v=self.tangent
        return u*x+v*y, v*x-u*y

    def at(self,t,d,z):
        u,v=self.tangent
        return (self.p[0]+t*u+d*v,self.p[1]+t*v-d*u,z)


def secondary_edge(plan):
    p=next((p for p in plan["parts"] if p["name"]=="SLS Lux podium"),None)
    if p is None or len(p["rings"])!=1 or (p["base"],p["roof"])!=(-1,23):
        raise ValueError("The mapped side shell no longer matches")
    ring=p["rings"][0]
    viable=[]
    for a,b in zip(ring,ring[1:]+ring[:1]):
        length=dist(a,b)
        if 69<length<73 and a[0]<91 and b[0]<91 and -36<a[1]<-35:
            viable.append(Edge(tuple(a),tuple((y-x)/length for x,y in zip(a,b,strict=True)),
                               length,11.81,27.24))
    if len(viable)!=1 or viable[0].tangent[1]>-.98:
        raise ValueError("The composition must not move a visual side wall")
    return viable[0]


def primary_shell():
    s=bpy.context.scene
    objs=[o for o in s.objects if o.type=="MESH" and o.name.startswith(SHELL_PREFIX) and not o.hide_render]
    if (len(objs)!=1 or objs[0].matrix_world!=Matrix.Identity(4)
        or bpy.data.collections.get("Review | tropical street edge") is None
        or any("collision" in c.name.lower() for c in objs[0].users_collection)):
        raise ValueError("The paired façades and existing tropical edge stages are required")
    return objs[0]


def is_old_fragment(points, edge):
    if len(points)!=4:
        return False
    low,high=min(p[2] for p in points),max(p[2] for p in points)
    if not any(abs(low-a)<.02 and abs(high-b)<.02 for a,b in ((-1,2.45),(2.45,22.64))):
        return False
    pairs=[edge.coords(v) for v in points]
    return (all(abs(d)<.014 for _,d in pairs)
            and abs(min(t for t,_ in pairs)-11.61)<.034
            and abs(max(t for t,_ in pairs)-edge.length)<.027)


def clipped_shell(obj,edge):
    data=obj.data.copy()
    data.name="Street density | visual shell copy"
    bm=bmesh.new()
    try:
        bm.from_mesh(data)
        old=[f for f in bm.faces if is_old_fragment(tuple(v.co for v in f.verts),edge)]
        if len(old)!=2:
            raise ValueError("The existing visual opening was moved; refuses a wider edit")
        for f in old:
            z0,z1=min(v.co.z for v in f.verts),max(v.co.z for v in f.verts)
            low,high=max(z0,CUT_BOUNDS[0]),min(z1,CUT_BOUNDS[1])
            for a,b,za,zb in ((11.61,edge.start,z0,z1),(edge.stop,edge.length,z0,z1),
                              (edge.start,edge.stop,z0,low),(edge.start,edge.stop,high,z1)):
                if b-a>.005 and zb-za>.005:
                    verts=[bm.verts.new(edge.at(t,0,z)) for t,z in ((a,za),(b,za),(b,zb),(a,zb))]
                    bm.faces.new(verts).material_index=f.material_index
        bmesh.ops.delete(bm,geom=old,context="FACES")
        bm.normal_update()
        bm.to_mesh(data)
        data.update()
        return data
    except Exception:
        bpy.data.meshes.remove(data)
        raise
    finally:
        bm.free()


def shop_front(edge):
    art=Assembly("Street density | paired display rhythm")
    a,b=edge.start,edge.stop
    pearl="street ash satin"
    bronze="street bronze"
    stone="street shell stone"
    dark="street dark stone"
    wood="street warm oak"

    def box(t0,t1,d0,d1,z0,z1,mat):
        art.box(((t0+t1)/2,(d0+d1)/2,(z0+z1)/2),(t1-t0,d1-d0,z1-z0),mat)

    box(a,b,-1.14,.012,-.37,.19,stone)
    box(a,b,-1.23,-1.153,.17,3.77,"street display backing")
    box(a,b,-.88,.016,3.67,3.97,pearl)
    box(a,b,-.93,-.026,3.60,3.683,wood)
    # Uneven glazed bay widths/returns: part of the same authored block, no fictitious access.
    runs=(0.,2.95,6.76,9.35,b-a)
    for i,(ta,tb) in enumerate(zip(runs,runs[1:])):
        left,right=a+ta,a+tb
        box(left,left+.21,-1.,.018,.18,3.66,pearl if i in (0,3) else stone)
        box(right-.18,right,-1.01,.018,.18,3.66,stone)
        depth=-.53 if i in (0,2) else -.73
        box(left+.21,right-.18,depth-.24,-.018,.19,.44,dark if i==2 else stone)
        piers=(.37,.69) if i in (0,3) else (.53,)
        for frac in piers:
            x=left+frac*(right-left)
            box(x-.021,x+.021,depth-.042,depth+.043,.45,3.58,bronze)
        box(left+.20,right-.18,depth-.044,depth+.038,2.76,2.815,bronze)
        art.quad(((left+.217,depth,.44),(left+.217,depth,3.61),
                  (right-.186,depth,3.61),(right-.186,depth,.44)),"street soft shop pane")
        # Sculpted visual displays, not floor space: two plinths and staggered bays.
        count=4 if i%2==0 else 3
        for k in range(count):
            x=left+.41+(k+.5)*(right-left-.86)/count
            box(x-.032,x+.032,-1.143,-1.08,.42,3.57,wood)
        x=.55*left+.45*right
        box(x-.40,x+.40,-1.095,depth-.13,.44,.77 if i%2 else 1.04,bronze)
    if any(d>.025 or t<a-.008 or t>b+.008 or z<CUT_BOUNDS[0]-.002 or z>CUT_BOUNDS[1]+.002
           for t,d,z in art.vertices):
        raise ValueError("A visual recess escaped the existing side shell")
    art.vertices=[edge.at(*coords) for coords in art.vertices]
    art.faces=[tuple(reversed(face)) for face in art.faces]
    return art


def ground(x,y):
    d=bpy.context.evaluated_depsgraph_get()
    ok,p,_,_,o,_=bpy.context.scene.ray_cast(d,Vector((x,y,1.21)),Vector((0,0,-1)),distance=3)
    allowed=("BCC | lower pavement and gallery apron","SW 8th | pedestrian frontage, portico ")
    if not ok or not o.name.startswith(allowed):
        raise ValueError("The decoration must sit only on the existing side-apron art")
    return p.z


def inside(p,poly):
    x,y=p
    parity=False
    for (x0,y0),(x1,y1) in zip(poly,poly[1:]+poly[:1]):
        if (y0<=y<y1 or y1<=y<y0) and x<x0+(x1-x0)*(y-y0)/(y1-y0):
            parity=not parity
    return parity


def leaf_stand(art,root,rng,n,maxreach,height,kind):
    phase=rng.uniform(0,2*pi)
    for i in range(n):
        angle=phase+2.39996*i
        dx,dy=cos(angle),sin(angle)
        reach=maxreach*rng.uniform(.53,1.08)
        high=height*rng.uniform(.67,1.24)
        width=rng.uniform(.092,.203)*(1.07 if kind=="broad" else .66)
        steps=8 if kind=="broad" else 6
        verts=[]
        for j in range(steps+1):
            t=j/steps
            w=width*max(.012,sin(pi*t))**.80
            if kind=="fern":
                w*=1. if j%2 else .63
            z=root[2]+high*(1.75*t-.97*t*t)
            verts.extend((root[0]+reach*t*dx-s*w*dy,root[1]+reach*t*dy+s*w*dx,
                          z-.059*abs(s)*sin(pi*t)) for s in (-1,0,1))
        faces=[(j*3+k,(j+1)*3+k,(j+1)*3+k+1,j*3+k+1) for j in range(steps) for k in (0,1)]
        mat=("street deep leaf","street new leaf","street mid leaf","street fern tips")[i%4]
        art.add(verts,faces,mat)


def planter(bed,i):
    poly=bed.outline
    cx,cy=(sum(p[j] for p in poly)/len(poly) for j in (0,1))
    samples=[ground(*p) for p in (*poly,(cx,cy))]
    if max(samples)-min(samples)>.095:
        raise ValueError("A bed was positioned across the visible ground edge")
    base=samples[-1]
    if sum(x*v-y*u for (x,y),(u,v) in zip(poly,poly[1:]+poly[:1]))<0:
        poly=tuple(reversed(poly))
    art=Assembly("Street density | "+bed.sides+" | "+bed.name)
    z=bed.height+base
    rng=Random(3647+809*i)

    def loop(scale,level):
        return [(cx+(x-cx)*scale,cy+(y-cy)*scale,level) for x,y in poly]

    art.rings((loop(.93,base-.017),loop(1.,z-.068),loop(.966,z)),bed.stone)
    art.rings((loop(.872,z-.036),loop(.872,z-.012)),"street earth")
    if bed.seat:
        x,y,l,w=bed.seat
        if not all(inside((x+a*l/2,y+b*w/2),poly) for a in (-1,1) for b in (-1,1)):
            raise ValueError("Seat accent escaped its visual planting bed")
        for k in range(4):
            yy=y-w/2+(k+.5)*w/4
            art.box((x,yy,z+.14),(l,w/4-.012,.065),"street warm oak")
        for dx in (-.43,.43):
            art.box((x+dx*l,y,z+.028),(.095,w-.016,.16),"street bronze")
    for j,(x,y) in enumerate(bed.centres):
        if not inside((x,y),poly):
            raise ValueError("An understory root is not inside the bed")
        leaf_stand(art,(x,y,z),rng,13,.49,.84+.18*(j%3),"broad")
        for k in range(4):
            angle=k*pi/2+rng.uniform(-.16,.16)
            a,b=x+.29*cos(angle),y+.29*sin(angle)
            if inside((a,b),poly):
                leaf_stand(art,(a,b,z-.004),rng,7,.39,.48,"fern")
    for x,y,*_ in bed.trees:
        if not inside((x,y),poly):
            raise ValueError("Tall palms must root inside their grouped art bed")
    return art,z-.016


def visual_mats():
    result={}
    for name,(rgb,rough,metal) in MATERIALS.items():
        mat=bpy.data.materials.new("Density review / "+name)
        mat.diffuse_color=(*rgb,1)
        mat.use_nodes=True
        nt=mat.node_tree
        body=nt.nodes["Principled BSDF"]
        body.inputs["Base Color"].default_value=mat.diffuse_color
        body.inputs["Roughness"].default_value=rough
        body.inputs["Metallic"].default_value=metal
        if name == "street soft shop pane":
            body.inputs["Alpha"].default_value=.225
            mat["vice_surface"]="blend"
            mat["vice_blend_alpha"]=.225
        if name in {"street limestone","street shell stone","street dark stone"}:
            noise=nt.nodes.new("ShaderNodeTexNoise")
            noise.inputs["Scale"].default_value=58.
            noise.inputs["Detail"].default_value=2.2
            tex=nt.nodes.new("ShaderNodeTexCoord")
            nt.links.new(tex.outputs["Object"],noise.inputs["Vector"])
            bump=nt.nodes.new("ShaderNodeBump")
            bump.inputs["Distance"].default_value=.006
            bump.inputs["Strength"].default_value=.26
            nt.links.new(noise.outputs["Fac"],bump.inputs["Height"])
            nt.links.new(bump.outputs["Normal"],body.inputs["Normal"])
        result[name]=mat
    return result


def apply_density(plan_path):
    if bpy.data.collections.get(GROUP) or any(bpy.data.materials.get("Density review / "+n) for n in MATERIALS):
        raise ValueError("Street density review is already present; use an earlier stage")
    edge=secondary_edge(json.loads(plan_path.read_text()))
    target=primary_shell()
    palm=bpy.context.scene.objects.get("Pinnate palm")
    if not palm or palm.type!="MESH" or len(palm.data.polygons)<4000:
        raise ValueError("The original licensed/owned palm geometry is missing")
    assemblies=[planter(bed,i) for i,bed in enumerate(BEDS)]
    display=shop_front(edge)
    new=clipped_shell(target,edge)
    materials=visual_mats()
    group=bpy.data.collections.new(GROUP)
    bpy.context.scene.collection.children.link(group)
    for i,(bed,(art,z)) in enumerate(zip(BEDS,assemblies,strict=True)):
        art.finish(group,materials)["vice_sidewalk_density_review"]=bed.sides
        for j,(x,y,scale,narrow,rot) in enumerate(bed.trees):
            obj=bpy.data.objects.new("Street density | "+bed.sides+" | linked palm",palm.data)
            group.objects.link(obj)
            obj.location=(x,y,z)
            obj.scale=(scale*narrow,scale*.89,scale)
            obj.rotation_euler=(.036*(-1)**(i+j),.029*(-1)**i,rot)
            obj["vice_sidewalk_density_review"]=bed.sides
    display.finish(group,materials)["vice_sidewalk_density_review"]="left"
    target.data=new
    bpy.context.view_layer.update()
    return group


def add_camera(view):
    s=bpy.context.scene
    eye,target,lens=VIEWS[view]
    data=bpy.data.cameras.new("Sidewalk density review optic")
    ob=bpy.data.objects.new(data.name,data)
    s.collection.objects.link(ob)
    ob.location=eye
    ob.rotation_euler=(Vector(target)-Vector(eye)).to_track_quat("-Z","Y").to_euler()
    data.lens=lens
    data.sensor_fit="HORIZONTAL"
    data.sensor_width=36
    data.clip_start=.05
    data.clip_end=700
    s.camera=ob
    s.render.resolution_x,s.render.resolution_y=832,468
    s.render.resolution_percentage=100
    bpy.context.view_layer.update()
    return ob


def capture(path, view, treatment):
    # Reuse the exact matched #41 lens/light implementation (no production changes).
    import tropical_street_edge_review as prior
    prior.VIEWS=dict(VIEWS)
    prior.capture(path,view,treatment)


def fresh(path,suffix,p):
    if path:
        path=path.resolve()
        if path.exists() or path.suffix!=suffix or not path.parent.is_dir():
            p.error(f"Use a new {suffix} in an existing directory")
    return path


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--plan",type=Path,default=Path(__file__).with_name("centre-plan.json"))
    p.add_argument("--apply",action="store_true")
    p.add_argument("--save-preview",type=Path)
    p.add_argument("--capture",type=Path)
    p.add_argument("--view",choices=tuple(VIEWS),default="anchor")
    p.add_argument("--treatment",choices=("shaded","neutral"),default="shaded")
    args=p.parse_args(argv[argv.index("--")+1:] if "--" in argv else [])
    save=fresh(args.save_preview,".blend",p)
    png=fresh(args.capture,".png",p)
    if not (png or (args.apply and save)) or (save and not args.apply):
        p.error("Use --capture or --apply with --save-preview")
    if args.apply:
        apply_density(args.plan)
    if save:
        bpy.ops.wm.save_as_mainfile(filepath=str(save),compress=True)
    if png:
        capture(png,args.view,args.treatment)


if __name__=="__main__":
    main()
