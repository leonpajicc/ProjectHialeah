"""Export the packed Redland canal review as a walkable VICE preview."""
from argparse import ArgumentParser
from collections import defaultdict
from functools import lru_cache
from io import BytesIO
import json
from math import atan, degrees, pi
from pathlib import Path
import shutil
import sys
from uuid import NAMESPACE_URL, uuid5

import bpy
from mathutils import Quaternion, Vector
from mathutils.bvhtree import BVHTree
import numpy as np
from PIL import Image


parser = ArgumentParser(description=__doc__)
parser.add_argument('--output', required=True, type=Path)
parser.add_argument('--vice', required=True, type=Path)
parser.add_argument('--hialeah', default=Path(__file__).resolve().parents[2], type=Path)
parser.add_argument('--view', default='crossing', choices=('crossing', 'towpath'))
parser.add_argument('--probe', type=Path)
parser.add_argument('--canal-site', action='store_true', help='Export resources for the shared Redland World')
parser.add_argument('--geometry', choices=('preview', 'source'), default='preview',
                    help='Preserve source triangles and placements for a geometry audit')
parser.add_argument('--foliage', choices=('blend', 'coverage'), default='blend',
                    help='Choose the source-geometry alpha treatment for matched audits')
parser.add_argument('--mesh-path', choices=('dense', 'streamed-opaque'), default='dense',
                    help='Cook static opaque meshes for view-dependent selection')
args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
source_audit = args.geometry == 'source'
preserve_geometry = source_audit or args.canal_site
if not preserve_geometry and (args.foliage != 'blend' or args.mesh_path != 'dense'):
    parser.error('--foliage and --mesh-path controls require --geometry source')
root = args.output.resolve()
assets = root / 'assets'
for folder in ('environment', 'materials', 'meshes', 'shaders', 'textures', 'worlds'):
    (assets / folder).mkdir(parents=True, exist_ok=True)

scene = bpy.context.scene
depsgraph = bpy.context.evaluated_depsgraph_get()
axis = np.array(((1, 0, 0), (0, 0, 1), (0, -1, 0)), dtype='f')
axis_rotation = Quaternion((1, 0, 0), -pi / 2)
rng = np.random.default_rng(921)
resources = set()
mesh_triangles = {}
foliage_materials = set()
entities = []
materials = {}
material_audit = {}
geometry_audit = {}
world_pose = '0 0 0 1 1 1 1'
sys.path.insert(0, str(args.hialeah.resolve()))
from redland.art_review.opacity import pack_foliage_opacity
from redland.canal import water_normals
from redland.site_layout import BRIDGE_STATION, CANAL_CENTER, GROUND_ELEVATION, runtime_id
sys.path.insert(0, str(args.vice.resolve() / 'tools/blender_export'))
from texture_channels import to_vice_tangent_normal


def uid(name):
    return str(uuid5(NAMESPACE_URL, 'hialeah/redland/site-preview/' + name))


def fields(values):
    return ' '.join(f'{value:.7g}' for value in values)


def entity(name, fields_, loc=(0, 0, 0), rotation=world_pose, explicit_id=None):
    if args.canal_site:
        x, y, z = loc
        loc = (-z - BRIDGE_STATION, y - GROUND_ELEVATION, x + CANAL_CENTER)
        rx, ry, rz, rw, sx, sy, sz = map(float, rotation.split())
        # Premultiply the local rotation by -90 degrees about Y.
        c = 2 ** -.5
        rotation = fields((c*(rx-rz), c*(ry-rw), c*(rz+rx), c*(rw+ry), sx, sy, sz))
    entities.append(f'entity {explicit_id or uid(name)} spatial {fields(loc)} 1 transform {rotation} {fields_}')


def texture_source(name, image, space, coverage=False):
    identifier = uid('texture/' + name)
    coverage_line = 'alpha_coverage 0.5\n' if coverage else ''
    (assets / 'textures' / (name + '.vtex')).write_text(
        f'vice-texture-source 1\nid {identifier}\nimage "textures/{image}"\ncolor_space {space}\n{coverage_line}')
    return identifier


def ppm(name, image, space='linear'):
    height, width, _ = image.shape
    filename = name + '.ppm'
    (assets / 'textures' / filename).write_bytes(f'P6\n{width} {height}\n255\n'.encode() + image.tobytes())
    return texture_source(name, filename, space)


def swatch(name, rgb, space='linear'):
    return ppm("canal-" + name if args.canal_site else name, np.array([[rgb]], dtype='B'), space)


white = swatch('white', (255, 255, 255), 'srgb')
flat = swatch('flat', (128, 128, 255))
data = swatch('data', (255, 255, 255))


@lru_cache(maxsize=16)
def pixels(image):
    width, height = image.size
    values = np.empty(width * height * 4, dtype='f')
    image.pixels.foreach_get(values)
    return values.reshape(height, width, 4)


def packed(image):
    if not image.packed_file:
        raise ValueError(f'Missing packed image {image.name}')
    return image.packed_file.data


def export_texture(image, name, space, *, tangent_normal=False):
    filename = name + '.png'
    path = assets / 'textures' / filename
    contents = packed(image)
    if tangent_normal:
        with Image.open(BytesIO(contents)) as decoded:
            to_vice_tangent_normal(decoded).save(path, compress_level=2)
    elif image.file_format == 'PNG':
        path.write_bytes(contents)
    else:
        with Image.open(BytesIO(contents)) as decoded:
            decoded.convert('RGB').save(path, compress_level=2)
    return texture_source(name, filename, space)


def input_source(socket):
    return socket.links[0].from_node if socket.is_linked else None


def upstream_image(socket):
    node = input_source(socket)
    if node is None:
        return None
    if node.type == 'TEX_IMAGE':
        return node
    if node.type == 'NORMAL_MAP':
        return upstream_image(node.inputs['Color'])
    if node.type == 'MIX_RGB':
        return upstream_image(node.inputs[1])
    if node.type == 'MIX':
        name = 'Color' if node.data_type == 'RGBA' else node.data_type
        options = [item for item in node.inputs if item.name == 'A' and item.type == name.upper()]
        if options:
            return upstream_image(options[0]) or next(
                (candidate for item in node.inputs if item.name == 'B' and
                 (candidate := upstream_image(item)) is not None), None)
    return next((candidate for item in node.inputs
                 if (candidate := upstream_image(item)) is not None), None)


def nearest(image, uv):
    height, width = image.shape[:2]
    ij = np.floor((uv % 1) * (width, height)).astype('int32')
    return image[ij[..., 1] % height, ij[..., 0] % width]


def linear_rgb(rgb):
    return np.where(rgb < .04045, rgb / 12.92, ((rgb + .055) / 1.055) ** 2.4)


def srgb(rgb):
    return np.where(rgb < .0031308, 12.92 * rgb, 1.055 * np.power(np.maximum(rgb, 0), 1 / 2.4) - .055)


def byte(rgb):
    return np.rint(np.clip(rgb, 0, 1) * 255).astype('uint8')


ground_name = 'Grass, limestone and service-lane soil'
water_name = 'Canal water, dielectric and suspended sediment'
atlas_bounds = (-24, -7, 24, 56)


def terrain_atlas(shader):
    print('Baking terrain layers', flush=True)
    mesh = scene.objects['Continuous cut bank and towpath'].data
    grid = np.empty(len(mesh.vertices) * 3, dtype='f')
    mesh.vertices.foreach_get('co', grid)
    grid = grid.reshape(-1, 3)
    width = np.count_nonzero(grid[:, 1] == grid[0, 1])
    grid = grid.reshape(-1, width, 3)
    weights = np.empty(len(mesh.vertices) * 4, dtype='f')
    mesh.color_attributes['Terrain weights'].data.foreach_get('color', weights)
    weights = weights.reshape(-1, width, 4)
    x0, y0, x1, y1 = atlas_bounds
    nx, ny = 2048, 2560
    xx = np.linspace(x0, x1, nx, endpoint=False, dtype='f') + (x1 - x0) / (nx * 2)
    yy = np.linspace(y0, y1, ny, endpoint=False, dtype='f') + (y1 - y0) / (ny * 2)
    rows = grid[:, 0, 1]
    rgb = np.empty((ny, nx, 3), dtype='B')
    normal = np.empty_like(rgb)
    orm = np.empty_like(rgb)
    tree = shader.id_data
    maps = [[(pixels(node.image), float(input_source(node.inputs[0]).inputs['Scale'].default_value))
             for node in tree.nodes if node.type == 'TEX_IMAGE'][i::3] for i in range(3)]
    maps[0] = [(linear_rgb(img[:, :, :3]), scale) for img, scale in maps[0]]
    for row, y in enumerate(yy):
        high = min(max(np.searchsorted(rows, y), 1), len(rows) - 1)
        low = high - 1
        t = (y - rows[low]) / (rows[high] - rows[low])
        masks = np.array([(1 - t) * np.interp(xx, grid[low, :, 0], weights[low, :, c]) +
                          t * np.interp(xx, grid[high, :, 0], weights[high, :, c])
                          for c in range(4)], dtype='f').T[..., None]
        uv = np.column_stack((xx, np.full(nx, y)))
        values = []
        for layers in maps:
            original, soil, lane, litter = (nearest(img, uv * scale)[:, :3] for img, scale in layers)
            for mask, layer in ((3, litter), (0, soil), (1, lane)):
                original = original + masks[:, mask] * (layer - original)
            values.append(original)
        rgb[row] = byte(srgb(values[0] * (1 - masks[:, 2] * (.38, .31, .37))))
        normal[row] = byte(.5 + (values[2] - .5) * .72)
        orm[row, :, 0] = 255
        orm[row, :, 1] = byte(values[1][:, 0] * (.98 - .36 * masks[:, 2, 0]))
        orm[row, :, 2] = 255
    if preserve_geometry:
        normal[..., 1] = 255 - normal[..., 1]
    return (ppm('terrain-color', rgb[::-1], 'srgb'), ppm('terrain-normal', normal[::-1]),
            ppm('terrain-orm', orm[::-1]))


def write_material(mat):
    if mat.name in materials:
        return materials[mat.name]
    name = uid('material/' + mat.name)
    tree = mat.node_tree
    shader = next(node for node in tree.nodes if node.type == 'BSDF_PRINCIPLED')
    base = tuple(shader.inputs['Base Color'].default_value[:3])
    rough = shader.inputs['Roughness'].default_value
    metal = shader.inputs['Metallic'].default_value
    base_node = upstream_image(shader.inputs['Base Color'])
    normal_node = upstream_image(shader.inputs['Normal'])
    rough_node = upstream_image(shader.inputs['Roughness'])
    alpha_node = next((node for node in tree.nodes if node.type == 'TEX_IMAGE'
                       and node.image and 'opacity.png' in node.image.name), None)
    if mat.name == 'canopy' and base_node and base_node.outputs['Alpha'].is_linked:
        alpha_node = base_node
    blended = preserve_geometry and alpha_node is not None
    masked = blended and (args.canal_site or args.foliage == 'coverage')
    base_tex, normal_tex, orm = white, flat, data
    uv_scale = (1, 1)
    uv_layer = None
    strength = 0
    if mat.name == ground_name:
        base_tex, normal_tex, orm = terrain_atlas(shader)
        base, rough, strength = (1, 1, 1), 1, 1
    elif base_node:
        if not blended:
            base_tex = export_texture(base_node.image, name + '-color', 'srgb')
        base = (1, 1, 1)
        vector = input_source(base_node.inputs['Vector'])
        if vector and vector.type == 'VECT_MATH' and vector.operation == 'SCALE':
            value = vector.inputs['Scale'].default_value
            uv_scale = (value, value)
        elif vector and vector.type == 'MAPPING':
            uv_scale = tuple(vector.inputs['Scale'].default_value[:2])
        if normal_node:
            normal_tex = export_texture(normal_node.image, name + '-normal', 'linear',
                                        tangent_normal=preserve_geometry)
            strength = .8
            normal_map = input_source(shader.inputs['Normal'])
            if preserve_geometry and normal_map.type == 'NORMAL_MAP':
                strength = normal_map.inputs['Strength'].default_value
        if rough_node:
            rough_input = shader.inputs['Roughness']
            channel = 0
            if args.canal_site and rough_input.is_linked:
                source = rough_input.links[0]
                if source.from_node.type == 'SEPARATE_COLOR':
                    channel = {'Red': 0, 'Green': 1, 'Blue': 2}[source.from_socket.name]
            roughmap = pixels(rough_node.image)[:, :, channel]
            ry, rx = roughmap.shape
            step = 1 if source_audit else max(1, min(rx, ry) // 512)
            roughmap = roughmap[::step, ::step]
            channels = np.stack((np.ones_like(roughmap), roughmap, np.ones_like(roughmap)), axis=-1)
            orm = ppm(name + '-orm', byte(channels[::-1]))
            rough = 1
    if alpha_node and not preserve_geometry:
        strength = min(strength, .55)
    if preserve_geometry and base_node:
        coordinates = input_source(base_node.inputs['Vector'])
        if coordinates and coordinates.type == 'MAPPING':
            coordinates = input_source(coordinates.inputs['Vector'])
        if coordinates and coordinates.type == 'UVMAP':
            uv_layer = coordinates.uv_map
    if blended:
        foliage_materials.add(name)
        filename = name + '-rgba.png'
        # Copy the unmodified color pixels and retain the authored opacity
        # channel. VICE's existing v5 path consumes straight-alpha RGBA.
        with Image.open(BytesIO(packed(base_node.image))) as decoded:
            rgba = decoded.convert('RGBA')
        if alpha_node != base_node:
            with Image.open(BytesIO(packed(alpha_node.image))) as opacity:
                rgba = pack_foliage_opacity(rgba, opacity)
        rgba.save(assets / 'textures' / filename, compress_level=2)
        base_tex = texture_source(name + '-rgba', filename, 'srgb', coverage=masked)
    if mat.name == water_name:
        normal_name = 'canal-site-water-normal' if args.canal_site else 'water-normal'
        water_normals(assets / 'textures' / (normal_name + '.png'))
        normal_tex = texture_source(normal_name, normal_name + '.png', 'linear')
        base, rough, strength = (.045, .041, .021), .036, .46
    version, shader_file, vertex, fragment, alpha = (
        (5, 'vice_surface_v3.hlsl', 'vice_surface_vs', 'vice_water_surface_fs', '.62') if mat.name == water_name
        else (5, 'vice_surface_v3.hlsl', 'vice_surface_vs', 'vice_masked_foliage_fs', '1') if masked
        else (5, 'vice_surface_v3.hlsl', 'vice_surface_vs', 'vice_surface_fs', '1') if blended
        else (4, 'vice_gpu_pbr_surface.hlsl', 'vice_gpu_pbr_vs', 'vice_gpu_pbr_fs', '1'))
    address = 'clamp clamp clamp' if mat.name == ground_name else 'repeat repeat repeat'
    (assets / 'materials' / (name + '.vmat')).write_text(
        f'vice-render-material {version}\nid {name}\nshader "shaders/{shader_file}"\n'
        f'vertex {vertex}\nfragment {fragment}\nbase_color {fields(base)} {alpha}\n'
        f'metallic {metal:.5g}\nroughness {rough:.5g}\nbase_color_texture {base_tex}\n'
        f'normal_texture {normal_tex}\norm_texture {orm}\nemissive_texture {white}\n'
        f'normal_scale {strength:.5g}\nemissive_color 0 0 0\nemissive_intensity 0\n'
        f'sampler linear linear linear {address} 6\n')
    if args.canal_site and mat.name == water_name:
        rain = runtime_id(0x39)
        material_source = (assets / 'materials' / (name + '.vmat')).read_text()
        (assets / 'materials' / (rain + '.vmat')).write_text(
            material_source.replace(f'id {name}', f'id {rain}')
            .replace('vice_water_surface_fs', 'vice_rain_water_surface_fs')
            .replace(f'roughness {rough:.5g}', 'roughness .14'))
        resources.update((name, rain))
    alpha_map = None
    if alpha_node and not preserve_geometry:
        channel = 0 if alpha_node != base_node else 3
        alpha_map = np.ascontiguousarray(pixels(alpha_node.image)[:, :, channel])
    material_audit[mat.name] = {
        'id': name,
        'render_material_version': version,
        'base_image': base_node.image.name if base_node else None,
        'base_resolution': list(base_node.image.size) if base_node else None,
        'normal_image': normal_node.image.name if normal_node else None,
        'normal_resolution': list(normal_node.image.size) if normal_node else None,
        'opacity_image': alpha_node.image.name if alpha_node else None,
        'opacity_resolution': list(alpha_node.image.size) if alpha_node else None,
        'opacity_path': 'coverage' if masked else 'blend' if blended else 'geometric-cutout' if alpha_node else 'opaque',
        'uv_layer': uv_layer,
    }
    result = (name, uv_scale, alpha_map, uv_layer)
    materials[mat.name] = result
    return result


def read_array(collection, field, width, dtype='f'):
    result = np.empty(len(collection) * width, dtype=dtype)
    collection.foreach_get(field, result)
    return result.reshape(-1, width)


def subdivide_faces(faces):
    mid = (faces + np.roll(faces, -1, axis=1)) * .5
    pattern = ((0, 3, 5), (3, 1, 4), (5, 4, 2), (3, 4, 5))
    return np.concatenate((faces, mid), axis=1)[:, pattern].reshape(-1, 3, 11)


def clip_large_cards(vertices, tris, coverage):
    # Cypress branches are authored as individual alpha cards. Subdivide
    # those cards finely so the raster and ray paths see the same outline.
    faces = vertices[tris]
    for _ in range(5):
        faces = subdivide_faces(faces)
    keep = nearest(coverage, faces[:, :, -2:].mean(axis=1)) > .43
    clipped = faces[keep].reshape(-1, 11)
    return clipped, np.arange(len(clipped), dtype='i').reshape(-1, 3)


def expand_leaf_geometry(vertices, tris):
    # Thicken the proxy canopy after decimation while retaining its shape
    # and its original texture coordinates.
    faces = vertices[tris]
    xyz = faces[:, :, :3]
    center = xyz.mean(axis=1, keepdims=True)
    maximum = np.linalg.norm(xyz - center, axis=2).max(axis=1)[:, None, None]
    scale = np.maximum(1, np.minimum(3.2, .32 / np.maximum(maximum, 1e-6)))
    xyz[:] = center + (xyz - center) * scale
    vertices = faces.reshape(-1, 11)
    return vertices, np.arange(len(vertices), dtype='i').reshape(-1, 3)


def clip_cards(vertices, tris, coverage, refine=False):
    coordinates = vertices[:, -2:]
    points = coordinates[tris]
    corners = nearest(coverage, points)
    center = nearest(coverage, points.mean(axis=1))
    if not refine:
        # Keep triangles whose interior has enough covered samples.
        edges = nearest(coverage, (points + np.roll(points, 1, axis=1)) * .5)
        keep = (((corners > .3).sum(axis=1) + (edges > .3).sum(axis=1) + (center > .35)) >= 2)
        return vertices, tris[keep]
    solid = (corners > .62).all(axis=1) & (center > .58)
    keep = (corners > .17).any(axis=1) | (center > .21)
    candidate = tris[keep & ~solid]
    original = vertices[candidate]
    mid = (original + np.roll(original, -1, axis=1)) * .5
    subdivisions = np.concatenate((original, mid), axis=1)
    patterns = np.array(((0, 3, 5), (3, 1, 4), (5, 4, 2), (3, 4, 5)))
    scores = nearest(coverage, subdivisions[:, patterns, -2:].mean(axis=2))
    shapes = subdivisions[:, patterns][scores > .35].reshape(-1, 11)
    added = np.arange(len(vertices), len(vertices) + len(shapes), dtype='int32').reshape(-1, 3)
    return np.concatenate((vertices, shapes)), np.concatenate((tris[solid], added))


# Triangle targets for the exceptionally dense imported scans. Blender's
# collapse modifier generates shared, UV-preserving derivatives. All other
# meshes keep their evaluated geometry, with the author's original placement.
scan_lod_targets = {
    'jacaranda_tree_branches': 300_000,
    'tree_small_02_trunk': 200_000,
    'coast_rocks_05': 64_000,
    'root_cluster_01': 32_000,
    'shrub_04': 12_000,
}


def evaluate_canal_mesh(obj):
    evaluated = obj.evaluated_get(depsgraph) if obj.modifiers else obj
    mesh = evaluated.data
    mesh.calc_loop_triangles()
    targets = [scan_lod_targets[mat.name] for mat in mesh.materials
               if mat and mat.name in scan_lod_targets]
    if not args.canal_site or not targets or len(mesh.loop_triangles) <= min(targets):
        return mesh, None
    count = len(mesh.loop_triangles)
    derivative = bpy.data.objects.new('Canal runtime scan LOD', mesh)
    scene.collection.objects.link(derivative)
    modifier = derivative.modifiers.new('Runtime scan derivative', 'DECIMATE')
    modifier.ratio = min(targets) / count
    modifier.use_collapse_triangulate = True
    bpy.context.view_layer.update()
    result = derivative.evaluated_get(depsgraph).data
    result.calc_loop_triangles()
    print(f'{mesh.name}: Blender collapse {count:,} → {len(result.loop_triangles):,}', flush=True)
    return result, derivative


def get_parts(obj):
    mesh, derivative = evaluate_canal_mesh(obj)
    positions = read_array(mesh.vertices, 'co', 3)
    indices = read_array(mesh.loops, 'vertex_index', 1, 'i')[:, 0]
    face_loops = read_array(mesh.loop_triangles, 'loops', 3, 'i')
    slots = read_array(mesh.loop_triangles, 'material_index', 1, 'i')[:, 0]
    # Large dense scans use vertex normals to avoid materializing per-corner normals
    # for millions of unused corners.
    huge = not preserve_geometry and len(face_loops) > 160000
    if huge:
        all_normals = read_array(mesh.vertex_normals, 'vector', 3)
    else:
        all_normals = read_array(mesh.corner_normals, 'vector', 3)
    parts = []
    for index, mat in enumerate(mesh.materials):
        if mat is None or mat.name == 'Canal air':
            continue
        material, uv_scale, coverage, uv_layer = write_material(mat)
        tris = face_loops[slots == index]
        if mat.name == water_name:
            local = positions[indices[tris]]
            tris = tris[np.all(local[:, :, 2] > 1.99, axis=1)]
        if not len(tris):
            continue
        if huge and len(tris) > 30000 and (coverage is not None or mat.name.startswith(('jacaranda', 'tree_small'))):
            # Meshes from these two source trees have dense, explicit leaf and bark geometry.
            # Select cells together so adjacent triangles survive reduction.
            points = positions[indices[tris]].mean(axis=1)
            scale = .11 if coverage is not None else .045
            cell = np.floor(points / scale).astype('int64')
            cell_hash = (cell * [73856093, 19349663, 83492791]).sum(axis=1) % 104729
            target = 52000 if coverage is not None else 14000
            tris = tris[cell_hash < 104729 * min(target / len(tris), 1)]
        used, compact = np.unique(tris, return_inverse=True)
        tris = compact.reshape(-1, 3).astype('i')
        group = indices[used]
        pos = positions[group]
        spaces = mesh.uv_layers
        uv_source = spaces.get(uv_layer) if uv_layer else spaces.active
        if uv_layer and uv_source is None:
            raise ValueError(f'{mesh.name} is missing the UV layer {uv_layer!r} used by {mat.name}')
        uv = (read_array(uv_source.uv, 'vector', 2)[used] if uv_source
              else np.zeros((len(used), 2), dtype='f'))
        uv = uv * np.asarray(uv_scale, dtype='f')
        normals = all_normals[group] if huge else all_normals[used]
        colors = np.ones((len(pos), 3), dtype='f')
        if mat.name == ground_name:
            u0, v0, u1, v1 = atlas_bounds
            uv = (pos[:, :2] - (u0, v0)) / (u1 - u0, v1 - v0)
        elif mat.name == water_name:
            # Replace the single quad with strips so the water shader receives a bank-to-bed depth field.
            x, y = np.meshgrid(np.linspace(-4.75, 4.75, 51), np.linspace(-6.5, 52.5, 91))
            pos = np.column_stack((x.ravel(), (y - 23).ravel(), np.full(x.size, 2)))
            normals = np.tile((0, 0, 1), (len(pos), 1))
            uv = pos[:, :2] / 2.6
            center = .2 * np.sin(.13 * y) + .34 * np.sin(.054 * y + .8)
            depth = np.clip((3 - np.abs(x - center)) * .88, .005, 1.18)
            colors = np.column_stack((depth.ravel() / 4, np.ones((len(pos), 2))))
            starts = np.arange(x.size).reshape(x.shape)[:-1, :-1].ravel()
            tris = np.concatenate((np.column_stack((starts, starts + 1, starts + 52)),
                                   np.column_stack((starts, starts + 52, starts + 51))))
        vertices = np.column_stack((pos, colors, normals, uv)).astype('f')
        if not preserve_geometry and mat.name == 'canopy' and coverage is not None:
            vertices, tris = clip_large_cards(vertices, tris, coverage)
        elif not preserve_geometry and coverage is not None:
            vertices, tris = clip_cards(vertices, tris, coverage, len(tris) < 100)
            if mat.name in ('jacaranda_tree_leaves', 'tree_small_02_leaves'):
                vertices, tris = expand_leaf_geometry(vertices, tris)
        if not preserve_geometry and mat.name in ('coast_rocks_05', 'root_cluster_01'):
            # Collapse nearby scan vertices and remove newly degenerate triangles.
            extent = np.ptp(pos, axis=0).max()
            snapped = np.rint(vertices[:, :3] * (72 / max(.1, extent))).astype('i')
            _, first, indices_ = np.unique(snapped, axis=0, return_index=True, return_inverse=True)
            vertices = vertices[first]
            tris = indices_[tris]
            tris = tris[(tris[:, 0] != tris[:, 1]) & (tris[:, 1] != tris[:, 2]) & (tris[:, 0] != tris[:, 2])]
        if len(tris):
            used, compact = np.unique(tris, return_inverse=True)
            vertices = vertices[used].copy()
            vertices[:, -1] = 1 - vertices[:, -1]
            parts.append((material, vertices, compact.reshape(-1, 3).astype('i')))
    return parts


def attribute_indexed_parts(vertices, triangles):
    """Index identical full vertex records inside the cooker's mesh limits."""
    # Share only when position, normal, color and UV agree. In particular,
    # UV seams and authored hard normals must not be welded together.
    for start in range(0, len(triangles), 500_000):
        selected = triangles[start:start + 500_000]
        used, corners = np.unique(selected, return_inverse=True)
        records = np.ascontiguousarray(vertices[used])
        key = records.view(np.dtype((np.void, records.dtype.itemsize * records.shape[1]))).ravel()
        _, distinct, indices = np.unique(key, return_index=True, return_inverse=True)
        indices = indices[corners].reshape(-1, 3).astype('i')
        if np.any((indices[:, 0] == indices[:, 1]) | (indices[:, 1] == indices[:, 2]) |
                  (indices[:, 0] == indices[:, 2])):
            # A degenerate authored face can still have three distinct corner
            # indices. Keep those indices so auditing does not drop faces.
            yield records, corners.reshape(-1, 3).astype('i')
        else:
            yield records[distinct], indices


def write_mesh(name, vertices, triangles, path_mode='dense'):
    mesh_id = uid('mesh/' + name)
    path = assets / 'meshes' / (mesh_id + '.vmesh')
    with path.open('w') as handle:
        handle.write(f'vice-mesh-source 2\nname {mesh_id}\nid {mesh_id}\nvirtual_geometry {path_mode}\n')
        precision = '%.9g' if preserve_geometry else '%.6g'
        np.savetxt(handle, vertices, fmt='vertex ' + ' '.join([precision] * 11))
        np.savetxt(handle, triangles, fmt='triangle %d %d %d')
    mesh_triangles[mesh_id] = len(triangles)
    resources.add(mesh_id)
    return mesh_id


def visible(name, mesh_id, material, position=(0, 0, 0), pose=world_pose):
    resources.add(material)
    is_site_water = args.canal_site and material == uid('material/' + water_name)
    explicit_id = runtime_id(0x37) if is_site_water else None
    entity('draw/' + name, f'resource render_mesh {mesh_id} resource render_material {material}',
           position, pose, explicit_id=explicit_id)


def transform_vertices(vertices, matrix=None):
    result = vertices.copy()
    if matrix is None:
        result[:, :3] = vertices[:, :3] @ axis.T
        result[:, 6:9] = vertices[:, 6:9] @ axis.T
    else:
        linear = np.asarray(matrix.to_3x3(), dtype='f')
        result[:, :3] = (vertices[:, :3] @ linear.T + np.asarray(matrix.translation)) @ axis.T
        result[:, 6:9] = vertices[:, 6:9] @ np.linalg.inv(linear) @ axis.T
    ns = result[:, 6:9]
    length = np.linalg.norm(ns, axis=1)
    ns[length < 1e-6] = (0, 1, 0)
    ns /= np.linalg.norm(ns, axis=1, keepdims=True)
    return result


scene_objects = [obj for obj in scene.objects if obj.type == 'MESH' and not obj.hide_render
                 and obj.name != 'Canal atmosphere domain']
groups = defaultdict(list)
for obj in scene_objects:
    groups[obj.data.name if not obj.modifiers else obj.name + '/evaluated'].append(obj)
batches = defaultdict(list)
for key, objects in sorted(groups.items(), key=lambda entry: len(entry[1][0].data.polygons), reverse=True):
    original = objects[0]
    parts = get_parts(original)
    ntris = sum(len(part[2]) for part in parts)
    if not ntris:
        continue
    source_mesh = original.evaluated_get(depsgraph).data if original.modifiers else original.data
    geometry_audit[key] = {
        'source_triangles': len(source_mesh.loop_triangles),
        'exported_triangles_per_placement': ntris,
        'source_placements': len(objects),
        'materials': [mat.name if mat else None for mat in source_mesh.materials],
        'source_uvs': list(source_mesh.uv_layers.keys()),
        'source_attributes': [a.name for a in source_mesh.attributes],
    }
    if not preserve_geometry and len(objects) > 80:
        selected = []
        for obj in objects:
            x, y, _ = obj.matrix_world.translation
            distance = max(y + 2, abs(x + 5) * .8)
            probability = .95 if distance < 8 else .43 if distance < 20 else .14 if distance < 38 else .05
            if ntris > 1000:
                probability *= min(1, 1400 / ntris)
            if rng.random() < probability:
                selected.append(obj)
        objects = selected
    geometry_audit[key]['exported_placements'] = len(objects)
    # Retain individual trees and scans as instances. Nearby ground cover is
    # grouped into small, independently culled tiles to avoid a draw per tuft.
    shared_scan = args.canal_site and len(objects) > 1 and (
        ntris >= 9_000 or ntris * len(objects) > 300_000
    )
    preview_instances = not preserve_geometry and len(objects) > 1 and ntris >= 550
    if source_audit or shared_scan or preview_instances:
        opaque_materials = {entry['id'] for entry in material_audit.values()
                            if entry['render_material_version'] == 4}
        print(f'{key}: {ntris:,} triangles × {len(objects)} placements', flush=True)
        for i, (material, vertices, tris) in enumerate(parts):
            vertices = transform_vertices(vertices)
            chunks = attribute_indexed_parts(vertices, tris) if preserve_geometry else [(vertices, tris)]
            for chunk, (chunk_vertices, chunk_triangles) in enumerate(chunks):
                suffix = f'{i}/{chunk}' if preserve_geometry else str(i)
                # Keep foliage and water on matching dense paths. Limit this first
                # streamed comparison to moderate meshes with meaningful proxy counts.
                streamed = ((args.mesh_path == 'streamed-opaque' or args.canal_site) and material in opaque_materials
                            and 512 <= len(chunk_triangles) <= 24_000)
                mesh_id = write_mesh(f'{key}/{suffix}', chunk_vertices, chunk_triangles,
                                     'streamed' if streamed else 'dense')
                for obj in objects:
                    pos, rotation, scale = obj.matrix_world.decompose()
                    rotation = axis_rotation @ rotation @ axis_rotation.inverted()
                    pose = fields((*rotation[1:], rotation[0], scale.x, scale.z, scale.y))
                    visible(f'{obj.name}/{suffix}', mesh_id, material, axis @ pos, pose)
        continue
    for obj in objects:
        x, y, _ = obj.matrix_world.translation
        for material, vertices, tris in parts:
            cell = 4 if args.canal_site and material in foliage_materials else 8
            tile = (int(x // cell), int(y // cell))
            if original.name in ('Closed canal water body', 'Continuous cut bank and towpath'):
                tile = original.name
            batches[(material, tile)].append((transform_vertices(vertices, obj.matrix_world), tris))

for (material, tile), batch in batches.items():
    vertices = []
    triangles = []
    offset = 0
    for v, t in batch:
        vertices.append(v)
        triangles.append(t + offset)
        offset += len(v)
    name = f'batch/{material}/{tile}'
    vertices, triangles = np.concatenate(vertices), np.concatenate(triangles)
    if args.canal_site and material in foliage_materials:
        # Store tile geometry relative to the tile centre so sorting and
        # distance-dependent environment selection have the correct anchor.
        anchor = np.mean(vertices[:, :3], axis=0)
        vertices[:, :3] -= anchor
        for index, (v, t) in enumerate(attribute_indexed_parts(vertices, triangles)):
            mesh_id = write_mesh(f'{name}/{index}', v, t)
            visible(f'{name}/{index}', mesh_id, material, anchor)
    else:
        mesh_id = write_mesh(name, vertices, triangles)
        visible(name, mesh_id, material)

for filename in ('vice_gpu_pbr_surface.hlsl', 'vice_surface_v3.hlsl'):
    shutil.copyfile(args.vice / 'assets/shaders' / filename, assets / 'shaders' / filename)


def review_camera(name):
    obj = scene.objects[name]
    pos = axis @ obj.matrix_world.translation
    q = axis_rotation @ obj.matrix_world.to_quaternion()
    sensor_height = obj.data.sensor_height if obj.data.sensor_fit == 'VERTICAL' else obj.data.sensor_width * 9 / 16
    fov = degrees(2 * atan(sensor_height / (2 * obj.data.lens)))
    near, far = (obj.data.clip_start, obj.data.clip_end) if preserve_geometry else (.05, 205)
    return pos, fields((*q[1:], q[0], 1, 1, 1)), fov, near, far


# Preserve both authored eye positions. The walkable corridor uses low, overlapping
# collider strips for the towpath and a separate slab at the crossing deck.
def export_collisions():
    ground = scene.objects['Continuous cut bank and towpath']
    terrain = BVHTree.FromObject(ground, depsgraph)

    def height_at(x, y):
        hit, _, _, _ = terrain.ray_cast(Vector((x, y, 5)), Vector((0, 0, -1)), 10)
        return None if hit is None else hit.z

    if args.canal_site:
        # Walkable cross-sections cover the entire art patch, including the banks.
        # Tighter strips resolve the towpaths and bridge approaches.
        edges = [-22,-17,-13,-10,-8,-7,-6,-5,-4.8,-4,-3,-2,0,2,3,4,4.8,5,6,7,8,10,13,17,22]
        for y in np.arange(-6.5, 53, 1):
            for low, high in zip(edges, edges[1:]):
                x = (low + high) * .5
                height = height_at(x, y)
                if height is not None:
                    solid(f'walk/{low}/{y}', (x, height-.25, -y), (high-low+.02, .5, 1.02))
    else:
        for y in np.arange(-5.5, 44, 1):
            for x in (-10.5, -8.5, -6.5, -4.85, 4.85, 6.5, 8.5, 10.5):
                height = height_at(x, y)
                if height is not None:
                    if abs(y + actor[2]) < 1 and abs(x - actor[0]) <= 1:
                        height = actor[1]
                    solid(f'walk/{x}/{y}', (x, height-.25, -y), (1.72 if abs(x) < 5 else 2.03, .5, 1.03))
        solid('canal-floor', (0, -1.47, -20), (8.7, .5, 52))
        solid('south-limit', (0, 1, 5.5), (26, 4, .2))
        solid('north-limit', (0, 1, -44), (26, 4, .2))
        solid('west-limit', (-11.9, 1, -19), (.2, 4, 50))
        solid('east-limit', (11.9, 1, -19), (.2, 4, 50))

    structures = ('Panel bridge deck', 'Pump house masonry', 'Bridge rail')
    if not args.canal_site:
        structures += ('Galvanized rail upright',)
    for obj in scene_objects:
        if obj.name.startswith(structures):
            world_bounds = np.array([axis @ (obj.matrix_world @ Vector(corner)) for corner in obj.bound_box])
            low, high = world_bounds.min(axis=0), world_bounds.max(axis=0)
            solid('collision/' + obj.name, (low + high) / 2, high - low)


def solid(name, location, dimensions):
    entity(name, 'rigid_box static 0.5 0.5 0.5 0 0 0 0 0 0 1 0 discrete solid',
           location, fields((0, 0, 0, 1, *dimensions)))


if not args.canal_site:
    pos, pose, fov, near, far = review_camera(args.view)
    entity('camera', f'camera perspective {fov:.8g} {near:.8g} {far:.8g} primary', pos, pose,
           'a9ea1ea0-4b51-4dbd-91c8-000000000004')
    actor = (pos[0], pos[1] - 1.6, pos[2])
    entity('player', 'character 1.8 0.3 70 100 0.872664626 0.4 0.5 0 0 0 0 0 0 0', actor,
           explicit_id='a9ea1ea0-4b51-4dbd-91c8-000000000003')

export_collisions()
if args.canal_site:
    sky = next(node.image for node in scene.world.node_tree.nodes if node.type == 'TEX_ENVIRONMENT')
    (assets / 'environment/site-clear.hdr').write_bytes(packed(sky))
    if args.probe:
        probe = uid('canal-probe')
        resources.add(probe)
        shutil.copyfile(args.probe, assets / 'environment/site-probe.hdr')
        (assets / 'environment/site-probe.venv').write_text(
            f'vice-environment 1\nid {probe}\nimage "environment/site-probe.hdr"\n'
            'color_space linear\nscope local_probe\nintensity 1\nrotation_degrees -90\n'
            'irradiance_size 32 16\nspecular_size 768 384\nspecular_mips 9\n'
            'brdf_lut_size 96\nsamples 24\n')
        entity('canal-probe', f'reflection_probe 4.2 4.5 25 1 8 enabled resource reflection_environment {probe}',
               (-.2, .30, -10.5))
    (assets / 'worlds/canal.vworld').write_text(
        '\n'.join([f'resource {res}' for res in sorted(resources)] + entities) + '\n')
    reference = {}
    for view in ('crossing', 'towpath'):
        pos, pose, fov, near, far = review_camera(view)
        entity('reference-camera', f'camera perspective {fov:.8g} {near:.8g} {far:.8g} primary',
               pos, pose, runtime_id(4))
        reference[view] = entities.pop()
    (root / 'review-cameras.json').write_text(json.dumps(reference, indent=2) + '\n')
    (root / 'geometry-audit.json').write_text(json.dumps({
        'meshes': geometry_audit, 'materials': material_audit,
        'unique_runtime_triangles': sum(mesh_triangles.values()),
        'source_placements': sum(record['source_placements'] for record in geometry_audit.values()),
        'exported_placements': sum(record['exported_placements'] for record in geometry_audit.values()),
    }, indent=2) + '\n')
    print(f'Mapped {len(mesh_triangles)} canal meshes and {len(entities)} draw and collision entities', flush=True)
    sys.exit(0)

world = scene.world.node_tree
sky = next(node.image for node in world.nodes if node.type == 'TEX_ENVIRONMENT')
(assets / 'environment/sky.hdr').write_bytes(packed(sky))
image = pixels(sky)
iy, ix = np.unravel_index(np.argmax(image[:, :, :3].mean(axis=2)), image.shape[:2])
u = (ix + .5) / image.shape[1]
v = 1 - (iy + .5) / image.shape[0]
rotation = -degrees(world.nodes['Mapping'].inputs['Rotation'].default_value.z)
sky_strength = world.nodes['Background'].inputs['Strength'].default_value
longitude = (u - .5) * 360 - rotation
elevation = 90 - v * 180
sun_pose = Quaternion((0, 1, 0), (90 - longitude) * pi / 180) @ Quaternion((1, 0, 0), -elevation * pi / 180)
entity('sun', 'light directional 1 .92 .81 2.9 enabled', (0, 10, 0),
       fields((*sun_pose[1:], sun_pose[0], 1, 1, 1)))
(assets / 'environment/sky.venv').write_text(
    f'vice-environment 1\nid {uid("sky")}\nimage "environment/sky.hdr"\ncolor_space linear\nscope global\n'
    f'intensity {sky_strength:.5g}\nbackground_intensity {sky_strength:.5g}\nrotation_degrees {rotation:.6g}\n'
    f'lighting_sun_disk {u:.8g} {v:.8g} 1.15\nirradiance_size 48 24\nspecular_size 1024 512\n'
    'specular_mips 10\nbrdf_lut_size 96\nsamples 24\n')
if args.probe:
    probe = uid('canal-probe')
    resources.add(probe)
    shutil.copyfile(args.probe, assets / 'environment/canal-probe.hdr')
    (assets / 'environment/canal-probe.venv').write_text(
        f'vice-environment 1\nid {probe}\nimage "environment/canal-probe.hdr"\n'
        'color_space linear\nscope local_probe\nintensity 1\nrotation_degrees 0\n'
        'irradiance_size 32 16\nspecular_size 768 384\nspecular_mips 9\n'
        'brdf_lut_size 96\nsamples 24\n')
    entity('canal-probe', f'reflection_probe 4.2 4.5 25 1 8 enabled resource reflection_environment {probe}',
           (-.2, .30, -10.5))
(assets / 'worlds/site.vworld').write_text(
    '\n'.join(['vice-world-source 1', 'region 1 10 0 0 0 0 0 0 full none'] +
              [f'resource {res}' for res in sorted(resources)] + entities) + '\n')
(root / 'site.viceproj').write_text(
    f'vice-project 1\nid {uid("project")}\nname "Redland Canal Preview"\n'
    'game_name "Project Hialeah | Redland Canal Preview"\ngame_target "hialeah-canal-preview"\n'
    'assets "assets"\nstartup_world "worlds/site.vworld"\n')
if not preserve_geometry:
    (root / 'game').mkdir(exist_ok=True)
    shutil.copyfile(args.hialeah / 'game/first_person.hpp', root / 'game/first_person.hpp')
    (root / 'game/game.cpp').write_text('#include "first_person.hpp"\n\nVICE_GAME_MODULE(hialeah::FirstPersonWalk)\n')
shutil.copyfile(args.hialeah / 'vice.lock.json', root / 'vice.lock.json')
(root / 'geometry-audit.json').write_text(json.dumps({
    'geometry_mode': args.geometry,
    'mesh_path': args.mesh_path,
    'foliage_path': args.foliage,
    'normal_basis': 'vice_derivatives' if preserve_geometry else 'legacy_preview',
    'meshes': geometry_audit,
    'materials': material_audit,
    'source_only_features': ['Canal atmosphere volume', 'Closed dielectric water volume',
        'Material shader graphs, including foliage transmission',
        'Additional vertex attributes and tangent streams beyond VICE position, RGB, normal and UV0'],
}, indent=2) + '\n')
print(f'Wrote {len(mesh_triangles)} meshes, {sum(mesh_triangles.values()):,} unique triangles, '
      f'{len(entities)} entities. Sky solar disk UV {u:.5f} {v:.5f}', flush=True)
