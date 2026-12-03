"""Prepare the committed Redland art recipe for the pinned VICE project cooker."""
import argparse
import gzip
import json
from math import cos, sin
from pathlib import Path
from random import Random
import shutil
import subprocess
from uuid import UUID, uuid5

from tools.prepare_gravel import acquire
from .geometry import Geometry, fields
from .nursery import grounds, packing_house, receiving, shade_house, utility
from .plants import broadleaf, palm_meshes, potted_meshes, shrub_mesh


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


# Scalar colors are linear reflectance. Scanned albedo is decoded as sRGB.
# Each row sets the source map group, base color, metalness, roughness and normal strength.
MATERIALS = {
    'asphalt': ('road',(1,1,1),0,.84,.80),
    'damp': ('road',(.75,.82,.83),0,.28,.30),
    'grass': ('grass',(1,1,1),0,1,.76),
    'shoulder': ('concrete',(1,1,1),0,1,.90),
    'stucco': ('plaster',(1,.97,.91),0,.90,.62),
    'base': ('concrete',(1,.94,.81),0,1,.78),
    'wood': ('wood',(1,.89,.76),0,1,.82),
    'palm_bark': ('bark',(1,1,1),0,1,.78),
    'metal': (None,(.68,.70,.69),.24,.48,0),
    'roof': (None,(.16,.29,.245),.48,.30,0),
    'glass': (None,(.07,.15,.17),.64,.15,0),
    'yellow': (None,(.76,.39,.035),.07,.39,0),
    'sign': ('sign',(1,1,1),0,.58,0),
    'stock_leaves': ('plant-leaves',(1,1,1),0,.98,.55),
    'stock_pot': ('plant-pot',(1,1,1),0,.76,.74),
    'stock_soil': ('bark',(.44,.36,.26),0,.98,.55),
    'hedge_bark': ('bark',(1,1,1),0,.88,.58),
    'hedge_leaves': (None,(.98,1,.96),0,.60,0),
    'grove_bark': ('bark',(1,1,1),0,.88,.54),
    'grove_leaves': (None,(.90,.99,.96),0,.66,0),
    'shrub': ('shrub',(.87,.97,.83),0,.89,.66),
    'striping': (None,(.64,.40,.10),0,.85,0),
    'wire': (None,(.061,.072,.069),.30,.68,0),
    'shade': (None,(.11,.17,.14),0,.89,0),
    'pot': (None,(.034,.043,.040),0,.63,0),
    'terra': (None,(.4,.135,.072),0,.72,0),
    'soil': ('bark',(.49,.41,.33),0,1,.58),
    'palm_fronds': (None,(.75,.95,.78),0,.71,0),
    'nursery_leaves': (None,(.91,1,.88),0,.48,0),
    'blades': (None,(.88,1,.72),0,.76,0),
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


def prepare(source,engine,asset_root):
    source.mkdir(parents=True,exist_ok=True)
    lock=json.loads((ROOT/'vice.lock.json').read_text())
    shader='assets/shaders/vice_gpu_pbr_surface.hlsl'
    contents=subprocess.check_output(['git','-C',str(engine.resolve(strict=True)),'show',
                                      f"{lock['revision']}:{shader}"])
    for folder in ('worlds','materials','meshes','textures','environment','shaders','audio'):
        (asset_root/folder).mkdir(parents=True,exist_ok=True)
    (asset_root/shader.removeprefix('assets/')).write_bytes(contents)
    for name,record in json.loads((LAB/'sources.json').read_text()).items():
        acquire(dict(record,name=name),source)
        if name.endswith('.png') and not name.endswith('-opacity.png'):
            install(source/name,asset_root/'textures'/name)
        if name.endswith('.hdr'):
            install(source/name,asset_root/'environment'/name)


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


def write_ambience(assets):
    audio=assets/'audio'
    for name in AMBIENCE:
        source=LAB/'art'/f'{name}.wav.gz'
        (audio/f'{name}.wav').write_bytes(gzip.decompress(source.read_bytes()))
        (audio/f'{name}.vsound').write_text(f'vice-sound 1\n{identity("sound:"+name)} "{name}.wav"\n')


def write_materials(assets):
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
    for name,(prefix,albedo,metal,roughness,normal_scale) in MATERIALS.items():
        color,normal,orm=(f'{prefix}-color',f'{prefix}-normal',f'{prefix}-orm') if prefix else (
            'white','flat','data')
        if name in ('sign','receiving_board','shipping_label'):
            normal,orm='flat','data'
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


def write_world(geometry,assets,rng):
    world=['vice-world-source 1','region 1 10 0 0 0 0 0 0 full none']
    for surface in sorted(geometry.vertices):
        world.extend(f'resource {identity(role+":"+surface)}' for role in ('mesh','material'))
    world.extend(f'resource {identity("sound:"+name)}' for name in AMBIENCE)

    def entity(name,position,components,pose=POSE):
        world.append(f'entity {identity(name)} spatial {fields(position)} 1 transform {pose} {components}')

    def visible(name,surface,position=(0,0,0),pose=POSE):
        entity(name,position,f'resource render_mesh {identity("mesh:"+surface)} '
               f'resource render_material {identity("material:"+surface)}',pose)

    palmsurfaces=('palm_bark','palm_fronds')
    hedgesurfaces=('hedge_bark','hedge_leaves')
    stocksurfaces=('stock_leaves','stock_pot','stock_soil')
    for surface in sorted(geometry.vertices):
        if surface not in (*palmsurfaces,*hedgesurfaces,*stocksurfaces,'shrub'):
            visible(surface,surface)

    palms=[(-9.6,.01,2.7,1.08),(-11.8,0,-7.5,.90),(-6.28,0,-10.5,.78),
           (8.0,0,7.6,.92),(3.9,0,-20.5,.75),(25,0,-6.9,.73),
           (-25,0,-20,1.15),(-2.51,.132,-13.84,.48)]
    for index,(x,y,z,size) in enumerate(palms):
        pose=fields((*orientation(rng.uniform(-3.14,3.14),0),size,size,size))
        for surface in palmsurfaces:
            visible(f'{surface}-{index}',surface,(x,y,z),pose)

    groves=[(-18,-10,1.23),(-24,-16,1.27),(-24,-5,1.39),(-9.1,-26,1.12),
            (-9.3,-34,1.22),(5.8,-38,1.10),(3,-47,1.17),(-2,-49,1.08),
            (-13,-37,1.23),(34,-8,1.57)]
    for index,(x,z,size) in enumerate(groves):
        pose=fields((*orientation(rng.uniform(-3.14,3.14),0),size,size,size))
        for surface in hedgesurfaces:
            visible(f'{surface}-{index}',surface,(x,-.03,z),pose)
    potted=[(-4.42,.066,-.64,1.73),(-5.06,.066,-1.22,1.16),(-5.53,.066,.42,1.28),
            (-7.15,.02,-9.53,1.25),(-8.21,.02,-9.35,1.00),(-3.89,.68,-3.68,1.20),
            (6.14,.04,-1.12,1.26),(6.78,.05,-1.74,.88)]
    for index,(x,y,z,size) in enumerate(potted):
        pose=fields((*orientation(rng.uniform(-3.14,3.14),0),size,size,size))
        for surface in stocksurfaces:
            visible(f'{surface}-{index}',surface,(x,y,z),pose)

    understorey=[(-2.60,-11.48,.73),(-2.39,-15.98,.89),(-3.85,-22.4,1.3),
                 (-1.4,-26.1,1.43),(33.6,-8.4,1.23)]
    for index,(x,z,size) in enumerate(understorey):
        pose=fields((*orientation(rng.uniform(-3.14,3.14),0),size,size,size))
        visible(f'shrub-{index}','shrub',(x,0,z),pose)

    solid='rigid_box static 0.5 0.5 0.5 0 0 0 0 0 0 1 0 discrete solid'
    for name,pos,dimensions in (
        ('floor',(0,-.50,-40),(210,1,145)),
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
        ('pump-cabinet',(5.08,.52,-13.6),(.77,.68,1.02)),
        ('planted-splitter',(-2.58,.066,-13.7),(2.03,.132,6.98)),
        ('north-boundary',(0,1.7,-58),(112,3.4,.40)),
        ('south-boundary',(0,1.7,16),(112,3.4,.40)),
        ('west-boundary',(-47,1.7,-20),(.40,3.4,72)),
        ('east-boundary',(43,1.7,-20),(.40,3.4,72)),
    ):
        entity(name,pos,solid,fields((0,0,0,1,*dimensions)))
    for x,width in ((6.8,2.6),(10,4),(13.1,1.55),(19.2,1.55),(26.1,8.8)):
        entity(f'facade-{x}',(x,1.54,-7),solid,fields((0,0,0,1,width,3.09,.29)))

    x,z,yaw,pitch=-5.05,3.12,-.69,.015
    world.append(f'entity {PLAYER} spatial {x} 0 {z} 1 transform {POSE} '
                 'character 1.8 0.3 70 100 0.872664626 0.4 0.5 0 0 0 0 0 0 0')
    camera=fields((*orientation(yaw,pitch),1,1,1))
    world.append(f'entity {CAMERA} spatial {x} 1.6 {z} 1 transform {camera} '
                 'camera perspective 51 0.05 165 primary')
    entity('sun',(0,10,0),'light directional 1 .82 .61 4.4 enabled',
           fields((*orientation(.71,-.29),1,1,1)))
    entity('loading-bay-light',(16.2,3.24,-5.15),'light point 1 .68 .30 3.2 4.5 enabled')
    entity('receiving-front-light',(16.20,3.03,-8.08),'light point .87 .96 1 5.3 5.1 enabled')
    entity('receiving-stock-light',(16.20,3.03,-10.82),'light point .94 1 .90 5.0 5.0 enabled')
    for name,(position,gain,reference_distance,max_distance) in AMBIENCE.items():
        entity(name,position,f'audio_emitter {identity("sound:"+name)} 0 {gain} 1 '
               f'{reference_distance} {max_distance} 1 1')
    (assets/'worlds'/'nursery.vworld').write_text('\n'.join(world)+'\n')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--engine-source',type=Path,required=True)
    parser.add_argument('--source-dir',type=Path,default=LAB/'source')
    args=parser.parse_args()
    assets=LAB/'assets'
    prepare(args.source_dir,args.engine_source,assets)
    geometry=Geometry()
    rng=Random(30126)
    grounds(geometry,rng)
    packing_house(geometry)
    receiving(geometry,args.source_dir)
    shade_house(geometry,rng)
    utility(geometry)
    palm_meshes(geometry,args.source_dir/'palm.glb')
    potted_meshes(geometry,args.source_dir)
    shrub_mesh(geometry,args.source_dir/'shrub-opacity.png')
    broadleaf(geometry,rng)
    backdrop=Geometry()
    broadleaf(backdrop,rng,branches_count=8,leaves_count=7,leaf_scale=2.35)
    for depth in (-44,-55):
        for x in range(-40,52,4):
            base_height=-1.35 if depth == -44 else -.36
            position=(x+rng.uniform(-1.4,1.4),base_height,depth+rng.uniform(-1.8,1.8))
            rotation,size=rng.uniform(-3.14,3.14),rng.uniform(.95,1.64)
            geometry.stamp(backdrop,'hedge_bark','grove_bark',position,rotation,size)
            geometry.stamp(backdrop,'hedge_leaves','grove_leaves',position,rotation,size)
    for x,z,sz in ((37,-11,1.8),(34,-15,1.72),(41,-7,1.45),(44,-22,1.5)):
        geometry.stamp(backdrop,'hedge_bark','grove_bark',(x,0,z),.49,sz)
        geometry.stamp(backdrop,'hedge_leaves','grove_leaves',(x,0,z),.49,sz)

    geometry.write(assets/'meshes',identity)
    write_sign(assets,args.source_dir)
    write_ambience(assets)
    write_materials(assets)
    write_world(geometry,assets,rng)
    (assets/'environment'/'daylight.venv').write_text(
        f'vice-environment 1\nid {identity("daylight")}\n'
        'image "environment/morning.hdr"\ncolor_space linear\nscope global\n'
        'intensity .49\nbackground_intensity .57\nrotation_degrees 112\n'
        'irradiance_size 48 24\nspecular_size 2048 1024\nspecular_mips 10\n'
        'brdf_lut_size 96\nsamples 24\n')
    print(f'{len(geometry.vertices)} meshes, {sum(map(len,geometry.triangles.values())):,} source triangles')
    print(LAB/'nursery.viceproj')


if __name__=='__main__':
    main()
