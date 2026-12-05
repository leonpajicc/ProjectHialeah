"""Inspect a Redland GLB and carry authored foliage coverage across its material boundary."""

import argparse
from collections import Counter
from io import BytesIO
import json
from pathlib import Path
import shutil
import struct

import numpy as np
from PIL import Image

from .opacity import pack_foliage_opacity


def read_glb(path):
    with path.open('rb') as stream:
        magic, version, total = struct.unpack('<4sII', stream.read(12))
        if magic != b'glTF' or version != 2 or total != path.stat().st_size:
            raise ValueError(f'{path} is not a complete GLB 2 file')
        size, name = struct.unpack('<I4s', stream.read(8))
        if name != b'JSON':
            raise ValueError('GLB JSON chunk is missing')
        document = json.loads(stream.read(size))
        size, name = struct.unpack('<I4s', stream.read(8))
        if name != b'BIN\0' or stream.tell() + size != total:
            raise ValueError('Expected one embedded GLB buffer')
        return document, stream.tell(), size


def embedded_image(stream, document, offset, index):
    image = document['images'][index]
    view = document['bufferViews'][image['bufferView']]
    if view['buffer'] != 0:
        raise ValueError('Expected embedded PNG or JPEG image')
    stream.seek(offset + view.get('byteOffset', 0))
    return stream.read(view['byteLength'])


def aligned(data, padding=b'\0'):
    return data + padding * (-len(data) % 4)


def append_view(document, additions, buffer_size, data):
    index = len(document['bufferViews'])
    document['bufferViews'].append({'buffer': 0, 'byteOffset': buffer_size + len(additions),
                                    'byteLength': len(data)})
    additions.extend(aligned(data))
    return index


def append_texture(document, additions, buffer_size, image, name, settings):
    with BytesIO() as png:
        image.save(png, format='PNG', compress_level=2)
        view = append_view(document, additions, buffer_size, png.getvalue())
    index = len(document['images'])
    document['images'].append({'name': name, 'bufferView': view, 'mimeType': 'image/png'})
    slot = len(document['textures'])
    document['textures'].append({**settings, 'source': index})
    return slot


def attach_terrain_atlas(stream, doc, offset, size, additions, folder):
    """Carry the crossing terrain bake as ordinary glTF PBR inputs."""
    mesh = next(mesh for mesh in doc['meshes'] if mesh['name'] == 'Continuous cut bank and towpath')
    primitives = mesh['primitives']
    if len(primitives) != 1:
        raise ValueError('Expected one material on the crossing terrain')
    primitive = primitives[0]
    attributes = primitive['attributes']
    if any(name.startswith('TEXCOORD_') and name != 'TEXCOORD_0' for name in attributes):
        raise ValueError('Crossing terrain already has another UV set')
    # The asset is authored at the origin. Blender exports world +Y as glTF -Z.
    accessor = doc['accessors'][attributes['POSITION']]
    view = doc['bufferViews'][accessor['bufferView']]
    if accessor['componentType'] != 5126 or accessor['type'] != 'VEC3' or 'sparse' in accessor:
        raise ValueError('Expected dense float32 positions on the crossing terrain')
    stream.seek(offset + view.get('byteOffset', 0))
    data = stream.read(view['byteLength'])
    positions = np.ndarray((accessor['count'], 3), dtype='<f4', buffer=data,
                           offset=accessor.get('byteOffset', 0), strides=(view.get('byteStride', 12), 4))
    uv = np.column_stack(((positions[:, 0] + 24) / 48, (56 + positions[:, 2]) / 63))
    coordinates = append_view(doc, additions, size, uv.astype('<f4').tobytes())
    attributes['TEXCOORD_1'] = len(doc['accessors'])
    doc['accessors'].append({'bufferView': coordinates, 'componentType': 5126,
                             'count': len(uv), 'type': 'VEC2'})
    sampler = len(doc.setdefault('samplers', []))
    doc['samplers'].append({'wrapS': 33071, 'wrapT': 33071, 'minFilter': 9987, 'magFilter': 9729})
    mapped = {}
    for channel in ('color', 'normal', 'orm'):
        name = 'terrain-' + channel
        with Image.open(folder / (name + '.ppm')) as image:
            slot = append_texture(doc, additions, size, image, name, {'sampler': sampler})
        mapped[channel] = {'index': slot, 'texCoord': 1}
    material = doc['materials'][primitive['material']]
    material['pbrMetallicRoughness'] = {'baseColorTexture': mapped['color'],
                                       'metallicRoughnessTexture': mapped['orm'],
                                       'metallicFactor': 0.0, 'roughnessFactor': 1.0}
    material['normalTexture'] = mapped['normal']


def repair_materials(source, destination, masks_path, terrain_maps=None):
    doc, offset, size = read_glb(source)
    masks = json.loads(masks_path.read_text())
    materials = {material.get('name'): material for material in doc['materials']}
    additions = bytearray()
    with source.open('rb') as stream:
        for name, relative_path in masks.items():
            material = materials[name]
            base_ref = material['pbrMetallicRoughness']['baseColorTexture']
            sampled_texture = doc['textures'][base_ref['index']]
            data = embedded_image(stream, doc, offset, sampled_texture['source'])
            with Image.open(BytesIO(data)) as color, Image.open(masks_path.parent / relative_path) as mask:
                result = pack_foliage_opacity(color, mask)
            base_ref['index'] = append_texture(doc, additions, size, result, f'{name} RGBA', sampled_texture)
            material['alphaMode'] = 'BLEND'
            material['doubleSided'] = True
        if terrain_maps is not None:
            attach_terrain_atlas(stream, doc, offset, size, additions, terrain_maps)

        doc['buffers'][0]['byteLength'] = size + len(additions)
        document = aligned(json.dumps(doc, separators=(',', ':')).encode(), b' ')
        total = 28 + len(document) + size + len(additions)
        stream.seek(offset)
        with destination.open('xb') as result:
            result.write(struct.pack('<4sII', b'glTF', 2, total))
            result.write(struct.pack('<I4s', len(document), b'JSON'))
            result.write(document)
            result.write(struct.pack('<I4s', size + len(additions), b'BIN\0'))
            shutil.copyfileobj(stream, result, length=1024 * 1024)
            result.write(additions)


def inspect(path):
    doc, offset, _ = read_glb(path)
    instances = Counter(node['mesh'] for node in doc['nodes'] if 'mesh' in node)
    meshes = []
    for index, mesh in enumerate(doc['meshes']):
        primitives = []
        for primitive in mesh['primitives']:
            accessor = doc['accessors'][primitive['attributes']['POSITION']]
            if primitive.get('mode', 4) != 4:
                raise ValueError('Redland inspection expects a triangle list')
            indices = doc['accessors'][primitive['indices']]['count']
            primitives.append({
                'triangles': indices // 3,
                'vertices': accessor['count'],
                'bounds': [accessor['min'], accessor['max']],
                'attributes': {
                    name: doc['accessors'][attribute]['count']
                    for name, attribute in primitive['attributes'].items()
                },
                'material': doc['materials'][primitive['material']]['name'],
            })
        meshes.append({'name': mesh['name'], 'instances': instances[index], 'parts': primitives,
                       'triangles': sum(part['triangles'] for part in primitives)})

    images = []
    with path.open('rb') as stream:
        for index, descriptor in enumerate(doc['images']):
            with Image.open(BytesIO(embedded_image(stream, doc, offset, index))) as image:
                images.append({'name': descriptor.get('name'), 'size': image.size, 'mode': image.mode,
                               'alpha_extrema': image.getchannel('A').getextrema()
                               if 'A' in image.getbands() else None})

    return {
        'mesh_instances': sum(instances.values()),
        'unique_triangles': sum(mesh['triangles'] for mesh in meshes),
        'placed_triangles': sum(mesh['triangles'] * mesh['instances'] for mesh in meshes),
        'meshes': meshes,
        'materials': doc['materials'],
        'images': images,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('glb', type=Path)
    parser.add_argument('--report', required=True, type=Path)
    parser.add_argument('--opacity-source', type=Path)
    parser.add_argument('--output-glb', type=Path)
    parser.add_argument('--terrain-maps', type=Path, help='Folder containing the crossing terrain bake')
    args = parser.parse_args()
    if bool(args.opacity_source) != bool(args.output_glb):
        parser.error('--opacity-source and --output-glb must be used together')
    if args.terrain_maps and not args.output_glb:
        parser.error('--terrain-maps requires --output-glb')
    if args.output_glb:
        repair_materials(args.glb, args.output_glb, args.opacity_source, args.terrain_maps)
    args.report.write_text(json.dumps(inspect(args.output_glb or args.glb), indent=2) + '\n')


if __name__ == '__main__':
    main()
