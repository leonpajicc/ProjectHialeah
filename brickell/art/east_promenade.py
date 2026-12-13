"""Extend Brickell east of the arcade with a public court and two walk-in shops."""
import argparse
from math import pi
from pathlib import Path
from random import Random
import sys

import bpy

sys.path.insert(0,str(Path(__file__).resolve().parent))
from author import Site, camera
from geometry import Assembly
from reference_arcade import shade

GROUP="East Promenade"
FRONT=-1.55


def palette():
    for name,rgb,roughness,metal in (
        ("promenade red brick",(.25,.093,.055),.82,0),
        ("promenade brick shade",(.185,.058,.034),.81,0),
        ("promenade pale mortar",(.33,.25,.18),.85,0),
        ("promenade enamel green",(.019,.105,.080),.46,.26),
        ("promenade record blue",(.035,.074,.152),.50,0),
        ("promenade warm plaster",(.63,.48,.34),.78,0),
        ("promenade ink",(.028,.022,.022),.68,0),
        ("promenade printed ochre",(.59,.30,.085),.70,0),
        ("promenade painted peach",(.57,.215,.13),.72,0),
        ("promenade leaf",(.075,.217,.095),.64,0),
        ("promenade dark leaf",(.035,.110,.052),.72,0),
        ("promenade mat",(.078,.061,.045),.83,0),
    ):
        shade(name,rgb,roughness,metal)
    return {m.name:m for m in bpy.data.materials}


def public_court(site):
    art=Assembly("East Promenade | continuous pavement, drain and brick planters")
    # Join the existing curb and arcade edge at their original levels.
    site.solid(art,"East Promenade main public floor",(31.25,-.25,-.19),
               (21.5,12.5,.38),"stone")
    site.solid(art,"East Promenade sidewalk continuation",(37.5,-9,-.17),
               (9,5,.34),"granite")
    for x in range(21,42):
        art.box((x,-.25,.002),(.012,12.46,.005),"joint")
    for y in (-6,-5,-4,-3,-2,-1,0,1,2,3,4,5):
        art.box((31.25,y,.002),(21.46,.012,.005),"joint")
    for x in (24.2,29.8,35.4,41):
        art.round_box((x,-6.25,.008),(.62,.20,.016),.020,"oxide bronze")
        for i in range(10):
            art.box((x-.25+i*.055,-6.25,.017),(.021,.132,.004),"charcoal grooved rubber")
    for x,y,size in ((23.9,-3.00,2.35),(34.4,-5.6,2.22),(39.7,-8.2,2.54)):
        site.collider(f"East Promenade seat planter {x}",(x,y,.25),(size,1.22,.50))
        art.round_box((x,y,.237),(size,1.22,.47),.105,"promenade red brick")
        art.round_box((x,y,.475),(size+.09,1.30,.10),.096,"salt limestone edge")
        art.round_box((x,y,.537),(size-.31,.89,.03),.090,"soil")
        for i in range(5):
            leaf_cluster(art,x+(i-2)*(size*.165),y+(.105 if i%2 else -.083),.55,
                         .51+.09*(i%3),i)
    for x in (22.6,26.4,34.8,39.3):
        art.cylinder((x,-6.1,.61),.042,1.22,"oxide bronze",12)
        art.round_box((x,-6.1,1.23),(.20,.22,.075),.032,"blue directory enamel")
    art.finish(site.collection(GROUP),site.materials)

    art=Assembly("East Promenade | street shelter and bench")
    for x in (21.65,24.85):
        site.solid(art,f"East shelter post {x}",(x,-9.98,1.42),(.085,.10,2.84),"steel")
        art.box((x,-9.21,2.79),(.083,1.68,.085),"oxide bronze")
    art.round_box((23.25,-9.21,2.90),(3.44,1.75,.12),.064,"oxide bronze")
    art.box((23.25,-9.28,2.80),(3.08,1.43,.042),"warm textured oak")
    art.panel(((21.75,-9.98,.37),(24.75,-9.98,.37),(24.75,-9.98,2.54),(21.75,-9.98,2.54)),
               .017,"store glass")
    site.solid(art,"East Promenade shelter bench",(23.17,-9.60,.47),(2.38,.43,.11),"warm textured oak")
    for x in (22.22,23.95):
        art.box((x,-9.60,.23),(.055,.42,.46),"oxide bronze")
    art.finish(site.collection(GROUP),site.materials)
    site.label(GROUP,"EAST PROMENADE",(23.25,-10.11,2.93),.161,
               (pi/2,0,0),"directory map cream")
    site.label(GROUP,"EAST PROMENADE",(23.25,-8.34,2.93),.161,
               (pi/2,0,pi),"directory map cream")


def leaf_cluster(art,x,y,z,scale,seed):
    rng=Random(19751+seed)
    for i in range(7):
        dx,dy=rng.uniform(-.33,.33)*scale,rng.uniform(-.33,.33)*scale
        height=rng.uniform(.33,.86)*scale
        tip=(x+dx,y+dy,z+height)
        middle=(x+dx*.4,y+dy*.4,z+height*.68)
        art.line(((x,y,z),middle,tip),.005,"palm bark",4)
        for side in (-1,1):
            art.quad((middle,(middle[0]+side*.115*scale,middle[1]+.060*scale,middle[2]+.05*scale),
                      tip,(middle[0]+side*.025*scale,middle[1]-.026*scale,middle[2]+.10*scale)),
                     "promenade leaf" if (i+side)%3 else "promenade dark leaf")


def shop(site,name,title,left,right,door,accent):
    site_group=site.collection(GROUP)
    art=Assembly(f"{name} | masonry, punched shopfront and canopy")
    width=right-left
    cx=(left+right)/2
    for x in (left+.10,right-.10):
        site.solid(art,f"{name} side wall {x}",(x,1.42,1.94),(.20,5.94,3.88),"promenade red brick")
    site.solid(art,f"{name} rear wall",(cx,4.38,1.94),(width,.22,3.88),"promenade warm plaster")
    art.box((cx,1.41,3.87),(width,6.0,.22),"promenade red brick")
    art.box((cx,1.32,3.71),(width-.32,5.65,.07),"promenade warm plaster")
    art.box((cx,FRONT,3.39),(width,.26,.86),"promenade red brick")
    # Individual courses break up the lintel and turn back at both corners.
    for course in range(7):
        z=3.04+course*.114
        art.box((cx,FRONT-.136,z),(width-.05,.017,.010),"promenade pale mortar")
        for i in range(int(width/.29)):
            x=left+.17+i*.29+(.13 if course%2 else 0)
            if x<right-.07:
                art.box((x,FRONT-.15,z+.043),(.009,.012,.098),"promenade pale mortar")
    art.round_box((cx,FRONT-1.22,3.005),(width+.06,2.22,.13),.046,"oxide bronze")
    for i in range(int(width/.25)):
        art.box((left+.14+i*.25,FRONT-1.20,2.924),(.095,2.07,.041),"warm textured oak")
    for x in (left+.18,right-.18):
        art.line(((x,FRONT-.16,3.38),(x,FRONT-2.24,3.06)),.029,"oxide bronze",8)
    for a,b in ((left+.14,door-.85),(door+.85,right-.14)):
        meter=b-a
        art.box(((a+b)/2,FRONT,.31),(meter,.22,.62),accent)
        art.box(((a+b)/2,FRONT-.015,.642),(meter,.26,.062),"salt limestone edge")
        art.panel(((a,FRONT,.68),(b,FRONT,.68),(b,FRONT,2.84),(a,FRONT,2.84)),.014,"store glass")
        site.collider(f"{name} fixed display {a}",((a+b)/2,FRONT,1.43),(meter,.19,2.86))
        for index in range(1,max(2,round(meter/.97))):
            x=a+meter*index/max(2,round(meter/.97))
            art.box((x,FRONT-.025,1.732),(.041,.078,2.215),"oxide bronze")
        for z in (.683,2.856):
            art.box(((a+b)/2,FRONT-.027,z),(meter,.085,.055),"oxide bronze")
    for x in (door-.85,door+.85):
        art.box((x,FRONT-.02,1.45),(.090,.22,2.90),"oxide bronze")
        art.line(((x,FRONT-.15,.98),(x,FRONT-.21,1.02),(x,FRONT-.21,1.45),
                  (x,FRONT-.15,1.49)),.014,"brushed nickel",8)
    art.box((door,FRONT-0.005,.014),(1.66,.75,.029),"promenade mat")
    art.box((cx,FRONT-.15,3.39),(min(width-.55,6.1),.040,.45),accent)
    art.finish(site_group,site.materials)
    site.label(GROUP,title,(cx,FRONT-.186,3.34),.237,(pi/2,0,0),"directory map cream")
    site.lamp(f"{name} warm display illumination",(cx,-.72,2.53),(1,.81,.62),2.45,6.7)
    site.lamp(f"{name} interior fill",(cx,2.09,2.73),(1,.88,.73),2.15,7)


def side_a(site):
    art=Assembly("Side A | vinyl bins, listening stations and sleeves")
    rng=Random(645)
    sleeves=("promenade record blue","promenade painted peach","promenade printed ochre",
             "promenade warm plaster","promenade enamel green","promenade ink")
    for x,y,count in ((26.82,-.53,4),(31.25,-.52,4),(26.92,1.59,4),(31.06,2.49,4)):
        site.solid(art,f"Side A record bin {x}",(x,y,.46),(1.45,.71,.92),"walnut")
        art.box((x,y-.26,.88),(1.40,.105,.14),"espresso oak")
        for n in range(count):
            sx=x-.53+n*.34
            for row in range(5):
                sy,sz=y-.14+row*.061,1.055+row*.021
                art.panel(((sx-.14,sy,sz-.14),(sx+.14,sy,sz-.14),
                           (sx+.14,sy+.069,sz+.14),(sx-.14,sy+.069,sz+.14)),
                          .012,rng.choice(sleeves))
            art.box((sx,y+.09,.982),(.010,.46,.16),"oxide bronze")
    site.solid(art,"Side A listening counter",(29.06,3.79,.49),(3.77,.70,.98),"walnut")
    for x in (27.83,29.04,30.24):
        art.round_box((x,3.72,1.022),(.48,.37,.065),.032,"promenade ink")
        art.cylinder((x-.032,3.718,1.065),.144,.018,"espresso oak",24)
        art.cylinder((x-.032,3.718,1.079),.051,.011,"promenade painted peach",18)
        art.line(((x+.16,3.82,1.064),(x+.117,3.726,1.10),(x+.038,3.707,1.09)),
                 .008,"brushed nickel",6)
    art.finish(site.collection(GROUP),site.materials)
    site.label(GROUP,"LISTENING BAR",(29.12,4.225,2.20),.170,(pi/2,0,0),"promenade ink")


def verde(site):
    art=Assembly("Verde | potting island, flower buckets and specimen shelves")
    for x,y,z in ((35.57,-.67,.35),(39.91,-.58,.55),(35.70,1.53,.56),(40.39,2.57,.38)):
        site.solid(art,f"Verde specimen plinth {x}",(x,y,z/2),(1.52,.76,z),"honed green")
        for n in range(4):
            bx=x-.54+n*.35
            art.cylinder((bx,y,z+.145),.122,.29,"terracotta ceramic" if n%2 else "glazed sea green",18,top=.146)
            art.cylinder((bx,y,z+.291),.126,.012,"soil",18)
            leaf_cluster(art,bx,y,z+.292,.69+.12*(n%3),n+int(x*13))
    site.solid(art,"Verde potting workbench",(37.86,3.78,.52),(2.78,.62,1.04),"espresso oak")
    for x in (36.88,37.64,38.4):
        for level in range(2):
            art.box((x,4.05,1.55+level*.42),(.67,.33,.044),"warm textured oak")
            for n in range(3):
                art.cylinder((x-.18+.18*n,4.00,1.655+level*.42),.068,.16,"glazed sea green",16,top=.086)
    art.finish(site.collection(GROUP),site.materials)


def build():
    materials=palette()
    site=Site(materials)
    public_court(site)
    shop(site,"Side A","SIDE A  /  RECORDS",25.32,33.05,29.10,"promenade record blue")
    shop(site,"Verde","VERDE  /  PLANT SHOP",34.12,41.73,37.95,"promenade enamel green")
    side_a(site)
    verde(site)
    camera(site,"East Promenade",(23.4,-9.3,1.62),(34.5,-1.5,1.9))
    camera(site,"Side A listening bar",(29.0,-.88,1.60),(29.0,3.79,1.4))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    build()
    bpy.ops.wm.save_as_mainfile(filepath=str(args.output.resolve()),compress=True)
