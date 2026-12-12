"""Model the public gallery reference section and bake its local daylight in Blender."""

import argparse
from math import cos, pi, sin, tau
from pathlib import Path
from random import Random
import sys
from tempfile import TemporaryDirectory

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from author import Site
from geometry import Assembly
from refine import finish


def shade(name, color, roughness, metallic=0):
    if name not in bpy.data.materials:
        material = bpy.data.materials.new(name)
        material.use_nodes = True
    return finish(name, color, roughness, metallic)[0]


def source_materials():
    values = {
        "champagne aluminum": ((.40, .37, .30), .32, .60),
        "shadow bronze": ((.085, .059, .030), .30, .60),
        "warm textured oak": ((.32, .17, .077), .41, 0),
        "ivory display linen": ((.69, .62, .49), .78, 0),
        "terracotta ceramic": ((.42, .123, .058), .34, 0),
        "anodized skylight": ((.62,.63,.59), .34, .34),
        "fern upper": ((.073,.223,.049), .42, 0),
        "fern lower": ((.039,.140,.022), .58, 0),
        "fern ribs": ((.19,.31,.070), .54, 0),
    }
    materials = {mat.name: mat for mat in bpy.data.materials}
    for name, (color, rough, metal) in values.items():
        materials[name] = shade(name, color, rough, metal)
    shade("fabric", (.88,.84,.75), .76)
    for name, roughness in (("store glass",.034),("balustrade",.057),("canopy glass",.070)):
        material=shade(name,(.975,.981,.969),roughness)
        material["vice_blend_alpha"]=.012
    shade("tower glass", (.24,.31,.325), .19, .35)
    shade("tower blue", (.17,.24,.255), .20, .32)
    # Maintain the photographic limestone and plaster maps. Reduce engraved
    # texture depth so polish and broad lighting remain legible at eye height.
    for name, value in (("stone", .055), ("terrazzo", .061), ("granite", .075)):
        tree = materials[name].node_tree
        for node in tree.nodes:
            if node.type == "NORMAL_MAP":
                node.inputs["Strength"].default_value = value
    return materials


def canopy(collection, materials):
    old = bpy.data.objects["Folded glass canopy and textile foils"]
    bpy.data.objects.remove(old, do_unlink=True)
    frame = Assembly("Folded glass canopy and textile foils")
    # Glazing follows an alternating ridge and gutter line. The fabric has
    # its own curved ruled surfaces and spans across the pedestrian street.
    def roof(u, v):
        x = (u-.5)*(16.7+1.8*sin(pi*v)) + .48*sin(tau*v)
        y = -7.+35.2*v + (.8*sin(pi*v))*sin(pi*u)
        z = 12.1+1.15*sin(pi*v)+1.55*sin(pi*u)+.40*sin(tau*v+u*5)
        return x,y,z

    spans, bays = 9, 18
    for j in range(bays):
        v0,v1 = j/bays,(j+1)/bays
        for i in range(spans):
            u0,u1 = i/spans,(i+1)/spans
            a,b,c,d = roof(u0,v0),roof(u1,v0),roof(u1,v1),roof(u0,v1)
            frame.panel((a,b,c,d),.012,"canopy glass")
            frame.line((a,b),.044,"anodized skylight",6)
            frame.line((a,d),.052 if i in (0,4) else .035,"anodized skylight",6)
            if (j+i) % 2 == 0:
                frame.line((a,c),.022,"anodized skylight",5)
            if j == bays-1:
                frame.line((d,c),.044,"anodized skylight",6)
            if i == spans-1:
                frame.line((b,c),.044,"anodized skylight",6)
    for side in (0.,1.):
        frame.line([roof(side,n/42) for n in range(43)],.13,"anodized skylight",10)
        for v in (.07,.29,.54,.79,.95):
            end = roof(side,v)
            foot = ((side*2-1)*7.65,end[1]-1.30,8.73)
            frame.line((foot,end),.155,"anodized skylight",10)
            frame.line((foot,roof(.06 if side == 0 else .94,v+.040)),.072,"steel",8)
            frame.cylinder(foot,.256,.082,"champagne aluminum",16)
    frame.finish(collection,materials)

    fabric = Assembly("Tensioned transverse fabric blades")
    for j in range(10):
        back, belly, crest = [], [], []
        v = .035 + j*.102
        for i in range(41):
            u = i/40
            x,y,z = roof(.035+.93*u,v)
            sweep = (u-.5)*2.95 + 1.30*sin(pi*u)
            depth = .22 + (1.31+.40*sin(j*1.58))*sin(pi*u)**.60
            back.append((x,y+sweep-.60*sin(pi*u),z-.27))
            belly.append((x,y+sweep+.34*sin(pi*u),z-.32-depth*.81))
            crest.append((x,y+sweep+.92*sin(pi*u),z-.28-depth))
        profile = []
        segments = 7
        for a,b,c in zip(back,belly,crest,strict=True):
            a,b,c=map(Vector,(a,b,c))
            profile.extend((1-u)**2*a+2*u*(1-u)*b+u*u*c
                           for u in (k/segments for k in range(segments+1)))
        stride=segments+1
        fabric.add(profile,[
            (i*stride+j,i*stride+j+1,(i+1)*stride+j+1,(i+1)*stride+j)
            for i in range(len(back)-1) for j in range(segments)
        ],"fabric")
        fabric.line(back,.031,"anodized skylight",7)
        fabric.line(crest,.023,"fabric",7)
        for index in (0,10,22,34,40):
            x,y,z = back[index]
            fabric.line(((x,y,z),(x,y-.20,z+.45)),.020,"steel",6)
    item = fabric.finish(collection,materials)
    for polygon in item.data.polygons:
        if item.data.materials[polygon.material_index].name == "fabric":
            polygon.use_smooth = True


def cornice(collection, materials):
    piece = Assembly("Folded aluminum fascia, shadow joints, oak soffits")
    for side in (-1,1):
        for level in (4.25,8.45):
            # A projecting pale sill sits over a tiered, chamfered panel edge.
            # Panel joints and the dark recess are independent of the UV maps.
            for y0,y1 in ((-6.48,17.89),(22.22,28.43)):
                shape = [(5.35,level-.05),(5.24,level-.09),(5.20,level-.24),
                         (5.27,level-.40),(5.48,level-.48),(5.58,level-.39),(5.58,level-.05)]
                if side < 0:
                    shape = list(reversed(shape))
                piece.rings([[(side*x,y,z) for x,z in shape] for y in (y0,y1)],
                            "champagne aluminum")
                for n in range(round((y1-y0)/1.62)):
                    y = y0+.82+n*1.62
                    if y < y1-.05:
                        piece.line(((side*5.24,y,level-.09),(side*5.198,y,level-.24),
                                    (side*5.27,y,level-.40)),.008,"shadow bronze",6)
                for n in range(21):
                    x=side*(5.52+n*.16)
                    piece.box((x,(y0+y1)/2,level-.454),(.107,y1-y0,.042),"warm textured oak")
                piece.box((side*5.39,(y0+y1)/2,level-.464),(.047,y1-y0,.020),"light strip")
    piece.finish(collection,materials)


def boutiques(collection, materials):
    # Recessed fictional display windows fit inside the existing promenade.
    # The existing west wall and collisions behind them stay in place.
    model = Site(materials, {
        collection.name: collection,
        "Collision volumes": bpy.data.collections["Collision volumes"],
    })
    front = Assembly("Deep boutique entries and lit display niches")
    for number,(y,width,title) in enumerate(((-3.12,5.1,"LUMEN"),(4.55,7.4,"PALOMA"),(13.03,6.2,"MARÉE"),
                                            (23.02,8.0,"FORME"))):
        x = -12.30 + .25*(number%2)
        start,end = y-width/2,y+width/2
        front.box((x-1.17,y,1.7),(.12,width-.17,3.25),"ivory display linen" if number%2==0 else "honed green")
        for edge in (start,end):
            front.round_box((x-.44,edge,1.77),(.93,.205,3.62),.074,"shadow bronze")
        front.box((x-.31,y,3.49),(.69,width,.55),"warm textured oak")
        front.box((x+.015,y,3.215),(.10,width-.09,.035),"light strip")
        front.box((x-.44,y,.104),(.98,width,.21),"stone")
        for n in range(1,round(width/1.26)):
            panel_y = start + width*n/round(width/1.26)
            front.box((x-.08,panel_y,1.64),(.126,.038,3.10),"shadow bronze")
        front.panel(((x,start+.14,.23),(x,end-.14,.23),(x,end-.14,3.18),(x,start+.14,3.18)),
                    .015,"store glass")
        for n in range(3):
            item_y=y+(n-1)*width*.23
            front.round_box((x-.65,item_y,.65),(.47,.74,.56),.13,"bronze" if n==1 else "walnut")
            front.cylinder((x-.61,item_y,1.05),.128,.34,"terracotta ceramic" if n!=1 else "painted ivory",24,top=.072)
            front.cylinder((x-.61,item_y,1.27),.095,.12,"terracotta ceramic",24,top=.13)
        model.label(collection.name,title,(x+.049,y,3.49),.285,(pi/2,0,pi/2),"painted ivory")
        model.collider(f"West display bay {number+1}",(x-.55,y,1.7),(1.18,width,3.42))
    front.finish(collection,materials)


def broadleaf(collection, materials):
    rng = Random(54129)
    mesh = Assembly("Layered tropical understory")
    for leaf in range(14):
        angle = leaf*2.39996+rng.uniform(-.22,.22)
        reach,height,width=(rng.uniform(.34,.80),rng.uniform(.37,.91),rng.uniform(.105,.21))
        direction = Vector((cos(angle),sin(angle),0))
        across=Vector((-sin(angle),cos(angle),0))
        def leaf_point(t,u):
            bend = sin(pi*t)
            mid=direction*(reach*t**1.13)
            mid.z=height*(1.58*t-.76*t*t)
            width_at=width*max(.005,sin(pi*t))**.74
            return mid+across*(u*width_at)+Vector((0,0,-.072*u*u*bend+.025*u*sin(t*8)))
        for i in range(15):
            t0,t1=i/15,(i+1)/15
            for n in range(6):
                u0,u1=n/3-1,(n+1)/3-1
                mesh.quad(tuple(leaf_point(t,u) for t,u in ((t0,u0),(t1,u0),(t1,u1),(t0,u1))),
                          "fern upper" if n >= 2 else "fern lower")
        mesh.line([leaf_point(n/12,0)+Vector((0,0,.004)) for n in range(13)],.0037,"fern ribs",5)
    base = mesh.finish(collection,materials)
    for face in base.data.polygons:
        face.use_smooth=True
    # Replace the broad geometric leaf clumps in the original planter layouts.
    # Keep their unique placement and linked meshes for the world handoff.
    for obj in list(bpy.context.scene.objects):
        if obj.name.startswith("Understory leaves") and obj.type=="MESH":
            obj.data=base.data
            obj.scale*=rng.uniform(.73,1.20)
    bpy.data.objects.remove(base,do_unlink=True)
    for obj in bpy.context.scene.objects:
        if obj.name.startswith("Pinnate palm") and obj.type=="MESH":
            obj.scale.x*=1.23
            obj.scale.y*=1.23


def street_wall(collection, materials):
    # Set behind the existing viaduct and arcade boundary. These are visible
    # public street elevations with mass and recesses, inside the old city envelope.
    wall=Assembly("North street frontage, pilasters and deep window bays")
    styles=((-11.8,17.4,7.25,3.18),(5.1,15.8,8.10,3.94),(21.7,15.5,7.04,3.20))
    for index,(x,width,height,pitch) in enumerate(styles):
        front=40.66+(.58 if index==1 else 0)
        wall.box((x,front+2.25,height*.5),(width,4.1,height),"plaster")
        wall.round_box((x,front+.4,height+.10),(width+.35,2.4,.36),.13,"champagne aluminum")
        wall.round_box((x,front-.25,3.64),(width+.16,.75,.26),.09,"granite")
        count=int(width/pitch)
        for n in range(count):
            center=x+(n-(count-1)/2)*pitch
            wall.box((center,front-.03,2.04),(pitch-.39,.14,3.00),"tower glass")
            wall.box((center,front+.05,height-1.45),(pitch-.43,.18,1.72),"tower blue")
            for u in (-.50,0,.50):
                wall.box((center+u*(pitch-.29),front-.18,2),(.065,.17,3.04),"shadow bronze")
            wall.round_box((center-pitch*.5,front-.10,2.02),(.29,.68,3.80),.11,"granite")
            wall.box((center,front-.31,.56),(pitch-.35,.34,.12),"stone")
        wall.box((x,front-.28,4.32),(width,.31,.11),"warm textured oak")
    wall.finish(collection,materials)


def daylight(scene):
    sun=bpy.data.objects["Florida sun"]
    sun.rotation_euler=Vector((.43,.43,-.79)).normalized().to_track_quat("-Z","Y").to_euler()
    sun.data.energy=3.35
    sun["vice_intensity"]=3.35
    sun.data.color=(1,.970,.918)
    sun.data.angle=.00935
    scene.world.node_tree.nodes.get("Background").inputs["Strength"].default_value=1.23
    scene.world["vice_daylight_strength"]=1.23
    scene.cycles.samples=40
    scene.render.resolution_x,scene.render.resolution_y=1280,720


def bake_probes(scene, engine):
    sys.path.insert(0,str(engine/"tools"/"render_reference"))
    from bake_probe import bake
    original = scene.camera
    probe_camera = bpy.data.objects.new("Reflection bake camera",original.data.copy())
    scene.collection.objects.link(probe_camera)
    probe_camera.rotation_mode="QUATERNION"
    scene.camera=probe_camera
    saved=(scene.render.resolution_x,scene.render.resolution_y,scene.render.image_settings.file_format,
           scene.render.image_settings.color_depth,scene.render.image_settings.color_mode)
    scene.render.image_settings.file_format="OPEN_EXR"
    scene.render.image_settings.color_depth="32"
    scene.render.image_settings.color_mode="RGBA"
    scene.cycles.use_denoising=False
    scene.cycles.samples=32
    group = bpy.data.collections["Reference arcade"]
    with TemporaryDirectory(prefix="brickell-radiance-") as tmp:
        root=Path(tmp)
        for name,point,bounds in (
            ("South gallery daylight",(-5.7,4.1,2.80),(6.1,11.8,4.3)),
            ("Caliza reflection volume",(8.2,1.25,2.12),(4.3,7.6,2.45)),
        ):
            # The generic baker accepts VICE Y-up coordinates.
            x,y,z=point
            folder=root/name
            folder.mkdir()
            hdr=folder/"radiance.hdr"
            bake(scene,(x,z,-y),folder,hdr,128)
            image=bpy.data.images.load(str(hdr))
            image.name=name
            image.use_fake_user=True
            image.pack()
            marker=bpy.data.objects.new(name,None)
            group.objects.link(marker)
            marker.location=point
            marker["vice_probe_image"]=image.name
            marker["vice_probe_half_extents"]=bounds
            marker["vice_probe_blend"]=1.16
    scene.camera=original
    bpy.data.objects.remove(probe_camera,do_unlink=True)
    (scene.render.resolution_x,scene.render.resolution_y,scene.render.image_settings.file_format,
     scene.render.image_settings.color_depth,scene.render.image_settings.color_mode)=saved
    scene.cycles.samples=40
    scene.cycles.use_denoising=True


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine-source",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--without-probes",action="store_true")
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    scene=bpy.context.scene
    group=bpy.data.collections.new("Reference arcade")
    scene.collection.children.link(group)
    mats=source_materials()
    canopy(bpy.data.collections["Canopy"],mats)
    cornice(group,mats)
    boutiques(group,mats)
    broadleaf(group,mats)
    street_wall(group,mats)
    daylight(scene)
    if not args.without_probes:
        bake_probes(scene,args.engine_source.resolve())
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(args.output.resolve()),compress=True)


if __name__=="__main__":
    main()
