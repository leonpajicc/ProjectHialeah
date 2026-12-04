"""Bake the canal's linear HDR reflection probe from the authored Redland scene."""
import argparse
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from redland.canal import PROBE_CENTER
from redland.render_cycles_reference import import_scene


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--metal',action='store_true')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    scene = import_scene(args.assets.resolve())
    for obj in scene.objects:
        if obj.type == 'MESH' and obj.data.name.startswith(('canal_water','rain_streaks')):
            obj.hide_render = True
    camera = scene.camera
    camera.location = (PROBE_CENTER[0], -PROBE_CENTER[2], PROBE_CENTER[1])
    camera.rotation_quaternion = Vector((1,0,0)).to_track_quat('-Z','Y')
    camera.data.type = 'PANO'
    camera.data.panorama_type = 'EQUIRECTANGULAR'
    camera.data.longitude_min, camera.data.longitude_max = -math.pi, math.pi
    camera.data.clip_end = 350
    scene.render.engine = 'CYCLES'
    if args.metal:
        preferences = bpy.context.preferences.addons['cycles'].preferences
        preferences.compute_device_type = 'METAL'
        preferences.refresh_devices()
        for device in preferences.devices:
            device.use = device.type == 'METAL'
        scene.cycles.device = 'GPU'
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 3
    scene.render.resolution_x,scene.render.resolution_y = 1024,512
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'HDR'
    scene.view_settings.view_transform = 'Raw'
    scene.render.filepath = str(args.output.resolve())
    bpy.ops.render.render(write_still=True)


if __name__=='__main__':
    main()
