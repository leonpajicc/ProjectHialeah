"""Author the northwest nursery service frontage on the production-art World."""
import argparse
import gzip
import hashlib
import json
import math
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from PIL import Image, ImageDraw, ImageEnhance, ImageFont

from .landscape import REFERENCE, Survey, STITCH_Y, outside
from ..build_nursery import COAST_PARTS, identity, orientation
from ..geometry import Geometry, fields, unit
from ..plants import accessor_reader

HERE = Path(__file__).parent
FENCE_LINE = 39.80
STEEL = 'north-service-steel'
WIRE = 'north-service-wire'
SIGN = 'north-service-sign'
TRACK = 'north-service-marl'
SHRUB_MESH = '1ed7e2cc-4db0-5add-88aa-b1dce515e00e'
SHRUB_MATERIAL = '4bf8160a-a812-5d1f-a5a5-58f7f2d4b88f'
JACARANDA = (
    ('north-service-jacaranda-trunk', '86e28e23-b8a3-5d85-97af-abac6841efe4'),
    ('north-service-jacaranda-branches', '16c0ffc3-5fd1-50d0-8260-20856032c71a'),
)
JACARANDA_LEAVES = ('0810b7bd-4fd7-5951-9d36-d6a090585582','faa40e78-7587-5e2e-a972-d98966d3df40')
SITE_PARTS = (STEEL, WIRE, SIGN, TRACK)


def cache_assets(cache):
    sources = json.loads((HERE/'service-entrance-sources.json').read_text())['files']
    font = json.loads((HERE.parent/'sources.json').read_text())['BarlowCondensed-SemiBold.ttf']
    for row in (*sources, {'path':'BarlowCondensed-SemiBold.ttf', **font}):
        target = cache/row['path']
        if target.exists():
            payload = target.read_bytes()
        else:
            with urlopen(row['url'], timeout=40) as stream:
                payload = stream.read()
        if hashlib.sha256(payload).hexdigest() != row['sha256']:
            raise ValueError(f'Source checksum changed: {row["path"]}')
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(payload)


class FenceKit:
    def __init__(self, cache):
        self.gltf = json.loads((cache/'modular_chainlink_fence_1k.gltf').read_text())
        self.mesh_data = accessor_reader(self.gltf,(cache/'modular_chainlink_fence.bin').read_bytes())
        self.nodes = {row['name']:row for row in self.gltf['nodes']}

    def add(self, geometry, node, position, yaw=0., stretch=1.):
        component = self.nodes[node]
        mesh = self.gltf['meshes'][component['mesh']]
        x,y,z = position
        c,s = math.cos(yaw),math.sin(yaw)
        for primitive in mesh['primitives']:
            if primitive.get('mode',4) != 4:
                raise ValueError('The fence source must contain triangles')
            wire = primitive['material'] == 1
            surface = WIRE if wire else STEEL
            attrs = primitive['attributes']
            verts = self.mesh_data(attrs['POSITION'])
            normals = self.mesh_data(attrs['NORMAL'])
            coords = self.mesh_data(attrs['TEXCOORD_0'])
            # The imported wire material uses the same per-map UV transform.
            if wire:
                transform = self.gltf['materials'][1]['pbrMetallicRoughness']['baseColorTexture']
                transform = transform['extensions']['KHR_texture_transform']
                u,v = transform['offset']
                su,sv = transform['scale']
                angle = transform['rotation']
                ac,as_ = math.cos(angle),math.sin(angle)
                coords = [(u+a*su*ac-b*sv*as_,v+a*su*as_+b*sv*ac) for a,b in coords]
            if not (len(verts) == len(normals) == len(coords)):
                raise ValueError('Inconsistent fence vertex streams')
            indices = self.mesh_data(primitive['indices'])
            for face in (1,-1) if wire else (1,):
                start = len(geometry.vertices[surface])
                for (a,b,d),(nx,ny,nz),uv in zip(verts,normals,coords):
                    a *= stretch
                    normal = unit((face*(nx*c/stretch-nz*s),face*ny,face*(nx*s/stretch+nz*c)))
                    geometry.vertices[surface].append((x+a*c-d*s,y+b,z+a*s+d*c,
                                                       .92,.94,.95,*normal,*uv))
                order = (0,1,2) if face == 1 else (0,2,1)
                geometry.triangles[surface].extend(
                    tuple(start+indices[i+j][0] for j in order) for i in range(0,len(indices),3))


def grade(terrain,x,z):
    # In the playable area the existing physical floor is level.
    return 0. if outside(x,z) == 0. else terrain.height(x,z)-STITCH_Y


def build_frontage(mesh, terrain, kit):
    def post(x,z):
        kit.add(mesh,'modular_chainlink_fence_post',(x,grade(terrain,x,z),z))

    def run(x0,z0,x1,z1,panels):
        dx,dz=(x1-x0)/panels,(z1-z0)/panels
        yaw=math.atan2(dz,dx)
        size=math.hypot(dx,dz)
        post(x0,z0)
        for i in range(1,panels+1):
            x,z=x0+dx*i,z0+dz*i
            y=(grade(terrain,x,z)+grade(terrain,x-dx,z-dz))*.5
            kit.add(mesh,'modular_chainlink_fence_double',(x,y,z),yaw,size/2)
            post(x,z)

    # Closed service gate. Two existing fence-panel assemblies form the
    # sliding leaf, with the existing door latch on its receiving post.
    left,right=-73.0,-67.0
    run(-91.,FENCE_LINE,left,FENCE_LINE,9)
    run(right,FENCE_LINE,-50.,FENCE_LINE,8)
    run(-91.,FENCE_LINE,-99.,54.,8)
    run(-50.,FENCE_LINE,-41.,55.,8)
    for end in (-70.,right):
        kit.add(mesh,'modular_chainlink_fence_double',(end,.01,FENCE_LINE-.032),stretch=1.5)
    kit.add(mesh,'modular_chainlink_post_middle',(-70.,0.,FENCE_LINE-.019))
    kit.add(mesh,'modular_chainlink_fence_door_latch',(right-.16,1.14,FENCE_LINE-.08))
    # Factory sign attached to the vehicle gate, with a quiet paint treatment.
    x0,x1=right-.99,right-.17
    y0,y1=1.29,1.72
    z=FENCE_LINE-.083
    mesh.face(SIGN,[(x0,y0,z),(x0,y1,z),(x1,y1,z),(x1,y0,z)],
              uv=[(1,1),(1,0),(0,0),(0,1)])


# Authored widths, alignment and section elevations for a compacted service
# road. At the north gate it opens into a vehicle stand, then narrows outside.
TRACK_SECTIONS = (
    (-114,-69.,2.75),(-99,-69.,2.90),(-80,-69.05,2.74),(-63,-68.9,2.70),
    (-45,-69.2,2.62),(-22,-69.2,2.48),(-4,-69.04,2.50),(12,-69.22,2.56),
    (20,-69.49,2.56),(28,-69.83,2.65),(33,-69.96,2.87),
    (39.8,-70.,2.82),(45,-70.8,2.62),(52,-71.9,2.47),(63,-74.7,2.23),
    (75,-79.,1.93),(84,-84.,1.52),(92,-90.,.92),(96,-93.,.25),
)


def build_road(mesh, terrain):
    stations=[]
    for (a,x0,w0),(b,x1,w1) in zip(TRACK_SECTIONS,TRACK_SECTIONS[1:]):
        divisions=math.ceil((b-a)/2.)
        for i in range(divisions):
            t=i/divisions
            stations.append((a+t*(b-a),x0+t*(x1-x0),w0+t*(w1-w0)))
    stations.append(TRACK_SECTIONS[-1])
    lanes = (-1.,-.87,-.48,0.,.50,.89,1.)
    for (za,xa,wa),(zb,xb,wb) in zip(stations,stations[1:]):
        for left,right in zip(lanes,lanes[1:]):
            joints=((xa+left*wa,za,left),(xb+left*wb,zb,left),
                    (xb+right*wb,zb,right),(xa+right*wa,za,right))
            points=[(x,grade(terrain,x,z)+.018+max(0.,1-abs(u))*.031,z) for x,z,u in joints]
            coord=[((u+1)*.5,z/5.) for _,z,u in joints]
            mesh.face(TRACK,points,(.94,.92,.88),coord)


def cut_existing_west_road(source, target):
    rows=source.read_text().splitlines()
    vertices=[tuple(map(float,row.split()[1:4])) for row in rows if row.startswith('vertex ')]
    def inherited_west_strip(row):
        if not row.startswith('triangle '):
            return False
        indices=map(int,row.split()[1:])
        return all(-72.01 <= vertices[i][0] <= -65.99 and
                   -114.01 <= vertices[i][2] <= 14.01 for i in indices)
    kept=[row for row in rows if not inherited_west_strip(row)]
    if len(rows)-len(kept) != 2:
        raise ValueError('Inherited west service road topology changed')
    target.unlink()
    target.write_text('\n'.join(kept)+'\n')


def vtex(root, name, role='srgb', coverage=False):
    tex=str(identity('texture:'+name))
    (root/'textures'/f'{name}.vtex').write_text(
        f'vice-texture-source 1\nid {tex}\nimage "textures/{name}.png"\ncolor_space {role}\n'
        + ('alpha_coverage 0.5\n' if coverage else ''))
    return tex


def material(root, surface, base, normal, orm, blend=False):
    tag=str(identity('material:'+surface))
    shader,vs,fs=('vice_surface_v3','vice_surface_vs','vice_surface_fs') if blend else (
        'vice_gpu_pbr_surface','vice_gpu_pbr_vs','vice_gpu_pbr_fs')
    (root/'materials'/f'{surface}.vmat').write_text(
        f'vice-render-material {5 if blend else 4}\nid {tag}\n'
        f'shader "shaders/{shader}.hlsl"\nvertex {vs}\nfragment {fs}\n'
        f'base_color 1 1 1 1\nmetallic {int(surface in (STEEL,WIRE))}\nroughness 1\n'
        f'base_color_texture {base}\nnormal_texture {normal}\norm_texture {orm}\nemissive_texture {base}\n'
        'normal_scale 0.65\nemissive_color 0 0 0\nemissive_intensity 0\n'
        'sampler linear linear linear repeat repeat repeat 8\n')


def write_assets(root, cache):
    photos=cache/'textures'
    for surface,part in ((STEEL,'posts'),(WIRE,'wire')):
        for dest,source in (('color','diff'),('norm','nor_gl'),('orm','arm')):
            name=f'{surface}-{dest}'
            image=Image.open(photos/f'modular_chainlink_fence_{part}_{source}_1k.jpg').convert('RGB')
            if part=='wire' and dest=='color':
                image.putalpha(Image.open(photos/'wire-opacity.png').convert('L'))
            image.save(root/'textures'/f'{name}.png')
        material(root,surface,vtex(root,surface+'-color',coverage=part=='wire'),
                 vtex(root,surface+'-norm','linear'),vtex(root,surface+'-orm','linear'),blend=part=='wire')

    diffuse=Image.open(next(photos.glob('road-diff.*'))).convert('RGB')
    # Put a neutral pale aggregate grade on the actual scan. Keep the stone
    # contrast and roll off its outer edge into the existing grass.
    diffuse=ImageEnhance.Color(diffuse).enhance(.40)
    diffuse=Image.blend(diffuse,Image.new('RGB',diffuse.size,(183,171,143)),.34)
    width,height=diffuse.size
    alpha=[]
    wear=[]
    for j in range(height):
        shoulder=.07*math.sin(j/height*math.tau)+.018*math.sin(j/height*math.tau*7)
        for i in range(width):
            signed=2*i/(width-1)-1
            edge=abs(signed)
            alpha.append(round(255*max(0.,min(1.,(1.0+shoulder-edge)/.19))))
            distance=abs(abs(signed + .023*math.sin(j/height*math.tau))-.44)
            wear.append(round(255*max(0.,1.-distance/.18)))
    wear_mask=Image.new('L',diffuse.size)
    wear_mask.putdata(wear)
    diffuse=Image.composite(ImageEnhance.Brightness(diffuse).enhance(.89),diffuse,wear_mask)
    opacity=Image.new('L',diffuse.size)
    opacity.putdata(alpha)
    diffuse.putalpha(opacity)
    diffuse.save(root/'textures'/f'{TRACK}-color.png')
    normal=Image.open(next(photos.glob('road-nor_gl.*'))).convert('RGB')
    normal.save(root/'textures'/f'{TRACK}-norm.png')
    Image.open(next(photos.glob('road-arm.*'))).convert('RGB').save(root/'textures'/f'{TRACK}-orm.png')
    material(root,TRACK,vtex(root,TRACK+'-color'),vtex(root,TRACK+'-norm','linear'),
             vtex(root,TRACK+'-orm','linear'),blend=True)

    sign=Image.new('RGB',(820,430),(224,220,202))
    paint=ImageDraw.Draw(sign)
    paint.rounded_rectangle((10,10,809,419),radius=18,outline=(48,63,52),width=12)
    paint.rectangle((27,39,793,127),fill=(44,67,53))
    font=cache/'BarlowCondensed-SemiBold.ttf'
    for text,y,size,color in (
        ('REDLAND OPERATIONS',83,66,(236,230,209)),
        ('WEST SERVICE GATE',216,86,(44,55,48)),
        ('EQUIPMENT AND IRRIGATION',334,43,(57,69,59)),
    ):
        paint.text((410,y),text,fill=color,font=ImageFont.truetype(str(font),size),anchor='mm')
    for x,y in ((34,30),(786,30),(34,398),(786,398)):
        paint.ellipse((x-5,y-5,x+5,y+5),fill=(99,104,90),outline=(53,60,50),width=2)
    sign.save(root/'textures'/f'{SIGN}-color.png')
    rough_data=str(identity('texture:data'))
    material(root,SIGN,vtex(root,SIGN+'-color'),str(identity('texture:flat')),rough_data)


# Low mixed edges and taller shelter clumps appear beside the irrigation
# entrance. Gaps keep driver sightlines and the swing area clear.
SHRUBS = (
    (-89,37.1,.88,.4),(-86,37.7,1.02,1.5),(-84.3,37.9,.73,2.2),(-82.6,38.2,.95,-.7),
    (-79.6,36.4,.84,1.6),(-77.6,37.4,.67,2.1),(-75.6,35.8,.71,.7),(-77.1,31.6,.46,-1.0),
    (-65.6,34.9,.54,2.4),(-63.7,36.1,.81,-1.6),(-62.1,37.8,1.12,1.2),(-60.8,36.2,.84,.7),
    (-56.4,38.2,.69,2.6),(-54.2,38.7,1.04,-.7),(-53.1,38.0,.99,.3),
    (-89.4,42.6,1.15,2.3),(-86.8,42.9,1.42,.6),(-84.1,44.0,.95,1.7),(-80.4,42.5,.97,.4),
    (-64.8,44.2,.83,-2.1),(-62.4,43.7,1.25,.6),(-61.1,45.1,1.06,2.3),(-55.4,44.0,1.12,-1.8),
)
GROVES = (
    (-91,49,1.72,.8),(-78,54,1.43,.2),(-57,52,1.52,2.7),(-54,47,1.63,-1.3),
    (-89,66,1.43,-.6),(-78,68,1.56,1.2),(-58,70,1.47,2.2),(-48,65,1.67,.1),
)
CANOPIES = ((-81.3,29.8,.42,.7),(-60.5,32.6,.40,-1.3),(-85.0,51.2,.48,2.2),
            (-56.8,60.4,.52,-.7))
FERN_CLUMPS = (
    (-74.0,22.6,.86,.5),(-74.7,23.2,1.08,-.9),(-75.5,24.0,.57,1.8),
    (-74.5,27.1,.98,-.3),(-73.7,29.0,.73,2.4),(-75.0,32.6,.92,.3),
    (-65.7,23.1,.62,1.7),(-65.1,24.0,1.05,-2.3),(-64.9,24.6,.91,.4),
    (-64.0,28.1,.75,-.8),(-65.2,29.8,.95,2.1),(-64.5,31.7,.64,1.8),
    (-81.2,32.4,.72,.5),(-79.9,33.6,1.13,2.7),(-59.6,44.6,.98,-.5),
    (-60.2,45.1,.72,2.),(-78.4,46.0,.83,1.8),
)


def build_world(text, terrain):
    rows=text.splitlines()
    resources=set()
    additions=[]
    def draw(name, mesh, material, pos, pose='0 0 0 1 1 1 1'):
        resources.update((f'resource {mesh}',f'resource {material}'))
        additions.append(f'entity {identity(name)} spatial {fields(pos)} 1 transform {pose} '
                         f'resource render_mesh {mesh} resource render_material {material}')
    retired=str(identity('mesh:west-service-connection'))
    rows=[row for row in rows if row!=f'resource {retired}' and f'resource render_mesh {retired} ' not in row]
    for surface in SITE_PARTS:
        draw(surface,str(identity('mesh:'+surface)),str(identity('material:'+surface)),(0,0,0))
    for i,(x,z,scale,angle) in enumerate(SHRUBS):
        # This library asset is a 22 cm stock plant at unit scale.
        scale *= 4.
        pose=fields((*orientation(angle,0),scale,scale,scale))
        draw(f'north-service-shrub-{i}',SHRUB_MESH,SHRUB_MATERIAL,(x,grade(terrain,x,z)-.035,z),pose)
    for i,(x,z,scale,angle) in enumerate(GROVES):
        pose=fields((*orientation(angle,0),scale,scale,scale))
        for component in COAST_PARTS:
            name=f'coast_{component}_distant'
            draw(f'north-service-grove-{i}-{component}',str(identity('mesh:'+name)),str(identity('material:'+name)),
                 (x,grade(terrain,x,z)-.045,z),pose)
    for i,(x,z,scale,angle) in enumerate(CANOPIES):
        pose=fields((*orientation(angle,0),scale,scale,scale))
        location=(x,grade(terrain,x,z)-.05,z)
        for part,material in JACARANDA:
            draw(f'{part}-{i}',str(identity('mesh:'+part)),material,location,pose)
        draw(f'north-service-jacaranda-leaves-{i}',*JACARANDA_LEAVES,location,pose)
    for i,(x,z,scale,angle) in enumerate(FERN_CLUMPS):
        fern=f'fern_{i % 2}'
        pose=fields((*orientation(angle,0),scale,scale,scale))
        draw(f'north-service-fern-{i}',str(identity('mesh:'+fern)),str(identity('material:'+fern)),
             (x,grade(terrain,x,z)-.015,z),pose)
    if set(r for r in rows if r.startswith('resource ')).intersection(
            f'resource {identity("mesh:"+s)}' for s in SITE_PARTS):
        raise ValueError('Use the production World before the northwest frontage is added')
    insert=next(i for i,row in enumerate(rows) if row.startswith('entity '))
    rows[insert:insert]=sorted(resources.difference(rows))
    return '\n'.join((*rows,*additions))+'\n'


def prepare(source, output, cache):
    source,output=source.resolve(),output.resolve()
    if output.exists() or source in output.parents:
        raise ValueError('Use a fresh output directory outside the inherited production assets')
    for filename in ('worlds/redland.vworld','meshes/west-service-connection.vmesh','meshes/farm_gravel.vmesh'):
        if not (source/filename).is_file():
            raise ValueError('This composition requires the existing production terrain pass')
    cache_assets(cache)
    output.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(prefix='.north-service-',dir=output.parent) as work:
        staged=Path(work)/'assets'
        # The fork can be edited by artists without writing through to its input.
        shutil.copytree(source,staged)
        with Image.open(REFERENCE/'redland-3dep.tif') as relief:
            terrain=Survey(relief)
            geometry=Geometry()
            build_frontage(geometry,terrain,FenceKit(cache))
            build_road(geometry,terrain)
            geometry.write(staged/'meshes',identity)
            world=staged/'worlds/redland.vworld'
            world.write_text(build_world(world.read_text(),terrain))
        cut_existing_west_road(source/'meshes/farm_gravel.vmesh',staged/'meshes/farm_gravel.vmesh')
        (staged/'meshes/west-service-connection.vmesh').unlink()
        for part,_ in JACARANDA:
            (staged/'meshes'/f'{part}.vmesh').write_bytes(
                gzip.decompress((REFERENCE/f'{part}.vmesh.gz').read_bytes()))
        write_assets(staged,cache)
        staged.rename(output)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('source','output','cache'):
        parser.add_argument(f'--{name}',type=Path,required=True)
    args=parser.parse_args()
    prepare(args.source,args.output,args.cache)


if __name__ == '__main__':
    main()
