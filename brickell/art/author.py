"""Run inside Blender 4.5 LTS to recreate the editable Brickell arcade study."""
import argparse
from math import cos, pi, sin, tau
from pathlib import Path
from random import Random
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from architecture import context, ribbon, skyline, street, terrace
from geometry import Assembly
from interior import cafe
from surfaces import make_materials


class Site:
    def __init__(self, materials=None, collections=None):
        self.materials = make_materials() if materials is None else materials
        self.collections = {} if collections is None else dict(collections)
        self.assemblies = {}
        self.prototypes = {}
        self.collider_collection = self.collection("Collision volumes")
        self.rng = Random(9927)

    def collection(self, name):
        if name not in self.collections:
            item = bpy.data.collections.new(name)
            bpy.context.scene.collection.children.link(item)
            self.collections[name] = item
        return self.collections[name]

    def batch(self, group, name):
        key = (group, name)
        if key in self.assemblies:
            raise ValueError(f"Duplicate assembly {key}")
        self.assemblies[key] = Assembly(name)
        return self.assemblies[key]

    def collider(self, name, center, size, angles=(0,0,0)):
        obj = bpy.data.objects.new(name, None)
        self.collider_collection.objects.link(obj)
        obj.empty_display_type = "CUBE"
        obj.empty_display_size = .5
        obj.hide_set(True)
        obj.location = center
        obj.rotation_euler = angles
        obj.scale = size
        obj["vice_box"] = True

    def solid(self, assembly, name, center, size, surface):
        assembly.box(center,size,surface)
        self.collider(name,center,size)

    def label(self, group, text, position, size, angles, material):
        data = bpy.data.curves.new(text, "FONT")
        data.body, data.size, data.align_x = text, size, "CENTER"
        data.extrude = .004
        data.materials.append(self.materials[material])
        obj = bpy.data.objects.new(text,data)
        self.collection(group).objects.link(obj)
        obj.location, obj.rotation_euler = position,angles
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.ops.object.convert(target="MESH")
        # Text conversion may omit UVs, which are unnecessary for its constant material.
        obj.select_set(False)

    def place(self, group, name, position, build, angle=0, scale=1):
        if name not in self.prototypes:
            obj = build().finish(self.collection(group), self.materials)
            self.prototypes[name] = obj.data
        else:
            obj = bpy.data.objects.new(name,self.prototypes[name])
            self.collection(group).objects.link(obj)
        obj.location = position
        obj.scale = (scale,)*3
        obj.rotation_euler.z = angle

    def lamp(self,name,position,color,power,reach):
        light = bpy.data.lights.new(name,"POINT")
        light.color, light.energy, light.shadow_soft_size = color, power*45, .19
        obj = bpy.data.objects.new(name,light)
        self.collection("Lighting").objects.link(obj)
        obj.location = position
        obj["vice_intensity"] = power
        obj["vice_range"] = reach

    def planter(self, group, name, origin, dimensions, palms):
        x,y,z = origin
        w,d = dimensions
        art = self.batch(group,name)
        art.round_box((x,y,z+.29),(w,d,.58),.36,"stone",.045)
        art.round_box((x,y,z+.59),(w-.15,d-.15,.06),.30,"soil",.012)
        model_width = (.40 if palms == 2 else .23)*w
        for i in range(palms):
            offset = (i-(palms-1)/2)*model_width*1.6
            scale = self.rng.uniform(.69,.89) if z == 0 else self.rng.uniform(.43,.56)
            self.place(group,"Pinnate palm", (x+offset,y,z+.52), palm,
                       self.rng.uniform(0,tau),scale)
        for _ in range(round(w*2.4)):
            self.place(group,"Understory leaves",
                       (x+self.rng.uniform(-w*.40,w*.40),y+self.rng.uniform(-d*.33,d*.33),z+.59),
                       understory,self.rng.uniform(0,tau),self.rng.uniform(.60,1.24))
        self.collider(name,(x,y,z+.29),(w-.10,d-.10,.58))

    def finish(self):
        for (group, _), art in self.assemblies.items():
            art.finish(self.collection(group), self.materials)


def palm():
    art = Assembly("Pinnate palm")
    random = Random(83)
    levels = []
    for i in range(41):
        f = i/40
        z = f*5.5
        r = .14-.065*f+.014*cos(i*pi/2)+.04*f**8
        levels.append([(.38*f*f+r*cos(j*tau/12),-.16*f*f+r*sin(j*tau/12),z)
                       for j in range(12)])
    art.rings(levels,"palm bark")
    art.cylinder((.378,-.159,5.52),.117,.36,"palm leaf",14,.085)
    for index in range(16):
        angle = index*2.39996
        u,v = Vector((cos(angle),sin(angle),0)),Vector((-sin(angle),cos(angle),0))
        length = random.uniform(1.3,2.8) * (1-.30*(index>12))
        lift = random.uniform(.34,1.28)+.28*(index>11)
        root = Vector((.38,-.16,5.50))
        axis = [root + u*(length*t/16) +
                Vector((0,0,lift*sin(pi*t/18)+(.65-.027*index)*sin(t*pi/16)-1.17*(t/16)**2))
                for t in range(17)]
        art.line(axis,.011,"palm leaf",5)
        for i in range(2,16):
            taper = sin(pi*(i-1)/16)**.64
            for side in (-1,1):
                branch = axis[i]
                mid = branch + taper*(v*(.36*side)+u*.142) + Vector((0,0,-.042))
                tip = branch + taper*(v*(.72*side)+u*.39) + Vector((0,0,-.16*taper))
                width = u*(.051*taper)
                art.add([branch,mid-width,tip,mid+width,mid+Vector((0,0,.022)),mid-Vector((0,0,.006))],
                        [(0,1,4),(1,2,4),(2,3,4),(3,0,4),
                         (5,1,0),(5,2,1),(5,3,2),(5,0,3)],
                        "light leaf" if (i+index)%5==0 else "palm leaf")
    return art


def understory():
    art = Assembly("Understory leaves")
    random = Random(71)
    for i in range(11):
        angle = i*2.39996
        length = random.uniform(.24,.49)
        u = Vector((cos(angle),sin(angle),0))
        v = Vector((-sin(angle),cos(angle),0))
        a = Vector((0,0,.07))
        b = u*length*.42+Vector((0,0,.17+length*.33))
        tip = u*length+Vector((0,0,.09+length*.39))
        w = length*.20
        art.add([a,b-v*w,tip,b+v*w,b+Vector((0,0,.04)),b-Vector((0,0,.009))],
                [(0,1,4),(1,2,4),(2,3,4),(3,0,4),
                 (5,1,0),(5,2,1),(5,3,2),(5,0,3)],
                "light leaf" if i%3 else "palm leaf")
    return art


def camera(model,name,position,target):
    data = bpy.data.cameras.new(name)
    data.sensor_fit = "VERTICAL"
    data.angle = 47*pi/180
    data.clip_start, data.clip_end = .07, 230
    obj = bpy.data.objects.new(name,data)
    model.collection("Review cameras").objects.link(obj)
    obj.location = position
    obj.rotation_euler = (Vector(target)-Vector(position)).to_track_quat("-Z","Y").to_euler()
    if name == "Arrival":
        bpy.context.scene.camera = obj


def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    scene.name = "Brickell Arcade"
    scene.unit_settings.system = "METRIC"
    scene.view_settings.view_transform = "AgX"
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.render.resolution_x,scene.render.resolution_y = 1120,630
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 90

    model = Site()
    street(model)
    terrace(model)
    ribbon(model)
    cafe(model)
    skyline(model)
    context(model)
    # The study's temporary outer limits are kept in the Hialeah adapter.
    model.finish()
    world = bpy.data.worlds.new("Florida clear sky")
    scene.world = world
    world.use_nodes = True
    sky = world.node_tree.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "NISHITA"
    sky.sun_disc = False
    sky.sun_elevation = .92
    sky.sun_rotation = 2.11
    sky.altitude = .015
    sky.air_density,sky.dust_density,sky.ozone_density = 1.15,1.23,1.0
    bg = world.node_tree.nodes.get("Background")
    world.node_tree.links.new(sky.outputs["Color"],bg.inputs["Color"])
    bg.inputs["Strength"].default_value = .38
    lamp = bpy.data.lights.new("Florida sun","SUN")
    lamp.energy, lamp.angle = 2.3, .011
    sun = bpy.data.objects.new("Florida sun",lamp)
    model.collection("Lighting").objects.link(sun)
    sun.rotation_euler = Vector((.37,.48,-.79)).to_track_quat("-Z","Y").to_euler()
    sun["vice_intensity"] = 4.7

    camera(model,"Arrival",(0,-11,1.6),(.2,15,4.55))
    camera(model,"Canopy from bridge",(0,20.65,5.85),(-1,-6,10.5))
    camera(model,"Caliza café",(8.05,-.09,1.6),(17.4,4,1.56))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    setup()
    bpy.ops.wm.save_as_mainfile(filepath=str(args.output.resolve()),compress=True)


if __name__ == "__main__":
    main()
