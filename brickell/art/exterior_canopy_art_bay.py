"""Original standalone exterior light-and-silhouette study, never a game world."""

from argparse import ArgumentParser
from math import atan, cos, pi, sin, tau
from pathlib import Path
from random import Random
import sys

BAY_NAME="Standalone canopy exterior art bay"
TRIANGLE_LIMIT=36_000
PALETTE={
    "porcelain ribs": ((.71,.72,.69), .47, .21, None),
    "dark thin grid": ((.110,.142,.159), .48, .38, None),
    "subtle clear roof": ((.44,.64,.75), .095, .035, .045),
    "bridge guard glass": ((.45,.62,.67), .105, .027, .084),
    "sculpted pale diagonals": ((.68,.70,.65), .51, .12, None),
    "broad graphite soffit": ((.060,.076,.093), .55, .22, None),
    "soffit bevel": ((.090,.106,.113), .62, .16, None),
    "gallery backing": ((.040,.062,.072), .55, .15, None),
    "shadowed blue glazing": ((.087,.138,.171), .17, .21, .16),
    "muted gallery glow": ((.59,.392,.218), .55, .0, None),
    "recess flange": ((.119,.119,.103), .38, .56, None),
    "silver foil edge": ((.48,.56,.60), .39, .47, None),
    "slim dark mullion": ((.087,.121,.134), .49, .45, None),
    "smoked outside reflection": ((.037,.079,.104), .20, .25, None),
    "closed warm shop light": ((.52,.315,.164), .43, .11, None),
    "diffuse honey lens": ((.74,.46,.24), .49, .02, None),
    "stone trim": ((.42,.427,.382), .72, .02, None),
    "shadow soil": ((.036,.033,.018), .85, .01, None),
    "paving deck": ((.14,.154,.166), .77, .01, None),
    "asphalt stage": ((.070,.080,.090),.89,.0,None),
    "palm stem": ((.231,.182,.116), .69, .01, None),
    "leaf dark": ((.029,.076,.025), .56, .0, None),
    "leaf green": ((.052,.146,.042), .62, .0, None),
    "leaf sunlit": ((.115,.221,.062), .60, .0, None),
}
WIDE=((0,-16.1,1.65),(.6,47.9,24.),17.75)
CLOSE=((.42,-11.6,1.82),(-.27,35.5,23.6),17.4)


def roof_point(x,y):
    # Broad low asymmetric lift with a slight angular shallow fold, separated
    # from the curved ribs rather than hidden by opaque textile strips.
    u=x/14.8
    v=(y-7.45)/10.5
    return (x,y,17.47 + (.75+.63*sin(pi*max(0,min(v,1))))*(1-u*u)
            + .40*abs(u+.12) + .34*u + .62*v)


def bridge_edges():
    # One closed visual crossing envelope. The apparent gallery is a shallow
    # studio backdrop with no room plan, opening, traversal or collision.
    return {"north_near":2.4,"depth":4.8,"soffit_bottom":4.42,
            "deck_top":5.52,"gallery_cap":8.39,"guard_top":9.19,"truss_top":8.83}


def grid_fractions():
    return tuple(-14.8+29.6*i/12 for i in range(13)), tuple(7.45+10.5*i/6 for i in range(7))


def options(scene, view, treatment):
    import bpy
    from mathutils import Vector

    location,aim,lens= WIDE if view=="wide" else CLOSE
    data=bpy.data.cameras.new("Exterior-only "+view)
    data.sensor_fit="VERTICAL"
    data.sensor_width=36
    data.sensor_height=20.25
    data.lens=lens
    data.clip_start=.07
    data.clip_end=180
    cam=bpy.data.objects.new(data.name,data)
    scene.collection.objects.link(cam)
    cam.location=location
    cam.rotation_euler=(Vector(aim)-cam.location).to_track_quat("-Z","Y").to_euler()
    scene.camera=cam
    scene.render.resolution_x=1120
    scene.render.resolution_y=630
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG"
    scene.render.image_settings.color_mode="RGB"
    scene.render.film_transparent=False
    scene.render.use_compositing=False
    scene.render.use_sequencer=False
    scene.view_settings.view_transform="AgX"
    scene.view_settings.look="None"
    scene.view_settings.exposure=.45 if treatment=="day" else .63
    scene.render.engine="CYCLES"
    scene.cycles.device="CPU"
    scene.cycles.seed=619
    scene.cycles.samples=40
    scene.cycles.max_bounces=6
    scene.cycles.transparent_max_bounces=12
    scene.cycles.use_denoising=False

    world=bpy.data.worlds.new("Exterior illustration "+treatment)
    world.use_nodes=True
    bg=world.node_tree.nodes["Background"]
    if treatment=="day":
        sky=world.node_tree.nodes.new("ShaderNodeTexSky")
        sky.sky_type="NISHITA"
        sky.sun_elevation=.74
        sky.sun_rotation=2.24
        sky.sun_disc=False
        world.node_tree.links.new(sky.outputs["Color"],bg.inputs["Color"])
        bg.inputs["Strength"].default_value=.40
    else:
        bg.inputs["Color"].default_value=(.135,.260,.56,1)
        bg.inputs["Strength"].default_value=.33
    scene.world=world

    def light(kind, name, at, to, energy, color, softness):
        light=bpy.data.lights.new(name,kind)
        light.energy=energy
        light.color=color
        ob=bpy.data.objects.new(name,light)
        scene.collection.objects.link(ob)
        ob.location=at
        ob.rotation_euler=(Vector(to)-ob.location).to_track_quat("-Z","Y").to_euler()
        if kind=="SUN":
            light.angle=softness
        elif kind=="AREA":
            light.shape="RECTANGLE"
            light.size,light.size_y=softness,softness*.6

    if treatment=="day":
        light("SUN","Illustration day sun",(-7,-18,23),(0,4,0),2.3,(1,.93,.84),.074)
    else:
        cfg=bridge_edges()
        light("AREA","Illustration warm pavement pool",(4.,3.03,cfg["soffit_bottom"]-.06),
              (4.,2.44,0),560,(1,.72,.43),2.45)
        light("AREA","Illustration glazed facade warm spill",(-12.8,5.2,3.8),
              (-10.2,4.2,.3),480,(1,.59,.32),4.4)
    return cam


def generate(scene):
    import bpy
    from mathutils import Vector

    path=str(Path(__file__).resolve().parent)
    if path not in sys.path:
        sys.path.insert(0,path)
    from geometry import Assembly

    if scene.objects:
        raise ValueError("Use a fresh standalone scene, not a populated game scene")
    kits=[]
    meshes=bpy.data.collections.new("Static-only exterior study meshes")
    scene.collection.children.link(meshes)

    def section(art, points, half_width, half_height, axis, material):
        guide=Vector(axis)
        pts=list(map(Vector,points))
        rings=[]
        for i,p in enumerate(pts):
            direction=(pts[min(len(pts)-1,i+1)]-pts[max(0,i-1)]).normalized()
            side=(guide-direction*guide.dot(direction)).normalized()
            up=direction.cross(side).normalized()
            assert side.length>.99 and up.length>.99
            rings.append([p+side*u*half_width+up*v*half_height
                          for u,v in ((-1,-1),(1,-1),(1,1),(-1,1))])
        art.rings(rings,material)

    xs,ys=grid_fractions()
    glazing=Assembly("Canopy study | daylight-visible glass field")
    lattice=Assembly("Canopy study | fine dark cross-grid")
    ribs=Assembly("Canopy study | pale bowed transverse ribs and rim")
    for j,y in enumerate(ys[:-1]):
        for i,x in enumerate(xs[:-1]):
            q=(roof_point(x+.029,y+.033),roof_point(xs[i+1]-.029,y+.033),
               roof_point(xs[i+1]-.029,ys[j+1]-.033),roof_point(x+.029,ys[j+1]-.033))
            glazing.panel(q,.023,"subtle clear roof")
    for x in xs[1:-1]:
        section(lattice,[roof_point(x,y) for y in ys],.042,.068,(1,0,0),"dark thin grid")
    for j,y in enumerate(ys):
        stations=[-14.8+29.6*i/28 for i in range(29)]
        points=[roof_point(x,y+.19*sin(pi*(x+14.8)/29.6)) for x in stations]
        section(ribs,points,.139 if j else .231,.228 if j else .263,(0,1,0),"porcelain ribs")
        if 0<j<len(ys)-1:
            section(lattice,[roof_point(x,y+.875) for x in xs],.047,.060,(0,1,0),"dark thin grid")
    for x in (xs[0],xs[-1]):
        section(ribs,[roof_point(x,y) for y in ys],.165,.203,(1,0,0),"porcelain ribs")
    kits.extend([glazing,lattice,ribs])

    bridge=Assembly("Canopy study | single bridge shell and unified diagonals")
    guard=Assembly("Canopy study | visibly transparent bridge guard")
    gallery=Assembly("Canopy study | closed fictional gallery backdrop")
    cfg=bridge_edges()
    y=cfg["north_near"]
    width=30.3
    x0,x1=-width/2,width/2
    deck,bottom=cfg["deck_top"],cfg["soffit_bottom"]
    top,cap,upper=cfg["truss_top"],cfg["gallery_cap"],cfg["guard_top"]
    far=y+cfg["depth"]
    # Cross-section steps back into a graphite belly. There is just one
    # connected lower hull, not two crossing tiers or a second visible deck.
    # Ring normal is +X: use consistent Y/Z winding on both ends.
    yz=((y,bottom+.27),(y+.63,bottom),(far-.31,bottom),
        (far,deck-.60),(far,deck),(y,deck))
    bridge.rings([[(x,t,h) for t,h in yz] for x in (x0,x1)],"broad graphite soffit")
    bridge.box((0,y+.037,bottom+.35),(width,.065,.087),"soffit bevel")
    bridge.box((0,y-.023,deck-.045),(width,.11,.15),"silver foil edge")
    for x in (x0,x1):
        bridge.box((x,y+cfg["depth"]/2,deck+.2),(.25,cfg["depth"],.48),
                   "broad graphite soffit")
    row=y+.14
    # Tapered chamfered members give a real sunlit and shaded return on both
    # sides of the same pale W, instead of treating it as a thin decorative line.
    def diagonal(a,b):
        start,end=Vector((a[0],row,a[1])),Vector((b[0],row,b[1]))
        normal=(end-start).normalized().cross(Vector((0,1,0))).normalized()
        face=Vector((0,1,0))
        sections=[]
        for t,h in ((0,.281),(.12,.315),(.83,.302),(1,.267)):
            circum=((-1,-.79),(-.75,-1),(.75,-1),(1,-.79),
                    (1,.79),(.75,1),(-.75,1),(-1,.79))
            sections.append([start.lerp(end,t)+face*u*.215+normal*v*h for u,v in circum])
        bridge.rings(sections,"sculpted pale diagonals")
    section(bridge,[(x0,row,top),(x1,row,top)],.185,.136,(0,1,0),
            "sculpted pale diagonals")
    for k in range(4):
        a=x0+k*width/4
        b=x0+(k+.5)*width/4
        c=x0+(k+1)*width/4
        diagonal((a,top-.07),(b,deck+.06))
        diagonal((b,deck+.06),(c,top-.07))

    def pane(art,a,b,along,lo,hi,surface):
        art.panel(((a,along,lo),(b,along,lo),(b,along,hi),(a,along,hi)),.021,surface)

    # Brightness is deliberately localized in the shallow scenic backing. The
    # closed rear plane is non-interactive; no real shops or passage represented.
    lintel_y=y+3.08
    gallery.box((0,lintel_y+.81,(deck+cap)/2),(width-.4,.10,cap-deck),"gallery backing")
    gallery.box((0,lintel_y+.47,cap-.06),(width-.38,1.0,.15),"gallery backing")
    for i in range(20):
        a=x0+.16+i*(width-.32)/20
        b=x0+.16+(i+1)*(width-.32)/20
        pane(gallery,a+.053,b-.053,lintel_y,deck+.17,cap-.16,"shadowed blue glazing")
        gallery.box((a,lintel_y,(deck+cap)/2),(.041,.062,cap-deck-.22),"slim dark mullion")
        if i in (2,3,8,12,16,18):
            gallery.box(((a+b)/2,lintel_y+.35,cap-.31),
                        (.60 if i%2==0 else .93,.05,.041),"muted gallery glow")
        if i in (4,15):
            gallery.box(((a+b)/2,lintel_y+.34,deck+.78),(.33,.04,.42),"muted gallery glow")

        # The eye can see through both the near lower glass and a separate
        # thin high field above the visual gallery volume.
        pane(guard,a+.044,b-.044,y+.66,deck+.10,deck+1.26,"bridge guard glass")
        pane(guard,a+.044,b-.044,y+.72,top+.07,upper,"bridge guard glass")
        if i%2==0:
            bridge.box((a,y+.66,deck+.68),(.047,.058,1.18),"slim dark mullion")
            bridge.box((a,y+.72,(top+upper+.07)/2),(.038,.053,upper-top-.07),"slim dark mullion")
    for h,yy in ((deck+1.27,y+.66),(upper,y+.72)):
        section(bridge,[(x0+.13,yy,h),(x1-.13,yy,h)],.023,.028,(0,1,0),"silver foil edge")
    soffit_detail=Assembly("Canopy study | recessed warm soffit lenses")
    for x in (-11.3,-9.6,-7.44,7.46,9.53,11.15):
        for dy in (.82,3.43):
            soffit_detail.cylinder((x,y+dy,bottom-.009),.085,.022,"recess flange",12)
            soffit_detail.cylinder((x,y+dy,bottom-.025),.052,.020,"diffuse honey lens",12)
    kits.extend([bridge,guard,gallery,soffit_detail])

    context=Assembly("Canopy study | exterior-only silver and smoked returns")
    for side in (-1,1):
        x=side*(15.76 if side<0 else 15.54)
        context.box((x+side*1.03,20,12.84),(1.72,54.6,25.68),"slim dark mullion")
        levels=(.53,4.66,9.11,12.55,17.17,21.44) if side<0 else (.51,4.42,8.55,12.68,17.37,21.87)
        for j,z0 in enumerate(levels):
            band_length=54.2 if j>0 else 40.6
            front=20.6 if j>0 else 17.4
            context.box((x,front,z0+.17),(.40,band_length,.35),"silver foil edge")
            context.box((x-side*.205,front,z0+.37),(.034,band_length,.040),"slim dark mullion")
            for i in range(10):
                y0=-5.+i*5.40
                context.box((x+side*.08,y0+2.55,z0+1.57),
                            (.14,5.09,2.61 if j>0 else 2.55),
                            "smoked outside reflection")
                if j==0 and i in (1,2,3,5,6):
                    context.box((x-side*.006,y0+2.24,1.64),(.048,3.48,1.94),
                                "closed warm shop light")
    towers=Assembly("Canopy study | rounded distant lateral silhouettes")
    for cx,cy,height,width,depth,count in ((-24.1,33.5,63,12.8,15.0,20),
                                          (24.9,35.6,71,15.4,16.7,23),
                                          (34.7,48.9,64,11.2,12.3,19)):
        z0=25.1
        towers.round_box((cx,cy,(height+z0)/2),(width-.55,depth-.72,height-z0),
                         min(width,depth)*.31,"smoked outside reflection",.16)
        for i in range(count):
            t=(i+.3)/count
            taper=max(0,5*(t-.80))
            towers.round_box((cx+(.17 if cx>0 else -.16)*t,cy,z0+t*(height-z0)),
                             (width+.31-.85*taper,depth+.35-.68*taper,.14),
                             min(width,depth)*.32-.43*taper,"silver foil edge",.023)
    kits.extend([context,towers])
    ground=Assembly("Canopy study | fictional open foreground")
    ground.box((0,18,-.38),(44,80,.64),"paving deck")
    ground.box((0,19,-.056),(17.8,78,.112),"asphalt stage")
    landscape=Assembly("Canopy study | long layered ornamental edge")
    for side in (-1,1):
        x=side*12.9
        for y,length in ((-4.6,11.5),(7.0,8.1),(17.0,7.9)):
            landscape.round_box((x,y,.23),(2.08,length,.50),.333,"stone trim",.034)
            landscape.round_box((x,y,.505),(1.88,length-.12,.069),.303,"shadow soil",.014)
        rng=Random(203 if side<0 else 541)
        for i in range(47):
            y=-10.+.61*i+rng.uniform(-.22,.22)
            px=x+rng.uniform(-.67,.67)
            for j in range(5):
                angle=tau*j/5+rng.uniform(-.34,.34)
                c,w=cos(angle),sin(angle)
                length=rng.uniform(.26,.72)
                hz=rng.uniform(.17,.63)
                stem=(px,y,.541)
                tip=(px+c*length,y+w*length,.61+hz*.31)
                spine=(px+c*length*.52,y+w*length*.52,.55+hz)
                for sgn in (-1,1):
                    seam=(spine[0]-w*.112*sgn,spine[1]+c*.112*sgn,spine[2]-.037)
                    pts=(stem,spine,tip,seam)
                    landscape.quad(pts if sgn==-1 else pts[::-1],
                                   ("leaf green","leaf dark","leaf sunlit")[(i+j)%3])
        for i,(dy,h) in enumerate(((-7.4,6.3),(-3.35,4.3),(1.9,5.7),(9.6,7.65),(14.6,5.1))):
            y=dy+.95*side
            x0=x+(i%2-.5)*.7
            height=h+(0.75 if side==1 and i%2==1 else 0)
            dr=side*(.24+.085*i)
            section(landscape,[(x0,y,.54),(x0+dr*.38,y+.05,height*.55),
                               (x0+dr,y+.29,height)],.092,.079,(0,1,0),"palm stem")
            for k in range(10):
                angle=tau*k/10+rng.uniform(-.32,.32)
                nx,ny=cos(angle),sin(angle)
                length=rng.uniform(1.21,2.18)
                points=[(x0+dr+length*f*nx,y+.29+length*f*ny,
                         height+length*(.35*sin(pi*f)-.29*f*f))
                        for f in (0,.20,.41,.62,.81,1)]
                section(landscape,points,.024,.019,(0,0,1),"leaf green")
                for j in range(1,7):
                    f=(j-.22)/7
                    zz=height+length*(.35*sin(pi*f)-.29*f*f)
                    q=(x0+dr+length*f*nx,y+.29+length*f*ny,zz)
                    for d in (-1,1):
                        l=.51+.18*sin(pi*f)
                        r=(q[0]+l*(.38*nx-d*ny),q[1]+l*(.38*ny+d*nx),zz-.26)
                        c=(q[0]+.12*nx,q[1]+.12*ny,zz+.019)
                        landscape.add([q,c,r],[(0,1,2) if d<0 else (0,2,1)],
                                      ("leaf green","leaf dark","leaf sunlit")[k%3])
    kits.extend([ground,landscape])

    triangle_count=sum(len(f)-2 for art in kits for f in art.faces)
    if triangle_count>TRIANGLE_LIMIT:
        raise ValueError("Standalone scenic geometry above review budget")
    materials={}
    for key,(rgb,rough,metal,alpha) in PALETTE.items():
        m=bpy.data.materials.new("Standalone canopy | "+key)
        m.use_nodes=True
        m.diffuse_color=(*rgb,alpha if alpha is not None else 1.)
        bsdf=m.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value=(*rgb,1.)
        bsdf.inputs["Roughness"].default_value=rough
        bsdf.inputs["Metallic"].default_value=metal
        if alpha is not None:
            bsdf.inputs["Alpha"].default_value=alpha
            m["vice_surface"]="architectural_glass"
            m["vice_blend_alpha"]=alpha
        emission={"closed warm shop light":.4,"diffuse honey lens":1.15,
                  "muted gallery glow":.64}
        if key in emission:
            bsdf.inputs["Emission Color"].default_value=(.75,.40,.16,1)
            bsdf.inputs["Emission Strength"].default_value=emission[key]
        materials[key]=m
    for kit in kits:
        kit.finish(meshes,materials)["vice_exterior_study_only"]=True
    return meshes,triangle_count


def main():
    import bpy

    parser=ArgumentParser(description=__doc__)
    parser.add_argument("--view",choices=("wide","close"),default="wide")
    parser.add_argument("--treatment",choices=("day","blue"),default="day")
    parser.add_argument("--output",type=Path)
    parser.add_argument("--capture",type=Path)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    if not (args.output or args.capture):
        parser.error("Provide --output or --capture for the standalone study")
    for p,suffix in ((args.output,".blend"),(args.capture,".png")):
        if p and (p.exists() or p.suffix!=suffix or not p.resolve().parent.is_dir()):
            parser.error(f"Use a new {suffix} output in an existing directory")
    scene=bpy.data.scenes.new(BAY_NAME)
    bpy.context.window.scene=scene
    kits,total=generate(scene)
    options(scene,args.view,args.treatment)
    print(f"Standalone visual study only: {len(kits.objects)} objects, {total} triangles",
          flush=True)
    if args.output:
        bpy.ops.wm.save_as_mainfile(filepath=str(args.output.resolve()))
    if args.capture:
        scene.render.filepath=str(args.capture.resolve())
        bpy.ops.render.render(write_still=True)


if __name__=="__main__":
    main()
