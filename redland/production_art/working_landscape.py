"""Build the working-landscape revision from the northwest frontage source."""
import argparse
import gzip
import hashlib
import json
from math import ceil, floor, sin, tau
import os
from pathlib import Path
from random import Random
import shutil
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from PIL import Image

from .landscape import BOUNDS, REFERENCE, Survey, outside
from .service_entrance import HERE, SITE_PARTS, grade, material, vtex
from ..build_nursery import COAST_PARTS, identity, orientation
from ..geometry import Geometry, add, cross, fields, mul
from ..plants import accessor_reader

BERMUDA = 'grass_bermuda_01'
MEADOW = 'grass_medium_01'
BRANCHES = 'dry_branches_medium_01'
SHRUB = 'shrub_01'
SOIL = 'working-field-soil'
DITCH = 47.0
PIPE = 'working-drain-metal'
CONCRETE = 'working-drain-concrete'
WOOD = 'working-utility-wood'
CABLE = 'working-utility-cable'
GRAVEL = 'working-service-gravel'
UTILITY_BOX = 'power_box_01'
TOTE = 'industrial_pastic_container'
CART = 'industrial_storage_cart'
PROPS = (UTILITY_BOX, TOTE, CART)
ASSETS = (BERMUDA, MEADOW, BRANCHES, SHRUB, *PROPS)


def source_cache(cache):
    manifest = json.loads((HERE/'site-assets.json').read_text())
    for item in manifest['files']:
        path = cache/item['path']
        if path.is_file():
            data = path.read_bytes()
        else:
            with urlopen(item['url'], timeout=40) as stream:
                data = stream.read()
        if hashlib.sha256(data).hexdigest() != item['sha256']:
            raise ValueError(f'Unexpected source checksum for {path.name}')
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)


def rotate(point, quaternion):
    x,y,z,w = quaternion
    twice_cross = mul(cross((x,y,z),point),2.)
    return add(point,add(mul(twice_cross,w),cross((x,y,z),twice_cross)))


def scan_models(cache, root):
    library = Geometry()
    variants = {}
    derivatives = json.loads(gzip.decompress((REFERENCE/'working-site-meshes.json.gz').read_bytes()))
    for name in ASSETS:
        source = json.loads((cache/f'{name}_1k.gltf').read_text())
        mesh_data = accessor_reader(source, (cache/f'{name}.bin').read_bytes())
        variants[name] = []
        for node in source['nodes']:
            label = name if name in PROPS else node['name']
            if name == MEADOW and ('tiny' in label or 'small' in label):
                continue
            if name == BERMUDA and ('seedling' in label or 'single' in label):
                continue
            if set(node) & {'matrix', 'scale', 'children'}:
                raise ValueError(f'Unsupported scan node transform for {label}')
            if label not in variants[name]:
                variants[name].append(label)
            if name in (BRANCHES, SHRUB):
                for face in derivatives[label]:
                    for side in (1,-1):
                        start = len(library.vertices[label])
                        for i in (range(3) if side == 1 else (0,2,1)):
                            x,y,z,nx,ny,nz,u,v = face[i]
                            library.vertices[label].append((x,y,z,1.,1.,1.,side*nx,side*ny,side*nz,u,v))
                        library.triangles[label].append((start,start+1,start+2))
                continue
            for primitive in source['meshes'][node['mesh']]['primitives']:
                attributes = primitive['attributes']
                position = mesh_data(attributes['POSITION'])
                normal = mesh_data(attributes['NORMAL'])
                if name in PROPS:
                    rotation = node.get('rotation',(0.,0.,0.,1.))
                    translation = node.get('translation',(0.,0.,0.))
                    position = [add(rotate(p,rotation),translation) for p in position]
                    normal = [rotate(n,rotation) for n in normal]
                coords = mesh_data(attributes['TEXCOORD_0'])
                indices = mesh_data(primitive['indices'])
                if primitive.get('mode', 4) != 4 or len(indices) % 3:
                    raise ValueError(f'Expected triangles in {label}')
                material_row = source['materials'][primitive['material']]
                # Two-sided PBR uses the same coverage map on both faces. The
                # reverse has its own normal for the ground-level lighting.
                for side in (1, -1) if material_row.get('doubleSided') else (1,):
                    start = len(library.vertices[label])
                    library.vertices[label].extend(
                        (*p, 1., 1., 1., *(side*d for d in n), *uv)
                        for p, n, uv in zip(position, normal, coords)
                    )
                    order = (0, 1, 2) if side == 1 else (0, 2, 1)
                    library.triangles[label].extend(
                        tuple(start+indices[i+j][0] for j in order)
                        for i in range(0, len(indices), 3)
                    )
        masked = name in (MEADOW, SHRUB)
        for dest, suffix, space in (
            ('base', 'diff', 'srgb'), ('normal', 'nor_gl', 'linear'), ('orm', 'arm', 'linear')
        ):
            tag = f'{name}-{dest}'
            with Image.open(cache/'textures'/f'{name}_{suffix}_1k.jpg') as original:
                image = original.convert('RGB')
            if masked and dest == 'base':
                with Image.open(cache/'textures'/f'{name}_alpha_1k.png') as alpha:
                    image.putalpha(alpha.convert('L'))
            image.save(root/'textures'/f'{tag}.png')
        material(root, name, vtex(root, f'{name}-base', coverage=masked),
                 vtex(root, f'{name}-normal', 'linear'), vtex(root, f'{name}-orm', 'linear'),
                 blend=masked)
    return library, variants


def feathered_soil(root, cache):
    textures = cache/'textures'
    with Image.open(textures/'farm_soil_diff_1k.jpg') as original:
        soil = original.convert('RGB').resize((512,512))
    samples = soil.load()
    opacity = Image.new('L',soil.size)
    opacity.putdata([
        round(255 * max(0.,min(1.,(min(i,511-i)-9+18*sin(j*tau/512))/119))
              * (.82+.18*samples[i,j][0]/255))
        for j in range(512) for i in range(512)
    ])
    soil.putalpha(opacity)
    soil.save(root/'textures'/f'{SOIL}-base.png')
    for tag,kind in (('normal','nor_gl'),('orm','arm')):
        with Image.open(textures/f'farm_soil_{kind}_1k.jpg') as image:
            image.convert('RGB').save(root/'textures'/f'{SOIL}-{tag}.png')
    material(root, SOIL, vtex(root, f'{SOIL}-base'),
             vtex(root,f'{SOIL}-normal','linear'),vtex(root,f'{SOIL}-orm','linear'),blend=True)


class Site:
    def __init__(self, terrain, library, variants):
        self.terrain = terrain
        self.library = library
        self.variants = variants
        self.geometry = Geometry()
        self.surfaces = {}
        self.entities = []
        self.random = Random(73829)

    def ground(self, x, z):
        return self.terrain.height(x, z) if outside(x,z) else -.025

    def draw(self, label, mesh, surface, x=0., y=0., z=0., scale=1., yaw=0.):
        pose = fields((*orientation(yaw,0), scale, scale, scale))
        self.entities.append((label, mesh, surface, (x,y,z), pose))

    def scan(self, name, x, z, scale, yaw=None, offset=0.):
        yaw = self.random.uniform(0, tau) if yaw is None else yaw
        variant = self.random.choice(self.variants[name])
        # Tile the small environmental detail so culling can discard whole
        # portions of the site and the engine keeps a bounded draw count.
        mesh = f'site-{name}-{floor(x/12)}-{floor(z/12)}'
        self.surfaces[mesh] = name
        self.geometry.stamp(self.library, variant, mesh, (x,self.ground(x,z)+offset,z), yaw, scale)

    def surface(self, key, material_name):
        self.surfaces[key] = material_name
        return key

    def rows(self, block, index):
        west, south, east, north = block['bounds']
        spacing = block['row_spacing']
        soil = self.surface(f'working-field-{index}', SOIL)
        for row in range(int((east-west)/spacing)):
            x = west+(row+.55)*spacing
            stations = [south+i*3. for i in range(int((north-south)/3.)+1)]
            for za, zb in zip(stations, stations[1:]):
                offsets = ((-1.,0.),(-.58,.075),(0.,.11),(.58,.075),(1.,0.))
                for (ua,ya),(ub,yb) in zip(offsets,offsets[1:]):
                    points = [(x+u*spacing*.45+self.furrow(row,z),z,u,h)
                              for u,z,h in ((ua,za,ya),(ua,zb,ya),(ub,zb,yb),(ub,za,yb))]
                    self.geometry.face(soil, [(px,self.ground(px,z)+.043+h,z) for px,z,_,h in points],
                                       (.91,.87,.79), [((u+1)*.5,z/2.5) for _,z,u,_ in points])
            if not block['stock']:
                for _ in range(18):
                    z = self.random.uniform(south+2,north-2)
                    px = x+self.furrow(row,z)+self.random.uniform(-.65,.65)
                    self.scan(BERMUDA,px,z,self.random.uniform(.7,1.35),offset=.115)
                continue
            for i in range(int((north-south-4)/2.7)):
                z = south+2.6+i*2.7+self.random.uniform(-.27,.27)
                if self.random.random() < .13:
                    continue
                px = x+self.furrow(row,z)+self.random.uniform(-.22,.22)
                self.scan(SHRUB,px,z,self.random.uniform(1.26,2.12),offset=.10)

    @staticmethod
    def furrow(row, z):
        return .20*sin(z*.094+row*.56)

    def rough_strip(self, center, start, end, width, count, axis='z'):
        for i in range(count):
            station = self.random.uniform(start,end)
            side = self.random.uniform(-width,width)
            lateral = center + side + .46*sin(station*.26) + .2*sin(station*.87)
            x,z = (lateral,station) if axis == 'z' else (station,lateral)
            name = (MEADOW if abs(side) > width*.42 and self.random.random() < .48
                    else BERMUDA)
            scale = self.random.uniform(.92,2.07)
            self.scan(name,x,z,scale,offset=.025)
            if i % 27 == 0:
                self.scan(BRANCHES,x+.18,z-.23,self.random.uniform(.65,1.14),offset=.022)

    def shelter(self, runs):
        for run_index, run in enumerate(runs):
            x0,z0 = run['from']
            x1,z1 = run['to']
            count = ceil(((x1-x0)**2+(z1-z0)**2)**.5/run['spacing'])
            for i in range(count+1):
                t = i/count
                x = x0+(x1-x0)*t+self.random.uniform(-2.,2.)
                z = z0+(z1-z0)*t+self.random.uniform(-2.,2.)
                scale = self.random.uniform(.92,1.65)
                yaw = self.random.uniform(0,tau)
                for part in COAST_PARTS:
                    asset = f'coast_{part}_distant'
                    self.draw(f'working-shelter-{run_index}-{i}-{part}',asset,asset,
                              x,self.ground(x,z)-.015,z,scale,yaw)

    def drainage(self):
        g = self.geometry
        berm = self.surface('working-swale-banks', 'grass')
        soil = self.surface('working-swale-bottom', SOIL)
        concrete = self.surface(CONCRETE, 'base')
        metal = self.surface(PIPE, 'metal')
        shoulder = self.surface(GRAVEL, 'farm_gravel')
        for start,end in ((-94.,-74.85),(-66.2,-51.7)):
            for i in range(ceil((end-start)/2.2)):
                a = start+i*2.2
                b = min(end,a+2.2)
                heights = ((-2.22,.018),(-1.40,.235),(-.53,.068),(.25,.024),(1.16,.21),(2.04,.02))
                for j,((near,y0),(far,y1)) in enumerate(zip(heights,heights[1:])):
                    joints=((a,near,y0),(a,far,y1),(b,far,y1),(b,near,y0))
                    points = [(x,self.ground(x,DITCH+dz)+y,DITCH+dz+.14*sin(x*.40)) for x,dz,y in joints]
                    mesh = soil if j in (2,3) else berm
                    uv = [(.26 if k in (0,3) else .68,x/1.8) for k,(x,_,_) in enumerate(points)] if mesh == soil else [
                        (x/2.9,z/2.9) for x,_,z in points]
                    g.face(mesh, points, (.79,.84,.70) if mesh == berm else (.76,.73,.62),uv)
            self.rough_strip(DITCH-1.30,start,end,.75,43,axis='x')
            self.rough_strip(DITCH+1.35,start,end,.77,38,axis='x')
        # The paired mouths align below the existing gravel road, preserving
        # its drivable surface. Riprap and headwall shoulders frame the inset.
        for x,side in ((-74.85,-1),(-66.2,1)):
            y = self.ground(x,DITCH)
            z = DITCH-.08
            radius = .18
            g.chamfered_top(concrete,x-side*.06,y+.02,z,.62,.36,1.52,.041,(.65,.62,.53),.85)
            for dz in (-.55,.55):
                g.box(concrete,x,y+.15,z+dz,.45,.37,.39,(.75,.73,.63),.92)
            for dz in (-1.0,1.0):
                bank = [(x+side*.67,y+.018,z+dz*1.32),(x-side*.27,y+.31,z+dz*.37),
                        (x-side*.86,y+.25,z+dz*.82),(x-side*.77,y+.036,z+dz*1.69)]
                if side*dz < 0:
                    bank.reverse()
                g.face(berm,bank,(.78,.81,.67),[(a/2,b/2) for a,_,b in bank],double=True)
            g.tube(metal,(x+side*.12,y+.156,z),(x-side*.56,y+.156,z),radius,radius,
                   (.47,.48,.44),18,tile=.23)
            for i in range(5):
                px = x+side*(.24+i*.12)
                g.tube(metal,(px,y+.156,z),(px+side*.046,y+.156,z),radius*1.06,radius*1.06,
                       (.48,.49,.44),18,tile=.20)
            g.tube(shoulder,(x-side*.55,y+.156,z),(x-side*.52,y+.156,z),radius*.99,radius*.99,
                   (.14,.14,.12),18,cap=True)
            for i in range(12):
                px = x+side*self.random.uniform(.36,1.43)
                pz = z+self.random.uniform(-.7,.7)
                h = self.random.uniform(.04,.105)
                g.chamfered_top(shoulder,px,self.ground(px,pz)+h*.71,pz,.20,h,.14,.016,
                                (.64,.62,.57),.43)

    def utility(self):
        g = self.geometry
        wood = self.surface(WOOD, 'wood')
        metal = self.surface('working-utility-metal', 'metal')
        cable = self.surface(CABLE, 'metal')
        slab = self.surface('working-utility-pad', 'base')
        poles = ((-61.9,26.2),(-55.5,54),(-46,87))
        tops = []
        for i,(x,z) in enumerate(poles):
            y = grade(self.terrain,x,z)
            top = y+7.25
            tops.append((x,top,z))
            g.tube(wood,(x,y-.16,z),(x,top,z),.17,.11,(.66,.60,.54),12,tile=.65,cap=True)
            g.box(wood,x,top-.39,z,1.52,.14,.16,(.62,.58,.52),.75)
            g.tube(metal,(x-.56,top-.40,z),(x,top-.94,z),.022,.022,(.53,.58,.55),8)
            for offset in (-.58, .58):
                g.tube(metal,(x+offset,top-.34,z),(x+offset,top-.17,z),.046,.041,
                       (.60,.65,.57),9,cap=True)
            if i == 0:
                g.chamfered_top(slab,x+.54,y+.044,z,1.04,.09,.68,.025,(.77,.74,.66),.9)
                self.draw('service-disconnect',UTILITY_BOX,UTILITY_BOX,x,y+1.29,z+.19,1.,3.14)
                g.tube(metal,(x+.03,y+.075,z+.15),(x+.03,y+1.04,z+.15),
                       .023,.023,(.63,.63,.55),8)
        for a,b in zip(tops,tops[1:]):
            for offset in (-.58,.58):
                points = [(a[0]+(b[0]-a[0])*t+offset,a[1]+(b[1]-a[1])*t-.17-2.6*t*(1-t),
                           a[2]+(b[2]-a[2])*t) for t in (i/12 for i in range(13))]
                for p,q in zip(points,points[1:]):
                    g.tube(cable,p,q,.012,.012,(.23,.24,.22),5)

    def work_areas(self):
        # Keep the loading doors, centre drive and shed thresholds clear.
        placements = (
            ('receiving-roll-cage',CART,22.75,.221,-4.17,1.,.15),
            ('receiving-tote-a',TOTE,23.50,.221,-4.91,1.,-.11),
            ('receiving-tote-b',TOTE,24.03,.221,-4.93,1.,.12),
            ('receiving-tote-c',TOTE,23.45,.221,-5.57,1.,.19),
            ('nursery-tote-a',TOTE,-10.40,0.,-4.97,1.,.19),
            ('nursery-tote-b',TOTE,-10.70,0.,-5.50,1.,-.25),
            ('field-tote-a',TOTE,-63.01,0.,37.67,1.,.25),
            ('field-tote-b',TOTE,-63.62,0.,37.80,1.,.15),
        )
        for label,model,x,y,z,scale,yaw in placements:
            self.draw(label,model,model,x,y,z,scale,yaw)
        for name in PROPS:
            self.geometry.stamp(self.library,name,name,(0.,0.,0.),0.,1.)

    def write_world(self, root):
        self.geometry.write(root/'meshes', identity)
        for mesh,surface in sorted(self.surfaces.items()):
            self.draw(mesh,mesh,surface)
        world = root/'worlds/redland.vworld'
        rows = world.read_text().splitlines()
        resources, placements = set(), []
        for label,mesh,surface,position,pose in self.entities:
            mesh_id, material_id = identity('mesh:'+mesh), identity('material:'+surface)
            resources.update((f'resource {mesh_id}',f'resource {material_id}'))
            placements.append(f'entity {identity(label)} spatial {fields(position)} 1 transform {pose} '
                              f'resource render_mesh {mesh_id} resource render_material {material_id}')
        if any(row in rows for row in placements):
            raise ValueError('The working landscape is already present')
        start = next(i for i,row in enumerate(rows) if row.startswith('entity '))
        rows[start:start] = sorted(resources.difference(rows))
        # Replace the hard link before writing the production World.
        world.unlink()
        world.write_text('\n'.join((*rows,*placements))+'\n')


def prepare(source, output, cache):
    source,output = source.resolve(),output.resolve()
    if output.exists() or source in output.parents:
        raise ValueError('Use a fresh output directory outside the frontage assets')
    world = source/'worlds/redland.vworld'
    if not world.is_file() or any(not (source/'meshes'/f'{part}.vmesh').is_file() for part in SITE_PARTS):
        raise ValueError('Build the northwest service frontage first')
    if (source/'meshes'/'working-field-0.vmesh').exists():
        raise ValueError('Use the frontage source before the working landscape is added')
    plan = json.loads((HERE/'master-site.json').read_text())
    if tuple(plan['play_bounds']) != BOUNDS:
        raise ValueError('The master site must retain the playable footprint')
    source_cache(cache)
    output.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(prefix='.working-site-',dir=output.parent) as work:
        staging = Path(work)/'assets'
        shutil.copytree(source, staging, copy_function=os.link)
        with Image.open(REFERENCE/'redland-3dep.tif') as relief:
            library,variants = scan_models(cache,staging)
            feathered_soil(staging,cache)
            site = Site(Survey(relief),library,variants)
            for index,block in enumerate(plan['crop_blocks']):
                site.rows(block,index)
            for center,start,end,width,count,axis in (
                (-75.2,4,39,1.9,255,'z'),(-64.7,5,39,1.84,245,'z'),
                (-77.4,17,39,1.30,132,'z'),(-62.4,19,40,1.23,105,'z'),
                (-74.6,-98,2,1.18,150,'z'),(-64.0,-105,-21,1.06,120,'z'),
                (36.65,-91,-76,.83,45,'x'),(36.65,-63,-51,.73,37,'x'),
                (-112,-46,23,.85,103,'x'),(-128,53,87,.80,68,'x'),
                (96.5,-151,-92,1.16,93,'z'),(-155,-4,79,1.32,86,'x'),
            ):
                site.rough_strip(center,start,end,width,count,axis)
            site.shelter(plan['windbreaks'])
            site.drainage()
            site.utility()
            site.work_areas()
            site.write_world(staging)
        staging.rename(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('source','output','cache'):
        parser.add_argument(f'--{name}',type=Path,required=True)
    args = parser.parse_args()
    prepare(args.source,args.output,args.cache)


if __name__ == '__main__':
    main()
