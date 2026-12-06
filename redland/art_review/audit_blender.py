"""Export the untouched Blender crossing and version its audit inputs."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

import bpy
import numpy as np


def inventory(scene):
    groups = {}
    instances = []
    depsgraph = bpy.context.evaluated_depsgraph_get()
    for obj in scene.objects:
        if obj.type != 'MESH' or obj.hide_render:
            continue
        evaluated = obj.evaluated_get(depsgraph) if obj.modifiers else obj
        mesh = evaluated.data
        key = obj.name if obj.modifiers else mesh.name
        if key not in groups:
            # Blender's triangulator yields exactly sum(polygon corner count - 2).
            # Counting corners leaves the triangulation cache cold for the export.
            counts = np.empty(len(mesh.polygons), dtype='i')
            mesh.polygons.foreach_get('loop_total', counts)
            positions = np.empty((len(mesh.vertices), 3), dtype='f')
            mesh.vertices.foreach_get('co', positions.reshape(-1))
            groups[key] = {
                'vertices': len(mesh.vertices), 'corners': len(mesh.loops),
                'triangles': int(counts.sum(dtype='i8') - 2 * len(counts)),
                'bounds': [positions.min(axis=0).tolist(), positions.max(axis=0).tolist()],
                'uvs': list(mesh.uv_layers.keys()),
                'custom_split_normals': mesh.has_custom_normals,
                'attributes': [[a.name, a.data_type, a.domain] for a in mesh.attributes],
                'materials': [mat.name if mat else None for mat in mesh.materials],
                'instances': 0,
            }
        groups[key]['instances'] += 1
        instances.append((obj.name, key, [list(row) for row in obj.matrix_world]))
    mats = {}
    for mat in bpy.data.materials:
        if not mat.users or not mat.node_tree:
            continue
        mats[mat.name] = {
            'shader_nodes': dict(Counter(n.type for n in mat.node_tree.nodes)),
            'images': [{'name': n.image.name, 'resolution': list(n.image.size),
                        'color_space': n.image.colorspace_settings.name,
                        'alpha_linked': n.outputs['Alpha'].is_linked}
                       for n in mat.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image],
        }
    return {
        'objects':len(instances), 'meshes':groups, 'materials':mats,'instances':instances,
        'unique_triangles':sum(g['triangles'] for g in groups.values()),
        'placed_triangles':sum(g['triangles'] * g['instances'] for g in groups.values()),
        'camera': [list(row) for row in scene.camera.matrix_world] if scene.camera else None,
    }


def render(scene, output, samples, lighting_passes=False):
    scene.render.engine = 'CYCLES'
    cycles = bpy.context.preferences.addons['cycles'].preferences
    cycles.compute_device_type = 'METAL'
    cycles.refresh_devices()
    for device in cycles.devices:
        device.use = device.type == 'METAL'
    if any(device.use for device in cycles.devices):
        scene.cycles.device = 'GPU'
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 1280, 720
    scene.render.resolution_percentage = 100
    if lighting_passes:
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        from redland.art_review.cycles_passes import enable_lighting_passes
        enable_lighting_passes(scene)
    scene.render.image_settings.file_format = 'OPEN_EXR_MULTILAYER' if lighting_passes else 'OPEN_EXR'
    scene.render.image_settings.color_depth = '32'
    scene.render.filepath = str(output)
    bpy.ops.render.render(write_still=True)


p=argparse.ArgumentParser()
p.add_argument('out',type=Path)
p.add_argument('stage',choices=['source','glb','original-render','reimport'])
p.add_argument('--samples',type=int,default=48)
p.add_argument('--lighting-passes', action='store_true')
p.add_argument('--glb',type=Path,help='Alternative GLB to read in the clean reimport')
p.add_argument('--label',default='reimport',help='Name for clean reimport inventory and EXR')
a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
root=a.out.resolve()
root.mkdir(exist_ok=True,parents=True)
scene=bpy.context.scene
if a.stage in ('source','glb'):
    cam=scene.camera
    world=scene.world.node_tree.nodes
    env=next(n.image for n in world if n.type=='TEX_ENVIRONMENT')
    (root/'world.hdr').write_bytes(env.packed_file.data)
    fog = bpy.data.materials['Canal air'].node_tree
    scatter = next(n for n in fog.nodes if n.type=='VOLUME_SCATTER')
    (root/'world.json').write_text(json.dumps({
        'rotation':world['Mapping'].inputs['Rotation'].default_value.z,
        'strength':world['Background'].inputs['Strength'].default_value,
        'camera': [list(row) for row in cam.matrix_world],
        'lens':cam.data.lens,'sensor_fit':cam.data.sensor_fit,
        'sensor_width':cam.data.sensor_width,'sensor_height':cam.data.sensor_height,
        'clip_start':cam.data.clip_start,'clip_end':cam.data.clip_end,
        'volume':{key:(list(scatter.inputs[key].default_value) if key=='Color'
                       else scatter.inputs[key].default_value)
                  for key in ('Color','Density','Anisotropy')},
    },indent=2))
    (root/'source.json').write_text(json.dumps(inventory(scene),separators=(',',':')))
    masks = {}
    folder = root/'opacity'
    folder.mkdir(exist_ok=True)
    for material in bpy.data.materials:
        if not material.node_tree or not material.users:
            continue
        tree = material.node_tree
        if not any(node.type == 'BSDF_TRANSPARENT' for node in tree.nodes):
            continue
        opacity = next((node.image for node in tree.nodes if node.type == 'TEX_IMAGE'
                        and node.image and 'opacity.png' in node.image.name), None)
        if opacity is None or opacity.packed_file is None:
            continue
        path = folder / f'{len(masks):02d}.png'
        path.write_bytes(opacity.packed_file.data)
        masks[material.name] = str(path.relative_to(root))
    (root/'opacity-source.json').write_text(json.dumps(masks, indent=2) + '\n')
    print('Source inventory complete',flush=True)
    if a.stage=='glb':
        bpy.ops.export_scene.gltf(filepath=str(root/'crossing.glb'),export_format='GLB',
            export_apply=True,export_normals=True,export_texcoords=True,export_tangents=True,
            export_all_vertex_colors=True,export_attributes=True,export_animations=False,
            export_cameras=True,use_renderable=True,export_shared_accessors=True)
elif a.stage=='original-render':
    render(scene,root/'original.exr',a.samples,a.lighting_passes)
else:
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    bpy.ops.import_scene.gltf(filepath=str(a.glb or root/'crossing.glb'))
    scene.camera=scene.objects.get('crossing')
    assert scene.camera is not None
    (root/f'{a.label}.json').write_text(json.dumps(inventory(scene),separators=(',',':')))
    data=json.loads((root/'world.json').read_text())
    from mathutils import Matrix
    scene.camera.matrix_world=Matrix(data['camera'])
    for key in ('lens','sensor_width','sensor_height','sensor_fit','clip_start','clip_end'):
        setattr(scene.camera.data,key,data[key])
    world=bpy.data.worlds.new('Audit HDR environment')
    scene.world=world
    world.use_nodes=True
    tree=world.node_tree
    tree.nodes.clear()
    env=tree.nodes.new('ShaderNodeTexEnvironment')
    env.image=bpy.data.images.load(str(root/'world.hdr'))
    mapping=tree.nodes.new('ShaderNodeMapping')
    mapping.inputs['Rotation'].default_value=(0,0,data['rotation'])
    geometry=tree.nodes.new('ShaderNodeNewGeometry')
    reverse=tree.nodes.new('ShaderNodeVectorMath')
    reverse.operation='SCALE'
    reverse.inputs['Scale'].default_value=-1
    background=tree.nodes.new('ShaderNodeBackground')
    background.inputs['Strength'].default_value=data['strength']
    output=tree.nodes.new('ShaderNodeOutputWorld')
    for out,inp in [(geometry.outputs['Incoming'],reverse.inputs[0]),(reverse.outputs[0],mapping.inputs[0]),
                    (mapping.outputs[0],env.inputs[0]),(env.outputs[0],background.inputs[0]),
                    (background.outputs[0],output.inputs['Surface'])]:
        tree.links.new(out,inp)
    volume = scene.objects['Canal atmosphere domain']
    material = bpy.data.materials.new('Audit atmosphere')
    material.use_nodes=True
    nodes=material.node_tree.nodes
    nodes.clear()
    scatter=nodes.new('ShaderNodeVolumeScatter')
    for key,val in data['volume'].items():
        scatter.inputs[key].default_value=val
    material.node_tree.links.new(scatter.outputs[0],nodes.new('ShaderNodeOutputMaterial').inputs['Volume'])
    volume.data.materials.clear()
    volume.data.materials.append(material)
    render(scene,root/f'{a.label}.exr',a.samples,a.lighting_passes)
