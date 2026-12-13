"""Add a staffed transit and tenant directory to the west concourse."""
import argparse
from math import pi
from pathlib import Path
import sys

import bpy

sys.path.insert(0,str(Path(__file__).resolve().parent))
from author import Site
from geometry import Assembly
from reference_arcade import shade


def build():
    for name,color,roughness,metal in (
        ("blue directory enamel",(.029,.107,.139),.32,.32),
        ("directory map cream",(.73,.67,.53),.80,0),
        ("directory route coral",(.53,.119,.060),.60,0),
    ):
        shade(name,color,roughness,metal)
    materials={mat.name:mat for mat in bpy.data.materials}
    site=Site(materials)
    group="Concourse directory"
    x,y=-5.83,4.08
    counter=Assembly("Transit directory desk, laminated rim and service cabinet")
    site.solid(counter,"Transit directory counter",(x,y,.51),(.67,2.18,1.02),"blue directory enamel")
    counter.round_box((x,y,1.055),(.83,2.31,.09),.048,"salt limestone edge",.012)
    counter.box((x+.34,y,.108),(.017,2.13,.093),"oxide bronze")
    for i in range(19):
        counter.box((x+.344,y-.98+.109*i,.510),(.019,.013,.72),"oxide bronze")
    for offset in (-.66,.58):
        counter.round_box((x-.09,y+offset,1.195),(.29,.18,.16),.032,"espresso oak")
        counter.box((x+.034,y+offset,1.216),(.014,.127,.074),"green menu enamel")
    counter.finish(site.collection(group),materials)

    map_board=Assembly("Transit diagram, slim edge lights and brochure slots")
    board_x,board_y=x-.05,y+1.21
    for offset in (-.14,.14):
        map_board.round_box((board_x+offset,board_y,.95),(.047,.058,1.90),.012,"oxide bronze")
    map_board.round_box((board_x,board_y,1.65),(.15,.98,1.13),.034,"blue directory enamel",.012)
    panel_x=board_x+.079
    map_board.box((panel_x,board_y,1.54),(.014,.81,.67),"directory map cream")
    coords=((-.33,1.32),(-.16,1.39),(-.16,1.57),(.10,1.66),(.31,1.80))
    map_board.line([(panel_x+.012,board_y+lat,z) for lat,z in coords],.012,"directory route coral",8)
    for lat,z in coords:
        map_board.round_box((panel_x+.016,board_y+lat,z),(.014,.054,.041),.013,"blue directory enamel")
    for tier in range(4):
        map_board.box((panel_x+.027,board_y-.22+tier*.147,1.187),(.052,.120,.048),"oxide bronze")
    map_board.box((panel_x+.022,board_y,1.908),(.033,.81,.028),"light strip")
    map_board.finish(site.collection(group),materials)
    site.collider("Transit directory sign",(board_x,board_y,1.23),(.20,1.0,1.95))
    site.label(group,"BRICKELL",(panel_x+.019,board_y,2.037),.102,(pi/2,0,pi/2),"directory map cream")
    site.label(group,"TRANSIT & SHOPS",(panel_x+.018,board_y,1.961),.056,(pi/2,0,pi/2),"directory map cream")
    site.lamp("Transit map wash",(x+.38,board_y,2.22),(0.82,.92,1),1.1,3.1)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    build()
    bpy.ops.wm.save_as_mainfile(filepath=str(args.output.resolve()),compress=True)
