"""Author the native Redland service lane from approved, local scan sources."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
import json
import math
from pathlib import Path
from random import Random
import shutil
import sys

import numpy as np
from PIL import Image, ImageEnhance

from capture import pose_camera

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from redland.build_nursery import identity
from redland.geometry import Geometry
from redland.plants import accessor_reader, read_glb
from redland.production_art.service_entrance import material, vtex
from redland.production_art.working_landscape import BRANCHES, SHRUB, scan_models

TARGET = 'redland-production-terrain'
SKY = "a9ea1ea0-4b51-4dbd-91c8-00000000003a"
TILE = 8
SPACING = .125
GUTTER = 4
ROOTS = 'tree_stump_01'
ROCK = 'coast_rocks_05'
MUD = 'brown_mud_leaves_01'
GRAVEL = 'gravel_ground_01'
TURF = 'leafy_grass'
TREE_PARTS = ('coast_bark_near', 'coast_branches_near', 'coastal-crown-near')


def load_terrain_tools(engine):
    spec = spec_from_file_location('vice_terrain_tile', engine / 'tools/terrain/tile.py')
    terrain = module_from_spec(spec)
    spec.loader.exec_module(terrain)
    return terrain


def center(z):
    # The shallow arc carries the road out of sight behind the western trees.
    return -.30 + 1.28 * np.sin((z + 2) * .12) - 1.3 * np.exp(-((z + 30) / 8)**2)


def road_coordinates(x, z):
    lateral = x - center(z)
    half_width = 2.06 + .18 * np.sin(z * .49) + .10 * np.cos(z * 1.2)
    return lateral, half_width


def elevation(x, z):
    lateral = x + .30 - 1.28 * math.sin((z + 2) * .12) + 1.3 * math.exp(-((z + 30) / 8)**2)
    side = abs(lateral)
    crown = .080 * math.exp(-(lateral / 1.64)**2)
    weave = .077 * math.sin(z * .83) + .031 * math.cos(z * 1.71)
    tracks = math.exp(-((abs(lateral + weave) - 1.10) / .24)**2)
    swale = -.42 * math.exp(-((lateral - 4.16 - .18 * math.sin(z * .57)) / .94)**2)
    bank = .29 * math.exp(-((lateral - 6.3) / 1.42)**2)
    shoulder = .13 * math.exp(-((lateral + 4.5) / 2.10)**2)
    undulation = .055 * math.sin(z * .63) + .034 * math.sin(z * 1.18 + x * .66)
    scale = .09 + .91 * (1 - math.exp(-(side / 3.7)**4))
    erosion = scale * (.034 * math.sin(3.2 * x + 1.9 * z) * math.cos(2.7 * z)
                       + .018 * math.sin(8.2 * x - 5.1 * z))
    return crown - tracks * (.052 + .025 * math.cos(z * .62)) + swale + bank + shoulder + undulation + erosion


def smooth(low, high, value):
    t = np.clip((value - low) / (high - low), 0, 1)
    return t * t * (3 - 2*t)


def masks(x, z):
    lateral, width = road_coordinates(x, z)
    edge = (abs(lateral) - width + .15 * np.sin(5.1*x + 2.6*z) * np.cos(3*z)
            + .10 * np.cos(1.3*x - 1.7*z))
    weave = .077 * np.sin(z * .83) + .031 * np.cos(z * 1.71)
    rut = np.exp(-((abs(lateral + weave) - 1.10) / .26)**2)
    toe = np.exp(-((lateral - 4.13 - .18*np.sin(z*.57)) / .74)**2)
    road = (1 - smooth(-.24, .46, edge)) * (1 - rut * (.46+.25*np.sin(z*1.17)**2))
    colony = .5 + .21*np.sin(x*3.2+z*.73) + .16*np.cos(z*1.49-x*1.3) + .11*np.sin(x*7.3-z*2.38)
    grass = smooth(-.17,.69,edge) * (1-.93*toe) * (.68+.32*smooth(.19,.79,colony))
    damp = .22 + .65*toe + .20*rut * (1 - smooth(.12,.6,edge))
    leaf_drift = smooth(.23,.85,edge) * (1-.69*toe) * smooth(.48,.81,colony) * .48
    return road, grass, np.clip(damp, 0, 1), leaf_drift


def open_rgb(path):
    with Image.open(path) as source:
        return source.convert('RGB')


def photo_maps(root, scan, resolution):
    return {key: open_rgb(next((root/scan).rglob(f'{scan}_{file}_{resolution}.jpg')))
            for key, file in (('base', 'diff'), ('normal', 'nor_gl'), ('orm', 'arm'))}


def roughness_map(path, *, foliage=False):
    roughness = open_rgb(path).convert('L')
    return Image.merge('RGB', (
        Image.new('L', roughness.size, 230 if foliage else 255), roughness,
        Image.new('L', roughness.size, 165 if foliage else 0)))


def write_maps(root, name, maps, *, foliage=False, normal_scale=1.0):
    ids = []
    for role in ('base', 'normal', 'orm'):
        path = f'{name}-{role}'
        maps[role].save(root / 'textures' / f'{path}.png', compress_level=1)
        ids.append(vtex(root, path, 'srgb' if role == 'base' else 'linear',
                        coverage=foliage and role == 'base'))
    material(root, name, *ids, blend=foliage)
    path = root / 'materials' / f'{name}.vmat'
    text = path.read_text().replace('normal_scale 0.65', f'normal_scale {normal_scale:g}')
    if foliage:
        text = text.replace('fragment vice_surface_fs', 'fragment vice_masked_foliage_fs')
    path.write_text(text)


def ground_maps(sources, soil):
    mud = photo_maps(sources,MUD,'4k')
    gravel = photo_maps(sources,GRAVEL,'4k')
    turf = photo_maps(sources,TURF,'4k')
    litter = photo_maps(sources,'leaf_scattered_gravel','4k')
    dry = {key: open_rgb(soil/'textures'/f'farm_soil_{channel}_1k.jpg')
           for key, channel in (('base','diff'),('normal','nor_gl'),('orm','arm'))}
    dry['base'] = ImageEnhance.Color(dry['base']).enhance(.74)
    turf['base'] = ImageEnhance.Color(turf['base']).enhance(.80)
    gravel['base'] = ImageEnhance.Color(gravel['base']).enhance(.66)
    mud_ao, mud_roughness, mud_metallic = mud['orm'].split()
    mud['orm'] = Image.merge('RGB',(mud_ao,mud_roughness.point(lambda value: int(value*.79)),mud_metallic))
    return ((dry,1.84),(mud,1.55),(gravel,1.32),(turf,1.62),(litter,1.34))


def bake_tile(root, terrain, textures, name, x, z, resolution):
    step = TILE / (resolution - GUTTER*2)
    offsets = (np.arange(resolution, dtype=np.float32) - GUTTER + .5) * step
    gx = x + offsets[np.newaxis, :]
    gz = z + offsets[:, np.newaxis]
    road,grass,damp,litter = masks(gx,gz)
    weights = [Image.fromarray(np.uint8(np.clip(weight,0,1)*255+.5))
               for weight in (damp,road,grass,litter)]
    maps = {}
    for channel in ('base','normal','orm'):
        layers = [terrain.tile_texture(maps[channel], (x,z), TILE, period, resolution, GUTTER,
                                       prefilter=True) for maps,period in textures]
        maps[channel] = terrain.composite_layers(layers[0], zip(layers[1:], weights))
    write_maps(root,name,maps, normal_scale=1.43)


def append_mesh(geometry, name, model, read, mesh_id, *, tint=(1,1,1)):
    for primitive in model['meshes'][mesh_id]['primitives']:
        attributes = primitive['attributes']
        positions, normals, uv = (read(attributes[key]) for key in ('POSITION','NORMAL','TEXCOORD_0'))
        actual_indices = [row[0] for row in read(primitive['indices'])]
        start = len(geometry.vertices[name])
        geometry.vertices[name].extend((*point,*tint,*normal,*tex)
                                       for point,normal,tex in zip(positions,normals,uv))
        geometry.triangles[name].extend((start+a,start+b,start+c)
            for a,b,c in zip(actual_indices[::3],actual_indices[1::3],actual_indices[2::3]))


def rock_fragments(library, rock):
    vertices = library.vertices[rock]
    triangles = library.triangles[rock]
    # Crop different raised areas of the actual limestone mesh. Skirts remain
    # below the ground at placement. These meshes retain the source UVs.
    for index, (cx,cz,radius) in enumerate(((-.67,-.75,.57),(.29,-.40,.46),
                                             (1.28,.38,.53),(-.83,.72,.62))):
        label = f'limestone-fragment-{index}'
        chosen = {i for i,(x,_,z,*_) in enumerate(vertices)
                  if ((x-cx)/radius)**2+((z-cz)/(radius*.84))**2 < 1}
        faces = [row for row in triangles if all(i in chosen for i in row)]
        used = sorted({i for row in faces for i in row})
        if not used:
            raise ValueError(f'No limestone source triangles in {label}')
        heights = [vertices[i][1] for i in used]
        base = min(heights) + .48 * (max(heights) - min(heights))
        remap = {v:i for i,v in enumerate(used)}
        library.vertices[label].extend((x-cx,y-base,z-cz,r,g,b,nx,ny,nz,u,v)
            for x,y,z,r,g,b,nx,ny,nz,u,v in (vertices[i] for i in used))
        library.triangles[label].extend(tuple(remap[i] for i in row) for row in faces)


def prop_library(sources, exports, root):
    grass_ids = json.loads((exports/'grass-materials.json').read_text())
    library = Geometry()
    model, read = read_glb((exports/'grass.glb').read_bytes())
    for node in model['nodes']:
        if node['name'] in grass_ids:
            append_mesh(library,node['name'],model,read,node['mesh'])
    for name in sorted(set(grass_ids.values())):
        color = open_rgb(exports/f'{name}-base.image').convert('RGBA')
        with Image.open(exports/f'{name}-alpha.image') as alpha:
            color.putalpha(alpha.convert('L'))
        normal = open_rgb(exports/f'{name}-normal.image')
        maps = {'base':color, 'normal':normal,
                'orm':roughness_map(exports/f'{name}-rough.image',foliage=True)}
        # A 2K atlas preserves the fine blades for this fixture's playback budget.
        maps = {key: image.resize((image.width//2,image.height//2),Image.Resampling.LANCZOS)
                for key,image in maps.items()}
        write_maps(root,name,maps,foliage=True,normal_scale=.72)
    model, read = read_glb((exports/'limestone-ledge.glb').read_bytes())
    node, = [node for node in model['nodes'] if 'mesh' in node]
    append_mesh(library,ROCK,model,read,node['mesh'])
    rock_fragments(library,ROCK)
    model = json.loads((sources/ROOTS/f'{ROOTS}_4k.gltf').read_text())
    read = accessor_reader(model,(sources/ROOTS/f'{ROOTS}.bin').read_bytes())
    append_mesh(library,ROOTS,model,read,0)
    for scan in (ROCK,ROOTS):
        maps = {key: image.resize((2048,2048),Image.Resampling.LANCZOS)
                for key,image in photo_maps(sources,scan,'4k').items()}
        write_maps(root,scan,maps,normal_scale=1.05)
    return library, grass_ids


def world(output,root,terrain,textures,library,grass_ids,tree_assets,daylight,soil,geometry,layout_only):
    entities, resources = [], {SKY}

    def entity(mesh, surface, x, y, z, yaw=0., scale=1., collision=False):
        if layout_only and not all((root/path).is_file() for path in
                                   (f'meshes/{mesh}.vmesh',f'materials/{surface}.vmat')):
            raise ValueError(f'Missing prepared mesh or material for {mesh}')
        mesh_id = identity('mesh:'+mesh)
        material_id = identity('material:'+surface)
        resources.update((str(mesh_id),str(material_id)))
        collider = f' resource static_collision_mesh {mesh_id}' if collision else ''
        index = len(entities)
        entities.append(f'entity {identity(f"{TARGET}:instance:{index}")} spatial {x:.7g} {y:.7g} {z:.7g} 1 '
                        f'transform 0 {math.sin(yaw*.5):.9g} 0 {math.cos(yaw*.5):.9g} {scale:.6g} {scale:.6g} {scale:.6g}'
                        f' resource render_mesh {mesh_id} resource render_material {material_id}{collider}')

    for z in range(-48,0,TILE):
        for x in range(-16,16,TILE):
            name = f'lane-tile-{x+16}-{z+48}'
            resolution = 1536 if x in (-8,0) and z >= -24 else 768
            tile_geometry = geometry if z <= -40 else 'dense'
            if not layout_only:
                terrain.write_tile(root/'meshes'/f'{name}.vmesh',identity('mesh:'+name),(x,z),SPACING,
                                   int(TILE/SPACING),elevation,lambda *_: True,
                                   uv_border=GUTTER/resolution,geometry=tile_geometry)
                bake_tile(root,terrain,textures,name,x,z,resolution)
            entity(name,name,x,0,z,collision=True)
            if not layout_only:
                print('Prepared',name,flush=True)

    def grade(x,z):
        return terrain.triangle_height(elevation,x,z,SPACING,(-16,-48))

    if not layout_only:
        for file in ('daylight.venv','site-clear.hdr'):
            shutil.copyfile(daylight/file,root/'environment'/file)
        for folder in ('textures','materials','meshes'):
            for file in sorted((tree_assets/folder).iterdir()):
                if folder == 'textures' or file.stem in TREE_PARTS:
                    shutil.copyfile(file,root/folder/file.name)

    rng = Random(72813)
    fragments = [f'limestone-fragment-{index}' for index in range(4)]
    types = (tuple(f'grass-{i}' for i in range(3)),
             tuple(f'grass-{i}' for i in range(3,6)),
             tuple(f'grass-{i}' for i in range(6,9)))
    colonies = []
    for index, choices in enumerate(types):
        if len({grass_ids[name] for name in choices}) != 1:
            raise ValueError('A grass colony must use a single source atlas')
        variants = []
        for variant in range(3):
            name = f'grass-colony-{index}-{variant}'
            for blade in range((11,7,5)[index]):
                asset = rng.choice(choices)
                angle = rng.uniform(0,math.tau)
                radius = rng.uniform(.05,.25 if index == 0 else .39)
                yaw,scale = rng.uniform(0,math.tau),rng.uniform(.72,1.22)
                if not layout_only:
                    library.stamp(library,asset,name,(math.cos(angle)*radius,0,math.sin(angle)*radius),
                                  yaw,scale)
            variants.append(name)
        colonies.append(variants)

    # Add real scanned woody debris and larger understory vegetation between
    # the ground cover and the tree canopy.
    variants = {BRANCHES:[f'{BRANCHES}_{suffix}' for suffix in ('a','b','c')],
                SHRUB:[SHRUB+'_a']}
    if not layout_only:
        understory, variants = scan_models(soil,root,(BRANCHES,SHRUB),duplicate_backfaces=False)
        with Image.open(soil/'textures'/f'{SHRUB}_alpha_1k.png') as opacity:
            alpha = Image.fromarray(((np.asarray(opacity,dtype=np.uint32)+128)//257).astype('uint8'))
        shrub_maps = {key: open_rgb(root/'textures'/f'{SHRUB}-{key}.png')
                      for key in ('base','normal','orm')}
        shrub_maps['base'].putalpha(alpha)
        ao,rough,_ = shrub_maps['orm'].split()
        shrub_maps['orm'] = Image.merge('RGB',(ao,rough,Image.new('L',rough.size,170)))
        write_maps(root,SHRUB,shrub_maps,foliage=True,normal_scale=.66)
        understory.write(root/'meshes',identity)

        # Share each scanned mesh or colony across the lane. In particular a tiny
        # road stone keeps the same source geometry and material as its neighbours.
        for name in (*types[1],*types[2]):
            del library.vertices[name]
            del library.triangles[name]
        library.write(root/'meshes',identity)
    variants[BRANCHES].sort()

    def place(name, surface, x,z,scale,yaw,sink=0):
        entity(name,surface,x,grade(x,z)-sink,z,yaw,scale)

    # Long plant groupings follow soil moisture and occasional roadside breaks.
    for _ in range(1850):
        z = rng.uniform(-43.5,-.8)
        lane = float(center(z))
        x = lane+rng.uniform(1.83,9.8)*rng.choice((-1,1))
        _,cover,damp,_ = masks(x,z)
        patch = .5+.3*math.sin(.78*z+1.38*x)+.19*math.sin(2.73*z-1.31*x)
        if rng.random() > float(cover) * (.35+.65*patch):
            continue
        band = abs(x-lane)
        group = 0 if band < 3.15 else (2 if .35 < damp < .70 and rng.random() < .32 else 1)
        name = rng.choice(colonies[group])
        place(name,grass_ids[types[group][0]],x,z,rng.uniform(.70,1.30),rng.uniform(0,math.tau),.04)
    # Fill the shoulders with staggered mats of short grasses.
    for sign in (-1,1):
        for index in range(94):
            z = -1.25-index*.435+rng.uniform(-.19,.19)
            x = float(center(z))+sign*rng.uniform(2.18,3.03)
            name = rng.choice(colonies[0])
            place(name,grass_ids[types[0][0]],x,z,rng.uniform(.79,1.18),rng.uniform(0,math.tau),.028)
            for _ in range(2):
                name = rng.choice(types[0])
                place(name,grass_ids[name],x+rng.uniform(-.3,.3),z+rng.uniform(-.45,.45),
                      rng.uniform(.82,1.35),rng.uniform(0,math.tau),.017)

    # Dense short, interlocking patches on the banks in the walking route.
    mats = Random(11872)
    for sign in (-1,1):
        for cluster in range(46):
            z0 = -5.6-cluster*.42+mats.uniform(-.28,.28)
            x0 = float(center(z0))+sign*mats.uniform(2.48,4.63)
            for _ in range(mats.randrange(3,6)):
                x,z = x0+mats.gauss(0,.30),z0+mats.gauss(0,.37)
                _,cover,_,_ = masks(x,z)
                if cover < .37 or abs(x-float(center(z))) < 2.14:
                    continue
                name = mats.choice(colonies[0])
                place(name,grass_ids[types[0][0]],x,z,
                      mats.uniform(.78,1.32),mats.uniform(0,math.tau),.020)

    for _ in range(485):
        z = rng.uniform(-34,-.85)
        x = float(center(z)) + rng.uniform(-2.55,2.55)
        road,_,_,_ = masks(x,z)
        if rng.random() > .23 + .57*road:
            continue
        # Most fragments are centimetres across. The scans in the road
        # material retain subpixel aggregate colour and normal response.
        scale = rng.uniform(.037,.126) if rng.random() < .95 else rng.uniform(.132,.19)
        place(rng.choice(fragments),ROCK,x,z,scale,rng.uniform(0,math.tau),.017)
    for x,z,scale,yaw in ((4.66,-17.1,.69,-.57),(-4.42,-11.82,.54,.78),
                            (5.58,-24.38,1.08,1.47),(2.96,-32.10,.62,-1.92)):
        place(ROCK,ROCK,x,z,scale,yaw,.50*scale)
    for x,z,scale,yaw in ((3.67,-15.54,.88,1.04),(-3.85,-22.2,1.06,-1.13),
                            (5.75,-29,.75,2.7)):
        place(ROOTS,ROOTS,x,z,scale,yaw,.20*scale)

    shrubs = Random(979)
    for sign in (-1,1):
        for cluster in range(16):
            z0 = -3.6-cluster*2.65+shrubs.uniform(-.92,.92)
            x0 = float(center(z0))+sign*shrubs.uniform(5.2,12.8)
            for _ in range(shrubs.randrange(3,6)):
                x,z = x0+shrubs.uniform(-1.2,1.2),z0+shrubs.uniform(-1.1,1.1)
                name = shrubs.choice(variants[SHRUB])
                scale,yaw = shrubs.uniform(.72,1.30),shrubs.uniform(0,math.tau)
                # This narrow scanned silhouette belongs behind the verge.
                if z < -20 and abs(x-float(center(z))) > 7.6:
                    place(name,SHRUB,x,z,scale,yaw,.11)
    for _ in range(92):
        z = shrubs.uniform(-36,-2.25)
        x = float(center(z)) + shrubs.uniform(2.52,5.7)*shrubs.choice((-1,1))
        place(shrubs.choice(variants[BRANCHES]),BRANCHES,x,z,
              shrubs.uniform(.14,.46),shrubs.uniform(0,math.tau),.035)

    # Close the horizon with the studio's existing scanned tree assets.
    for x,z,scale in ((-9.5,-13,1.21),(-7.46,-23.5,1.37),(9.6,-17.6,1.36),(6.2,-28.1,1.62),
                      (-7.1,-33,1.14),(-10.5,-40,1.43),(-5.1,-41,1.26),(2.4,-44,1.39),
                      (5.7,-39,1.08),(10.6,-37,1.20),(-2.7,-47,1.06),(12.8,-43,1.1),(-3.5,-46,1.02),(1.38,-45,1.23)):
        angle = rng.uniform(0,math.tau)
        for part in TREE_PARTS:
            entity(part,part,x,grade(x,z),z,angle,scale)

    camera = (f'entity {identity(TARGET+":camera")} spatial 0 1.65 -4 1 transform 0 0 0 1 1 1 1 '
              f'camera perspective 47 0.04 120 primary resource sky_environment {SKY}')
    # Same calibrated surface/sky light orientation used by the existing sky capture.
    sun = (f'entity {identity(TARGET+":sun")} spatial 0 10 0 1 '
           'transform -0.188032 -0.809893 -0.359373 0.423755 1 1 1 '
           'light directional 1 0.92 0.81 2.9 enabled')
    authored = '\n'.join(('vice-world-source 1','region 1 10 0 0 0 0 0 0 full none',
                          *(f'resource {value}' for value in sorted(resources)),sun,*entities,camera))+'\n'
    (root/'worlds/lane.vworld').write_text(pose_camera(authored,(.23,1.67,-3.4),(-1.58,.52,-26)))
    (output/'lane.viceproj').write_text(f'vice-project 1\nid {identity("lab:"+TARGET)}\n'
                                         'name "Redland Service Lane"\n'
                                         f'game_target "{TARGET}"\nassets "assets"\n'
                                         'startup_world "worlds/lane.vworld"\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('sources','exports','soil','daylight','tree_assets','engine','output'):
        parser.add_argument(name,type=Path)
    parser.add_argument('--dense-preview',action='store_true')
    parser.add_argument('--layout-only',action='store_true')
    args = parser.parse_args()
    root = args.output.resolve()/'assets'
    terrain = load_terrain_tools(args.engine)
    if args.layout_only:
        textures = None
        library = None
        grass_ids = json.loads((args.exports/'grass-materials.json').read_text())
    else:
        for folder in ('environment','materials','meshes','shaders','textures','worlds'):
            (root/folder).mkdir(parents=True)
        for shader in ('vice_gpu_pbr_surface.hlsl','vice_surface_v3.hlsl'):
            shutil.copyfile(args.engine/'assets/shaders'/shader,root/'shaders'/shader)
        textures = ground_maps(args.sources,args.soil)
        library,grass_ids = prop_library(args.sources,args.exports,root)
    world(args.output,root,terrain,textures,library,grass_ids,args.tree_assets,args.daylight,
          args.soil,'dense' if args.dense_preview else 'streamed',args.layout_only)


if __name__ == '__main__':
    main()
