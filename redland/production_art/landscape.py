"""Cook a separate Redland asset source with a real agricultural backdrop."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from PIL import Image

from ..build_nursery import COAST_PARTS, identity, orientation
from ..geometry import Geometry, fields, unit
from ..site_layout import BOUNDS

REFERENCE = Path(__file__).with_name('reference')
ART_MESHES = ('field-apron', 'agricultural-district', 'west-service-connection')
# EPSG:26917. World x points east and world z points south.
SIZE = 2400
CENTER_Z = -60
STITCH_Y = -.025
APRON = 36
CAMERA = 'a9ea1ea0-4b51-4dbd-91c8-000000000004'
ROYAL_PALM_MATERIALS = {
    '80743c19-19c6-50a5-b211-b943c78ea514',  # leaflets
    'e82bb36c-44ee-5e9b-a388-c738894fd7bb',  # trunk
    'a5657f52-554d-5422-972b-a2db4a8602f7',  # trunk rings
    '565c6482-80fc-5008-9650-8ed2843c579d',  # rachises
    '497b2b95-7e83-5a1c-9c01-f2770f39d2c0',  # crownshaft
}


def uv(x, z):
    return .5 + x / SIZE, .5 + (z - CENTER_Z) / SIZE


def outside(x, z):
    west, south, east, north = BOUNDS
    return max(west-x, x-east, south-z, z-north, 0.)


def smooth(lo, hi, value):
    t = max(0., min(1., (value-lo)/(hi-lo)))
    return t*t*(3.-2.*t)


class Survey:
    def __init__(self, elevation):
        self.map = elevation
        self.zero = elevation.getpixel((elevation.width//2, elevation.height//2))

    def elevation(self, x, z):
        u, v = uv(x, z)
        px = max(0., min(self.map.width-1., u*(self.map.width-1)))
        pz = max(0., min(self.map.height-1., v*(self.map.height-1)))
        ix, iz = int(px), int(pz)
        ex, ez = min(ix+1, self.map.width-1), min(iz+1, self.map.height-1)
        a, b = px-ix, pz-iz
        sample = self.map.getpixel
        row0 = (1-a)*sample((ix,iz)) + a*sample((ex,iz))
        row1 = (1-a)*sample((ix,ez)) + a*sample((ex,ez))
        return (1-b)*row0+b*row1-self.zero

    def height(self, x, z):
        return STITCH_Y + smooth(0.,52.,outside(x,z))*self.elevation(x,z)

    def normal(self, x, z):
        return unit((self.height(x-2,z)-self.height(x+2,z),4.,
                     self.height(x,z-2)-self.height(x,z+2)))


def stations(low, high, first, last):
    inner = range(low, high+1, 4)
    shoulder = [edge+sign*d for edge,sign in ((low,-1),(high,1))
                for d in (4,8,12,16,20,24,28,32,APRON,52,72)]
    outer = [p for p in range(first,last,24) if p < low-72 or p > high+72]
    return sorted({first,last,low,high,*inner,*shoulder,*outer})


def survey_meshes(mesh, terrain):
    west, south, east, north = BOUNDS
    xs = stations(west,east,-SIZE//2,SIZE//2)
    zs = stations(south,north,CENTER_Z-SIZE//2,CENTER_Z+SIZE//2)
    for x0,x1 in zip(xs,xs[1:]):
        for z0,z1 in zip(zs,zs[1:]):
            distance = outside((x0+x1)/2,(z0+z1)/2)
            if distance == 0:
                continue
            joints = ((x0,z0),(x0,z1),(x1,z1),(x1,z0))
            near = distance < APRON
            coords = [(x/3.75,z/3.75) if near else uv(x,z) for x,z in joints]
            mesh.face(ART_MESHES[0 if near else 1],
                      [(x,terrain.height(x,z),z) for x,z in joints],
                      (.78,.87,.74) if near else (1.,1.,1.), coords,
                      [terrain.normal(x,z) for x,z in joints])

    # Section stations for the maintenance lane. The last sections feather
    # into the rear farm access beside the grove.
    sections = ((14,-69.,3.),(23,-69.1,2.65),(33,-69.6,2.55),(42,-70.4,2.45),
                (52,-72.,2.32),(63,-74.7,2.22),(75,-79.,2.05),(84,-84.,1.65),
                (92,-90.,1.05),(96,-93.,.32))
    edges = (-1.17,-.95,.95,1.17)
    for (za,xa,wa),(zb,xb,wb) in zip(sections,sections[1:]):
        for i,(a,b) in enumerate(zip(edges,edges[1:])):
            joints = ((xa+a*wa,za),(xb+a*wb,zb),(xb+b*wb,zb),(xa+b*wa,za))
            mesh.face(ART_MESHES[2],[(x,terrain.height(x,z)+(.033 if z <= 40 else .011),z)
                                    for x,z in joints],
                      (.81,.79,.70) if i == 1 else (.68,.72,.57),
                      [(x/2.6,z/2.6) for x,z in joints])


def bake_color(ortho, grass):
    rgb = grass.convert('RGB').resize((1,1),Image.Resampling.BOX).getpixel((0,0))

    def tint_channel(value, tint):
        a = value/255
        linear = (a/12.92 if a <= .04045 else ((a+.055)/1.055)**2.4)*tint
        return round(255*(12.92*linear if linear <= .0031308 else 1.055*linear**(1/2.4)-.055))

    tint = tuple(tint_channel(v,t) for v,t in zip(rgb,(.78,.87,.74)))
    width,height = ortho.size
    dx = [outside((i+.5)/width*SIZE-SIZE/2,CENTER_Z) for i in range(width)]
    dz = [outside(0.,(j+.5)/height*SIZE-SIZE/2+CENTER_Z) for j in range(height)]
    weights = [round(255*smooth(APRON,86.,d)) for d in range(math.ceil(max(max(dx),max(dz)))+1)]
    mask = Image.frombytes('L',(width,height),bytes(weights[round(max(x,z))] for z in dz for x in dx))
    return Image.composite(ortho,Image.new('RGB',ortho.size,tint),mask)


WEST_GROVE = ((-109,-74,1.44,-.2),(-119,-73,1.12,1.2),(-114,-83,1.32,.5),
              (-107,-99,1.37,1.4),(-124,-105,1.57,-.6),(-130,-99,1.10,2.2),
              (-114,-123,1.11,-.7),(-120,-132,1.52,2.8),(-128,-127,1.23,.32),
              (-112,-33,1.36,2.1),(-119,-27,1.13,-1.),(-125,-40,1.50,.8))


def place(source, terrain):
    rows = source.splitlines()
    resources, entities = set(), []

    def draw(name, mesh, material, position, pose='0 0 0 1 1 1 1'):
        model = str(identity('mesh:'+mesh))
        surface = str(identity('material:'+material))
        resources.update((f'resource {model}',f'resource {surface}'))
        entities.append(f'entity {identity(name)} spatial {fields(position)} 1 transform {pose} '
                        f'resource render_mesh {model} resource render_material {surface}')

    for mesh, material in zip(ART_MESHES,('grass',ART_MESHES[1],'farm_gravel')):
        draw(mesh,mesh,material,(0,0,0))
    forest = {str(identity(f'mesh:coast_{p}_{v}')) for p in COAST_PARTS for v in ('near','distant')}
    grounded = set()
    for i,line in enumerate(rows):
        words = line.split()
        if line.startswith(f'entity {CAMERA} '):
            words[words.index('perspective')+3] = '440'
            rows[i] = ' '.join(words)
        elif line.startswith('entity ') and 'render_mesh' in words:
            model = words[words.index('render_mesh')+1]
            if model in forest:
                x,_,z = map(float,words[3:6])
                if outside(x,z) > 0.:
                    grounded.add((x,z))
                    words[4] = fields((terrain.height(x,z)+.005,))
                    rows[i] = ' '.join(words)
    for i,(x,z,scale,yaw) in enumerate(WEST_GROVE):
        pose = fields((*orientation(yaw,0),scale,scale,scale))
        for part in COAST_PARTS:
            asset = f'coast_{part}_distant'
            draw(f'west-grove-{i}-{part}',asset,asset,(x,terrain.height(x,z)+.005,z),pose)
    insertion = next(i for i,line in enumerate(rows) if line.startswith('entity '))
    rows[insertion:insertion] = sorted(resources.difference(rows))
    return '\n'.join((*rows,*entities))+'\n',len(grounded)


def palm_draws(rows):
    draws = {}
    for row in rows:
        if not row.startswith('entity ') or ' resource render_material ' not in row:
            continue
        head, material = row.rsplit(' resource render_material ',1)
        if material in ROYAL_PALM_MATERIALS:
            draws[row] = head.rsplit(' resource render_mesh ',1)[1]
    return draws


def replace_canal_palms(text, canal, output):
    original = text.splitlines()
    variant = (canal/'worlds/canal.vworld').read_text().splitlines()
    old = palm_draws(original)
    revised = palm_draws(variant)
    if not old or not revised:
        raise ValueError('Expected royal-palm assemblies in the World and the canal export')
    old_leaves = {row.split()[1]:tuple(map(float,row.split()[3:6]))
                  for row in old if row.endswith('80743c19-19c6-50a5-b211-b943c78ea514')}
    revised_leaves = {row.split()[1]:tuple(map(float,row.split()[3:6]))
                      for row in revised if row.endswith('80743c19-19c6-50a5-b211-b943c78ea514')}
    changed = [key for key,pose in old_leaves.items() if revised_leaves.get(key) != pose]
    if old_leaves.keys() != revised_leaves.keys() or len(changed) != 1:
        raise ValueError('The production canal export must retain all palms and move only the landing assembly')
    before, after = old_leaves[changed[0]], revised_leaves[changed[0]]
    if not (abs(before[0]) < 1.5 and after[0] > 4.0 and abs(before[2]-after[2]) < .1):
        raise ValueError('The changed palm must leave the bridge service path clear')

    current_meshes = set(revised.values())
    untouched = [row for row in original if row not in old]
    other_meshes = {row.split(' resource render_mesh ',1)[1].split()[0]
                    for row in untouched if ' resource render_mesh ' in row}
    if current_meshes & other_meshes:
        raise ValueError('The palm overlay would change mesh data shared by an unrelated draw')
    for mesh in current_meshes:
        source = canal/'meshes'/f'{mesh}.vmesh'
        target = output/'meshes'/source.name
        target.unlink(missing_ok=True)
        shutil.copy2(source,target)
    obsolete = set(old.values()) - current_meshes - other_meshes
    for mesh in obsolete:
        (output/'meshes'/f'{mesh}.vmesh').unlink()
    untouched = [row for row in untouched if not row.startswith('resource ') or row[9:] not in obsolete]
    insertion = next(i for i,row in enumerate(untouched) if row.startswith('entity '))
    untouched[insertion:insertion] = sorted({f'resource {mesh}' for mesh in current_meshes}.difference(untouched))
    return '\n'.join((*untouched,*revised))+'\n', {'before':before,'after':after}


def write_art_assets(source, output, world, canal):
    def link_or_copy(a,b):
        try:
            os.link(a,b)
        except OSError:
            shutil.copy2(a,b)

    shutil.copytree(source,output,copy_function=link_or_copy)
    with Image.open(REFERENCE/'redland-3dep.tif') as elevation:
        terrain = Survey(elevation)
        mesh = Geometry()
        survey_meshes(mesh,terrain)
        mesh.write(output/'meshes',identity)
        target = output/'worlds/redland.vworld'
        target.unlink()
        original = world.read_text()
        palm = None
        if canal is not None:
            original,palm = replace_canal_palms(original,canal,output)
        text,count = place(original,terrain)
        target.write_text(text)
    with Image.open(REFERENCE/'redland-naip.jpg') as ortho, Image.open(source/'textures/grass-color.png') as grass:
        bake_color(ortho.convert('RGB'),grass).save(output/'textures/district-color.png')
    texture = str(identity('texture:district-color'))
    (output/'textures/district-color.vtex').write_text(
        f'vice-texture-source 1\nid {texture}\nimage "textures/district-color.png"\ncolor_space srgb\n')
    overrides = {
        'id':str(identity('material:'+ART_MESHES[1])), 'base_color_texture':texture,
        'normal_texture':str(identity('texture:flat')), 'orm_texture':str(identity('texture:data')),
        'emissive_texture':texture, 'normal_scale':'0', 'sampler':'linear linear linear clamp clamp clamp 4',
    }
    lines = []
    for row in (source/'materials/grass.vmat').read_text().splitlines():
        key = row.split(maxsplit=1)[0]
        lines.append(f'{key} {overrides[key]}' if key in overrides else row)
    (output/'materials/agricultural-district.vmat').write_text('\n'.join(lines)+'\n')
    return {'benchmark_world_sha256':hashlib.sha256(world.read_bytes()).hexdigest(),
            'art_world_sha256':hashlib.sha256(target.read_bytes()).hexdigest(),
            'grounded_original_trees':count,'authored_grove_placements':len(WEST_GROVE),
            'bridge_landing_royal_palm':palm,
            'terrain_triangles':{name:len(mesh.triangles[name]) for name in ART_MESHES}}


def prepare(source, output, canal=None):
    if source.resolve() == output.resolve() or source.resolve() in output.resolve().parents:
        raise ValueError('The production output needs a separate directory outside the benchmark source')
    world = source/'worlds/redland.vworld'
    if not world.is_file():
        raise ValueError('Select a generated unified Redland world-assets directory')
    generated_paths = [source/'meshes'/f'{name}.vmesh' for name in ART_MESHES]
    generated_paths += [source/'textures/district-color.png', source/'textures/district-color.vtex',
                        source/'materials/agricultural-district.vmat']
    if any(path.exists() for path in generated_paths):
        raise ValueError('Select an unmodified Redland World rather than an existing production revision')
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='.redland-art-', dir=output.parent) as work:
        staged = Path(work)/'assets'
        result = write_art_assets(source, staged, world, canal)
        if output.exists():
            raise FileExistsError(output)
        staged.rename(output)
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--canal-export',type=Path,
                        help='Canal export assets from Blender with --production-layout enabled')
    args = parser.parse_args()
    print(json.dumps(prepare(args.source,args.output,args.canal_export),indent=2))


if __name__ == '__main__':
    main()
