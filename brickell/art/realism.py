"""Fit out and weather the existing Brickell block at gameplay scale."""
import argparse
import hashlib
import json
from math import cos, pi, radians, sin, tau
from pathlib import Path
from random import Random
import sys

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
from author import Site
from geometry import Assembly
from reference_arcade import shade
from transit_surfaces import rescale_uv

GROUP = "Brickell street realism"
PODIUM = "Eighth Street | limestone plinth, recessed glazing"


def scan_surfaces(scratch):
    manifest = json.loads((Path(__file__).resolve().parents[1]/"realism-textures.json").read_text())
    images = {}
    assignments = (
        ("asphalt","asphalt_02",4.2,0.86),
        ("granite","concrete_pavement",4.7,0.78),
        ("stone","concrete_pavement",5.4,0.66),
        ("transit concrete","concrete",3.8,0.64),
        ("transit boardform","concrete",3.2,0.82),
        ("salt limestone edge","white_plaster_02",1.8,0.58),
        ("promenade warm plaster","white_plaster_02",2.9,0.68),
        ("plaster","white_plaster_02",3.2,0.47),
        ("transit aluminum","metal_plate",2.1,0.46),
    )
    for material, scan, size, relief in assignments:
        mat = bpy.data.materials[material]
        rescale_uv(mat,size)
        tree = mat.node_tree
        shader = tree.nodes.get("Principled BSDF")
        for suffix, socket in (("Diffuse","Base Color"),("nor_gl","Normal"),("Rough","Roughness")):
            key, = (k for k in manifest if k.startswith(f"{scan}-{suffix}."))
            if key not in images:
                path = scratch/key
                if hashlib.sha256(path.read_bytes()).hexdigest() != manifest[key]["sha256"]:
                    raise ValueError(f"Texture checksum mismatch: {path}")
                images[key] = bpy.data.images.load(str(path),check_existing=True)
                if suffix != "Diffuse":
                    images[key].colorspace_settings.name = "Non-Color"
                images[key].pack()
            pin = shader.inputs[socket]
            for link in list(pin.links):
                tree.links.remove(link)
            node = tree.nodes.new("ShaderNodeTexImage")
            node.image = images[key]
            if socket == "Normal":
                normal = tree.nodes.new("ShaderNodeNormalMap")
                normal.inputs["Strength"].default_value = relief
                tree.links.new(node.outputs["Color"],normal.inputs["Color"])
                tree.links.new(normal.outputs["Normal"],pin)
            else:
                tree.links.new(node.outputs["Color"],pin)
    for name, rough, alpha in (("store glass",.076,.092),("balustrade",.112,.066)):
        mat = bpy.data.materials[name]
        mat["vice_surface"] = "architectural_glass"
        mat["vice_blend_alpha"] = alpha
        inputs = mat.node_tree.nodes.get("Principled BSDF").inputs
        inputs["Base Color"].default_value = (.83,.91,.89,1)
        inputs["Roughness"].default_value = rough
        inputs["Transmission Weight"].default_value = 1
        inputs["IOR"].default_value = 1.49


def site_palette():
    for name,rgb,rough,metal in (
        ("repair tar",(.029,.026,.022),.89,0),
        ("gutter silt",(.109,.097,.076),.92,0),
        ("weathered marking",(.54,.50,.41),.79,0),
        ("traffic amber coat",(.64,.27,.025),.67,.02),
        ("street bronze",(.122,.083,.052),.39,.63),
        ("powder coated street steel",(.054,.064,.062),.70,.10),
        ("parked bicycle cream",(.38,.344,.271),.47,.35),
        ("bench ipe",(.145,.104,.069),.62,0),
        ("terrazzo limestone",(.39,.345,.286),.54,0),
        ("navy linen",(.052,.085,.109),.94,0),
        ("market rust",(.31,.095,.051),.66,0),
        ("market produce yellow",(.54,.223,.018),.62,0),
        ("market produce green",(.114,.219,.028),.72,0),
        ("warm shade cloth",(.68,.54,.375),.96,0),
        ("lobby travertine",(.44,.38,.287),.75,0),
        ("window curtain pearl",(.48,.45,.39),.94,0),
        ("window amber bounce",(.54,.29,.115),.84,0),
        ("window neutral bounce",(.45,.48,.43),.88,0),
        ("window cool bounce",(.24,.34,.51),.85,0),
        ("coontie mature",(.043,.175,.078),.74,0),
        ("buttonwood silver",(.145,.213,.163),.77,0),
        ("buttonwood shadow",(.067,.134,.093),.74,0),
        ("sea grape new",(.101,.225,.083),.72,0),
    ):
        shade(name,rgb,rough,metal)
    for name,color,strength in (
        ("window amber bounce",(1,.614,.311),.64),
        ("window neutral bounce",(1,.879,.695),.50),
        ("window cool bounce",(.33,.56,1),.40),
    ):
        shader=bpy.data.materials[name].node_tree.nodes.get("Principled BSDF")
        shader.inputs["Emission Color"].default_value = (*color,1)
        shader.inputs["Emission Strength"].default_value = strength
    for name in ("coontie mature","buttonwood silver","buttonwood shadow","sea grape new"):
        bpy.data.materials[name]["vice_surface"] = "thin_foliage"
    return {mat.name:mat for mat in bpy.data.materials}


def edit_faces(name, predicate, move=None):
    obj, = (obj for obj in bpy.context.scene.objects if obj.name.startswith(name))
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    materials = [m.name for m in mesh.materials]
    remove = [face for face in bm.faces if predicate(face,materials[face.material_index])]
    bmesh.ops.delete(bm,geom=remove,context="FACES")
    if move:
        move(bm,materials)
    bm.to_mesh(mesh)
    mesh.update()
    bm.free()


def downlight(site,name,point,toward,color,power,reach,half_degrees=40,night=True):
    data = bpy.data.lights.new(name,"SPOT")
    data.color = color
    data.energy = power*45
    data.spot_size = radians(half_degrees*2)
    data.spot_blend = .54
    data.shadow_soft_size = .20
    obj = bpy.data.objects.new(name,data)
    site.collection("Lighting").objects.link(obj)
    obj.location = point
    obj.rotation_euler = (Vector(toward)-Vector(point)).to_track_quat("-Z","Y").to_euler()
    obj["vice_intensity"] = power
    obj["vice_range"] = reach
    if night:
        obj["vice_light_profile"] = "after_dark"


def ground_floor(site):
    def old_infill(face,mat):
        pos = face.calc_center_median()
        return pos.z < 3.58 and pos.y < 2.90 and mat in {
            "transit window shadow","warm textured oak","honed green","transit milk glass"
        }
    edit_faces(PODIUM,old_infill)
    rng = Random(2085)
    for name, left, right, front, market in (
        ("Eighth Street Market",43.68,56.28,-.77,True),
        ("Biscayne residence lobby",63.94,75.62,.15,False),
    ):
        art = site.batch(GROUP,name+" | storefront and individually furnished lobby")
        center = (left+right)/2
        depth = 1.52-front
        width = right-left
        art.box((center,(front+1.54)/2,.011),(width,depth,.024),"stone" if market else "terrazzo limestone")
        art.box((center,1.54,1.88),(width,.084,3.65),
                "promenade warm plaster" if market else "lobby travertine")
        for x in (left,right):
            art.box((x,(front+1.52)/2,1.70),(.14,depth,3.40),"transit concrete")
        for z in (.135,3.44):
            art.round_box((center,front,z),(width,.16,.12),.055,"transit aluminum")
        for bay in range(7):
            span = width/7
            a = left+bay*span
            x = a+span/2
            art.box((a,front,1.79),(.063,.144,3.35),"street bronze")
            art.quad(((a+.045,front,.20),(a+span-.045,front,.20),
                      (a+span-.045,front,3.34),(a+.045,front,3.34)),"store glass")
            art.box((x,front+.061,.239),(span-.095,.063,.065),"brushed nickel")
        site.collider(name+" glazed frontage",(center,front,1.71),(width,.12,3.42))
        for x in (left+.85,center,right-.85):
            art.box((x,(front+1.44)/2,3.48),(.88,.18,.025),"transit milk glass")
            downlight(site,name+f" pendant {x:.2f}",(x,front+.88,3.32),(x,front+1,.55),
                      (1,.78,.56) if market else (1,.87,.73),5.05,6.0,48,False)
        if market:
            for i,x in enumerate((left+1.23,left+3.32,center+.39,right-1.25)):
                art.round_box((x,.78,.48),(1.35,.68,.96),.10,"warm textured oak")
                art.box((x,.75,.97),(1.24,.61,.055),"market rust")
                for row in range(3):
                    for col in range(7):
                        color = ("market produce green","market produce yellow","market rust")[i%3]
                        art.cylinder((x-.48+col*.16,.54+row*.18,1.034+rng.random()*.038),
                                     .048,.078,color,9,top=.037)
                art.box((x,1.403,1.44),(1.41,.116,.042),"street bronze")
                for j in range(7):
                    art.cylinder((x-.53+j*.176,1.378,1.57),.056,.225,
                                 "promenade record blue" if (i+j)%3 else "market rust",12,top=.043)
            art.box((center,1.479,2.41),(4.10,.031,.34),"market rust")
            site.label(GROUP,"MARKET  /  PRODUCE",(center,1.445,2.35),.174,(pi/2,0,0),"directory map cream")
        else:
            for x in (left+1.9,left+4.0,right-2.10):
                art.round_box((x,1.04,.39),(1.60,.64,.32),.139,"navy linen",.040)
                art.round_box((x,1.293,.65),(1.59,.19,.56),.079,"navy linen",.037)
                art.round_box((x,.47,.42),(.77,.42,.066),.13,"honed green")
                art.cylinder((x+.19,.47,.49),.052,.13,"glazed sea green",16,top=.058)
                art.box((x,1.48,2.31),(1.34,.048,.76),"market rust")
            art.round_box((right-4.16,.89,.49),(1.28,.51,.97),.07,"lobby travertine")
            art.box((right-4.16,.898,.996),(1.37,.58,.041),"honed green")


def apartment_fronts(site):
    def old_panes(face,mat):
        pos = face.calc_center_median()
        return (4.62 < pos.z < 20.04 and 1.53 < pos.y < 1.614
                and mat in {"transit window","transit window lit","transit window shadow"}
                and face.calc_area() < 6.05)
    def recess(bm, mats):
        for vertex in bm.verts:
            if (abs(vertex.co.y-1.60) < 1e-4 and 4.58 <= vertex.co.z <= 20.07 and
                any(mats[face.material_index]=="transit window shadow" for face in vertex.link_faces)):
                vertex.co.y = 4.07
    edit_faces(PODIUM,old_panes,recess)
    for i,(left,right) in enumerate(((43.4,56.6),(63.65,75.9))):
        rng = Random(1081+i*23)
        art = site.batch(GROUP,f"Residential frontages | occupied rooms tower {i+1}")
        cells = 7 if right-left > 13 else 6
        span = (right-left-1.57)/cells
        for level in range(5):
            z = 4.60+level*3.08
            for bay in range(cells):
                x = left+.785+(bay+.5)*span
                a,b = x-span*.48,x+span*.48
                pane = 1.54
                if level == 4 and bay in (0,cells-1):
                    continue
                art.quad(((a,pane,z+.35),(b,pane,z+.35),
                          (b,pane,z+2.95),(a,pane,z+2.95)),"store glass")
                art.box((x,pane-.025,z+1.65),(.045,.090,2.64),"transit aluminum")
                art.box((x,2.65,z+.25),(span-.05,2.20,.062),"warm textured oak")
                art.box((a,2.52,z+1.58),(.078,1.99,2.61),"plaster")
                mode = rng.choices(("off","shade","amber","neutral","cool"),(3,3,3,2,1))[0]
                back = {"off":"plaster","shade":"window curtain pearl","amber":"window amber bounce",
                        "neutral":"window neutral bounce","cool":"window cool bounce"}[mode]
                art.box((x,3.64,z+1.66),(span-.10,.055,2.61),back)
                shade_width = span*rng.uniform(.17,.48) if mode!="shade" else span*.96
                art.box((a+shade_width/2,1.78,z+1.69),(shade_width,.045,2.56),"window curtain pearl")
                for step in range(1,round(shade_width/.070)):
                    art.box((a+step*.07,1.753,z+1.68),(.011,.025,2.53),"warm shade cloth")
                if mode in ("amber","neutral","cool"):
                    art.round_box((x+.15,3.32,z+.53),(span*.53,.42,.46),.075,
                                  "navy linen" if bay%2 else "warm shade cloth",.035)
                    art.box((x,3.51,z+2.49),(span*.57,.095,.052),back)
                    if (bay+level)%3==0:
                        art.cylinder((x-.30,3.24,z+1.49),.147,.19,back,14,top=.083)


def street_hardware(site):
    art = site.batch(GROUP,"Street interfaces | signal mast, benches, bicycle, trench drains and repairs")
    for x,y,side in ((55.8,-11.7,1),(63.8,-22.3,-1)):
        art.cylinder((x,y,2.65),.105,5.2,"powder coated street steel",20,top=.067)
        art.cylinder((x,y,.21),.17,.42,"powder coated street steel",18)
        art.line(((x,y,4.74),(x,y-side*.41,5.30),(x,y-side*3.3,5.32),
                  (x,y-side*6.74,5.17)),.054,"powder coated street steel",12)
        for offset in (2.28,5.32):
            yy = y-offset*side
            art.round_box((x,yy,4.81),(.26,.32,.87),.067,"traffic amber coat")
            for row in range(3):
                z = 4.53+row*.252
                art.cylinder((x+.139*side,yy,z),.093,.10,"transit dark paint",18,top=.079)
                art.box((x+.197*side,yy,z),(.025,.117,.109),
                        "transit signal amber" if row==0 else "oxide bronze")
        art.line(((x,y,3.12),(x+.52,y,3.12)),.026,"transit aluminum",9)
        site.label(GROUP,"SE 8 ST",(x+.36,y-.055,3.176),.095,(pi/2,0,0),"directory map cream")
    for x,y in ((46.3,-11.31),(55.0,-11.31),(61.91,-11.31),(74.55,-11.31)):
        art.round_box((x,y,.018),(.63,.24,.032),.031,"transit aluminum")
        for i in range(14):
            art.round_box((x-.282+i*.043,y,.036),(.022,.174,.011),.009,"repair tar",.002)
    for x,y in ((53.1,-9.55),(67.0,-8.88)):
        for n in range(6):
            art.round_box((x,y-.20+n*.074,.504),(2.17,.060,.042),.029,"bench ipe",.008)
        for dx in (-.84,.84):
            art.round_box((x+dx,y,.022),(.20,.31,.037),.041,"street bronze",.006)
            for sy in (-.10,.10):
                art.cylinder((x+dx,y+sy,.048),.029,.017,"brushed nickel",8)
    for x in (47.4,48.2):
        y = -9.22
        for z in (.363,):
            for wx in (x-.48,x+.51):
                ring = [(wx+.349*cos(j*tau/26),y,z+.349*sin(j*tau/26)) for j in range(27)]
                art.line(ring,.027,"charcoal grooved rubber",8,frame_axis=(0,1,0))
                rim = [(wx+.319*cos(j*tau/26),y,z+.319*sin(j*tau/26)) for j in range(27)]
                art.line(rim,.012,"brushed nickel",6,frame_axis=(0,1,0))
                for j in range(12):
                    art.line(((wx,y,z),(wx+.316*cos(j*tau/12),y,z+.316*sin(j*tau/12))),
                             .003,"brushed nickel",4)
        front=(x+.40,y,.71)
        saddle=(x-.21,y,.77)
        crank=(x-.06,y,.39)
        for a,b in ((front,saddle),(crank,front),(crank,saddle),(saddle,(x-.48,y,.362)),
                    (crank,(x-.48,y,.362)),(front,(x+.51,y,.362)),(front,(x+.44,y,1.04))):
            art.line((a,b),.029,"parked bicycle cream",9)
        art.round_box((x-.23,y,.835),(.263,.136,.062),.050,"leather")
        art.line(((x+.42,y-.219,1.026),(x+.44,y,1.042),(x+.42,y+.219,1.026)),
                 .018,"brushed nickel",8)
    rng=Random(30920)
    for x,y,length in ((37.5,-19.1,3.7),(49.0,-14.8,2.85),(56.4,-17,1.9),(68.0,-18.2,2.2),
                       (72.7,-13.2,2.32),(9.1,-18.4,3.9)):
        for j in range(10):
            xx=x+length*j/10
            yy=y+.12*sin(j*1.8)+rng.uniform(-.09,.09)
            nxt=x+length*(j+1)/10
            art.quad(((xx,yy-.021,-.114),(nxt,y-.054,-.114),
                      (nxt,y+.018,-.114),(xx,yy+.022,-.114)),"repair tar")
    for i in range(70):
        x=rng.uniform(25,78)
        y=rng.choice((-11.39,-11.61,-22.92))
        z=.009 if y > -11.5 or y < -22.5 else -.115
        size=rng.uniform(.018,.094)
        angle=rng.uniform(0,tau)
        coords=[(x+cos(angle+j*tau/5)*size,y+sin(angle+j*tau/5)*size*.63,z)
                for j in range(5)]
        art.add(coords,[(0,1,2,3,4)],"gutter silt" if i%4 else "bench ipe")
    for x,y in ((44.5,-6.83),(70.1,-4.26)):
        art.round_box((x,y,.38),(.39,.33,.76),.082,"transit aluminum")
        art.box((x,y-.172,.459),(.28,.018,.106),"repair tar")
        art.box((x,y-.183,.23),(.13,.014,.082),"transit curb paint")
        site.collider(f"Roadside ash bin {x}",(x,y,.38),(.39,.33,.76))


def compound_fronds(art, origin, scale, rng):
    root = Vector(origin)
    for n in range(9):
        yaw = n*2.39996+rng.uniform(-.21,.21)
        along = Vector((cos(yaw),sin(yaw),0))
        lateral = Vector((-sin(yaw),cos(yaw),0))
        length = scale*rng.uniform(.50,.90)
        points = [root+along*(length*t/13)+Vector((0,0,length*(.87*sin(t*pi/19)+.23*t/13)))
                  for t in range(14)]
        art.line(points,.006*scale,"coontie mature",5)
        for node in range(2,13):
            here = points[node]
            width = length*(.29*sin((node-1)*pi/13)+.02)
            for side in (-1,1):
                arc = (side*lateral+along*.45).normalized()
                tip = here+arc*width+Vector((0,0,-width*.21))
                mid = here.lerp(tip,.51)
                crease = Vector((0,0,.014*scale))
                blade = along*(width*.23)
                art.add((here,mid-blade,tip,mid+blade,mid+crease),
                        ((0,1,4),(1,2,4),(2,3,4),(3,0,4)),"coontie mature")


def leaf_mesh(art, root, along, length, aspect, mat):
    lateral = Vector((along.y,-along.x,0)).normalized()
    root = Vector(root)
    points = [root]
    for j in range(1,6):
        t = j/6
        ridge = root + along*(length*t) + Vector((0,0,length*(.17*sin(pi*t)-.17*t*t)))
        width = aspect*length*sin(pi*t)**.72
        dip = Vector((0,0,.25*width))
        points.extend((ridge-lateral*width-dip,ridge,ridge+lateral*width-dip))
    points.append(root+along*length-Vector((0,0,.16*length)))
    faces=[(0,2,1),(0,3,2)]
    for j in range(4):
        i = 1+j*3
        faces.extend(((i,i+1,i+4,i+3),(i+1,i+2,i+5,i+4)))
    faces.extend(((13,14,16),(14,15,16)))
    art.add(points,faces,mat)


def coastal_planting(site):
    existing = next((o for o in bpy.context.scene.objects if o.name.startswith("Eighth Street | sea grape")),None)
    if existing:
        bpy.data.objects.remove(existing,do_unlink=True)
    art = site.batch(GROUP,"Coastal planting | silver buttonwood, sea grape and coontie")
    rng=Random(82701)
    planters=((23.9,-3.0,2.1),(34.4,-5.6,2.0),(39.7,-8.2,2.0),(44.85,-3.62,2.41),
              (51.30,-6.97,3.04),(55.40,-3.62,3.14),(64.85,-4.88,2.72),
              (71.75,-7.53,3.86),(75.42,-3.05,2.69))
    for x,y,width in planters:
        for index in range(7):
            pos = Vector((x+(index-3)*width/7,y+rng.uniform(-.31,.27),.56))
            if index%3==2:
                compound_fronds(art,pos,rng.uniform(.62,.85),rng)
                continue
            for leaf in range(17):
                yaw = leaf*2.39996+rng.uniform(-.28,.28)
                direction = Vector((cos(yaw),sin(yaw),rng.uniform(.03,.24))).normalized()
                stem = pos+direction*rng.uniform(.12,.42)+Vector((0,0,rng.uniform(.15,.45)))
                art.line((pos,pos.lerp(stem,.55),stem),.008,"palm bark",5)
                leaf_mesh(art,stem,direction,rng.uniform(.23,.43),.44,
                          "sea grape new" if leaf%5==0 else "transit leaf sun")
    for x,y in ((63.8,-24.55),(70.6,-24.55),(75.9,-24.45)):
        rail = site.batch(GROUP,f"Opposite sidewalk planted edge {x}")
        site.collider(f"Opposite sidewalk planted edge {x}",(x,y,.22),(2.43,.79,.44))
        rail.round_box((x,y,.23),(2.43,.79,.46),.14,"transit concrete",.028)
        rail.round_box((x,y,.473),(2.24,.62,.027),.111,"transit soil",.008)
        for i in range(7):
            compound_fronds(art,(x+(i-3)*.30,y+rng.uniform(-.17,.17),.48),
                            rng.uniform(.54,.79),rng)
    for x,y in ((44.15,-3.43),(65.62,-4.66),(74.98,-2.78)):
        root = Vector((x,y,.54))
        for i in range(8):
            yaw = i*2.39996
            direction=Vector((cos(yaw),sin(yaw),0))
            mid=root+direction*.27+Vector((0,0,1.18))
            end=root+direction*rng.uniform(.55,1.17)+Vector((0,0,rng.uniform(1.58,2.37)))
            art.line((root,mid,end),.028 if i else .048,"palm bark",8)
            for k in range(10):
                angle = k*2.39996+rng.uniform(-.38,.38)
                bow = Vector((cos(angle),sin(angle),rng.uniform(-.38,.45)))
                tip = end+bow*rng.uniform(.24,.55)
                base=mid.lerp(end,rng.uniform(.62,.97))
                art.line((base,base.lerp(tip,.56),tip),.006,"palm bark",5)
                for p in range(10):
                    azimuth = p*2.39996+rng.uniform(-.40,.40)
                    heading=Vector((cos(azimuth),sin(azimuth),rng.uniform(-.3,.42))).normalized()
                    start=base.lerp(tip,.24+.76*p/10)+heading*.018
                    leaf_mesh(art,start,heading,rng.uniform(.09,.17),.29,
                              "buttonwood silver" if rng.random()>.36 else "buttonwood shadow")


def original_shops(site):
    art = site.batch(GROUP,"East Promenade tenants | record display and working plant shop")
    for x,z in ((26.55,1.51),(27.75,1.55),(30.18,1.44),(31.45,1.55)):
        for level in range(2):
            height=z+level*.51
            art.round_box((x,4.14,height),(.97,.21,.045),.019,"walnut",.006)
            for i in range(6):
                blue = ("promenade record blue","promenade printed ochre","promenade painted peach")
                xx=x-.365+i*.15
                art.box((xx,4.12,height+.18),(.134,.029,.300),blue[(i+level)%3])
                art.box((xx,4.10,height+.234),(.110,.008,.016),"directory map cream")
    for x,y,z in ((35.81,2.69,.27),(36.25,3.01,.19),(39.12,3.61,.31),(40.3,2.83,.22)):
        art.cylinder((x,y,z*.50),.14,z,"terracotta ceramic",22,top=.18)
        compound_fronds(art,(x,y,z),.68,site.rng)
    for x,z in ((36.47,1.88),(37.98,2.06),(39.36,1.82)):
        art.line(((x,3.43,3.60),(x,3.43,z+.16)),.008,"street bronze",6)
        art.cylinder((x,3.43,z+.06),.147,.22,"glazed sea green",18,top=.18)
        compound_fronds(art,(x,3.43,z+.173),.49,site.rng)
    for x in (27.05,31.17,36.39,39.72):
        downlight(site,f"Tenant display {x:.2f}",(x,-.40,3.47),(x,.12,.73),
                  (1,.82,.62) if x<34 else (.95,1,.86),3.6,5.35,36,False)


def tune_lighting(site):
    scene = bpy.context.scene
    scene.world["vice_daylight_strength"] = .66
    sun = bpy.data.objects["Florida sun"]
    sun["vice_intensity"] = 2.30
    sun.data.energy = 2.30
    for light in site.collection("Lighting").objects:
        name = light.name
        if name.startswith(("Eighth Street downlight","Transit recessed canopy light","Guideway underlight")):
            light["vice_intensity"] *= .42
            light.data.energy *= .42
        elif name.startswith(("Side A","Verde")) and "illumination" in name:
            light["vice_intensity"] *= .64
            light.data.energy *= .64
    for x,y in ((46.4,-11.95),(54.2,-11.95),(65.2,-11.95),(73.8,-11.95)):
        downlight(site,f"Cutoff roadway luminaire {x}",(x,y,4.72),(x+.67,y-2.5,-.1),
                  (1,.88,.74),8.4,13.8,49)
    for x,y in ((24.1,-4.72),(35.8,-4.82),(52.4,-.79),(66.7,.13)):
        downlight(site,f"Entrance paving wash {x}",(x,y,3.41),(x,y-1.41,.02),
                  (1,.80,.64),7.4,8.5,49)
    for x,y,z in ((-5.1,-5.2,3.52),(2.8,-7.0,3.56),(6.3,-2.5,3.53)):
        downlight(site,f"Arcade wash {x}",(x,y,z),(x+.82,y,0),(1,.87,.71),4.1,6.8,44)
    for note, fallback in (("window amber bounce","lobby travertine"),
                           ("window neutral bounce","plaster"),("window cool bounce","plaster"),
                           ("transit window lit","transit window")):
        bpy.data.materials[note]["vice_night_fallback"] = fallback


def build(scans):
    if GROUP in bpy.data.collections:
        raise ValueError("The street realism layer is already present")
    scan_surfaces(scans)
    site=Site(site_palette(),{c.name:c for c in bpy.data.collections})
    ground_floor(site)
    apartment_fronts(site)
    street_hardware(site)
    coastal_planting(site)
    original_shops(site)
    tune_lighting(site)
    site.finish()


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scans",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    build(args.scans.resolve())
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(args.output.resolve()),compress=True)
