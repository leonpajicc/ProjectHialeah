"""Opt-in public-facing display recess and tropical framing on one staged podium."""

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


COLLECTION = "Review | tropical street edge"
SHELL_PREFIX = "Paired exterior | SLS Lux podium | Charcoal podium"
STRIPES_PREFIX = "Paired exterior | SLS Lux podium | Independently composed color"
CLIP_Z = (-.37, 4.11)
VIEWS = {
    "anchor": ((76., -12., 4.8), (79., -115., 32.), 21.5),
    "oblique": ((82.0, -23.3, 1.69), (92.5, -43.7, 4.4), 26.0),
    "reverse": ((76.2, 8.0, 1.65), (76.8, 72.0, 24.0), 17.75),
}
PALETTE = {
    "edge satin pearl": ((.60,.608,.56), .41,.40),
    "edge limestone": ((.52,.443,.326), .62,0.0),
    "edge recess bronze": ((.079,.061,.044), .46,.26),
    "edge oak soffit": ((.293,.153,.069), .52,0.0),
    "edge warm wall": ((.39,.306,.204), .72,0.0),
    "edge sealed glazing": ((.66,.75,.74), .142,.025),
    "edge dark planter": ((.103,.112,.079), .72,0.0),
    "edge soil": ((.067,.047,.031), .90,0.0),
    "edge canopy green": ((.083,.233,.111), .52,0.0),
    "edge new green": ((.159,.346,.106), .55,0.0),
    "edge shaded green": ((.047,.158,.084), .58,0.0),
    "edge leaf ribs": ((.181,.262,.092), .61,0.0),
}
# Distinct wall-side beds sit on an existing visual apron, not the road.
BEDS = (
    (((86.35,-30.37),(87.96,-30.03),(89.01,-31.62),(88.8,-33.27),(86.72,-33.61)),
     (87.77,-31.50),2.11,-.66,.47,"edge limestone"),
    (((87.16,-41.35),(88.84,-41.73),(89.34,-44.25),(88.18,-45.01),(87.15,-44.02)),
     (88.33,-43.19),1.34,1.54,.35,"edge dark planter"),
)

@dataclass(frozen=True)
class Edge:
    x: float
    y: float
    ux: float
    uy: float
    length: float
    a: float
    b: float

    def point(self,t,d,z):
        return (self.x+self.ux*t+self.uy*d,self.y+self.uy*t-self.ux*d,z)

    def local(self,p):
        x,y=p[0]-self.x,p[1]-self.y
        return x*self.ux+y*self.uy,x*self.uy-y*self.ux


def block_edges(plan):
    part=next((p for p in plan["parts"] if p["name"]=="SLS Lux podium"),None)
    if part is None or len(part["rings"])!=1 or (part["base"],part["roof"])!=(-1,23):
        raise ValueError("Unexpected mapped podium outline")
    ring=part["rings"][0]
    selected=[]
    for p,q in zip(ring,ring[1:]+ring[:1]):
        n=dist(p,q)
        ux,uy=(q[0]-p[0])/n,(q[1]-p[1])/n
        if not (p[0]<93 and q[0]<93 and -36<p[1]<-31):
            continue
        if 3.1<n<3.7 and -.55<ux<-.38:
            selected.append(Edge(*p,ux,uy,n,.09,n-.09))
        elif 69<n<73 and uy<-.99:
            selected.append(Edge(*p,ux,uy,n,.09,11.61))
    if len(selected)!=2:
        raise ValueError("The visual corner has moved; recheck art alignment")
    return sorted(selected,key=lambda e:e.length)


def find_shell():
    candidates=[o for o in bpy.context.scene.objects
                if o.type=="MESH" and o.name.startswith(SHELL_PREFIX) and not o.hide_render]
    if len(candidates)!=1 or candidates[0].matrix_world!=Matrix.Identity(4):
        raise ValueError("Stage the paired visual façades before this optional street edge")
    obj=candidates[0]
    if any("collision" in c.name.lower() for c in obj.users_collection):
        raise ValueError("The expected art surface cannot be a collision object")
    return obj


def face_patch(coords, edges):
    if len(coords)!=4:
        return None
    z0,z1=min(p[2] for p in coords),max(p[2] for p in coords)
    if not any(abs(z0-a)<.015 and abs(z1-b)<.015 for a,b in ((-1,2.45),(2.45,22.64))):
        return None
    for edge in edges:
        t=tuple(edge.local(p) for p in coords)
        if all(abs(d)<.012 for _,d in t) and (
            abs(min(v for v,_ in t))<.012 and abs(max(v for v,_ in t)-edge.length)<.012):
            return edge,z0,z1
    return None


def ring_clip(shell, edges):
    """Cut just four painted rectangles; copy all other shell surfaces."""
    mesh=shell.data.copy()
    mesh.name="Tropical edge review cutout shell"
    bm=bmesh.new()
    try:
        bm.from_mesh(mesh)
        matches=[]
        for face in bm.faces:
            match=face_patch([v.co for v in face.verts],edges)
            if match is not None:
                matches.append((face,*match))
        if len(matches)!=4:
            raise ValueError("Unequivalent paired shell; art cutout was not applied")
        for face,edge,base,top in matches:
            lo,hi=max(base,CLIP_Z[0]),min(top,CLIP_Z[1])
            for a,b,z0,z1 in ((0,edge.a,base,top),(edge.b,edge.length,base,top),
                              (edge.a,edge.b,base,lo),(edge.a,edge.b,hi,top)):
                if b-a > .005 and z1-z0 > .005:
                    v=[bm.verts.new(edge.point(t,0,z))
                       for t,z in ((a,z0),(b,z0),(b,z1),(a,z1))]
                    f=bm.faces.new(v)
                    f.material_index=face.material_index
        bmesh.ops.delete(bm,geom=[m[0] for m in matches],context="FACES")
        bm.normal_update()
        bm.to_mesh(mesh)
        mesh.update()
        return mesh
    except Exception:
        bpy.data.meshes.remove(mesh)
        raise
    finally:
        bm.free()


def display_recess(edge):
    art=Assembly("Tropical edge | recessed visual display")
    pearl="edge satin pearl"
    bronze="edge recess bronze"
    stone="edge limestone"

    def box(a,b,d0,d1,z0,z1,mat):
        art.box(((a+b)/2,(d0+d1)/2,(z0+z1)/2),(b-a,d1-d0,z1-z0),mat)

    a,b=edge.a,edge.b
    box(a,b,-1.04,.016,-.37,.18,stone)
    box(a,b,-.91,.014,3.60,4.11,pearl)
    box(a,b,-.98,-.05,3.43,3.61,"edge oak soffit")
    box(a,b,-1.19,-1.11,.08,3.65,"edge warm wall")
    n=1 if edge.length<5 else 3
    w=(b-a)/n
    for i in range(n):
        l,r=a+i*w,a+(i+1)*w
        box(l,l+.205,-.85,.016,.14,3.6,stone)
        box(r-.165,r,-.89,.015,.14,3.6,pearl)
        box(l+.205,r-.165,-.94,-.018,.14,.339,pearl)
        for x in (l+.223,(l+r)/2,r-.182):
            box(x-.021,x+.021,-.663,-.605,.339,3.43,bronze)
        for h in (.36,1.78,3.424):
            box(l+.207,r-.169,-.666,-.606,h-.022,h+.022,bronze)
        art.quad(((l+.218,-.635,.37),(l+.218,-.635,3.42),
                  (r-.179,-.635,3.42),(r-.179,-.635,.37)),"edge sealed glazing")
        # Slats and display plinth behind the glass; no route/tenant copy.
        for j in range(4):
            x=l+.29+(j+.5)*(w-.56)/4
            box(x-.026,x+.026,-1.1,-1.03,.46,3.33,"edge oak soffit")
        box(l+.49,r-.44,-1.07,-.78,.37,.68,bronze)
    if any(d>.024 or z<-.371 or z>4.112 or not(a-.006<t<b+.006) for t,d,z in art.vertices):
        raise ValueError("Display geometry escaped the bounded visual recess")
    art.vertices=[edge.point(*row) for row in art.vertices]
    art.faces=[tuple(reversed(face)) for face in art.faces]
    return art


def foliage(art,root,rng,n,height,reach):
    shades=("edge new green","edge shaded green","edge canopy green")
    phase=rng.uniform(0,2*pi)
    for i in range(n):
        angle=phase+i*2.399963
        dx,dy=cos(angle),sin(angle)
        stretch=reach*rng.uniform(.69,1.11)
        lift=height*rng.uniform(.68,1.20)
        half=rng.uniform(.106,.195)
        verts=[]
        for j in range(8):
            t=j/7
            w=half*max(.015,sin(pi*t))**.76
            for s in (-1,0,1):
                verts.append((root[0]+dx*stretch*t - s*dy*w,
                              root[1]+dy*stretch*t + s*dx*w,
                              root[2]+lift*(1.62*t-.69*t*t)-.059*abs(s)*sin(pi*t)))
        art.add(verts,[(j*3+s,(j+1)*3+s,(j+1)*3+s+1,j*3+s+1)
                       for j in range(7) for s in (0,1)],shades[i%3])


def apron_level(x,y):
    deps=bpy.context.evaluated_depsgraph_get()
    h,p,_,_,o,_=bpy.context.scene.ray_cast(deps,Vector((x,y,2.0)),Vector((0,0,-1)),distance=4)
    if not h or not o.name.startswith("BCC | lower pavement and gallery apron"):
        raise ValueError("A planter no longer sits inside the bounded visual apron")
    return p.z


def make_bed(polygon,root,index,height,surface):
    z=apron_level(*root)
    if any(abs(apron_level(*p)-z)>.06 for p in polygon):
        raise ValueError("Bed crossed the visual apron edge")
    art=Assembly("Tropical edge | angular planted bed")
    cx,cy=(sum(p[i] for p in polygon)/len(polygon) for i in range(2))

    def ring(scale,level):
        return [(cx+(x-cx)*scale,cy+(y-cy)*scale,level) for x,y in polygon]

    # Both authored outlines should use the same solid winding.
    if sum(x*v-y*u for (x,y),(u,v) in zip(polygon,polygon[1:]+polygon[:1]))<0:
        polygon=tuple(reversed(polygon))
    art.rings((ring(.96,z-.017),ring(1.,z+height-.082),
               ring(.96,z+height)),surface)
    art.rings((ring(.88,z+height-.034),ring(.88,z+height+.008)),"edge soil")
    rng=Random(1183+index*281)
    offsets=((- .37,.43),(.34,.52),(-.45,-.49),(.37,-.59),(-.035,.07))
    for k,(dx,dy) in enumerate(offsets):
        foliage(art,(root[0]+dx,root[1]+dy,z+height+.014),rng,16 if k in (1,3) else 12,
                .59+.21*(k%3),.36+.10*(k%2))
    if any(x<85.95 or x>89.65 or y>-29.80 or y<-45.15 for x,y,_ in art.vertices):
        raise ValueError("Plant ornament crossed the fixed apron bounds")
    return art,z+height-.035


def make_mats():
    result={}
    for name,(rgb,rough,metal) in PALETTE.items():
        mat=bpy.data.materials.new(name)
        mat.diffuse_color=(*rgb,1)
        mat.use_nodes=True
        bsdf=mat.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value=mat.diffuse_color
        bsdf.inputs["Roughness"].default_value=rough
        bsdf.inputs["Metallic"].default_value=metal
        if name == "edge sealed glazing":
            bsdf.inputs["Alpha"].default_value=.226
            mat["vice_surface"]="blend"
            mat["vice_blend_alpha"]=.226
        result[name]=mat
    return result


def apply_framing(plan_path):
    if bpy.data.collections.get(COLLECTION) or any(bpy.data.materials.get(n) for n in PALETTE):
        raise ValueError("Tropical edge review already present")
    edges=block_edges(json.loads(plan_path.read_text()))
    shell=find_shell()
    palm=bpy.context.scene.objects.get("Pinnate palm")
    if not palm or palm.type!="MESH" or len(palm.data.polygons)<1000:
        raise ValueError("The existing detailed art palm has not been staged")
    foliage_beds=[make_bed(poly,root,i,height,finish)
                  for i,(poly,root,scale,rot,height,finish) in enumerate(BEDS)]
    walls=[display_recess(e) for e in edges]
    cut=ring_clip(shell,edges)
    mats=make_mats()
    group=bpy.data.collections.new(COLLECTION)
    bpy.context.scene.collection.children.link(group)
    def place_palm(root,z,scale,rot,n):
        tree=bpy.data.objects.new("Tropical edge | linked mature palm",palm.data)
        group.objects.link(tree)
        tree.location=(*root,z)
        tree.scale=(scale*.89,scale*.89,scale)
        tree.rotation_euler=(.021*(-1)**n,.043*(-1)**n,rot)
        tree["vice_tropical_edge_review"]=True

    for n,(art,z) in enumerate(foliage_beds):
        _,root,scale,rot,_,_=BEDS[n]
        art.finish(group,mats)["vice_tropical_edge_review"]=True
        place_palm(root,z,scale,rot,n)
        if n == 0:
            # A smaller second crown shares the first bed, not a new row or planter.
            place_palm((87.19,-32.63),z,1.22,2.41,n+1)
    for art in walls:
        art.finish(group,mats)["vice_tropical_edge_review"]=True
    shell.data=cut
    bpy.context.view_layer.update()
    return group


def add_camera(view):
    scene=bpy.context.scene
    eye,target,lens=VIEWS[view]
    data=bpy.data.cameras.new("Tropical edge review optic")
    cam=bpy.data.objects.new(data.name,data)
    scene.collection.objects.link(cam)
    scene.camera=cam
    cam.location=eye
    cam.rotation_euler=(Vector(target)-Vector(eye)).to_track_quat("-Z","Y").to_euler()
    cam.data.lens=lens
    cam.data.sensor_fit="HORIZONTAL"
    cam.data.sensor_width=36
    cam.data.clip_start=.05
    cam.data.clip_end=700
    scene.render.resolution_x,scene.render.resolution_y=832,468
    scene.render.resolution_percentage=100
    bpy.context.view_layer.update()
    return cam


def capture(path,view,treatment):
    import _cycles

    add_camera(view)
    s=bpy.context.scene
    s.render.image_settings.file_format="PNG"
    s.render.image_settings.color_depth="8"
    s.render.image_settings.color_mode="RGB"
    s.render.film_transparent=False
    s.render.use_compositing=False
    s.render.use_sequencer=False
    s.view_settings.view_transform="AgX"
    s.view_settings.look="None"
    s.view_settings.exposure=.20
    s.view_settings.gamma=1
    if treatment=="neutral":
        s.render.engine="BLENDER_WORKBENCH"
        sh=s.display.shading
        sh.light,sh.color_type="STUDIO","SINGLE"
        sh.single_color=(.72,.73,.73)
        sh.show_shadows,sh.show_cavity=False,True
        sh.cavity_type="WORLD"
    else:
        s.render.engine="CYCLES"
        s.cycles.device="CPU"
        s.cycles.seed=0
        s.cycles.use_denoising=bool(getattr(_cycles,"with_openimagedenoise",False))
        s.cycles.samples=16 if s.cycles.use_denoising else 48
        for obj in s.objects:
            if obj.type=="LIGHT":
                obj.hide_render=True
        world=bpy.data.worlds.new("Tropical edge matched daylight")
        world.use_nodes=True
        nt=world.node_tree
        sky=nt.nodes.new("ShaderNodeTexSky")
        sky.sky_type="NISHITA"
        sky.sun_elevation=.72
        sky.sun_rotation=2.52
        sky.sun_disc=False
        nt.links.new(sky.outputs["Color"],nt.nodes["Background"].inputs["Color"])
        nt.nodes["Background"].inputs["Strength"].default_value=.32
        s.world=world
        sun=bpy.data.lights.new("Tropical edge matched sun","SUN")
        sun.energy,sun.angle=3.6,.064
        sun.color=(1.,.91,.79)
        obj=bpy.data.objects.new(sun.name,sun)
        s.collection.objects.link(obj)
        obj.rotation_euler=Vector((.57,-.31,-.76)).to_track_quat("-Z","Y").to_euler()
    s.render.filepath=str(path)
    bpy.ops.render.render(write_still=True)


def output_name(path,suffix,parser):
    if path:
        path=path.resolve()
        if path.exists() or path.suffix!=suffix or not path.parent.is_dir():
            parser.error(f"Use a new {suffix} output in an existing directory")
    return path


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--plan",type=Path,default=Path(__file__).with_name("centre-plan.json"))
    p.add_argument("--apply",action="store_true")
    p.add_argument("--save-preview",type=Path)
    p.add_argument("--capture",type=Path)
    p.add_argument("--view",choices=tuple(VIEWS),default="anchor")
    p.add_argument("--treatment",choices=("neutral","shaded"),default="shaded")
    args=p.parse_args(argv[argv.index("--")+1:] if "--" in argv else [])
    save=output_name(args.save_preview,".blend",p)
    image=output_name(args.capture,".png",p)
    if not(image or(save and args.apply)) or(save and not args.apply):
        p.error("Use --capture or both --apply and --save-preview")
    if args.apply:
        apply_framing(args.plan)
    if save:
        bpy.ops.wm.save_as_mainfile(filepath=str(save),compress=True)
    if image:
        capture(image,args.view,args.treatment)


if __name__=="__main__":
    main()
