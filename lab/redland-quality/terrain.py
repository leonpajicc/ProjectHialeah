"""Generate a freestanding 20 m terrain benchmark from the Redland scans."""
import argparse
import hashlib
import json
from math import cos, exp, sin, sqrt, tau
from pathlib import Path
from random import Random
import shutil
from urllib.request import urlopen

from PIL import Image

from capture import assembly, camera_pose, lighting
from redland.build_nursery import identity
from redland.geometry import Geometry
from redland.production_art.landscape import REFERENCE, Survey, smooth
from redland.production_art.reconstruct_terrain import (
    BORDER, HERE, Grade, Surfaces, road_coordinates, road_section, terrain_tools,
)

from redland.production_art.service_entrance import material, vtex
from redland.production_art.working_landscape import BERMUDA, MEADOW, scan_models, source_cache

NAME = 'quality-terrain'
ORIGIN = (-80, 0)
SIZE = 20
SPACING = .125
RESOLUTION = 4096
BERMUDA_ALPHA = 'grass_bermuda_01_alpha_1k.png'
BERMUDA_ALPHA_SHA256 = 'e58b3052aad2f107cdd763e437f80ed8fb5a31bcc43b44023f7f767cb3d9888e'
BERMUDA_ALPHA_URL = ('https://dl.polyhaven.org/file/ph-assets/Models/png/1k/'
                     'grass_bermuda_01/' + BERMUDA_ALPHA)


def cache_bermuda_alpha(cache):
    path = cache / 'textures' / BERMUDA_ALPHA
    if path.is_file():
        data = path.read_bytes()
    else:
        with urlopen(BERMUDA_ALPHA_URL, timeout=40) as response:
            data = response.read()
    if hashlib.sha256(data).hexdigest() != BERMUDA_ALPHA_SHA256:
        raise ValueError(f'Unexpected source checksum for {path.name}')
    if not path.exists():
        path.write_bytes(data)


def mask_grass(root, cache, name):
    label = f'{name}-base'
    base = root / 'textures' / f'{label}.png'
    with Image.open(cache / 'textures' / f'{name}_alpha_1k.png') as alpha:
        if alpha.mode != 'I;16':
            raise ValueError(f'Expected the authored 16-bit opacity for {name}')
        mask = Image.frombytes('L', alpha.size, bytes((value + 128) // 257 for value in alpha.getdata()))
    with Image.open(base) as color:
        if color.size != mask.size:
            raise ValueError(f'Color and opacity atlas dimensions differ for {name}')
        foliage = color.convert('RGBA')
    foliage.putalpha(mask)
    foliage.save(base)
    # VICE foliage reads optical thickness from blue. The scan uses that
    # channel for metallic, which would make these blades maximally translucent.
    orm_path = root / 'textures' / f'{name}-orm.png'
    with Image.open(orm_path) as source:
        occlusion, roughness, _ = source.convert('RGB').split()
        thickness = Image.new('L', source.size, 190)
    Image.merge('RGB', (occlusion, roughness, thickness)).save(orm_path)
    material(root, name, vtex(root, label, coverage=True),
             vtex(root, f'{name}-normal', 'linear'), vtex(root, f'{name}-orm', 'linear'), blend=True)
    path = root / 'materials' / f'{name}.vmat'
    path.write_text(path.read_text().replace('fragment vice_surface_fs', 'fragment vice_masked_foliage_fs'))


class Section(Grade):
    @staticmethod
    def tracks(x, z):
        lateral, width, _ = road_coordinates(x, z)
        drift = .08 * sin(z * .43) + .038 * sin(z * 1.56)
        lane = (abs(lateral + drift) - min(1.03, width * .42)) / .26
        return exp(-lane * lane) * (.73 + .16 * sin(z * .45) + .11 * sin(z * 1.9))

    @staticmethod
    def cover(x, z):
        lateral, width, _ = road_coordinates(x, z)
        verge = abs(lateral) - width
        colonies = .5 + .21 * sin(x * 3.1 + z * .83) + .18 * sin(z * 1.37 - x * .7)
        bank = smooth(.34, .95, verge) * (1 - smooth(3.9, 5.9, verge))
        bed = 1 - .84 * exp(-((verge - 2.0) / .57) ** 2)
        return bank * bed * smooth(.29, .78, colonies)

    def weights(self, x, z):
        soil, mud, gravel, apron = super().weights(x, z)
        lateral, width, _ = road_coordinates(x, z)
        verge = abs(lateral) - width
        tracks = self.tracks(x, z)
        # Compact gravel in wheel paths and expose damp fines along the swale bed.
        gravel *= 1 - .31 * tracks
        fines = .62 * tracks * (1 - smooth(-.35, .1, verge))
        exposed_bank = smooth(.15, .82, verge) * (1 - smooth(3.8, 5.4, verge))
        soil = max(soil, fines, .59 * exposed_bank * (1 - self.cover(x, z)))
        mud = max(mud, .23 * tracks, .69 * exp(-((verge - 2.0) / .42) ** 2))
        return soil, mud, gravel, apron

    def sample(self, x, z):
        y = super().sample(x, z)
        _, _, gravel, _ = self.weights(x, z)
        lateral, width, _ = road_coordinates(x, z)
        verge = abs(lateral) - width
        bank = exp(-((verge - 1.16) / .53) ** 2) + exp(-((verge - 3.15) / .48) ** 2)
        return (y - .043 * self.tracks(x, z) + .092 * bank * (.65 + .35 * sin(z * 1.33))
                + (.019 - .014 * gravel) * sin(x * 17.9 + z * 3.2) * cos(z * 14.9))

    def height(self, x, z):
        return self.tools.triangle_height(self.sample, x, z, SPACING, ORIGIN)


def scatter(root, source, grade, cache):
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

    for _ in range(360):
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

    # Use source blade geometry on the banks, with taller grass only in
    # colonies on the moist outer edge of the swale.
    plant_materials = (BERMUDA, MEADOW)
    library, variants = scan_models(cache, root, plant_materials, duplicate_backfaces=False)
    for name in plant_materials:
        mask_grass(root, cache, name)
    bermuda = [name for name in variants[BERMUDA] if '_medium_' in name]
    plant_meshes = {}

    def plant(x, z, plant_material, choices, scale):
        mesh = f'{NAME}-{plant_material}-{int((x - ORIGIN[0]) // 4)}-{int(z // 4)}'
        plant_meshes[mesh] = plant_material
        geometry.stamp(library, rng.choice(choices), mesh,
                       (x, grade.height(x, z) - .004, z), rng.uniform(0, tau), scale)

    for _ in range(9900):
        x, z = ORIGIN[0] + rng.uniform(.45, 19.55), rng.uniform(.45, 19.55)
        cover = grade.cover(x, z)
        if rng.random() > .84 * cover:
            continue
        lateral, width, _ = road_coordinates(x, z)
        verge = abs(lateral) - width
        colonies = smooth(.43, .73, .5 + .22 * sin(z * 1.83) + .20 * cos(x * 2.4 + z * .83))
        tall = 2.52 < verge < 4.35 and rng.random() < .79 * cover * colonies
        plant_material = MEADOW if tall else BERMUDA
        choices = variants[MEADOW] if tall else bermuda
        scale = rng.uniform(.58, 1.08) if tall else rng.uniform(.80, 1.62)
        plant(x, z, plant_material, choices, scale)

    # Place concentrated runner mats on the lip and outer swale bank.
    # Each group has open soil around its irregular edge.
    for side in (-1, 1):
        for index in range(16):
            z = 1.05 + index * 1.15 + rng.uniform(-.28, .28)
            road, width = road_section(z)
            distance = rng.uniform(.8, 1.35) if index % 3 else rng.uniform(2.72, 3.54)
            x = road + side * (width + distance)
            radius = rng.uniform(.22, .57)
            spread = rng.uniform(.94, 1.55)
            for _ in range(rng.randrange(95, 180)):
                theta = rng.uniform(0, tau)
                r = radius * sqrt(rng.random())
                px = x + cos(theta) * r
                pz = z + sin(theta) * r * spread
                if grade.cover(px, pz) <= .08:
                    continue
                plant(px, pz, BERMUDA, bermuda, rng.uniform(.68, 1.22))

    geometry.write(root / 'meshes', identity)
    template = (source / 'materials/terrain-blades.vmat').read_text()
    solid_material = NAME + '-detail'
    white = (source / 'textures/white.vtex').read_text().splitlines()[1].split()[1]
    overrides = {'id': str(identity('material:' + solid_material)), 'base_color_texture': white,
                 'emissive_texture': white, 'normal_texture': white, 'orm_texture': white,
                 'normal_scale': '0'}
    rows = []
    for row in template.splitlines():
        key = row.split()[0]
        rows.append(f'{key} {overrides[key]}' if key in overrides else row)
    text = '\n'.join(rows) + '\n'
    (root / 'materials' / f'{solid_material}.vmat').write_text(text)
    return [(name, plant_meshes.get(name, solid_material), (0, 0, 0), False)
            for name in sorted(geometry.triangles)]


def build(root, source, engine, cache):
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
        details = scatter(root, source, grade, cache)
    return [(NAME, NAME, (ORIGIN[0], 0, ORIGIN[1]), True), *details]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('production_assets', 'engine', 'output'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--scan-cache', type=Path, required=True)
    args = parser.parse_args()
    source, engine, output = (getattr(args, name).resolve()
                              for name in ('production_assets', 'engine', 'output'))
    cache = args.scan_cache.resolve()
    source_cache(cache)
    cache_bermuda_alpha(cache)
    output.mkdir()
    root = output / 'assets'
    parts = build(root, source, engine, cache)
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
