"""Import the licensed palm and build geometry for the nursery planting beds."""
import gzip
import json
from math import cos, sin, tau
from pathlib import Path
import struct

from .geometry import add, mul, unit


def accessor_reader(model,binary):
    formats = {5123:'H',5125:'I',5126:'f'}
    counts = {'SCALAR':1,'VEC2':2,'VEC3':3}

    def rows(i):
        accessor = model['accessors'][i]
        view = model['bufferViews'][accessor['bufferView']]
        element = struct.Struct('<'+formats[accessor['componentType']]*counts[accessor['type']])
        start = view.get('byteOffset',0)+accessor.get('byteOffset',0)
        stride = view.get('byteStride',element.size)
        return [element.unpack_from(binary,start+j*stride) for j in range(accessor['count'])]

    return rows


def read_glb(data):
    magic, version, size = struct.unpack_from('<4sII', data)
    if (magic, version, size) != (b'glTF', 2, len(data)):
        raise ValueError('Expected a glTF 2 GLB source')
    length, kind = struct.unpack_from('<I4s', data, 12)
    binary_length, binary_kind = struct.unpack_from('<I4s', data, 20 + length)
    if kind != b'JSON' or binary_kind != b'BIN\x00':
        raise ValueError('GLB must contain an embedded binary buffer')
    model = json.loads(data[20:20+length])
    binary = memoryview(data)[28+length:28+length+binary_length]
    return model, accessor_reader(model,binary)


def palm_meshes(geometry, source):
    model, rows = read_glb(source.read_bytes())
    for node in model['nodes']:
        if any(key in node for key in ('matrix','rotation','scale','children')):
            raise ValueError('Unexpected transform in the licensed palm source')
        offset = node.get('translation',(0,0,0))
        if node.get('name','').startswith('Trunk leaf scar'):
            # Rebuild the small trunk-scar rings at runtime density. The bark
            # scan carries the surface detail between the silhouette bands.
            primitive=model['meshes'][node['mesh']]['primitives'][0]
            bounds=model['accessors'][primitive['attributes']['POSITION']]['max']
            x,y,z=offset
            geometry.tube('palm_bark',(x,y-.014,z),(x,y+.013,z),
                          bounds[0]*.98,bounds[0],(.60,.55,.44),12,tile=.10)
            continue
        for primitive in model['meshes'][node['mesh']]['primitives']:
            if primitive.get('mode',4) != 4:
                raise ValueError('Palm source requires triangle lists')
            material = primitive['material']
            values = model['materials'][material]['pbrMetallicRoughness']['baseColorFactor']
            surface = 'palm_bark' if material == 4 else 'palm_fronds'
            color = (.65,.59,.47) if material == 4 else tuple(min(1,v*1.25) for v in values[:3])
            fields = primitive['attributes']
            positions = [add(v,offset) for v in rows(fields['POSITION'])]
            normals = rows(fields['NORMAL'])
            coords = rows(fields['TEXCOORD_0']) if 'TEXCOORD_0' in fields else [(0,0)]*len(positions)
            indices = rows(primitive['indices'])
            vertices = geometry.vertices[surface]
            start = len(vertices)
            vertices.extend((*pos,*color,*normal,*uv) for pos,normal,uv in zip(positions,normals,coords))
            geometry.triangles[surface].extend(tuple(start+indices[i+j][0] for j in range(3))
                                               for i in range(0,len(indices),3))
            if surface == 'palm_fronds':
                back = len(vertices)
                vertices.extend((*pos,*color,*mul(normal,-1),*uv) for pos,normal,uv in zip(positions,normals,coords))
                geometry.triangles[surface].extend(tuple(back+indices[i+j][0] for j in (0,2,1))
                                                   for i in range(0,len(indices),3))


def leaf(g, surface, start, angle, length, height, width, color, droop=.5):
    forward = (cos(angle),0,sin(angle))
    side = (-sin(angle),0,cos(angle))
    sections = [(0,0,.05),(.28,.49,.75),(.52,1,1),(.79,1-droop*.55,.60),(1,1-droop,.015)]
    for (t0,h0,w0),(t1,h1,w1) in zip(sections,sections[1:]):
        a = add(add(start,mul(forward,t0*length)),(0,h0*height,0))
        b = add(add(start,mul(forward,t1*length)),(0,h1*height,0))
        a_left,a_right = add(a,mul(side,width*w0)),add(a,mul(side,-width*w0))
        b_left,b_right = add(b,mul(side,width*w1)),add(b,mul(side,-width*w1))
        a_rib,b_rib = add(a,(0,width*w0*.24,0)),add(b,(0,width*w1*.24,0))
        g.face(surface,[a_left,b_left,b_rib,a_rib],color,double=True)
        g.face(surface,[a_rib,b_rib,b_right,a_right],mul(color,.91),double=True)


def rosette(g,x,y,z,size,rng):
    palette = [(0.13,.29,.052),(.22,.37,.085),(.075,.24,.075),(.31,.42,.12)]
    start = rng.random()*tau
    for j in range(11):
        angle = start+j*2.40+rng.uniform(-.18,.18)
        length = rng.uniform(.52,1.13)*size
        leaf(g,'nursery_leaves',(x,y,z),angle,length,rng.uniform(.44,.94)*size,
             rng.uniform(.037,.072)*size,rng.choice(palette),rng.uniform(.3,1.10))


def grass_tuft(g,x,y,z,size,rng):
    for j in range(7):
        blade = rng.uniform(.68,1.3)*size
        direction = rng.random()*tau
        leaf(g,'blades',(x,y,z),direction,blade,blade*rng.uniform(.55,1.15),
             blade*.055,(rng.uniform(.15,.32),rng.uniform(.24,.4),rng.uniform(.025,.08)),.53)


def masked_emitter(geometry, surface, color, opacity_source, double=True):
    """Trim the authored leaf silhouettes into geometry so they also cast cutout shadows."""
    from PIL import Image

    with Image.open(opacity_source) as image:
        width,height=image.size
        threshold=image.getextrema()[1]*.5
        mask=image.copy()
    pixels=mask.load()

    def covered(row):
        _,_,(u,v)=row
        return pixels[min(width-1,max(0,int(u*width))),min(height-1,max(0,int(v*height)))]>=threshold

    def midpoint(a,b):
        return tuple(mul(add(left,right),.5) for left,right in zip(a,b))

    def emit(rows, depth):
        a,b,c=rows
        ab,bc,ca=midpoint(a,b),midpoint(b,c),midpoint(c,a)
        middle=tuple(mul(add(add(x,y),z),1/3) for x,y,z in zip(a,b,c))
        samples=sum(covered(row) for row in (a,b,c,ab,bc,ca,middle))
        if samples==0:
            return
        if samples==7 or depth==0:
            if samples>=4:
                geometry.face(surface,[row[0] for row in rows],color,
                              [row[2] for row in rows],[unit(row[1]) for row in rows],double)
            return
        for part in ((a,ab,ca),(ab,b,bc),(ca,bc,c),(ab,bc,ca)):
            emit(part,depth-1)

    return emit


def pad_leaf_colors(color_source, opacity_source, destination):
    """Extend opaque colors into transparent texels before the cooker makes mipmaps."""
    from PIL import Image, ImageChops

    with Image.open(color_source) as image:
        color=image.convert('RGB')
    with Image.open(opacity_source) as opacity:
        threshold=opacity.getextrema()[1]*.5
        mask=Image.frombytes('L',opacity.size,bytes(255 if v>=threshold else 0 for v in opacity.getdata()))
    if color.size!=mask.size:
        raise ValueError(f'Leaf texture and opacity dimensions differ for {color_source.name}')
    for _ in range(14):
        old_mask, old_color=mask.copy(),color.copy()
        for x,y in ((1,0),(-1,0),(0,1),(0,-1)):
            shifted=ImageChops.offset(old_mask,x,y)
            available=ImageChops.subtract(shifted,mask)
            color.paste(ImageChops.offset(old_color,x,y),mask=available)
            mask=ImageChops.lighter(mask,shifted)
    destination.unlink(missing_ok=True)
    color.save(destination)


def potted_meshes(geometry, source):
    model = json.loads((source/'potted_plant_02.gltf').read_text())
    binary = (source/'potted_plant_02.bin').read_bytes()
    emit = masked_emitter(geometry,'stock_leaves',(.94,1,.90),source/'plant-leaves-opacity.png')
    distant = masked_emitter(geometry,'stock_leaves_distant',(.94,1,.90),source/'plant-leaves-opacity.png')
    for node in model['nodes'][:2]:
        offset=node.get('translation',(0,0,0))
        primitive=model['meshes'][node['mesh']]['primitives'][0]
        read=accessor_reader(model,binary)
        attr=primitive['attributes']
        rows=list(zip((add(p,offset) for p in read(attr['POSITION'])),
                      read(attr['NORMAL']),read(attr['TEXCOORD_0'])))
        indices=read(primitive['indices'])
        if node['mesh']==0:
            vertices=geometry.vertices['stock_pot']
            vertices.extend((*p,1,1,1,*n,*uv) for p,n,uv in rows)
            geometry.triangles['stock_pot'].extend(tuple(indices[i+j][0] for j in range(3))
                                                  for i in range(0,len(indices),3))
        else:
            for i in range(0,len(indices),3):
                triangle=[rows[indices[i+j][0]] for j in range(3)]
                emit(triangle,2)
                distant(triangle,0)
    geometry.tube('stock_soil',(0,.274,0),(0,.309,0),.216,.216,sides=24,cap=True)


def plant_primitive(geometry, surface, primitive, read, emit=None, depth=0):
    attributes=primitive['attributes']
    rows=list(zip(read(attributes['POSITION']),read(attributes['NORMAL']),
                  read(attributes['TEXCOORD_0'])))
    indices=read(primitive['indices'])
    if emit is not None:
        for i in range(0,len(indices),3):
            emit([rows[indices[i+j][0]] for j in range(3)],depth)
        return
    vertices=geometry.vertices[surface]
    start=len(vertices)
    vertices.extend((*position,1,1,1,*normal,*uv) for position,normal,uv in rows)
    geometry.triangles[surface].extend(tuple(start+indices[i+j][0] for j in range(3))
                                       for i in range(0,len(indices),3))


def coastal_tree(geometry, source, variant):
    asset=Path(__file__).resolve().parent/'art'/f'island-tree-02-{variant}.glb.gz'
    model,read=read_glb(gzip.decompress(asset.read_bytes()))
    leaves=f'coast_leaves_{variant}'
    emit=masked_emitter(geometry,leaves,(.91,.97,.85),source/'coast-leaves-opacity.png')
    for node in model['nodes']:
        surface=f"coast_{node['name']}_{variant}"
        primitive,=model['meshes'][node['mesh']]['primitives']
        plant_primitive(geometry,surface,primitive,read,emit if surface==leaves else None)


def ferns(geometry, source):
    model=json.loads((source/'fern_02.gltf').read_text())
    read=accessor_reader(model,(source/'fern_02.bin').read_bytes())
    for index,mesh in enumerate((0,2)):
        surface=f'fern_{index}'
        emit=masked_emitter(geometry,surface,(.93,.99,.88),source/'fern-opacity.png')
        primitive,=model['meshes'][mesh]['primitives']
        plant_primitive(geometry,surface,primitive,read,emit,1)


def broadleaf(g,rng,branches_count=16,leaves_count=34,leaf_scale=1.6):
    """A low, uneven broadleaf crown for the distant hedgerow."""
    from math import sqrt
    atlas_shapes=(((70,91),(46,53),(70,11),(82,53)),
                  ((105,84),(95,49),(103,15),(119,45)),
                  ((152,85),(135,52),(152,18),(162,50)))
    atlas_uvs=[[(x/256,y/256) for x,y in shape] for shape in atlas_shapes]
    branches=[(0,1.45,0),(.27,3.1,-.16),(-.11,4.32,.08)]
    y0=(0,0,0)
    for i,p in enumerate(branches):
        g.tube('hedge_bark',y0,p,.15-i*.038,.12-i*.038,(.54,.48,.40),8,tile=1.4)
        y0=p
    for i in range(branches_count):
        angle=i*2.399
        spread=rng.uniform(.90,2.35)
        y=rng.uniform(2.10,5.02)
        endpoint=(cos(angle)*spread,y,sin(angle)*spread)
        pole=branches[0 if y<3.0 else 1]
        g.tube('hedge_bark',pole,endpoint,.070,.022,(.57,.50,.42),6,tile=1.2)
        # Each branch carries three distinct sprays of shaped foliage.
        for j in range(3):
            center=add(mul(endpoint,.70+j*.17),mul(pole,.30-j*.17))
            center=add(center,(rng.uniform(-.42,.42),rng.uniform(-.43,.65),rng.uniform(-.45,.45)))
            for leaf_index in range(leaves_count):
                direction=rng.random()*tau
                radius=sqrt(rng.random())*rng.uniform(.38,.95)
                y2=rng.uniform(-.39,.51)
                base=add(center,(cos(direction)*radius,y2,sin(direction)*radius))
                length=rng.uniform(.18,.39)*leaf_scale
                end=add(base,(cos(direction)*length,rng.uniform(-.12,.15),sin(direction)*length))
                mid=mul(add(base,end),.5)
                lift=rng.uniform(-.14,.14)*leaf_scale
                lateral=(sin(direction)*length*.22,lift,-cos(direction)*length*.22)
                color=(rng.uniform(.83,1.0),rng.uniform(.79,.99),rng.uniform(.82,.97))
                g.face('hedge_leaves',[base,add(mid,lateral),end,add(mid,mul(lateral,-1))],
                       color,atlas_uvs[(i+j+leaf_index)%len(atlas_uvs)],double=True)



def shrub_mesh(geometry,opacity_source):
    # Preserve the scan's geometry, UVs and normals through the branch assembly.
    runtime_asset=Path(__file__).resolve().parent/'art'/'shrub-01-lod.glb.gz'
    model,read=read_glb(gzip.decompress(runtime_asset.read_bytes()))
    primitive=model['meshes'][0]['primitives'][0]
    attrs=primitive['attributes']
    vertices=list(zip(read(attrs['POSITION']),read(attrs['NORMAL']),read(attrs['TEXCOORD_0'])))
    indices=read(primitive['indices'])
    emit=masked_emitter(geometry,'shrub',(.87,.95,.79),opacity_source)

    for bearing,pitch,scale in ((.18,-.88,.97),(2.35,-1.11,.94),(4.21,-.69,1.08)):
        cy,sy=cos(bearing),sin(bearing)
        cz,sz=cos(pitch),sin(pitch)

        def orient(position):
            x,y,z=position
            u,v=x*cz-y*sz,x*sz+y*cz
            return u*cy+z*sy,v,-u*sy+z*cy

        posed=[(mul(orient(pos),scale),orient(normal),uv) for pos,normal,uv in vertices]
        for i in range(0,len(indices),3):
            emit([posed[indices[i+j][0]] for j in range(3)],1)
