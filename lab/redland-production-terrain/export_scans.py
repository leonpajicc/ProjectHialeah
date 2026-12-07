"""Export the vendor scan meshes and packed materials using Blender in background mode."""
import json
from pathlib import Path
import sys

import bpy
import numpy as np

# Asset sources stay under the local cache. Generated interchange is also local.
GRASS_NAMES = ("Opacity", "Opacity.168", "Opacity.185", "Opacity.268",
               "Opacity.292", "Opacity.340", "Opacity.014", "Opacity.051", "Opacity.120")


def packed_maps(material, output, prefix):
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    shader = next(node for node in nodes if node.type == 'BSDF_PRINCIPLED')
    for socket, role in (('Base Color', 'base'), ('Roughness', 'rough'),
                         ('Normal', 'normal'), ('Alpha', 'alpha')):
        sources = [link.from_node for link in links if link.to_socket == shader.inputs[socket]]
        if not sources:
            continue
        source, = sources
        if source.type == 'NORMAL_MAP':
            source, = [link.from_node for link in links if link.to_socket == source.inputs['Color']]
        image = source.image
        if not image.packed_file:
            raise ValueError(f'Missing packed vendor image: {image.name}')
        path = output / f'{prefix}-{role}.image'
        packed = bytes(image.packed_file.data)
        if packed.startswith(bytes.fromhex('762f3101')):
            # Packed normal and roughness EXRs are linear. Convert their data
            # to an interchange format Pillow can read without display grading.
            width, height = image.size
            pixels = np.empty(width*height*4, dtype=np.float32)
            image.pixels.foreach_get(pixels)
            rgb = pixels.reshape((height,width,4))[::-1,:,:3]
            path.write_bytes(f'P6\n{width} {height}\n255\n'.encode()
                             + np.uint8(np.clip(rgb,0,1)*255+.5).tobytes())
        else:
            path.write_bytes(packed)


def gltf(objects, output):
    bpy.ops.object.select_all(action='DESELECT')
    for obj in objects:
        # Vendor sources use hidden instancing collections.
        for collection in list(obj.users_collection):
            collection.objects.unlink(obj)
        bpy.context.scene.collection.objects.link(obj)
        obj.hide_viewport = False
        obj.hide_render = False
        obj.hide_set(False)
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.export_scene.gltf(filepath=str(output), export_format='GLB',
                              use_selection=True, export_materials='NONE', export_apply=True)


def export_grass(source, output):
    bpy.ops.wm.open_mainfile(filepath=str(source), use_scripts=False)
    objects = [bpy.data.objects[name] for name in GRASS_NAMES]
    for index, obj in enumerate(objects):
        material, = obj.data.materials
        prefix = 'grass-' + material.name.replace('.', '-').lower()
        packed_maps(material, output, prefix)
        obj.name = f'grass-{index}'
        obj.location = (0, 0, 0)
        obj.rotation_euler = (0, 0, 0)
        obj['material_prefix'] = prefix
    gltf(objects, output / 'grass.glb')
    (output / 'grass-materials.json').write_text(json.dumps(
        {obj.name: obj['material_prefix'] for obj in objects}, indent=2) + '\n')


def export_rock(source, output):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(source))
    rock, = [obj for obj in bpy.data.objects if obj.type == 'MESH']
    rock.name = 'limestone-ledge'
    modifier = rock.modifiers.new('Preserve scanned faces at native density', 'DECIMATE')
    modifier.ratio = .105
    gltf([rock], output / 'limestone-ledge.glb')


def main():
    inputs, output = (Path(arg).resolve() for arg in sys.argv[sys.argv.index('--') + 1:])
    output.mkdir(parents=True, exist_ok=True)
    export_grass(inputs / 'suzanne-grass' / 'grass-4k.blend', output)
    export_rock(inputs / 'coast_rocks_05' / 'coast_rocks_05_4k.gltf', output)


if __name__ == '__main__':
    main()
