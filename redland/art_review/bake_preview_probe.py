"""Bake a local HDR probe from the Redland review scene."""
from argparse import ArgumentParser
from pathlib import Path
import sys

import bpy
from mathutils import Vector


parser = ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])

scene = bpy.context.scene
scene.objects['Closed canal water body'].hide_render = True
camera = scene.objects['crossing']
camera.location = (-.2, 10.5, .30)
camera.rotation_mode = 'QUATERNION'
camera.rotation_quaternion = Vector((1, 0, 0)).to_track_quat('-Z', 'Y')
camera.data.type = 'PANO'
camera.data.panorama_type = 'EQUIRECTANGULAR'
scene.camera = camera

scene.render.engine = 'CYCLES'
preferences = bpy.context.preferences.addons['cycles'].preferences
preferences.compute_device_type = 'METAL'
preferences.refresh_devices()
for device in preferences.devices:
    device.use = device.type == 'METAL'
if any(device.use for device in preferences.devices):
    scene.cycles.device = 'GPU'
scene.cycles.samples = 16
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 6
scene.render.resolution_x, scene.render.resolution_y = 768, 384
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'HDR'
scene.view_settings.view_transform = 'Raw'
scene.view_settings.exposure = 0
scene.render.filepath = str(args.output.resolve())
bpy.ops.render.render(write_still=True)
