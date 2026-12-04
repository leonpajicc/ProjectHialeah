"""Cook the licensed, posed nursery worker with the source's embedded PBR maps."""
from io import BytesIO
from math import sqrt
from pathlib import Path

from .geometry import add, cross, mul, unit
from .plants import masked_emitter, pad_leaf_colors, read_glb


def rotation(vector, quaternion):
    axis, w = quaternion[:3], quaternion[3]
    twice_cross = mul(cross(axis, vector), 2)
    return add(add(vector, mul(twice_cross, w)), cross(axis, twice_cross))


def worker(geometry, source: Path, textures: Path):
    from PIL import Image

    data = source.read_bytes()
    model, rows = read_glb(data)
    binary_start = 28 + int.from_bytes(data[12:16], 'little')
    surfaces = {}
    masks = {}
    fabric_path = textures/'worker-fabric-normal.png'
    fabric_normal = None

    def embedded_image(info):
        image = model['images'][model['textures'][info['index']]['source']]
        view = model['bufferViews'][image['bufferView']]
        begin = binary_start + view.get('byteOffset', 0)
        return Image.open(BytesIO(data[begin:begin + view['byteLength']]))

    for index, material in enumerate(model['materials']):
        surface = f'worker_{index:02d}'
        pbr = material['pbrMetallicRoughness']
        color = embedded_image(pbr['baseColorTexture'])
        path = textures/f'{surface}-color.png'
        if material.get('alphaMode') == 'MASK':
            threshold = round(255 * material['alphaCutoff'])
            opacity = color.getchannel('A').point(lambda level: 255 if level >= threshold else 0)
            mask = textures/f'{surface}-opacity.png'
            opacity.save(mask)
            color.convert('RGB').save(path)
            pad_leaf_colors(path, mask, path)
            masks[index] = (mask, material['doubleSided'])
        else:
            if index == 13:  # Mostly inside the mouth at this worker's authored pose.
                color.thumbnail((512,512),Image.Resampling.LANCZOS)
            color.convert('RGB').save(path)
        normal = material.get('normalTexture')
        if normal:
            image_id = model['textures'][normal['index']]['source']
            if fabric_normal is None:
                # Both garments reference the same weave tile.
                fabric = embedded_image(normal).convert('RGB')
                fabric.thumbnail((512,512),Image.Resampling.LANCZOS)
                fabric.save(fabric_path)
                fabric_normal = image_id
            elif image_id != fabric_normal:
                raise ValueError('Expected the same shared normal tile on both worker garments')
        surfaces[surface] = (surface, (1,1,1), pbr['metallicFactor'],
                             pbr['roughnessFactor'], normal.get('scale',1) if normal else 0)

    def visit(index, parent_point, parent_normal):
        node = model['nodes'][index]
        scale = node.get('scale',(1,1,1))
        quaternion = node.get('rotation',(0,0,0,1))
        inv_length = 1/sqrt(sum(q*q for q in quaternion))
        quaternion = mul(quaternion, inv_length)
        translation = node.get('translation',(0,0,0))

        def point(v):
            return parent_point(add(rotation(tuple(k*t for k,t in zip(v,scale)),quaternion),translation))

        def normal(v):
            return parent_normal(rotation(tuple(k/t for k,t in zip(v,scale)),quaternion))

        for child in node.get('children',()):
            visit(child,point,normal)
        if 'mesh' not in node:
            return
        for primitive in model['meshes'][node['mesh']]['primitives']:
            material_index = primitive['material']
            surface = f'worker_{material_index:02d}'
            material = model['materials'][material_index]
            attributes = primitive['attributes']
            points = [point(v) for v in rows(attributes['POSITION'])]
            normals = [unit(normal(n)) for n in rows(attributes['NORMAL'])]
            uv = rows(attributes['TEXCOORD_0'])
            color = material['pbrMetallicRoughness']['baseColorTexture']
            transform = color.get('extensions',{}).get('KHR_texture_transform',{})
            offset, factor = transform.get('offset',(0,0)), transform.get('scale',(1,1))
            uv = [(u*factor[0]+offset[0],v*factor[1]+offset[1]) for u,v in uv]
            indices = rows(primitive['indices'])
            if material_index in masks:
                mask, double = masks[material_index]
                emit = masked_emitter(geometry,surface,(1,1,1),mask,double=double)
                for i in range(0,len(indices),3):
                    emit([(points[j],normals[j],uv[j]) for j, in indices[i:i+3]], 2)
            else:
                base = len(geometry.vertices[surface])
                geometry.vertices[surface].extend((*p,1,1,1,*n,*t) for p,n,t in zip(points,normals,uv))
                geometry.triangles[surface].extend(tuple(base+j for j, in indices[i:i+3])
                                                    for i in range(0,len(indices),3))

    for index in model['scenes'][model.get('scene',0)]['nodes']:
        visit(index,lambda v:v,lambda v:v)
    for mask, _ in masks.values():
        mask.unlink()
    return surfaces
