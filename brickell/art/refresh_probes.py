"""Bake day and night radiance from the same playable district art revision."""
import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy


def bake_looks(scene, engine, night_sky, output, probes=None):
    sys.path.insert(0,str(engine / "tools/render_reference"))
    from bake_probe import bake

    original_camera = scene.camera
    camera = bpy.data.objects.new("Radiance camera",original_camera.data.copy())
    scene.collection.objects.link(camera)
    camera.rotation_mode = "QUATERNION"
    scene.camera = camera
    scene.render.engine = "CYCLES"
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "OPEN_EXR"
    scene.render.image_settings.color_depth = "32"
    scene.render.image_settings.color_mode = "RGBA"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = False
    texture, = (n for n in scene.world.node_tree.nodes if n.type=="TEX_ENVIRONMENT")
    background, = (n for n in scene.world.node_tree.nodes if n.type=="BACKGROUND")
    sun = bpy.data.objects["Florida sun"]
    light_energy = {obj.name:obj.data.energy for obj in scene.objects if obj.type=="LIGHT"}
    after_dark = {obj.name:obj["vice_intensity"]*45 for obj in scene.objects
                  if obj.type=="LIGHT" and obj.get("vice_light_profile")=="after_dark"}
    night_image = bpy.data.images.load(str(night_sky),check_existing=False)
    day_image = texture.image
    daylight = scene.world["vice_daylight_strength"]
    for name, point, bounds in (
        ("Market street radiance",(49.7,-2.4,1.6),(7.1,5.6,3.1)),
        ("Transit street radiance",(60.2,-6.1,1.9),(9.2,8.0,4.3)),
        ("Biscayne lobby radiance",(69.6,-1.36,1.78),(6.3,6.2,3.1)),
    ):
        if name not in bpy.data.objects:
            marker = bpy.data.objects.new(name,None)
            scene.collection.objects.link(marker)
            marker.location = point
            marker["vice_probe_half_extents"] = bounds
            marker["vice_probe_blend"] = 1.35
    probe_names = ("South gallery daylight","Caliza reflection volume","Market street radiance",
                   "Transit street radiance","Biscayne lobby radiance")
    emitters = [(mat.node_tree.nodes.get("Principled BSDF").inputs["Emission Strength"])
                for mat in bpy.data.materials if mat.get("vice_night_fallback")]
    powers = [socket.default_value for socket in emitters]
    if probes and (unknown := set(probes) - set(probe_names)):
        raise ValueError(f"Unknown Brickell probes: {sorted(unknown)}")
    source_markers = [bpy.data.objects[name] for name in probe_names if not probes or name in probes]

    with TemporaryDirectory(prefix="brickell-look-probes-") as scratch:
        for look in ("clear","night"):
            texture.image = day_image if look=="clear" else night_image
            background.inputs["Strength"].default_value = daylight if look=="clear" else 1
            sun.data.energy = light_energy[sun.name] if look=="clear" else 0
            for name,power in after_dark.items():
                bpy.data.objects[name].data.energy = power * (.18 if look=="clear" else 1.0)
            for socket,power in zip(emitters,powers,strict=True):
                socket.default_value = 0 if look=="clear" else power
            for marker in source_markers:
                title = marker.name if look=="clear" else marker.name + " night"
                target = marker
                if look=="night":
                    target = bpy.data.objects.get(title)
                    if target is None:
                        target = marker.copy()
                        target.name = title
                        marker.users_collection[0].objects.link(target)
                folder = Path(scratch)/title
                folder.mkdir()
                path = folder/"radiance.hdr"
                x,y,z = marker.location
                bake(scene,(x,z,-y),folder,path,72)
                image = bpy.data.images.load(str(path))
                image.name = title + " radiance"
                image.pack()
                image.use_fake_user = True
                previous = bpy.data.images.get(target.get("vice_probe_image",""))
                target["vice_probe_image"] = image.name
                target["vice_probe_sky"] = look
                if look=="clear" and previous is not None and previous != image:
                    bpy.data.images.remove(previous)

    for socket,power in zip(emitters,powers,strict=True):
        socket.default_value = power
    scene.camera = original_camera
    bpy.data.objects.remove(camera,do_unlink=True)
    texture.image = day_image
    background.inputs["Strength"].default_value = daylight
    bpy.data.images.remove(night_image)
    for name,energy in light_energy.items():
        bpy.data.objects[name].data.energy = after_dark[name]*.18 if name in after_dark else energy
    scene.render.resolution_x,scene.render.resolution_y = 1280,720
    scene.render.image_settings.file_format = "PNG"
    scene.cycles.samples = 40
    scene.cycles.use_denoising = True
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(output.resolve()),compress=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("engine","night-sky","output"):
        parser.add_argument(f"--{name}",type=Path,required=True)
    parser.add_argument("--probe", action="append", help="Refresh only the named day/night probe pair")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    bake_looks(bpy.context.scene,args.engine.resolve(),args.night_sky.resolve(),args.output,args.probe)
