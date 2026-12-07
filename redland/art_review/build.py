"""Assemble the offline Redland canal art review inside the existing crossing footprint."""
import argparse
from math import sin, tau
from pathlib import Path
from random import Random
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import bpy
from mathutils import Matrix, Vector
from mathutils.noise import noise

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--assets', type=Path, required=True)
parser.add_argument('--output', type=Path)
parser.add_argument('--canal-site', action='store_true', help='Build the canal for the shared Redland World')
parser.add_argument('--production-layout', action='store_true',
                    help='Use the separate production-art placement at the south bridge landing')
parser.add_argument('--blend', type=Path)
parser.add_argument('--size', type=int, default=1440)
parser.add_argument('--samples', type=int, default=96)
parser.add_argument('--cpu', action='store_true')
parser.add_argument('--view', choices=('crossing', 'towpath'), default='crossing')
args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
if args.output is None and args.blend is None:
    parser.error('Provide --blend, --output, or both')
if args.production_layout and not args.canal_site:
    parser.error('--production-layout requires --canal-site')
assets = args.assets.resolve()
rng = Random(95)
scene = bpy.context.scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)


def material(name, color=(.5,.5,.5), roughness=.6, metal=0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    shader = tree.nodes['Principled BSDF']
    shader.inputs['Base Color'].default_value = (*color, 1)
    shader.inputs['Roughness'].default_value = roughness
    shader.inputs['Metallic'].default_value = metal
    return mat, tree, shader


def image_node(tree, file, linear=False):
    node = tree.nodes.new('ShaderNodeTexImage')
    node.image = bpy.data.images.load(str(file), check_existing=True)
    if linear:
        node.image.colorspace_settings.name = 'Non-Color'
    return node


def surface_inputs(tree, material_dir, tile, coords):
    mapping = tree.nodes.new('ShaderNodeVectorMath')
    mapping.operation = 'SCALE'
    mapping.inputs['Scale'].default_value = 1/tile
    tree.links.new(coords, mapping.inputs[0])
    nodes = [image_node(tree, assets/material_dir/(kind+'.jpg'), linear)
             for kind,linear in [('Diffuse',False),('Rough',True),('nor_gl',True)]]
    for node in nodes:
        tree.links.new(mapping.outputs[0], node.inputs[0])
    return [node.outputs['Color'] for node in nodes]


def mapped_material(name, source, scale):
    mat, tree, shader = material(name)
    coords = tree.nodes.new('ShaderNodeTexCoord').outputs['UV']
    color, rough, normals = surface_inputs(tree, source, scale, coords)
    normal = tree.nodes.new('ShaderNodeNormalMap')
    tree.links.new(normals, normal.inputs['Color'])
    for output, key in [(color,'Base Color'),(rough,'Roughness'),(normal.outputs[0],'Normal')]:
        tree.links.new(output, shader.inputs[key])
    return mat


def damp_concrete():
    mat=mapped_material('Pitted cast concrete with capillary staining','dirty_concrete',3)
    tree=mat.node_tree
    shader=tree.nodes['Principled BSDF']
    position=tree.nodes.new('ShaderNodeNewGeometry').outputs['Position']
    axes=tree.nodes.new('ShaderNodeSeparateXYZ')
    tree.links.new(position,axes.inputs[0])
    flecks=tree.nodes.new('ShaderNodeTexNoise')
    flecks.inputs['Scale'].default_value=3.0
    tree.links.new(position,flecks.inputs['Vector'])
    height=tree.nodes.new('ShaderNodeMath')
    height.operation='MULTIPLY_ADD'
    tree.links.new(flecks.outputs['Fac'],height.inputs[0])
    height.inputs[1].default_value=.47
    tree.links.new(axes.outputs['Z'],height.inputs[2])
    wetness=tree.nodes.new('ShaderNodeMapRange')
    wetness.interpolation_type='SMOOTHERSTEP'
    wetness.inputs['From Min'].default_value=.28
    wetness.inputs['From Max'].default_value=1.10
    wetness.inputs['To Min'].default_value=.79
    wetness.inputs['To Max'].default_value=0
    tree.links.new(height.outputs[0],wetness.inputs['Value'])
    stain=tree.nodes.new('ShaderNodeMixRGB')
    stain.blend_type='MULTIPLY'
    stain.inputs[2].default_value=(.47,.55,.45,1)
    color=shader.inputs['Base Color'].links[0].from_socket
    tree.links.new(wetness.outputs[0],stain.inputs[0])
    tree.links.new(color,stain.inputs[1])
    tree.links.new(stain.outputs[0],shader.inputs['Base Color'])
    return mat


def terrain_material():
    mat, tree, shader = material('Grass, limestone and service-lane soil')
    attrs = [(source, tile) for source,tile in (
        ('grass_ground',2.6),('brown_mud_rocks_01',2.3),('grass_path_3',1.2))]
    coords = tree.nodes.new('ShaderNodeTexCoord').outputs['UV']
    layers = [surface_inputs(tree,name,tile,coords) for name,tile in attrs]
    leaf_litter = surface_inputs(tree, 'leafy_grass', 2, coords)
    weight = tree.nodes.new('ShaderNodeVertexColor')
    weight.layer_name = 'Terrain weights'
    channels = tree.nodes.new('ShaderNodeSeparateColor')
    tree.links.new(weight.outputs['Color'], channels.inputs[0])
    outputs = []
    for a,b,c,litter in zip(*layers,leaf_litter):
        for mask, end in [(weight.outputs['Alpha'],litter),(channels.outputs['Red'],b),
                          (channels.outputs['Green'],c)]:
            mix = tree.nodes.new('ShaderNodeMixRGB')
            for plug,index in [(mask,0),(a,1),(end,2)]:
                tree.links.new(plug,mix.inputs[index])
            a=mix.outputs[0]
        outputs.append(a)
    normal = tree.nodes.new('ShaderNodeNormalMap')
    normal.inputs['Strength'].default_value = .72
    tree.links.new(outputs[2], normal.inputs['Color'])
    wet_color=tree.nodes.new('ShaderNodeMixRGB')
    wet_color.blend_type='MULTIPLY'
    wet_color.inputs[2].default_value=(.62,.69,.63,1)
    tree.links.new(channels.outputs['Blue'],wet_color.inputs[0])
    tree.links.new(outputs[0],wet_color.inputs[1])
    wet_roughness=tree.nodes.new('ShaderNodeMapRange')
    wet_roughness.inputs['To Min'].default_value=.98
    wet_roughness.inputs['To Max'].default_value=.62
    tree.links.new(channels.outputs['Blue'],wet_roughness.inputs['Value'])
    roughness=tree.nodes.new('ShaderNodeMath')
    roughness.operation='MULTIPLY'
    tree.links.new(outputs[1],roughness.inputs[0])
    tree.links.new(wet_roughness.outputs[0],roughness.inputs[1])
    for output,key in zip((wet_color.outputs[0],roughness.outputs[0],normal.outputs[0]),
                          ('Base Color','Roughness','Normal')):
        tree.links.new(output,shader.inputs[key])
    return mat


def mesh(name, verts, faces, mat, uv=None):
    source=bpy.data.meshes.new(name)
    source.from_pydata(verts,[],faces)
    source.update()
    if uv:
        coords=source.uv_layers.new(name='UVMap')
        for loop in source.loops:
            coords.data[loop.index].uv=uv(verts[loop.vertex_index])
    if mat:
        source.materials.append(mat)
    obj=bpy.data.objects.new(name,source)
    scene.collection.objects.link(obj)
    return obj


def building_piece(name, center, size, mat, bevel=.02):
    x,y,z=(s*.5 for s in size)
    verts=[(a*x,b*y,c*z) for a,b,c in ((-1,-1,-1),(-1,1,-1),(1,1,-1),(1,-1,-1),
                                         (-1,-1,1),(-1,1,1),(1,1,1),(1,-1,1))]
    faces=[(0,1,2,3),(7,6,5,4),(3,7,4,0),(1,5,6,2),(0,4,5,1),(2,6,7,3)]
    obj=mesh(name,verts,faces,mat)
    coords=obj.data.uv_layers.new(name='UVMap')
    for face in obj.data.polygons:
        axis=max(range(3), key=lambda i: abs(face.normal[i]))
        u,v=[a for a in range(3) if a!=axis]
        for idx in face.loop_indices:
            pt=verts[obj.data.loops[idx].vertex_index]
            coords.data[idx].uv=pt[u]+center[u],pt[v]+center[v]
    obj.location=center
    if bevel:
        mod=obj.modifiers.new('Construction arris','BEVEL')
        mod.width=bevel
        mod.segments=3
        mod.harden_normals=True
        obj.modifiers.new('Face weighting','WEIGHTED_NORMAL')
    return obj


def n(x,y,f):
    return noise(Vector((x*f,y*f,2.31)),noise_basis='PERLIN_ORIGINAL')


def ease(a,b,x):
    t=min(1,max(0,(x-a)/(b-a)))
    return t*t*(3-2*t)


def center(y):
    return .2*sin(.13*y)+.34*sin(.054*y+.8)


def bank_position(y, side):
    return center(y)+side*(3.45+.24*sin(.23*y+side)+.33*n(4,y,.16))


def lane(y):
    return bank_position(y,-1)-2.65+.27*sin(.21*y-.5)+.18*n(-5,y,.17)


def surface(x,y):
    side=-1 if x<center(y) else 1
    dry=(x-bank_position(y,side))*side
    crown=ease(-1.3,.90,dry)
    rough=.15*n(x,y,.62)+.08*n(x,y,1.65)+.19*n(x,y,.20)
    track=ease(.39,1.47,abs(x-lane(y))) if side<0 else 1
    rut = .055*wheelline(x,y) if side<0 else 0
    rear_berm=.68*ease(39,47,y)*(1-ease(50,53,y))*ease(.70,2.4,dry)
    bank=-1.22+1.88*crown + rough*(.17+.83*track)-.025*(1-track)-rut+rear_berm
    # The bridge screens the canal beyond the art section. A set-back meadow
    # supplies real occlusion behind the tree trunks from both review cameras.
    far=ease(48,75,y)
    meadow=.58+.49*n(x,y,.045)+.26*n(x,y,.10)+.18*n(x,y,.24)
    height = bank+(meadow-bank)*far
    if args.canal_site:
        edge = ease(17,22,abs(x))
        end = max(1-ease(-7,-2,y), ease(44,53,y))
        height += (.625-height)*max(edge,end)
    return height


def wheelline(x,y):
    half_track=.56+.06*n(x,y,.47)
    return 1-ease(.13,.34,abs(abs(x-lane(y))-half_track))


def make_ground():
    # Fine terrain tessellation follows the shore. The spacing grows landward and into the distance.
    distances=(-22,-15,-10,-8.5,-7.5,-7.15,-6.92,-6.68,-6.45,-6.24,-6.04,-5.84,-5.63,
               -5.42,-5.19,-4.96,-4.72,-4.48,-4.25,-4,-3.75,-3.5,-3.25,-3,
               -2.75,-2.5,-2.2,-1.7,-1.1,0,1.1,1.7,2.2,2.5,2.75,3,3.25,3.5,3.75,4,
               4.25,4.5,4.75,5,5.4,6,7,8.5,10,15,22)
    length=[-7+i*.35 for i in range(171)]+[53.3+i*1.05 for i in range(40)]
    if args.canal_site:
        length = [-7 + i * .3 for i in range(201)]
    verts,faces,weights=[],[],[]
    for y in length:
        for distance in distances:
            side=-1 if distance<0 else 1
            x=center(y)+distance+(bank_position(y,side)-center(y)-3.45*side)*min(1,abs(distance)/3.45)
            if args.canal_site:
                x = distance + (x-distance)*(1-ease(13,22,abs(distance)))
            else:
                x *= 1+.031*max(0,y-50)
            z=surface(x,y)
            soil = 1-ease(.22,.74,z+.22*n(x,y,1.1))
            path = 0
            if distance<0 and y<47:
                verge=ease(.87,1.44,abs(x-lane(y))+.24*n(x,y,.81)+.12*n(x,y,1.87))
                path=(1-verge)*(.29+.70*wheelline(x,y))
            if args.canal_site:
                # The nursery driveway crosses both banks at the bridge station.
                approach = (1-ease(1.15,1.53,abs(y-28)))*ease(3.9,4.85,abs(x))
                path=max(path, approach)
            litter=ease(-.21,.30,n(x,y,.46)+.67*n(x,y,.14))
            verts.append((x,y,z))
            weights.append((soil,path,1-ease(.025,.43,z),litter))
    width=len(distances)
    for i in range(len(length)-1):
        for j in range(width-1):
            a=i*width+j
            faces.append((a,a+1,a+width+1,a+width))
    ground=mesh('Continuous cut bank and towpath',verts,faces,terrain_material(),lambda p:p[:2])
    attr=ground.data.color_attributes.new(name='Terrain weights',type='FLOAT_COLOR',domain='POINT')
    attr.data.foreach_set('color',[k for row in weights for k in row])
    for face in ground.data.polygons: face.use_smooth=True


def import_library(name, *, assembly=False):
    before=set(bpy.data.objects)
    glb=assets/(name+'.glb')
    file=glb if glb.is_file() else assets/name/(name+'_1k.gltf')
    if name=='bald-cypress':
        member='cypress/cypress.glb'
        with TemporaryDirectory(prefix='redland-cypress-') as unpacked, ZipFile(assets/'cypress.zip') as archive:
            model=Path(unpacked)/'cypress.glb'
            model.write_bytes(archive.read(member))
            bpy.ops.import_scene.gltf(filepath=str(model))
    else:
        bpy.ops.import_scene.gltf(filepath=str(file))
    added=set(bpy.data.objects)-before
    items=[obj for obj in sorted(added,key=lambda obj:obj.name) if obj.type=='MESH']
    library=[]
    for obj in items:
        matrix=obj.matrix_world.copy()
        if not assembly:
            matrix.translation=Vector((0,0,0))
        data=obj.data
        data.transform(matrix,shape_keys=True)
        if name in ('coast_rocks_05','jacaranda_tree','tree_small_02'):
            lo=min(v.co.z for v in data.vertices)
            data.transform(Matrix.Translation((0,0,-lo)))
        library.append((obj.name,data))
    for obj in added:
        bpy.data.objects.remove(obj,do_unlink=True)
    return library


def crown_transmission(mat):
    tree=mat.node_tree
    shader=tree.nodes['Principled BSDF']
    leaf=tree.nodes.new('ShaderNodeMixShader')
    leaf.inputs[0].default_value=.18
    translucent=tree.nodes.new('ShaderNodeBsdfTranslucent')
    translucent.inputs['Color'].default_value=shader.inputs['Base Color'].default_value
    tree.links.new(shader.outputs[0],leaf.inputs[1])
    tree.links.new(translucent.outputs[0],leaf.inputs[2])
    tree.links.new(leaf.outputs[0],tree.nodes['Material Output'].inputs[0])


def opacity(material_name, library_dir):
    mat=bpy.data.materials[material_name]
    tree=mat.node_tree
    image=image_node(tree,next((assets/library_dir).glob('opacity.*')),True)
    shader=tree.nodes['Principled BSDF']
    source=shader.inputs['Base Color'].links[0].from_socket
    # The glTF JPEG fallback includes black outside the scanned silhouette.
    # Key the same albedo sample before the explicit transparency mix.
    luminance=tree.nodes.new('ShaderNodeRGBToBW')
    cutoff=tree.nodes.new('ShaderNodeMath')
    cutoff.operation='GREATER_THAN'
    cutoff.inputs[1].default_value=.012
    tree.links.new(source,luminance.inputs[0])
    tree.links.new(luminance.outputs[0],cutoff.inputs[0])
    coverage=tree.nodes.new('ShaderNodeMath')
    coverage.operation='MULTIPLY'
    tree.links.new(cutoff.outputs[0],coverage.inputs[0])
    tree.links.new(image.outputs['Color'],coverage.inputs[1])
    alpha=shader.inputs['Alpha']
    for connection in list(alpha.links):
        tree.links.remove(connection)
    alpha.default_value=1
    translucence=tree.nodes.new('ShaderNodeBsdfTranslucent')
    tree.links.new(source,translucence.inputs['Color'])
    leaf=tree.nodes.new('ShaderNodeMixShader')
    leaf.inputs[0].default_value=.24
    tree.links.new(shader.outputs[0],leaf.inputs[1])
    tree.links.new(translucence.outputs[0],leaf.inputs[2])
    transparent=tree.nodes.new('ShaderNodeBsdfTransparent')
    mix=tree.nodes.new('ShaderNodeMixShader')
    tree.links.new(coverage.outputs[0],mix.inputs[0])
    tree.links.new(transparent.outputs[0],mix.inputs[1])
    tree.links.new(leaf.outputs[0],mix.inputs[2])
    tree.links.new(mix.outputs[0],tree.nodes['Material Output'].inputs[0])
    mat.surface_render_method='DITHERED'


def place(label, data, x,y,z, angle, scale, lean=0):
    obj=bpy.data.objects.new(label,data)
    scene.collection.objects.link(obj)
    obj.location=(x,y,z)
    obj.rotation_euler=(0,lean,angle)
    obj.scale=scale if isinstance(scale,tuple) else (scale,)*3
    return obj


def plant_assembly(parts, label, placements):
    top=max(v.co.z for _,part in parts for v in part.vertices)
    ground=min(v.co.z for _,part in parts for v in part.vertices)
    for x,y,height,angle in placements:
        scale=height/(top-ground)
        for name,part in parts:
            place(f'{label} {name}',part,x,y,surface(x,y)-ground*scale-.025,angle,scale)


def populate():
    rock=import_library('coast_rocks_05')[0][1]
    palms=import_library('royal-palm', assembly=True)
    cypress=import_library('bald-cypress', assembly=True)
    crown_transmission(bpy.data.materials['Royal palm leaflets, deep green'])
    understory=import_library('tree_small_02')[0][1]
    opacity('tree_small_02_leaves','tree_small_02')
    shrubs=import_library('shrub_04')
    opacity(shrubs[0][1].materials[0].name,'shrub_04')
    weeds=import_library('weed_plant_02')
    for name in sorted({part.materials[0].name for _,part in weeds}):
        opacity(name,'weed_plant_02')
    tree=import_library('jacaranda_tree')[0][1]
    opacity('jacaranda_tree_leaves','jacaranda_tree')
    grass=import_library('grass_bermuda_01')
    opacity(grass[0][1].materials[0].name,'grass_bermuda_01')
    medium=import_library('grass_medium_02')
    opacity(medium[0][1].materials[0].name,'grass_medium_02')
    ferns=import_library('fern_02')
    opacity(ferns[0][1].materials[0].name,'fern_02')
    branches=import_library('dry_branches_medium_01')
    roots=import_library('root_cluster_01')[0][1]
    seedlings=[data for name,data in grass if 'seedling' in name]
    bermuda=[data for name,data in grass if 'small' in name or 'medium' in name]
    for x,y,s,az in [(-11.5,4.5,.5,.8),(13.6,13,.52,-.6),(-10.2,22,.48,1.5),
                     (12.5,36,.64,2.8),(-7.5,41,.57,3.2),(8.1,48,.69,.1),
                     (-16.5,48,.65,2.1),(17.0,50,.65,.15),
                     (-4.8,48,.46,2.9),(2.6,52,.55,3.3),(-12.1,43,.35,2.1)]:
        place('Jacaranda canopy',tree,x,y,surface(x,y)-.035,az,s)
    # Move the full imported assembly off the southbound walk line. The
    # production position uses the same surface query as the other palms.
    landing_palm_y = 33.2 if args.production_layout else 27.6
    plant_assembly(palms, 'Royal palm',(
        (9.7,32.2,8.8,1.45),(12.8,37,11.0,2.28),(-10.0,landing_palm_y,8.6,2.1),
        (6.3,42,12.4,1.5),(-12.5,46,13.2,4.0),(14.9,46,11.9,3.)))
    plant_assembly(cypress, 'Bald cypress',(
        (-4.38,33.4,7.6,1.82),(4.7,41.0,9.4,.36),(-4.70,47.5,8.3,4.0)))
    # Stagger the back edge within the existing set. Mixed low and tall crowns
    # screen the far end of the earthwork while preserving gaps above the canal.
    deep=Random(634)
    for x,y,size in [(-18,41,.98),(-16,46,1.42),(-12,45,.88),(-8.3,50,1.25),
                     (-5.6,45,1.37),(-3.9,51,1.03),(-1.9,51,1.24),(1.7,52,1.26),
                     (3.8,47,1.06),(6.7,50,1.33),(8.8,38,1.15),(12.9,39,1.47),
                     (15.7,35,1.20),(17.5,28,1.37),(16.2,46,1.25),(19.3,49,1.30),
                     (-9.9,10,1.04),(-10.6,13,.86),(8.1,12.3,.73),(10.8,15.4,1.14)]:
        place('Broadleaf understory tree',understory,x,y,surface(x,y)-.07,
              deep.random()*tau,size)
    # Half-buried copies retain only the naturally uneven foliage below the tree line.
    # These close the views between trunks without extending terrain past the crossing set.
    for x,y,scale in [(-17,42,.82),(-14,40,1.08),(-11.7,42,.83),(-9.4,44,1.30),
                      (-7.4,41,1.04),(-5.87,43,1.16),(-3.4,48,.83),(-2,49,1.19),
                      (.3,52,.95),(2.7,51,1.06),(4.3,44,.84),(6.4,43,1.19),
                      (8.6,48,1.19),(11.0,47,.86),(13.1,45,1.24),(15.6,41,1.08),
                      (17.1,34,1.26),(19.3,32,1.22),(20.5,28,1.3),(21.1,26,1.16)]:
        place('Low scrub canopy',understory,x,y,surface(x,y)-1.86*scale,
              deep.random()*tau,(scale*1.18,scale*1.27,scale))
    # Distant canopy is scenic geometry inside Redland, with no route extension.
    for x,y,scale in [(-28,65,.72),(-20,66,.63),(-14,71,.76),(-8,68,.54),(-1,72,.65),
                      (4,65,.72),(13,70,.69),(19,65,.61),(27,65,.78),(32,70,.80),
                      (-31,87,.73),(-21,84,.8),(-11,81,.55),(-4,88,.66),(8,85,.67),
                      (20,87,.71),(31,85,.75),(43,83,.74)]:
        place('Distant mixed tree line',tree,x,y,surface(x,y)-.045,deep.random()*tau,scale)
        px=x+deep.uniform(-3,3)
        py=y-deep.uniform(2,7)
        place('Distant understory foliage',understory,px,py,surface(px,py)-.16,
              deep.random()*tau,deep.uniform(.91,1.76))
    # Leafy understory is absent from the maintained wheel tracks and deck.
    for x,y,radius in [(-8.3,1.2,1.2),(-7.9,7.7,1.35),(-8.4,14,1.55),
                       (-8.4,20,1.23),(5.5,3.7,1.22),(6.0,8.8,1.60),
                       (5.4,12.7,1.07),(5.6,23,1.01),(8.8,35,2.1),
                       (-6.4,33,1.8),(-4.7,44,2.8),(4.4,48,2.55),(14.7,24.3,1.85)]:
        for _ in range(16):
            px=x+deep.uniform(-radius,radius)
            py=y+deep.uniform(-radius,radius)
            if surface(px,py)<.38 or (px<0 and abs(px-lane(py))<1.17):
                continue
            for _ in range(3):
                branch=place('Waxyleaf shrub branch',shrubs[0][1],
                             px+deep.uniform(-.13,.13),py+deep.uniform(-.13,.13),surface(px,py)-.025,
                             deep.random()*tau,deep.uniform(1.0,1.75),deep.uniform(-.70,-.24))
                branch.rotation_euler.x+=deep.uniform(-.18,.22)
    for _ in range(1700):
        y=deep.uniform(-4,20)
        side=deep.choice((-1,1))
        x=bank_position(y,side)+side*deep.uniform(.40,4.2)
        if side<0 and (wheelline(x,y)>.13 or abs(x-lane(y))<.21 and deep.random()<.46):
            continue
        z=surface(x,y)
        if z<.15 or deep.random()>.50+n(x,y,.47)*.44:
            continue
        place('Broadleaf ground cover',deep.choice(weeds)[1],x,y,z-.009,
              deep.random()*tau,deep.uniform(.68,1.68))
    for x,y,s in [(-6.99,.3,.80),(-4.55,2.10,.79),(-7.7,4.8,1.05),
                  (4.55,6.7,1.12),(4.46,7.4,.96),(4.84,8.1,.93),
                  (5.72,11.1,1.13),(4.25,13.9,.85),(-4.13,15.9,.90),
                  (-4.39,1.68,1.04),(-4.26,2.9,.95),(-4.03,3.6,1.03)]:
        place('Scanned fern',rng.choice(ferns)[1],x,y,surface(x,y)-.022,rng.random()*tau,s)
    for side, center_y, width in ((-1,1.7,1.4),(1,6.4,1.5),(1,10.5,2.3),(-1,8.7,1.9)):
        for i in range(42):
            y=center_y+rng.uniform(-width,width)
            x=bank_position(y,side)+side*rng.uniform(.26,1.38)
            z=surface(x,y)
            if z>.18:
                place('Grass at the bank shoulder',rng.choice(medium)[1],x,y,z-.022,
                      rng.random()*tau,rng.uniform(1.08,1.94))
    for x,y,s,a in [(-6.83,1.04,.19,1.65),(-4.27,1.76,.105,-.25),
                    (-3.81,6.62,.13,.32),(4.23,7.32,.14,.12)]:
        place('Exposed root mat',roots,x,y,surface(x,y)-s*.99,a,s)
    for i,(x,y,s,a) in enumerate([(-6.12,1.25,.32,.3),(-5.25,3.4,.22,2.6),(-4.10,5.74,.28,4.5),
                                  (3.94,6.3,.32,1.7),(3.76,10.8,.48,0),(4.11,13.9,.41,4.7),
                                  (-4.82,.38,.21,1.4),(-6.97,1.83,.37,.9),(-4.38,5.65,.31,4.6),
                                  (-6.62,9.17,.36,3.6),(-5.19,11.62,.23,4.3),(-4.53,14.1,.34,2.6)]):
        place('Scanned branch fall',branches[i%len(branches)][1],x,y,surface(x,y)+.022,a,s)
    for side in (-1,1):
        for i in range(640):
            y=rng.uniform(-2.8,31)
            dry=rng.uniform(.21,1.27)
            x=bank_position(y,side)+side*dry
            if abs(y-28)<1.8 or surface(x,y)<.13:
                continue
            if rng.random()<.56+.44*n(x,y,.37):
                place('Structured shoreline tuft',rng.choice(medium)[1],x,y,surface(x,y)-.017,
                      rng.random()*tau,rng.uniform(.96,1.92))
        stone_rng=Random(880+side)
        exposures=(1.3,3.9,8.6,12.15,16.3,19.1,23.8,31.2,36.4,40.3,43.1,46.8)
        for position in exposures:
            for _ in range(stone_rng.randint(1,3)):
                y=position+stone_rng.uniform(-.78,.78)+(.45 if side>0 else -.42)
                x=bank_position(y,side)+side*stone_rng.uniform(-.28,.46)
                scale=stone_rng.uniform(.078,.31)
                place('Weathered rock bank exposure',rock,x,y,surface(x,y)-.12,stone_rng.random()*tau,
                      (scale*stone_rng.uniform(.75,1.4),scale,scale*stone_rng.uniform(.72,1.2)))
        # Occupy the damp bank and unmown shoulder in colonies. The maintenance lane stays clear.
        for i in range(1400):
            y=rng.uniform(-4,42)
            dry=rng.uniform(-.03,4.7)
            x=bank_position(y,side)+side*dry
            if side<0 and abs(x-lane(y))<1.15:
                continue
            if abs(y-28)<1.8 or (side>0 and 12<y<23 and x>6.5):
                continue
            if surface(x,y)<.06 or rng.random()>.84+.23*n(x,y,.28):
                continue
            tall=1.0+.65*(dry<1.1)
            for _ in range(7):
                xx,yy=x+rng.uniform(-.26,.26),y+rng.uniform(-.28,.28)
                z=surface(xx,yy)
                if z<.02: continue
                scale=rng.uniform(.92,1.68)*tall
                place('Bermuda colony',rng.choice(seedlings),xx,yy,z-.007,rng.random()*tau,scale)
        for i in range(2600):
            y=rng.uniform(-5,17)
            offset=rng.choice((-1,1))*rng.uniform(1.14,2.15)
            x=lane(y)+offset+.12*sin(y*.82) if side<0 else bank_position(y,side)+rng.uniform(.04,1.65)
            z=surface(x,y)
            if z<.025: continue
            scale=rng.uniform(.94,1.92)
            place('Bermuda shoulder',rng.choice(bermuda),x,y,z-.006,rng.random()*tau,scale)


def water():
    mat, tree, shader = material('Canal water, dielectric and suspended sediment', (.94,.97,.91), .032)
    shader.inputs['IOR'].default_value=1.333
    shader.inputs['Transmission Weight'].default_value=1
    geo=tree.nodes.new('ShaderNodeNewGeometry')
    normal=None
    for scale,width,dist in [(.67,(.32,.96,.6),.071),(8.5,(.46,1.08,.86),.010)]:
        mapping=tree.nodes.new('ShaderNodeVectorMath')
        mapping.operation='MULTIPLY'
        mapping.inputs[1].default_value=width
        tree.links.new(geo.outputs['Position'],mapping.inputs[0])
        waves=tree.nodes.new('ShaderNodeTexNoise')
        waves.inputs['Scale'].default_value=scale
        waves.inputs['Detail'].default_value=2
        tree.links.new(mapping.outputs[0],waves.inputs['Vector'])
        bump=tree.nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value=.48
        bump.inputs['Distance'].default_value=dist
        tree.links.new(waves.outputs['Fac'],bump.inputs['Height'])
        if normal:
            tree.links.new(normal,bump.inputs['Normal'])
        normal=bump.outputs[0]
    tree.links.new(normal,shader.inputs['Normal'])
    absorption=tree.nodes.new('ShaderNodeVolumeAbsorption')
    absorption.inputs['Color'].default_value=(.37,.53,.27,1)
    absorption.inputs['Density'].default_value=.59
    tree.links.new(absorption.outputs[0],tree.nodes['Material Output'].inputs['Volume'])
    building_piece('Closed canal water body',(0,23,-2),(9.5,59,4),mat,0)


def pipe(name, start_x, length, y, z, radius, thickness, mat):
    verts=[]
    for x,r in ((start_x,radius),(start_x+length,radius),
                (start_x+length,radius-thickness),(start_x,radius-thickness)):
        for i in range(32):
            angle=tau*i/32
            verts.append((x,y+r*sin(angle),z+r*sin(angle+tau*.25)))
    faces=[]
    for ring in range(4):
        for i in range(32):
            j=(i+1)%32
            near=ring*32
            far=(ring+1)%4*32
            faces.append((near+i,near+j,far+j,far+i))
    obj=mesh(name,verts,faces,mat)
    for face in obj.data.polygons:
        face.use_smooth=face.index//32 in (0,2)


def architecture():
    concrete=damp_concrete()
    paint=material('Chalked sage paint',(.099,.184,.131),.54,.25)[0]
    metal=material('Weathered galvanized steel',(.38,.43,.40),.31,.83)[0]
    recess=material('Vent and flashing recess',(.046,.050,.042),.75,.28)[0]
    pale=material('Faded enamel',(.69,.63,.49),.56,.1)[0]
    bx,by=9.3,20.6
    building_piece('Pump house slab',(bx,by,.57),(5.6,5.2,.29),concrete,.045)
    building_piece('Pump house masonry',(bx,by,1.86),(5.2,4.8,2.5),concrete,.038)
    for x in (6.68,11.92):
        for y in (18.18,23.02):
            building_piece('Cast corner column',(x,y,1.89),(.24,.24,2.64),concrete,.026)
    building_piece('Head beam',(bx,by,3.12),(5.4,4.98,.23),concrete,.036)
    for sign in (-1,1):
        y=by+sign*1.36
        roof=building_piece('Folded metal roof',(bx,y,3.53),(5.83,2.87,.12),paint,.012)
        roof.rotation_euler.x=-sign*.145
        for i in range(27):
            x=bx-2.84+i*.218
            seam=building_piece('Raised standing seam',(x,y,3.61),(.025,2.89,.036),paint,.006)
            seam.rotation_euler.x=roof.rotation_euler.x
        building_piece('Drip edge and gutter',(bx,by+sign*2.82,3.33),(5.89,.14,.11),metal,.022)
    building_piece('Capped roof ridge',(bx,by,3.77),(5.87,.25,.095),paint,.023)
    # Measured door and louvers on the canal-facing west wall.
    outer=6.67
    building_piece('Hollow metal door frame',(outer,19.35,1.74),(.18,1.10,2.03),metal)
    building_piece('Weathered pump-room door',(outer-.087,19.35,1.73),(.06,.99,1.93),paint)
    building_piece('Lever',(outer-.14,19.01,1.56),(.075,.13,.035),metal,.009)
    building_piece('Door threshold',(6.44,19.35,.72),(.56,1.46,.125),concrete,.032)
    for y in (21.2,22.45):
        building_piece('Louver frame',(outer-.01,y,2.51),(.15,.95,.38),metal,.014)
        building_piece('Recessed vent',(outer-.095,y,2.51),(.02,.85,.29),recess,.003)
        for i in range(6):
            blade=building_piece('Rain louver',(outer-.124,y,2.39+i*.049),(.083,.84,.018),metal,.004)
            blade.rotation_euler.y=.31
    for y in (18.23,23.03):
        building_piece('Downpipe',(outer-.10,y,1.93),(.105,.11,2.71),metal,.02)
        for z in (.9,1.85,2.92):
            building_piece('Downpipe bracket',(outer-.11,y,z),(.145,.15,.045),metal,.011)
    for y in (18.82,19.88,21.82,22.96):
        building_piece('Vertical panel joint',(outer-.119,y,1.87),(.017,.015,2.38),recess,.002)
    building_piece('Painted utility identification',(outer-.133,20.34,2.06),(.018,.39,.22),pale,.008)

    building_piece('Rain hood above service door',(outer-.25,19.35,2.80),(.50,1.43,.08),paint,.016)
    for y in (18.73,19.97):
        bracket=building_piece('Door hood support',(outer-.20,y,2.70),(.32,.058,.058),metal,.007)
        bracket.rotation_euler.y=.63
    building_piece('Weatherproof electrical disconnect',(outer-.155,20.28,1.61),(.14,.26,.37),paint,.018)
    building_piece('Disconnect face cover',(outer-.23,20.28,1.61),(.038,.24,.33),metal,.012)
    building_piece('Surface service conduit',(outer-.17,20.283,1.19),(.037,.037,.55),metal,.012)
    for z in (1.19,1.30):
        building_piece('Conduit saddle',(outer-.17,20.283,z),(.066,.08,.025),metal,.006)
    for y in (18.17,23.03):
        building_piece('Foundation splash course',(bx,y,.79),(5.23,.16,.30),concrete,.035)
    building_piece('Canal-facing footing apron',(6.55,20.6,.69),(.50,5.04,.14),concrete,.041)

    outfall=material('Oxidized intake steel',(.11,.13,.105),.68,.68)[0]
    y=17.4
    x=bank_position(y,1)
    building_piece('Intake headwall',(x+.28,y,.26),(.29,1.16,1.02),concrete,.037)
    pipe('Cut-end intake barrel',x-.26,.79,y,.22,.215,.021,outfall)
    pipe('Intake flange',x-.274,.075,y,.22,.279,.085,metal)
    for i in range(6):
        angle=tau*i/6
        building_piece('Flange fastener',(x-.282,y+.242*sin(angle),.22+.242*sin(angle+tau*.25)),
                       (.034,.033,.033),outfall,.006)

    y=28
    building_piece('Panel bridge deck',(0,y,.44),(9.8,3.18,.45),concrete,.057)
    for x in (-3.28,3.28):
        building_piece('Concrete abutment',(x,y,-.16),(.55,3.72,1.67),concrete,.062)
        for direction in (-1,1):
            wing=building_piece('Flared concrete wingwall',(x+(.41 if x>0 else -.41),y+direction*2.1,.28),
                                (.26,1.42,.82),concrete,.040)
            wing.rotation_euler.z=direction*(.44 if x>0 else -.44)
    for edge in (-1,1):
        edge_y=y+edge*1.44
        building_piece('Precast bridge edge',(0,edge_y,.72),(9.8,.195,.23),concrete,.033)
        for i in range(8):
            x=-4.5+i*1.28
            building_piece('Rail base plate',(x,edge_y,.855),(.23,.22,.045),metal,.009)
            building_piece('Galvanized rail upright',(x,edge_y,1.25),(.062,.062,.84),metal,.009)
            for dx in (-.076,.076):
                for dy in (-.070,.070):
                    building_piece('Anchor nut and washer',(x+dx,edge_y+dy,.888),(.030,.030,.025),metal,.006)
        for z in (1.07,1.64):
            building_piece('Bridge rail',(0,edge_y,z),(9.28,.056,.058),metal,.013)


def light_and_camera():
    scene.world.use_nodes=True
    tree=scene.world.node_tree
    tree.nodes.clear()
    env=tree.nodes.new('ShaderNodeTexEnvironment')
    # The measured HDR contains its own solar disk, including the direct sunlight.
    env.image=bpy.data.images.load(str(assets/'sky.hdr'),check_existing=True)
    mapping=tree.nodes.new('ShaderNodeMapping')
    mapping.inputs['Rotation'].default_value=(0,0,1.58)
    incoming=tree.nodes.new('ShaderNodeNewGeometry')
    ray=tree.nodes.new('ShaderNodeVectorMath')
    ray.operation='SCALE'
    ray.inputs['Scale'].default_value=-1
    tree.links.new(incoming.outputs['Incoming'],ray.inputs[0])
    background=tree.nodes.new('ShaderNodeBackground')
    background.inputs['Strength'].default_value=.93
    output=tree.nodes.new('ShaderNodeOutputWorld')
    for a,b in ((ray.outputs[0],mapping.inputs[0]),(mapping.outputs[0],env.inputs[0]),
                (env.outputs[0],background.inputs[0]),(background.outputs[0],output.inputs[0])):
        tree.links.new(a,b)
    # Keep both stations in the packed scene for review. The earlier crossing
    # camera is available at its original eye position and focal length.
    cameras = {
        'crossing': ((-5.26,-.85,2.11),(.48,19,1.90),35),
        'towpath': ((-4.92,2.9,2.16),(1.2,24,2.08),37),
    }
    for name,(eye,target,focal) in cameras.items():
        lens=bpy.data.cameras.new(name)
        lens.lens=focal
        obj=bpy.data.objects.new(name,lens)
        scene.collection.objects.link(obj)
        obj.location=eye
        obj.rotation_euler=(Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()
        if name==args.view:
            scene.camera=obj
    # Light atmospheric extinction gives the far bank and canopy a distance cue.
    fog,tree,_=material('Canal air')
    surface=tree.nodes['Material Output']
    tree.nodes.remove(tree.nodes['Principled BSDF'])
    scatter=tree.nodes.new('ShaderNodeVolumeScatter')
    scatter.inputs['Color'].default_value=(.83,.89,.94,1)
    scatter.inputs['Density'].default_value=.0017
    scatter.inputs['Anisotropy'].default_value=.23
    tree.links.new(scatter.outputs[0],surface.inputs['Volume'])
    building_piece('Canal atmosphere domain',(0,43,14),(130,112,33),fog,0)


make_ground()
water()
architecture()
populate()
light_and_camera()
scene.render.engine='CYCLES'
if not args.cpu:
    prefs=bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type='METAL'
    prefs.refresh_devices()
    devices=[d for d in prefs.devices if d.type=='METAL']
    if not devices:
        raise RuntimeError('No Metal Cycles device found. Use --cpu or enable a Metal device.')
    for device in prefs.devices:
        device.use=device in devices
    scene.cycles.device='GPU'
scene.cycles.samples=args.samples
scene.cycles.use_denoising=True
scene.cycles.max_bounces=9
scene.cycles.transmission_bounces=6
scene.cycles.transparent_max_bounces=12
scene.view_settings.view_transform='AgX'
scene.view_settings.exposure=.27
scene.render.resolution_x=args.size
scene.render.resolution_y=round(args.size*9/16)
scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
if args.output:
    scene.render.filepath=str(args.output.resolve())
if args.blend:
    credits=bpy.data.texts.new('Asset credits')
    credits.write(
        'Cypress Tree by David W CG, Creative Commons Attribution 4.0.\n'
        'https://opengameart.org/content/cypress-tree\n'
        'https://creativecommons.org/licenses/by/4.0/\n'
        'The model was imported, scaled, rotated and placed in the canal study.\n'
        'See Project Hialeah, redland/art_review/README.md, for the other sources.\n'
    )
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(args.blend.resolve()),compress=True)
if args.output:
    bpy.ops.render.render(write_still=True)
