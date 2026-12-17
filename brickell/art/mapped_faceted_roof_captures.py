"""Two reproducible exterior stills of the audited map and its optical review."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import sys


STREET=((0.,-16.1,1.65),(.6,47.9,24.),17.75)
GALLERY=((68.6,28.53,12.31),(82.4,44.93,13.8),17.1)


def capture(scene,view,output,full,treatment='day'):
    import bpy
    from mathutils import Vector

    here=str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0,here)
    from mapped_faceted_roof_study import BASE_SHA,NAME as COLLECTION,TARGET

    if (scene.objects.get(TARGET) is None or
        (scene.collection.children.get(COLLECTION) is None and
         sha256(Path(bpy.data.filepath).read_bytes()).hexdigest()!=BASE_SHA)):
        raise ValueError("Only the exact mapped source or its mapped optical review is supported")
    pos,aim,lens=GALLERY if view=="gallery" else STREET

    # This is an image-only frame above an existing exterior slab.
    # Not a player camera, spawn, navigation, or a real route.
    if view=="gallery":
        obj=scene.objects[TARGET]
        d=bpy.context.evaluated_depsgraph_get()
        mesh=obj.evaluated_get(d).data
        for x,y in ((0,0),(-.21,0),(.21,0),(0,-.21),(0,.21)):
            hit,p,n,i,found,_=scene.ray_cast(d,(pos[0]+x,pos[1]+y,pos[2]),(0,0,-1),distance=2.1)
            if (not hit or found!=obj or n.z<.95 or abs(p.z-10.675)>.002
                or mesh.materials[mesh.polygons[i].material_index].name!="pearl slab"):
                raise ValueError("Original exterior floor no longer supports the frozen gallery still")

    for obj in scene.objects:
        if obj.type=="LIGHT":
            obj.hide_render=True
    cd=bpy.data.cameras.new("Mapped exterior optical review")
    cd.sensor_fit="VERTICAL"
    cd.sensor_width,cd.sensor_height=36.,20.25
    cd.lens,cd.clip_start,cd.clip_end=lens,.07,580.
    camera=bpy.data.objects.new(cd.name,cd)
    scene.collection.objects.link(camera)
    camera.location=pos
    camera.rotation_euler=(Vector(aim)-camera.location).to_track_quat("-Z","Y").to_euler()
    if view=="street":
        camera.location+=Vector((76.2,24.1,0.))
    scene.camera=camera

    world=bpy.data.worlds.new("Matched neutral exterior optics")
    world.use_nodes=True
    bg=world.node_tree.nodes["Background"]
    sky=world.node_tree.nodes.new("ShaderNodeTexSky")
    sky.sky_type="NISHITA"
    sky.sun_elevation=.74
    sky.sun_rotation=2.24
    sky.sun_disc=False
    if treatment=="day":
        world.node_tree.links.new(sky.outputs["Color"],bg.inputs["Color"])
        bg.inputs["Strength"].default_value=.40
    else:
        bg.inputs["Color"].default_value=(.16,.29,.57,1.)
        bg.inputs["Strength"].default_value=.48
    scene.world=world

    sun_data=bpy.data.lights.new("Matched illustration sun","SUN")
    sun_data.energy=2.3
    sun_data.angle=.074
    sun_data.color=(1.,.93,.84)
    sun=bpy.data.objects.new(sun_data.name,sun_data)
    scene.collection.objects.link(sun)
    sun.hide_render=treatment!="day"
    sun.location=(-7.,-18.,23.)
    sun.rotation_euler=(Vector((0.,4.,0.))-sun.location).to_track_quat("-Z","Y").to_euler()

    scene.render.resolution_x,scene.render.resolution_y=1120,630
    scene.render.resolution_percentage=100 if full else 72
    scene.render.image_settings.file_format="PNG"
    scene.render.image_settings.color_mode="RGB"
    scene.render.film_transparent=False
    scene.render.use_compositing=False
    scene.render.use_sequencer=False
    scene.view_settings.view_transform="AgX"
    scene.view_settings.look="None"
    scene.view_settings.exposure=.45
    scene.render.engine="CYCLES"
    scene.cycles.device="CPU"
    scene.cycles.seed=619
    scene.cycles.samples=42 if full else 28
    scene.cycles.max_bounces=6
    scene.cycles.transparent_max_bounces=12
    scene.cycles.use_denoising=False
    scene.render.filepath=str(output.resolve())
    bpy.ops.render.render(write_still=True)


if __name__=="__main__":
    import bpy
    p=ArgumentParser(description=__doc__)
    p.add_argument("--view",choices=("street","gallery"),required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--full",action="store_true")
    p.add_argument("--treatment",choices=("day","blue-hour"),default="day")
    a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    if a.output.exists() or a.output.suffix!=".png" or not a.output.resolve().parent.is_dir():
        p.error("Use a new PNG capture path")
    capture(bpy.context.scene,a.view,a.output,a.full,a.treatment)
