"""Generate a freestanding 20 m terrain benchmark from the Redland scans."""
import argparse
import json
from math import cos, sin, tau
from pathlib import Path
from random import Random
import shutil

from PIL import Image

from capture import assembly, camera_pose, lighting
from redland.build_nursery import identity
from redland.geometry import Geometry
from redland.production_art.landscape import REFERENCE, Survey
from redland.production_art.reconstruct_terrain import (
    BORDER, HERE, Grade, Surfaces, road_coordinates, terrain_tools,
)

NAME = 'quality-terrain'
ORIGIN = (-80, 0)
SIZE = 20
SPACING = .125
RESOLUTION = 4096


class Section(Grade):
    def sample(self, x, z):
        y = super().sample(x, z)
        _, _, gravel, _ = self.weights(x, z)
        return y + (.019 - .014 * gravel) * sin(x * 17.9 + z * 3.2) * cos(z * 14.9)

    def height(self, x, z):
        return self.tools.triangle_height(self.sample, x, z, SPACING, ORIGIN)


def scatter(root, source, grade):
    rng = Random(20261207)
    geometry = Geometry()
    stones, roots, weeds = (NAME + suffix for suffix in ('-stones', '-roots', '-weeds'))
    for _ in range(1700):
        x, z = ORIGIN[0] + rng.uniform(.25, 19.75), rng.uniform(.25, 19.75)
        lateral, width, _ = road_coordinates(x, z)
        if abs(lateral) > width + .75:
            continue
        edge = abs(abs(lateral) - width)
        if edge > .68 and rng.random() < .78:
            continue
        radius = rng.uniform(.009, .046)
        ground = grade.height(x, z)
        height = radius * rng.uniform(.24, .58)
        tint = rng.uniform(.10, .40)
        color = (tint, tint * .90, tint * .77)
        angle = rng.uniform(0, tau)
        shape = [rng.uniform(.76, 1.22) for _ in range(6)]
        rim = [(cos(angle + tau * i / 6) * radius * r,
                sin(angle + tau * i / 6) * radius * r * .77) for i, r in enumerate(shape)]
        base = [(x + dx, ground - .005, z + dz) for dx, dz in rim]
        top = [(x + .61 * dx, ground + height * rng.uniform(.8, 1.2), z + .57 * dz)
               for dx, dz in rim]
        for i in range(6):
            j = (i + 1) % 6
            geometry.face(stones, [base[j], base[i], top[i], top[j]], color)
            geometry.face(stones, [top[j], top[i], (x, ground + height, z)], color)

    for _ in range(1100):
        x, z = ORIGIN[0] + rng.uniform(.4, 19.6), rng.uniform(.4, 19.6)
        lateral, width, _ = road_coordinates(x, z)
        verge = abs(lateral) - width
        if not .38 < verge < 5.1 or sin(x * 3.2 + z * 1.7) + cos(z * 2.1) < .04:
            continue
        y = grade.height(x, z)
        green = rng.uniform(.10, .29)
        for i in range(rng.randrange(6, 12)):
            direction = i * 2.4 + rng.random() * .4
            dx, dz = cos(direction), sin(direction)
            h, w = rng.uniform(.038, .19), rng.uniform(.004, .012)
            reach = h * rng.uniform(.45, 1.0)
            foot = (x, y - .007, z)
            mid = (x + dx * reach * .55, y + h * .76, z + dz * reach * .55)
            tip = (x + dx * reach, y + h, z + dz * reach)
            left = (mid[0] - dz*w, mid[1], mid[2] + dx*w)
            right = (mid[0] + dz*w, mid[1], mid[2] - dx*w)
            dry = rng.uniform(.44, .98)
            color = (green * dry, green, green * (.18 + .28 * dry))
            geometry.face(weeds, [foot, right, left], color, normals=[(0, 1, 0)] * 3)
            geometry.face(weeds, [left, right, tip], color, normals=[(0, 1, 0)] * 3)

    for x, z, direction in ((-73.8, 8.4, .93), (-66.2, 14.7, 2.74), (-74.3, 5.1, -1.9)):
        for i in range(4):
            angle = direction + .14 * i
            a = x + .16 * i * cos(angle), z + .16 * i * sin(angle)
            b = x + .16 * (i + 1) * cos(angle + .14), z + .16 * (i + 1) * sin(angle + .14)
            radius = .025 * (1 - .19 * i)
            geometry.tube(roots, (a[0], grade.height(*a) + .005, a[1]),
                          (b[0], grade.height(*b) + .005, b[1]),
                          radius, radius * .81, (.16, .091, .038), sides=6, cap=True)

    geometry.write(root / 'meshes', identity)
    template = (source / 'materials/terrain-blades.vmat').read_text()
    material = NAME + '-detail'
    white = (source / 'textures/white.vtex').read_text().splitlines()[1].split()[1]
    overrides = {'id': str(identity('material:' + material)), 'base_color_texture': white,
                 'emissive_texture': white, 'normal_texture': white, 'orm_texture': white,
                 'normal_scale': '0'}
    rows = []
    for row in template.splitlines():
        key = row.split()[0]
        rows.append(f'{key} {overrides[key]}' if key in overrides else row)
    text = '\n'.join(rows) + '\n'
    (root / 'materials' / f'{material}.vmat').write_text(text)
    return [(name, material, (0, 0, 0), False) for name in sorted(geometry.triangles)]


def build(root, source, engine):
    for directory in ('meshes', 'textures', 'materials'):
        (root / directory).mkdir(parents=True)
    tools = terrain_tools(engine)
    layout = json.loads((HERE / 'master-site.json').read_text())
    cells = int(SIZE / SPACING)
    with Image.open(REFERENCE / 'redland-3dep.tif') as elevation:
        grade = Section(Survey(elevation), tools, layout['crop_blocks'])
        mesh = root / 'meshes' / f'{NAME}.vmesh'
        tools.write_tile(mesh, identity('mesh:' + NAME), ORIGIN, SPACING, cells,
                         grade.sample, lambda x, z: True, uv_border=BORDER / RESOLUTION,
                         geometry='dense')
        Surfaces(root, source=source, scan_resolution=1024, prefilter=True).write(
            grade, *ORIGIN, NAME, RESOLUTION)
        details = scatter(root, source, grade)
    return [(NAME, NAME, (ORIGIN[0], 0, ORIGIN[1]), True), *details]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('production_assets', 'engine', 'output'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    source, engine, output = (getattr(args, name).resolve()
                              for name in ('production_assets', 'engine', 'output'))
    output.mkdir()
    root = output / 'assets'
    parts = build(root, source, engine)
    for name in ('environment', 'shaders'):
        shutil.copytree(source / name, root / name)
    for name in ('white.vtex', 'white.ppm'):
        shutil.copyfile(source / 'textures' / name, root / 'textures' / name)

    header, sun, camera = lighting((source / 'worlds/redland.vworld').read_text())
    resources, entities = assembly(parts)
    sky = camera.split()[-1]
    rows = [*header, f'resource {sky}', *(f'resource {key}' for key in sorted(map(str, resources))),
            *sun, *entities, camera_pose(camera, (-71, 1.65, 2), (-70, -.15, 13))]
    (root / 'worlds').mkdir()
    (root / 'worlds/section.vworld').write_text('\n'.join(rows) + '\n')
    (output / 'section.viceproj').write_text(
        f'vice-project 1\nid {identity("lab:redland-quality-terrain")}\n'
        'name "Redland Quality Terrain"\ngame_target "redland-quality-terrain"\n'
        'assets "assets"\nstartup_world "worlds/section.vworld"\n')
    (output / 'parts.json').write_text(json.dumps(parts) + '\n')


if __name__ == '__main__':
    main()
