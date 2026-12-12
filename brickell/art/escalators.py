"""Add the paired public escalators to the existing playable gallery in Blender."""

import argparse
from math import atan2, hypot, radians, sin, tan
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
from architecture import bridge_and_stair
from author import Site
from geometry import Assembly
from reference_arcade import bake_probes, shade

BOTTOM, INCLINE, TOP, EXIT = 7.36, 8.31, 8.31 + 4.25/tan(radians(30)), 18.19
RISE, WIDTH = 4.25, 1.0
STEP_COUNT, SPEED = 30, .50
CENTERS = (-.81,.89)
INCLINE_LENGTH = hypot(TOP-INCLINE, RISE)
LENGTH = INCLINE-BOTTOM + INCLINE_LENGTH + EXIT-TOP


def height(y):
    return RISE * max(0, min(1, (y - INCLINE) / (TOP - INCLINE)))


def north(distance):
    incline_distance = distance - (INCLINE-BOTTOM)
    if incline_distance < 0:
        return BOTTOM + distance
    if incline_distance < INCLINE_LENGTH:
        return INCLINE + incline_distance * (TOP-INCLINE) / INCLINE_LENGTH
    return TOP + incline_distance - INCLINE_LENGTH


def round_rail_path(controls, trim=.14):
    points = [Vector(point) for point in controls]
    rounded = [points[0]]
    for previous, corner, following in zip(points, points[1:], points[2:]):
        before, after = previous - corner, following - corner
        setback = min(trim, .4 * before.length, .4 * after.length)
        entry = corner + before.normalized() * setback
        exit = corner + after.normalized() * setback
        for t in (0, .2, .4, .6, .8, 1):
            rounded.append((1 - t)**2 * entry + 2*t*(1 - t)*corner + t*t*exit)
    return [*rounded, points[-1]]


def architecture(site,name,x,*,include_collision=True):
    art=site.batch("Escalators",f"{name} steel truss, glass guards and comb plates")
    for side in (-1,1):
        # The dark belt returns into a rounded newel at each comb.
        rail_x=x+side*.64
        rail=[(rail_x,y,z) for y,z in (
            (BOTTOM-.16,.13),(BOTTOM-.26,.45),(BOTTOM-.17,.80),(BOTTOM+.03,.97),
            (INCLINE,.99),(TOP,RISE+.99),(EXIT-.04,RISE+.97),
            (EXIT+.18,RISE+.80),(EXIT+.27,RISE+.46),(EXIT+.16,RISE+.13),
        )]
        art.line(round_rail_path(rail),.054,"rubber handrail",16,frame_axis=(1,0,0))
        for low,high in ((BOTTOM,INCLINE),(INCLINE,TOP),(TOP,EXIT)):
            depth=height(high)-height(low)
            rise=atan2(depth,high-low)
            z=(height(low)+height(high))*.5
            for material,distance,z_offset,width,thickness in (
                ("satin stainless",.62,-.080,.20,.34),
                ("satin stainless",.64,.134,.098,.105),
                ("escalator glazing",.64,.53,.022,.78),
            ):
                xx=x+side*distance
                corners=((xx-width*.5,z_offset-thickness*.5),(xx+width*.5,z_offset-thickness*.5),
                         (xx+width*.5,z_offset+thickness*.5),(xx-width*.5,z_offset+thickness*.5))
                art.rings([[(spot,y,height(y)+h) for spot,h in corners] for y in (low,high)],material)
            if include_collision:
                site.collider(f"{name} guard {side} {low:.2f}",(rail_x,(low+high)/2,z+.48),
                              (.12,hypot(high-low,depth)+.041,.94),(rise,0,0))
        art.line([(rail_x,y,height(y)+.20) for y in (BOTTOM,INCLINE,TOP,EXIT)],
                 .028,"rubber handrail",9)
        # Finish the visible outer rail returns with stainless shoes.
        for y,z in ((BOTTOM,.16),(EXIT,RISE+.16)):
            art.round_box((rail_x,y,z),(.20,.43,.26),.065,"satin stainless",.023)
    for low,high in ((BOTTOM-.34,INCLINE),(INCLINE,TOP),(TOP,EXIT+.13)):
        size=high-low
        dz=height(high)-height(low)
        yaw=atan2(dz,size)
        mid=(low+high)*.5
        z=(height(low)+height(high))*.5
        if include_collision:
            site.collider(f"{name} tread envelope {low:.2f}",(x,mid+.108*sin(yaw),z-.108),
                          (1.17,hypot(size,dz)+.055,.24),(yaw,0,0))
        art.rings([[(x+u,y,height(y)+h) for u,h in
                    ((-.59,-.43),(.59,-.43),(.59,-.22),(-.59,-.22))] for y in (low,high)],
                  "satin stainless")
    for y in (BOTTOM,EXIT):
        z=height(y)
        art.box((x,y,z+.006),(1.22,.105,.024),"escalator comb")
        for i in range(25):
            art.box((x+(i-12)*.044,y,z+.020),(.017,.13,.009),"satin stainless")
    # Bridge approach infill stays between the old landing and balustrade.
    if name.endswith("up"):
        center, size = (.04,17.93,RISE-.133), (3.08,.62,.24)
        art.box(center,size,"stone")
        if include_collision:
            site.collider("Escalator upper shared apron",center,size)


def tread_mesh(collection,materials):
    art=Assembly("Die-cast grooved step")
    art.box((0,0,-.112),(WIDTH,.350,.212),"die-cast tread")
    for i in range(23):
        x=(i-11)*.041
        art.box((x,0,-.004),(.022,.352,.009),"die-cast tread")
        art.box((x,-.175,-.121),(.022,.010,.207),"die-cast tread")
    return art.finish(collection,materials)


def add_step_band(site,collection,mesh,flight,x,sign):
    marker=bpy.data.objects.new(f"Escalator {flight} track", None)
    collection.objects.link(marker)
    marker["vice_escalator"]=flight
    marker["vice_escalator_profile"]=[x,BOTTOM,INCLINE,TOP,EXIT,RISE,SPEED,sign,WIDTH]
    for i in range(STEP_COUNT):
        obj=bpy.data.objects.new(f"{flight} tread {i:02}",mesh)
        collection.objects.link(obj)
        y=north((.5+i)*LENGTH/STEP_COUNT)
        obj.location=(x,y,height(y))
        obj["vice_escalator_tread"]=flight
        obj["vice_escalator_slot"]=i


def camera(collection,name,position,target):
    lens=bpy.data.cameras.new(name)
    lens.angle=radians(62)
    lens.clip_start=.07
    lens.clip_end=235
    obj=bpy.data.objects.new(name,lens)
    collection.objects.link(obj)
    obj.location=position
    obj.rotation_euler=(Vector(target)-Vector(position)).to_track_quat("-Z","Y").to_euler()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--engine-source",type=Path,required=True)
    parser.add_argument("--context",type=Path)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    scene=bpy.context.scene
    if bpy.data.collections.get("Escalators"):
        raise ValueError("Use the pre-escalator arcade as the Blender input")
    mats={m.name:m for m in bpy.data.materials}
    for name,rgb,rough,metal in (
        ("satin stainless",(.58,.56,.51),.27,.88),
        ("die-cast tread",(.21,.20,.18),.44,.82),
        ("escalator comb",(.70,.52,.09),.36,.46),
        ("rubber handrail",(.021,.018,.015),.42,0),
        ("escalator glazing",(.96,.973,.965),.050,0),
    ):
        mats[name]=shade(name,rgb,rough,metal)
    pane=mats["escalator glazing"]
    pane["vice_surface"]="architectural_glass"
    pane["vice_blend_alpha"]=.012
    pane.node_tree.nodes["Principled BSDF"].inputs["Transmission Weight"].default_value=1
    site=Site(mats,{"Collision volumes":bpy.data.collections["Collision volumes"]})
    site.collections["Circulation"] = bpy.data.collections["Circulation"]
    for name in (
        "Open stair and link bridge", "Stair walking surface", "Stair rail -1", "Stair rail 1",
        "Stair landing", "Link bridge", "Bridge north rail", "Bridge south rail",
        "Stair landing east rail", "Stair landing west rail",
    ):
        bpy.data.objects.remove(bpy.data.objects[name],do_unlink=True)
    bridge_and_stair(site,(CENTERS[0]-.64,CENTERS[1]+.64))
    collection=site.collection("Escalators")
    original=tread_mesh(collection,mats)
    for flight,x,sign in zip(("Gallery up","Gallery down"),CENTERS,(1,-1),strict=True):
        architecture(site,flight,x)
        add_step_band(site,collection,original.data,flight,x,sign)
    bpy.data.objects.remove(original,do_unlink=True)
    cameras=bpy.data.collections["Review cameras"]
    camera(cameras,"Escalator ascent",(CENTERS[0],BOTTOM-.72,1.60),(CENTERS[0],TOP,4.2))
    camera(cameras,"Escalator descent",(CENTERS[1],EXIT+.67,5.85),(CENTERS[1],BOTTOM,1.6))
    if args.context:
        from survey_context import load_context
        load_context(args.context, site, cameras)
    site.finish()
    for obj in list(scene.objects):
        if "vice_probe_image" in obj:
            bpy.data.images.remove(bpy.data.images[obj["vice_probe_image"]])
            bpy.data.objects.remove(obj,do_unlink=True)
    bake_probes(scene,args.engine_source.resolve())
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(args.output.resolve()),compress=True)


if __name__=="__main__":
    main()
