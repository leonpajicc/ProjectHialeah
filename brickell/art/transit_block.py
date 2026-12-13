"""Continue the East Promenade into an original Brickell transit block."""
import argparse
from math import cos, pi, sin, tau
from pathlib import Path
from random import Random
import sys

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from author import Site, camera
from geometry import Assembly
from reference_arcade import shade
from transit_surfaces import dress, skyline_glazing

GROUP = "Eighth Street transit block"


def palette():
    for name, rgb, roughness, metal in (
        ("transit concrete", (.32,.318,.288), .88, 0),
        ("transit boardform", (.26,.252,.225), .92, 0),
        ("transit soil", (.058,.043,.027), .98, 0),
        ("transit leaf shade", (.043,.115,.023), .70, 0),
        ("transit leaf sun", (.09,.204,.041), .66, 0),
        ("transit leaf lime", (.147,.253,.061), .68, 0),
        ("transit dark paint", (.026,.038,.037), .72, 0),
        ("transit aluminum", (.18,.205,.203), .42, .62),
        ("transit sand paint", (.54,.40,.245), .81, 0),
        ("transit curb paint", (.40,.25,.045), .86, 0),
        ("transit window", (.066,.123,.148), .25, .43),
        ("transit window shadow", (.034,.072,.079), .32, .31),
        ("transit window lit", (.12,.10,.064), .35, .18),
        ("transit milk glass", (.78,.64,.43), .60, 0),
        ("transit signal amber", (.88,.31,.038), .48, 0),
        ("transit canopy soffit", (.38,.25,.127), .74, 0),
    ):
        shade(name,rgb,roughness,metal)
    for name, strength in (("transit window lit",.34), ("transit milk glass",2.10), ("transit signal amber",1.6)):
        mat = bpy.data.materials[name]
        inputs = mat.node_tree.nodes.get("Principled BSDF").inputs
        inputs["Emission Color"].default_value = mat.diffuse_color
        inputs["Emission Strength"].default_value = strength
    for name in ("transit leaf shade","transit leaf sun","transit leaf lime"):
        bpy.data.materials[name]["vice_surface"] = "thin_foliage"
    return {m.name: m for m in bpy.data.materials}


def paving(site):
    art = site.batch(GROUP, "Eighth Street | continuous sidewalk, cycle lane and signalized crossing")
    site.solid(art,"Transit block main footway",(60,-4.35,-.19),(36,14.30,.38),"granite")
    site.solid(art,"Transit block east return",(76,4.32,-.17),(4,3.04,.34),"granite")
    site.solid(art,"Transit block road continuation",(55.5,-17,-.43),(45,12,.62),"asphalt")
    # The old road ends at x=33. Fill the missing frontage between its former
    # curb and the East Promenade without introducing a sidewalk step.
    site.solid(art,"Transit block sidewalk seam",(37.5,-11.25,-.175),(9,.50,.35),"granite")
    site.solid(art,"Transit block south sidewalk",(55,-23.95,-.27),(47.8,3.5,.54),"transit concrete")
    art.box((62,-11.56,-.062),(32,.18,.135),"salt limestone edge")
    art.box((37.5,-11.56,-.062),(9,.18,.135),"salt limestone edge")
    for x in range(43,78):
        art.box((x,-7.10,.001),(.013,8.55,.004),"joint")
    for y in (-10,-8.7,-7.3,-5.9,-4.5,-3.1):
        art.box((60,y,.002),(36,.012,.005),"joint")
    for x in range(35,75,4):
        art.box((x,-17,-.117),(2.05,.091,.005),"transit curb paint")
        art.box((x,-20.6,-.117),(2.9,.081,.005),"road paint")
    for x in (58.75,59.52,60.28,61.05,61.82):
        art.box((x,-17.1,-.116),(.34,10.72,.005),"road paint")
    for y in (-11.24,-23.1):
        art.box((60.3,y,.012),(3.72,.55,.02),"transit curb paint")
        for i in range(24):
            for j in range(3):
                art.cylinder((58.55+i*.151,y-.15+j*.15,.026),.023,.011,"transit sand paint",6)
    for x in (45,54,66,75):
        art.box((x,-11.28,.008),(.67,.30,.016),"oxide bronze")
        for slot in range(9):
            art.box((x-.285+slot*.07,-11.28,.017),(.025,.24,.004),"transit dark paint")
    rng = Random(52)
    for index in range(54):
        x,y = rng.uniform(43,77),rng.uniform(-10.9,-2.3)
        if 58<x<62 and y<-9:
            continue
        radius = rng.uniform(.038,.20)
        z = .006+index*.000007
        art.add([(x+radius*cos(t*tau/7), y+radius*.63*sin(t*tau/7), z)
                 for t in range(7)], [tuple(range(7))], "transit boardform")
    for x in (57.8,62.36):
        site.solid(art,f"Pedestrian signal base {x}",(x,-10.97,1.59),(.18,.18,3.18),"transit aluminum")
        art.box((x,-11.06,2.86),(.22,.28,.36),"transit dark paint")
        art.box((x,-11.208,2.89),(.12,.014,.13),"transit signal amber")
        art.box((x,-11.09,1.04),(.09,.036,.099),"transit sand paint")
    # Solid edge volumes match the railing silhouettes along unsupported land.
    for name, center, size in (
        ("Transit block far east rail",(78,-9,.56),(.19,34.2,1.12)),
        ("Transit block rear rail",(59.9,2.82,.55),(35.75,.18,1.1)),
        ("Transit block south rail",(55.35,-25.68,.55),(45.4,.16,1.1)),
        ("Transit block south tie-in",(32.63,-24.47,.52),(.16,2.45,1.04)),
        ("Transit block north tie-in",(42.03,-.89,.55),(.16,3.70,1.10)),
        ("Transit block old road south edge",(0,-22,.49),(64.9,.18,1.05)),
    ):
        site.collider(name,center,size)
        x,y,z = center
        axis = 0 if size[0] > size[1] else 1
        for level in (.25,1.04):
            art.box((x,y,level),(size[0],size[1],.055),"transit dark paint")
        for i in range(round(size[axis]/2)+1):
            along = (i/max(1,round(size[axis]/2))-.5)*(size[axis]-.08)
            art.box((x+along*(axis==0),y+along*(axis==1),z),(.08,.08,1.10),"transit dark paint")


def podium(site):
    art = site.batch(GROUP, "Eighth Street | limestone plinth, recessed glazing and residential terraces")
    for x0, x1, floors, front in ((43.4,56.6,9,-1.2),(63.65,75.9,15,-.30)):
        cx = (x0+x1)/2
        width = x1-x0
        site.solid(art,f"Transit podium solid frontage {x0}",(cx,4.45,2.1),(width,5.75,4.2),"transit concrete")
        for side in (x0,x1):
            site.solid(art,f"Transit podium end pier {side}",(side,front+1.44,2.18),(.49,3.40,4.36),"salt limestone edge")
        art.box((cx,front+1.58,4.43),(width+.45,3.63,.28),"transit concrete")
        art.box((cx,front+1.58,4.21),(width-.28,3.44,.11),"transit canopy soffit")
        for i in range(1,round(width/.58)):
            x = x0 + (i/round(width/.58))*width
            art.box((x,front+1.52,4.125),(.041,3.1,.067),"warm textured oak")
        for index in range(9):
            x = x0+.56+index*(width-1.12)/8
            art.box((x,front+2.35,2.02),(.065,.11,3.37),"transit dark paint")
            if index < 8:
                span = (width-1.12)/8
                mx = x+span*.5
                art.box((mx,front+2.65,2.43),(span-.09,.05,2.20),"transit window shadow")
                art.box((mx,front+2.52,2.28),(span*.78,.11,1.75),
                        "warm textured oak" if index%3 else "honed green")
                if index%2 == 0:
                    art.box((mx,front+2.385,2.78),(span*.61,.045,.16),"transit milk glass")
        for x in (cx-width*.27,cx+width*.24):
            art.box((x,front+.41,4.115),(.76,.23,.044),"transit milk glass")
            site.lamp(f"Transit recessed canopy light {x}",(x,front+.31,3.92),(1,.80,.58),5.7,7.1)

        for level in range(floors):
            z = 4.6+level*3.08
            if level == floors-1:
                art.box((cx,5.4,z+3.4),(width-2.3,4.85,.42),"transit concrete")
            offset = .60 if x0<60 and level>=5 else 0
            art.box((cx+offset,4.96,z+1.55),(width-1.48,6.72,3.09),"transit window shadow")
            art.box((cx+offset,4.85,z+.12),(width-.36,8.16,.23),"transit concrete")
            art.box((cx+offset,.798,z+.31),(width-.39,.19,.17),"transit aluminum")
            cells = 7 if width>13 else 6
            for bay in range(cells):
                # Stable varied occupancy, with per-floor balcony interruptions.
                bay_width = (width-1.57)/cells
                x = cx+offset-(width-1.57)*.5 + (bay+.5)*bay_width
                tone = (bay*17+level*13+int(x0)) % 19
                glazing = "transit window lit" if tone in (1,4,5,9,14) else (
                    "transit window" if tone>6 else "transit window shadow")
                art.box((x,1.575,z+1.66),(bay_width-.07,.057,2.54),glazing)
                art.box((x-bay_width*.44,1.51,z+1.66),(.052,.081,2.58),"transit aluminum")
                if (bay+level//3)%3:
                    art.box((x,.85,z+.74),(bay_width-.13,.034,.63),"balustrade")
                    art.box((x,.825,z+1.075),(bay_width-.09,.042,.036),"transit aluminum")
    for x, y, title in ((49.95,-.95,"EIGHTH ST  /  MARKET"),(69.75,-.07,"BISCAYNE  /  RESIDENCES")):
        art.box((x,y-.06,3.69),(5.75,.082,.40),"transit dark paint")
        site.label(GROUP,title,(x,y-.107,3.647),.206,(pi/2,0,0),"directory map cream")


def opposite_frontage(site):
    art = site.batch(GROUP,"Eighth Street | south-side offices and apartments")
    for x, width, stories, front in ((26.2,13.6,10,-28.2),(42.3,14.7,18,-29.5),
                                      (68.8,12.7,13,-31.4),(83.3,12.3,24,-32.4)):
        art.box((x,front-3.0,2.12),(width,6.0,4.25),"transit concrete")
        for i in range(5):
            bay = x+(i-2)*(width/5)
            art.box((bay,front+.015,2.36),(width/5-.19,.045,2.75),"transit window shadow")
            art.box((bay+.23,front+.05,2.88),(width/5*.47,.026,.19),"transit milk glass")
        art.box((x,front+.37,4.062),(width+.30,1.16,.20),"transit boardform")
        for row in range(stories):
            z = 4.25+row*3.21
            offset = .55 if row>=6 and x<50 else 0
            art.box((x,front-4.2-offset,z+1.6),(width-.97,7.93,3.23),"transit window shadow")
            art.box((x,front-3.92-offset,z+.08),(width-.37,8.62,.183),"transit boardform")
            span = (width-1.04)/6
            for col in range(6):
                bay = x + (col-2.5)*span
                key = (row*19 + col*7 + int(x*7)) % 23
                mat = "transit window lit" if key < 6 else "transit window" if key < 18 else "transit window shadow"
                art.box((bay,front-.192-offset,z+1.68),(span-.075,.092,2.86),mat)
                art.box((bay-span*.46,front-.11-offset,z+1.65),(.044,.13,2.97),"transit aluminum")
        art.box((x,front-3.5,4.55+stories*3.21),(width*.72,4.11,.78),"transit boardform")


def guideway(site):
    art = site.batch(GROUP, "Metromover | elevated guideway, catwalk and street canopy")
    for y in (-9.1,-22.7,2.15,-37.2):
        site.solid(art,f"Metromover pier {y}",(60.10,y,2.86),(1.02,1.14,5.72),"transit boardform")
        art.box((60.10,y,.20),(1.39,1.53,.4),"transit concrete")
        art.box((60.10,y,5.48),(3.25,1.33,.48),"transit concrete")
        for z in (1.15,2.28,3.4,4.52):
            art.box((60.10,y-.574,z),(1.01,.013,.019),"joint")
    art.box((60.10,-13.9,6.22),(3.36,52,.69),"transit concrete")
    art.box((60.10,-13.9,5.82),(2.58,52,.13),"transit dark paint")
    for x in (59.29,60.88):
        art.box((x,-13.9,6.622),(.092,52,.109),"transit aluminum")
    for x in (58.48,61.72):
        art.box((x,-13.9,6.86),(.06,52,.075),"transit aluminum")
        for index in range(28):
            art.box((x,-39.7+index*1.9,6.63),(.045,.054,.49),"transit aluminum")
    for index in range(34):
        art.box((60.1,-39.6+index*1.53,6.566),(2.66,.13,.057),"transit dark paint")
    # Street-level waiting area, independent of the elevated train guideway.
    for x in (55.4,58.0):
        site.solid(art,f"Metromover wayfinding support {x}",(x,-8.88,1.42),(.095,.095,2.84),"transit aluminum")
    art.box((56.7,-8.88,2.78),(2.75,.13,.50),"transit dark paint")
    art.box((56.7,-8.955,2.76),(2.60,.028,.014),"transit signal amber")
    site.label(GROUP,"METROMOVER",(56.7,-8.973,2.823),.178,(pi/2,0,0),"directory map cream")
    site.label(GROUP,"BRICKELL LOOP",(56.7,-8.976,2.619),.115,(pi/2,0,0),"directory map cream")
    for x in (46.4,54.2,65.2,73.8):
        site.solid(art,f"Eighth Street pole {x}",(x,-10.8,2.38),(.096,.096,4.76),"transit dark paint")
        art.line(((x,-10.8,4.59),(x,-11.18,4.85),(x,-11.95,4.94)),.045,"transit aluminum",8)
        art.box((x,-11.97,4.89),(.37,.25,.09),"transit aluminum")
        art.box((x,-11.97,4.838),(.26,.18,.022),"transit milk glass")
        site.lamp(f"Eighth Street downlight {x}",(x,-11.95,4.71),(1,.84,.65),10.8,11)
    for y in (-6.2,-15.4,-21.2):
        art.box((60.1,y,5.735),(.31,.94,.10),"transit milk glass")
        site.lamp(f"Guideway underlight {y}",(60.1,y,5.49),(.78,.86,1),7,10.0)


def broadleaf(art, origin, scale, rng, kind):
    root = Vector(origin)
    colors = ("transit leaf shade","transit leaf sun","transit leaf lime")
    count = 16 if kind == "seagrape" else 13
    for index in range(count):
        angle = index*2.39996 + rng.uniform(-.28,.28)
        radial = Vector((cos(angle),sin(angle),0))
        cross = Vector((-sin(angle),cos(angle),0))
        length = rng.uniform(.27,.65)*scale
        petiole = root+radial*rng.uniform(.16,.41)*scale
        petiole.z += rng.uniform(.21,.68)*scale
        art.line((root,(root+petiole)*.5,petiole),.006*scale,"palm bark",4)
        crown = rng.uniform(.05,.17)*scale
        verts = [petiole]
        for step in range(1,5):
            t = step/5
            center = petiole+radial*(length*t)+Vector((0,0,crown*sin(pi*t)-.20*length*t*t))
            width = length*(.42 if kind == "seagrape" else .25)*sin(pi*t)**.68
            dip = .14*width if kind == "seagrape" else .36*width
            verts.extend((center-cross*width-Vector((0,0,dip)),center,center+cross*width-Vector((0,0,dip))))
        verts.append(petiole+radial*length-Vector((0,0,.18*length)))
        faces = [(0,1,2),(0,2,3)]
        for span in range(3):
            i = 1+span*3
            faces.extend(((i,i+3,i+4,i+1),(i+1,i+4,i+5,i+2)))
        faces.extend(((10,13,11),(11,13,12)))
        art.add(verts,faces,rng.choices(colors,(3,6,2))[0])


def planting(site):
    rng = Random(1108)
    leaves = site.batch(GROUP,"Eighth Street | sea grape and palmetto underplanting")
    palm_meshes = sorted({obj.data for obj in bpy.context.scene.objects
                          if obj.type == "MESH" and obj.name.startswith("Pinnate palm")},
                         key=lambda mesh: mesh.name)
    if not palm_meshes:
        raise ValueError("Missing the existing detailed palm prototypes")

    def add_palm(x,y,scale):
        obj = bpy.data.objects.new("Eighth Street solitaire palm",rng.choice(palm_meshes))
        site.collection(GROUP).objects.link(obj)
        obj.location = (x,y,.52)
        obj.scale = (scale,)*3
        obj.rotation_euler.z = rng.uniform(0,tau)
        obj.modifiers.new("Triangulated interchange","TRIANGULATE")
    for x,y,width,depth,scale in (
        (44.85,-3.62,3.32,1.75,1.10),(51.30,-6.97,3.45,1.74,1.02),
        (55.40,-3.62,3.80,1.93,1.16),(64.85,-4.88,3.20,1.91,1.22),
        (71.75,-7.53,4.80,1.61,1.18),(75.42,-3.05,3.17,1.98,1.14),
    ):
        art = site.batch(GROUP, f"Eighth Street | planted seat wall {x}")
        site.collider(f"Eighth Street planter {x}",(x,y,.26),(width,depth,.52))
        art.round_box((x,y,.245),(width,depth,.49),.16,"transit boardform",.025)
        art.round_box((x,y,.50),(width+.065,depth+.065,.086),.17,"salt limestone edge")
        art.round_box((x,y,.551),(width-.28,depth-.26,.026),.15,"transit soil",.006)
        add_palm(x-.25,y+.15,scale)
        for plant in range(10):
            origin = (x+(plant-4.5)*(width-.65)/10,y+rng.uniform(-.40,.40),.56)
            broadleaf(leaves,origin,rng.uniform(.43,.85),rng,"seagrape" if plant%3 else "palmetto")
        art.box((x,y-depth*.5-.10,.53),(min(width-1,2.23),.25,.06),"warm textured oak")
    for x,y in ((23.90,-3.0),(34.4,-5.6),(39.7,-8.20)):
        add_palm(x,y,rng.uniform(.76,.97))
        for i in range(5):
            broadleaf(leaves,(x+(i-2)*.35,y+.07,.56),rng.uniform(.53,.76),rng,"seagrape")


def street_details(site):
    art = site.batch(GROUP, "Eighth Street | street seating, racks, cabinets and storefront fittings")
    for x,y in ((53.1,-9.55),(67.0,-8.88)):
        site.solid(art,f"Eighth Street bench {x}",(x,y,.44),(2.16,.43,.10),"warm textured oak")
        for dx in (-.77,.77):
            art.box((x+dx,y,.225),(.08,.40,.45),"transit dark paint")
        for j in range(5):
            art.box((x,y+.24,.63+.047*j),(2.18,.049,.029),"warm textured oak")
    for x in (47.1,47.9,48.7,49.5):
        art.line(((x,-9.51,0),(x,-9.51,.71),(x,-9.42,.82),(x,-9.08,.82),
                  (x,-8.99,.71),(x,-8.99,0)),.025,"brushed nickel",8)
    for x,y in ((43.44,-10.33),(62.38,-9.46),(72.87,-2.75)):
        site.solid(art,f"Eighth Street litter bin {x}",(x,y,.49),(.46,.43,.98),"transit dark paint")
        art.round_box((x,y,.963),(.48,.46,.061),.047,"transit aluminum")
        art.box((x,y-.218,.744),(.26,.02,.13),"promenade ink")
        for index in range(7):
            art.box((x-.174+.058*index,y-.222,.40),(.017,.012,.48),"transit aluminum")
    art.round_box((62.3,-10.5,.54),(.52,.38,1.08),.036,"transit aluminum")
    art.box((62.3,-10.704,.64),(.39,.025,.71),"transit dark paint")
    art.box((62.3,-10.724,.81),(.17,.014,.088),"transit sand paint")
    art.round_box((55.10,-8.855,1.35),(.67,.16,1.03),.026,"transit dark paint")
    art.box((55.10,-8.944,1.35),(.59,.019,.94),"directory map cream")
    for i in range(9):
        art.box((55.10,-8.957,1.0+i*.088),(.461,.007,.009),"transit dark paint")
    # Break up the prior shop's long unoccupied back wall and display planes.
    for x, accent in ((27.15,"promenade painted peach"),(30.7,"promenade record blue")):
        art.box((x,4.236,2.02),(.78,.055,1.08),"promenade ink")
        art.box((x,4.204,2.02),(.703,.012,1.0),accent)
        for i in range(4):
            art.box((x,4.195,1.75+i*.11),(.43-.038*i,.008,.021),"directory map cream")
    for x in (36.22,37.85,39.42):
        art.box((x,4.231,2.54),(.93,.074,.043),"warm textured oak")
        for i in range(4):
            art.cylinder((x-.32+i*.211,4.21,2.615),.07,.15,"terracotta ceramic",14,top=.089)
    for x,y in ((36.0,-.70),(39.95,-.61),(35.62,1.5),(40.25,2.58)):
        broadleaf(art,(x,y,.92),.68,site.rng,"seagrape")
    for x in (26.16,29.14,32.24,35.0,37.91,40.93):
        art.box((x,-2.55,2.885),(.42,.11,.026),"transit milk glass")


def reconcile_survey():
    """Remove survey context faces where they would occlude the authored street."""
    for name in ("Miami-Dade bare-earth elevation mesh",
                 "Miami-Dade road centerlines - context widths"):
        mesh = bpy.data.objects[name].data
        edit = bmesh.new()
        edit.from_mesh(mesh)
        cut = [face for face in edit.faces if any(
            31.5 < vert.co.x < 79.5 and -27.1 < vert.co.y < 6.2 for vert in face.verts)]
        bmesh.ops.delete(edit,geom=cut,context="FACES")
        edit.to_mesh(mesh)
        edit.free()
        mesh.update()
    # A nearby surveyed podium face extended across the compressed playable grid.
    envelope = bpy.data.objects.get("Miami-Dade measured envelope 862242.5")
    if envelope is not None:
        for vertex in envelope.data.vertices:
            vertex.co.x = max(81.3,vertex.co.x)
        envelope.data.update()
    skyline_glazing()


def build():
    if GROUP in bpy.data.collections:
        raise ValueError("Start with the preceding East Promenade Blender source")
    site = Site(palette(), {c.name:c for c in bpy.data.collections})
    dress()
    reconcile_survey()
    paving(site)
    podium(site)
    opposite_frontage(site)
    guideway(site)
    planting(site)
    street_details(site)
    light_positions = ((-15,-10.4),(1.5,-10.3),(14,-10.4),(23.25,-9.25),
                       (28.9,-2.63),(37.95,-2.67))
    for x,y in light_positions:
        z = 2.68 if x>=23 else 4.8
        site.lamp(f"Promenade evening fixture {x}",(x,y,z),(1,.82,.61),6.1,9.2)
    for obj in site.collection("Lighting").objects:
        if obj.name.startswith(("Eighth Street downlight", "Guideway underlight", "Transit recessed canopy light",
                                "Promenade evening fixture")):
            obj["vice_light_profile"] = "after_dark"
    # Dark city infill beneath the existing terrain cutout and new approaches.
    ground = site.batch(GROUP,"Eighth Street | continuous skyline ground fill")
    ground.box((25,-12,-.82),(143,92,.11),"survey ground")
    site.finish()
    camera(site,"Transit approach",(42.7,-9.50,1.67),(64.00,-4.70,7.00))
    camera(site,"Eighth Street crosswalk",(62.6,-24.1,1.72),(61.00,-4.45,4.25))
    camera(site,"Eighth Street shopfronts",(74.4,-10.65,1.69),(55.7,-4.4,4.65))
    bpy.context.scene.world["vice_daylight_strength"] = .72
    bpy.context.scene.camera = bpy.data.objects["Transit approach"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    build()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(args.output.resolve()),compress=True)
