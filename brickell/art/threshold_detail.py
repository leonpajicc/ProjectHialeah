"""Model the café threshold, pastry display and the public-side Arcade frontage."""
import argparse
from math import pi
from pathlib import Path
import random
import sys

import bpy

sys.path.insert(0,str(Path(__file__).resolve().parent))
from author import Site
from geometry import Assembly
from reference_arcade import shade


def build():
    names = {
        "oxide bronze":((.14,.095,.056),.38,.64),
        "charcoal grooved rubber":((.035,.043,.043),.88,0),
        "putty silicone":((.16,.14,.115),.81,0),
        "salt limestone edge":((.43,.40,.34),.74,0),
        "pastry crust":((.33,.139,.043),.67,0),
        "pastry glaze":((.49,.280,.092),.4,0),
        "linen paper":((.71,.63,.48),.82,0),
        "green menu enamel":((.018,.048,.042),.37,0),
        "glazed display ceramic":((.55,.45,.33),.28,0),
    }
    for name,(color,rough,metallic) in names.items():
        shade(name,color,rough,metallic)
    materials = {m.name:m for m in bpy.data.materials}
    group = bpy.data.collections["Café"]
    site = Site(materials,{name:bpy.data.collections[name] for name in ("Café","Collision volumes","Lighting")})

    entrance = Assembly("Caliza inset threshold, return frames and pull hardware")
    entrance.box((6.07,-.08,.007),(.82,3.17,.018),"oxide bronze")
    entrance.box((6.068,-.08,.019),(.73,3.00,.012),"charcoal grooved rubber")
    for index in range(40):
        y = -1.51+index*.073
        entrance.box((6.065,y,.028),(.70,.021,.007),"putty silicone")
    for y in (-1.71,1.55):
        # Fixed sidelight is outside the clear walking path.
        sign = -1 if y<0 else 1
        yy = y+sign*.18
        entrance.box((6.182,yy,1.50),(.083,.37,2.98),"oxide bronze")
        for z in (.39,2.71):
            entrance.box((6.091,yy,z),(.096,.125,.065),"brushed nickel")
        entrance.line(((6.03,y,.83),(5.975,y,.90),(5.975,y,1.35),(6.03,y,1.42)),
                      .016,"brushed nickel",10)
    for a,b in ((-4.8,-1.79),(1.63,10.27)):
        for z in (.13,3.095):
            entrance.box((6.192,(a+b)/2,z),(.092,b-a,.035),"oxide bronze")
        for i in range(round((b-a)/.48)):
            entrance.box((6.186,a+.24+i*.48,.112),(.08,.12,.016),"putty silicone")
    entrance.finish(group,materials)

    case = Assembly("Bakery cold display with radius corners, trays and hand-shaped pastry")
    x,y = 8.24,1.86
    site.collider("Caliza pastry case",(x,y,.67),(.88,2.40,1.34))
    case.round_box((x,y,.43),(.88,2.4,.86),.12,"warm textured oak")
    case.round_box((x,y,.873),(.91,2.43,.078),.12,"salt limestone edge",.017)
    for end in (-1,1):
        case.round_box((x,y+end*1.12,1.19),(.69,.045,.61),.016,"store glass",.005)
        for side in (-1,1):
            case.line(((x+side*.34,y+end*1.12,.901),(x+side*.34,y+end*1.12,1.45)),
                      .014,"oxide bronze",8)
    case.panel(((x-.346,y-1.12,.91),(x-.346,y+1.12,.91),(x-.346,y+1.12,1.47),
                (x-.346,y-1.12,1.47)),.012,"store glass")
    case.box((x,y,1.454),(.70,2.27,.021),"store glass")
    case.box((x+.29,y,1.397),(.015,2.10,.017),"light strip")
    for z in (.941,1.18):
        case.box((x+.04,y,z),(.61,2.16,.022),"glazed display ceramic")
    rng = random.Random(13032)
    for z in (.982,1.227):
        for i in range(7):
            cy = y-.86+i*.273+rng.uniform(-.023,.02)
            cx = x+rng.uniform(-.13,.13)
            case.round_box((cx,cy,z-.026),(.23,.18,.04),.031,"linen paper",.005)
            for off,mult in ((-.057,.71),(0,1),(.057,.67)):
                scale = rng.uniform(.83,1.12)*mult
                case.round_box((cx+off,cy+.028*mult,z+.009*mult),
                               (.071*scale,.116*scale,.060*scale),.022*scale,
                               "pastry crust" if i%3 else "pastry glaze",.007*scale)
    case.finish(group,materials)
    site.lamp("Warm pastry glass shelf wash",(8.40,1.86,1.42),(1,.81,.57),.70,1.95)

    menu = Assembly("Enamel menu case and customer collection shelf")
    menu.round_box((6.05,2.65,1.88),(.087,.82,1.02),.033,"oxide bronze",.012)
    menu.box((5.998,2.65,1.88),(.026,.74,.94),"green menu enamel")
    menu.box((5.98,2.65,2.14),(.015,.59,.012),"oxide bronze")
    menu.round_box((8.03,-1.35,.93),(.62,1.1,.065),.077,"salt limestone edge")
    menu.round_box((8.22,-1.35,.47),(.33,1.05,.91),.073,"walnut")
    menu.finish(group,materials)
    for line, size, level in (("CALIZA", .101,2.23),("ESPRESSO",.064,2.015),
                              ("CORTADO",.059,1.889),("PASTELITOS",.059,1.763),
                              ("PICK UP",.066,1.635)):
        site.label("Café",line,(5.983,2.65,level),size,(pi/2,0,-pi/2),"linen paper")

    public = Assembly("Arcade paving expansion rails and stair-base inspection hardware")
    for y in (-7.1,-1.8,3.45):
        for lo,hi in ((-4.32,-1.49),(1.49,4.42)):
            public.box(((lo+hi)/2,y,.004),(hi-lo,.018,.006),"putty silicone")
            public.box(((lo+hi)/2,y+.027,.007),(hi-lo,.025,.009),"oxide bronze")
    for x in (-2.15,2.12):
        for y in (5.60,5.89):
            public.round_box((x,y,.011),(.39,.16,.018),.022,"oxide bronze",.004)
            for i in range(5):
                public.box((x-.14+i*.070,y,.021),(.028,.073,.004),"charcoal grooved rubber")
    public.finish(bpy.data.collections["Lighting"],materials)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    build()
    bpy.ops.wm.save_as_mainfile(filepath=str(args.output.resolve()),compress=True)
