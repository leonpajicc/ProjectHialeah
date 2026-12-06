"""Export the licensed Jacaranda's opaque structure for the west service entrance.

Run with Blender in background mode. The production World reuses the matching
Jacaranda leaf stream and all three materials already present in the canal.
"""
import argparse
import gzip
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
from uuid import UUID, uuid5

import bpy

PROJECT = UUID('7f320216-d295-49cd-aa0a-000000000001')
PARTS = {
    'jacaranda_tree_trunk': 'north-service-jacaranda-trunk',
    'jacaranda_tree_branches': 'north-service-jacaranda-branches',
}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    source=args.source.resolve()
    doc=json.loads(source.read_text())
    model=doc['meshes'][doc['nodes'][0]['mesh']]
    model['primitives']=[p for p in model['primitives'] if doc['materials'][p['material']]['name'] in PARTS]
    if len(model['primitives'])!=2:
        raise ValueError('Expected the original branch and trunk primitives')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with TemporaryDirectory(prefix='jacaranda-',dir=source.parent) as work:
        staged=Path(work)/'tree.gltf'
        for section in ('buffers','images'):
            for entry in doc.get(section,[]):
                if 'uri' in entry:
                    entry['uri']=(source.parent/entry['uri']).as_posix()
        staged.write_text(json.dumps(doc))
        bpy.ops.import_scene.gltf(filepath=str(staged))
    obj=next(o for o in bpy.context.scene.objects if o.type=='MESH')
    bpy.context.view_layer.objects.active=obj
    # Keep the material boundary and simplify the authored opaque silhouette.
    # Leaves remain the separate canal asset.
    modifier=obj.modifiers.new(name='Branch silhouette for the service road',type='DECIMATE')
    modifier.ratio=.12
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    mesh=obj.data
    mesh.calc_loop_triangles()
    world=obj.matrix_world
    normal_matrix=world.to_3x3().inverted().transposed()
    args.output.mkdir(parents=True,exist_ok=True)
    data={name:([],[],{}) for name in PARTS.values()}
    for triangle in mesh.loop_triangles:
        if triangle.area <= 1e-10:
            continue
        surface=PARTS[mesh.materials[triangle.material_index].name]
        vertices,triangles,indices=data[surface]
        remap=[]
        for loop in triangle.loops:
            vertex=mesh.vertices[mesh.loops[loop].vertex_index]
            pos=world@vertex.co
            normal=normal_matrix@mesh.corner_normals[loop].vector
            if not all(math.isfinite(v) for v in normal) or normal.length_squared < 1e-10:
                normal=normal_matrix@triangle.normal
            normal.normalize()
            uv=mesh.uv_layers.active.data[loop].uv
            key=' '.join(f'{v:.7g}' for v in (
                pos.x,pos.z,-pos.y,1.,1.,1.,normal.x,normal.z,-normal.y,uv.x,1.-uv.y))
            if key not in indices:
                indices[key]=len(vertices)
                vertices.append(key)
            remap.append(indices[key])
        triangles.append(remap)
    for name,(verts,tris,_) in data.items():
        header=f'vice-mesh-source 2\nname {name}\nid {uuid5(PROJECT,"mesh:"+name)}\nvirtual_geometry dense\n'
        body=header+''.join(f'vertex {key}\n' for key in verts)+''.join(
            f'triangle {a} {b} {c}\n' for a,b,c in tris)
        (args.output/f'{name}.vmesh.gz').write_bytes(gzip.compress(body.encode(),mtime=0))
        print(name,len(tris),'source-authored triangles')


if __name__=='__main__':
    main()
