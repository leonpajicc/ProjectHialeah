"""Export compact geometry from the CC0 scans with Blender 4.5."""
import argparse
import gzip
import json
from pathlib import Path
import sys

import bpy


def export(cache):
    result = {}
    for name, budget in (('shrub_01', 800), ('dry_branches_medium_01', 950)):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=str(cache/f'{name}_1k.gltf'))
        for obj in sorted(bpy.context.scene.objects, key=lambda item: item.name):
            if obj.type != 'MESH':
                continue
            modifier = obj.modifiers.new('VICE runtime derivative', 'DECIMATE')
            obj.data.calc_loop_triangles()
            modifier.ratio = min(1., budget/len(obj.data.loop_triangles))
            modifier.use_collapse_triangulate = True
            evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
            mesh = evaluated.to_mesh()
            mesh.calc_loop_triangles()
            uv = mesh.uv_layers.active.uv
            corners = mesh.corner_normals
            triangles = []
            for triangle in mesh.loop_triangles:
                face = []
                for index, vertex in zip(triangle.loops, triangle.vertices):
                    x,y,z = mesh.vertices[vertex].co
                    nx,ny,nz = corners[index].vector
                    u,v = uv[index].vector
                    face.append([round(value,7) for value in (x,z,-y,nx,nz,-ny,u,1-v)])
                triangles.append(face)
            result[obj.name] = triangles
            evaluated.to_mesh_clear()
    return result


if __name__ == '__main__':
    arguments = argparse.ArgumentParser(description=__doc__)
    arguments.add_argument('--cache', required=True, type=Path)
    arguments.add_argument('--output', required=True, type=Path)
    args = arguments.parse_args(sys.argv[sys.argv.index('--')+1:])
    payload = json.dumps(export(args.cache),separators=(',',':'),sort_keys=True).encode()
    args.output.write_bytes(gzip.compress(payload,compresslevel=9,mtime=0))
