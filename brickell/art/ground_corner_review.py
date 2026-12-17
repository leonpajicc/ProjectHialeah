"""Opt-in visual corner recess in one existing fictional low-rise shell."""

from argparse import ArgumentParser
from dataclasses import dataclass
import json
from math import cos, hypot, pi, sin
from pathlib import Path
from random import Random
from sys import argv, path as sys_path

import bpy
import bmesh
from mathutils import Matrix, Vector

sys_path.insert(0, str(Path(__file__).resolve().parent))
from geometry import Assembly


TARGET = "BCC | South restaurant"
GROUP = "Review | ground corner visual enclosure"
OUTER_LIMIT = .03
VIEWS = {
    "wide": ((76.0, -12.0, 4.8), (79.0, -115.0, 32.0), 21.5),
    "near": ((79.2, -53.5, 1.72), (61.4, -41.75, 2.85), 27.0),
    "reverse": ((76.2, 8.0, 1.65), (76.8, 72.0, 24.0), 17.75),
}
PALETTE = {
    "ground corner pearl stone": ((.54, .50, .427), .55, 0),
    "ground corner dark gap": ((.046, .041, .038), .57, 0),
    "ground corner silver fascia": ((.61, .59, .54), .31, .37),
    "ground corner dark bronze": ((.089, .071, .051), .43, .34),
    "ground corner warm oak": ((.362, .204, .096), .54, 0),
    "ground corner soft interior": ((.303, .239, .161), .60, 0),
    "ground corner tinted pane": ((.66, .76, .78), .095, .015),
    "ground corner ceramic bed": ((.19, .178, .15), .60, 0),
    "ground corner soil": ((.075, .057, .038), .90, 0),
    "ground corner leaf saturated": ((.112, .392, .126), .43, 0),
    "ground corner leaf shade": ((.055, .218, .132), .53, 0),
    "ground corner leaf new": ((.196, .402, .104), .49, 0),
}

@dataclass(frozen=True)
class Edge:
    x: float
    y: float
    u: float
    v: float
    length: float
    role: str

    def local(self, x, y):
        x, y = x-self.x, y-self.y
        return self.u*x+self.v*y, self.v*x-self.u*y

    def global_point(self, t, d, z):
        return (self.x+self.u*t+self.v*d, self.y+self.v*t-self.u*d, z)


def target_plan(plan_path):
    plan = json.loads(plan_path.read_text())
    matches = tuple(p for p in plan["parts"] if p["name"] == "South restaurant")
    if len(matches) != 1 or (matches[0]["base"], matches[0]["roof"]) != (-1,6):
        raise ValueError("Expected the existing fictional six-metre low-rise shell")
    return matches[0]


def corners(part):
    all_edges = []
    ring = part["rings"][0]
    for (x,y),(a,b) in zip(ring, ring[1:]+ring[:1]):
        length = hypot(a-x,b-y)
        if length < 8:
            continue
        u,v = (a-x)/length, (b-y)/length
        if u < -.98 and 14.5 < length < 16.5:
            all_edges.append(Edge(x,y,u,v,length,"north return"))
        elif v > .98 and 21 < length < 24:
            all_edges.append(Edge(x,y,u,v,length,"east return"))
    if len(all_edges) != 2 or len({edge.role for edge in all_edges}) != 2:
        raise ValueError("Unexpected foreground art outline; revise the review art, not the map")
    return tuple(sorted(all_edges,key=lambda edge:edge.role))


def on_old_cladding(points, material, edges):
    if material == "survey roof":
        return False
    for edge in edges:
        coordinates = tuple(edge.local(p[0], p[1]) for p in points)
        if all(-.012 <= t <= edge.length+.012 and -.012 <= d <= .237
               for t,d in coordinates):
            return True
    return False


def clone_without_skin(target, edges):
    mesh = target.data.copy()
    mesh.name = "Ground corner review visual shell"
    with_mesh = bmesh.new()
    try:
        with_mesh.from_mesh(mesh)
        obsolete = [
            face for face in with_mesh.faces
            if on_old_cladding([tuple(v.co) for v in face.verts],
                               mesh.materials[face.material_index].name, edges)
        ]
        # Reject a wrong or revised source rather than solving a larger layout.
        if not 46 < len(obsolete) < 155:
            raise ValueError(f"Unexpected existing cladding face count: {len(obsolete)}")
        bmesh.ops.delete(with_mesh, geom=obsolete, context="FACES")
        with_mesh.to_mesh(mesh)
        mesh.update()
        return mesh, len(obsolete)
    except Exception:
        bpy.data.meshes.remove(mesh)
        raise
    finally:
        with_mesh.free()


def leaf(art, root, heading, reach, height, width, material):
    t,d,z = root
    dx,dy = cos(heading),sin(heading)
    count = 5
    coords = []
    for n in range(count+1):
        p = n/count
        sw = width*max(.025, sin(pi*p))**.73
        tip = height*(1.64*p-.69*p*p)
        coords.extend((t+reach*p*dx - side*sw*dy, d+reach*p*dy + side*sw*dx,
                       z+tip-.056*abs(side)*sin(pi*p)) for side in (-1,0,1))
    quads = [(i*3+j,(i+1)*3+j,(i+1)*3+j+1,i*3+j+1) for i in range(count) for j in (0,1)]
    art.add(coords, quads, material)


def recessed_frontage(edge):
    # Build in facade-local space: u across the wall, d outwards, z vertical.
    art = Assembly("Ground corner review | "+edge.role)
    length = edge.length
    cladding = "ground corner pearl stone"
    metal = "ground corner dark bronze"
    gap = "ground corner dark gap"
    silver = "ground corner silver fascia"
    wood = "ground corner warm oak"
    pane = "ground corner tinted pane"
    soil = "ground corner soil"
    rim = "ground corner ceramic bed"

    def block(t0,t1,d0,d1,z0,z1,mat):
        art.box(((t0+t1)/2,(d0+d1)/2,(z0+z1)/2),(t1-t0,d1-d0,z1-z0),mat)

    # Return all the way to the original roof line, with layered horizontal reveals.
    block(0,length,-.78,.004,-1.0,.22,cladding)
    block(0,length,-.90,.012,4.42,5.10,cladding)
    block(0,length,-.91,-.024,5.10,5.155,gap)
    block(0,length,-.91,.022,5.155,5.88,silver)
    block(0,length,-.84,-.035,5.88,6.0,cladding)
    block(0,length,-1.19,-.045,4.28,4.355,wood)
    block(0,length,-1.23,-1.13,.18,4.43,"ground corner soft interior")
    # Prevent a corner sightline into the old block; both visible faces return to stone.
    for t0,t1 in ((0,.39),(length-.39,length)):
        block(t0,t1,-1.02,.013,.18,4.38,cladding)
    count = 4 if edge.role=="north return" else 5
    left,right = .39,length-.39
    pitch = (right-left)/count
    rng = Random(830 if count==4 else 1241)
    leaves = ("ground corner leaf saturated","ground corner leaf shade","ground corner leaf new")
    for i in range(count):
        a,b = left+i*pitch,left+(i+1)*pitch
        # Thick return piers establish depth at pedestrian eye level.
        block(a,a+.23,-1.05,.014,.18,4.40,cladding)
        block(b-.12,b,-1.05,.012,.18,4.40,cladding)
        for n in (0,.34,.68,.97):
            x=a+.28+n*(pitch-.45)
            block(x-.024,x+.024,-.77,-.685,.47,4.25,metal)
        for h in (.48,2.87,4.18):
            block(a+.23,b-.11,-.77,-.682,h-.029,h+.029,metal)
        art.panel(((a+.235,-.734,.50),(b-.115,-.734,.50),
                   (b-.115,-.734,4.17),(a+.235,-.734,4.17)),.012,pane)
        for n in range(4):
            t = a+.55+(n+.5)*(pitch-.96)/4
            block(t-.03,t+.03,-1.12,-1.06,.72,4.13,wood)
        # Deep planters never cross the original outer face. Group taller and
        # low leaves unevenly; preserve interruptions between bays.
        if i != count-2:
            k0,k1 = a+.37,b-.32
            block(k0,k1,-.634,-.025,.22,.54,rim)
            block(k0+.09,k1-.09,-.574,-.074,.532,.55,soil)
            for cluster, centre in enumerate((.16,.36,.63,.83)):
                tall = (cluster+i)%3 != 0
                rotation = rng.uniform(0,2*pi)
                for blade in range(6):
                    frac = centre+rng.uniform(-.039,.039)
                    root = (k0+frac*(k1-k0),rng.uniform(-.49,-.36),.55)
                    angle = rotation+blade*2.399963
                    height = rng.uniform(.59,1.08) if tall else rng.uniform(.32,.69)
                    leaf(art,root,angle,rng.uniform(.17,.29),height,rng.uniform(.091,.145),
                         leaves[(i+cluster+blade)%len(leaves)])
    if any(not (-.005<=t<=length+.005 and d<=OUTER_LIMIT and -1.0<=z<=6.0)
           for t,d,z in art.vertices):
        raise ValueError("The review art must stay in the original near-corner enclosure")
    art.vertices = [edge.global_point(t,d,z) for t,d,z in art.vertices]
    # Mapping outward depth reverses the local handedness.
    art.faces = [tuple(reversed(face)) for face in art.faces]
    return art


def visual_materials():
    mats = {}
    for name,(color,rough,metal) in PALETTE.items():
        material=bpy.data.materials.new(name)
        material.diffuse_color=(*color,1)
        material.use_nodes=True
        body=material.node_tree.nodes["Principled BSDF"]
        body.inputs["Base Color"].default_value=material.diffuse_color
        body.inputs["Roughness"].default_value=rough
        body.inputs["Metallic"].default_value=metal
        if name == "ground corner tinted pane":
            body.inputs["Alpha"].default_value=.33
            material["vice_surface"]="blend"
            material["vice_blend_alpha"]=.33
        mats[name] = material
    return mats


def apply_review(plan_path):
    if bpy.data.collections.get(GROUP) or any(bpy.data.materials.get(n) for n in PALETTE):
        raise ValueError("Ground corner art is already staged; reopen a clean scene")
    target = bpy.context.scene.objects.get(TARGET)
    plan = target_plan(plan_path)
    if (target is None or target.type!="MESH" or target.hide_render
        or target.get("osm_way") != plan["way"] or target.matrix_world != Matrix.Identity(4)
        or any("collision" in c.name.lower() for c in target.users_collection)):
        raise ValueError("The existing source does not match the expected separate visual shell")
    edges = corners(plan)
    assemblies = tuple(recessed_frontage(edge) for edge in edges)
    body, removed = clone_without_skin(target,edges)
    group = bpy.data.collections.new(GROUP)
    bpy.context.scene.collection.children.link(group)
    mats = visual_materials()
    for assembly in assemblies:
        obj=assembly.finish(group,mats)
        obj["vice_ground_corner_art_review"] = True
    target.data = body
    bpy.context.view_layer.update()
    return group,removed


def add_camera(view):
    scene = bpy.context.scene
    p,target,lens = VIEWS[view]
    data=bpy.data.cameras.new("Ground corner review camera")
    cam=bpy.data.objects.new(data.name,data)
    scene.collection.objects.link(cam)
    cam.location=p
    cam.rotation_euler=(Vector(target)-Vector(p)).to_track_quat("-Z","Y").to_euler()
    data.lens=lens
    data.sensor_width=36
    data.sensor_fit="HORIZONTAL"
    scene.camera=cam
    scene.render.resolution_x,scene.render.resolution_y=768,432
    scene.render.resolution_percentage=100
    bpy.context.view_layer.update()
    return cam


def capture(path,view):
    import _cycles

    add_camera(view)
    scene=bpy.context.scene
    scene.render.engine="CYCLES"
    scene.cycles.device="CPU"
    scene.cycles.seed=0
    scene.cycles.use_denoising=bool(getattr(_cycles,"with_openimagedenoise",False))
    scene.cycles.samples=14 if scene.cycles.use_denoising else 36
    scene.render.image_settings.file_format="PNG"
    scene.render.image_settings.color_mode="RGB"
    scene.render.image_settings.color_depth="8"
    scene.render.film_transparent=False
    scene.render.use_compositing=False
    scene.render.use_sequencer=False
    scene.view_settings.view_transform="AgX"
    scene.view_settings.exposure=.60
    scene.view_settings.gamma=1.
    world=bpy.data.worlds.new("Matched ground corner daylight")
    world.use_nodes=True
    bg=world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value=(.77,.875,1,1)
    bg.inputs["Strength"].default_value=.77
    scene.world=world
    for obj in scene.objects:
        if obj.type=="LIGHT":
            obj.hide_render=True
    sun=bpy.data.lights.new("Matched ground corner sun","SUN")
    sun.energy,sun.angle=2.85,.14
    obj=bpy.data.objects.new(sun.name,sun)
    scene.collection.objects.link(obj)
    obj.rotation_euler=(-.37,.48,.20)
    scene.render.filepath=str(path)
    bpy.ops.render.render(write_still=True)


def new_output(path,suffix,parser):
    if path is None:
        return None
    path=path.resolve()
    if path.suffix != suffix or path.exists() or not path.parent.is_dir():
        parser.error(f"Use a new {suffix} file in an existing directory")
    return path


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("--apply",action="store_true")
    parser.add_argument("--plan",type=Path,default=Path(__file__).with_name("centre-plan.json"))
    parser.add_argument("--save-preview",type=Path)
    parser.add_argument("--capture",type=Path)
    parser.add_argument("--view",choices=tuple(VIEWS),default="wide")
    args=parser.parse_args(argv[argv.index("--")+1:] if "--" in argv else [])
    save=new_output(args.save_preview,".blend",parser)
    capture_path=new_output(args.capture,".png",parser)
    if not (capture_path or (save and args.apply)) or (save and not args.apply):
        parser.error("Use --capture or both --apply and --save-preview")
    if args.apply:
        _,count=apply_review(args.plan)
        print(f"Replaced exactly {count} low-rise decorative cladding faces.")
    if save:
        bpy.ops.wm.save_as_mainfile(filepath=str(save),compress=True)
    if capture_path:
        capture(capture_path,args.view)


if __name__=="__main__":
    main()
