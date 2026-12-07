"""Capture isolated Redland quality scenes from a successful production build."""
import argparse
import json
import math
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from redland.build_nursery import identity
from redland.production_art.landscape import CAMERA
from redland.production_art.review import position_view
from redland.site_layout import runtime_id

DISTANCES = (2, 10, 25, 50, 100)


def lighting(authored):
    rows = authored.splitlines()
    header = [row for row in rows if row.startswith(('vice-world', 'revision', 'region', 'clock'))]
    sun = [row for row in rows if row.startswith(f'entity {runtime_id(0x35)} ')]
    camera = next(row for row in rows if row.startswith(f'entity {CAMERA} '))
    return header, sun, camera


def camera_pose(camera, position, target):
    x, y, z = position
    dx, dy, dz = (a - b for a, b in zip(target, position))
    yaw = math.atan2(-dx, -dz)
    pitch = math.atan2(dy, math.hypot(dx, dz))
    sy, cy = math.sin(yaw / 2), math.cos(yaw / 2)
    sp, cp = math.sin(pitch / 2), math.cos(pitch / 2)
    projection = camera[camera.index(' camera perspective '):]
    return (f'entity {CAMERA} spatial {x} {y} {z} 1 transform '
            f'{cy*sp:.10g} {sy*cp:.10g} {-sy*sp:.10g} {cy*cp:.10g} 1 1 1{projection}')


def assembly(parts):
    resources, entities = set(), []
    for mesh_name, material_name, (x, y, z), collision in parts:
        mesh = identity('mesh:' + mesh_name)
        material = identity('material:' + material_name)
        resources.update((mesh, material))
        shape = f' resource static_collision_mesh {mesh}' if collision else ''
        entities.append(f'entity {identity("quality:" + mesh_name)} spatial {x} {y} {z} 1 '
                        f'transform 0 0 0 1 1 1 1 resource render_mesh {mesh} '
                        f'resource render_material {material}{shape}')
    return resources, entities


def diagnostic_image(path, output, view):
    with path.open('rb') as image:
        width, height, _ = map(int, image.readline().split())
        pixels = bytearray()
        for red, green, blue, _ in struct.iter_unpack('<4e', image.read()):
            for channel in (red, green, blue):
                value = channel * .5 + .5 if view == 2 else channel
                pixels.append(round(255 * max(0., min(1., value))))
    Image.frombytes('RGB', (width, height), bytes(pixels)).save(output)


def capture(build, tools, output, subjects, terrain_parts=None, tree_label="native",
            keep_hdr=False, diagnostics=False):
    build = json.loads(build.read_text())
    if not build.get('ok') or build.get('command') != 'project.build':
        raise ValueError('Use a successful production project.build report')
    stage = build['data']
    authored = Path(stage['startup_world']).read_text()
    header, sun, camera = lighting(authored)
    sky = camera.split()[-1]
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='redland-quality-', dir=output.parent) as temporary:
        scratch = Path(temporary)
        content = scratch / 'content'
        shutil.copytree(stage['runtime_content_root'], content, copy_function=os.link,
                        ignore=shutil.ignore_patterns('*.vworldc', '*.vice-lock'))
        source = scratch / 'benchmark.vworld'
        world = content / stage['project_id'] / 'worlds' / Path(stage['cooked_startup_world']).name
        world.parent.mkdir(exist_ok=True)

        def render(name, parts, position, target, height, count, step, view=0):
            if parts is None:
                text = position_view(authored, position, target)
            else:
                resources, entities = assembly(parts)
                rows = [*header, f'resource {sky}',
                        *(f'resource {key}' for key in sorted(map(str, resources))),
                        *sun, *entities, camera_pose(camera, position, target)]
                text = '\n'.join(rows) + '\n'
            source.write_text(text)
            subprocess.run([tools / 'world_cooker/vice_world_cooker', '--input', source,
                            '--output', world], check=True, stdout=subprocess.DEVNULL)
            destination = scratch / name
            destination.mkdir()
            subprocess.run([tools / 'render_reference/vice_render_reference', stage['runtime_manifest'],
                            content, destination, str(height * 16 // 9), str(height), '12',
                            str(count), str(step), '1', str(view)], check=True)
            for frame in destination.glob('*-display.ppm'):
                with Image.open(frame) as image:
                    image.save(output / f'{name}-{frame.name.split("-")[0]}.png')
            shutil.copyfile(destination / 'frames.csv', output / f'{name}.csv')
            if view:
                diagnostic_image(destination / '0-raw.rgba16f', output / f'{name}.png', view)
            hdr_sizes = {}
            for path in destination.glob('0-*.rgba16f'):
                channel = path.stem.split('-')[1]
                with path.open('rb') as stream:
                    hdr_sizes[channel] = [int(n) for n in stream.readline().split()[:2]]
                if keep_hdr:
                    shutil.copyfile(path, output / f'{name}-{channel}.rgba16f')
            record = {'width': height * 16 // 9, 'height': height, 'warmup': 12,
                      'frames': count, 'camera_x_step': step, 'exposure': 1,
                      'lighting_view': view, 'position': position, 'target': target,
                      'hdr_target_sizes': hdr_sizes}
            (output / f'{name}.json').write_text(json.dumps(record, indent=2) + '\n')

        if 'scene' in subjects:
            views = json.loads((Path(__file__).resolve().parents[2] / 'redland' /
                                'production_art' / 'reconstruction-survey.json').read_text())
            for view in views[:2]:
                for height in (720, 1080):
                    render(f'redland-{view["id"]}-{height}p', None, view['position'],
                           view['target'], height, 3, .02)
        if 'tree' in subjects:
            for variant in ('near', 'distant'):
                names = ('coast_bark_near', 'coast_branches_near', f'coastal-crown-{variant}')
                parts = [(name, name, (0, 0, 0), False) for name in names]
                for distance in DISTANCES if variant == 'near' else (50, 100):
                    render(f'{tree_label}-tree-{variant}-{distance:03}m', parts, (0, 1.65, distance),
                           (0, 2.1 if distance == 2 else 1.7, 0), 720, 1, 0)
                if variant == 'near':
                    render(f'{tree_label}-tree-near-motion-050m', parts, (0, 1.65, 50),
                           (0, 1.7, 0), 720, 12, .035)
            if diagnostics:
                tree_parts = [(name, name, (0, 0, 0), False) for name in
                              ('coast_bark_near', 'coast_branches_near', 'coastal-crown-near')]
                for label, position in (('front', (0, 1.65, 10)), ('reverse', (0, 1.65, -10))):
                    for view, name in ((2, 'normals'), (4, 'direct-light'), (6, 'shadow-visibility')):
                        render(f'{tree_label}-tree-{label}-{name}', tree_parts, position,
                               (0, 1.7, 0), 720, 1, 0, view)
        if 'receiver' in subjects:
            names = ('coast_bark_near', 'coast_branches_near', 'coastal-crown-near',
                     'quality-tree-receiver')
            parts = [(name, name, (0, 0, 0), False) for name in names]
            for view, name in ((0, 'beauty'), (6, 'shadow-visibility')):
                render(f'{tree_label}-tree-receiver-{name}', parts, (3, 2.4, 9),
                       (0, .65, 0), 720, 1, 0, view)
        if 'terrain' in subjects:
            name = 'ground--80_0'
            parts = [(name, name, (-80, 0, 0), True),
                     (f'{name}-grass', 'terrain-blades', (0, 0, 0), False)]
            if terrain_parts is not None:
                parts = json.loads(terrain_parts.read_text())
            for height in (720, 1080):
                for label, position, target in (
                    ('standing', (-71, 1.65, 2), (-70, -.15, 13)),
                    ('close', (-72.8, .57, 7), (-71.9, -.12, 9)),
                ):
                    prefix = 'candidate' if terrain_parts is not None else 'native'
                    render(f'{prefix}-terrain-{label}-{height}p', parts, position, target, height, 1, 0)
                    if diagnostics and label == 'close' and height == 1080:
                        for view, name in ((1, 'albedo'), (2, 'normals')):
                            render(f'{prefix}-terrain-close-{name}', parts,
                                   position, target, height, 1, 0, view)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('build', 'tools', 'output'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--subjects', nargs='+', choices=('tree', 'terrain', 'scene', 'receiver'),
                        default=('tree', 'terrain', 'scene'))
    parser.add_argument('--terrain-parts', type=Path)
    parser.add_argument('--tree-label', choices=('native', 'candidate'), default='native')
    parser.add_argument('--keep-hdr', action='store_true')
    parser.add_argument('--diagnostics', action='store_true')
    args = parser.parse_args()
    capture(args.build.resolve(), args.tools.resolve(), args.output.resolve(),
            args.subjects, args.terrain_parts, args.tree_label, args.keep_hdr, args.diagnostics)


if __name__ == '__main__':
    main()
