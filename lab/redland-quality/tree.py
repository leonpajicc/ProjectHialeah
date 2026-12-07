"""Cook a controlled tree experiment with filtered alpha for minified leaves."""
import argparse
from pathlib import Path
import shutil

from capture import assembly, camera_pose, lighting
from redland.build_nursery import identity
from redland.geometry import Geometry


PARTS = ('coast_bark_near', 'coast_branches_near', 'coastal-crown-near', 'coastal-crown-distant')
OLD_ALPHA = 'color.a = smoothstep(0.5 - edge, 0.5 + edge, color.a);'
FILTERED_ALPHA = '''const float cutout = smoothstep(0.5 - edge, 0.5 + edge, color.a);
    uint width, height;
    base_color_texture.GetDimensions(width, height);
    const float2 extent = float2(width, height);
    const float footprint = min(length(ddx(input.uv) * extent), length(ddy(input.uv) * extent));
    const float minification = smoothstep(12.0, 32.0, footprint);
    color.a = lerp(cutout, color.a, minification);'''


def receiver(source, root):
    name = 'quality-tree-receiver'
    mesh = Geometry()
    mesh.ground(name, -10, -10, 10, 10, -.02, 20)
    mesh.write(root / 'meshes', identity)
    white = (source / 'textures/white.vtex').read_text().splitlines()[1].split()[1]
    for file in ('white.vtex', 'white.ppm'):
        shutil.copyfile(source / 'textures' / file, root / 'textures' / file)
    template = (source / 'materials/grass.vmat').read_text()
    settings = {'id': str(identity('material:' + name)), 'base_color': '.25 .25 .25 1',
                'base_color_texture': white, 'normal_texture': white, 'orm_texture': white,
                'emissive_texture': white, 'normal_scale': '0'}
    rows = []
    for row in template.splitlines():
        key = row.split()[0]
        rows.append(f'{key} {settings[key]}' if key in settings else row)
    (root / 'materials' / f'{name}.vmat').write_text('\n'.join(rows) + '\n')
    return name


def build(source, output):
    output.mkdir()
    root = output / 'assets'
    for directory in ('meshes', 'materials', 'textures', 'worlds'):
        (root / directory).mkdir(parents=True)
    for directory in ('environment', 'shaders'):
        shutil.copytree(source / directory, root / directory)

    texture_ids = set()
    for name in PARTS:
        material = source / 'materials' / f'{name}.vmat'
        shutil.copyfile(material, root / 'materials' / material.name)
        shutil.copyfile(source / 'meshes' / f'{name}.vmesh', root / 'meshes' / f'{name}.vmesh')
        for row in material.read_text().splitlines():
            key, *values = row.split()
            if key.endswith('_texture'):
                texture_ids.add(values[0])
    for manifest in (source / 'textures').glob('*.vtex'):
        rows = manifest.read_text().splitlines()
        key = next(row.split()[1] for row in rows if row.startswith('id '))
        if key in texture_ids:
            image = next(row.removeprefix('image ').strip('"') for row in rows if row.startswith('image '))
            shutil.copyfile(manifest, root / 'textures' / manifest.name)
            shutil.copyfile(source / image, root / image)
            texture_ids.remove(key)
    if texture_ids:
        raise ValueError(f'Missing texture sources {sorted(texture_ids)}')

    shader = root / 'shaders/vice_surface_v3.hlsl'
    text = shader.read_text()
    if text.count(OLD_ALPHA) != 1:
        raise ValueError('The VICE foliage shader does not contain the expected cutout expression')
    shader.write_text(text.replace(OLD_ALPHA, FILTERED_ALPHA))
    ground = receiver(source, root)
    header, sun, camera = lighting((source / 'worlds/redland.vworld').read_text())
    resources, entities = assembly([(name, name, (0, 0, 0), False) for name in (*PARTS[:3], ground)])
    sky = camera.split()[-1]
    rows = [*header, f'resource {sky}', *(f'resource {key}' for key in sorted(map(str, resources))),
            *sun, *entities, camera_pose(camera, (0, 1.65, 10), (0, 1.7, 0))]
    (root / 'worlds/tree.vworld').write_text('\n'.join(rows) + '\n')
    (output / 'tree.viceproj').write_text(
        f'vice-project 1\nid {identity("lab:redland-quality-tree")}\n'
        'name "Redland Quality Tree"\ngame_target "redland-quality-tree"\n'
        'assets "assets"\nstartup_world "worlds/tree.vworld"\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('production_assets', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    build(args.production_assets.resolve(), args.output.resolve())


if __name__ == '__main__':
    main()
