"""Production-only Redland grading, surface layers and terrain-aware scatter."""
import argparse
from bisect import bisect_right
from functools import lru_cache
from importlib.util import module_from_spec, spec_from_file_location
import json
from math import cos, sin, tanh, tau
from os import link
from pathlib import Path
from random import Random
import shutil
from tempfile import TemporaryDirectory

from PIL import Image, ImageEnhance

from ..build_nursery import COAST_PARTS, identity, orientation
from ..geometry import Geometry, fields
from ..site_layout import CANAL_X, CANAL_Z, in_canal
from .landscape import BOUNDS, REFERENCE, STITCH_Y, Survey, outside, smooth
from .live_oak import VARIANTS, write_oaks
from .service_entrance import TRACK, TRACK_SECTIONS
from .vegetation import replace_crowns, write_crowns

TILE = 20
SPACING = 0.5
TEXTURE = 256
BORDER = 4
TRACK_Z = [z for z, _, _ in TRACK_SECTIONS]
HERE = Path(__file__).parent
CHANNELS = ('color', 'normal', 'orm')
SERVICE_ROUTES = (
    (-1.5, -114, 1.5, -93), (-66, -119, 53, -114),
    (30, -152, 35, -117), (35, -134, 87, -129),
    (40.6, -114.9, 42.1, -111.1), (66.6, -121.4, 68.1, -117.6),
    (75.6, -95.9, 77.1, -92.1), (60.6, -139.9, 62.1, -136.1),
)
LAYERS = {
    'grass': ('grass-color', 'grass-normal', 'grass-orm'),
    'soil': ('working-field-soil-base', 'working-field-soil-normal', 'working-field-soil-orm'),
    'gravel': (f'{TRACK}-color', f'{TRACK}-norm', f'{TRACK}-orm'),
}
# The inherited thresholds, slab edges, canal overlay, and the remaining route
# meshes meet the new ground through these fixed grade tie-ins.
TIE_INS = (
    (-32, -36, 37, 15), (-6, -50, 6, -28), (-4, -115, 4, -48),
    (CANAL_X[0], CANAL_Z[0], CANAL_X[1], CANAL_Z[1]),
    (-70, -120, 54, -113), (29, -153, 36, -115), (34, -135, 88, -128),
    (34, -126, 50, -110), (60, -130, 75, -119),
    (68, -107, 86, -94), (54, -151, 69, -137),
    (-42, -112, -32, -105), (-61, -118, -51, -112), (20, -115, 30, -108),
)


def terrain_tools(engine):
    path = engine / 'tools/terrain/tile.py'
    spec = spec_from_file_location('vice_terrain_tile', path)
    if not path.is_file() or spec is None or spec.loader is None:
        raise ValueError('Use the pinned VICE checkout with tools/terrain/tile.py')
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def rectangle_distance(x, z, bounds):
    left, low, right, high = bounds
    return max(left - x, x - right, low - z, z - high, 0.0)


def edge_blend(x, z):
    west, south, east, north = BOUNDS
    return smooth(0, 6, min(x - west, z - south, east - x, north - z))


def road_section(z):
    i = max(1, min(len(TRACK_Z) - 1, bisect_right(TRACK_Z, z)))
    a, x0, w0 = TRACK_SECTIONS[i - 1]
    b, x1, w1 = TRACK_SECTIONS[i]
    t = max(0.0, min(1.0, (z - a) / (b - a)))
    return x0 + t * (x1 - x0), w0 + t * (w1 - w0)


def road_coordinates(x, z):
    center, width = road_section(z)
    lateral = x - center
    active = smooth(-117, -113, z)
    return lateral, width, active


def crop_row(layout, x, z):
    for block in layout:
        distance = rectangle_distance(x, z, block['bounds'])
        if distance >= 2:
            continue
        west, _, _, _ = block['bounds']
        spacing = block['row_spacing']
        row = round((x - west) / spacing - 0.55)
        if row < 0 or row >= int((block['bounds'][2] - west) / spacing):
            continue
        center = west + (row + .55) * spacing + .20 * sin(z * .094 + row * .56)
        return abs(x - center), 1 - smooth(0, 1.8, distance)
    return 100., 0.


class Grade:
    def __init__(self, survey, tools, crops):
        self.survey = survey
        self.tools = tools
        self.crops = crops

    @lru_cache(maxsize=200_000)
    def sample(self, x, z):
        west, south, east, north = BOUNDS
        if outside(x, z):
            return self.survey.height(x, z)
        border = min(x - west, east - x, z - south, north - z)
        tie = smooth(0, 4, min(rectangle_distance(x, z, b) for b in TIE_INS))
        relief = self.survey.elevation(x, z)
        natural = .41 * tanh(relief * .69)
        natural += .115 * sin(x * .28 + z * .14) + .089 * sin(z * .41 - x * .13)
        natural += .042 * sin(x * 1.31 + z * .23) * cos(z * .73)
        lateral, width, active = road_coordinates(x, z)
        verge = abs(lateral) - width
        ditch = active * (1 - smooth(.7, 1.55, abs(verge - 2.0)))
        row, field = crop_row(self.crops, x, z)
        furrow = field * (.12 * (1 - smooth(.08, .69, row)) - .05 * smooth(.64, 1.14, row))
        unpaved = natural + furrow - .42 * ditch
        profile = .08 * (1 - smooth(0, width, abs(lateral)))
        profile -= .065 * (1 - smooth(.05, .48, abs(abs(lateral) - 1.03)))
        profile += .066 * sin(z * .20) + .022 * sin(z * 1.21 + lateral)
        road = active * (1 - smooth(-.72, .95, verge))
        grade = tie * (unpaved * (1 - road) + profile * road)
        return STITCH_Y + smooth(0, 5, border) * grade

    def height(self, x, z):
        if in_canal(x, z):
            return STITCH_Y
        return self.tools.triangle_height(self.sample, x, z, SPACING)

    def weights(self, x, z):
        lateral, width, active = road_coordinates(x, z)
        edge = abs(lateral) - width + .16 * sin(z * 1.19) + .14 * sin(z * 3.18)
        gravel = active * (1 - smooth(-.30, .66, edge))
        local_road = min(max(a - x, x - c, b - z, z - d) for a, b, c, d in SERVICE_ROUTES)
        fringe = .11 * sin(x * 2.83 + z * 2.79) + .17 * cos(x * 4.8 - z * 1.4)
        gravel = max(gravel, 1 - smooth(-.34, .7, local_road + fringe))
        row, field = crop_row(self.crops, x, z)
        patches = .5 + .30 * sin(x * .61 + z * .43) + .19 * cos(z * .78 - x * 1.2)
        soil = max(.22 * smooth(.52, .9, patches),
                   field * (1 - smooth(.44, 1.20, row + .17 * sin(z * 1.22))))
        channel = active * (1 - smooth(.18, .79, abs(edge - 2.0)))
        soil = max(soil, channel * .74)
        mud = channel * smooth(.33, .68, patches) * .62
        interior = edge_blend(x, z)
        return soil * interior, mud * interior, gravel, 1 - interior


class Surfaces:
    def __init__(self, root, *, source=None, scan_resolution=512, prefilter=False):
        self.root = root
        self.prefilter = prefilter
        source = root if source is None else source
        self.images = {}
        for layer, maps in LAYERS.items():
            for channel, name in zip(CHANNELS, maps):
                with Image.open(source / 'textures' / f'{name}.png') as texture:
                    image = texture.convert('RGB')
                    self.images[layer, channel] = image.resize((scan_resolution, scan_resolution), Image.Resampling.LANCZOS)
        self.reference = (source / 'materials/grass.vmat').read_text()

    def write(self, grade, x, z, name, resolution):
        control = 64
        masks = [Image.new('L', (control, control)) for _ in range(4)]
        meters = TILE / (resolution - 2 * BORDER)
        start_x, start_z = x - BORDER * meters, z - BORDER * meters
        data = [tuple(round(v * 255) for v in grade.weights(
            start_x + (i + .5) * meters * resolution / control,
            start_z + (j + .5) * meters * resolution / control))
            for j in range(control) for i in range(control)]
        for mask, values in zip(masks, zip(*data)):
            mask.putdata(values)
        soil, mud, gravel, apron = [mask.resize((resolution, resolution), Image.Resampling.BILINEAR) for mask in masks]
        ids = {}
        sampling = {'prefilter': True} if self.prefilter else {}
        for channel in CHANNELS:
            grass = grade.tools.tile_texture(self.images['grass', channel], (x, z), TILE, 3.75, resolution, BORDER, **sampling)
            earth = grade.tools.tile_texture(self.images['soil', channel], (x, z), TILE, 4.25, resolution, BORDER, **sampling)
            road = grade.tools.tile_texture(self.images['gravel', channel], (x, z), TILE, 3.0, resolution, BORDER, **sampling)
            wet = earth
            if channel == 'color':
                lookup = [round(v * factor**(1/2.2)) for factor in (.78, .87, .74) for v in range(256)]
                grass = Image.composite(grass.point(lookup), grass, apron)
                wet = ImageEnhance.Brightness(earth).enhance(.59)
            if channel == 'orm':
                ao, roughness, metal = earth.split()
                wet = Image.merge('RGB', (ao, roughness.point(lambda v: int(.66 * v)), metal))
            blend = grade.tools.composite_layers(grass, ((earth, soil), (wet, mud), (road, gravel)))
            label = f'{name}-{channel}'
            texture = identity('texture:' + label)
            ids[channel] = str(texture)
            file = self.root / 'textures' / label
            blend.save(file.with_suffix('.png'), compress_level=3)
            space = 'srgb' if channel == 'color' else 'linear'
            file.with_suffix('.vtex').write_text(
                f'vice-texture-source 1\nid {texture}\nimage "textures/{label}.png"\ncolor_space {space}\n')
        changes = {
            'id': str(identity('material:' + name)), 'base_color_texture': ids['color'],
            'normal_texture': ids['normal'], 'orm_texture': ids['orm'],
            'emissive_texture': ids['color'], 'normal_scale': '.85',
            'sampler': 'linear linear linear clamp clamp clamp 4',
        }
        text = []
        for row in self.reference.splitlines():
            key = row.split(maxsplit=1)[0]
            text.append(f'{key} {changes[key]}' if key in changes else row)
        (self.root / 'materials' / f'{name}.vmat').write_text('\n'.join(text) + '\n')


def grass_patch(grade, geometry, name, x0, z0, exclude):
    rng = Random(f'terrain-grass:{x0}:{z0}')
    for _ in range(5400 if z0 in (0, 20) else 2000):
        x, z = x0 + rng.random() * TILE, z0 + rng.random() * TILE
        soil, mud, gravel, _ = grade.weights(x, z)
        lateral, width, active = road_coordinates(x, z)
        verge = active > .75 and .4 < abs(lateral) - width < 6
        if (not verge or exclude(x, z) or gravel > .10 or soil > .78 or
                rng.random() < .28 + .34 * sin(x * 3.5 + z * .7)**2):
            continue
        y = grade.height(x, z) - .004
        tint = rng.uniform(.78, 1.16)
        for _ in range(rng.randrange(4, 8)):
            direction = rng.random() * tau
            dx, dz = cos(direction), sin(direction)
            width = rng.uniform(.006, .013)
            h = rng.uniform(.065, .245) * (1 + .3 * mud)
            bend = rng.uniform(.025, .105)
            root_x, root_z = x + .22 * bend * dx, z + .22 * bend * dz
            geometry.face(name, [(root_x - dz*width, y, root_z + dx*width),
                                 (root_x + dz*width, y, root_z - dx*width),
                                 (root_x + dx*bend, y + h, root_z + dz*bend)],
                          (.20 * tint, .34 * tint, .068 * tint), double=True)


def add_tiles(root, grade):
    resources, entities = set(), []
    geometry = Geometry()
    surf = Surfaces(root)

    def draw(name, material, x=0, z=0, collision=False):
        mesh, surface = identity('mesh:' + name), identity('material:' + material)
        resources.update((f'resource {mesh}', f'resource {surface}'))
        shape = f' resource static_collision_mesh {mesh}' if collision else ''
        entities.append(f'entity {identity(name)} spatial {x} 0 {z} 1 transform 0 0 0 1 1 1 1'
                        f' resource render_mesh {mesh} resource render_material {surface}{shape}')

    west, south, east, north = BOUNDS
    for z in range(south, north, TILE):
        for x in range(west, east, TILE):
            name = f'ground-{x}_{z}'
            resolution = 768 if x == -80 and 0 <= z <= 20 else 384 if x == -80 else TEXTURE
            count = grade.tools.write_tile(
                root / 'meshes' / f'{name}.vmesh', identity('mesh:' + name),
                (x, z), SPACING, int(TILE / SPACING), grade.sample,
                lambda px, pz: not in_canal(px, pz), uv_border=BORDER / resolution,
                geometry='streamed')
            if not count:
                continue
            surf.write(grade, x, z, name, resolution)
            draw(name, name, x, z, collision=True)
            if x <= -65 <= x + TILE and -120 <= z:
                grass_patch(grade, geometry, f'{name}-grass', x, z,
                            lambda px, pz: any(rectangle_distance(px, pz, b) == 0 for b in TIE_INS))
    for name in geometry.vertices:
        draw(name, 'terrain-blades')
    geometry.write(root / 'meshes', identity)
    existing = (root / 'materials/base.vmat').read_text()
    lines = []
    overrides = {'id': str(identity('material:terrain-blades')), 'base_color': '1 1 1 1',
                 'normal_scale': '0', 'metallic': '0', 'roughness': '.89'}
    for row in existing.splitlines():
        key = row.split()[0]
        lines.append(f'{key} {overrides[key]}' if key in overrides else row)
    (root / 'materials/terrain-blades.vmat').write_text('\n'.join(lines) + '\n')
    return resources, entities


def update_world(world, grade, resources, entities):
    coast = {str(identity(f'mesh:coast_{part}_{variant}'))
             for part in COAST_PARTS for variant in ('near', 'distant')}
    grounded = coast | {str(identity('mesh:' + name)) for name in
                       ('fern_0', 'fern_1', 'shrub', 'stock_pot', 'stock_leaves',
                        'stock_leaves_distant', 'stock_soil')}
    retired_meshes = {'grass', 'farm_gravel', 'working-field-0', 'working-field-1'}
    retired_mesh_ids = {str(identity('mesh:' + name)) for name in retired_meshes}
    floors = {str(identity(f'site-floor-{i}')) for i in range(4)}
    rows = []
    for line in world.splitlines():
        words = line.split()
        if line.startswith('entity '):
            if words[1] in floors:
                continue
            if 'render_mesh' in words:
                mesh = words[words.index('render_mesh') + 1]
                if mesh in retired_mesh_ids:
                    continue
                if mesh in grounded:
                    x, y, z = map(float, words[3:6])
                    if not (outside(x, z) or in_canal(x, z)):
                        words[4] = fields((y + grade.height(x, z) - STITCH_Y,))
                        line = ' '.join(words)
        rows.append(line)
    index = next(i for i, line in enumerate(rows) if line.startswith('entity '))
    rows[index:index] = sorted(resources.difference(rows))
    return '\n'.join((*rows, *entities)) + '\n'


def fit_legacy_surfaces(root, grade):
    """Retain the exterior road and settle existing detail on the new grade."""
    track = root / 'meshes' / f'{TRACK}.vmesh'
    rows = track.read_text().splitlines()
    header = [line for line in rows if not line.startswith(('vertex ', 'triangle '))]
    vertices = [line for line in rows if line.startswith('vertex ')]
    elevations = [float(line.split()[3]) for line in vertices]
    triangles = [tuple(map(int, line.split()[1:])) for line in rows if line.startswith('triangle ')]
    exterior = [triangle for triangle in triangles if all(elevations[i] >= 39.8 for i in triangle)]
    remap = {index: i for i, index in enumerate(sorted({j for triangle in exterior for j in triangle}))}
    track.unlink()
    track.write_text('\n'.join((*header, *(vertices[i] for i in remap),
        *(f'triangle {remap[a]} {remap[b]} {remap[c]}' for a, b, c in exterior))) + '\n')

    for path in sorted((root / 'meshes').glob('site-*.vmesh')):
        before = path.read_text().splitlines()
        after = []
        changed = False
        for line in before:
            if line.startswith('vertex '):
                words = line.split()
                x, y, z = map(float, words[1:4])
                if not outside(x, z) and not in_canal(x, z):
                    words[2] = f'{y + grade.height(x, z) - STITCH_Y:.8g}'
                    line, changed = ' '.join(words), True
            after.append(line)
        if changed:
            path.unlink()
            path.write_text('\n'.join(after) + '\n')


def place_oaks(world, grade):
    # The same coastal tree had been repeated almost exclusively along these
    # edges. Replace selected complete assemblies with either oak model.
    coastal = {str(identity(f'mesh:coast_{part}_{variant}'))
               for part in COAST_PARTS for variant in ('near', 'distant')}
    canopy = {str(identity(f'mesh:coast_leaves_{variant}')) for variant in ('near', 'distant')}
    rows = world.splitlines()
    coords = set()
    for line in rows:
        if not line.startswith('entity ') or ' resource render_mesh ' not in line:
            continue
        words = line.split()
        mesh = words[words.index('render_mesh') + 1]
        if mesh in canopy:
            x, _, z = map(float, words[3:6])
            west = x < -77 and -124 < z < 30
            perimeter = x > 100 or z < -152
            if (west or perimeter) and identity(f'oak:{x}:{z}').bytes[0] < (145 if west else 84):
                coords.add((x, z))
    selected = set()
    for x, z in sorted(coords, key=lambda p: identity(f'oak-order:{p}').bytes):
        if all((x - a)**2 + (z - b)**2 >= 6.5**2 for a, b in selected):
            selected.add((x, z))
    retained = []
    for line in rows:
        if line.startswith('entity ') and ' resource render_mesh ' in line:
            words = line.split()
            mesh = words[words.index('render_mesh') + 1]
            if mesh in coastal and tuple(map(float, (words[3], words[5]))) in selected:
                continue
        retained.append(line)
    resources, entities = set(), []
    rng = Random(48595)
    for index, (x, z) in enumerate(sorted(selected)):
        model = VARIANTS[index % len(VARIANTS)]
        size = rng.uniform(.70, .96)
        rotation = orientation(rng.random() * tau, 0)
        pose = fields((*rotation, 1.17 * size, .71 * size, 1.17 * size))
        position = fields((x, grade.height(x, z) + .01, z))
        for part in ('wood', 'leaves'):
            name = f'{model}-{part}'
            mesh, surface = identity('mesh:' + name), identity('material:' + name)
            resources.update((f'resource {mesh}', f'resource {surface}'))
            entities.append(f'entity {identity(f"{name}:{index}")} spatial {position} 1 transform {pose}'
                            f' resource render_mesh {mesh} resource render_material {surface}')
    first = next(i for i, line in enumerate(retained) if line.startswith('entity '))
    retained[first:first] = sorted(resources.difference(retained))
    return '\n'.join((*retained, *entities)) + '\n'


def prepare(source, output, engine, cache, crowns):
    source, output = source.resolve(), output.resolve()
    if output.exists() or source in output.parents:
        raise ValueError('Use a fresh output directory outside the inherited source')
    terrain = terrain_tools(engine)
    layout = json.loads((HERE / 'master-site.json').read_text())
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='.reconstruction-', dir=output.parent) as temporary:
        stage = Path(temporary) / 'assets'
        shutil.copytree(source, stage, copy_function=link)
        with Image.open(REFERENCE / 'redland-3dep.tif') as elevation:
            grade = Grade(Survey(elevation), terrain, layout['crop_blocks'])
            resources, entities = add_tiles(stage, grade)
            path = stage / 'worlds/redland.vworld'
            fit_legacy_surfaces(stage, grade)
            text = update_world(path.read_text(), grade, resources, entities)
            if crowns:
                write_crowns(stage, cache)
                write_oaks(stage)
                text = replace_crowns(place_oaks(text, grade))
            path.unlink()
            path.write_text(text)
        stage.rename(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('source', 'output', 'engine'):
        parser.add_argument(f'--{name}', type=Path, required=True)
    parser.add_argument('--crown-source-cache', type=Path)
    args = parser.parse_args()
    prepare(args.source, args.output, args.engine, args.crown_source_cache, args.crown_source_cache is not None)


if __name__ == '__main__':
    main()
