"""Render the generated Redland scene in Blender without editing its source assets."""

import argparse
from math import acos, atan2, cos, pi, radians, sin
from pathlib import Path
import shlex
import sys

import bpy
from mathutils import Quaternion, Vector
import numpy as np


def records(path):
    return [shlex.split(row) for row in path.read_text().splitlines() if row.strip()]


def fields(path):
    return {row[0]: row[1:] for row in records(path)}


def axis(vector):
    x, y, z = vector
    return Vector((x, -z, y))


def rotation(values):
    x, y, z, w = values[:4]
    return Quaternion((w, *axis((x, y, z)))).normalized()


def assets_by_id(folder, extension):
    result = {}
    for path in sorted(folder.glob(f'*.{extension}')):
        with path.open() as source:
            resource_id, = next(row.split()[1:] for row in source if row.startswith('id '))
        if resource_id in result:
            raise ValueError(f'Duplicate asset ID {resource_id} in {path}')
        result[resource_id] = path
    return result


def scalar(tree, source, factor):
    multiply = tree.nodes.new('ShaderNodeMath')
    multiply.operation = 'MULTIPLY'
    tree.links.new(source, multiply.inputs[0])
    multiply.inputs[1].default_value = factor
    return multiply.outputs[0]


def color(tree, left, right):
    multiply = tree.nodes.new('ShaderNodeMixRGB')
    multiply.blend_type = 'MULTIPLY'
    multiply.inputs[0].default_value = 1
    for socket, value in zip(multiply.inputs[1:], (left, right)):
        if isinstance(value, tuple):
            socket.default_value = value
        else:
            tree.links.new(value, socket)
    return multiply.outputs[0]


def load_textures(assets):
    images = {}
    for resource_id, path in assets_by_id(assets / 'textures', 'vtex').items():
        data = fields(path)
        image = bpy.data.images.load(str(assets / data['image'][0]), check_existing=False)
        # Blender defaults PPM to a linear color space. The texture manifest
        # is authoritative even when the file itself has no color metadata.
        color_space = {'linear': 'Non-Color', 'srgb': 'sRGB'}
        image.colorspace_settings.name = color_space[data['color_space'][0]]
        images[resource_id] = image
    return images


def material(path, textures):
    data = fields(path)
    if data['vice-render-material'] not in (['4'],['5']):
        raise ValueError(f'Unsupported Redland material {path}')
    surface = bpy.data.materials.new(path.stem)
    surface.use_nodes = True
    tree = surface.node_tree
    bsdf = tree.nodes.get('Principled BSDF')
    bsdf.inputs['Specular IOR Level'].default_value = .5
    bsdf.inputs['IOR'].default_value = 1.5

    def sampling(key, output='Color'):
        node = tree.nodes.new('ShaderNodeTexImage')
        node.image = textures[data[key][0]]
        sampler = data.get('sampler', ())
        if sampler[:2] == ['nearest', 'nearest']:
            node.interpolation = 'Closest'
        if sampler[3:5] == ['clamp', 'clamp']:
            node.extension = 'EXTEND'
        return node.outputs[output]

    vertex = tree.nodes.new('ShaderNodeVertexColor')
    vertex.layer_name = 'Tint'
    base = color(tree, sampling('base_color_texture'), tuple(map(float, data['base_color'])))
    fragment = data['fragment'][0]
    water = fragment in {'vice_water_surface_fs', 'vice_rain_water_surface_fs'}
    foliage = fragment in {'vice_thin_foliage_fs', 'vice_masked_foliage_fs'}
    if fragment == 'vice_masked_foliage_fs':
        alpha = tree.nodes.new('ShaderNodeMath')
        alpha.operation = 'GREATER_THAN'
        alpha.inputs[1].default_value = .5
        tree.links.new(sampling('base_color_texture', 'Alpha'), alpha.inputs[0])
        tree.links.new(alpha.outputs[0], bsdf.inputs['Alpha'])
    if water:
        bsdf.inputs['IOR'].default_value = 1.333
        bsdf.inputs['Transmission Weight'].default_value = 1.0
    elif data['vice-render-material'] == ['5'] and fragment != 'vice_masked_foliage_fs':
        alpha = scalar(tree, sampling('base_color_texture', 'Alpha'), float(data['base_color'][3]))
        tree.links.new(alpha, bsdf.inputs['Alpha'])
    tree.links.new(base if water else color(tree, base, vertex.outputs['Color']), bsdf.inputs['Base Color'])
    packed = tree.nodes.new('ShaderNodeSeparateColor')
    tree.links.new(sampling('orm_texture'), packed.inputs[0])
    orm_channels = [('roughness', 'Green')]
    if not foliage:
        orm_channels.append(('metallic', 'Blue'))
    for name, channel in orm_channels:
        tree.links.new(scalar(tree, packed.outputs[channel], float(data[name][0])),
                       bsdf.inputs[name.capitalize()])

    strength = float(data['normal_scale'][0])
    if strength:
        channels = tree.nodes.new('ShaderNodeSeparateColor')
        tree.links.new(sampling('normal_texture'), channels.inputs[0])
        combined = tree.nodes.new('ShaderNodeCombineColor')
        # VICE UV v grows down. Blender's flipped UV reverses the tangent-space Y axis.
        for name, factor in (('Red', strength), ('Green', -strength)):
            remap = tree.nodes.new('ShaderNodeMath')
            remap.operation = 'MULTIPLY_ADD'
            tree.links.new(channels.outputs[name], remap.inputs[0])
            remap.inputs[1].default_value = factor
            remap.inputs[2].default_value = .5 * (1 - factor)
            tree.links.new(remap.outputs[0], combined.inputs[name])
        tree.links.new(channels.outputs['Blue'], combined.inputs['Blue'])
        normal = tree.nodes.new('ShaderNodeNormalMap')
        tree.links.new(combined.outputs[0], normal.inputs['Color'])
        tree.links.new(normal.outputs['Normal'], bsdf.inputs['Normal'])

    emission = float(data['emissive_intensity'][0])
    if emission:
        emitted = color(tree, sampling('emissive_texture'), (*map(float, data['emissive_color']), 1))
        tree.links.new(emitted, bsdf.inputs['Emission Color'])
        bsdf.inputs['Emission Strength'].default_value = emission
    return surface


def geometry(path, surface):
    vertices, triangles = [], []
    for line in path.read_text().splitlines():
        key, *values = line.split()
        if key == 'vertex':
            vertices.append(tuple(map(float, values)))
        elif key == 'triangle':
            triangles.append(tuple(map(int, values)))
    mesh = bpy.data.meshes.new(path.stem)
    mesh.from_pydata([axis(vertex[:3]) for vertex in vertices], [], triangles)
    mesh.update()
    mesh.polygons.foreach_set('use_smooth', np.ones(len(triangles), dtype=np.bool_))
    mesh.normals_split_custom_set_from_vertices([axis(vertex[6:9]) for vertex in vertices])
    tint = mesh.color_attributes.new(name='Tint', type='FLOAT_COLOR', domain='POINT')
    tint.data.foreach_set('color', np.array([(*vertex[3:6], 1) for vertex in vertices], dtype=np.float32).ravel())
    uv = mesh.uv_layers.new(name='Source UV')
    mesh_indices = np.empty(len(mesh.loops), dtype=np.int32)
    mesh.loops.foreach_get('vertex_index', mesh_indices)
    uv.data.foreach_set('uv', np.array([(v[9], 1 - v[10]) for v in vertices],
                                      dtype=np.float32)[mesh_indices].ravel())
    mesh.materials.append(surface)
    return mesh


def cooked_geometry(path, surface):
    from cooked_audit import read_mesh

    vertices, triangles = read_mesh(path)
    mesh = bpy.data.meshes.new(path.stem)
    mesh.vertices.add(len(vertices))
    positions = np.ascontiguousarray(vertices[:, [0, 2, 1]])
    positions[:, 1] *= -1
    mesh.vertices.foreach_set('co', positions.ravel())
    mesh.loops.add(triangles.size)
    indices = np.ascontiguousarray(triangles, dtype='i').ravel()
    mesh.loops.foreach_set('vertex_index', indices)
    mesh.polygons.add(len(triangles))
    mesh.polygons.foreach_set('loop_start', np.arange(0, triangles.size, 3, dtype='i'))
    mesh.polygons.foreach_set('loop_total', np.full(len(triangles), 3, dtype='i'))
    mesh.polygons.foreach_set('use_smooth', np.ones(len(triangles), dtype=np.bool_))
    mesh.update(calc_edges=True)
    normals = np.ascontiguousarray(vertices[:, [6, 8, 7]])
    normals[:, 1] *= -1
    mesh.normals_split_custom_set_from_vertices(normals)
    tint = mesh.color_attributes.new(name='Tint', type='FLOAT_COLOR', domain='POINT')
    colors = np.ones((len(vertices), 4), dtype='f')
    colors[:, :3] = vertices[:, 3:6]
    tint.data.foreach_set('color', colors.ravel())
    uv = mesh.uv_layers.new(name='Source UV')
    coordinates = vertices[indices, 9:].copy()
    coordinates[:, 1] = 1 - coordinates[:, 1]
    uv.uv.foreach_set('vector', coordinates.ravel())
    mesh.materials.append(surface)
    return mesh


def link(scene, name, data, position, transform):
    obj = bpy.data.objects.new(name, data)
    obj.location = axis(position)
    obj.rotation_mode = 'QUATERNION'
    obj.rotation_quaternion = rotation(transform)
    obj.scale = (transform[4], transform[6], transform[5])
    scene.collection.objects.link(obj)
    return obj


def direction(u, v):
    longitude, latitude = (u - .5) * 2 * pi, v * pi
    return Vector((cos(longitude) * sin(latitude), cos(latitude), sin(longitude) * sin(latitude)))


def sky_without_sun(image, u, v, radius_degrees):
    width, height = image.size
    values = np.empty(width * height * 4, np.float32)
    image.pixels.foreach_get(values)
    pixels = values.reshape(height, width, 4)
    sun = direction(u, v)
    side = Vector((0, 1, 0) if abs(sun.y) < .9 else (1, 0, 0)).cross(sun).normalized()
    up = sun.cross(side)
    radius = radians(radius_degrees)
    ring = radius * 1.4

    def sample(ray):
        x = (atan2(ray.z, ray.x) / (2 * pi) + .5) * width - .5
        y = (1 - acos(ray.y) / pi) * height - .5
        i, j = int(np.floor(x)), int(np.floor(y))
        tx, ty = x - i, y - j
        a = pixels[j, i % width, :3] * (1 - tx) + pixels[j, (i + 1) % width, :3] * tx
        b = pixels[j + 1, i % width, :3] * (1 - tx) + pixels[j + 1, (i + 1) % width, :3] * tx
        return a * (1 - ty) + b * ty

    sky = np.mean([sample(sun * cos(ring) + (side * cos(angle) + up * sin(angle)) * sin(ring))
                   for angle in np.arange(32) * (2 * pi / 32)], axis=0)
    lon = ((np.arange(width) + .5) / width - .5) * 2 * pi
    lat = (1 - (np.arange(height) + .5) / height) * pi
    cosine = (np.sin(lat)[:, None] * (np.cos(lon) * sun.x + np.sin(lon) * sun.z)
              + np.cos(lat)[:, None] * sun.y)
    edge, inner = cos(radius), cos(radius * .78)
    t = np.clip((cosine - edge) / (inner - edge), 0, 1).astype(np.float32)[..., None]
    weight = t * t * (3 - 2 * t)
    pixels[..., :3] = pixels[..., :3] * (1 - weight) + sky * weight
    filtered = bpy.data.images.new('Sky with solar disk removed', width, height, float_buffer=True)
    filtered.pixels.foreach_set(values)
    filtered.update()
    filtered.pack()
    return filtered


def lighting(scene, assets, environment_path):
    env = fields(environment_path)
    image = bpy.data.images.load(str(assets / env['image'][0]))
    sun_disk = env.get('lighting_sun_disk')
    lighting_image = sky_without_sun(image, *map(float, sun_disk)) if sun_disk else image
    world = bpy.data.worlds.new('Measured Redland sky')
    scene.world = world
    world.use_nodes = True
    tree = world.node_tree
    nodes, join = tree.nodes, tree.links.new
    incoming = nodes.new('ShaderNodeNewGeometry').outputs['Incoming']
    reverse = nodes.new('ShaderNodeVectorMath')
    reverse.operation = 'SCALE'
    reverse.inputs['Scale'].default_value = -1
    join(incoming, reverse.inputs[0])
    orientation = nodes.new('ShaderNodeVectorRotate')
    orientation.rotation_type = 'Z_AXIS'
    orientation.inputs['Angle'].default_value = -radians(float(env['rotation_degrees'][0]))
    join(reverse.outputs[0], orientation.inputs[0])
    backgrounds = []
    for source, strength in ((lighting_image, 'intensity'), (image, 'background_intensity')):
        tex = nodes.new('ShaderNodeTexEnvironment')
        tex.image = source
        join(orientation.outputs[0], tex.inputs[0])
        background = nodes.new('ShaderNodeBackground')
        background.inputs['Strength'].default_value = float(env[strength][0])
        join(tex.outputs['Color'], background.inputs['Color'])
        backgrounds.append(background.outputs[0])
    switch = nodes.new('ShaderNodeMixShader')
    join(nodes.new('ShaderNodeLightPath').outputs['Is Camera Ray'], switch.inputs[0])
    join(backgrounds[0], switch.inputs[1])
    join(backgrounds[1], switch.inputs[2])
    join(switch.outputs[0], nodes.get('World Output').inputs[0])


def import_scene(assets, world=None, environment=None, cooked_meshes=None):
    scene = bpy.context.scene
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    textures = load_textures(assets)
    materials = {identifier: material(path, textures)
                 for identifier, path in assets_by_id(assets / 'materials', 'vmat').items()}
    meshes = assets_by_id(assets / 'meshes', 'vmesh')
    geometry_cache = {}
    for row in records(world if world is not None else assets / 'worlds' / 'nursery.vworld'):
        if row[0] != 'entity':
            continue
        position = tuple(map(float, row[3:6]))
        transform = tuple(map(float, row[8:15]))
        if 'render_mesh' in row:
            ids = row[row.index('render_mesh') + 1], row[row.index('render_material') + 1]
            if ids not in geometry_cache:
                if cooked_meshes:
                    binary = cooked_meshes / meshes[ids[0]].with_suffix('.vmeshc').name
                    geometry_cache[ids] = cooked_geometry(binary, materials[ids[1]])
                else:
                    geometry_cache[ids] = geometry(meshes[ids[0]], materials[ids[1]])
            mesh = geometry_cache[ids]
            link(scene, mesh.name, mesh, position, transform)
        if 'camera' in row:
            _, fov, clip_near, clip_far, role = row[row.index('camera') + 1:]
            if role == 'primary':
                camera = bpy.data.cameras.new('Redland spawn')
                camera.sensor_fit = 'VERTICAL'
                camera.lens = camera.sensor_height / (2 * np.tan(radians(float(fov)) / 2))
                camera.clip_start, camera.clip_end = float(clip_near), float(clip_far)
                camera_obj = link(scene, camera.name, camera, position, transform)
                # The camera's local -Z and +Y use VICE camera axes before the world basis change.
                camera_obj.rotation_quaternion = Quaternion((1, 0, 0), pi / 2) @ Quaternion(
                    (transform[3], *transform[:3])
                ).normalized()
                scene.camera = camera_obj
        if 'light' in row:
            kind, r, g, b, intensity, *tail = row[row.index('light') + 1:]
            directional = kind == 'directional'
            light = bpy.data.lights.new(kind.title(), 'SUN' if directional else 'POINT')
            light.color = tuple(map(float, (r, g, b)))
            light.energy = float(intensity)
            if directional:
                light.angle = radians(.5357)
            else:
                # Match VICE's local falloff at one quarter of the authored range.
                distance = float(tail[0]) / 4
                light.energy *= 4 * pi * distance**2 * .75**2
                light.shadow_soft_size = 0
            obj = link(scene, light.name, light, position, transform)
            obj.rotation_quaternion = Quaternion((1, 0, 0), pi / 2) @ Quaternion(
                (transform[3], *transform[:3])
            ).normalized()
    lighting(scene, assets, environment or assets / 'environment' / 'daylight.venv')
    print(f'Imported {len(geometry_cache)} meshes and {len(scene.objects)} scene objects.', flush=True)
    return scene


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--world', type=Path, help='World source used for the native camera capture')
    parser.add_argument('--environment', type=Path, help='Global VICE environment source')
    parser.add_argument('--vice', type=Path, help='Pinned VICE source checkout for cooked mesh decoding')
    parser.add_argument('--cooked-meshes', type=Path, help='Use staged mesh payloads after verifying bindings')
    parser.add_argument('--samples', type=int, default=128)
    parser.add_argument('--scale', type=int, default=100)
    parser.add_argument('--device', choices=('CPU', 'METAL'), default='CPU')
    parser.add_argument('--blend', type=Path)
    parser.add_argument('--lighting-passes', action='store_true')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    if args.cooked_meshes:
        if not args.vice:
            parser.error('--cooked-meshes requires --vice')
        sys.path.insert(0, str(args.vice.resolve() / 'tools/blender_export'))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    scene = import_scene(args.assets.resolve(), args.world, args.environment, args.cooked_meshes)
    scene.render.engine = 'CYCLES'
    if args.device == 'METAL':
        preferences = bpy.context.preferences.addons['cycles'].preferences
        preferences.compute_device_type = 'METAL'
        preferences.refresh_devices()
        devices = [d for d in preferences.devices if d.type == 'METAL']
        if not devices:
            raise RuntimeError('No Metal Cycles device available')
        for device in preferences.devices:
            device.use = device in devices
        scene.cycles.device = 'GPU'
    scene.cycles.samples = args.samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 6
    scene.cycles.glossy_bounces = 4
    scene.cycles.sample_clamp_direct = 0
    scene.cycles.sample_clamp_indirect = 0
    scene.render.resolution_x, scene.render.resolution_y = 1280, 720
    scene.render.resolution_percentage = args.scale
    layer = scene.view_layers[0]
    layer.use_pass_diffuse_direct = layer.use_pass_diffuse_indirect = layer.use_pass_diffuse_color = True
    layer.use_pass_glossy_direct = layer.use_pass_glossy_indirect = True
    layer.use_pass_normal = layer.use_pass_z = True
    if args.lighting_passes:
        from redland.art_review.cycles_passes import enable_lighting_passes
        enable_lighting_passes(scene)
    scene.render.image_settings.file_format = 'OPEN_EXR_MULTILAYER'
    scene.render.image_settings.color_depth = '32'
    scene.render.filepath = str(args.output.resolve())
    if args.blend:
        bpy.ops.wm.save_as_mainfile(filepath=str(args.blend.resolve()))
    bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    main()
