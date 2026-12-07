"""Export coverage-preserving leaf cards from the licensed coastal tree master."""
import argparse
import hashlib
import json
from math import sqrt
from pathlib import Path
from random import Random
from urllib.request import urlopen

from PIL import Image

from ..build_nursery import identity
from ..geometry import Geometry
from .landscape import outside

REDLAND = Path(__file__).resolve().parents[1]
CANOPY_COLOR = 'coast-leaves-color.png'
CANOPY_ALPHA = 'coast-leaves-opacity.png'
MASTER = 'island_tree_02'
LEAF_VERTICES = 21
LEAF_TRIANGLES = 24


def source_file(cache, name):
    entry = json.loads((REDLAND / 'sources.json').read_text())[name]
    path = cache / name
    if path.is_file():
        data = path.read_bytes()
    else:
        with urlopen(entry['url'], timeout=45) as response:
            data = response.read()
    if hashlib.sha256(data).hexdigest() != entry['sha256']:
        raise ValueError(f'Unexpected checksum for {name}')
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return path


def crown_name(variant):
    return f'coastal-crown-{variant}'


def read_leaves(cache):
    from struct import unpack_from

    model = json.loads(source_file(cache, MASTER + '.gltf').read_text())
    binary = source_file(cache, MASTER + '.bin').read_bytes()
    primitive, = (entry for entry in model['meshes'][0]['primitives']
                  if model['materials'][entry['material']]['name'].endswith('_leaves'))

    def values(index, components, type_code):
        accessor = model['accessors'][index]
        view = model['bufferViews'][accessor['bufferView']]
        start = view.get('byteOffset', 0) + accessor.get('byteOffset', 0)
        size = 4 * components
        if view.get('byteStride', size) != size or 'sparse' in accessor:
            raise ValueError('Unexpected stride or sparse leaf accessor')
        return unpack_from(f'<{accessor["count"] * components}{type_code}', binary, start)

    coordinates = primitive['attributes']
    positions = values(coordinates['POSITION'], 3, 'f')
    uvs = values(coordinates['TEXCOORD_0'], 2, 'f')
    indices = values(primitive['indices'], 1, 'I')
    count, remainder = divmod(len(positions), 3 * LEAF_VERTICES)
    if remainder or count * LEAF_VERTICES * 2 != len(uvs) or count * LEAF_TRIANGLES * 3 != len(indices):
        raise ValueError('The coastal master no longer uses the expected complete leaf assemblies')
    for leaf in range(count):
        begin = leaf * LEAF_VERTICES
        i = leaf * LEAF_TRIANGLES * 3
        if any(j // LEAF_VERTICES != leaf for j in indices[i:i + LEAF_TRIANGLES * 3]):
            raise ValueError(f'Triangles span more than one leaf at {leaf}')
        yield ([(positions[j * 3:j * 3 + 3], uvs[j * 2:j * 2 + 2])
                for j in range(begin, begin + LEAF_VERTICES)],
               tuple(indices[j] - begin for j in range(i, i + 3)))


def fit_leaf(rows, winding):
    """Fit a quad in the authored leaf's UV frame, keeping texture orientation."""
    u = sum(uv[0] for _, uv in rows) / len(rows)
    v = sum(uv[1] for _, uv in rows) / len(rows)
    centers = tuple(sum(p[axis] for p, _ in rows) / len(rows) for axis in range(3))
    uvs = [(s - u, t - v) for _, (s, t) in rows]
    uu = sum(s * s for s, _ in uvs)
    uv = sum(s * t for s, t in uvs)
    vv = sum(t * t for _, t in uvs)
    det = uu * vv - uv * uv
    if det <= 1.e-12:
        raise ValueError('Cannot fit a leaf with degenerate texture coordinates')
    axes = []
    for axis in range(3):
        pu = sum((p[axis] - centers[axis]) * s for (p, _), (s, _) in zip(rows, uvs))
        pv = sum((p[axis] - centers[axis]) * t for (p, _), (_, t) in zip(rows, uvs))
        axes.append(((pu * vv - pv * uv) / det, (pv * uu - pu * uv) / det))
    umin, umax = min(s for s, _ in uvs), max(s for s, _ in uvs)
    vmin, vmax = min(t for _, t in uvs), max(t for _, t in uvs)
    corners = [(umin, vmin), (umax, vmin), (umax, vmax), (umin, vmax)]
    a, b, c = (uvs[i] for i in winding)
    if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) < 0:
        corners.reverse()
    points = [tuple(center + du * s + dv * t for center, (du, dv) in zip(centers, axes))
              for s, t in corners]
    return centers, points, [(u + s, v + t) for s, t in corners]


def write_crowns(root, cache):
    """Retain every source leaf in the near crown, with two triangles per leaf."""
    color = source_file(cache, CANOPY_COLOR)
    opacity = source_file(cache, CANOPY_ALPHA)
    texture = 'coastal-crown-rgba'
    texture_id = identity('texture:' + texture)
    with Image.open(color) as diffuse, Image.open(opacity) as alpha:
        if diffuse.size != alpha.size or alpha.getextrema()[1] != 65535:
            raise ValueError('Unexpected coastal leaf texture dimensions or opacity encoding')
        rgba = diffuse.convert('RGBA')
        rgba.putalpha(Image.frombytes('L', alpha.size, bytes(value >> 8 for value in alpha.getdata())))
        rgba.save(root / 'textures' / f'{texture}.png')
    (root / 'textures' / f'{texture}.vtex').write_text(
        f'vice-texture-source 1\nid {texture_id}\nimage "textures/{texture}.png"\n'
        'color_space srgb\nalpha_coverage 0.5\n')
    geometry = Geometry()
    rng = Random(51062)
    near, far = crown_name('near'), crown_name('distant')
    for rows, winding in read_leaves(cache):
        center, points, coords = fit_leaf(rows, winding)
        geometry.face(near, points, uv=coords)
        if rng.random() < .52:
            # Offset the sampled area loss while keeping each leaf's centroid.
            scale = sqrt(1 / .52)
            larger = [tuple(c + (p - c) * scale for p, c in zip(point, center))
                      for point in points]
            geometry.face(far, larger, uv=coords)
    geometry.write(root / 'meshes', identity)
    normal = identity('texture:coast-leaves-normal')
    orm = identity('texture:coast-leaves-orm')
    for name in (near, far):
        (root / 'materials' / f'{name}.vmat').write_text(
            f'vice-render-material 5\nid {identity("material:" + name)}\n'
            'shader "shaders/vice_surface_v3.hlsl"\nvertex vice_surface_vs\n'
            'fragment vice_masked_foliage_fs\nbase_color 1 1 1 1\n'
            f'metallic 0\nroughness 1\nbase_color_texture {texture_id}\n'
            f'normal_texture {normal}\norm_texture {orm}\nemissive_texture {texture_id}\n'
            'normal_scale 0.66\nemissive_color 0 0 0\nemissive_intensity 0\n'
            'sampler linear linear linear repeat repeat repeat 6\n')
    return {name: len(triangles) for name, triangles in geometry.triangles.items()}


def replace_crowns(text):
    source_meshes = {str(identity(f'mesh:coast_leaves_{variant}')) for variant in ('near', 'distant')}
    resources = set()
    rows = []
    for row in text.splitlines():
        words = row.split()
        if row.startswith('entity ') and 'render_mesh' in words:
            mesh = words.index('render_mesh') + 1
            if words[mesh] in source_meshes:
                x, _, z = map(float, words[3:6])
                variant = 'distant' if outside(x, z) >= 52 else 'near'
                name = crown_name(variant)
                material = words.index('render_material') + 1
                words[mesh] = str(identity('mesh:' + name))
                words[material] = str(identity('material:' + name))
                resources.update((f'resource {words[mesh]}', f'resource {words[material]}'))
                row = ' '.join(words)
        rows.append(row)
    index = next(i for i, row in enumerate(rows) if row.startswith('entity '))
    rows[index:index] = sorted(resources.difference(rows))
    return '\n'.join(rows) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('assets', type=Path)
    parser.add_argument('cache', type=Path)
    args = parser.parse_args()
    print(json.dumps(write_crowns(args.assets, args.cache), indent=2))


if __name__ == '__main__':
    main()
