"""Prepare the committed Redland art recipe for the pinned VICE project cooker."""
import argparse
import gzip
import json
from math import cos, radians, sin, tau
from pathlib import Path
from random import Random
import shutil
import subprocess
from uuid import UUID, uuid5

from tools.prepare_gravel import acquire
from .canal import (EAST_LIMIT, NORTH_LIMIT, PROBE_CENTER, WATER_CENTER, WEST_LIMIT,
                    canal_colliders, canal_details, water_normals)
from .weather import RAIN_BANDS, SITE_DAYLIGHT, WEATHER, rain_mesh
from .site_layout import import_canal, in_canal, site_floor, surrounding_land, prepare_site_textures, runtime_id
from .worker import worker
from .geometry import Geometry, fields
from .nursery import (AWNING_BOX, LANE_ATLAS, LANE_WET_AREAS, PLANTING_ATLAS,
                      RECEIVING_ROOF, display_crate, grounds, packing_house, receiving,
                      shade_house, utility)
from .plants import coastal_tree, ferns, pad_leaf_colors, palm_meshes, potted_meshes, shrub_mesh


LAB = Path(__file__).resolve().parent
ROOT = LAB.parent
PROJECT = UUID('7f320216-d295-49cd-aa0a-000000000001')
PLAYER = 'a9ea1ea0-4b51-4dbd-91c8-000000000003'
CAMERA = 'a9ea1ea0-4b51-4dbd-91c8-000000000004'
POSE = '0 0 0 1 1 1 1'
AMBIENCE = {
    'mockingbird': ((-10.8,3.3,-.2),.15,5.0,32),
    'crickets': ((-12.3,.65,-10.4),.18,8.0,54),
}
COAST_VARIANTS=('near','distant')
COAST_PARTS={
    'bark': ('coast-bark',(1,1,1),0,.96,.88),
    'branches': ('coast-branch',(1,1,1),0,.96,.83),
    'leaves': ('coast-leaves',(1,1,1),0,.92,.66),
}


# Scalar colors are linear reflectance. Scanned albedo is decoded as sRGB.
# Each row sets the source map group, base color, metalness, roughness and normal strength.
MATERIALS = {
    'canal_bed': ('litter',(.53,.55,.39),0,1,.68),
    'canal_bank': ('bank',(.85,.81,.68),0,1,1),
    'farm_gravel': ('litter',(.89,.85,.72),0,.94,.90),
    'asphalt': ('road',(1,1,1),0,.99,.82),
    'arrival_asphalt': ('arrival-road',(1,1,1),0,.99,.82),
    'grass': ('grass',(1,1,1),0,1,.76),
    'planting_ground': ('planting-ground',(1,1,1),0,1,.83),
    'shoulder': ('concrete',(1,1,1),0,1,.96),
    'stucco': ('plaster',(1,.97,.91),0,.90,.62),
    'exterior_stucco': ('weathered-stucco',(1,.96,.86),0,.94,.98),
    'litter': ('litter',(.79,.79,.69),0,.94,1),
    'base': ('concrete',(1,.94,.81),0,1,.96),
    'wood': ('wood',(1,.89,.76),0,1,.82),
    'palm_bark': ('bark',(1,1,1),0,1,.78),
    'metal': (None,(.68,.70,.69),.24,.48,0),
    'roof': (None,(.16,.29,.245),.48,.30,0),
    'cladding': ('factory',(.80,.90,.84),0,.94,1.05),
    'shutter': ('shutter',(.84,.94,.90),.86,.93,.92),
    'glass': (None,(.07,.15,.17),.64,.15,0),
    'yellow': (None,(.76,.39,.035),.07,.39,0),
    'sign': ('sign',(1,1,1),0,.58,0),
    'stock_leaves': ('plant-leaves',(1,1,1),0,.98,.55),
    'stock_leaves_distant': ('plant-leaves',(1,1,1),0,.98,.55),
    'stock_pot': ('plant-pot',(1,1,1),0,1,.60),
    'stock_soil': ('bark',(.44,.36,.26),0,.98,.55),
    **{f'coast_{part}_{variant}':material for part,material in COAST_PARTS.items()
       for variant in COAST_VARIANTS},
    'fern_0': ('fern',(1,1,1),0,.92,.76),
    'fern_1': ('fern',(1,1,1),0,.92,.76),
    'nursery_crate': ('crate',(1,1,1),0,.93,.64),
    'shrub': ('shrub',(.87,.97,.83),0,.89,.66),
    'striping': (None,(.64,.40,.10),0,.85,0),
    'wire': (None,(.061,.072,.069),.30,.68,0),
    'shade': (None,(.11,.17,.14),0,.89,0),
    'pot': (None,(.034,.043,.040),0,.63,0),
    'terra': (None,(.4,.135,.072),0,.72,0),
    'soil': ('bark',(.49,.41,.33),0,1,.58),
    'palm_fronds': (None,(.75,.95,.78),0,.71,0),
    'nursery_leaves': (None,(.91,1,.88),0,.48,0),
    'blades': (None,(.66,.72,.72),0,.84,0),
    'lamp': (None,(.94,.64,.30),0,.38,0),
    'dolly': ('dolly',(1,1,1),.76,.87,.78),
    'fluorescent': ('fluorescent',(1,1,1),.38,.88,.64),
    'fluorescent_tube': ('fluorescent',(1,1,1),0,.62,.55),
    'cardboard': (None,(.44,.25,.112),0,.92,0),
    'packing_tape': (None,(.54,.36,.16),0,.51,0),
    'receiving_board': ('receiving-board',(1,1,1),0,.86,0),
    'shipping_label': ('shipping-label',(1,1,1),0,.88,0),
}


def identity(name):
    return uuid5(PROJECT,name)


def orientation(yaw,pitch):
    sy,cy=sin(yaw/2),cos(yaw/2)
    sp,cp=sin(pitch/2),cos(pitch/2)
    return cy*sp,sy*cp,-sy*sp,cy*cp


def install(source,destination):
    if destination.exists():
        if destination.samefile(source):
            return
        destination.unlink()
    try:
        destination.hardlink_to(source)
    except (AttributeError, OSError):
        shutil.copyfile(source,destination)


def prepare(source,engine,asset_root,weather,unified=False):
    from PIL import Image

    source.mkdir(parents=True,exist_ok=True)
    lock=json.loads((ROOT/'vice.lock.json').read_text())
    for folder in ('worlds','materials','meshes','textures','environment','shaders','audio'):
        (asset_root/folder).mkdir(parents=True,exist_ok=True)
    shaders = ('vice_gpu_pbr_surface.hlsl','vice_surface_v3.hlsl')
    for name in shaders:
        shader = 'assets/shaders/'+name
        contents = subprocess.check_output(['git','-C',str(engine.resolve(strict=True)),'show',
                                            f"{lock['revision']}:{shader}"])
        (asset_root/'shaders'/name).write_bytes(contents)
    padded={'coast-leaves','fern','plant-leaves','shrub'}
    data_maps_1k = {'dolly-orm.png', 'dolly-normal.png'}
    roughness_limits = {
        'plant-leaves-orm.png': (.43, .99),
        'plant-pot-orm.png': (.65, .99),
        'concrete-orm.png': (.63, .94),
    }
    for name,record in json.loads((LAB/'sources.json').read_text()).items():
        active_skies = (WEATHER['rain'].panorama if unified else WEATHER[weather].panorama,)
        if name.endswith('.hdr') and name not in active_skies:
            # Older asset generators installed every panorama beside the environment.
            (asset_root/'environment'/name).unlink(missing_ok=True)
            continue
        if name == 'rain-concrete.mp3':
            continue  # The checked-in derivative avoids an audio decoder build dependency.
        acquire(dict(record,name=name),source)
        if (name in data_maps_1k or name == 'bank-orm.png' or
                (name.startswith('fluorescent-') and name.endswith('.png'))):
            # Cook a 1K runtime atlas for the overhead fixture and dolly data maps.
            destination=asset_root/'textures'/name
            destination.unlink(missing_ok=True)
            with Image.open(source/name) as image:
                edge = 512 if name == 'bank-orm.png' else 1024
                image.thumbnail((edge,edge),Image.Resampling.LANCZOS)
                image.save(destination)
        elif name in roughness_limits:
            with Image.open(source/name) as image:
                adjusted=limit_roughness(image.convert('RGB'),*roughness_limits[name])
            destination=asset_root/'textures'/name
            destination.unlink(missing_ok=True)
            adjusted.save(destination)
        elif (name.endswith('.png') and not name.endswith('-opacity.png') and
                name.removesuffix('-color.png') not in padded):
            install(source/name,asset_root/'textures'/name)
        if name.endswith('.hdr'):
            install(source/name,asset_root/'environment'/name)
    for name in sorted(padded):
        color=f'{name}-color.png'
        pad_leaf_colors(source/color,source/f'{name}-opacity.png',asset_root/'textures'/color)


def write_sign(assets,source):
    from PIL import Image, ImageDraw, ImageFont

    sign=Image.new('RGB',(2048,256),(29,70,57))
    brush=ImageDraw.Draw(sign)
    brush.rounded_rectangle((35,29,2013,227),radius=13,outline=(189,159,95),width=3)
    font=source/'BarlowCondensed-SemiBold.ttf'
    main=ImageFont.truetype(str(font),146)
    sub=ImageFont.truetype(str(font),53)
    brush.text((1024,101),'R E D L A N D',font=main,fill=(236,227,197),anchor='mm')
    brush.text((1024,183),'N U R S E R Y',font=sub,fill=(218,207,172),anchor='mm')
    for x1,x2 in ((260,750),(1298,1788)):
        brush.line((x1,183,x2,183),fill=(189,159,95),width=3)
    sign.save(assets/'textures'/'sign-color.png')

    board=Image.new('RGB',(656,480),(222,220,197))
    brush=ImageDraw.Draw(board)
    brush.rectangle((0,0,655,108),fill=(30,71,58))
    brush.text((32,15),'REDLAND NURSERY',font=ImageFont.truetype(str(font),61),fill=(244,235,208))
    brush.text((33,122),'RECEIVING',font=ImageFont.truetype(str(font),85),fill=(41,69,59))
    font_small=ImageFont.truetype(str(font),38)
    for i,line in enumerate(('CHECK IN AT THE OFFICE','KEEP AISLE CLEAR','USE CART FOR HEAVY STOCK')):
        y=245+i*67
        brush.ellipse((34,y+17,43,y+26),fill=(53,76,59))
        brush.text((61,y),line,font=font_small,fill=(53,76,59))
    board.save(assets/'textures'/'receiving-board-color.png')

    label=Image.new('RGB',(360,196),(214,211,191))
    brush=ImageDraw.Draw(label)
    brush.text((17,10),'LIVE NURSERY STOCK',font=font_small,fill=(47,56,48))
    brush.text((18,68),'REDLAND / RECEIVING',font=ImageFont.truetype(str(font),25),fill=(47,56,48))
    rng=Random(131)
    x=18
    while x<336:
        width=rng.randint(1,6)
        brush.rectangle((x,115,x+width,168),fill=(50,53,45))
        x+=width+rng.randint(2,6)
    label.save(assets/'textures'/'shipping-label-color.png')


def write_ambience(assets,ambience):
    audio=assets/'audio'
    for name in ambience:
        source=LAB/'art'/f'{name}.wav.gz'
        (audio/f'{name}.wav').write_bytes(gzip.decompress(source.read_bytes()))
        (audio/f'{name}.vsound').write_text(f'vice-sound 1\n{identity("sound:"+name)} "{name}.wav"\n')


def limit_roughness(image, minimum, maximum):
    from PIL import Image

    occlusion,roughness,metal=image.split()
    floor,ceiling=round(255*minimum),round(255*maximum)
    roughness=roughness.point(lambda value:min(ceiling,max(floor,value)))
    return Image.merge('RGB',(occlusion,roughness,metal))


def project_scan(source, size, transform, tile_size, repeats):
    from PIL import Image

    with Image.open(source) as image:
        tile=image.convert('RGB').resize((tile_size,tile_size),Image.Resampling.LANCZOS)
    repeated=Image.new('RGB',(repeats*tile_size,repeats*tile_size))
    for ix in range(repeats):
        for iy in range(repeats):
            repeated.paste(tile,(ix*tile_size,iy*tile_size))
    return repeated.transform(size,Image.Transform.AFFINE,transform,Image.Resampling.BICUBIC)


def write_planting_ground(assets, source):
    from PIL import Image, ImageChops, ImageDraw, ImageFilter

    size=(1024,1536)
    x1,z1,x2,z2=PLANTING_ATLAS
    dx,dz=(x2-x1)/size[0],(z2-z1)/size[1]
    mask=Image.new('L',size)
    brush=ImageDraw.Draw(mask)
    for x,z,rx,rz,offset in ((-8.3,-2.91,1.76,2.87,.45),(-8.38,1.55,1.38,2.48,1.20)):
        ring=[]
        for step in range(48):
            angle=step*tau/48
            radius=1+.11*sin(angle*7+offset)+.07*sin(angle*13-offset)
            ring.append(((x+rx*cos(angle)*radius-x1)/dx,(z+rz*sin(angle)*radius-z1)/dz))
        brush.polygon(ring,fill=255)
    mask=mask.filter(ImageFilter.GaussianBlur(16))

    root_contact=Image.new('L',size,255)
    x,z,rx,rz=-8.1,-2.98,1.08,.97
    ImageDraw.Draw(root_contact).ellipse(((x-rx-x1)/dx,(z-rz-z1)/dz,(x+rx-x1)/dx,(z+rz-z1)/dz),fill=162)
    root_contact=root_contact.filter(ImageFilter.GaussianBlur(27))

    def scan(name, tile, channel):
        texels=384
        transform=(texels*dx/tile,0,texels*(x1/tile%1),0,texels*dz/tile,texels*(z1/tile%1))
        return project_scan(source/f'{name}-{channel}.png',size,transform,texels,12)

    for channel in ('color','normal','orm'):
        grass=scan('grass',3.75,channel)
        litter=scan('litter',1.43,channel)
        result=Image.composite(litter,grass,mask)
        if channel=='orm':
            occlusion,roughness,metal=result.split()
            result=Image.merge('RGB',(ImageChops.multiply(occlusion,root_contact),roughness,metal))
        result.save(assets/'textures'/f'planting-ground-{channel}.png')


def write_arrival_road(assets, source, raining):
    from PIL import Image, ImageDraw, ImageFilter, ImageMath

    width,height=1280,4096
    x1,z1,x2,z2=LANE_ATLAS
    dx,dz=(x2-x1)/width,(z2-z1)/height
    rng=Random(8715)
    mask=Image.new('L',(width,height))
    brush=ImageDraw.Draw(mask)
    for x,z,rx,rz in LANE_WET_AREAS:
        ring=[]
        offset=rng.random()*tau
        for step in range(28):
            angle=step*tau/28
            radius=1+.10*sin(angle*5+offset)+.055*sin(angle*11-offset)
            ring.append(((x+rx*cos(angle)*radius-x1)/dx,(z+rz*sin(angle)*radius-z1)/dz))
        brush.polygon(ring,fill=224)
    mask=mask.filter(ImageFilter.GaussianBlur(6.5))
    mask=mask.point(lambda v: 118 + v*.60 if raining else v*.22)

    # Match the surrounding lane's rotated texture mapping along both joins.
    tile_size=448
    transform=(tile_size*.96*dx/3.85,tile_size*.28*dz/3.85,
               tile_size*(8+(.96*x1+.28*z1)/3.85),
               -tile_size*.28*dx/4.80,tile_size*.96*dz/4.80,
               tile_size*(8+(.96*z1-.28*x1)/4.80))
    for channel in ('color','normal','orm'):
        scan=project_scan(source/f'road-{channel}.png',(width,height),transform,tile_size,16)
        if channel=='normal':
            red,green,blue=scan.split()
            u,v=red.convert('F'),green.convert('F')
            rotated_u=ImageMath.lambda_eval(lambda env: .96*(env['u']-128)-.28*(env['v']-128)+128,u=u,v=v)
            rotated_v=ImageMath.lambda_eval(lambda env: .28*(env['u']-128)+.96*(env['v']-128)+128,u=u,v=v)
            scan=Image.merge('RGB',(rotated_u.convert('L'),rotated_v.convert('L'),blue))
            wet=Image.blend(scan,Image.new('RGB',scan.size,(128,128,255)),.63)
        elif channel=='orm':
            occlusion,roughness,metal=scan.split()
            wet=Image.merge('RGB',(occlusion,roughness.point(lambda value:value*.36),metal))
        else:
            wet=scan.point(lambda value:value*.85)
        result=Image.composite(wet,scan,mask)
        if channel=='orm':
            result=limit_roughness(result,.32 if raining else .70,.98)
        result.save(assets/'textures'/f'arrival-road-{channel}.png')


def write_materials(assets, worker_materials, raining, unified=False):
    textures=assets/'textures'
    for name,value in {'white':(255,255,255),'flat':(128,128,255),'data':(255,255,255)}.items():
        (textures/(name+'.ppm')).write_bytes(b'P6\n1 1\n255\n'+bytes(value))
    for image in sorted(textures.iterdir()):
        if image.suffix not in ('.png','.ppm'):
            continue
        space='srgb' if image.stem == 'white' or image.stem.endswith('-color') else 'linear'
        image.with_suffix('.vtex').write_text(
            f'vice-texture-source 1\nid {identity("texture:"+image.stem)}\n'
            f'image "textures/{image.name}"\ncolor_space {space}\n')
    for name,(prefix,albedo,metal,roughness,normal_scale) in (MATERIALS | worker_materials).items():
        color,normal,orm=(f'{prefix}-color',f'{prefix}-normal',f'{prefix}-orm') if prefix else (
            'white','flat','data')
        if name in ('sign','receiving_board','shipping_label'):
            normal,orm='flat','data'
        if name in worker_materials:
            normal='worker-fabric-normal' if normal_scale else 'flat'
            orm='data'
        if name == 'asphalt' and raining:
            albedo,roughness=(.77,.80,.83),.64
        emission_texture=color
        emission='0 0 0\nemissive_intensity 0'
        if name == 'lamp':
            emission='1 .69 .28\nemissive_intensity 1.8'
        if name == 'fluorescent_tube':
            emission_texture='fluorescent-emission'
            emission='.90 1 .97\nemissive_intensity 3.4'
        (assets/'materials'/f'{name}.vmat').write_text(
            f'vice-render-material 4\nid {identity("material:"+name)}\n'
            'shader "shaders/vice_gpu_pbr_surface.hlsl"\n'
            'vertex vice_gpu_pbr_vs\nfragment vice_gpu_pbr_fs\n'
            f'base_color {fields(albedo)} 1\nmetallic {metal}\nroughness {roughness}\n'
            f'base_color_texture {identity("texture:"+color)}\n'
            f'normal_texture {identity("texture:"+normal)}\n'
            f'orm_texture {identity("texture:"+orm)}\n'
            f'emissive_texture {identity("texture:"+emission_texture)}\n'
            f'normal_scale {normal_scale}\nemissive_color {emission}\n'
            'sampler linear linear linear repeat repeat repeat 6\n')


    water_fragment = 'vice_rain_water_surface_fs' if raining else 'vice_water_surface_fs'
    (assets/'materials'/'canal_water.vmat').write_text(
        f'vice-render-material 5\nid {identity("material:canal_water")}\n'
        f'shader "shaders/vice_surface_v3.hlsl"\nvertex vice_surface_vs\nfragment {water_fragment}\n'
        f'base_color .13 .115 .070 {0.52 if raining else 0.40}\nmetallic 0\n'
        f'roughness {0.19 if raining else 0.10}\n'
        f'base_color_texture {identity("texture:white")}\n'
        f'normal_texture {identity("texture:water-normal")}\n'
        f'orm_texture {identity("texture:data")}\n'
        f'emissive_texture {identity("texture:white")}\nnormal_scale {1.43 if raining else 1.12}\n'
        'emissive_color 0 0 0\nemissive_intensity 0\n'
        'sampler linear linear linear repeat repeat repeat 8\n')

    if raining or unified:
        (assets/'materials'/'rain_streaks.vmat').write_text(
            f'vice-render-material 5\nid {identity("material:rain_streaks")}\n'
            'shader "shaders/vice_surface_v3.hlsl"\nvertex vice_surface_vs\nfragment vice_surface_fs\n'
            'base_color .15 .21 .24 .27\nmetallic 0\nroughness 0.79\n'
            f'base_color_texture {identity("texture:white")}\n'
            f'normal_texture {identity("texture:flat")}\n'
            f'orm_texture {identity("texture:data")}\n'
            f'emissive_texture {identity("texture:white")}\n'
            'normal_scale 0\nemissive_color .26 .31 .36\nemissive_intensity .65\n'
            'sampler linear linear linear repeat repeat repeat 1\n')


def write_world(geometry,assets,rng,weather,ambience,canal=None):
    world=['vice-world-source 1','region 1 10 0 0 0 0 0 0 full none']
    for surface in sorted(geometry.vertices):
        world.extend(f'resource {identity(role+":"+surface)}' for role in ('mesh','material'))
    world.extend(f'resource {identity("sound:"+name)}' for name in ambience)
    if canal is None:
        world.append(f'resource {identity("canal-probe")}')
    else:
        world.extend(row for row in canal if row.startswith('resource '))
        world.extend(f'resource {runtime_id(index)}' for index in (0x38, 0x3a, 0x3b))

    def entity(name,position,components,pose=POSE):
        world.append(f'entity {identity(name)} spatial {fields(position)} 1 transform {pose} {components}')

    def visible(name,surface,position=(0,0,0),pose=POSE):
        if canal is not None and name == surface == 'asphalt':
            world.append(f'entity {runtime_id(0x36)} spatial {fields(position)} 1 transform {pose} '
                         f'resource render_mesh {identity("mesh:asphalt")} '
                         f'resource render_material {identity("material:asphalt")}')
            return
        entity(name,position,f'resource render_mesh {identity("mesh:"+surface)} '
               f'resource render_material {identity("material:"+surface)}',pose)

    palmsurfaces=('palm_bark','palm_fronds')
    stocksurfaces=('stock_leaves','stock_pot','stock_soil')
    coastsurfaces=tuple(f'coast_{part}_{variant}' for part in COAST_PARTS for variant in COAST_VARIANTS)
    for surface in sorted(geometry.vertices):
        if surface not in (*palmsurfaces,*stocksurfaces,*coastsurfaces,
                           'stock_leaves_distant','shrub','fern_0','fern_1','nursery_crate','rain_streaks','canal_water') and not surface.startswith('worker_'):
            visible(surface,surface)

    if canal is None:
        visible('canal_water','canal_water',WATER_CENTER)
        entity('canal-reflection',PROBE_CENTER,
               f'reflection_probe 48 12 8 14 10 enabled resource reflection_environment {identity("canal-probe")}')
    else:
        world.extend(row for row in canal if row.startswith('entity '))
    palms=[(-9.6,.01,2.7,1.08),(-11.8,0,-7.5,.90),(-6.28,0,-10.5,.78),
           (8.0,0,7.6,.92),(3.9,0,-20.5,.75),(25,0,-6.9,.73),
           (-25,0,-20,1.15),(-2.51,.132,-13.84,.48),
           (22,0,-61,1.12),(41,0,-62,.94),(46,0,-80,1.14),(56,0,-101,1.13),
           (33,0,-110,1.05),(-33,0,-98,.92)]
    for index,(x,y,z,size) in enumerate(palms):
        pose=fields((*orientation(rng.uniform(-3.14,3.14),0),size,size,size))
        if canal is not None and in_canal(x,z):
            continue
        for surface in palmsurfaces:
            visible(f'{surface}-{index}',surface,(x,y,z),pose)

    coast=[(-8.10,-2.98,1.52,1.4),(-11.5,-10.75,1.81,2.15),
           (-16.82,-16.30,1.72,-1.56),(-5.7,-22.72,1.58,-1.67),
           (29.8,-9.45,1.86,2.71),(34.4,-2.18,1.74,-.16)]
    # The far stands instance the nursery's textured meshes, sharing their
    # render geometry and BLAS rather than stamping duplicate source vertices.
    windbreaks = (
        (-17,-39,1.36),(-10,-42,1.31),(-6,-47,1.12),(8,-48,1.17),
        (13,-53,1.28),(19,-49,1.15),(28,-54,1.60),(34,-50,1.36),
        (38,-58,1.13),(45,-55,1.57),(57,-61,1.28),(67,-63,1.65),
        (76,-56,1.37),(88,-62,1.51),(102,-59,1.76),
        (43,-88,1.19),(51,-89,1.37),(61,-94,1.35),(69,-86,1.68),
        (81,-92,1.55),(96,-104,1.72),(114,-91,1.60),
        (13,-58,.93),(19,-57,1.31),(22,-53,1.34),(26,-58,1.51),
        (32,-58,1.08),(35,-60,1.29),(41,-55,1.43),(49,-62,1.21),
        (52,-56,1.47),(61,-59,1.38),(70,-56,1.17),(83,-56,1.33),
        (-46,-86,1.48),(-53,-91,1.74),(-61,-87,1.42),(-72,-92,1.63),
        (-84,-97,1.48),(-96,-92,1.68),(-109,-103,1.51),
        (-45,-58,1.39),(-54,-59,1.28),(-63,-54,1.53),(-74,-59,1.42),(-87,-55,1.62),
        (-32,-113,1.67),(-19,-118,1.42),(-13,-111,1.18),(-6,-120,1.43),
        (10,-114,1.28),(16,-120,1.60),(24,-111,1.45),(38,-121,1.58),
    )
    if canal is not None:
        horizon = Random(7231)
        west_windbreak = [(-83 + horizon.uniform(-2,2), z + horizon.uniform(-3,3), horizon.uniform(1.13,1.95))
                          for z in range(-150,33,8)]
        field_windbreak = [(x + horizon.uniform(-3,3), -149 + horizon.uniform(-4,4), horizon.uniform(1.14,2.2))
                           for x in range(-68,98,7)]
        east_windbreak = [(94 + horizon.uniform(-3,3), z + horizon.uniform(-2,2), horizon.uniform(1.0,1.72))
                          for z in range(-133,15,9)]
        windbreaks += tuple(west_windbreak + field_windbreak + east_windbreak)
    windbreak_rng = Random(792)
    coast.extend((x,z,size,windbreak_rng.uniform(-3.14,3.14)) for x,z,size in windbreaks)
    dense_windbreak = {
        (19,-49),(28,-54),(34,-50),(38,-58),(45,-55),(57,-61),
        (43,-88),(51,-89),(61,-94),(-6,-120),(10,-114),(24,-111),(38,-121),
    }
    for index,(x,z,size,angle) in enumerate(coast):
        pose=fields((*orientation(angle,0),size,size,size))
        variant='near' if index==0 or (x,z) in dense_windbreak else 'distant'
        if canal is not None and in_canal(x,z):
            continue
        for part in COAST_PARTS:
            surface=f'coast_{part}_{variant}'
            visible(f'{surface}-{index}',surface,(x,-.02,z),pose)
    fern_beds=[(-5.43,1.58,1.15),(-6.3,1.84,.91),(-7.04,.81,1.22),(-7.6,-2.2,1.16),
               (-8.46,-2.74,1.28),(-5.52,-4.33,.81),(-2.64,-11.82,.78),(4.85,-6.61,.81)]
    for index,(x,z,size) in enumerate(fern_beds):
        pose=fields((*orientation(rng.uniform(-3.14,3.14),0),size,size,size))
        surface=f'fern_{index%2}'
        visible(f'fern-clump-{index}',surface,(x,0,z),pose)
    rows_rng = Random(6420)
    for row in range(8):
        for plot,(z,count) in enumerate(((-86.3,8),(-99.1,6))):
            for item in range(count):
                x = 10 + 3.8*row + rows_rng.uniform(-.26,.26)
                depth = z + 1.21*(item-(count-1)/2) + rows_rng.uniform(-.17,.17)
                scale = rows_rng.uniform(.27,.43)
                pose = fields((*orientation(rows_rng.uniform(0,tau),0),scale,scale,scale))
                if canal is None or not in_canal(x,depth):
                    visible(f'propagation-{row}-{plot}-{item}','fern_1',(x,.07,depth),pose)
    for index,(x,y,z,angle) in enumerate(((-6.25,.063,-2.03,.13),(-6.25,.313,-2.04,.17),
                                         (-4.91,.68,-4.25,.28))):
        visible(f'nursery-crate-{index}','nursery_crate',(x,y,z),fields((*orientation(angle,0),1,1,1)))
    potted=[(-4.42,.066,-.64,1.73),(-5.06,.066,-1.22,1.16),(-5.53,.066,.42,1.28),
            (-7.15,.02,-9.53,1.25),(-8.21,.02,-9.35,1.00),(-3.89,.68,-3.68,1.20),
            (6.14,.04,-1.12,1.26),(6.78,.05,-1.74,.88)]
    for index,(x,y,z,size) in enumerate(potted):
        pose=fields((*orientation(rng.uniform(-3.14,3.14),0),size,size,size))
        for surface in stocksurfaces:
            mesh='stock_leaves_distant' if surface=='stock_leaves' and index>=3 else surface
            visible(f'{surface}-{index}',mesh,(x,y,z),pose)

    understorey=[(-2.60,-11.48,.73),(-2.39,-15.98,.89),(-3.85,-22.4,1.3),
                 (-1.4,-26.1,1.43),(33.6,-8.4,1.23),(-9.3,-34,1.22),(5.8,-38,1.10),
                 (3,-47,1.17),(-9,-59,.85),(-24,-64.8,.69),(-12,-64.6,.88),(7.7,-66.7,.65),
                 (12,-65.4,1.14),(27,-65.2,1.04),(30,-75.8,.91),(38,-76.3,.81),(8,-78,.70)]
    for index,(x,z,size) in enumerate(understorey):
        pose=fields((*orientation(rng.uniform(-3.14,3.14),0),size,size,size))
        if canal is None or not in_canal(x,z):
            visible(f'shrub-{index}','shrub',(x,0,z),pose)

    # Irregular lower canopy behind the towpaths, with open maintenance access.
    canal_shrubs = (
        (-8,-78.9,.78), (-11,-79.4,1.08), (-19,-80.0,.68), (-22,-79.1,.94),
        (-30,-78.7,1.21), (-38,-80.6,.82), (-41,-78.4,1.22), (-48,-81.0,1.28),
        (-57,-80.3,.95), (-61,-79.8,.98), (-71,-82.6,1.30), (-82,-82.3,1.34),
        (5.6,-63.1,.86), (8.3,-62.6,1.09), (10.7,-62.9,1.18), (13.2,-61.6,.89),
        (15.9,-63.7,.95), (19.3,-62.4,1.21), (22.5,-64.2,.76), (24.2,-62.3,1.19),
        (27.5,-63.0,1.17), (30.0,-61.8,.93), (34.0,-63.9,.98), (36.7,-62.6,1.04),
        (41.7,-63.5,1.19), (44.8,-62.7,.93), (50.3,-63.6,1.21), (55.1,-63.2,1.06),
        (-33,-63.9,.78), (-37,-63.1,1.05), (-44,-64.0,.95), (-52,-62.7,1.19),
        (-62,-64.1,.85), (-71,-62.3,1.35), (-82,-63.4,1.28),
    )
    for index, (x, z, scale) in enumerate(canal_shrubs):
        yaw = windbreak_rng.uniform(-tau, tau)
        pose = fields((*orientation(yaw, 0), scale, scale, scale))
        if canal is None:
            visible(f'canal-shrub-{index}', 'shrub', (x, -.025, z), pose)

    worker_pose=fields((*orientation(-.55,0),1,1,1))
    for surface in sorted(geometry.vertices):
        if surface.startswith('worker_'):
            visible(surface,surface,(-4.76,.005,-2.95),worker_pose)
    if weather == 'rain' or canal is not None:
        for index, entity_id in enumerate(RAIN_BANDS):
            world.append(f'entity {entity_id} spatial -8.05 {index*4-4 if weather == "rain" else -40} 2.2 1 transform {POSE} '
                         f'resource render_mesh {identity("mesh:rain_streaks")} '
                         f'resource render_material {identity("material:rain_streaks")}')

    solid='rigid_box static 0.5 0.5 0.5 0 0 0 0 0 0 1 0 discrete solid'
    for name,pos,dimensions in (
        *((( 'yard-floor',(0,-.50,-21),(210,1,92)),
           ('field-floor',(0,-.50,-95),(210,1,40))) if canal is None else site_floor()),
        ('loading-awning',AWNING_BOX[:3],AWNING_BOX[3:]),
        ('receiving-roof',RECEIVING_ROOF[:3],RECEIVING_ROOF[3:]),
        ('west-wall',(5.5,2.6,-13),(.26,5.2,12)),
        ('east-wall',(30.5,2.6,-13),(.26,5.2,12)),
        ('back-wall',(18,2.6,-19),(25,5.2,.26)),
        ('loading-apron',(13.65,.11,-4.94),(19.1,.22,4.15)),
        ('apron-step',(13.65,.059,-2.64),(19.1,.115,.45)),
        ('receiving-floor',(16.2,.11,-9.58),(4.13,.22,5.76)),
        ('receiving-sill',(16.2,.19,-6.99),(3.8,.38,.46)),
        ('receiving-back',(16.2,1.69,-12.43),(4.18,3.38,.16)),
        ('receiving-west',(14.13,1.69,-9.70),(.13,3.38,5.46)),
        ('receiving-east',(18.27,1.69,-9.70),(.13,3.38,5.46)),
        ('receiving-rack',(15.47,1.39,-11.775),(1.90,2.34,.94)),
        ('receiving-dolly',(16.82,.85,-8.25),(.60,1.27,.55)),
        ('receiving-crate-stack',(17.60,.9,-10.99),(.75,1.35,1.60)),
        ('pot-display',(-5.83,.026,-.65),(2.75,.064,3.63)),
        ('display-bench',(-4.66,.33,-4.01),(1.31,.66,.90)),
        ('display-crates',(-6.25,.316,-2.03),(.55,.50,.46)),
        ('pump-cabinet',(5.08,.52,-13.6),(.77,.68,1.02)),
        ('planted-splitter',(-2.58,.066,-13.7),(2.03,.132,6.98)),
        *((('south-boundary',(0,1.7,16),(112,3.4,.40)),
           ('west-boundary',(WEST_LIMIT,1.7,-46),(.40,3.4,124)),
           ('east-boundary',(EAST_LIMIT,1.7,-46),(.40,3.4,124)),
           *canal_colliders()) if canal is None else surrounding_land()),
    ):
        entity(name,pos,solid,fields((0,0,0,1,*dimensions)))
    for x,width in ((6.8,2.6),(10,4),(13.1,1.55),(19.2,1.55),(26.1,8.8)):
        entity(f'facade-{x}',(x,1.54,-7),solid,fields((0,0,0,1,width,3.09,.29)))

    x,z,yaw,pitch=-8.05,2.2,-.64,-.035
    world.append(f'entity {PLAYER} spatial {x} 0 {z} 1 transform {POSE} '
                 'character 1.8 0.3 70 100 0.872664626 0.4 0.5 0 0 0 0 0 0 0')
    camera=fields((*orientation(yaw,pitch),1,1,1))
    world.append(f'entity {CAMERA} spatial {x} 1.6 {z} 1 transform {camera} '
                 'camera perspective 47 0.05 205 primary' +
                 (f' resource sky_environment {runtime_id(0x3a)}' if canal is not None else ''))
    profile = SITE_DAYLIGHT if canal is not None else WEATHER[weather]
    if profile.sun_uv:
        u,v = profile.sun_uv
        longitude=(u-.5)*360-profile.rotation
        elevation=90-v*180
        sun_color=fields(channel/profile.sun_rgb[0] for channel in profile.sun_rgb)
        sun_intensity=profile.sun_rgb[0]*profile.sky_intensity
        sun_pose=fields((*orientation(radians(90-longitude),radians(-elevation)),1,1,1))
        if canal is None:
            entity('sun',(0,10,0),f'light directional {sun_color} {sun_intensity:.6g} enabled',sun_pose)
        else:
            world.append(f'entity {runtime_id(0x35)} spatial 0 10 0 1 transform {sun_pose} '
                         f'light directional {sun_color} {sun_intensity:.6g} enabled')
    entity('loading-bay-light',(16.2,3.24,-5.15),'light point 1 .68 .30 3.2 4.5 enabled')
    entity('receiving-front-light',(16.20,3.03,-8.08),'light point .87 .96 1 5.3 5.1 enabled')
    entity('receiving-stock-light',(16.20,3.03,-10.82),'light point .94 1 .90 5.0 5.0 enabled')
    for name,(position,gain,reference_distance,max_distance) in ambience.items():
        component = (f'audio_emitter {identity("sound:"+name)} 0 {gain} 1 '
                     f'{reference_distance} {max_distance} 1')
        if canal is not None and name == 'rain-concrete':
            world.append(f'entity {runtime_id(0x34)} spatial {fields(position)} 1 transform {POSE} '
                         f'audio_emitter {identity("sound:"+name)} 0 0 1 '
                         f'{reference_distance} {max_distance} 0 1')
        else:
            entity(name,position,component+' 1')
    (assets/'worlds'/('nursery.vworld' if canal is None else 'redland.vworld')).write_text('\n'.join(world)+'\n')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--engine-source',type=Path,required=True)
    parser.add_argument('--source-dir',type=Path,default=LAB/'source')
    parser.add_argument('--weather',choices=WEATHER,default='day')
    parser.add_argument('--canal-export',type=Path,help='Cook the single Redland World using the canal-site export')
    args=parser.parse_args()
    unified = args.canal_export is not None
    if unified and args.weather != 'day':
        parser.error('The unified World starts in daylight and switches weather in game')
    raining = args.weather == 'rain'
    assets=LAB/('world-assets' if unified else 'rain-assets' if raining else 'assets')
    if unified and assets.exists():
        shutil.rmtree(assets)
    prepare(args.source_dir,args.engine_source,assets,args.weather,unified)
    ambience = AMBIENCE | ({'rain-concrete': ((0,2,-26),.41,22,100)} if raining or unified else {})
    for name in ('damp','hedge_bark','hedge_leaves','grove_bark','grove_leaves'):
        (assets/'meshes'/f'{name}.vmesh').unlink(missing_ok=True)
        (assets/'materials'/f'{name}.vmat').unlink(missing_ok=True)
    geometry=Geometry()
    rng=Random(30126)
    grounds(geometry,rng,unified)
    if unified:
        surrounding_land(geometry)
    else:
        canal_details(geometry)
    if raining or unified:
        rain_mesh(geometry)
    packing_house(geometry)
    receiving(geometry,args.source_dir)
    shade_house(geometry,rng)
    utility(geometry)
    palm_meshes(geometry,args.source_dir/'palm.glb')
    potted_meshes(geometry,args.source_dir)
    shrub_mesh(geometry,args.source_dir/'shrub-opacity.png')
    for variant in COAST_VARIANTS:
        coastal_tree(geometry,args.source_dir,variant)
    ferns(geometry,args.source_dir)
    display_crate(geometry,args.source_dir)
    water_normals(assets/'textures'/'water-normal.png')
    worker_materials=worker(geometry,args.source_dir/'nursery-worker.glb',assets/'textures')
    geometry.write(assets/'meshes',identity)
    write_sign(assets,args.source_dir)
    write_ambience(assets,ambience)
    write_arrival_road(assets,args.source_dir,raining)
    write_planting_ground(assets,args.source_dir)
    write_materials(assets,worker_materials,raining,unified)
    canal = import_canal(args.canal_export,assets) if unified else None
    write_world(geometry,assets,rng,args.weather,ambience,canal)
    profile = SITE_DAYLIGHT if unified else WEATHER[args.weather]
    sun_disk = f'lighting_sun_disk {fields(profile.sun_uv)} 1.15\n' if profile.sun_uv else ''
    daylight = runtime_id(0x3a) if unified else identity("daylight")
    (assets/'environment'/'daylight.venv').write_text(
        f'vice-environment 1\nid {daylight}\n'
        f'image "environment/{profile.panorama}"\ncolor_space linear\nscope global\n'
        f'intensity {profile.sky_intensity}\nbackground_intensity {profile.sky_intensity}\n'
        f'rotation_degrees {profile.rotation}\n{sun_disk}'
        f'irradiance_size 48 24\nspecular_size {"1024 512" if unified else "2048 1024"}\n'
        'specular_mips 10\nbrdf_lut_size 96\nsamples 24\n')
    if unified:
        rain = WEATHER['rain']
        (assets/'environment'/'overcast.venv').write_text(
            f'vice-environment 1\nid {runtime_id(0x3b)}\n'
            f'image "environment/{rain.panorama}"\ncolor_space linear\nscope global\n'
            f'intensity {rain.sky_intensity}\nbackground_intensity {rain.sky_intensity}\n'
            f'rotation_degrees {rain.rotation}\nirradiance_size 48 24\nspecular_size 1024 512\n'
            'specular_mips 9\nbrdf_lut_size 96\nsamples 24\n')
        dry_road = (assets/'materials/asphalt.vmat').read_text()
        (assets/'materials/wet-road.vmat').write_text(
            dry_road.replace(str(identity('material:asphalt')), runtime_id(0x38))
            .replace('base_color 1 1 1 1', 'base_color .77 .80 .83 1')
            .replace('roughness 0.99', 'roughness 0.64'))
        prepare_site_textures(assets)
        print(LAB/'redland.viceproj')
        return
    reflection = assets/'environment'/'canal-probe.hdr'
    reflection.write_bytes(gzip.decompress((LAB/'art'/f'canal-probe-{args.weather}.hdr.gz').read_bytes()))
    reflection.with_suffix('.venv').write_text(
        f'vice-environment 1\nid {identity("canal-probe")}\n'
        'image "environment/canal-probe.hdr"\ncolor_space linear\nscope local_probe\n'
        'intensity 1\nrotation_degrees 0\nirradiance_size 32 16\n'
        'specular_size 1024 512\nspecular_mips 10\nbrdf_lut_size 96\nsamples 32\n')
    print(f'{len(geometry.vertices)} meshes, {sum(map(len,geometry.triangles.values())):,} source triangles')
    print(LAB/('rain.viceproj' if raining else 'nursery.viceproj'))


if __name__=='__main__':
    main()
